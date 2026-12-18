# VAPAI Writer · Cómo mejorar la calidad de los guiones

**Análisis de producto y plan editorial · 18 de diciembre de 2026**  
Alcance de la revisión · Writer, rama local `codex/world-brief-v1` en `2811b7a`. Datos de desarrollo. Las métricas de esta copia no describen el uso en producción.

**[Plan de correcciones y mejoras · 39 tareas priorizadas con pruebas de aceptación](plan-de-mejoras-writer.md)**

## La decisión

**Mantendría la biblioteca y frenaría la incorporación masiva de libros.** Invertiría el próximo ciclo en que Writer detecte la decisión dramática más importante que sigue sin resolverse, explique su efecto en el espectador y permita probar un cambio sin perder lo que ya funciona.

**[Leer las tres escenas a ciegas](lectura-writer.html)** · [Resultados y nueve casos para ampliar la prueba](pruebas-editoriales-writer.md)

[Ampliación del análisis · Qué aportan los diez tesauros de la carpeta de guion](tesauros-writer.md)

En el piloto nuevo, activar los libros en la revisión actual produjo un texto idéntico en una de las tres escenas. En las otras dos, el juez automático cambió su elección al invertir el orden. El hallazgo más claro fue un error que sobrevivió a las cinco variantes de revisión. El autor había pedido terminar en la entrega de un silbato y el guion seguía. **Verificar el encargo tiene prioridad sobre afinar la teoría.**

El criterio de éxito es que un guionista, después de veinte minutos con Writer, elija una versión que antes no tenía y pueda explicar qué ganó. Una buena sesión también puede terminar en una escena intacta, una escena eliminada o una pregunta que cambia el final.

| Decisión de producto | Prioridad | Cómo comprobarla |
|---|---|---|
| Recordar la intención del autor y proteger el punto de vista | Primera | Una indicación sigue vigente al pasar de la conversación al borrador, la revisión y la edición aislada. |
| Leer la historia completa antes de corregir el diálogo | Primera | El asistente identifica dos escenas que cumplen la misma función y ofrece fundirlas. |
| Seleccionar teoría según el problema y el formato | Alta, experimental | A igualdad de escena y método, lectores a ciegas prefieren la intervención con libros. |
| Aprender de las decisiones de edición del equipo | Alta, tras instrumentar versiones | Las preferencias confirmadas ayudan en material nuevo sin uniformar los proyectos. |
| Entrenar un modelo propio, agregar agentes o cargar otra biblioteca | Diferida | Hay un error repetido, ejemplos corregidos y una prueba donde el enfoque actual ya dejó de mejorar. |

## 1. El problema se ve en las páginas

Revisé la copia local de cinco proyectos de corto. Hay 17 registros, de los que 15 tienen texto sustantivo en inglés, uno contiene un error de generación y otro dos palabras. No pude atribuir estas páginas a una configuración concreta de Writer. Sirven para definir problemas que el producto debería reconocer. Sería incorrecto usarlas como calificación del modelo actual.

### Una foto, dos escenas y la misma decisión

En un corto, Michael encuentra una foto de cuando quería ser músico. En dos escenas consecutivas está sentado en el mismo cajón, le tiembla la foto en las manos, vuelve a leer la fecha, calcula los treinta años transcurridos y repite «I was going to…». Las dos suman 1.175 palabras. En la segunda por fin coloca la foto a la vista. La prosa explica con detalle qué significa el gesto.

**La nota que le pediría a Writer**  
La primera escena ya nos hizo entender la pérdida. Al volver al cajón, la película se detiene. Conservaría el teléfono del trabajo, el estuche cerrado y la foto. Probaría unir las escenas y dejaría que la forma de guardar la foto decida el final.

**La pregunta que cambia la reescritura**  
¿Querés que Michael vuelva a tocar o que por fin pueda mirar a quien era sin tener que volver a serlo?

| Si el autor elige… | Prueba de escritura, inventada para este análisis | Qué cambia |
|---|---|---|
| Aceptación | Vibra el teléfono del trabajo. Michael pone la foto a la altura de los ojos. Endereza el estuche sin abrirlo. Atiende. | Rescata el recuerdo. Sigue con su vida. |
| Volver a intentarlo | Vibra el teléfono del trabajo. Michael lo apoya boca abajo. Abre el estuche. Al tensar la primera cuerda, se corta. Busca el sobre de repuestos. | El deseo sobrevive a un obstáculo pequeño. El corto promete un mañana distinto. |

Una regla de escalada podría empujarlo a abrir el estuche en ambas versiones. La pregunta sobre el sentido del final vale más que otra capa de corrección.

### Dos señales que buscaría en todo el catálogo

- **Cierres repetidos.** Doce de los quince textos contienen «FADE TO BLACK». En el hospital, el departamento y el pozo se repite incluso entre escenas. Puede ser una decisión válida. Writer debería mostrar dónde se reitera y proponer una transición concreta. Por ejemplo, pasar de la ventana convertida en pared al haz de la linterna buscando otra salida.
- **La voz sobrevive incluso a una frase directa.** En el corto de Jake y Maya, ella responde «That is illogical». La literalidad la distingue. Si una confesión franca rompe un patrón de evasión, puede ser el giro que el público esperaba. Una revisión que siempre premie el subtexto corre el riesgo de borrar ese momento.

## 2. Qué tiene Writer y dónde pierde información

Conservaría la secuencia **Idea → Historia → Escenas → Guion**, el reparto, la escaleta editable, las conversaciones con especialistas, la comparación de versiones y la continuidad entre episodios. La aplicación ya hace una crítica por escena, puede reescribir y vuelve a mirar el conjunto. Estas capacidades se pueden aprovechar sin rediseñar toda la herramienta.

| Momento | Lo que observé | Decisión editorial que falta |
|---|---|---|
| Idea e historia | Se pueden completar los campos aun con muy poca información. Las preguntas difíciles guardan respuestas, pero la ruta que recupera esas respuestas alimenta la siguiente pregunta. No encontré esa misma recuperación en la escritura normal. | Distinguir una hipótesis del asistente de una decisión del autor. Preguntar solo si dos respuestas darían películas distintas. |
| Escaleta | Hay indicaciones específicas por formato. La instrucción común pide diez campos esenciales y un arco hasta la resolución. Un vertical pide explícitamente dejar el conflicto abierto. | Evaluar qué debe conseguir cada escena y qué puede quedar pendiente. Distinguir final, puente, preparación, pausa y remate. |
| Borrador | Se usa el contexto del proyecto, el reparto, la escaleta, una sinopsis acumulada y la escena anterior. Las reglas generales piden giro, presión, subtexto y gancho en cada escena. | Dar prioridad al encargo. Una escena muda puede prescindir de voces comparables. Un último plano puede cerrar la historia. |
| Crítica y reescritura | Se puntúan subtexto, giro, escalada, diferenciación de voces e identidad tonal. Por defecto, un eje por debajo de 4 sobre 5 puede disparar una reescritura completa. | Admitir «no aplica», «conservar» y «cambio de una línea». Detectar primero contradicciones, escenas prescindibles y decisiones sin consecuencia. |
| Lectura completa | El pulido revisa ritmo, repeticiones, preparación y recompensa. Las notas numéricas corresponden al texto previo a la reescritura. La sinopsis se acumula antes del pulido. | Comprobar la versión que efectivamente se entrega, actualizar la continuidad y mostrar qué se ganó y qué se perdió. |
| Comparación | Regenerar una escena produce otra versión desde el plan. Esa ruta omite el ciclo de crítica con libros de la generación completa. La elección puede dejar la sinopsis anterior. | Permitir «cambiá esto y conservá aquello» sobre la página actual. Alertar qué otras escenas quedan afectadas. |
| Serie y World | Hay biblia, plan de temporada, hasta ocho resúmenes previos en modo conectado y un recibo del encargo de World. El resumen general y el conocimiento de cada personaje son cosas distintas. | Seguir quién sabe qué, cuándo lo aprende y cuándo lo sabe el público. Una modificación debe señalar las escenas que dejan de funcionar. |

**Comprobación local.** Simulé las respuestas del modelo e inspeccioné las instrucciones que Writer construyó con el ensayo de Alfonsina. El texto de dirección incluido en la idea llegó al borrador y la revisión. Una indicación adicional introducida en el asistente llegó al borrador y a la regeneración aislada, pero desapareció de la crítica y la reescritura. En esta prueba llegaron cero fichas al borrador, cinco a la crítica, cinco a la reescritura y cero a la regeneración aislada. Es una prueba del recorrido de la información, sin evaluación de prosa.

## 3. ¿Qué significa que Writer aprenda de los libros?

Hoy se extraen pasajes, conceptos, relaciones, preguntas y representaciones para buscar por significado. El modelo lee una selección al trabajar. Subir un archivo no modifica los pesos del modelo. **Mantendría este enfoque de consulta**, porque permite retirar un criterio, comprobar la fuente y decidir en qué proyecto usarlo.

Separaría estas fuentes por su autoridad sobre el guion.

| Fuente | Para qué sirve | Límite |
|---|---|---|
| Decisiones del autor, biblia y hechos aprobados | Fijar intención, hechos, voz, restricciones y revelaciones | Si se contradicen, mostrar el conflicto y pedir la decisión que falta. |
| Obra a adaptar o investigación del proyecto | Rastrear una escena, distinguir evidencia, interpretación e invención | Guardar edición y localización. Mantenerla separada de la biblioteca compartida de oficio. |
| Libros de oficio | Sugerir un diagnóstico, un ejercicio o una alternativa según la escena | Poder omitirlos. Dos escuelas pueden discrepar. Explicar qué gana y pierde cada enfoque. |
| Versiones y decisiones de edición propias | Aprender qué cambió el equipo, por qué y qué sobrevivió a la siguiente versión | Una elección aislada vale para ese caso. Generalizar a una serie o a todo Writer solo con señal repetida y confirmada. |

### Lo que llega de verdad a la página

La copia local de Docker contiene **16 libros, 2.104 conceptos y 999 fragmentos destacados**. El chat especializado puede buscar por significado. La escritura por lotes usa otro camino. Selecciona hasta ocho fichas por formato antes de leer el problema de la escena y después filtra dentro de esas ocho. Si ninguna coincide con el eje débil, vuelve al conjunto general. En esta muestra, el límite de longitud dejó cinco fichas en cada bloque de crítica. La interfaz informa las primeras seis candidatas como aplicadas.

Medí la selección que hace Writer al pedir una reescritura con **un solo eje débil**. La tabla muestra cuántas fichas del bloque final tenían alguna de las etiquetas que el propio sistema asigna a ese eje.

| Formato | Subtexto | Giro | Escalada | Voces | Tono |
|---|---:|---:|---:|---:|---:|
| Corto | 2 | 5 | **0** | 3 | 2 |
| Sketch | 1 | 5 | 1 | 1 | 1 |
| Episodio | **0** | 4 | 4 | 4 | **0** |
| Vertical | **0** | 4 | 4 | 4 | **0** |

En el corto había 49 conceptos compatibles con escalada disponibles. En series había 28 compatibles con subtexto y 41 con tono. La plantilla de vertical comparte la etiqueta de serie y recibió las mismas fichas, entre ellas material de estructura de televisión. Las dos primeras fichas para corto venían de manuales de comedia. Pueden ser útiles para una comedia, pero la selección desconoce el género de esa escena.

**Prueba de selección.** En 5 de 20 combinaciones faltó una ficha con etiqueta compatible. Invertí el orden en una simulación local, filtrando por formato y eje sobre el conjunto disponible antes de limitar a dos fichas. Las 20 combinaciones tuvieron coincidencias. Es un control de cobertura por etiquetas. Que una ficha coincida tampoco garantiza que tenga algo inteligente que aportar a esa página.

### Calidad y trazabilidad de los libros

- Nueve libros tenían conceptos y fragmentos destacados sin bloques de texto fuente en la tabla de búsqueda. Con minúsculas y espacios normalizados pude ubicar 555 de 999 fragmentos dentro de un bloque del mismo libro. Los restantes requieren verificación. Pueden cruzar límites, tener problemas de extracción o venir de una carga alternativa. Esta prueba no demuestra que sean citas falsas.
- En la extracción estándar, la detección de conceptos lee hasta 12.000 caracteres por capítulo. El análisis y los pasajes leen hasta 8.000 y 10.000 respectivamente. La indexación del texto completo es otra operación. La pausa marca capítulos procesados antes de persistir sus conceptos, por lo que reanudar puede perder trabajo.
- Encontré 144 conceptos elegibles con alguna etiqueta que empieza por `from:`. Una comparación literal entre `from: pacing` y `pacing` falla. Las citas se asocian por nombre, y tres nombres aparecieron en más de un libro. Usaría identificadores de libro, edición y pasaje.
- La pregunta socrática envía una lista vacía de etiquetas. Probé el filtro correspondiente en la base local y devolvió cero conceptos. Aún puede recibir bloques de texto. El especialista del chat y la revisión automática también difieren. La segunda usa la consigna del agente sin hacer la misma búsqueda de pasajes.

**Orden de mejora.** Conservar el original y su localización, normalizar etiquetas, distinguir cita verificada de interpretación y dejar visible cuándo faltan evidencias. Después, curar un grupo pequeño de principios. Cada ficha necesita un síntoma, una pregunta, una acción posible, un contraejemplo y una fuente comprobable. El autor debería poder ver el origen cuando lo pida.

## 4. Cómo sería trabajar con un asistente en profundidad

El guionista puede entrar con una idea, una escena suelta o un guion terminado. El asistente arranca por donde está la decisión pendiente. Siempre deja a la vista **qué entendió, qué protegería y qué probaría**.

### Si traigo una idea

1. **Encontrar lo específico.** Devolver en pocas líneas qué promete la historia, de quién es y qué detalle la vuelve irrepetible. Separar material comprobado de invención. Identificar la contradicción de personaje que puede sostener una historia.
2. **Explorar dos caminos con consecuencias diferentes.** Cambiar el punto de vista, la decisión irreversible o el costo del final. Descartar alternativas que solo cambian nombres y decorado. Mostrar qué película promete cada una.
3. **Probar la historia en pequeño.** Antes del guion completo, escribir el momento más incierto, por ejemplo el remate o la elección final. Si no convence, revisar la premisa o la presión que conduce a él.
4. **Construir la escaleta causal.** Para cada escena poder contestar qué cambia para el público, qué se vuelve posible o imposible y qué se pierde si se corta. La relación entre escenas puede ser emocional, temática o cómica. En un corto de un minuto bastan unas pocas acciones.

### Si traigo páginas

Primero leer el conjunto como espectador, sin mirar la explicación del autor. Registrar qué creí, en qué momento lo supe, qué esperaba y dónde perdí interés. Recién ahí contrastar con la intención declarada. La distancia entre ambas lecturas es una nota especialmente útil.

Mostrar **una prioridad**, la línea o acción que la demuestra y el costo de intervenir. Si el problema está en la estructura, ofrecer mover, fundir o suprimir una escena. Si está en el comportamiento, probar otra táctica. Recién después trabajar el diálogo. Permitir mantener todo, adoptar una diferencia puntual, pedir otra vía o volver al original.

**Ejemplo de devolución para el ensayo de Alfonsina**

> Hasta que Alfonsina termina de recorrer la lista, sé lo mismo que ella. Si una compañera le indica que dé vuelta la foto, ya sé dónde está la respuesta. Dejaría la última pregunta sin réplica. Mantendría el dedo que baja por los nombres y el corte del ruido de los botines. Si querés más tensión, probaría que vuelva a buscar desde arriba, cada vez más rápido. El costo es perder unos segundos de quietud en su cara.

El ensayo original indica el corte. La réplica de la compañera es un error introducido a propósito para la prueba. Acá basta la dirección del proyecto. Un libro solo sería útil si el autor quisiera explorar **cómo** sostener la tensión.

### Qué debería poder hacer con un libro

| Pedido | Cómo usaría la biblioteca del proyecto | Pregunta o prueba útil |
|---|---|---|
| «Las dos hermanas suenan igual» | Recuperar una ficha sobre comportamiento verbal de *Writing the TV Drama Series* y comparar con líneas aprobadas de cada hermana. | Tapar los nombres. ¿Quién contesta con cifras y quién ofrece favores para evitar responder? |
| «El sketch se agotó» | Consultar la progresión de una regla cómica en el manual de UCB. | Si para abandonar una fila hay que hacer otra fila, ¿quién administra la salida de esa segunda fila? |
| «Esta parte se entiende demasiado pronto» | Buscar manejo de información en *Writing the Short Film*. | Retirar la primera explicación y marcar el instante en que el público todavía puede deducir lo ocurrido. |
| «El personaje es pasivo» | Consultar *The Conflict Thesaurus* para buscar presiones plausibles y contrastarlas con los recursos de este personaje. | ¿Qué acción perjudica algo que también quiere? Probarla y comprobar su consecuencia dos escenas después. |
| «¿Por qué esta confesión funciona?» | Contrastar la recomendación de usar subtexto con el historial de evasión del personaje. | Leer la frase directa tras tres evasiones. Conservarla si rompe el patrón en el momento justo. |

Son ejercicios propuestos. Para atribuir una formulación textual a un libro hace falta cotejar el pasaje. Cuando dos métodos discrepan, Writer debería mostrar las alternativas en la escena y dejar elegir al autor.

### Una memoria que se pueda corregir

Guardar junto a la versión aceptada la decisión, el motivo y su alcance. Ejemplo inventado, «En esta serie las escenas de duelo terminan con una tarea práctica». Si el guionista rechaza una sugerencia para esta escena, no convertir ese rechazo en una norma para todo el equipo. Mostrar dónde se usó la preferencia y permitir retirarla.

El mejor material para evaluar esa memoria serían pares de páginas propias antes y después de la edición, con una frase sobre por qué ganó una. Incluir los cortes, el material que se decidió conservar y las correcciones tras la lectura en voz alta. Eso enseña cuándo intervenir. Recién probaría un ajuste del modelo si hay suficientes decisiones consistentes, se pueden reservar proyectos completos para evaluación y la mejora compensa el costo de mantenerlo.

## 5. Cómo decidir si los guiones mejoran

El [ensayo anterior del repositorio](https://github.com/VAPAI-Studio/vapai-writer/commit/d253f6c) registró **+0,10 sobre 5** en el promedio y subtexto de 4,5 a 5. Era un corto en inglés, dos escenas y un juez automático, con el resto de los ejes ya en 5. Además se generaron borradores diferentes y después cambió la selección de fichas. Es una pista a favor de investigar, insuficiente para justificar más carga de libros.

### Qué aprendí al probar Writer

Trabajé sobre tres páginas de hasta un minuto en español de Uruguay con cinco métodos por página. Dos partían de errores introducidos a propósito. La tercera la generó el propio Writer. Los resultados completos se pueden comparar en el [lector local](lectura-writer.html).

| Escena | Resultado observado | Decisión para el producto |
|---|---|---|
| El doble | El borrador de 59 palabras enunciaba el miedo y la culpa. Las tres revisiones actuales lo ampliaron a 175–225 palabras. Las dos ediciones puntuales lo dejaron en 62 y 75. La versión por formato encontró un gesto valioso con la moneda del hijo. | Permitir rescatar una acción de una versión larga sin reemplazar toda la página. Medir duración aparte. |
| En la cancha | Las cinco variantes quitaron la revelación explícita. Solo dos terminaron literalmente con la pregunta. Con fichas específicas, una revisión trasladó la lista del teléfono al alambrado y agregó una voz después del corte. | Separar lo que no se puede revelar de dónde hay que cortar y qué objetos ya están fijados. |
| La marea | Las tres críticas actuales dieron entre 4 y 5 en todos los ejes. Ninguna reescribió. Las cinco variantes dejaron acciones y diálogo después de la entrega final del silbato. | Un buen promedio puede convivir con una consigna incumplida. Comprobar el final en el texto entregado. |

**Mi elección editorial.** Para la heladería, conservaría la economía de la versión breve y probaría el gesto de la moneda. Para la cancha, quitaría solo la respuesta. Para la playa descartaría los cinco finales y cortaría en la mano abierta. El cambio de mirada de la abuela vale más que explicar qué hace la nieta después.

### Dos experimentos separados

**Prueba de revisión.** Congelar el mismo borrador, intención, modelo y contexto. Cambiar una cosa por comparación. Conservar también el original como opción. Los casos están en el [cuaderno de pruebas](pruebas-editoriales-writer.md).

| Comparación | Pregunta que responde |
|---|---|
| A · revisión actual sin libros frente a B · revisión actual con fichas por formato | ¿Cuánto aporta activar la biblioteca tal como está hoy? |
| B frente a C · misma revisión con dos fichas elegidas para el problema | ¿Puede ayudar una selección más precisa? Si se eligen a mano es una estimación del potencial de la curaduría. |
| A frente a D · una nota prioritaria y cambio mínimo sin libros | ¿Alcanza con cambiar la forma de editar? |
| D frente a E · mismo método con dos fichas específicas | ¿Qué agregan los libros una vez mejorado el editor? Esta es la comparación para decidir la inversión. |
| B frente a D | ¿Conviene sustituir el recorrido actual por la edición puntual? Cambian dos factores, por lo que esta comparación solo permite elegir un recorrido completo. |

**Prueba de desarrollo.** Dar la misma premisa a dos recorridos, uno de generación directa y otro que primero compara puntos de vista, prueba un final y revisa la escaleta. Darles el mismo límite de tiempo y costo. Leer los guiones completos sin mostrar el recorrido. Una mejora en líneas individuales no alcanza para demostrar que la historia entera funciona mejor.

### Cómo leer los resultados

- Evaluar primero **condiciones obligatorias**. ¿Se filtró un hecho reservado? ¿Se rompió el punto de vista, una frase protegida o el idioma? ¿Está completo? Registrar el incumplimiento aunque el resto guste. Medir duración con lectura cronometrada y acciones, especialmente en verticales.
- Para la **preferencia editorial**, dos lectores por separado reciben las versiones con orden aleatorio, sin fuente ni puntajes. Preguntar «¿Cuál llevarías a la próxima lectura y qué momento te convenció?». Admitir empate y ninguna. Registrar desacuerdos y contar por historia, sin tratar cinco escenas del mismo corto como cinco obras independientes.
- Medir el **trabajo restante**. Minutos hasta una versión aprobada, cambios manuales, sugerencias que sobrevivieron una revisión más, costo por versión aceptada y escenas sanas que empeoraron. Incluir intentos fallidos en tiempo y costo.
- Revisar **variedad** entre obras. Buscar tras diez encargos qué nombres, conflictos, recursos de exposición y finales vuelven sin que el encargo lo pida. Leer los ejemplos antes de llamar cliché a una repetición.

**Regla de decisión propuesta.** Los doce casos sirven para depurar. Después reservar al menos 24 encargos nuevos del equipo, balanceados entre los formatos prioritarios. Para adoptar un cambio por defecto pediría al menos 60 % de victorias sobre todos los encargos, incluidos empates en el denominador, ninguna nueva ruptura crítica y tiempo mediano de edición igual o menor. Es un umbral operativo para un piloto, no una prueba estadística. Si el efecto se concentra en un formato, ampliar esa muestra antes de activarlo allí. Si D y E empatan, dejaría la biblioteca disponible a demanda.

## 6. Plan de seis semanas

Estimación orientativa para un responsable de guion, desarrollo y dos lectores con dedicación parcial. Cada etapa deja una forma de decidir si conviene seguir.

| Cuándo | Entrega | Prueba de salida |
|---|---|---|
| Semana 1 | Elegir las páginas de referencia. Registrar versión original, intención, qué se protege, última versión aceptada, costo y tiempo. Leer los doce casos y dos guiones completos. | Se puede reconstruir por qué ganó una versión y distinguir página final de primera crítica. |
| Semana 2 | Unificar la intención del autor entre conversación, generación, edición y regeneración. Permitir fijar una respuesta como decisión. Separar lo que sabe el espectador de lo que sabe cada personaje. | Cambiar una revelación y señalar solo las escenas afectadas. Conservar líneas protegidas e idioma en cada ruta. |
| Semana 3 | Añadir una lectura completa con una nota prioritaria, alternativa acotada y opción de conservar. Mostrar el cambio sobre la página. | Detectar la repetición del garaje y proteger la confesión y el remate de los controles. |
| Semana 4 | Curar 20–30 fichas con excepciones. Corregir etiquetas y fuentes. Buscar por problema, etapa y formato antes de limitar. Registrar fichas realmente enviadas, citadas y vinculadas a un cambio. | Una duda de subtexto trae apoyo pertinente o una abstención explícita. Una consulta de continuidad puede resolverse sin libros. |
| Semana 5 | Revisar por formato, ensayar dos finales cuando la incógnita sea estructural y cronometrar lecturas. Ejecutar las comparaciones a ciegas. | Cada formato tiene ejemplos ganadores, derrotas y motivos. La comparación D/E permite decidir dónde compensa la teoría. |
| Semana 6 | Repetir en encargos reservados, contrastar gasto y tiempo, revisar decisiones que sobreviven al siguiente borrador. | Activar, mantener opcional o retirar cada intervención según la evidencia. |

**Si solo hubiera tiempo para un cambio**, haría que al seleccionar «Revisar» Writer devolviera la escena que más conviene discutir, la evidencia, una pregunta decisiva y una modificación reversible. La primera demostración debería poder terminar con «dejemos la escena como está».

## Evidencia y límites

Se ejecutaron 167 pruebas automatizadas seleccionadas del backend, incluidas continuidad, formatos, crítica, fichas, comparación de escenas, importación y encargo de World. Todas pasaron. Validan comportamiento del software. La calidad artística requiere lectura.

El piloto externo costó unos **US$0,63** en consumo de API estimado. La revisión automática de permisos permitió los tres casos autorizados y rechazó ampliar el envío a nueve escenas adicionales con nuevas fichas. Esos nueve casos quedaron preparados, sin evaluación externa. No se enviaron guiones de producción. La muestra es exploratoria y el juez fue otro modelo del mismo proveedor. No participaron lectores humanos independientes.

La revisión de código se puede seguir en [generación y crítica](../backend/app/services/template_ai_service.py), [selección de fichas](../backend/app/services/doctrine_service.py), [preguntas](../backend/app/services/socratic_service.py), [búsqueda](../backend/app/services/rag_service.py), [agentes automáticos](../backend/app/services/agent_review_middleware.py), [generación y comparación](../backend/app/api/endpoints/wizards.py), [presentación de resultados](../frontend/src/components/Patterns/WizardView.tsx), [encargo de World](../backend/app/services/world_brief.py) y [evaluación histórica](../backend/scripts/eval_doctrine_ab.py).

Tres antecedentes orientan el diseño. [Dramatron](https://deepmind.google/research/publications/13609/) exploró la coescritura por etapas con 15 profesionales de cine y teatro. [Wordcraft](https://wordcraft-writers-workshop.appspot.com/learn) documentó dificultades con voz, estilo y punto de vista en un taller con 13 escritores. [Rashkin y colaboradores, ACL 2025](https://aclanthology.org/2025.acl-long.1254/) observaron que modelos capaces de dar notas específicas podían pasar por alto el problema principal de una historia. Ninguno de estos trabajos demuestra una mejora por cargar libros en Writer. Esa pregunta requiere el ensayo propio.
