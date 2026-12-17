# VAPAI Writer · del encargo a una revisión filmable

## La primera prueba de Guion

Quien abra el segundo capítulo debe poder ubicar el hecho que sostiene una escena,
qué sabe cada personaje, qué se mostró y qué sigue abierto. World fija ese contexto.
Writer guarda la escritura, sus versiones y la decisión de montaje. El guionista puede
cambiar un diálogo sin crear otra versión del mundo.

**Alfonsina es una prueba de mesa.** Las tres selecciones de la lista son ficción
de ensayo. Se reciben como proyectos independientes para evitar mezclar una variante
con la biblia de una serie. El responsable editorial de cada pieza debe estar
identificado antes de repartir los archivos entre cuentas.

| Encargo de World | Trabajo en Writer | Prueba editorial |
| --- | --- | --- |
| `alf-e01` · episodio de 240 s | Desarrollar la pregunta frente a la foto, la espera y la decisión al llegar al vestuario. | El mundo produce el hecho al inicio. Alfonsina lo conoce en el minuto 4 de la ficción. Queda abierto si juega. |
| `alf-v01` · vertical de 60 s | Sostener la mirada de Alfonsina en la cancha. | La última pregunta sigue abierta. Revisar diálogo, pantalla, subtítulos y sonido para evitar anticipar lo reservado. |
| `alf-v02` · vertical de 60 s | Sostener la mirada de quien recibe las fotos. | La información llega en el minuto 1 de la ficción. El corte precede la decisión de enviar. |

El tiempo del mundo y los segundos de montaje son distintos. Antes del desglose,
anotar ambos en la escaleta. Para una escena de la obra, Dirección debe aportar
edición, capítulo, ubicación, síntesis autorizada y decisión sobre la adaptación.

## 1. Recibir con trazabilidad · implementado localmente

1. En **Projects → VAPAI World → Choose World brief**, elegir el JSON descargado de
   una revisión guardada. Revisar formato, idioma, duración, punto de vista y consigna.
2. **Import into Idea** abre la plantilla existente. El encabezado desplegable
   conserva pieza, fuentes, IDs reservados y SHA-256. Corregir la idea en Writer.
   El material original sigue asociado al proyecto aunque cambie el texto.
3. Repetir con el mismo archivo. **Open existing project** recupera la copia del
   usuario y conserva su trabajo. Si el contenido difiere bajo la misma clave, pedir
   otra revisión. La vista previa siempre representa el encargo entrante.
4. Los ensayos bloquean el envío de proyecto y de serie a Studio. Una revisión de
   adaptación sigue necesitando aprobación de Guion y autorización de Producción.

El endpoint autenticado `POST /api/projects/world-brief?preview=true` devuelve la
idea propuesta sin escritura. El mismo POST con `preview=false` importa. La clave
estable se combina con el propietario para crear el ID del proyecto. El recibo en
`template_config` incluye el documento original y su huella. El alcance de la
deduplicación es una cuenta y un proyecto existente. El borrado del proyecto elimina
su recibo. La huella identifica el contenido y por sí sola no acredita quién aprobó
la fuente. Validar el origen por el canal interno antes de trabajar con canon.

Prueba desde `backend/` con el entorno del proyecto activo,

```sh
python -m pytest -q app/tests/test_world_brief.py app/tests/test_vapai_scope.py
```

La prueba usa la copia de `alf-v01.json` de World, SQLite y el conector simulado.
El asistente de Idea no requiere generación durante la importación.

## 2. Probar el segundo capítulo · siguiente iteración

- **Guion** lee las tres selecciones por separado y redacta una escaleta cronometrada
  por pieza. Marcar cada escena con el evento y la revelación que la habilita. Registrar
  cuánto llevó reconstruir la continuidad, contradicciones y consultas a Dirección.
- **Dirección** cambia una revelación en World. **Guion** compara la revisión nueva
  con la anterior antes de incorporarla en el proyecto. Conservar texto anterior,
  cambios manuales y fuente. La prueba termina cuando el equipo puede explicar
  qué líneas se corrigen en cada corte y por qué las demás quedan iguales.
- **Desarrollo** usa el vínculo existente con Show, Season y episodio solo para una
  adaptación aprobada. Agregar primero comparación de referencias por ID y cambio
  de versión confirmado. Mantener el contexto de episodios previos sujeto al punto
  de vista de cada pieza. Verificar que la biblia o el resumen previo no introduzcan
  una revelación reservada en un prompt de escritura.

## 3. Cerrar un guion y comprobar Studio

Congelar una revisión de Fountain con pieza, idioma, versión del mundo, autor y hash.
Elegir un único proyecto de prueba y usar el [conector MCP](../backend/app/services/vapai_service.py).
Registrar proyecto, episodio, guion, enlace y huella. Probar respuesta perdida y dos
intentos idénticos. Consultar el destino antes de reenviar. Si falta certeza sobre
el resultado, Producción concilia el envío antes de cualquier reintento.

La condición de salida es un guion recuperable en Studio, una sola pieza y una
referencia verificable desde Writer. Medir minutos hasta el desglose, revisiones por
errores de continuidad y costo por segundo aceptado. Recién con esa evidencia evaluar
el envío automático. Las propuestas de hechos nuevos vuelven a Dirección en World.
El trabajo dirigido se mantiene fuera de la cola de Autopilot.
