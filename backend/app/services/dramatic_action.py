"""Action on the page. A model's diagnosis is usable only with a local quotation."""

ACTION_RULE = """Trace the action as an audience member without access to the outline.
For a discovery, give us something specific to see or hear that rules out a plausible alternative.
If the discovery concerns earlier events, establish the link to them. Separate what each person knows
from what the audience knows. Preserve deliberate uncertainty, concealment and reveal timing.
Stage pressure through changes in behavior, position, access or bargaining power. Track who controls
what, who can still refuse and why anyone yields. Test the order of events against the physical space.
For a costly choice, let an observable trigger explain why this person acts now. An accident can raise
the stakes but must not decide a dilemma promised to the character. Let us witness the price paid.
Use only relevant beats. Keep pauses, mystery, and the author's intended outcome and point of view."""

IMAGE_RULE = """Look for the first sound, image or line that lets the audience feel what has changed.
If returning to an earlier gesture, make the difference legible. Avoid obligatory callbacks, explanatory
buttons and additional endings. Preserve any required cut, open ending, final line or cliffhanger."""

ACTION_TASK = (
    "Reconstruí solo lo observable. Ante un descubrimiento, ¿qué ve u oye cada uno que descarta otra "
    "explicación y vincula el pasado si corresponde? Para una decisión, ¿qué acción cambia las opciones "
    "justo ahora, quién aún puede negarse y qué pierde al elegir? Verificá espacio, objetos y orden. "
    "¿Qué cambia de sentido con el último gesto, imagen o sonido? Respetá silencios, ambigüedad y cortes pedidos."
)
REVIEW_TASK = (
    ACTION_TASK
    + " Si hay un salto, citá el instante preciso y probá resolverlo en acción con el mínimo cambio."
)

AXES = {
    "discovery": "Descubrimiento",
    "decision": "Decisión y costo",
    "last_image": "Última imagen o sonido",
}


def quote_span(text, quote):
    """Return a span in whitespace-normalized text. Never use fuzzy matching."""
    if not isinstance(quote, str) or not quote.strip() or len(quote) > 500:
        return None
    text = " ".join(text.split())
    quote = " ".join(quote.split())
    start = text.find(quote)
    if start < 0 or text.find(quote, start + 1) >= 0:
        return None
    return start, start + len(quote)


def instructions(final):
    axes = list(AXES) if final else ["discovery", "decision"]
    return (
        ACTION_RULE
        + ("\n" + IMAGE_RULE if final else "")
        + "\nIn action_checks, check only "
        + ", ".join(axes)
        + """. Use null for inapplicable checks, deliberate ambiguity, or a beat belonging to another scene.
For each relevant check provide {"status":"earned" or "gap", "cause":"", "anchor":"", "note":""}.
Anchor the discovery, choice or final image in one short unique verbatim quote from THIS scene.
In cause, quote a separate earlier clue, trigger or setup on this page when present. Otherwise use "".
If evidence is missing, anchor the leap itself. Never copy from the outline, other pages or author notes.
Use gap only for a concrete missing link, contradiction or redundant explanation. Lack of a visual echo
alone is not a gap. If a prior scene earned the beat, respect it. Give one short specific observation
in the screenplay language. If a link is missing suggest a playable repair that preserves the outcome."""
    )


def verified_checks(raw, text, final):
    if not isinstance(raw, dict):
        return {}
    result = {}
    for key, label in AXES.items():
        item = raw.get(key)
        if not isinstance(item, dict) or (key == "last_image" and not final):
            continue
        anchor = item.get("anchor")
        cause = item.get("cause", "")
        note = item.get("note")
        status = item.get("status")
        location = quote_span(text, anchor)
        start = quote_span(text, cause)
        if (
            not location
            or not isinstance(cause, str)
            or (cause and (not start or start[1] > location[0]))
            or status not in ("earned", "gap")
            or not isinstance(note, str)
            or not note.strip()
        ):
            continue
        result[key] = dict(
            label=label,
            status=status,
            cause=cause,
            anchor=anchor,
            note=note.strip()[:500],
        )
    return result


def improved(before, after):
    """A second read must confirm each fix without losing a previously earned beat."""
    if not after:
        return False
    checked = after.get("action_checks", {})
    if any(f["status"] == "gap" for f in checked.values()):
        return False
    if any(
        checked.get(k, {}).get("status") != "earned"
        for k in before.get("action_checks", {})
    ):
        return False
    if (before.get("closure") or 0) >= 4 and (after.get("closure") or 0) < 4:
        return False
    return True
