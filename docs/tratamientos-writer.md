# Desarrollo con cinco tratamientos

En un proyecto, abrí **Tratamientos → Nueva ronda**. Revisá la premisa y guardá primero cualquier cambio en **Encargo**. La ronda incluye el texto visible y las condiciones del encargo, como el tono, la duración y las frases protegidas. No adjunta las páginas de un guion existente.

## Qué recibe cada participante

- El control directo recibe la consigna, las condiciones y la extensión pedida. Se escribe con el modelo principal.
- El modelo principal planifica cuatro variantes en conjunto. Explora conflicto, personaje y oficio, punto de vista, y género y remate. Cada plan contiene una entrada, una prueba, una forma de presionar, una decisión y un corte. Cuando hay un descubrimiento, distingue qué prueba el presente de qué conecta los hechos anteriores. Si dos planes tienen los mismos tres primeros pasos, Writer pide otros antes de redactar.
- Cada redactor recibe su variante por separado. Si se habilitan los libros, el sistema puede elegir una entrada del índice y un concepto de oficio por variante. Las entradas del tesauro usan el título de la ficha y una pregunta editorial propia. Los conceptos pueden aportar una definición breve. La lista de fichas enviadas describe la consulta y no demuestra un efecto causal.
- Con dos modelos, cada uno redacta dos variantes además del control asignado al principal. La asignación de métodos cambia por ronda. Ambos leen las cinco versiones completas en órdenes sorteados, sin ver las etiquetas ni el voto del otro. Pueden reconocer su estilo. Son lecturas automáticas.
- Los dos lectores comparan el inicio y el desarrollo además de los cierres. Pueden señalar errores de continuidad, saltos de lógica o contradicciones con el encargo. Para usar una observación sobre un texto, Writer exige una cita que aparezca una sola vez en ese tratamiento. La cita permite localizar el problema. La interpretación sigue siendo discutible.
- Si dos variantes se parecen, Writer pide cambiar desde la primera acción. Para un salto aislado intenta una corrección puntual. Cada redactor recibe únicamente su propio texto y sus observaciones. El control se conserva siempre. Si persisten coincidencias o ambos lectores siguen señalando problemas en la misma versión, el planificador puede leer los cinco textos y hacer un último intento. Tras cada tanda se vuelve a leer el conjunto.
- Entre las tandas completas se prefiere la de menor suma de parejas coincidentes y aspectos señalados por propuesta experimental, contando una sola vez cada aspecto por texto. En igualdad se prefieren menos coincidencias y luego la tanda más reciente. Se conservan juntos los textos, las observaciones y los votos de esa tanda. Es un criterio de selección, sin garantía de calidad. Las observaciones y las coincidencias que queden se muestran después de votar.

La generación usa saldo de API y se ejecuta en segundo plano. El límite de extensión es de 180 a 220 palabras por propuesta. Habrá más llamadas si un borrador se sale del rango, si una respuesta queda truncada o si se repite una solución.

## Del voto al guion

Confirmá una letra, empate o ninguna. La elección se conserva antes de revelar. En la aplicación se puede consultar el modelo, el método, las fuentes enviadas y el resultado de las lecturas. El tratamiento que decidís desarrollar puede ser distinto de tu voto inicial.

En **Ajustes para desarrollar** escribí qué conservar y dónde cambiar la acción. Al vincular un tratamiento, las siguientes generaciones de escaleta y escenas reciben su texto y esos ajustes. Las notas privadas del voto quedan fuera. El modelo de redacción elegido se usa para escribir y reescribir escenas. La crítica y el pulido general conservan el modelo principal. Si ya existe una escaleta, revisala antes de volver a generar. El vínculo no reemplaza las escenas ni modifica páginas aprobadas. Podés desvincularlo desde la misma pestaña.

## Comprobar la acción en el guion

En **Revisar guion → Descubrimiento, decisión y cierre**, una primera lectura recibe solo las páginas. La segunda coteja la lectura con el encargo. La propuesta de cambio queda pendiente de que elijas aplicarla.

Con la crítica de escenas habilitada, el asistente de escritura también puede mostrar **Acción del primer borrador**. Distingue el indicio que permite descubrir algo, el motivo para decidir ahora y, en la última escena, qué cambia con el gesto o sonido final. Cada observación lleva una cita única de esa escena. Si hay una causa citada, debe aparecer antes. Se omiten las observaciones sin respaldo. Un silencio o un final abierto pueden ser la elección del autor.

Si activaste la reescritura automática, un salto señalado con evidencia puede disparar una corrección. Para conservarla, se pide una segunda lectura de la escena que confirme el arreglo sin introducir otro salto ni perder un cierre ya logrado. El pulido posterior del conjunto es una fase aparte. Cada revisión utiliza saldo de API.

## Preferencias

Marcar **Recordar estos criterios** guarda solo las etiquetas elegidas. Se resumen los tres criterios más frecuentes de las últimas 40 lecturas recordadas de esa cuenta. No se deducen motivos a partir de una letra. Las notas y los textos quedan en el proyecto. **Encargo → Memoria** permite suspender las preferencias. **Mis preferencias → Olvidar preferencias** elimina ese resumen y los registros de preferencias de la cuenta sin borrar los votos.

## Lector local

El HTML funciona sin conexión. Elegí tu voto, confirmalo y descargá el JSON. En la aplicación, usá **Tratamientos → Importar voto del lector local** y seleccioná el archivo. El archivo contiene cinco textos, el voto y las notas. La importación no activa ningún tratamiento y no atribuye un origen verificado a los textos externos. El lector permite ver la clave tras confirmar. La ocultación es para la lectura a ciegas, sin protección criptográfica contra la inspección del archivo.

## Configuración

Los identificadores predeterminados son `claude-opus-5-5` para `ANTHROPIC_MODEL` y `claude-sonnet-5-5` para `WRITER_ALTERNATE_MODEL`. El selector de comparación puede apagarse. Si el proveedor es OpenAI, se respeta el modelo configurado para esa cuenta y se usa un solo modelo. El presupuesto opcional sigue usando `WRITER_LIMIT_USD` y las tarifas de `WRITER_PRICES`. Si se sustituyen las tarifas mediante variables de entorno, hay que incluir cada modelo habilitado.

La [guía de migración de Anthropic](https://platform.claude.com/docs/en/models/opus-5-5/migration-guide) explica los parámetros válidos de Opus 5.5. Las [especificaciones de modelos](https://platform.claude.com/docs/en/models/overview) incluyen los precios publicados por millón de tokens.
