# Qué tomaría de GitHub para VAPAI Writer

**Recomiendo empezar por una herramienta para ensayar el momento que todavía no funciona.** Cuando cinco textos se parecen, hace falta poder cambiar la causa del conflicto, la información disponible o el precio de la decisión sin perder lo que ya gusta de la escena.

Revisé código, pruebas y estructuras de datos de repositorios públicos. Los enlaces apuntan a las revisiones consultadas. No ejecuté esos proyectos ni comparé la calidad de sus guiones. Las propuestas para Writer son adaptaciones editoriales propias. AVA Guion queda fuera de esta comparación.

## 1. El problema que vimos en la prueba

En *Lo tuyo, lo mío* las cinco primeras propuestas presentaban muy pronto a la pareja, la taza y el cadáver. Buena parte de esa coincidencia la exige la consigna. La oportunidad de diferenciarlas aparece cuando ella necesita comprobar que su marido también estaba detrás de los encargos anteriores.

Una verificación útil sería tapar la sinopsis y preguntar qué permite deducir cada acción.

| Momento | Lo que ya puede saber el público | Lo que todavía queda por demostrar |
|---|---|---|
| Rubén aparece con el café | Estaba en el departamento | Quién mató y quién encargó las limpiezas |
| El celular de Rubén suena cuando Marta escribe al contacto de siempre | Puede ser el destinatario | Que el sonido haya sido respuesta a ese mensaje |
| Marta manda un punto y vuelve a sonar | La hipótesis del destinatario gana fuerza | Qué papel tuvo él en los asesinatos |
| Rubén menciona un encargo anterior y reconoce qué hizo | Se conecta el hallazgo con trabajos concretos | Por qué ella aceptaría o rompería el trato |

El valor de esta lectura es que permite ubicar el arreglo. Agregar más diálogo al final difícilmente repare la primera deducción.

## 2. Once implementaciones y qué aprovecharía

### La escena y la decisión

| Referencia | Qué encontré en la implementación | Adaptación para Writer |
|---|---|---|
| [Novel Studio · prueba de visibilidad](https://github.com/Xiaoyangy/novel-studio/blob/ed04a106f665f456246af3c4414ba62992a2a1d1/internal/agents/character_observation_view_test.go#L42-L124) | Comprueba que ciertas verdades de autor, secretos y referencias reservadas queden fuera de la información de los personajes. También prueba que se conserven las pistas públicas. | Separar lo que sabe cada personaje de lo que sabe el espectador. Una prueba negativa borraría la segunda notificación para comprobar qué se pierde. |
| [Sabre · planificación narrativa](https://github.com/sgware/sabre/blob/73a128123b10a57843068b69d0b0e0601f37488a/src/main/java/edu/uky/cs/nil/sabre/prog/ExplanationFirstSearch.java#L13-L32) | Su estrategia de búsqueda exige una explicación de la acción para cada personaje que tiene que aceptarla antes de continuar. Es un planificador formal. | Antes de que Raúl pague dos honorarios, probar qué le costaría negarse. Si puede esperar o irse gratis, hay que rehacer la negociación. Las decisiones irracionales también pueden ser creíbles. |
| [Drama Skills · ficha de acción](https://github.com/godman9527/drama-skills-/blob/adab39cdfa001f272f03bbcf4e68ed005a43d8b6/skills/short-drama-write/assets/beats.jsonl#L1) | La plantilla vincula objetivo, oposición, acción observable, resultado, cambios de estado y relaciones entre preparación y pago. Es un formato de datos. | Conservar los momentos internos de una escena sin convertir cada uno en un encabezado. Poder señalar que un gesto prepara otro dos minutos después. |
| [Dramatron · reescritura por nivel](https://github.com/google-deepmind/dramatron/blob/2e7c36afadacf8321b77a468940024371b7a8c7a/colab/dramatron.ipynb#L1227-L1287) | El cuaderno modifica por separado historia, título, personajes, escenas, lugar y diálogo. Registra intervenciones del autor. El [equipo describe su estudio con profesionales](https://github.com/google-deepmind/dramatron#details) y los límites de imponer un proceso jerárquico. | Si gusta el mecanismo del piso que se achica, fijarlo y volver a ensayar solamente la elección de Marta. Dejar que el usuario empiece por una escena o una imagen. |

### Alternativas, continuidad y revisión

| Referencia | Qué encontré en la implementación | Adaptación para Writer |
|---|---|---|
| [DOC · expansión de la escaleta](https://github.com/yangkevin2/doc-story-generation/blob/9d727cdbae40c72169ab03b729bff4419a113dac/story_generation/plan_module/outline.py#L273-L315) | Expande un punto con contexto anterior y posterior. | Fijar el arranque y el último gesto. Ensayar tres acciones distintas entre ellos y conservar las páginas que ya funcionan. |
| [Re3 · búsqueda entre candidatos](https://github.com/yangkevin2/emnlp22-re3-story-generation/blob/3a97ebde04e3333962c2825146897efe1dc87dd8/story_generation/draft_module/beam_candidate.py#L256-L314) | Mantiene varias continuaciones, vuelve a ordenarlas por ajuste al plan, continuidad y repetición, y limita cuántas siguen. | Probar varias maniobras de 60 a 100 palabras justo donde hay dudas. Incluir el original y descartar una variante si rompe un hecho necesario. La continuidad sola no mide la gracia de un chiste. |
| [ScriptRAG · búsqueda](https://github.com/trieloff/scriptrag/blob/62e98650a20f5c128a41ade7901db759cfe3176b/src/scriptrag/search/engine.py#L272-L327) | Combina búsqueda en páginas y biblia con recuperación semántica opcional, elimina duplicados y ordena resultados. | Poder consultar dónde se preparó algo y abrir la línea que lo prueba. Distinguir una intención escrita en la biblia de una pista que llegó al guion. |
| [Narralume · decisiones editoriales](https://github.com/abligail/narralume/blob/f9f3f7f0d4a79fde23519b8d7817927a558450ee/packages/persistence/src/review-repository.ts#L707-L710) | Distingue aceptar, rechazar, marcar un falso positivo y conservar algo deliberadamente. [Guarda una resolución distinta para conservarlo](https://github.com/abligail/narralume/blob/f9f3f7f0d4a79fde23519b8d7817927a558450ee/packages/persistence/src/review-repository.ts#L955-L961). | Si el autor quiere un silencio o una pregunta abierta, guardar qué eligió preservar en esa versión. Volver a consultarlo si cambia la escena afectada. |

### Biblioteca, estilo y evaluación

| Referencia | Qué encontré en la implementación | Adaptación para Writer |
|---|---|---|
| [MUSE · extracción de recursos](https://github.com/RoadtoAGI/MUSE/blob/c195f1f12501ed15b0eacc179c31fc72859db259/skills/MUSE-canon-distill/knowledge-base/scripts/extract_craft_patterns.py#L42-L49) | Registra momento, dimensión, movimiento original, regla transferible y cita. Admite un fallo típico de la IA. [Valida los campos y asigna un identificador por escena](https://github.com/RoadtoAGI/MUSE/blob/c195f1f12501ed15b0eacc179c31fc72859db259/skills/MUSE-canon-distill/knowledge-base/scripts/extract_craft_patterns.py#L151-L173). | Usar cada libro para formular una operación que se pueda probar en escena, con procedencia, límite de uso y un ejemplo de fallo. |
| [Spindle · aprendizaje de ediciones](https://github.com/VerifiedOrganic/spindle/blob/1370f2ce4ea9b235c81ef863d542823365874560/crates/spindle-adapters/src/sqlite/style_service.rs#L1313-L1320) | En ese flujo conserva el contraste entre borrador y edición, y alimenta el perfil con la prosa editada por la persona. | Preguntar si querés recordar una corrección que hiciste y conservaste. Evitar que Writer aprenda sus propias muletillas a fuerza de releerse. |
| [EQ-Bench Creative Writing · comparación](https://github.com/EQ-bench/creative-writing-bench/blob/c7c3ceef54c40a8ae02dc1c2e1a5e40970fe5c0b/core/elo.py#L179-L195) | Evalúa el mismo par en los dos órdenes. | Si un lector automático cambia de ganador al invertir los textos, registrar inestabilidad. Mantener ambos votos visibles y dejar la decisión creativa en manos del autor. |

Como complemento, [Judgemark analiza la estabilidad de los rankings en iteraciones distintas](https://github.com/EQ-bench/Judgemark-v2/blob/2388448a0401c4d6ed5502ff18953adba944a255/core/stability.py#L120-L182). En Writer empezaría por la medida más fácil de interpretar para un guionista. ¿En cuántas comparaciones el lector cambia de opinión al alterar solo el orden?

## 3. Cómo aprovecharía los libros

El tesauro ya sirve para localizar un conflicto. El paso interesante es transformar la ficha elegida en una pregunta que altere el comportamiento en esa escena. Este ejemplo es una interpretación propia inspirada por el tema del secreto conyugal.

| Campo | Ejemplo para la variante D |
|---|---|
| Síntoma | La esposa ya sabe todo apenas ve al marido. |
| Operación | Hacer que una pericia profesional descubra una intimidad que al resto le pasaría inadvertida. |
| Prueba en pantalla | Una tarea quedó hecha como la hacía su antigua socia. El marido conoce además una preferencia doméstica de esa mujer. |
| Pregunta de control | ¿Qué hacés si quitás la explicación verbal? ¿Queda una sospecha razonable? |
| Límite | Si la escena ya contiene un hallazgo convincente, evitá sumar otro para cumplir con la ficha. |
| Resultado a registrar | El autor conservó, modificó o descartó esa acción en la versión que eligió desarrollar. |

Guardaría el vínculo con la ficha de origen en Writer. El guionista recibe el ejercicio necesario. Los votos y las notas privadas quedan separados. Para aprender de tus correcciones, pediría una elección explícita entre una excepción de este corto y una preferencia para futuros proyectos.

## 4. Qué ya existe y qué construiría después

Hoy [los tratamientos](../backend/app/services/treatments.py) se planifican por acciones, las lecturas señalan saltos mediante citas y hay una versión directa de control. [La revisión de escenas](../backend/app/services/dramatic_action.py) comprueba la presencia y el orden de fragmentos. Ya hay restricciones por escena, preferencias optativas y ajustes para la versión seleccionada. Una cita comprobada indica dónde mirar. No demuestra por sí sola que la deducción sea válida.

**Primera prioridad · Ensayar este momento.** Seleccionar un fragmento, fijar qué debe quedar igual antes y después, y generar tres soluciones jugables. Por ejemplo, para la entrega de Marta ensayar una traición económica, una señal de que él piensa dejarla cargar con el delito y una acción que ella ya no tolera repetir. Mostrar solo el fragmento con contexto inmediato. Conservar la opción de dejarlo tal cual.

**Segunda prioridad · Seguir la información y el poder.** Para cada decisión dudosa, preguntar qué sabe cada uno, qué cree equivocadamente, qué puede hacer todavía y qué pierde si se niega. En los cortos alcanzaría una tabla temporal de acciones. Evitaría montar un simulador completo salvo que una prueba lo justifique.

**Tercera prioridad · Biblioteca y memoria de edición.** Probar una ficha pertinente a la vez. Ofrecer recordar una edición solo cuando el autor la confirme. Distinguir un diagnóstico equivocado de una decisión de estilo. Asociar el aprendizaje al cambio que sobrevivió a la revisión.

## 5. Una prueba que sí permitiría saber qué aporta Writer

En la ronda de exploración había una propuesta directa y cuatro asistidas. Si las cinco fueran igual de buenas y cada una tuviera la misma probabilidad de ganar, el grupo asistido ya tendría un 80 % de probabilidad de llevarse el voto. Además, cambian el modelo, la planificación y el número de intentos. Esa ronda sirve para elegir una película. Para medir la ventaja del sistema conviene comparar en igualdad de oportunidades.

1. Usar los cinco cortos para depurar el método y reservar consignas nuevas para medirlo. Separar los resultados por historia.
2. Comparar una versión directa con una de Writer, con el mismo modelo, duración, número de intentos y límite de gasto. Si se quiere medir el valor de explorar, dar a ambos métodos la misma cantidad de alternativas.
3. En otra prueba, fijar el mismo momento y comparar Writer con y sin una ficha pertinente. No cambiar simultáneamente modelo, método y biblioteca.
4. Hacer una lectura humana sin atribuciones y otra automática en ambas posiciones. Admitir empate y ninguna. Registrar por separado si se entendió el descubrimiento, si se creyó la decisión, si el corte alcanzó y cuál se filmaría.
5. Conservar costo, número de intervenciones humanas y qué versión sobrevivió a la edición. Una mayor puntuación automática sin preferencia humana deja la hipótesis abierta.

**Mi apuesta para el próximo ensayo** es medir si una sola decisión bien trabajada mejora el corto más que volver a redactarlo entero. Probaría primero con la entrega de Marta. Si ambas versiones se entienden y el público prefiere la más seca, Writer debería saber dejarla en paz.

