"""Screenwriting MCP tools (v8.0).

Phase 56 introduces the FIRST long-running (AI) tool — screenplay_generate_scene
— which proves the job-id + poll pattern. It wraps the existing v6.0
regenerate_single_scene path and returns a job_id immediately; the regenerated
scene PREVIEW is retrieved via the generic job_status tool.

Phase 58 adds screenplay_read + screenplay_write (the Phase 54 direct path).
"""

from mcp.server.fastmcp import Context
from fastapi import HTTPException

from ...models import database
from ...services.template_ai_service import template_ai_service
from ...utils.bible_context import build_bible_context
from ...api.endpoints.wizards import (
    _get_project_context,
    _get_character_data,
    _scene_episodes_for_regen,
    _latest_script_wizard_config,
)
from ...utils.screenplay_split import split_by_headings
from ..context import resolve_user, mcp_session
from ..jobs import registry


def _build_regen_context(db, owner_id: str, project_id, phase: str, episode_index: int):
    """Load everything regenerate_single_scene needs, scoped to the owner.

    Returns a (config, project_context, episode_index, synopsis, prev_scene_text)
    tuple. Raises HTTPException(404) if the project isn't owned by the caller or
    the episode_index is out of range. Runs entirely within a short-lived DB
    session — nothing here is held across the later AI await (D-56-B).
    """
    project = db.query(database.Project).filter(
        database.Project.id == str(project_id),
        database.Project.owner_id == str(owner_id),
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    bible_context = build_bible_context(db, project)
    project_context = _get_project_context(db, project, bible_context=bible_context)

    episodes = _scene_episodes_for_regen(db, project.id)
    if not (0 <= episode_index < len(episodes)):
        raise HTTPException(status_code=404, detail=f"episode_index {episode_index} out of range")

    prior_config = _latest_script_wizard_config(db, project.id)
    config = {
        "episodes": episodes,
        "_characters": _get_character_data(db, project.id),
        "runtime_target": prior_config.get("runtime_target", ""),
        "custom_guidance": prior_config.get("custom_guidance", ""),
    }

    sp_pd = db.query(database.PhaseData).filter(
        database.PhaseData.project_id == project.id,
        database.PhaseData.phase == phase,
        database.PhaseData.subsection_key == "screenplay_editor",
    ).first()
    sp_content = dict(sp_pd.content or {}) if sp_pd else {}
    from ...services.editorial import configure
    configure(db, project, config)
    screenplays = sp_content.get("screenplays", [])
    from ...utils.screenplay_split import render_document
    synopsis = render_document(screenplays[:episode_index])[-12000:]
    if episode_index < len(screenplays) and screenplays[episode_index].get("source_id"):
        source = screenplays[episode_index]["source_id"]
        plan = next((item for item in episodes if item.get("source_id") == source), None)
        if not plan:
            raise HTTPException(409, "Cambió la escaleta.")
        config["episodes"] = list(episodes)
        config["episodes"][episode_index] = plan
        config["_scene_number"] = episodes.index(plan) + 1
    prev_scene_text = ""
    if episode_index > 0 and episode_index - 1 < len(screenplays):
        prev_scene_text = (screenplays[episode_index - 1] or {}).get("content", "")

    return config, project_context, episode_index, synopsis, prev_scene_text


def register(mcp):
    """Register screenwriting tools on the given FastMCP instance."""

    @mcp.tool()
    async def screenplay_generate_scene(ctx: Context, project_id: str, episode_index: int, phase: str = "write") -> dict:
        """PIPELINE STEP 4 (WRITE, revision helper) — regenerate ONE screenplay
        scene by its episode_index using the AI generation path (continuity,
        character voice, craft). Use it to fix a single weak scene after
        screenplay_generate; it already knows the project's synopsis, characters,
        planned scene data, and the previous scene. Requires a planned scene list
        (scenes_generate) — it regenerates a planned scene, it cannot invent one.

        LONG-RUNNING: returns a job_id immediately. Poll job_status(job_id) until
        status is "done"; the result is a preview {title, content, episode_index}.
        Returns a preview only — it does NOT overwrite the stored scene. To keep
        it, merge the preview into the full text and screenplay_write it back.
        """
        # Resolve owner + build context within a short-lived session (fast).
        with mcp_session() as db:
            user = resolve_user(ctx, db)
            owner_id = str(user.id)
            args = _build_regen_context(db, owner_id, project_id, phase, episode_index)

        job = await registry.create(owner_id, kind="screenplay_generate_scene")

        async def _work():
            # AI call is async and holds NO db session across its awaits (D-56-B).
            return await template_ai_service.regenerate_single_scene(*args)

        await registry.run(job, _work)
        return {"job_id": job.id, "status": job.status, "kind": job.kind}

    @mcp.tool()
    def screenplay_read(ctx: Context, project_id: str, scene_index: int = -1, phase: str = "write") -> dict:
        """Read a project's screenplay scenes. By default returns all scenes
        (title + content, ordered by episode_index). Pass scene_index >= 0 to read
        one scene. Always identify scenes by their episode_index field, never by
        list position. Read the full screenplay with this before any
        screenplay_write revision (writes replace all scenes). Owner-scoped (404
        if not owned)."""
        with mcp_session() as db:
            user = resolve_user(ctx, db)
            project = db.query(database.Project).filter(
                database.Project.id == project_id,
                database.Project.owner_id == str(user.id),
            ).first()
            if not project:
                raise HTTPException(status_code=404, detail="Project not found")

            sp_pd = db.query(database.PhaseData).filter(
                database.PhaseData.project_id == project.id,
                database.PhaseData.phase == phase,
                database.PhaseData.subsection_key == "screenplay_editor",
            ).first()
            sp_content = dict(sp_pd.content or {}) if sp_pd else {}
            screenplays = sp_content.get("screenplays", []) or []
            scenes = [
                {
                    "scene_id": sp.get("scene_id"),
                    "source_id": sp.get("source_id"),
                    "episode_index": sp.get("episode_index", i),
                    "title": sp.get("title", ""),
                    "content": sp.get("content", ""),
                }
                for i, sp in enumerate(screenplays)
            ]
            if scene_index is not None and scene_index >= 0:
                match = next((s for s in scenes if s["episode_index"] == scene_index), None)
                if match is None:
                    raise HTTPException(status_code=404, detail=f"scene_index {scene_index} not found")
                return {"summary": f"Scene {scene_index}: {match['title']}", "data": match, "revision":sp_content.get("revision","")}
            return {"summary": f"{len(scenes)} scene(s)", "scenes": scenes, "revision": sp_content.get("revision", "")}

    @mcp.tool()
    def screenplay_write(ctx: Context, project_id: str, text: str, phase: str = "write", base_revision: str | None = None) -> dict:
        """PIPELINE STEP 4 (WRITE, import / save edits) — persist screenplay text
        AS-IS, with NO AI. This is for (a) importing an existing screenplay the
        user already has (PDF, Fountain, plain text) and (b) saving hand edits
        after screenplay_read. Send the returned revision as base_revision
        for every replacement. A stale revision returns 409.
        It is NOT the way to create a new screenplay: for
        that run story_develop -> scenes_generate -> screenplay_generate, which
        write through the platform's quality pipeline.

        Give every scene an INT./EXT. slugline: the text is split into scenes by
        those headings (no-heading text becomes one "Untitled" scene), persisted
        to the project, and the breakdown/shotlist are marked stale so extraction
        picks up the new scenes. Idempotent — repeated writes REPLACE the
        project's scenes (no duplicate accumulation), so to revise one scene send
        the FULL screenplay text back, not just the changed scene.

        After the screenplay is settled, continue with breakdown_extract.
        Mirrors the Phase 54 direct-writing path. Owner-scoped (404 if not owned).
        """
        screenplays = split_by_headings(text)
        with mcp_session() as db:
            user = resolve_user(ctx, db)
            project = db.query(database.Project).filter(
                database.Project.id == project_id,
                database.Project.owner_id == str(user.id),
            ).first()
            if not project:
                raise HTTPException(status_code=404, detail="Project not found")

            from ...services.screenplays import save, current, match_import
            if phase != "write" or not screenplays:
                raise HTTPException(422, "Indicá un guion completo en la fase write.")
            before = current(db, project_id).get("screenplays", [])
            pages = match_import(screenplays, before)
            pd = save(db, project_id, pages, base=base_revision or "", origin="mcp")
            revision = pd.content["revision"]
            db.commit()

            return {
                "revision":revision,
                "summary": f"Saved {len(screenplays)} scene(s)",
                "data": {"project_id": str(project.id), "scene_count": len(screenplays),
                         "scenes": [{"episode_index": s["episode_index"], "title": s["title"]} for s in screenplays]},
            }
