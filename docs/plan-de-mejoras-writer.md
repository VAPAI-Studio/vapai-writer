# VAPAI Writer · Plan de correcciones y mejoras

**Propuesta de producto e ingeniería · 18 de diciembre de 2026 · Base local `2811b7a`**

[Estado de implementación y pruebas de los 39 puntos](estado-mejoras-writer.md)

[Diagnóstico editorial](criterio-editorial-writer.md) · [Pruebas de guion](pruebas-editoriales-writer.md) · [Lectura a ciegas](lectura-writer.html) · [Diez tesauros](tesauros-writer.md)

**La primera entrega tiene que garantizar que la película que el autor lee sea la misma que guarda y envía.** Después haría de «Revisar» la función central de Writer. El autor debería poder descubrir dónde perdió al espectador, ensayar una modificación y quedarse con una sola línea si eso es todo lo que mejora la página.

| Prioridad | Qué recibe el guionista | Cuándo darla por buena |
|---|---|---|
| P0 · Integridad | Un original recuperable y una versión inequívoca para entregar. | Ninguna pérdida silenciosa, escena vieja, duplicado activo o error guardado en las pruebas de edición y envío. |
| P1 · Criterio editorial | Una lectura del conjunto, una nota fundada y cambios que respetan el encargo. | Respeta instrucciones y mejora decisiones dramáticas en lectura a ciegas. |
| P2 · Biblioteca | Una consulta pertinente, rastreable y opcional. | Se puede explicar qué cambió en la escena y comprobar si el aporte valió la pena. |
| P3 · Aprendizaje | Preferencias corregibles y evidencia sobre qué conviene automatizar. | La mejora se sostiene en proyectos nuevos y reduce o mantiene el trabajo hasta aprobación. |

La numeración sirve para convertir cada fila en una tarea. Los criterios de aceptación son propuestas. **Las pruebas que siguen documentan el estado anterior a cualquier corrección.**

## Qué pude reproducir

Probé las funciones reales de edición en memoria con TypeScript y el guardado del backend en SQLite temporal. Usé texto inventado y la función que reconstruye el guion para el resumen y el envío a Studio. No probé una transferencia real ni medí la incidencia en producción.

| Prueba local | Resultado observado | Correcciones |
|---|---|---|
| En dos escenas, cambiar solo `INT. BAR` por `INT. CAFÉ` en la primera. | La función que prepara el guardado devolvió solo la segunda. Con una sola escena dejó BAR en el título y CAFÉ en el cuerpo. | 01–02 |
| Abrir una escena encabezada por `E/I. AUTO - DÍA`. | El editor reconoce la cabecera. El servidor la deja en el cuerpo bajo «Untitled». | 02 |
| Aplicar dos veces el mismo resultado de una escena. | Una escena visible y dos filas de contenido. | 03–04 |
| Aplicar dos escenas y después reemplazarlas por la primera. | En pantalla quedó «Ana entra». El lector de resumen y envío todavía devolvió «Ana entra» y «Sale Leo». También omitió las cabeceras guardadas como títulos. | 02–04, 07–08 |
| Aplicar una escena con campo de error y texto de fallo. | El guardado respondió éxito, sustituyó el texto y dejó el resumen previo marcado como vigente. | 05, 07 |
| Comprobar la llamada del validador de biblioteca contra la firma actual. | Python recibe dos valores para `max_concepts`. La comprobación de recuperación no puede correr así. | 34 |

El resto de las propuestas se apoya en la revisión de código, los datos de desarrollo y el piloto editorial documentado. Los riesgos detectados por lectura de código requieren pruebas completas de interfaz y servidor.

## P0 · Guardar, recuperar y entregar el guion correcto

| ID | Cambio propuesto | Prueba de aceptación |
|---|---|---|
| 01 | **Evitar pérdida al editar.** De inmediato, cotejar el texto editado con lo que se va a guardar. Si queda texto sin asignar, conservar el borrador y mostrar qué cambió. Después editar bloques con identidad propia, independiente del título. | Renombrar, repetir, mover, dividir y unir escenas conserva cada línea. La eliminación intencional aparece en la comparación y se puede deshacer. |
| 02 | **Unificar el formato.** Separar título editorial, cabecera de guion, cuerpo y preámbulo. Compartir casos de prueba entre navegador, importación, generador, MCP y exportación a Fountain. | Una portada, dos interiores iguales, `E/I.`, diálogos y una escena sin cabecera sobreviven a abrir, guardar y exportar. Cada cabecera aparece una vez. |
| 03 | **Crear una versión de referencia.** Dar un ID permanente a cada escena y un orden por revisión. Mantener historial y punteros a borrador actual y versión aprobada. Hacer que las tablas actuales sean vistas o copias reconstruibles de la misma revisión. | Al pasar de dos escenas a una, la segunda existe solo en el historial. En dos pestañas, un guardado viejo ofrece comparar o recuperar, nunca pisa el nuevo. |
| 04 | **Hacer atómico el guardado.** Compartir una operación para web, chat automático y MCP. Validar permisos, versión de partida y resultado antes de cambiar datos. Registrar aplicación y revisión juntas. Distinguir reemplazar, agregar y modificar selección. | Un doble clic o un reintento con la misma clave devuelve la misma revisión. Una falla intermedia conserva guion, escaleta y reparto anteriores. |
| 05 | **Separar errores de páginas.** Validar estructura, IDs, cuerpos vacíos, fallos y respuestas truncadas antes de aplicar. Mostrar el error fuera del guion. Reintentar solo lo fallido. Aplicación parcial únicamente por elección expresa. | Si falla la 3 de 5, el original sigue disponible. Las otras cuatro se pueden previsualizar. Ningún mensaje de fallo llega al guion, resumen o desglose. |
| 06 | **Respetar selecciones parciales.** Enviar los IDs de la escaleta, además del contenido. Distinguir posición en el lote de posición en la obra. Aclarar el límite de selección y permitir desmarcar el lote completo. | Generar 3 y 7 de 12, reordenar y volver a trabajar la 7 modifica las escenas correctas. Las otras diez quedan intactas. |
| 07 | **Invalidar lo derivado.** Edición, importación, regeneración, pulido y fusión de revisiones deben actualizar o marcar pendientes sinopsis, resumen de episodio, continuidad, desglose y planos afectados. Asociar cada resultado a su revisión de origen. | Si cambia el final y falla el resumen, se ve «pendiente». Un proceso atrasado jamás publica un resumen como vigente sobre otra revisión. |
| 08 | **Verificar la entrega.** Previsualizar el texto exacto y fijar revisión, destino, episodio y huella. Mantener el bloqueo de ensayos de World. Registrar recibo por envío y conciliar una respuesta perdida antes de reintentar. | En un conector simulado, proyecto y serie reciben el texto aprobado, sin borradores ni escenas descartadas. Dos intentos de la misma entrega producen un único envío efectivo. |

**Cómo migraría lo existente.** Primero probar sobre una copia y comparar por proyecto el editor, las filas de contenido y la escaleta. Archivar las variantes originales con sus huellas. Asignar IDs automáticamente solo donde haya correspondencia inequívoca. Mostrar las diferencias restantes para elegir qué recuperar. Un registro más reciente puede estar equivocado. Probar restauración, comparar lectura vieja y nueva y recién entonces cambiar el lector por proyecto. Mantener la vuelta atrás hasta validar las entregas.

## P1 · Pasar de generar páginas a acompañar la escritura

### La intención y la continuidad

| ID | Cambio propuesto | Prueba de aceptación |
|---|---|---|
| 09 | **Fijar el encargo.** Mostrar idioma y variante, formato, duración, punto de vista, efecto buscado, hechos aprobados, líneas y objetos protegidos, prohibiciones y último instante. Distinguir condiciones obligatorias de preferencias. Resolver contradicciones con el autor. | «Español de Uruguay, foto en el teléfono, cortar en la pregunta» sigue vigente en borrador, crítica, reescritura, pulido, agentes y edición aislada. |
| 10 | **Conectar las decisiones del chat.** Llevar las preguntas de desarrollo al espacio de trabajo. Permitir fijar una respuesta como decisión, indicar alcance, ver dónde se aplica y retirarla. Mantener hipótesis separadas. | Una respuesta aprobada cambia la escaleta y el guion siguiente. Una idea descartada no reaparece como un hecho. |
| 11 | **Preparar contexto por tarea.** Centralizar la política para web, MCP, chat automático y especialistas. Incluir reparto, idioma, instrucciones adicionales y límites de consulta según corresponda. Evitar volcar el proyecto entero en cada pedido. | Con respuestas simuladas se inspecciona lo que recibe cada etapa. Las instrucciones se respetan desde cualquier vía de acceso. Una importación literal sigue siendo literal. |
| 12 | **Controlar las revelaciones.** Registrar por hecho quién lo conoce, cuándo lo aprende y cuándo lo puede conocer el público. Filtrar también biblia, escaleta, resúmenes y antecedentes. Distinguir minutos de ficción de segundos de pantalla. | En Alfonsina, el dato reservado tampoco aparece en pantalla, subtítulos, sonidos ni diálogos ajenos. Cambiar el punto de vista cambia la información disponible. |
| 13 | **Revisar dependencias largas.** Conservar decisiones pendientes, promesas y consecuencias entre episodios. Comparar revisiones de World por ID, usar su idioma y respetar las ediciones manuales. | Algo sembrado nueve episodios atrás sigue localizable. Al mover una revelación Writer señala las escenas afectadas y explica por qué. |
| 14 | **Verificar la página final.** Después de la última intervención, comprobar formato, integridad, frases fijadas y cortes literales con reglas. Para intención, información implícita y acciones, señalar la evidencia y pedir lectura humana si hay duda. | «¿Alguna me ve?» cierra literalmente cuando así se pidió. En La marea se identifica y propone quitar todo lo posterior al traspaso del silbato, aunque la crítica previa haya dado 5. |

### Cómo debería funcionar «Revisar»

**Primera lectura como espectador.** Leer las páginas sin la explicación del autor. Registrar qué se entiende, qué se espera y dónde se pierde interés. En obras largas, reconstruir el recorrido por secuencias y citar la escena original al formular cada nota. Después contrastar esa lectura con el encargo.

> **Escenas del garaje**  
> Al terminar la primera ya entendí lo que Michael perdió. En la segunda vuelvo a leer la fecha de la foto y espero una decisión. Conservaría el estuche cerrado y el teléfono del trabajo. ¿El final promete que va a volver a tocar o que por fin puede aceptar que dejó de hacerlo?

**Acciones disponibles** · Ver evidencia · Probar la fusión · Comparar dos finales · Mantener ambas · Deshacer

| ID | Cambio propuesto | Prueba de aceptación |
|---|---|---|
| 15 | **Desarrollar la idea antes de completar campos.** Ofrecer dos caminos que cambien el punto de vista, el precio de una elección o el final. Probar el momento más incierto antes de generar todo. | Cada alternativa permite explicar qué película distinta se haría. El autor puede pasar directo a trabajar páginas existentes. |
| 16 | **Revisar la escaleta.** Marcar para qué está cada escena, qué habilita y qué se perdería al quitarla. Ofrecer mover, cortar o fundir antes de corregir frases. | Detecta la repetición del garaje. Conserva una repetición deliberada cuando cambia su sentido o sostiene el chiste. |
| 17 | **Dar una nota principal con evidencia.** Priorizar comprensión, causalidad, deseo y consecuencia antes de táctica, diálogo y estilo. Mostrar efecto, qué preservar, cambio sugerido y costo. Dejar el resto desplegable. | El guionista ubica la línea o acción y puede probar la solución. Una escena resuelta admite «la dejaría así». |
| 18 | **Eliminar la reescritura automática por un puntaje bajo.** Admitir «no aplica» y graduar la intervención desde una palabra hasta una nueva estructura. Reservar la versión libre para un pedido explícito. | Una escena muda no pierde puntos por voces. Una confesión franca tras varias evasivas puede conservarse. |
| 19 | **Editar sobre la última página.** Distinguir «Revisar este texto» de «Generar otra versión desde la escaleta». Mostrar diferencias por línea y acción. Aceptar partes, volver atrás y comprobar otra vez el resultado combinado. | En El doble puedo rescatar el gesto de la moneda sin heredar las otras 100 palabras. La siguiente revisión parte de mi mezcla. |
| 20 | **Dar voz por conducta.** Usar líneas aprobadas, relación con el interlocutor, registro local, ritmo, tema que evita y táctica bajo presión. Comprobar exposición redundante y tics repetidos. | Tapando los nombres se distingue a las hermanas por lo que intentan conseguir. Se conserva una literalidad característica. |
| 21 | **Revisar lo filmable y la duración.** Distinguir diálogo, silencios, desplazamientos y acciones simultáneas. Estimar un rango, cronometrar una lectura y ofrecer recortes por efecto dramático. | Un vertical de 60 segundos tiene una lectura medida y margen para la acción. Una pausa importante puede sobrevivir al recorte. |
| 22 | **Ajustar la escritura por formato y función.** Aplicar la misma distinción en escaleta, borrador, crítica y cierre. Habilitar pausas, escenas de preparación y finales cerrados. | Los cuatro controles de la tabla siguiente sobreviven al proceso completo. |
| 23 | **Acotar a los especialistas.** Convocar según problema, etapa y formato. Pedir propuestas localizadas. Mostrar desacuerdos y validar cada cambio contra la versión, los IDs y el encargo. Conservar metadatos fuera del texto generado. | Si un agente omite una escena, inventa una línea protegida o contradice otra propuesta, el original queda recuperable y la propuesta se marca para revisión. |
| 24 | **Evaluar el resultado entregado.** Separar diagnóstico inicial de evaluación final. Mostrar qué se ganó y qué se perdió, con cambios de preparación, recompensa y ritmo a lo largo de la obra. | La interfaz deja de presentar una nota anterior como evaluación del texto nuevo. Si una revisión falla se conserva el último borrador válido. |

| Formato | Pregunta editorial | Control que debe sobrevivir |
|---|---|---|
| Corto | ¿Qué imagen o decisión cambia el sentido de lo visto? | Terminar en el silbato, sin epílogo explicativo. |
| Vertical | ¿Qué entiende el espectador en cada segundo y qué sigue abierto al corte? | Terminar en la pregunta sin revelar la respuesta. |
| Sketch | ¿Cuál es la regla cómica y cómo se vuelve más absurda sin perder lógica? | Conservar el remate y evitar una explicación posterior. |
| Episodio | ¿Qué se resuelve hoy y qué deuda pasa al siguiente? | Cerrar el conflicto local y conservar una promesa de temporada. |

## P2 · Conseguir que los libros ayuden en el momento indicado

**Mantendría la consulta de libros a demanda.** Una indicación de corte se resuelve con el encargo. Una madre que explica demasiado el precio de un cucurucho puede beneficiarse de una idea de puesta en escena. Si el valor está escrito en una pizarra, el hijo puede mirar el precio cuando ella le cobra el doble. Compararía ese gesto con el de la moneda. Usar ambos puede explicar dos veces lo mismo.

| ID | Cambio propuesto | Prueba de aceptación |
|---|---|---|
| 25 | **Separar bibliotecas.** Mantener oficio compartido y administrado. Aislar obra a adaptar, investigación, notas y versiones privadas por proyecto. Tratar el contenido de los archivos como material de referencia. | Un proyecto ajeno no encuentra el texto privado por búsqueda, agente ni cita. Una orden incrustada en un libro no cambia el encargo ni dispara acciones. |
| 26 | **Identificar obra, edición y pasaje.** Conservar huella del archivo, capítulo, ubicación y versión del extractor. Enlazar cita y concepto por ID. Distinguir cita cotejada, paráfrasis, inferencia y ejemplo inventado. | Dos conceptos homónimos en libros distintos conservan sus propias fuentes. Si falta evidencia, se retira la cita literal hasta verificarla. |
| 27 | **Cubrir capítulos completos.** Dividir por secciones, solapar bordes, guardar posición y unificar duplicados. Registrar cobertura de extracción y búsqueda por separado. | Recuperar un principio ubicado al final de un capítulo largo y una cita entre dos bloques. Revisar los 444 fragmentos aún sin coincidencia en un bloque antes de clasificarlos. |
| 28 | **Reanudar sin pérdida.** Persistir conceptos, relaciones, fragmentos y avance de cada unidad en la misma transacción. Procesar una edición nueva en paralelo a la vigente. Comparar antes de activar y permitir volver atrás. | Pausar, interrumpir y reintentar con respuestas fijas produce el mismo inventario que una carga continua. Un fallo conserva la edición anterior y sus enlaces. |
| 29 | **Leer el índice real del EPUB.** Usar navegación, orden de lectura, archivo y ancla. Separar introducción, entradas, formularios y muestras. Conservar títulos originales y equivalencias en español rioplatense. | Las 364 entradas nuevas quedan identificadas con título y ubicación. Se recuperan «heladería», «vestuario» y «ómnibus». Dos entradas en el mismo archivo se distinguen. |
| 30 | **Limpiar la búsqueda.** Normalizar etiquetas sin perder el original. Separar «sin filtro» de «sin libros». Aplicar permisos, edición vigente y exclusiones a conceptos, pasajes y citas. | La pregunta socrática sin etiquetas recupera conceptos elegibles. «Sin libros» envía cero fichas y pasajes por todas las rutas. Un pasaje retirado deja de aparecer. |
| 31 | **Curar 20–30 principios.** Para cada ficha escribir síntoma, pregunta, intervención, excepción, formato y pasaje de respaldo. Guardar los tesauros como catálogo consultable aparte. | Una ficha sobre subtexto indica cuándo conservar una declaración directa. Una ficha de lugar sugiere una acción realizable en ese país y época. |
| 32 | **Buscar a partir del problema.** Filtrar el catálogo entero antes de limitar. Combinar palabras, significado, etapa, género, función y formato. Diversificar fuentes. Empezar con cero a dos fichas y abstenerse si ninguna aporta. | Repetir las 20 combinaciones de formato y eje. Revisar a mano pertinencia, casos sin respuesta y excepciones. Un vertical abierto se distingue de un episodio de serie. |
| 33 | **Mostrar el uso real.** Dar controles «Sin libros», «Sugerir cuando aporte» y «Elegir fuente». Registrar qué se recuperó, qué se envió tras el recorte, qué citó la respuesta y qué cambio aceptó el autor. | Si se seleccionaron ocho fichas y llegaron cinco, se identifican esas cinco. Enviar una ficha por sí solo nunca cuenta como mejora. |
| 34 | **Reparar herramientas y auditoría.** Actualizar la firma de `build_doctrine_cards`, retirar el propietario fijo del control de la biblioteca global y probar plantillas reales, incluido vertical. Informar cobertura, duplicados, citas pendientes y errores por edición. | El validador corre sobre una copia sin mutar etiquetas globales. Una prueba detecta una firma incompatible y un índice incompleto. |

**Orden para los diez documentos.** Primero cotejar edición y recuperar fuentes de los seis títulos ya representados. Conservar sus 788 conceptos mientras se verifican. Probar una muestra de los 225 escenarios urbanos y rurales, después las 124 ocupaciones y por último los 15 amplificadores emocionales. Consultar conflicto para una elección con costo, rasgos para tácticas contradictorias, heridas para una hipótesis de defensa y emociones para conducta. Evitar agregar traumas, gestos o detalles de ambientación por rutina. [Inventario y ejemplos](tesauros-writer.md).

## P3 · Aprender de las decisiones del equipo

| ID | Cambio propuesto | Prueba de aceptación |
|---|---|---|
| 35 | **Guardar decisiones revisables.** Vincular original, propuesta, edición final, motivo opcional y alcance de la preferencia. Incluir rechazos, fusiones, cortes y decisiones de conservar. | Puedo retirar «en esta serie el duelo termina en una tarea práctica», ver dónde se usó y comprobar que no afecta otro proyecto. |
| 36 | **Hacer comparables las pruebas.** Congelar página, encargo, modelo, contexto y parámetros. Guardar versión de instrucciones, revisión, método, fichas, intentos, tiempo y costo. Separar ensayo de páginas de ensayo de obras completas. | Se puede reconstruir la entrada de cada variante, identificar el factor que se modificó y medir la variación entre repeticiones. |
| 37 | **Medir juicio editorial humano.** Dos lectores independientes, orden aleatorio, original disponible, empate y «ninguna». Pedir el momento que inclinó la decisión. Registrar desacuerdos y evitar contar escenas del mismo proyecto como obras distintas. | Hay una ficha por historia con resultado, motivos, incumplimientos, minutos de edición y cambios que sobreviven al borrador siguiente. |
| 38 | **Controlar costo y calidad.** Estimar antes de ejecutar, reservar saldo para trabajos concurrentes, limitar reintentos y registrar fallos. Medir costo total por versión aceptada, duración, degradación de escenas sanas y repetición de soluciones entre obras. | Si se agota el límite, se conserva el avance y se detienen nuevas llamadas. Si no hubo versiones aceptadas, el informe muestra el gasto sin inventar un promedio. |
| 39 | **Activar por evidencia.** Separar las opciones de revisión puntual, consulta automática y memoria. Probar por proyecto y formato. Considerar ajuste del modelo solo con pares autorizados, errores persistentes y obras completas reservadas para evaluar. | Cada función se puede desactivar por separado sin perder versiones ni decisiones. La biblioteca queda manual donde no aporte una mejora comprobable. |

## Orden de implementación

**Primera entrega acotada.** Haría tres cambios que se pueden probar con las tablas actuales.

1. **Proteger el borrador al guardar (01).** Reconstruir el documento a partir de las escenas detectadas y compararlo con el texto recién editado, tolerando solo diferencias de formato conocidas. Ante una pérdida, mantener el editor abierto, ofrecer descargar el texto y mostrar dónde se cortó.
2. **Frenar resultados fallidos antes de reemplazar datos (05).** Validar todo el lote antes de tocar el guion anterior, tanto en la web como en los accesos automáticos. Conservar la propuesta para rescatar lo útil.
3. **Verificar antes de enviar (02 y 08).** Comparar escenas visibles y reconstruidas en orden, con sus cabeceras. Ante una diferencia, mostrar ambas versiones y bloquear ese envío hasta resolverla. Probar proyecto y serie con el conector simulado.

La entrega siguiente completa 01–08 con identidad de escena, historial, recuperación y migración. Estos arreglos tienen valor aun si se desactiva toda la IA.

El [piloto de seis semanas](criterio-editorial-writer.md) es una estimación para validar el criterio editorial. El plazo de migración depende de cuántas versiones históricas entren en conflicto. Se puede avanzar con copias aisladas mientras se resuelve P0.

| Etapa | Responsable sugerido | Entrega acotada | Condición para avanzar |
|---|---|---|---|
| En paralelo con P0 | Desarrollo y QA | Convertir las reproducciones en pruebas automáticas y preparar el inventario de versiones. | Recuperación y comparación sin escritura en producción. |
| Semana 1 | Guion y QA | Fijar 12 casos, dos obras completas y la base de comparación de 36–38. | Cada caso distingue condiciones obligatorias de gustos editoriales. |
| Semana 2 | Desarrollo y Guion | Prototipo de encargo, decisiones y comprobación final, 09–14. | Alfonsina, silbato y edición aislada mantienen las restricciones. |
| Semana 3 | Producto y Guion | Lectura global, nota prioritaria y aceptación parcial, 15–19. | Resolver el garaje y rescatar el gesto de la moneda sin estropear los controles. |
| Semana 4 | Biblioteca y Desarrollo | Piloto de 25–34 con fuentes verificadas, muestra de lugares y buscador por problema. | Cada sugerencia tiene origen comprobable o se presenta como invención. |
| Semana 5 | Guion y dos lectores | Probar voz, duración y formato, 20–24. Comparar los métodos por separado. | Registrar tanto derrotas como mejoras y revisar casos donde conviene abstenerse. |
| Semana 6 y extensión si hace falta | Producto y Guion | Evaluación reservada y decisión por función, 35–39. | Activar, dejar opcional o retirar. Ampliar la muestra si el efecto aparece solo en un formato. |

### Qué demostrar antes de cambiar los valores por defecto

1. **Control técnico.** Cero pérdidas de texto, filtraciones entre proyectos, errores guardados o diferencias sin explicar entre la versión aprobada y su entrega en la batería de regresión.
2. **Valor de la edición.** Comparar la revisión actual sin libros con la edición puntual sin libros. Incluir páginas sanas y la opción de conservar el original. Aparte, comparar dos recorridos de desarrollo desde la misma premisa y leer los guiones completos.
3. **Valor agregado de los libros.** Comparar la edición puntual sola, con dos fichas elegidas por un editor y con selección automática sobre la misma página. Si gana solo la curaduría manual, mejorar el buscador. Si ninguna gana, mantener la consulta voluntaria. Repetir con y sin una ficha de tesauro, sin mezclar ese cambio con el método de revisión.
4. **Decisión de producto.** Usar los 12 casos para ajustar y reservar al menos 24 encargos independientes. Propongo contar como victoria que ambos lectores prefieran la alternativa. Con 24 casos pediría al menos 15 victorias, incluyendo empates, desacuerdos y «ninguna» en el denominador, sin nuevos incumplimientos críticos y con tiempo mediano hasta aprobación igual o menor. Revisar también el costo. Es un umbral de producto para el piloto, sin pretensión de certeza estadística.

**Límite de la evidencia.** Hasta ahora se probaron tres escenas con cinco variantes. En 7 de 13 pares distintos el juez automático cambió de preferencia al invertir el orden. Faltan los nueve casos preparados y las lecturas independientes. Es suficiente para priorizar controles y diseñar el experimento. Todavía queda por demostrar cuánto mejoran las páginas con libros.

## Dónde intervenir en el repositorio

| Tareas | Puntos de entrada |
|---|---|
| 01–08 | [Editor](../frontend/src/components/Patterns/ScreenplayEditorView.tsx), [selección](../frontend/src/components/Patterns/WizardView.tsx), [importación](../backend/app/utils/screenplay_split.py), [guardado manual](../backend/app/api/endpoints/phase_data.py), [aplicar y comparar](../backend/app/api/endpoints/wizards.py), [MCP de desarrollo](../backend/app/mcp_server/tools/development.py), [MCP de guion](../backend/app/mcp_server/tools/screenwriting.py), [envío individual](../backend/app/api/endpoints/projects.py) y [serie](../backend/app/api/endpoints/shows.py). |
| 09–14 | [Workspace](../frontend/src/components/Workspace/ProjectWorkspace.tsx), [preguntas](../backend/app/api/endpoints/socratic.py), [chat](../backend/app/api/endpoints/ai_chat.py), [World](../backend/app/services/world_brief.py) y [biblia](../backend/app/utils/bible_context.py). |
| 15–24 | [Escritura, crítica, pulido y reconstrucción del texto](../backend/app/services/template_ai_service.py), [agentes](../backend/app/services/agent_review_middleware.py) y [comparador](../frontend/src/components/Patterns/SceneCompareModal.tsx). |
| 25–34 | [EPUB](../backend/app/services/document_service.py), [proceso](../backend/app/services/book_processing_service.py), [extracción](../backend/app/services/knowledge_extraction_service.py), [carga alternativa](../backend/scripts/ingest_claude_extraction.py), [búsqueda](../backend/app/services/rag_service.py), [preguntas con fuentes](../backend/app/services/socratic_service.py), [fichas](../backend/app/services/doctrine_service.py) y [validador](../backend/scripts/validate_library.py). |
| 35–39 | [Modelos de datos](../backend/app/models/database.py), [proveedor](../backend/app/services/ai_provider.py), [evaluación de guion](../backend/scripts/eval_screenplay.py), [comparación de biblioteca](../backend/scripts/eval_doctrine_ab.py) y [cuaderno de casos](pruebas-editoriales-writer.md). |
