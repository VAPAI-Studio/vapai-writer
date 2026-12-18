"""Blind treatments live alongside the project. They never overwrite a script or outline."""

import logging
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...db import SessionLocal
from ...models.database import PhaseData, Project, WriterRecord
from ...services import editorial, screenplays as scripts, treatments as tr
from ...services.usage_budget import BudgetExceeded
from ..dependencies import get_db
from .editorial import owned

router = APIRouter()
logger = logging.getLogger(__name__)


class Start(BaseModel):
    idea: str = Field(min_length=8, max_length=6000)
    books: bool = True
    multiple: bool = True


class Ballot(BaseModel):
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: Literal["A", "B", "C", "D", "E", "ninguna", "empate"]
    signals: list[str] = Field(default_factory=list, max_length=8)
    note: str = Field(default="", max_length=1000)
    remember: bool = False


class ImportBallot(Ballot):
    schema_id: Literal["writer-tratamientos-1"]
    texts: list[str] = Field(min_length=5, max_length=5)
    brief: str = Field(min_length=8, max_length=8000)


class Selection(BaseModel):
    round_id: UUID | None = None
    letter: Literal["A", "B", "C", "D", "E"] | None = None
    draft_model: str | None = None
    development_note: str = Field(default="", max_length=1600)


def load(db, project, rid):
    row = (
        scripts.records(db, project.id, "treatment")
        .filter_by(id=str(rid))
        .with_for_update()
        .first()
    )
    if not row:
        raise HTTPException(404, "Ronda inexistente.")
    return row


def busy(payload):
    return (
        payload["status"] == "running"
        and datetime.now(timezone.utc).timestamp() - payload["started"] < 900
    )


@router.get("")
def dashboard(project=Depends(owned), db: Session = Depends(get_db)):
    brief = editorial.get_brief(db, project)
    rounds = (
        scripts.records(db, project.id, "treatment")
        .order_by(WriterRecord.created_at.desc(), WriterRecord.id.desc())
        .limit(15)
    )
    listing = []
    for row in rounds:
        item = tr.public(row.payload)
        if item["status"] == "running" and not busy(row.payload):
            item["status"] = "failed"
        listing.append(dict(id=row.id, time=row.created_at, **item))
    active = scripts.records(db, project.id, "chosen_treatment").first()
    idea = (
        db.query(PhaseData)
        .filter_by(
            project_id=str(project.id), phase="idea", subsection_key="idea_wizard"
        )
        .first()
    )
    fields = idea.content if idea and idea.content else {}
    seed = "\n".join(
        str(fields[k])
        for k in ("genre", "initial_idea", "premise", "logline", "synopsis")
        if fields.get(k)
    )
    return dict(
        rounds=listing,
        active=active.payload if active else None,
        idea=seed[:6000],
        memory=brief.memory,
        signals=tr.SIGNALS,
        profile=tr.profile(db, project.owner_id),
        books=brief.books,
        models=tr.models(True),
    )


async def complete(rid, project_id, owner_id, idea, args):
    try:
        result = await tr.generate(*args)
        payload = {**result, "status": "ready", "brief": idea}
    except Exception as exc:
        logger.warning("Treatment round %s failed (%s)", rid, type(exc).__name__)
        payload = dict(
            status="budget" if isinstance(exc, BudgetExceeded) else "failed", brief=idea
        )
    with SessionLocal() as db:
        row = (
            db.query(WriterRecord)
            .join(Project, WriterRecord.project_id == Project.id)
            .filter(
                WriterRecord.id == rid,
                WriterRecord.kind == "treatment",
                Project.id == project_id,
                Project.owner_id == owner_id,
            )
            .first()
        )
        if row and row.payload["status"] == "running":
            row.payload = payload
            db.commit()


@router.post("", status_code=202)
def start(
    body: Start,
    tasks: BackgroundTasks,
    project=Depends(owned),
    db: Session = Depends(get_db),
):
    idea = body.idea.strip()
    if len(idea) < 8:
        raise HTTPException(422, "Escribí una premisa.")
    scripts.editor(db, project.id, lock=True)
    if any(
        busy(r.payload)
        for r in scripts.records(db, project.id, "treatment")
        .order_by(WriterRecord.created_at.desc())
        .limit(15)
    ):
        raise HTTPException(409, "Ya hay una ronda en curso.")
    cfg = editorial.get_brief(db, project)
    fmt = getattr(project.template, "value", "")
    cards, indexed = [], []
    if body.books and cfg.books != "off":
        if cfg.books == "source" and not cfg.source.strip():
            raise HTTPException(422, "Elegí un libro en Encargo.")
        cards, indexed = tr.library(
            db, fmt, cfg.source.strip() if cfg.books == "source" else ""
        )
    taste = (
        [tr.SIGNALS[s] for s in list(tr.profile(db, project.owner_id))[:3]]
        if cfg.memory
        else []
    )
    prompt = idea + "\n" + editorial.constraints(cfg, fmt)
    row = WriterRecord(
        project_id=project.id,
        kind="treatment",
        payload=dict(
            status="running", brief=idea, started=datetime.now(timezone.utc).timestamp()
        ),
    )
    db.add(row)
    db.flush()
    rid = str(row.id)
    tasks.add_task(
        complete,
        rid,
        str(project.id),
        str(project.owner_id),
        idea,
        (prompt, cards, indexed, taste, body.multiple),
    )
    db.commit()
    return {"id": rid}


def cast(db, project, row, ballot, *, external=False):
    data = row.payload
    if (
        data["status"] != "ready"
        or data["fingerprint"] != ballot.fingerprint
        or data.get("vote")
    ):
        raise HTTPException(409, "La ronda cambió o ya se reveló.")
    labels = list(dict.fromkeys(ballot.signals))
    if any(k not in tr.SIGNALS for k in labels):
        raise HTTPException(422, "Preferencia inválida.")
    remember = bool(
        ballot.remember
        and labels
        and ballot.choice in tr.LETTERS
        and editorial.get_brief(db, project).memory
    )
    vote = dict(
        choice=ballot.choice, note=ballot.note, signals=labels, external=external
    )
    row.payload = {**data, "vote": vote}
    if remember:
        db.add(
            WriterRecord(
                project_id=project.id,
                kind="taste",
                payload=dict(signals=labels, round_id=row.id),
            )
        )
    db.commit()
    return {"id": row.id, "remembered": remember}


@router.post("/import")
def import_vote(
    body: ImportBallot, project=Depends(owned), db: Session = Depends(get_db)
):
    if (
        scripts.digest(body.texts) != body.fingerprint
        or len(set(body.texts)) != 5
        or any(len(t) > 4000 or not 180 <= len(t.split()) <= 220 for t in body.texts)
    ):
        raise HTTPException(422, "El archivo no coincide con los cinco tratamientos.")
    scripts.editor(db, project.id, lock=True)
    if any(
        r.payload.get("fingerprint") == body.fingerprint
        for r in scripts.records(db, project.id, "treatment")
    ):
        raise HTTPException(409, "Esta ronda ya está registrada.")
    row = WriterRecord(
        project_id=project.id,
        kind="treatment",
        payload=dict(
            status="ready",
            brief=body.brief,
            fingerprint=body.fingerprint,
            entries=[{"text": t} for t in body.texts],
        ),
    )
    db.add(row)
    db.flush()
    return cast(db, project, row, body, external=True)


@router.post("/{rid}/vote")
def vote(
    rid: UUID, body: Ballot, project=Depends(owned), db: Session = Depends(get_db)
):
    return cast(db, project, load(db, project, rid), body)


@router.post("/select")
def select(body: Selection, project=Depends(owned), db: Session = Depends(get_db)):
    scripts.editor(db, project.id, lock=True)
    current = scripts.records(db, project.id, "chosen_treatment").first()
    if not body.round_id and not body.letter:
        if current:
            db.delete(current)
    elif body.round_id and body.letter:
        row = load(db, project, body.round_id)
        if not row.payload.get("vote"):
            raise HTTPException(409, "Completá la lectura a ciegas antes de elegir.")
        if body.draft_model and body.draft_model not in tr.models(True):
            raise HTTPException(422, "El modelo de escritura no está configurado.")
        if not current:
            current = WriterRecord(project_id=project.id, kind="chosen_treatment")
            db.add(current)
        current.payload = dict(
            round_id=row.id,
            letter=body.letter,
            draft_model=body.draft_model or tr.models(False)[0],
            text=row.payload["entries"][tr.LETTERS.index(body.letter)]["text"],
            development_note=body.development_note.strip(),
        )
    else:
        raise HTTPException(422, "Falta indicar la ronda o el tratamiento.")
    db.commit()
    return {"ok": True}


@router.post("/forget")
def forget(project=Depends(owned), db: Session = Depends(get_db)):
    own = db.query(Project.id).filter(Project.owner_id == str(project.owner_id))
    db.query(WriterRecord).filter(
        WriterRecord.kind == "taste", WriterRecord.project_id.in_(own)
    ).delete(synchronize_session=False)
    db.commit()
    return {"ok": True}
