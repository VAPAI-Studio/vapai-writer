"""A/B readings over MCP. The server keeps the randomization key until a human votes."""

import secrets
from typing import Literal

from fastapi import HTTPException
from mcp.server.fastmcp import Context
from pydantic import BaseModel, Field

from ...api.endpoints import rehearsals as studio
from ...models.database import WriterRecord
from ...services import blind_pairs, screenplays
from ...services.usage_budget import BudgetExceeded
from ...utils.screenplay_split import render_document
from ..context import mcp_session
from .development import _owned_project
from .editorial import confirm, project_session, start_job

KIND = "blind_pair"
Option = Literal[0, 1, 2, 3]


class HumanVote(BaseModel):
    descubrimiento: blind_pairs.Aspect
    decision: blind_pairs.Aspect
    cierre: blind_pairs.Aspect
    filmar: blind_pairs.Choice
    note: str = Field(default="", max_length=1600)


def public(row):
    """An allowlist keeps labels, notes, source ids, prices and votes out of pending reads."""
    data = row.payload
    ballot = dict(
        comparison_id=row.id,
        revision=data["revision"],
        A=data["texts"][0],
        B=data["texts"][1],
        context=data["frame"],
        voted=bool(data.get("human")),
    )
    if data.get("human"):
        ballot.update(
            human=data["human"],
            key=dict(zip("AB", data["labels"])),
            votes=data["reads"]["votes"],
            changed=data["reads"]["changed"],
        )
    return ballot


def load(db, pid, cid, *, lock=False):
    query = screenplays.records(db, pid, KIND).filter_by(id=cid)
    row = (query.with_for_update() if lock else query).first()
    if not row:
        raise HTTPException(404, "Comparación inexistente.")
    return row


def selections(db, project, revision, rid, first, second, previous_revision):
    pages = studio.state_for(db, project.id, revision)["screenplays"]
    if rid is not None:
        if (
            previous_revision is not None
            or first == second
            or not {first, second} <= {0, 1, 2, 3}
        ):
            raise HTTPException(422, "Elegí dos opciones distintas de un mismo ensayo.")
        d = studio.pending(db, project, pages, revision, rid).payload
        left, right = studio.window(pages, d["scene"], d["start"], d["original"])
        all_texts = [d["original"], *(o["texto"] for o in d["options"])]
        return (
            [all_texts[first], all_texts[second]],
            [dict(rehearsal_id=rid, option=n) for n in (first, second)],
            dict(formato="Fragmento", antes=left[-2600:], despues=right[:2600]),
        )
    if first != 0 or second != 1:
        raise HTTPException(422, "Indicá rehearsal_id para comparar variantes.")
    if previous_revision is None:
        current = (
            screenplays.records(db, project.id, "revision")
            .filter_by(id=revision)
            .first()
        )
        previous_revision = current.payload.get("parent") if current else None
    earlier = (
        screenplays.records(db, project.id, "revision")
        .filter_by(id=previous_revision)
        .first()
    )
    if not earlier:
        raise HTTPException(404, "Falta una versión anterior de este proyecto.")
    return (
        [render_document(pages), render_document(earlier.payload["screenplays"])],
        [dict(revision=revision), dict(revision=earlier.id)],
        dict(formato="Guion completo"),
    )


def register(mcp):
    @mcp.tool()
    async def screenplay_compare(
        ctx: Context,
        project_id: str,
        base_revision: str,
        rehearsal_id: str | None = None,
        first: Option = 0,
        second: Option = 1,
        previous_revision: str | None = None,
    ) -> dict:
        """LONG-RUNNING. Run two fresh blind reads in opposite orders. Poll job_status.
        With rehearsal_id compare options first and second (0 original, 1..3 alternatives).
        Otherwise compare the current full script to previous_revision or its parent by default.
        Show the author only A, B and common context. Never guess the source or cast their vote.
        The result stays anonymous until screenplay_comparison_vote. No edits or learning.
        """
        with project_session(ctx, project_id) as (db, project):
            owner, pid = str(project.owner_id), str(project.id)
            texts, labels, frame = selections(
                db,
                project,
                base_revision,
                rehearsal_id,
                first,
                second,
                previous_revision,
            )
            if (
                not all(t.strip() for t in texts)
                or len({" ".join(t.split()) for t in texts}) != 2
            ):
                raise HTTPException(
                    422, "Se necesitan dos textos completos y diferentes."
                )
            if sum(map(len, texts)) > 60000:
                raise HTTPException(
                    422, "Los dos textos superan 60.000 caracteres. Compará un pasaje."
                )
        if secrets.randbelow(2):
            texts.reverse()
            labels.reverse()

        async def work():
            try:
                reads = await blind_pairs.compare(texts, frame)
            except BudgetExceeded as exc:
                raise HTTPException(
                    409, "Se alcanzó el presupuesto de Writer."
                ) from exc
            except Exception as exc:
                raise HTTPException(502, "No se completaron las dos lecturas.") from exc
            with mcp_session() as db:
                project = _owned_project(db, owner, pid)
                screenplays.editor(db, pid, lock=True)
                pages = studio.state_for(db, pid, base_revision)["screenplays"]
                if rehearsal_id is not None:
                    studio.pending(db, project, pages, base_revision, rehearsal_id)
                row = WriterRecord(
                    project_id=pid,
                    kind=KIND,
                    payload=dict(
                        revision=base_revision,
                        texts=texts,
                        labels=labels,
                        frame=frame,
                        reads=reads,
                    ),
                )
                db.add(row)
                db.flush()
                result = public(row)
                db.commit()
                return result

        return await start_job(owner, "screenplay_compare", work)

    @mcp.tool()
    def screenplay_comparison_read(
        ctx: Context, project_id: str, comparison_id: str
    ) -> dict:
        """Reopen an A/B ballot by id, including after a reconnect. Only a confirmed ballot
        shows origins, both readings in displayed coordinates and axes that changed with order.
        """
        with project_session(ctx, project_id) as (db, project):
            return public(load(db, project.id, comparison_id))

    @mcp.tool()
    def screenplay_comparison_vote(
        ctx: Context,
        project_id: str,
        comparison_id: str,
        descubrimiento: blind_pairs.Aspect,
        decision: blind_pairs.Aspect,
        cierre: blind_pairs.Aspect,
        filmar: blind_pairs.Choice,
        confirmed: bool,
        note: str = "",
    ) -> dict:
        """Save the author's explicit, final A/B vote and reveal the key for this exact pair.
        Ask which discovery was clear, decision credible, ending sufficient, and which to film.
        Allow empate (both), ninguna (neither) or no_aplica (first three only).
        Pass confirmed=True only after the author confirms all choices. Never infer a vote.
        A changed answer is rejected. Voting never applies a script edit or teaches preferences.
        """
        with project_session(ctx, project_id) as (db, project):
            confirm(confirmed)
            vote = HumanVote(
                descubrimiento=descubrimiento,
                decision=decision,
                cierre=cierre,
                filmar=filmar,
                note=note,
            ).model_dump()
            row = load(db, project.id, comparison_id, lock=True)
            if row.payload.get("human"):
                if vote != row.payload["human"]:
                    raise HTTPException(409, "El voto ya está confirmado.")
                return public(row)
            row.payload = {**row.payload, "human": vote}
            result = public(row)
            db.commit()
            return result
