"""Owner-scoped access to Writer's shared rehearsal, reading and preference workflows."""

from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from mcp.server.fastmcp import Context

from ...api.endpoints import editorial as desk, rehearsals as studio
from ...models.database import Project, WriterRecord
from ...services import editorial, edit_memory, rehearsal, screenplays, treatments
from ..context import mcp_session, resolve_user
from ..jobs import registry
from .development import _owned_project


@contextmanager
def project_session(ctx, project_id):
    with mcp_session() as db:
        user = resolve_user(ctx, db)
        try:
            pid = str(UUID(project_id))
        except ValueError as exc:
            raise HTTPException(404, "Proyecto inexistente.") from exc
        yield db, _owned_project(db, str(user.id), pid)


async def start_job(owner_id, kind, work):
    job = await registry.create(owner_id, kind=kind)
    await registry.run(job, work)
    return {"job_id": job.id, "kind": kind, "status": job.status}


def confirm(confirmed):
    if not confirmed:
        raise HTTPException(422, "Falta confirmar la decisión del autor.")


def scene_at(db, project, revision, episode_index):
    pages = studio.state_for(db, project.id, revision)["screenplays"]
    matches = [
        i for i, p in enumerate(pages) if p.get("episode_index", i) == episode_index
    ]
    if len(matches) != 1:
        raise HTTPException(404, "Escena inexistente o ambigua.")
    return matches[0], pages[matches[0]]["content"]


def initial_position(body, fragment, start):
    if start is not None:
        return start
    offset = body.find(fragment)
    if offset < 0 or not fragment.strip():
        raise HTTPException(422, "Copiá el fragmento exacto de screenplay_read.")
    if body.find(fragment, offset + 1) >= 0:
        raise HTTPException(
            422,
            "El fragmento se repite. Indicá start en caracteres Unicode desde cero.",
        )
    return offset


def knowledge(plan, who, through_step, omit_step):
    end = len(plan.pasos) if through_step is None else through_step
    if not 0 <= end <= len(plan.pasos):
        raise HTTPException(422, "Paso fuera del mapa.")
    if who != "autor":
        if omit_step is not None:
            raise HTTPException(422, "Solo la vista de autor permite omitir pasos.")
        try:
            return plan.view(who, end + 1)
        except ValueError as exc:
            raise HTTPException(
                422, "Usá público, autor o el nombre exacto de un personaje."
            ) from exc
    data = dict(reparto=[a.model_dump() for a in plan.reparto], pasos=[])
    affected = set()
    if omit_step is not None:
        if not 1 <= omit_step <= end:
            raise HTTPException(422, "El paso omitido debe estar en el tramo visible.")
        affected.add(omit_step)
        data.update(omitido=omit_step, decisiones_a_revisar=[], retomas_a_revisar=[])
    for n, step in enumerate(plan.pasos[:end], 1):
        if n == omit_step:
            continue
        data["pasos"].append(dict(paso=n, **step.model_dump()))
        if affected.intersection(step.depende):
            affected.add(n)
            data["decisiones_a_revisar"].append(n)
        if omit_step in step.retoma:
            data["retomas_a_revisar"].append(n)
    return data


def read_map(db, pid, revision, scene, body, rid):
    row = screenplays.records(db, pid, "rehearsal").filter_by(id=rid).first()
    if not row:
        raise HTTPException(404, "Ensayo inexistente.")
    d = row.payload
    if (
        d["revision"] != revision
        or d["scene"] != scene
        or d["hash"] != screenplays.digest(body)
    ):
        raise HTTPException(409, "El mapa corresponde a otra escena o versión.")
    return rehearsal.Score.model_validate(d["plan"])


def register(mcp):
    @mcp.tool()
    async def screenplay_rehearse(
        ctx: Context,
        project_id: str,
        base_revision: str,
        episode_index: int,
        fragment: str,
        problem: Literal[
            "descubrimiento", "presion", "decision", "cierre", "voz"
        ] = "decision",
        fixed: str = "",
        books: bool = True,
        start: int | None = None,
        blind: bool = False,
    ) -> dict:
        """LONG-RUNNING. Rehearse three alternatives to an exact passage. Poll job_status.
        Use revision, episode_index and content from screenplay_read. Exclude headings.
        For a repeated fragment pass start (zero-based Unicode code point offset in content).
        fixed states what must remain true. books allows a single exercise within project settings.
        blind=True withholds texts and craft notes for screenplay_compare. No script changes.
        Options 1..3 correspond to array order. Option 0 keeps the original.
        """
        with project_session(ctx, project_id) as (db, project):
            pid, owner = str(project.id), str(project.owner_id)
            scene, body = scene_at(db, project, base_revision, episode_index)
            req = studio.Request(
                base_revision=base_revision,
                scene=scene,
                text=fragment,
                start=initial_position(body, fragment, start),
                fixed=fixed,
                problem=problem,
                books=books,
            )
            task = studio.prepare(req, project, db)

        async def work():
            plan, options = await studio.perform(task)
            with mcp_session() as db:
                project = _owned_project(db, owner, pid)
                saved = studio.store(task, plan, options, project, db)
            result = dict(
                rehearsal_id=saved["id"],
                revision=base_revision,
                episode_index=episode_index,
                option_count=len(options),
            )
            if not blind:
                result.update(
                    original=fragment, start=req.start, options=options, card=task.card
                )
            return result

        return await start_job(owner, "screenplay_rehearse", work)

    @mcp.tool()
    def screenplay_rehearsal_apply(
        ctx: Context,
        project_id: str,
        base_revision: str,
        rehearsal_id: str,
        option: Literal[0, 1, 2, 3],
        confirmed: bool,
        edited: str | None = None,
    ) -> dict:
        """Record the author's confirmed choice. 0 keeps the original, 1..3 save one replacement.
        Only pass edited for the author's own correction to a proposed option.
        A changed revision or an already decided rehearsal requires a fresh read.
        """
        with project_session(ctx, project_id) as (db, project):
            confirm(confirmed)
            if option == 0 and edited is not None:
                raise HTTPException(422, "Para conservar el original omití edited.")
            return studio.apply(
                studio.Apply(
                    id=rehearsal_id,
                    base_revision=base_revision,
                    option=option,
                    edited=edited,
                ),
                project,
                db,
            )

    @mcp.tool()
    async def screenplay_knowledge(
        ctx: Context,
        project_id: str,
        base_revision: str,
        episode_index: int,
        who: str = "público",
        through_step: int | None = None,
        rehearsal_id: str | None = None,
        omit_step: int | None = None,
    ) -> dict:
        """Who knows what? Default público shows observations only. Use an exact character name
        for their initial knowledge, assumptions and observed actions. autor includes private motives,
        costs and callbacks. through_step is inclusive (0 means before the scene). In autor mode,
        omit_step tests which subsequent choices or callbacks depend on that step, without editing.
        LONG-RUNNING without rehearsal_id. Poll job_status for a new map, then reuse its
        rehearsal_id for instant queries on the same scene and revision without another model call.
        """

        def result(plan, rid):
            return dict(
                rehearsal_id=rid,
                revision=base_revision,
                episode_index=episode_index,
                view=knowledge(plan, who, through_step, omit_step),
            )

        with project_session(ctx, project_id) as (db, project):
            pid, owner = str(project.id), str(project.owner_id)
            scene, body = scene_at(db, project, base_revision, episode_index)
            if rehearsal_id is not None:
                return result(
                    read_map(db, pid, base_revision, scene, body, rehearsal_id),
                    rehearsal_id,
                )
            if (through_step is not None and not 0 <= through_step <= 12) or (
                omit_step is not None and (who != "autor" or not 1 <= omit_step <= 12)
            ):
                raise HTTPException(422, "Paso o punto de vista inválido.")
            task = studio.prepare(
                studio.Request(base_revision=base_revision, scene=scene, map_only=True),
                project,
                db,
            )

        async def work():
            plan, options = await studio.perform(task)
            with mcp_session() as db:
                project = _owned_project(db, owner, pid)
                saved = studio.store(task, plan, options, project, db)
            return result(plan, saved["id"])

        return await start_job(owner, "screenplay_knowledge", work)

    @mcp.tool()
    def writer_preferences(ctx: Context, project_id: str) -> dict:
        """List memory status, allowed signals, eligible human edits, saved criteria and treatment
        preferences. Cross-project signals are redacted. Use keys and ids exactly as returned.
        """
        with project_session(ctx, project_id) as (db, project):
            state = screenplays.current(db, project.id)
            enabled = editorial.get_brief(db, project).memory
            saved = edit_memory.saved(db, project)
            used = {s.get("key") for s in saved}
            edits = (
                [
                    {k: v for k, v in c.items() if k != "anchor"}
                    for c in edit_memory.candidates(db, project.id, state)
                    if c["key"] not in used
                ]
                if enabled
                else []
            )
            tastes = [
                dict(id=r.id, signals=r.payload["signals"], scope="account")
                for r in treatments.taste_records(db, project.owner_id)
            ]
            return dict(
                revision=state.get("revision", ""),
                memory=enabled,
                signals=treatments.SIGNALS,
                edits=edits,
                saved=saved,
                treatments=tastes,
            )

    @mcp.tool()
    def writer_preference_remember(
        ctx: Context,
        project_id: str,
        base_revision: str,
        key: str,
        signal: str,
        confirmed: bool,
        scope: Literal["project", "account"] = "project",
    ) -> dict:
        """Remember a real saved author edit returned by writer_preferences, only with explicit
        author consent for this signal and scope. Never infer consent from choosing a variant.
        Account scope shares the criterion and operation only. No arbitrary examples.
        """
        with project_session(ctx, project_id) as (db, project):
            confirm(confirmed)
            return studio.learn(
                studio.Learn(
                    base_revision=base_revision, key=key, signal=signal, scope=scope
                ),
                project,
                db,
            )

    @mcp.tool()
    def writer_preference_forget(
        ctx: Context, project_id: str, preference_id: str, confirmed: bool
    ) -> dict:
        """Forget one confirmed edit or treatment preference by id from writer_preferences.
        Account scope affects all projects of this owner. Keeps scripts, revisions and votes intact.
        """
        with project_session(ctx, project_id) as (db, project):
            confirm(confirmed)
            taste = (
                db.query(WriterRecord)
                .join(Project, Project.id == WriterRecord.project_id)
                .filter(
                    Project.owner_id == str(project.owner_id),
                    WriterRecord.kind == "taste",
                    WriterRecord.id == preference_id,
                )
                .first()
            )
            if taste:
                db.delete(taste)
                db.commit()
                return {"ok": True}
            return studio.forget(studio.Remove(id=preference_id), project, db)

    @mcp.tool()
    def writer_memory_set(
        ctx: Context, project_id: str, enabled: bool, confirmed: bool
    ) -> dict:
        """Enable or pause the use of preferences in this project with author confirmation.
        Keeps stored preferences. A changed editorial brief clears the project's Studio approval.
        """
        with project_session(ctx, project_id) as (db, project):
            confirm(confirmed)
            screenplays.editor(db, project.id, lock=True)
            brief = editorial.get_brief(db, project)
            if brief.memory != enabled:
                desk.update_brief(
                    brief.model_copy(update={"memory": enabled}), project, db
                )
            return {"memory": enabled}
