"""Bibliographic index and original editorial exercises. No book text stored here."""

import re
import unicodedata

HEADERS = {
    "occupation": "SOURCES OF FRICTION",
    "urban": "POSSIBLE SOURCES OF CONFLICT",
    "rural": "POSSIBLE SOURCES OF CONFLICT",
    "amplifiers": "PHYSICAL SIGNALS:",
    "wound": "FALSE BELIEFS THAT COULD BE EMBRACED",
    "negative": "OVERCOMING THIS TRAIT AS A MAJOR FLAW",
    "positive": "ASSOCIATED BEHAVIORS:",
    "conflict": "MINOR COMPLICATIONS",
    "emotion": "ACUTE OR LONG-TERM RESPONSES FOR THIS EMOTION:",
}
ALIASES = {
    "ice cream parlor": ["heladería"],
    "locker room": ["vestuario", "camarín"],
    "bus": ["ómnibus", "colectivo"],
    "city bus": ["ómnibus"],
    "bus station": ["terminal de ómnibus"],
    "small business owner": ["dueña de comercio", "comerciante"],
    "beach": ["playa"],
    "garage": ["garaje"],
    "nurse": ["enfermera", "enfermero"],
    "taxi": ["taxi"],
    "hardware store": ["ferretería"],
    "hunger": ["hambre"],
    "exhaustion": ["agotamiento"],
    "restaurant": ["restaurante"],
    "school bus": ["ómnibus escolar"],
    "hospital": ["hospital"],
}


def norm(s):
    return " ".join(
        re.findall(
            r"[a-z0-9]+", unicodedata.normalize("NFKD", s.casefold()).encode("ascii", "ignore").decode()
        )
    )


def index_entries(title, pages):
    family = next((key for key in HEADERS if key in norm(title).split()), None)
    if not family or not ("thesaurus" in norm(title) or family == "amplifiers"):
        return []
    result = []
    for chapter in pages:
        name = chapter.get("chapter_title", "")
        if (
            HEADERS[family] not in chapter["text"].splitlines()
            or name.upper().startswith("OCCUPATION:")
            or name.upper().endswith("SAMPLE")
            or not name
            or not chapter.get("location")
        ):
            continue
        result.append(
            {
                "title": name,
                "location": chapter["location"],
                "family": family,
                "aliases": ALIASES.get(norm(name), []),
            }
        )
    return result


def find(entries, query):
    words = " " + norm(query) + " "
    return [
        e
        for e in entries
        if any(" " + norm(term) + " " in words for term in [e["title"], *e["aliases"]])
    ]


def exercise_for(entry):
    """Original prompts by family, independent of the wording of an entry."""
    return {
        "occupation": "¿Qué detecta antes por su oficio? Mostralo en una acción y verificá la práctica local.",
        "amplifiers": "Si la presión física ya existe, buscá una rutina que falle por ella. Evitá sumar síntomas.",
        "conflict": "Buscá dos decisiones posibles con costos distintos. ¿Cuál deja una consecuencia visible?",
        "wound": "Probá qué interpretación del pasado modifica una decisión presente. Evitá diagnosticar al personaje.",
        "emotion": "Buscá qué hace el personaje para ocultarlo frente a esa persona. Evitá enumerar gestos.",
        "negative": "¿Cuándo lo que le sirve en privado le cuesta algo en público?",
        "positive": "Probá una situación en que sostener esa cualidad obliga a perder algo.",
    }.get(entry["family"], "¿Qué regla del lugar obliga a actuar de otra forma? Verificá país y época.")
