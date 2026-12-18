"""Change a Writer project's series membership in place, without importing its content."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.database import EpisodeSlot, Project, Show, WriterRecord
from ..models.schemas import EpisodeTransfer
from .screenplays import records


def lock_show(db: Session, owner_id, show_id) -> Show:
    # Every path that allocates an episode number takes this lock first.
    show = (
        db.query(Show)
        .filter(Show.id == str(show_id), Show.owner_id == str(owner_id))
        .with_for_update()
        .first()
    )
    if not show:
        raise HTTPException(404, "Show not found")
    return show


def episode_number(db: Session, show: Show, requested: int | None = None) -> int:
    episodes = db.query(Project).filter(Project.show_id == show.id)
    if requested is None:
        return (
            episodes.with_entities(func.max(Project.episode_number)).scalar() or 0
        ) + 1
    if requested < 1:
        raise HTTPException(422, "Episode number must be positive")
    if episodes.filter(Project.episode_number == requested).first():
        raise HTTPException(409, f"El episodio {requested} ya existe en esta serie.")
    return requested


def studio_episode_id(show: Show, project: Project) -> str | None:
    """An earlier standalone delivery may have a different Studio destination."""
    if show.vapai_project_id and show.vapai_project_id == project.vapai_project_id:
        return project.vapai_episode_id
    return None


def standalone_studio_target(
    db: Session, project: Project
) -> tuple[str | None, str | None]:
    """Recover a film's own destination even if the former show was later deleted."""
    target = project.vapai_project_id
    if not target:
        return None, None
    is_series = db.query(Show.id).filter_by(
        owner_id=project.owner_id, vapai_project_id=target
    ).first() or any(
        row.payload["vapai_project_id"] == target
        for row in records(db, project.id, "detached_series")
    )
    if not is_series:
        return target, project.vapai_episode_id
    for row in records(db, project.id, "delivery"):
        result = row.payload.get("result") or {}
        if (
            row.payload.get("destination") == "standalone"
            and result.get("vapai_project_id")
            and result["vapai_project_id"] != target
        ):
            return result["vapai_project_id"], result.get("vapai_episode_id")
    return None, None


def transfer(
    db: Session, owner_id, show_id: UUID, body: EpisodeTransfer, *, detach: bool = False
) -> dict:
    show = lock_show(db, owner_id, show_id)
    ids = [str(pid) for pid in body.project_ids]
    projects = (
        db.query(Project)
        .filter(Project.owner_id == str(owner_id), Project.id.in_(ids))
        .order_by(Project.created_at, Project.id)
        .with_for_update()
        .all()
    )
    if len(projects) != len(ids):
        raise HTTPException(404, "Uno o más proyectos no están disponibles.")
    if any(p.show_id and str(p.show_id) != str(show.id) for p in projects):
        raise HTTPException(
            409, "Hay proyectos en otra serie. Primero devolvelos a Proyectos."
        )

    # A retry is a no-op for projects already at the destination. A season
    # belongs to its show, so a departing episode leaves its plan in place.
    destination = None if detach else show.id
    moving = [p for p in projects if p.show_id != destination]
    if moving and detach:
        slots = (
            db.query(EpisodeSlot)
            .filter(EpisodeSlot.project_id.in_([p.id for p in moving]))
            .with_for_update()
            .all()
        )
        for slot in slots:
            slot.project_id = None
            slot.plan_stale = False
        for p in moving:
            # Keep the original external IDs. Remember that they belong to a
            # series even if this show is deleted before the next Studio push.
            if show.vapai_project_id and p.vapai_project_id == show.vapai_project_id:
                db.add(
                    WriterRecord(
                        project_id=p.id,
                        kind="detached_series",
                        payload={
                            "show_id": str(show.id),
                            "vapai_project_id": p.vapai_project_id,
                            "vapai_episode_id": p.vapai_episode_id,
                        },
                    )
                )
            p.show_id = p.season_id = p.episode_number = None
    elif moving:
        first = episode_number(db, show)
        for offset, p in enumerate(moving):
            p.show_id = show.id
            p.episode_number = first + offset

    changed = {p.id for p in moving}
    result = {
        "show_id": str(show.id),
        "continuity_mode": show.continuity_mode,
        "moved_count": len(moving),
        "episodes": [
            {
                "project_id": str(p.id),
                "title": p.title,
                "show_id": str(p.show_id) if p.show_id else None,
                "episode_number": p.episode_number,
                "changed": p.id in changed,
            }
            for p in projects
        ],
    }
    db.commit()
    return result
