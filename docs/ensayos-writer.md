# Ensayos de escena en VAPAI Writer

[Lectura a ciegas de la ronda 5](../lecturas/05-prueba-ciega/Lectura-a-ciegas.html) · [Investigación y decisiones de diseño](inspiracion-github-writer.md)

## Probar una decisión sin perder la escena

1. Guardá el guion. En **Ensayar este momento**, elegí la escena. **Ver quién sabe qué** reconstruye una secuencia a partir de la página y el final de la escena anterior. La primera lectura queda separada de la biblia, las instrucciones del autor y la biblioteca.
2. Avanzá hasta el instante de la duda. Cambiá entre autor, público y personajes. Desde la vista de autor, **Probar sin el paso** marca las decisiones que dependen de esa acción, incluso a través de otras, y las preparaciones que quedarían sin apoyo. No altera el guion. El resultado depende de las relaciones identificadas por el modelo.
3. Seleccioná el pasaje, dejá los encabezados afuera y anotá lo que tiene que seguir siendo cierto. Por ejemplo, «Ella sabe que él pagó el trabajo de hoy. Todavía desconoce quién pagó los anteriores». Elegí el problema y, si corresponde, **Probar una ficha**.
4. **Ensayar tres alternativas** muestra el original y tres propuestas entre los mismos extremos. Podés editar una propuesta y comparar su efecto con el original en dos órdenes. Cada lectura empieza desde cero y recibe los pasajes con contexto inmediato. Si las preferencias cambian al invertir el orden, se indica el criterio afectado.
5. Elegí **Conservar el original** o **Guardar solo este cambio**. Al guardar se verifican la revisión, la selección, los encabezados y las restricciones literales del encargo. Si cambia la versión hay que actualizarla. Un requisito narrativo en lenguaje natural sigue necesitando tu lectura. Las variantes aceptadas generan una revisión recuperable en **Versiones y entrega**.

La búsqueda local separa las líneas del guion de las referencias del proyecto. Un resultado de guion abre el pasaje. La ampliación opcional usa IA para sugerir términos y muestra líneas encontradas en los documentos. Las citas y las relaciones del mapa sirven para revisar una inferencia. Que una cita exista no garantiza que el público interprete lo que el autor esperaba.

Al generar un corto, **Encargo → Simular decisiones antes de escribir** está activo de entrada. Consume una llamada adicional por escena y puede repetir una vez el análisis si el formato es inválido. El generador puede seguir sin mapa si no consigue validarlo. El ensayo previo es una hipótesis de trabajo. Para revisar lo que efectivamente quedó, abrí la página guardada. Las propuestas, los mapas y las lecturas usan el proveedor del proyecto.

## Criterio editorial

- **Probar una ficha** elige como máximo un ejercicio para el problema en el pasaje. Muestra procedencia, operación, pregunta y límite de uso. Las operaciones son adaptaciones de Writer. Una ficha enviada puede ser descartada por el guionista. La biblioteca se puede apagar o limitar a una fuente activa.
- **Falso positivo** registra un diagnóstico equivocado. **Conservar a propósito** registra una elección deliberada. La revisión deja de insistir sobre ese texto mientras la escena siga igual.
- **Memoria de edición** permite confirmar correcciones propias de la última revisión guardada, incluidas modificaciones de una propuesta. Solo se ofrecen cambios identificables en el texto. Indicá el criterio y el alcance. Entre proyectos de una cuenta se comparte la categoría y la operación, sin copiar frases de otro guion. La referencia deja de usarse cuando desaparece del texto, puede volver al restaurarlo y se puede olvidar. **Encargo → Usar decisiones** controla su aplicación. No se ajustan los pesos del modelo.
- **Qué quedó en el guion** indica si la versión elegida sigue presente literalmente en esa escena. Una reformulación posterior puede conservar la intención aunque ya no coincida. Las notas y votos del lector ciego no alimentan automáticamente la memoria.

## Ronda 5

La ronda usa cinco consignas ya trabajadas y dos nuevas reservadas para esta medición. Los resultados se agrupan por separado. Los otros cinco pares se concentran en pasajes breves preparados para esta prueba.

| Comparación | Se mantiene fijo | Se modifica |
|---|---|---|
| Siete pares de cortos | La misma consigna, Opus 5.5, objetivo de cuatro minutos, una sola escena, esfuerzo medio de redacción, máximo de 8000 tokens de salida y US$0,75 por método | Escritura directa frente al generador de escenas de Writer con ensayo previo y sus indicaciones de oficio |
| Cinco pares de pasajes | El mismo texto base, bordes, mapa, problema, consigna de 60 a 100 palabras, Opus 5.5 y US$0,30 por variante | Agregar o quitar una ficha pertinente |

Se generó una única versión final por método en cada par, sin selección posterior ni retoques manuales. El costo real puede ser distinto. El ensayo y el contexto editorial de Writer forman parte del primer método asistido. La primera comparación no permite aislar el efecto del mapa por sí solo. Los pasajes comparten la preparación y no se usa el voto para elegir el texto. Se repitieron dos análisis de preparación por validación de formato. El lector se construyó a partir de respuestas guardadas, incluidos los textos recuperados al ajustar dos controles de validación. No se volvieron a generar borradores para elegir el mejor.

Se sorteó la posición de las versiones equilibrando cada grupo. Sonnet 5.5 leyó cada par dos veces en conversaciones separadas y orden inverso, sin atribución, sin sinopsis y sin ver el otro voto. Las lecturas provienen del mismo modelo y no equivalen a dos lectores humanos distintos. Se registran hallazgo, credibilidad de la decisión, cierre y elección para filmar. Un cambio de preferencia no se resuelve con un promedio.

Los 14 guiones tienen un solo encabezado cada uno. Los 10 pasajes tienen de 71 a 99 palabras y ningún encabezado. La duración es un objetivo, pendiente de lectura cronometrada. El gasto estimado de la ronda fue US$2,24 en 62 llamadas según el uso devuelto y las tarifas configuradas. Otra prueba aislada del flujo normal de tres variantes costó alrededor de US$0,064. Los resultados de esta comprobación técnica quedan fuera de los votos.

### Votar

Abrí el HTML en un navegador. Elegí las cuatro respuestas por par. Se puede descargar un borrador y retomarlo en otro dispositivo. **Confirmar mis votos** cierra las respuestas y **Ver resultados** revela las atribuciones. El archivo funciona sin conexión y guarda el avance en el navegador cuando hay almacenamiento disponible. La clave incluida evita revelaciones accidentales, se puede inspeccionar en el archivo. Para compartir una votación terminada usá **Descargar mis votos** después de confirmar.

### Volver a medir

Desde `backend`, con el entorno virtual y la configuración de Anthropic del proyecto, se puede generar otra ronda. Usá un directorio de trabajo privado distinto por ronda. Los insumos son arreglos JSON de consignas, fichas activas e índice de entradas. En cada consigna se usan `id` con una letra minúscula y de uno a cuatro dígitos, `title`, `genre`, `brief` y `group`. Para un pasaje se agrega `frame` con `antes`, `fragmento`, `despues`, `problema` y `proteger`. El mismo directorio permite retomar llamadas completadas con los mismos datos. Los archivos de trabajo contienen textos y atribuciones. Solo se comparte el HTML.

```sh
PYTHONPATH=. venv/bin/python scripts/blind_rehearsal.py --cases casos.json --catalog catalogo.json --index indice.json --output ronda-privada --cap 9
PYTHONPATH=. venv/bin/python scripts/blind_reader.py ronda-privada/pairs.json --out lectura.html
```

Para cruzar votos de la ronda 5 alcanza con el HTML de esa ronda y el JSON confirmado. Este paso es local y verifica el identificador de ronda y las huellas de los textos.

```sh
PYTHONPATH=. venv/bin/python scripts/blind_reader.py ../lecturas/05-prueba-ciega/Lectura-a-ciegas.html --tally mis-votos.json
```
