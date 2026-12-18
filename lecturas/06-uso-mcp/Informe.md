# Writer en uso · Cinco decisiones de guion

[Hacer la lectura a ciegas](Proba-las-escenas.html) · [Consultar las mediciones](Mediciones.json)

**Usaría Writer para ensayar alternativas y conservar el control del texto. Todavía revisaría personalmente qué sabe cada personaje y si una solución se puede filmar.** El problema más claro apareció en una comedia física. El lector eligió dos veces el mismo pasaje, aunque dejaba sin resolver una de las dos manos que le había pedido ubicar.

Este informe revela los resultados. El lector permite votar antes de verlos.

## Qué pasó con tus cinco ideas

Escribí cinco pasajes de prueba sobre las premisas originales. Para cada uno pedí tres alternativas y comparé las opciones 1 y 2, sorteadas como A y B. Elegí antes de ver las respuestas del lector automático. La tercera quedó fuera del voto y se puede consultar al abrir los resultados. Las letras valen solo dentro de cada par.

| Escena | Qué pedí | Mi elección a ciegas | Qué conservaría de la propuesta |
|---|---|---|---|
| No prendas la luz | Probar cómo viaja la amenaza sin apagar la lámpara | B | Vera desplaza la lámpara, afloja los dedos y vuelve a provocar el efecto. Sacaría la frase «Ya sabés». Falta comprobar que la geometría de la sombra funcione y que la amenaza venga de afuera. |
| Lo tuyo, lo mío | Que al marido le convenga pagar en ese instante | A | El guante a medio salir y la posibilidad de tener que levantar el cuerpo él mismo. La llave rotulada CASA abre una intriga que roba atención a la negociación. |
| No te da vergüenza | Distinguir las voces y pasar del dolor a la reparación | B | El padre se había ido antes del aplauso. La hija le exige quedarse hasta el final esta vez. Es una buena reparación de la ausencia, pero todavía no resuelve el robo del instrumento. |
| No aprietes | Empeorar la postura con un único gesto de cortesía y ubicar las dos manos libres | Ninguna | En B, la tijera que tiembla sobre los nudillos expresa el miedo. Falta la mano izquierda de Ux. En A falta la de Rita. La tercera propuesta sí ubica ambas tijeras, pero las abre sobre la cinta y no remata la complicación. |
| La brasa de la casa | Sugerir que tampoco hay fuego afuera y cortar a tiempo | B | El repartidor levanta el canasto y lo vuelve a apoyar. Probaría cortar al apoyarlo. El riesgo es que parezca un gesto de compañía. A es más clara y obliga a creer que salió a repartir masa cruda. |

**Un hallazgo de la primera pasada.** En *Lo tuyo, lo mío*, otra variante hizo que Marta encontrara una llave en el saco del muerto y le dijera a Luis «Cada cosa que encuentro, la tarifa sube. Todavía no le revisé el otro bolsillo». Luis miró el bolsillo y pagó. Esa línea hace trabajar juntos el oficio, el matrimonio y el precio de esperar. Para desarrollar la escena me quedaría con ese mecanismo. La primera pasada usó una configuración distinta y esa variante no compitió en el lector.

## Dos problemas que afectan la lectura

### El mapa puede adelantar un descubrimiento

- **Control de la llave.** Julia cosía de espaldas. Leo escondía una llave en un saco. La acción apareció en lo que vio el público y quedó fuera de las observaciones de Julia. Funcionó.
- **Control del sobre.** Consulté el paso cero con dos escenas casi idénticas. En ambas se explicita que Lola desconoce qué contiene el sobre. Con un diente de leche adentro, el mapa conservó la incógnita. Con una medalla, el campo de suposiciones ya decía «Al ver la medalla» antes de abrirlo.
- **Vera.** En dos ensayos distintos, la ficha inicial ya decía que algo exterior agarraba la sombra de la mano. La escena estaba construida para descubrirlo más tarde.

[La vista del mapa](../../backend/app/services/rehearsal.py#L73) corta las acciones según el instante consultado, pero devuelve entera la ficha inicial que el modelo generó leyendo toda la página. Eso explica cómo puede aparecer información futura incluso con cero acciones observadas.

**Corrección prioritaria.** Separar los hechos de entrada de las deducciones posteriores. Exigir para cada deducción el primer paso que la justifica y quién lo presenció. Al cambiar únicamente el contenido del sobre, la vista anterior a la apertura debería permanecer igual.

### El lector puede premiar una solución que incumple el pedido

[El MCP](../../backend/app/mcp_server/tools/comparisons.py#L60) pasa a la comparación el formato y el contexto anterior y posterior. Omite la consigna específica del ensayo. Repetí las mismas lecturas por separado con el mismo modelo y los mismos textos, agregando únicamente esa consigna al contexto.

| Par | Lectura habitual AB / BA | Con la consigna AB / BA |
|---|---|---|
| No prendas la luz | B / B | B / B |
| Lo tuyo, lo mío | B / B | B / A |
| No te da vergüenza | B / B | B / B |
| No aprietes | B / B | B / B |
| La brasa de la casa | B / B | A / A |

Las letras están corregidas al orden de pantalla. La B correspondió a la opción 1 en tres escenas y a la opción 2 en las otras dos. Las cinco coincidencias iniciales se refieren a qué filmar. En el descubrimiento de *Lo tuyo, lo mío* hubo discrepancia incluso en la lectura habitual. Con cinco pares y generación variable, el cambio entre pasadas es un indicio. Harían falta repeticiones para estimar cuánto se debe a la consigna.

**Corrección prioritaria.** Antes de elegir, pedir una comprobación por condición, con una línea que la respalde o «sin evidencia». En *No aprietes* bastaría exigir la posición final de la izquierda de Rita y de la izquierda de Ux. Si ninguna propuesta resuelve ambas, conservar el original y ensayar de nuevo. Recién después evaluar ritmo, voz y efecto. Mostrar las tres alternativas cuando una condición excluya a las dos primeras.

## Qué funcionó al operar Writer

- **Edición.** Las cinco decisiones conservaron el texto de ambos lados. Guardé tres variantes tal cual, una con una corrección de prueba y en una conservé el original. Se rechazaron encabezados nuevos, una selección duplicada sin posición, aplicaciones repetidas y mapas de versiones anteriores.
- **Votos.** Se ocultaron las atribuciones y las lecturas hasta confirmar. Pude reabrir cada boleta después de editar. Se rechazaron intentos de cambiar votos confirmados y de leerlos desde otra cuenta de prueba. También comparé dos versiones completas.
- **Memoria.** Solo la corrección manual produjo un ejemplo elegible. En otro proyecto de la misma cuenta se compartió el criterio sin la frase. Probé pausar, reactivar, retirar la corrección del guion y olvidar la preferencia. Comprobé el contexto que recibiría el modelo. Queda por medir si esas preferencias mejoran el siguiente guion.
- **Biblioteca.** Llegaron cuatro fichas para cuatro pedidos con libros. La escena de Inés se ejecutó sin ficha, como se pidió. Esto prueba selección y envío. Para evaluar la mejora literaria habría que repetir cada pasaje con y sin ficha manteniendo todo lo demás igual.
- **Tiempo y errores.** Cuatro de los cinco ensayos principales funcionaron al primer intento. El mapa de Vera falló sus validaciones internas y devolvió un error 502. Repetí el pedido sin cambiarlo y funcionó. En los intentos exitosos, la mediana fue 34 segundos para generar propuestas y 43 segundos para llegar desde el pedido hasta el par evaluado. Las 15 propuestas cumplieron los límites de extensión.

## Alcance de la prueba

Usé la versión [3afef4a](https://github.com/VAPAI-Studio/vapai-writer/commit/3afef4a4a449299a658190caf11ff3622be036e1) del servidor MCP local, el cliente oficial sobre HTTP dentro del proceso, claves temporales, una base SQLite aislada y respuestas reales de Claude Opus 5.5. No se probó el servidor de producción ni AVA Guion. Los votos de Codex son de ensayo y no representan las preferencias del usuario.

La primera pasada mostró una diferencia del entorno de pruebas. SQLite devolvía el formato como texto y Writer esperaba una enumeración. Al leerlo como una cadena vacía, el selector perdía las fichas generales y seguía encontrando el tesauro. Repetí los cinco casos preservando el tipo de formato del modelo de Writer. En esa segunda configuración se cargaron 174 fichas y 1.042 entradas de índice. El lector contiene esta segunda pasada, incluido el reintento. No mezclé ambas para estimar el efecto de los libros.

**Gasto estimado total de estas pruebas, US$1,52.** Incluye las dos pasadas, controles, reintento y lecturas adicionales. Se midieron 63 respuestas de Anthropic con las tarifas configuradas en Writer. El cálculo no incluye rondas anteriores.
