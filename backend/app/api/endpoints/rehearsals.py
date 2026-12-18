"""Work on one selected range from a stored revision. All changes are opt-in."""

import logging
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..dependencies import get_db
from ...models.database import Project, WriterRecord
from ...services import (
    edit_memory,
    editorial,
    rehearsal as stage,
    screenplays as scripts,
    treatments,
)
from ...services.usage_budget import BudgetExceeded
from ...utils.bible_context import build_bible_context
from ...utils.screenplay_split import _HEADING_RE
from .editorial import owned

router = APIRouter()
logger = logging.getLogger(__name__)


class Version(BaseModel):
    base_revision: str


class Request(Version):
    scene: int = Field(ge=0)
    start: int = Field(ge=0, default=0)
    text: str = Field(default="", max_length=3800)
    fixed: str = Field(default="", max_length=1500)
    problem: Literal["descubrimiento", "presion", "decision", "cierre", "voz"] = (
        "decision"
    )
    books: bool = True
    map_only: bool = False


class Apply(Version):
    id: str
    option: int = Field(ge=0, le=3)
    edited: str | None = Field(default=None, max_length=4500)


class Learn(Version):
    key: str
    signal: str
    scope: Literal["project", "account"]


class Remove(BaseModel):
    id: str


class Find(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    semantic: bool = False


class Disposition(Version):
    reading: str
    change: int = Field(ge=0)
    kind: Literal["false_positive", "intentional_keep"]


def state_for(db, pid, revision):
    state = scripts.current(db, pid)
    if not revision or state.get("revision") != revision:
        raise HTTPException(
            409, "Guardá el guion y actualizá la escena antes de continuar."
        )
    return state


def response(row):
    return dict(
        id=row.id,
        **{k: v for k, v in row.payload.items() if k not in ("context_hash", "hash")},
    )


def context_key(db, project):
    return scripts.digest(
        [
            editorial.get_brief(db, project).model_dump(),
            treatments.direction(db, project, False),
        ]
    )


@router.get("")
def dashboard(project=Depends(owned), db: Session = Depends(get_db)):
    state = scripts.current(db, project.id)
    pages = state.get("screenplays", [])
    brief = editorial.get_brief(db, project)
    history = []
    for row in (
        scripts.records(db, project.id, "rehearsal")
        .order_by(WriterRecord.created_at.desc(), WriterRecord.id.desc())
        .limit(30)
    ):
        d = row.payload
        if not d.get("decision") and d["revision"] == state.get("revision"):
            history.append(response(row))
    saved = edit_memory.saved(db, project)
    used = {s.get("key") for s in saved}
    matches = []
    for row in (
        scripts.records(db, project.id, "rehearsal")
        .order_by(WriterRecord.created_at.desc())
        .limit(30)
    ):
        d = row.payload
        if d.get("decision"):
            decision = d["decision"]
            current = next(
                (p["content"] for p in pages if p.get("scene_id") == decision["scene"]),
                "",
            )
            matches.append(
                dict(
                    option=decision["option"],
                    manual=decision["manual"],
                    card=d.get("card"),
                    retained=bool(decision["text"] and decision["text"] in current),
                )
            )
    return dict(
        revision=state.get("revision", ""),
        pages=[p["content"] for p in pages],
        history=history[:8],
        outcomes=matches,
        signals=treatments.SIGNALS,
        saved=saved,
        edits=[
            e
            for e in edit_memory.candidates(db, project.id, state)
            if e["key"] not in used
        ]
        if brief.memory
        else [],
        memory=brief.memory,
        books=brief.books != "off",
        interventions=brief.interventions,
    )


def window(pages, i, start, text):
    body = pages[i]["content"]
    end = start + len(text)
    offset = 0
    for line in body.splitlines(keepends=True):
        if offset >= end:
            break
        offset += len(line)
        if offset > start and _HEADING_RE.match(line):
            raise HTTPException(422, "Dejá el encabezado fuera de la selección.")
    if not text.strip() or body[start:end] != text or not stage.fits(text):
        raise HTTPException(
            422, "Seleccioná el fragmento exacto dentro de una escena, sin encabezado."
        )
    return body[:start], body[end:]


def replacement(pages, brief, i, start, original, new):
    left, right = window(pages, i, start, original)
    body = left + new + right

    def headings(value):
        return [line for line in value.splitlines() if _HEADING_RE.match(line)]

    if (
        not stage.fits(new)
        or headings(body) != headings(pages[i]["content"])
        or not editorial.respects_scene(
            brief, pages[i]["content"], body, i + 1, i == len(pages) - 1
        )
        or any(
            line.strip()
            and body.count(line.strip()) < pages[i]["content"].count(line.strip())
            for line in brief.protect.splitlines()
        )
    ):
        raise HTTPException(
            422, "La variante altera una restricción, un encabezado o el corte pedido."
        )
    return body


@dataclass(frozen=True)
class Prepared:
    request: Request
    pages: list[dict]
    before: str
    frame: dict | None
    card: dict | None
    brief: editorial.Brief
    model: str
    digest: str


def prepare(request: Request, project, db: Session) -> Prepared:
    """Snapshot only plain data so background jobs can release their connection."""
    pages = state_for(db, project.id, request.base_revision)["screenplays"]
    i = request.scene
    if i >= len(pages):
        raise HTTPException(422, "Escena inexistente.")
    brief = editorial.get_brief(db, project)
    body = pages[i]["content"]
    if len(body) > 38000:
        raise HTTPException(
            422, "La escena supera el máximo de lectura de 38.000 caracteres."
        )
    if not request.map_only:
        if not brief.interventions:
            raise HTTPException(
                409, "Las intervenciones están desactivadas en Encargo."
            )
        left, right = window(pages, i, request.start, request.text)
    digest = context_key(db, project)
    fmt = getattr(project.template, "value", "")
    before = pages[i - 1]["content"][-2000:] if i else ""
    card = None
    if not request.map_only and request.books and brief.books != "off":
        if brief.books == "source" and not brief.source.strip():
            raise HTTPException(422, "Elegí un libro en Encargo.")
        cards, index = treatments.library(
            db, fmt, brief.source.strip() if brief.books == "source" else ""
        )
        card = stage.book_tool(
            request.fixed + " " + request.text + " " + body,
            request.problem,
            cards,
            index,
            fmt,
        )
    frame = None
    if not request.map_only:
        frame = dict(
            encargo=editorial.redact(
                editorial.project_direction(db, project), brief, i + 1
            ),
            antes=left[-2600:],
            fragmento=request.text,
            despues=right[:2600],
            proteger=request.fixed,
            problema=request.problem,
        )
    model = treatments.models(False)[0]
    config = {}
    editorial.configure(db, project, config)
    model = config.get("_draft_model") or model
    return Prepared(request, pages, before, frame, card, brief, model, digest)


async def perform(task: Prepared):
    request = task.request
    i = request.scene
    try:
        # The initial witness pass deliberately has no synopsis, bible, book or author's explanation.
        plan = await stage.simulate(
            {"escena_anterior": task.before},
            page=task.pages[i]["content"],
            model=task.model,
        )
        options = []
        if not request.map_only:
            options = await stage.fragments(
                dict(task.frame, ensayo=plan.playable()),
                card=task.card,
                model=task.model,
            )
            for opt in options:
                replacement(
                    task.pages, task.brief, i, request.start, request.text, opt["texto"]
                )
        return plan, options
    except BudgetExceeded as exc:
        raise HTTPException(409, "Se alcanzó el presupuesto de Writer.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Rehearsal failed (%s)", type(exc).__name__)
        raise HTTPException(
            502,
            "El ensayo no produjo una lectura verificable. Las páginas siguen intactas.",
        ) from exc


def store(task: Prepared, plan: stage.Score, options: list, project, db: Session):
    request = task.request
    i = request.scene
    scripts.editor(db, project.id, lock=True)
    state_for(db, project.id, request.base_revision)
    if context_key(db, project) != task.digest:
        raise HTTPException(409, "Cambió el encargo o el tratamiento.")
    row = WriterRecord(
        project_id=project.id,
        kind="rehearsal",
        payload=dict(
            scene=i,
            revision=request.base_revision,
            start=request.start,
            original=request.text if options else "",
            fixed=request.fixed,
            options=options,
            card=task.card,
            model=task.model,
            plan=plan.model_dump(),
            context_hash=task.digest,
            hash=scripts.digest(task.pages[i]["content"]),
        ),
    )
    db.add(row)
    db.commit()
    return response(row)


@router.post("")
async def create(
    request: Request, project=Depends(owned), db: Session = Depends(get_db)
):
    task = prepare(request, project, db)
    plan, options = await perform(task)
    return store(task, plan, options, project, db)


def pending(db, project, pages, revision, rid, *, lock=False):
    query = scripts.records(db, project.id, "rehearsal").filter_by(id=rid)
    row = (query.with_for_update() if lock else query).first()
    if not row or not row.payload["options"]:
        raise HTTPException(404, "Ensayo inexistente.")
    d = row.payload
    i = d["scene"]
    if (
        d.get("decision")
        or d["revision"] != revision
        or i >= len(pages)
        or d["hash"] != scripts.digest(pages[i]["content"])
        or d["context_hash"] != context_key(db, project)
    ):
        raise HTTPException(
            409, "Cambió el guion, el encargo o el ensayo ya se decidió."
        )
    return row


@router.post("/apply")
def apply(request: Apply, project=Depends(owned), db: Session = Depends(get_db)):
    scripts.editor(db, project.id, lock=True)
    pages = state_for(db, project.id, request.base_revision)["screenplays"]
    row = pending(db, project, pages, request.base_revision, request.id, lock=True)
    d = row.payload
    i = d["scene"]
    base = (
        d["original"]
        if not request.option
        else d["options"][request.option - 1]["texto"]
    )
    text = request.edited if request.edited is not None else base
    manual = text not in [d["original"], *(item["texto"] for item in d["options"])]
    if request.edited is not None and text != base and not manual:
        raise HTTPException(422, "Elegí directamente la opción que querés guardar.")
    revision = request.base_revision
    sid = pages[i].get("scene_id")
    if text != d["original"]:
        brief = editorial.get_brief(db, project)
        if not brief.interventions:
            raise HTTPException(409, "Las intervenciones están desactivadas.")
        new = replacement(pages, brief, i, d["start"], d["original"], text)
        updated = list(pages)
        updated[i] = {**pages[i], "content": new}
        note = dict(ensayo=row.id, opcion=request.option, scene=sid)
        if manual:
            note.update(baseline=base, replacement=text)
        pd = scripts.save(
            db,
            project.id,
            updated,
            base=request.base_revision,
            origin="rehearsal-manual" if manual else "rehearsal",
            note=note,
        )
        revision = pd.content["revision"]
    row.payload = {
        **d,
        "decision": dict(
            scene=sid,
            text=text,
            manual=manual,
            revision=revision,
            option=request.option,
        ),
    }
    db.commit()
    return dict(revision=revision, manual=manual)


@router.post("/learn")
def learn(req: Learn, project=Depends(owned), db: Session = Depends(get_db)):
    scripts.editor(db, project.id, lock=True)
    state = state_for(db, project.id, req.base_revision)
    if (
        not editorial.get_brief(db, project).memory
        or req.signal not in treatments.SIGNALS
    ):
        raise HTTPException(422, "Elegí un criterio y activá la memoria.")
    change = next(
        (
            x
            for x in edit_memory.candidates(db, project.id, state)
            if x["key"] == req.key
        ),
        None,
    )
    if not change or any(
        r.payload["key"] == req.key
        for r in scripts.records(db, project.id, "edit_signal")
    ):
        raise HTTPException(409, "Corrección inexistente o ya guardada.")
    previous, current = len(change["before"].split()), len(change["after"].split())
    operation = (
        "Condensar"
        if current < previous
        else "Dar espacio a la acción"
        if current > previous
        else "Reformular"
    )
    db.add(
        WriterRecord(
            project_id=project.id,
            kind="edit_signal",
            payload={
                **change,
                "scope": req.scope,
                "signal": req.signal,
                "operation": operation,
            },
        )
    )
    db.commit()
    return {"ok": True}


@router.post("/forget")
def forget(req: Remove, project=Depends(owned), db: Session = Depends(get_db)):
    row = (
        db.query(WriterRecord)
        .join(Project, Project.id == WriterRecord.project_id)
        .filter(
            WriterRecord.id == req.id,
            WriterRecord.kind == "edit_signal",
            Project.owner_id == project.owner_id,
        )
        .first()
    )
    if not row or (
        str(row.project_id) != str(project.id) and row.payload["scope"] != "account"
    ):
        raise HTTPException(404, "Criterio inexistente.")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/find")
async def find(req: Find, project=Depends(owned), db: Session = Depends(get_db)):
    pages = scripts.current(db, project.id).get("screenplays", [])
    brief = editorial.get_brief(db, project)
    refs = {
        "Biblia": build_bible_context(db, project),
        "Encargo": brief.facts,
        "Referencias": brief.references,
    }
    hits = stage.find_evidence(pages, refs, req.query)
    if req.semantic:
        # The model proposes search terms only. Never quote model-generated text as a line.
        try:
            data = await stage.structured(
                "Expandí esta búsqueda con hasta cinco sinónimos o acciones observables relacionadas en el mismo idioma. Solo JSON con clave terminos, lista de strings.",
                {"busqueda": req.query},
                maximum=1000,
            )
            seen = {(h["tipo"], h["origen"], h["linea"]) for h in hits}
            for term in data.get("terminos", [])[:5]:
                if isinstance(term, str) and term.strip():
                    for h in stage.find_evidence(pages, refs, term, limit=4):
                        key = h["tipo"], h["origen"], h["linea"]
                        if key not in seen:
                            hits.append(dict(h, via=term))
                            seen.add(key)
        except Exception as exc:
            raise HTTPException(
                502, "No se pudo ampliar. Probá la búsqueda local."
            ) from exc
    return hits[:24]


@router.post("/disposition")
def disposition(
    req: Disposition, project=Depends(owned), db: Session = Depends(get_db)
):
    scripts.editor(db, project.id, lock=True)
    state = state_for(db, project.id, req.base_revision)
    row = scripts.records(db, project.id, "reading").filter_by(id=req.reading).first()
    if not row or row.payload["revision"] != req.base_revision:
        raise HTTPException(409, "Lectura de otra versión.")
    changes = row.payload["answer"]["cambios"]
    if req.change >= len(changes):
        raise HTTPException(422, "Selección inexistente.")
    change = changes[req.change]
    i = change["escena"] - 1
    body = state["screenplays"][i]["content"]
    db.add(
        WriterRecord(
            project_id=project.id,
            kind="disposition",
            payload=dict(
                kind=req.kind,
                index=i,
                hash=scripts.digest(body),
                quote=change["antes"],
                reading=row.id,
            ),
        )
    )
    db.commit()
    return {"ok": True}


@router.post("/compare")
async def compare(req: Apply, project=Depends(owned), db: Session = Depends(get_db)):
    """Fresh reads of a proposed replacement against the original. Neither read can apply it."""
    from ...services.blind_pairs import compare as read_pair

    pages = state_for(db, project.id, req.base_revision)["screenplays"]
    d = pending(db, project, pages, req.base_revision, req.id).payload
    i = d["scene"]
    proposed = (
        req.edited
        if req.edited is not None
        else (d["options"][req.option - 1]["texto"] if req.option else d["original"])
    )
    if proposed.strip() == d["original"].strip():
        raise HTTPException(422, "Elegí una versión diferente.")
    replacement(
        pages, editorial.get_brief(db, project), i, d["start"], d["original"], proposed
    )
    left, right = window(pages, i, d["start"], d["original"])
    try:
        return await read_pair(
            [d["original"], proposed],
            dict(formato="Fragmento", antes=left[-2600:], despues=right[:2600]),
        )
    except BudgetExceeded as exc:
        raise HTTPException(409, "Se alcanzó el presupuesto de Writer.") from exc
    except Exception as exc:
        raise HTTPException(502, "No se pudieron completar las dos lecturas.") from exc
