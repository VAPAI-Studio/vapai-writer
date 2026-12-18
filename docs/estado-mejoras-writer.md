# VAPAI Writer · Estado de las 39 mejoras

18 de diciembre de 2026 · Trabajo local sobre `2811b7a` · [Plan original](plan-de-mejoras-writer.md) · [Diagnóstico](criterio-editorial-writer.md) · [Casos de lectura](pruebas-editoriales-writer.md) · [Tesauros](tesauros-writer.md)

**El recorrido recomendado empieza en la página guardada.** Fijá el encargo, pedí una primera lectura, elegí qué cambio merece entrar y compará el resultado. El original sigue en el historial. La consulta de oficio es opcional. La reescritura por puntaje queda apagada de entrada.

El trabajo se hizo en VAPAI Writer. AVA Guion queda independiente. Esta entrega es local. La publicación del código, las activaciones de libros compartidos y la migración de la base de uso diario quedan fuera del ensayo.

## Probar en cinco minutos

1. Abrí un proyecto con dos escenas y guardá el texto. En **Encargo**, elegí idioma y punto de vista, protegé una frase e indicá la última línea exacta. Las condiciones literales se comprueban sobre la página guardada. Las preferencias orientan la lectura.
2. En **Revisar guion**, pedí una lectura con la biblioteca desmarcada. Probá «¿En qué momento entendés por qué Ana esconde la moneda?». Mirá qué deduce el espectador antes de recibir el encargo.
3. Aceptá un solo fragmento o elegí **Conservar original**. En **Comparar con la revisión anterior** revisá si el arreglo resuelve la duda demasiado temprano. La comparación se pide expresamente porque incluye texto anterior.
4. Para ensayar una ficha, elegí una fuente activa en **Encargo**, guardá, marcá **Consultar biblioteca** y preguntá «¿Qué regla de la heladería obliga a Ana a elegir?». Verificá las fichas enviadas y las que la respuesta citó. Una ficha de índice identifica la entrada. El ejercicio lo aporta Writer.
5. En **Versiones y entrega**, revisá el texto que iría a Studio. Compará variantes antiguas si aparecen. Restaurar crea otra revisión. Aprobar habilita el envío de esa versión, sin realizarlo. Al cambiar el encargo se solicita una nueva aprobación.

## Qué se verificó

| Prueba | Resultado y alcance |
|---|---|
| Backend | 641 pruebas correctas en `app/tests`, con SQLite de prueba, conectores simulados y 445 advertencias. Incluye permisos, reintentos, revisiones, restauración, versiones antiguas, lectura parcial, edición de libros, reservas de gasto y evaluación a ciegas. |
| Interfaz | Dos pruebas de transformación de guion en Node, compilación TypeScript y Vite correctas. Vite informa un paquete JavaScript de unos 953 kB antes de gzip. |
| Navegador | Playwright recorrió la lectura de dos escenas con IA simulada, aceptó un cambio, comprobó que la otra escena seguía intacta, aprobó y restauró el original. La prueba de comparación entre revisiones se hizo por API. |
| PostgreSQL temporal | Se aplicó dos veces el SQL 020 sobre las tablas necesarias. Dos guardados concurrentes desde la misma revisión dieron un éxito y un conflicto 409. Se comprobó que el texto aprobado coincidía con su huella. No se probó una migración integral de una copia de producción ni la búsqueda vectorial completa. |
| Diez EPUB del autor | Ensayo con el procesador de libros en una base temporal, sin conexiones externas, sin embeddings ni extracción generativa. Se detectaron 1.042 entradas, incluidas 364 de cuatro títulos nuevos respecto de la biblioteca local. Se recuperaron heladería, vestuario, dueña de comercio y ómnibus. |
| Biblioteca de desarrollo | Auditoría de lectura sobre una copia temporal de 16 libros, 2.104 conceptos, 1.411 fragmentos y 999 citas. El cotejo normalizado encontró 560 en un fragmento y 4 a través de límites. Quedaron 359 sin resolver y 76 sin texto de origen. Las 20 combinaciones de formato y eje tuvieron candidatos por etiquetas. La pertinencia editorial requiere lectura. |
| Consumo | Esta implementación y sus pruebas usaron datos de ensayo y servicios simulados, sin nuevas llamadas pagas. El piloto editorial previo estimó unos US$0,63. No se usó el presupuesto restante para entrenar o procesar libros. |

## 01–08 · Integridad y entrega

| ID | Cambio realizado | Cobertura o límite |
|---|---|---|
| 01 | El editor recompone el documento, coteja líneas, solicita confirmación al reducir escenas y permite descargar el borrador ante error. | Se probaron renombre, cabeceras repetidas, unión y división. Editar a la vez título y cuerpo puede generar otra identidad. El editor sigue siendo de texto continuo. |
| 02 | Se unificaron las reglas de cabecera, preámbulo, cuerpo y título editorial en TypeScript y Python. | Se probaron `E/I.`, interiores repetidos y texto sin cabecera. Hay dos implementaciones que deben mantenerse sincronizadas. |
| 03 | Cada guardado crea una revisión con padre, huella, origen, identificadores de escena y orden. El editor es la referencia y las filas activas se reconstruyen. | Historial y restauración en la interfaz. Se archivan las filas antiguas al sustituirlas. Una divergencia anterior bloquea la aprobación hasta comparar y resolver. |
| 04 | El guardado común valida y bloquea el proyecto dentro de la transacción. El resultado aplicado del asistente queda registrado. | Se verificaron doble aplicación y conflicto concurrente. El cliente MCP debe devolver la revisión leída para reemplazar texto existente. |
| 05 | Se rechazan lotes con errores, truncamientos señalados, cuerpos generados vacíos, identificadores repetidos o estructura incorrecta. | Vista previa, reintento de fallos y aplicación parcial explícita para resultados vinculados. Un corte narrativo sin señal técnica necesita lectura. |
| 06 | Selección por ID de escaleta, posición de la escena y comprobación de la selección al aplicar. | Caso 3 y 7 de 12, también con reordenación. Se rechaza el reemplazo parcial de guiones importados sin vínculo comprobable. |
| 07 | Se marca la sinopsis pendiente. Se invalidan el resumen, el desglose y los planos existentes. Se comprueba la revisión antes de publicar resultados tardíos. | Se puede actualizar la sinopsis con IA. La comprobación es por revisión del documento. El cálculo incremental fino por escena queda pendiente. |
| 08 | El envío verifica texto, aprobación, huella y filas activas. Los recibos registran destino e impiden repetir un envío confirmado o incierto. | Se probaron envíos simulados de proyecto y serie. Se mantiene el bloqueo de World. Si se perdió la respuesta hay que conciliarla con Studio. No hay conciliación automática remota. |

**Código principal** · [Editor](../frontend/src/components/Patterns/ScreenplayEditorView.tsx) · [Conversión de texto](../frontend/src/lib/screenplay.ts) · [Guardado y entregas](../backend/app/services/screenplays.py) · [Generación](../backend/app/api/endpoints/wizards.py)

## 09–24 · Criterio de guion

| ID | Cambio realizado | Cobertura o límite |
|---|---|---|
| 09 | Encargo editable por proyecto con idioma, variante, duración, efecto, hechos, punto de vista, líneas, prohibiciones y cierre. | Se rechazan contradicciones literales simples. Las de significado requieren decisión del autor. |
| 10 | Preguntas de desarrollo y respuestas que se pueden fijar o retirar en el encargo. | El alcance actual es el proyecto. Queda pendiente asignar vigencias y excepciones por escena a cada decisión. |
| 11 | Las rutas de generación comparten encargo, formato y reglas de consulta. Se evita incluir el guion completo dentro del contexto general del asistente de generación. | Los especialistas sin filtro de título se abstienen cuando se elige una fuente. Todavía hay diferencias de contexto entre chat, escaleta y generación. |
| 12 | Las reglas `escena \| personaje \| hecho` indican la primera escena permitida. Se oculta texto literal en la generación y se señala una aparición prematura. | La regla actúa sobre la escena entera. No modela por separado el conocimiento de cada personaje y del público. Una paráfrasis puede pasar inadvertida. |
| 13 | Se incorporan pendientes de episodios anteriores, idioma de World y comparación de hechos por ID entre revisiones importadas. | Se muestran coincidencias literales con páginas. La comparación conserva las ediciones manuales. El cierre de cada promesa es manual. |
| 14 | Se comprueban las líneas protegidas, los textos prohibidos, la última línea y las revelaciones al aprobar o combinar cambios. | El autor puede guardar un borrador con avisos. El control literal no certifica filmabilidad, subtexto ni intención. |
| 15 | Desarrollar idea pide dos caminos dramáticos diferentes y una prueba breve del momento incierto. | Disponible antes de tener páginas. Falta comparar desarrollos completos con lectores. |
| 16 | Revisar escaleta pregunta por función, causalidad, cortes, movimientos y fusiones. | Es una propuesta editorial. No reordena automáticamente la escaleta del autor. |
| 17 | Una primera lectura recibe solo las páginas. Después se cruza con el encargo y se pide una nota principal con evidencia, efecto y costo. | Las obras extensas se leen en bloques. A partir de 65.000 caracteres la segunda pasada utiliza las lecturas de bloque y la escena elegida o la primera. |
| 18 | La reescritura y el pulido automático requieren activación. La rúbrica admite «no aplica». | Un puntaje bajo por sí solo no reemplaza texto. Conviene mantener esta opción apagada durante el piloto. |
| 19 | Las propuestas muestran antes y después por fragmento. El autor elige cuáles aplicar. Se comprueba versión, encargo, pertenencia a la lectura y solapamiento. | Se rechazan coincidencias ambiguas y resultados que rompen una protección. Se conserva el acceso a la regeneración desde escaleta. |
| 20 | El modo de voces pide tácticas por interlocutor, silencios, evitación y registro. Las líneas protegidas y las preferencias aportan referencias. | Queda por probar consistencia entre obras largas. No se creó un perfil automático de voz por personaje. |
| 21 | El modo de duración pide un rango con diálogo, pausas, movimiento y simultaneidad. La interfaz permite cronometrar la lectura. | El cronómetro es manual. La estimación requiere contraste con interpretación real. |
| 22 | Se distinguen corto, episodio, sketch y vertical. Las pautas permiten preparación, pausas, confesiones y finales cerrados. | Las instrucciones se incorporan al contexto. Hace falta evaluar el resultado por formato. |
| 23 | Los especialistas se filtran por formato y política de biblioteca. Se impide que una fusión sustituya IDs, títulos, orden o restricciones. | Hay registro de intervenciones. Falta una vista comparativa de desacuerdos por especialista y por fragmento. |
| 24 | Se separaron la rúbrica inicial, los controles finales y una lectura comparada con el borrador padre. | La comparación se hace después de la lectura a ciegas. Acota los cambios anteriores a 38.000 caracteres y avisa si el cotejo es parcial. |

**Código principal** · [Panel editorial](../frontend/src/components/Workspace/EditorialPanel.tsx) · [Lectura, selección y aprobación](../backend/app/api/endpoints/editorial.py) · [Política por proyecto](../backend/app/services/editorial.py) · [Generación y crítica](../backend/app/services/template_ai_service.py)

## 25–34 · Biblioteca y tesauros

| ID | Cambio realizado | Cobertura o límite |
|---|---|---|
| 25 | El oficio sigue en la biblioteca administrada. Se agregaron referencias privadas de texto dentro del encargo de cada proyecto. Las fuentes se presentan al lector como material de consulta. | El campo privado admite hasta 8.000 caracteres. Queda pendiente una biblioteca privada de archivos de adaptación con búsqueda propia. |
| 26 | Las cargas nuevas guardan huella, versión del extractor y ubicación cuando existe. Una cita requiere coincidencia comprobada en la misma obra y vínculo al concepto. | La coincidencia textual permite localizar la fuente. La fidelidad de una interpretación requiere revisión. Las citas antiguas sin cotejo siguen pendientes. |
| 27 | La extracción recorre ventanas solapadas, registra posiciones y reúne conceptos repetidos. | Se probó un concepto cerca del final de un capítulo largo. Leer todos los tramos no garantiza recuperar cada idea. |
| 28 | Cada capítulo guarda conjuntamente su avance y los resultados intermedios. El proceso reconstruye los vínculos al completar. Las ediciones conservan archivos propios y se pueden alternar. | Se probó la reanudación y el cambio de edición en ambas direcciones. La agrupación usa el título exacto. Un cambio de título puede crear otra obra. |
| 29 | Se leen el orden del EPUB, sus títulos, archivos y anclas. Los tesauros reconocidos quedan como índice separado antes de llamar a modelos. | Los 10 archivos pasaron. Hay equivalencias rioplatenses iniciales. Las 1.042 entradas conservan el título original y no están todas traducidas. |
| 30 | Se normalizan etiquetas y se excluyen ediciones inactivas de la recuperación. Se distinguen biblioteca apagada, búsqueda abierta y título elegido. | El control rige las rutas modificadas de escritura y lectura. Hay que ensayar las consultas vectoriales sobre el entorno real con pgvector. |
| 31 | Se escribieron 20 ejercicios propios de oficio, asociados por obra y concepto, con síntoma, pregunta, intervención y excepción. | Se presentan como ejercicios editoriales. La disponibilidad de pasajes verificados depende del material indexado. |
| 32 | Se ordenan candidatos por problema, formato, etiquetas y palabras antes de recortar. El lector admite cero, una o dos fichas y puede abstenerse. | El selector de fichas usa reglas y texto. Falta contrastarlo con selección humana y búsqueda semántica sobre el mismo conjunto de casos. |
| 33 | En la lectura se distinguen las fuentes enviadas y las citadas. La selección aceptada conserva el vínculo a la lectura. | La presencia de una ficha en el contexto no demuestra que haya causado una mejora. La atribución exacta por línea queda abierta. |
| 34 | Se reparó el validador de biblioteca global. Permite auditar conceptos, duplicados, citas pendientes y cobertura de cuatro formatos y cinco ejes. | El resultado de cobertura mide candidatos disponibles. No equivale a una preferencia de los lectores. |

**Cómo aprovechar los EPUB.** En la biblioteca, marcá **Solo índice de tesauro EPUB** antes de subir un archivo. Writer guarda el archivo en su servidor y procesa el índice sin mandarlo a los modelos. Si no reconoce la edición, el proceso falla sin pasar a la extracción generativa. Para empezar usaría los dos títulos de escenarios y el de oficios. Activar una edición modifica la biblioteca compartida. En este ensayo se usó una copia temporal y se conservaron todos los originales.

**Código principal** · [Proceso de libros](../backend/app/services/book_processing_service.py) · [Índice](../backend/app/services/reference_catalog.py) · [Ejercicios](../backend/app/services/craft_exercises.py) · [Selección y cotejo](../backend/app/services/doctrine_service.py) · [Auditoría](../backend/scripts/validate_library.py)

## 35–39 · Aprendizaje y evaluación

| ID | Cambio realizado | Cobertura o límite |
|---|---|---|
| 35 | Se registran lecturas, propuestas, decisión de conservar, selecciones, motivos opcionales, versiones padre y aprobaciones. El autor edita las preferencias o desactiva su uso. | Memoria explícita por proyecto. Quedan pendientes el seguimiento automático de supervivencia por frase y la transferencia autorizada entre proyectos. |
| 36 | Se agregó un ensayo local que congela el material, guarda su huella y genera dos órdenes aleatorios. La lectura de Writer guarda modelo, método, revisión y huellas del contexto y del encargo. | Para reproducir un ensayo hay que incluir en los casos el contexto y los parámetros originales. Una huella sola no reconstruye los datos. |
| 37 | La herramienta recibe dos votos por historia, admite original, empate o ninguna, exige motivo y registra desacuerdos. | Se probó el cálculo con datos ficticios. Faltan votos independientes reales, los nueve casos restantes y la evaluación reservada. |
| 38 | Se agregó una reserva compartida de costo para texto y embeddings, con registro de intentos, consumo e incertidumbre. El informe calcula costo por aprobación y tiempo mediano. | Es un límite operativo estimado. Faltan calibración contra la factura, medición de tics repetidos entre historias y degradación detallada de controles sanos. |
| 39 | Hay controles separados para consulta, decisiones recordadas, propuestas de intervención y reescritura. La herramienta aplica el umbral del piloto. | No se entrenó un modelo ni se habilitó una política general a partir de los tres casos originales. La decisión de activación sigue en manos del equipo. |

**Criterio de salida del piloto.** Comparar primero la edición puntual contra el método anterior. Después medir por separado el aporte de fichas elegidas a mano, automáticas y de tesauro. Registrar páginas que conviene dejar quietas. Para 24 encargos independientes se piden al menos 15 preferencias coincidentes por la variante, cero fallos críticos, tantas aprobaciones como el control o más y tiempo mediano de aprobación igual o menor. Mantener los empates y los desacuerdos en el denominador. Revisar el costo aparte y repetir el análisis por formato antes de decidir.

**Código principal** · [Ensayo de dos lectores](../backend/scripts/editorial_trial.py) · [Presupuesto](../backend/app/services/usage_budget.py) · [Pruebas de regresión](../backend/app/tests/test_writer_workbench.py)

## Operación y puesta en marcha

- El backend aplica [020_writer_records.sql](../backend/migrations/delta/020_writer_records.sql) al iniciar con el migrador habitual. Crea tres tablas e índices. No reescribe automáticamente los guiones existentes. Probar primero con copia de la base y conservar un respaldo antes de actualizar el entorno compartido.
- Actualizar juntos frontend, backend y clientes MCP. Los guardados sobre una revisión existente deben incluir `base_revision`. Ante 409, conservar el borrador local, leer el texto actual y decidir qué integrar. Si el original histórico y las filas difieren, cotejarlos en **Versiones y entrega** antes de aprobar. La aprobación no desencadena una transferencia.
- En un envío incierto, cotejar en Studio destino, episodio y versión antes de reconciliar el recibo. El bloqueo evita un segundo envío idéntico. No borrar recibos para reintentar a ciegas. La ruta de serie conserva la convención previa de permitir casilleros de episodios sin páginas.
- El presupuesto es opcional. Configurar `WRITER_LIMIT_USD`, `WRITER_BUDGET_PERIOD` y `WRITER_PRICES` en el entorno del backend. La primera variable es el máximo compartido en dólares, la segunda identifica el período y la tercera es un objeto JSON con el nombre exacto de cada modelo y el par de tarifas de entrada y salida en dólares por millón de tokens. Si hay límite pero falta la tarifa, se bloquea la llamada. Las respuestas sin consumo informado conservan la reserva para conciliación. El límite de US$50 autorizado para el ensayo no se fijó como política permanente de la aplicación.
- Revisar los permisos de la biblioteca y el tratamiento de datos antes de la publicación. Las revisiones conservan texto anterior y las lecturas guardan propuestas. Las referencias privadas pertenecen al proyecto y pueden formar parte del contexto enviado al proveedor cuando se pide IA. El índice de tesauros evita enviar el libro completo. Las cargas convencionales de oficio sí pueden llamar a servicios externos.

### Repetir las verificaciones locales

Desde la raíz del proyecto, con las dependencias instaladas, ejecutar las pruebas por separado.

```sh
(cd backend && OPENAI_API_KEY=mock ANTHROPIC_API_KEY=mock ./venv/bin/python -m pytest -q app/tests --disable-warnings)
(cd frontend && node --test tests/screenplay.test.mjs && VITE_API_URL=/api npm run build)
git diff --check
```

Para auditar una base preparada, correr `./venv/bin/python -m scripts.validate_library` desde `backend`. El validador usa una transacción de solo lectura. Para armar una evaluación, usar una carpeta nueva y un archivo de casos fuera del repositorio.

```sh
python3 backend/scripts/editorial_trial.py /tmp/lecturas-writer --prepare /tmp/casos-writer.json --seed 39
python3 backend/scripts/editorial_trial.py /tmp/lecturas-writer
```

El primer comando prepara las dos lecturas. El segundo se ejecuta después de completar los votos. El archivo de casos contiene una lista con una ficha por historia. Cada ficha lleva `story`, `brief`, `original`, `control` y `candidate`. Cada variante lleva `text`, `usd`, `approved`, `minutes` y `critical`. Para reproducir la comparación guardar además revisión, formato, modelo, versión de instrucciones, parámetros, contexto autorizado, fichas e intentos en los datos privados. Cada lector completa solo su propio archivo, `uno.json` o `dos.json`, con `vote` y `reason`. Los votos válidos son `A`, `B`, `original`, `empate` y `ninguna`. El archivo `private.json` contiene la clave y queda fuera de la lectura.
