"""One transaction boundary for screenplay changes. Callers authorize and commit."""

import hashlib
import json
import re
import uuid

from fastapi import HTTPException
from ..models.database import Project, PhaseData, ScreenplayContent, WriterRecord
from ..utils.screenplay_split import render_document


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def editor(db, pid, lock=False):
    if lock:
        db.query(Project.id).filter_by(id=str(pid)).with_for_update().one()
    return (
        db.query(PhaseData)
        .filter_by(project_id=str(pid), phase="write", subsection_key="screenplay_editor")
        .populate_existing()
        .first()
    )


def current(db, pid):
    pd = editor(db, pid)
    return (pd.content or {}) if pd else {}


def records(db, pid, kind):
    return db.query(WriterRecord).filter_by(project_id=str(pid), kind=kind)


def active_rows(db, pid):
    return (
        db.query(ScreenplayContent)
        .filter_by(project_id=str(pid))
        .order_by(ScreenplayContent.created_at.desc(), ScreenplayContent.id.desc())
        .all()
    )


def row_scenes(rows):
    scenes = {}
    for row in rows:
        data = row.formatted_content or {}
        index = data.get("episode_index")
        if (
            type(index) is int
            and index >= 0
            and (row.content or render_document([{**data, "content": ""}]).strip())
        ):
            scenes.setdefault(index, {**data, "content": row.content})
    return [scenes[i] for i in sorted(scenes)]


def legacy_conflict(db, pid, state):
    if state.get("revision"):
        return []
    rows = active_rows(db, pid)
    actual = row_scenes(rows)
    if len(rows) != len(actual) or (
        rows and render_document(state.get("screenplays", actual)) != render_document(actual)
    ):
        return [
            {"id": str(row.id), "content": row.content, "data": row.formatted_content} for row in rows
        ]
    return []


def read_document(db, pid, verify=False):
    pd = editor(db, pid, lock=verify)
    state = (pd.content or {}) if pd else {}
    pages = state.get("screenplays")
    if pages is None:
        pages = row_scenes(active_rows(db, pid))
    if verify:
        validate(pages)
        rows = active_rows(db, pid)
        if (rows or state.get("revision")) and (
            len(rows) != len(pages) or render_document(row_scenes(rows)) != render_document(pages)
        ):
            raise HTTPException(
                409, "El editor y las filas guardadas difieren. Revisá el historial antes de enviar."
            )
        if pages and (not state.get("revision") or state.get("approved_revision") != state["revision"]):
            raise HTTPException(409, "Aprobá esta revisión antes de enviarla a Studio.")
        if pages:
            approved = records(db, pid, "revision").filter_by(id=state["revision"]).first()
            if not approved or approved.payload.get("hash") != digest(pages):
                raise HTTPException(409, "Las páginas difieren de la revisión aprobada.")
    return render_document(pages)


def validate(scenes, generated=False):
    if not isinstance(scenes, list) or (generated and not scenes):
        raise HTTPException(422, "Faltan escenas.")
    seen = set()
    for n, item in enumerate(scenes):
        if not isinstance(item, dict):
            raise HTTPException(422, f"Escena inválida {n + 1}")
        text = item.get("content")
        if (
            item.get("error")
            or item.get("finish_reason") in ("length", "max_tokens")
            or not isinstance(text, str)
            or not isinstance(item.get("title", ""), str)
            or (not text.strip() and (generated or not render_document([item]).strip()))
            or re.search(r"(?im)^\s*\[(?:generation failed|json parse error|error generating)", text)
        ):
            raise HTTPException(422, f"Escena {n + 1} incompleta. Reintentá la generación.")
        for key in ("scene_id", "source_id", "episode_index"):
            value = item.get(key)
            if value is None:
                continue
            valid = (
                type(value) is int and value >= 0
                if key == "episode_index"
                else isinstance(value, str) and 0 < len(value) <= 100
            )
            if not valid or (key, value) in seen:
                raise HTTPException(422, f"Identificador de escena inválido o repetido ({key}).")
            seen.add((key, value))


def match_import(pages, before):
    """Preserve links through a plain-text edit when the match is unambiguous."""
    from ..utils.screenplay_split import render_scene, split_by_headings

    from collections import Counter, defaultdict

    result = [dict(p) for p in pages]

    def keys(p):
        text = render_scene(p).strip()
        parsed = split_by_headings(text)
        part = parsed[0] if len(parsed) == 1 else {}
        return (text, part.get("content"), part.get("title"))

    old = [keys(p) for p in before]
    new = [keys(p) for p in pages]
    taken, paired = set(), set()
    for field in range(3):
        available = defaultdict(list)
        for j, item in enumerate(old):
            if j not in taken:
                available[item[field]].append(j)
        counts = Counter(k[field] for k in new)
        for i, page in enumerate(result):
            key = new[i][field]
            if i in paired or not key or counts[key] != 1 or len(available[key]) != 1:
                continue
            j = available[key][0]
            taken.add(j)
            paired.add(i)
            match = before[j]
            if field == 0:
                result[i] = {**match, "episode_index": i}
            else:
                page.update({k: match[k] for k in ("source_id", "scene_id") if match.get(k)})
    return result


def merge_selection(old, scenes, order):
    """Replace only linked slots. Never guess links to an unrelated imported script."""
    linked = {s.get("source_id"): s for s in old if s.get("source_id")}
    if old and not linked:
        raise HTTPException(
            409,
            "Este guion no tiene vínculos con la escaleta. Trabajá sobre la página o generá una versión completa.",
        )
    if any(key not in order for key in linked) or (linked and len(linked) != len(old)):
        raise HTTPException(409, "Hay escenas sin vínculo o una escaleta modificada.")
    for page in scenes:
        key = page["source_id"]
        prev = linked.get(key, {})
        linked[key] = {**page, "scene_id": prev.get("scene_id")}
    return [{**linked[key], "episode_index": i} for i, key in enumerate(k for k in order if k in linked)]


def save(db, pid, scenes, *, base=None, generated=False, origin="editor", synopsis=None, note=None):
    from ..api.endpoints.phase_data import (
        _mark_breakdown_stale,
        _mark_shotlist_stale,
        _mark_episode_summary_stale,
    )

    validate(scenes, generated)
    pid = str(pid)
    pd = editor(db, pid, lock=True)
    if not pd:
        pd = PhaseData(project_id=pid, phase="write", subsection_key="screenplay_editor", content={})
        db.add(pd)
        db.flush()
    state = dict(pd.content or {})
    revision = state.get("revision", "")
    rows = active_rows(db, pid)
    prior = state.get("screenplays", row_scenes(rows))
    if not revision and (prior or rows):
        revision = str(uuid.uuid4())
        db.add(
            WriterRecord(
                project_id=pid,
                kind="revision",
                id=revision,
                payload={
                    "screenplays": prior,
                    "origin": "legacy",
                    "hash": digest(prior),
                    "legacy_rows": [
                        {"id": str(r.id), "content": r.content, "data": r.formatted_content}
                        for r in rows
                    ],
                },
            )
        )
    existing = {v.get("source_id"): v.get("scene_id") for v in prior if v.get("source_id")}
    pages = []
    for i, s in enumerate(scenes):
        sid = s.get("scene_id") or existing.get(s.get("source_id"))
        if not sid and i < len(prior) and s.get("content") == prior[i].get("content"):
            sid = prior[i].get("scene_id")
        pages.append({**s, "episode_index": i, "scene_id": sid or str(uuid.uuid4())})
    validate(pages, generated)
    if (
        pages == prior
        and state.get("revision")
        and len(rows) == len(pages)
        and row_scenes(rows) == pages
        and not note
    ):
        return pd
    if base is not None and base != state.get("revision", ""):
        raise HTTPException(
            409, "El guion cambió en otra sesión. Conservá tu borrador y compará las versiones."
        )
    rid = str(uuid.uuid4())
    payload = {
        "screenplays": pages,
        "origin": origin,
        "parent": revision,
        "hash": digest(pages),
        "note": note,
    }
    db.add(WriterRecord(id=rid, project_id=pid, kind="revision", payload=payload))
    state.update(screenplays=pages, revision=rid, synopsis_stale=True)
    if synopsis is not None:
        state["synopsis"] = synopsis
    pd.content = state
    for row in rows:
        db.delete(row)
    db.flush()
    for page in pages:
        db.add(ScreenplayContent(project_id=pid, content=page["content"], formatted_content=page))
    _mark_breakdown_stale(db, pid)
    _mark_shotlist_stale(db, pid)
    _mark_episode_summary_stale(db, pid)
    db.flush()
    return pd


def begin_delivery(db, project, destination, body):
    key = digest([str(project.id), destination, body])
    record = records(db, project.id, "delivery").filter_by(id=key).first()
    if record:
        if "result" in record.payload:
            return record, record.payload["result"]
        raise HTTPException(409, "Envío pendiente de conciliación. Verificá Studio antes de reintentar.")
    record = WriterRecord(
        id=key,
        project_id=str(project.id),
        kind="delivery",
        payload={
            "destination": destination,
            "hash": digest(body),
            "revision": current(db, project.id).get("revision"),
        },
    )
    db.add(record)
    from sqlalchemy.exc import IntegrityError

    try:
        db.commit()  # durable before the remote call, including lost responses
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ya hay un envío en curso.")
    return record, None


def derived_pages(db, pid, rows):
    """Preserve legacy records when an editor was never created."""
    from ..utils.screenplay_split import render_scene

    state = current(db, pid)
    if "screenplays" in state:
        validate(state["screenplays"])
        return [render_scene(s) for s in state["screenplays"]]
    return [r.content for r in rows if r.content]


def assert_revision(db, pid, revision):
    pd = editor(db, pid, lock=True)
    if (pd.content if pd else {}).get("revision") != revision:
        raise HTTPException(
            409, "El guion cambió durante el análisis. Volvé a generar desde la revisión vigente."
        )
