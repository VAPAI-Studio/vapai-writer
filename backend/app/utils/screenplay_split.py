"""Split raw screenplay text into scenes by INT./EXT. sluglines.

Server-side equivalent of the frontend's splitByHeadings (Phase 54, D-54-03).
Shared by the MCP screenplay_write tool and the REST screenplay file import —
both must produce identical scene lists for the same text.
"""

import re
import unicodedata

# Matches an INT./EXT. scene heading (slugline) at the start of a line.
_HEADING_RE = re.compile(r"^\s*(?:INT\.?/?EXT|EXT\.?/?INT|INT|EXT|I/E|E/I)(?:\.|\s)", re.IGNORECASE)


def split_by_headings(text: str) -> list:
    """Split a hand-written screenplay into scenes by INT./EXT. sluglines.

    Each slugline starts a new scene; no-heading text becomes a single
    "Untitled" scene so nothing is lost. Returns [{title, content,
    episode_index}]. Title is the slugline; content is the body after it.
    """
    text = text or ""
    if not text.strip():
        return []

    scenes = []
    cur_title = None
    cur_body: list = []

    def _flush():
        if cur_title is None and not any(l.strip() for l in cur_body):
            return
        title = cur_title if cur_title is not None else "Untitled"
        scenes.append({"title": title, "content": "\n".join(cur_body).strip("\n")})

    for line in text.splitlines():
        if _HEADING_RE.match(line):
            _flush()
            cur_title = line.strip()
            cur_body = []
        else:
            cur_body.append(line)
    _flush()

    for i, s in enumerate(scenes):
        s["episode_index"] = i
    return scenes

def render_scene(scene: dict) -> str:
    title = (scene.get("title") or "").strip()
    body = (scene.get("content") or "").replace("\r\n", "\n").strip("\n")
    if _HEADING_RE.match(title) and body.split("\n", 1)[0].strip() != title:
        return (title + "\n\n" + body).rstrip("\n")
    return body


def render_document(scenes: list) -> str:
    return "\n\n".join(render_scene(scene) for scene in scenes)


# Only applied to generated drafts. Imported and hand-edited Fountain is literal.
_CONTINUOUS = {"continuo", "continua", "continuacion", "continuous", "sigue", "sin corte", "cont.", "cont'd", "mismo momento"}
_NEW_TIME = re.compile(
    r"\b(?:despues|antes|mas tarde|siguiente|otro dia|otra noche|later|earlier|next|flashback|flashforward|elipsis)\b"
)
_TRANSITION = re.compile(
    r"^(?:>{1,2}|(?:corte|fundido|disolvencia|cut to|fade|dissolve|salto temporal|flashback|montaje)\b)",
    re.I,
)


def _fold(line):
    return "".join(c for c in unicodedata.normalize("NFD", line.casefold()) if not unicodedata.combining(c))


def _slug(line):
    clean = " ".join(_fold(line.replace("—", "-").replace("–", "-")).split())
    clean = re.sub(r"\s+\((?:cont\.|continua|continuo|continuacion|continuous|cont'd)\)$", "", clean)
    place, sep, time = clean.rpartition(" - ")
    if not sep or not place or not time or _NEW_TIME.search(clean):
        return None
    return place, time


def clean_generated_headings(pages, *, positions=None, protected="", only=None):
    """Keep one slug per continuous action while retaining all outline slots and IDs.

    Elisions, real transitions, gaps in the selection, and uncertain headings
    break the chain. Never suppress the only text of a generated slot.
    """
    result = []
    current = None
    previous = None
    for i, page in enumerate(pages):
        number = positions[i] if positions else i + 1
        if previous is None or number != previous + 1:
            current = None
        previous = number
        if page.get("error") or not page.get("content", "").strip():
            result.append(page)
            current = None
            continue
        editable = only is None or i in only
        has_prior_slug = current is not None
        lines = render_scene(page).splitlines()
        kept = []
        changed = False
        for line in lines:
            text = line.strip()
            if _TRANSITION.match(text) or (text.isupper() and _NEW_TIME.search(_fold(text))):
                current = None
            if _HEADING_RE.match(text):
                slug = _slug(text)
                if (
                    editable and current and slug and slug[0] == current[0]
                    and (slug[1] == current[1] or slug[1] in _CONTINUOUS)
                    and text not in protected
                ):
                    changed = True
                    continue
                current = slug
            if not text and changed and (not kept or not kept[-1].strip()):
                continue
            kept.append(line)
        if editable:
            if changed and any(s.strip() and not _HEADING_RE.match(s) for s in kept):
                body = "\n".join(kept).strip("\n")
                title = page.get("title", "")
                if _HEADING_RE.match(title) and not body.startswith(title):
                    title = ""
                page = {**page, "content": body, "title": title}
            if has_prior_slug and not _HEADING_RE.match(render_scene(page)):
                page = {**page, "continues_previous": True}
            elif page.get("continues_previous"):
                page = {k: v for k, v in page.items() if k != "continues_previous"}
        result.append(page)
    return result
