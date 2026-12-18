# Qué aportan los diez tesauros a VAPAI Writer

[Diagnóstico general](criterio-editorial-writer.md) · [Escenas de prueba](lectura-writer.html) · 18 de diciembre de 2026

**Empezaría por los dos libros de escenarios.** Entre ambos hay 225 lugares y situaciones. Permiten trabajar directamente en las escenas que ya leímos. Después incorporaría oficios al desarrollo de personajes. Reservaría los amplificadores emocionales para una consulta puntual.

## Cuatro títulos nuevos en relación con la copia local

| Libro | Fichas identificadas | Cuándo consultarlo | Ejemplo para Writer |
|---|---:|---|---|
| *The Urban Setting Thesaurus* | 123 | La escena podría transcurrir en cualquier parte. | Heladería, taxi, ómnibus y ferretería. Buscar una regla del lugar que obligue a actuar. |
| *The Rural Setting Thesaurus* | 102 | Falta una acción o un sonido propio del entorno. Incluye casas, escuelas y espacios deportivos. | Garaje, vestuario y playa. Buscar qué puede ver, oír u ocultar cada personaje desde su posición. |
| *The Occupation Thesaurus* | 124 | La profesión del personaje es solo un dato biográfico. | ¿Qué detecta una dueña de comercio, una enfermera o un árbitro antes que los demás? ¿Qué responsabilidad le impide actuar libremente? |
| *Emotion Amplifiers* | 15 | Ya existe presión emocional y hay que determinar qué error podría provocar. | El cansancio puede volver difícil una rutina que el personaje siempre domina. Usarlo si ya está justificado en la historia. |

Son **364 entradas de referencia**. Se contaron por título de índice y estructura interna de la ficha, excluyendo introducciones, formularios vacíos, apéndices y muestras de otros libros. Los capítulos introductorios también son útiles para formular preguntas editoriales.

## Los otros seis ya tienen conceptos en Writer

| Libro | Fichas identificadas en el EPUB | Uso editorial |
|---|---:|---|
| *The Conflict Thesaurus*, volumen 1 | 110 | Elegir entre dos opciones que tienen costo para el personaje. |
| *The Conflict Thesaurus*, volumen 2 | 115 | Escalar una dificultad que ya pertenece al conflicto central. |
| *The Emotional Wound Thesaurus* | 118 | Explorar una conducta defensiva y poner a prueba una creencia, sin inventar un trauma para explicarlo todo. |
| *The Negative Trait Thesaurus* | 106 | Mostrar cómo un defecto que le sirve al personaje también le cuesta algo. |
| *The Positive Trait Thesaurus* | 99 | Llevar una virtud demasiado lejos y ver qué relación pone en peligro. |
| *The Emotion Thesaurus*, segunda edición en la carpeta | 130 | Traducir una emoción a comportamiento particular, especialmente cuando el personaje intenta ocultarla. |

La coincidencia se verificó por título con la biblioteca de desarrollo y el [listado de libros del proyecto](../backend/scripts/setup_format_agents.py). No se verificó identidad de ediciones. En esa copia los seis suman 788 conceptos y carecen de bloques de texto fuente en la tabla de búsqueda. Fichas de catálogo y conceptos extraídos son unidades distintas. Conservaría los EPUB para cotejar las referencias y completar la fuente de lo que ya existe, sin reemplazar las cargas previas.

## Cómo se vería la diferencia en las páginas

**El doble · Heladería.** La ficha *Ice Cream Parlor* sugiere un detalle útil para el conflicto del precio, una pizarra visible para ambos. Esta variante original permite quitar una línea de explicación.

~~~text
En la pizarra, CUCURUCHO $40.

BLANCA
Son ochenta.

Nico mira la pizarra. Agarra el borrador.

Blanca le ataja la mano.
~~~

Ahora el espectador puede deducir que el precio cambió solo para su hijo. Probaría la versión contra la de la moneda del [piloto](pruebas-editoriales-writer.md). Si los dos gestos comunican lo mismo, elegiría uno.

**La marea · Playa.** Probaría una referencia fija de la costa y un objeto a la deriva para que se entienda qué vio la nieta. Conservaría la entrega del silbato como último instante. La ficha de playa ayuda a preparar el giro. El punto de corte ya lo decidió el autor.

**En la cancha · Alfonsina.** La escena ya tiene una acción, el dedo buscando el nombre, y un sonido que desaparece. Dejaría el texto intacto. Guardaría la ficha de vestuario para una escena posterior si cambia el espacio.

## Una prueba antes de cargar

Probé el [lector EPUB de Writer](../backend/app/services/document_service.py) en memoria, sin agregar libros a la base. El texto se pudo extraer. Para los dos tesauros de escenarios y el de ocupaciones, **ninguno de los 349 títulos de ficha coincidió con el nombre de capítulo asignado por el lector**. Por ejemplo, la heladería quedó bajo `index_split_077.html`. En *Emotion Amplifiers* coincidieron los 15.

Probé también enlazar el índice interno de cada EPUB con el archivo de su ficha. Se resolvieron **364 de 364 entradas**. Esa relación permitiría buscar por título, conservar el origen y evitar procesar el catálogo como cientos de capítulos de teoría.

1. Probar una selección pequeña en español con equivalencias como «heladería», «vestuario», «ómnibus» y «dueña de comercio». Conservar el título original, el libro y la ubicación.
2. Consultar una ficha cuando la escena tenga una necesidad concreta. Pedir una acción o una pregunta y permitir abstenerse. Adaptar el detalle al país y a la época. Verificar por separado las prácticas reales de una profesión.
3. Comparar la misma escena con y sin esa acción. Preguntar qué entendió el lector, qué diálogo pudo quitarse y si el cambio preservó la intención. Ampliar el catálogo si la intervención funciona en material nuevo.

La revisión fue local. No se enviaron estos archivos a proveedores externos ni se modificó la biblioteca de Writer. Los ejemplos son propuestas editoriales, sin una nueva evaluación generativa.
