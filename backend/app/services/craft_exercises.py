"""Original Writer exercises indexed by a matching book and concept, never quoted text."""

# (symptom, question, trial, exception)
SHORT = "Writing Short Films"
SERIES = "Writing the TV Drama Series"
PILOT = "Writing the Pilot: Creating the Series"
COMEDY = "The Serious Guide to Joke Writing"
EXERCISES = {
    (SHORT, "Surprise as Narrative Tool"): (
        "Un hallazgo se da por supuesto",
        "¿Qué vio el público antes y qué acaba de cambiar de sentido?",
        "Dejá que el personaje ponga a prueba una hipótesis con lo que tiene a mano.",
        "No conviertas una duda deliberada en una demostración.",
    ),
    (SHORT, "The Strong Ending / Aesthetic Emotion"): (
        "La resolución se explica dos veces",
        "¿Qué alcanza a percibirse si se corta una línea antes?",
        "Probá terminar con una tarea habitual que ahora produzca otro resultado.",
        "Conservá una última frase pedida o una incertidumbre deliberada.",
    ),
    (SHORT, "Want, Why, and Need (Character Motivation Triad)"): (
        "La elección parece impuesta",
        "¿Qué quería obtener y qué le costaría seguir intentándolo?",
        "Hacé que se le ofrezca lo que pidió cuando ya puede reconocer su precio.",
        "Evitá explicar la necesidad en diálogo.",
    ),
    ("Writing the Short Film", "Simple Plot Line via Escalating Obstacles"): (
        "La presión repite el mismo incidente",
        "¿La segunda maniobra resulta necesaria por culpa de la primera?",
        "Dejá que un intento de aliviar el obstáculo le quite una opción física.",
        "No agregues una dificultad nueva si alcanza con explotar la existente.",
    ),
    (SHORT, "Setting as Dramatic Tool"): (
        "El lugar es intercambiable",
        "¿Qué regla del lugar restringe la acción?",
        "Probá que un precio visible desmienta una frase.",
        "Si distrae del rostro, quitá el detalle.",
    ),
    (SHORT, "On-the-Nose Dialogue Correction"): (
        "El diálogo explica lo ya visible",
        "¿Qué sabe el espectador antes de la frase?",
        "Quitá una explicación y releé.",
        "Guardá la confesión directa que rompe un patrón de evasión.",
    ),
    (SHORT, "Business (Character Action)"): (
        "La emoción solo se enuncia",
        "¿Qué tarea cotidiana ya no le sale?",
        "Probá una interrupción de la tarea.",
        "Una pausa puede bastar.",
    ),
    (SHORT, "Cause-and-Effect Plotting in the Middle"): (
        "Dos escenas intercambiables",
        "¿Qué consecuencia conecta ambas?",
        "Hacé que una elección obligue a la segunda escena.",
        "Una asociación poética puede sostener el corte.",
    ),
    (SHORT, "Major & Minor Revelations"): (
        "El misterio se agota",
        "¿Qué dato cambia lo que creímos ver?",
        "Retrasá una sola pista.",
        "No sacrifiques la orientación del espectador.",
    ),
    (SHORT, "The Set-Up (Essential-Only Exposition)"): (
        "Arranque lento",
        "¿Cuándo empieza la decisión?",
        "Leé desde la segunda acción.",
        "Conservá la imagen que prepara el cierre.",
    ),
    (SHORT, "Antagonist as Committed Opponent"): (
        "Oposición mecánica",
        "¿Qué intenta proteger el otro?",
        "Dale una razón convincente para negarse.",
        "El obstáculo puede ser impersonal.",
    ),
    (SHORT, "Needs vs. Wants Through Subtext"): (
        "El objetivo declarado explica todo",
        "¿Qué evita pedir?",
        "Probá que pida otra cosa.",
        "La franqueza puede ser el punto de llegada.",
    ),
    (SERIES, "Hearing Voices / Character Authenticity"): (
        "Voces intercambiables",
        "¿Quién responde con favores y quién con cifras?",
        "Tapá los nombres y compará las tácticas.",
        "Una imitación deliberada puede importar.",
    ),
    (SERIES, "Continuing Cast Must Drive the Story"): (
        "Un invitado resuelve todo",
        "¿Qué costo acepta el protagonista?",
        "Trasladá la decisión al elenco regular.",
        "Un episodio especial puede cambiar de protagonista.",
    ),
    (SERIES, "Episode Grid Method"): (
        "Una trama desaparece",
        "¿Qué cambió durante la ausencia?",
        "Ordená entradas y salidas por trama.",
        "La ausencia puede crear expectativa.",
    ),
    (SERIES, "Engage Scenes Close to the Conflict"): (
        "El encuentro tarda en empezar",
        "¿Qué saludo puede perderse?",
        "Entrá en la primera objeción.",
        "El saludo puede esconder la agresión.",
    ),
    (SERIES, "Revising vs. Rewriting"): (
        "Una nota menor destruye la voz",
        "¿Alcanza con cambiar un verbo?",
        "Compará una línea y una versión libre.",
        "Volvé a la estructura si falla la premisa.",
    ),
    (PILOT, "Movie Questions vs. Series Questions"): (
        "El episodio agota la serie",
        "¿Qué pregunta sobrevive?",
        "Separá lo que cierra hoy de lo que sigue.",
        "Un capítulo autoconclusivo puede cerrar ambas.",
    ),
    (PILOT, "Externalizing Internal Conflict"): (
        "Una acotación describe pensamientos",
        "¿Qué decisión se puede ver?",
        "Probá dos usos opuestos del mismo objeto.",
        "La voz en off puede contradecir la imagen.",
    ),
    (PILOT, "The Unrepeatable Hook Problem"): (
        "La premisa solo sirve una vez",
        "¿Qué presión puede regresar de otra forma?",
        "Ensayá la segunda entrega.",
        "Una miniserie puede depender de un hecho único.",
    ),
    (COMEDY, "Vocalization Principle"): (
        "El chiste se entiende pero tropieza",
        "¿Dónde se queda sin aire?",
        "Probá en voz alta dos órdenes de palabras.",
        "El tropiezo puede ser el chiste.",
    ),
    (COMEDY, "Character-Driven Pun Delivery"): (
        "Cualquiera podría decir el remate",
        "¿Quién arriesga algo al decirlo?",
        "Vinculá el juego verbal a una necesidad.",
        "Un coro puede compartir el remate.",
    ),
    (COMEDY, "No Single 'Right' Punchline"): (
        "Remate previsible",
        "¿Qué otro sentido habilita la premisa?",
        "Probá una salida física y otra verbal.",
        "Evitá prolongar un final que ya funciona.",
    ),
    ("Comedy Writing for Late-Night TV", "Joke Maximizer #9: Get Specific"): (
        "Chiste genérico",
        "¿Qué detalle reconoce este público?",
        "Probá una referencia local pertinente.",
        "Evitá una referencia que exija explicación.",
    ),
}


def enrich(card):
    for (book, name), exercise in EXERCISES.items():
        if card["name"] == name and (card["source"] == book or card["source"].startswith(book + " (")):
            symptom, question, trial, exception = exercise
            card["exercise"] = {
                "symptom": symptom,
                "question": question,
                "trial": trial,
                "exception": exception,
            }
            card["questions"] = [question, trial, exception]
            break
    return card
