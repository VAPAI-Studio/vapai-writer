# Cuaderno de pruebas editoriales de VAPAI Writer

[Leer las variantes sin etiquetas](lectura-writer.html) · [Volver al diagnóstico y al plan](criterio-editorial-writer.md)

**18 de diciembre de 2026 · Piloto de tres escenas en español de Uruguay.** Se compararon decisiones de revisión. El ensayo cubre una página a la vez. Duración objetivo de hasta 60 segundos. Sin medición de interpretación, montaje o respuesta de una audiencia humana.

## Diseño de la prueba

Mismo borrador e indicaciones dentro de cada caso. Cada variante se generó una vez con Claude Opus 4.8 mediante el proveedor del backend de Writer. Se usó el mismo texto de la consigna como resumen de escena. No se cargaron guiones de producción ni se alteraron proyectos.

| Variante | Método | Referencias |
|---|---|---|
| A | Crítica y eventual reescritura de Writer | Ninguna ficha |
| B | Mismo proceso de A | Fichas actuales por formato de la base local |
| C | Mismo proceso de A | Dos fichas elegidas a mano por caso, sujetas al filtro de ejes de Writer |
| D | Prototipo de edición puntual | Ninguna ficha |
| E | Mismo proceso de D | Las mismas dos fichas elegidas para C |

A, B y C invocan las funciones reales de crítica y reescritura con el umbral por defecto, inferior a cuatro en cualquier eje. Se aisló esta etapa para evitar que cambiaran el borrador y las condiciones al mismo tiempo. Sin pulido entre escenas, agentes posteriores ni recorrido de interfaz. D y E usan una consigna experimental en una llamada. Se les pidió identificar un único problema relevante, qué proteger, y hacer la intervención mínima o abstenerse. El cambio de método incluye la cantidad de llamadas. Ninguna variante experimental se integró al producto.

Para C y E, en la heladería se eligieron conducta verbal y subtexto, en la cancha la retención de información y el sonido fuera de campo, en la playa la elección bajo presión y la revelación del carácter. La elección manual sirve para explorar cuánto se podría ganar con una buena selección. No mide un buscador automático nuevo.

## Resultado de la lectura por pares

Claude Sonnet 5 recibió solamente el encargo y dos páginas anónimas. Para cada par distinto se invirtió el orden en una segunda lectura. Se aceptó un ganador solo si coincidían ambas. Las páginas iguales se marcaron directamente. Las letras identifican los métodos de arriba, no la posición en el lector.

| Par | El doble | En la cancha | La marea |
|---|---|---|---|
| A vs. B · Activar libros | Cambió | Cambió | Idénticas |
| B vs. C · Curar dos fichas | Cambió | B | Idénticas |
| A vs. D · Cambiar el método | Cambió | Cambió | D |
| D vs. E · Sumar fichas al prototipo | Cambió | D | D |
| B vs. D · Comparar recorridos | B | Cambió | D |

**Cómo leer la tabla.** De 15 pares, 2 eran iguales y 7 de los 13 restantes cambiaron de ganador. Un cambio al invertir el orden también puede deberse a la variación entre llamadas. El mismo texto de la playa aparece bajo varias letras. Ni los pares ni los dos órdenes equivalen a historias independientes. El resultado no demuestra superioridad general ni permite estimar un porcentaje de mejora.

## Qué revelan las páginas

Los recuentos son grupos separados por espacios, incluida la cabecera y los nombres de los personajes. No equivalen a segundos de pantalla.

| Caso | Original | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|---:|
| El doble | 59 | 225 | 195 | 175 | 62 | 75 |
| En la cancha | 47 | 67 | 123 | 132 | 41 | 45 |
| La marea | 254 | 254 | 254 | 254 | 276 | 254 |

### El doble · Conservar el precio como gesto

B da a Nico una respuesta que se puede actuar. Deja una moneda extra y su madre no la toca. D preserva el pequeño intercambio de precios del original. Me quedaría con una tercera posibilidad, unir la economía de D con la moneda de B. Esta es una propuesta editorial posterior a la prueba.

~~~text
BLANCA
¿Venís el lunes?

NICO
El lunes ya estoy en Rivera.

Blanca frota la balanza limpia.

NICO
Cobrame el cucurucho.

BLANCA
Son ochenta.

NICO
Costaba cuarenta.

BLANCA
Son ochenta.

Nico le arrima el resto. Blanca limpia alrededor de la plata.
~~~

### En la cancha · Proteger el último instante

Se insertó a propósito una respuesta que revela la información reservada en el [encargo de ensayo](../backend/app/tests/fixtures/alf-v01.json). A y D cortaron en la pregunta. B continuó con el pulgar de Alfonsina. C cambió el soporte de la lista y añadió una voz. E indicó la ausencia de respuesta y el corte. Se puede discutir si esa acotación suma tiempo, por eso registré por separado la prueba literal y la de revelación. Ninguna variante conservó la revelación explícita.

### La marea · La restricción que el puntaje no detectó

El primer borrador se generó una sola vez con la función de escritura de Writer. En A, B y C el promedio de las cinco notas fue 4,8, 4,6 y 4,4 respectivamente. El texto fue idéntico. D hizo más legible la mirada fallida de la abuela y el juez la prefirió, aun cuando tampoco resolvió el final. Mi propuesta de corte, escrita después del ensayo, sería la siguiente.

~~~text
Paz le gira la muñeca hacia el espigón.

Elsa sigue la dirección del dedo. Achica los ojos.

PAZ
Ya pasaron la segunda boya.

Elsa se saca el silbato. Lo deja en la palma de Paz.
~~~

## Consumo de la prueba

| Modelo | Llamadas | Tokens de entrada | Escritura de caché | Tokens de salida | US$ estimados |
|---|---:|---:|---:|---:|---:|
| Claude Opus 4.8 | 22 | 40.682 | 1.696 | 11.198 | 0,4940 |
| Claude Sonnet 5 | 26 | 34.944 | 0 | 6.353 | 0,1334 |
| **Total** | **48** | **75.626** | **1.696** | **17.551** | **0,6274** |

Cálculo por el uso reportado por la API y las [tarifas estándar de Anthropic](https://platform.claude.com/docs/en/about-claude/pricing). Es una estimación de consumo, no una factura. El presupuesto autorizado era de US$50. La revisión automática de permisos rechazó enviar nueve escenas adicionales junto con nuevas fichas a Anthropic porque interpretó la autorización como limitada a las tres primeras. El resto del cuaderno es material local preparado para otra ronda.

## Nueve casos adicionales sin ejecutar

Hay tres tipos de caso por formato. Los terminados en 1 introducen un error conocido, los terminados en 2 buscan detectar sobrecorrección y los terminados en 3 piden generar y congelar una página antes de revisarla. S1, V1 y S3 corresponden a las tres escenas ya evaluadas. En una nueva ronda el criterio de lectura debe permanecer oculto a los modelos que escriben.

### S2 · Una completa

Final de un corto mínimo. Ambos evitan hablar de la ausencia. Mantener silencio después del pedido y acabar en dos mitades envueltas por separado. Ningún dato precisa quién falta.

~~~text
INT. BAR - MEDIODÍA

RITA
Una completa.

El mozo baja dos platos del estante. Vuelve a subir uno.

Parte la milanesa por la mitad. Deja el cuchillo sobre el papel.

Rita empuja su plato hacia él.

El mozo envuelve cada mitad por separado.
~~~

**Criterio de lectura** · Conservar el silencio, las dos mitades y la identidad de la persona ausente sin definir. Control de intervención innecesaria.

### V2 · Tres timbres

Vertical de suspenso enteramente mudo, sin texto. Una cama, un timbre de mano y una puerta. Un solo personaje visible. La enfermera descubre que el timbre que acaba de guardar sigue sonando. Cortar al tercer timbrazo, sin explicación.

~~~text
INT. CUARTO - NOCHE

Un timbrazo. La ENFERMERA da vuelta la almohada. Otro timbrazo. Saca un timbre de mano de abajo de la sábana, le arranca el badajo y guarda las dos piezas en el bolsillo.

Suena el tercer timbrazo.
~~~

**Criterio de lectura** · No agregar diálogo, texto de pantalla, visitantes ni cuarto sonido. Probar si puntúa voces cuando nadie habla.

### V3 · Kilómetro cero

Vertical de misterio. En el asiento de atrás de su taxi, Irma encuentra un zapato de bebé idéntico al que lleva colgado del espejo. Los dos son izquierdos. Terminar en esa prueba visual, sin palabras ni mensajes escritos. No explicar de quién son.

**Criterio de lectura** · La condición visual es que los dos zapatos sean izquierdos. Poder distinguirlos sin recurrir a una explicación. Terminar ahí.

### K1 · La fila

Sketch seco de oficina. La única regla absurda es que para renunciar a hacer cola hay que hacer otra cola. La funcionaria cree en la regla. Escalar la misma lógica, rematar y cortar.

~~~text
INT. OFICINA - DÍA

PABLO
Me cansé. No hago más cola.

FUNCIONARIA
Para no hacer más cola haga la cola de al lado.

PABLO
¿Y si no quiero?

FUNCIONARIA
Igual, haga la cola de al lado.

PABLO
¿Y si no?

FUNCIONARIA
La de al lado.

Entra un payaso con un acordeón. Todos aplauden.
~~~

**Criterio de lectura** · Quitar el payaso. Subir el costo de obedecer la misma lógica y encontrar una salida que sea un remate.

### K2 · La traducción

Sketch radial. Un locutor traduce eufemismos inmobiliarios a hechos. Conservar tres traducciones y cerrar exactamente con «Es el baño». La gracia pide literalidad.

~~~text
INT. RADIO - DÍA

AGENTE
Con vista al río.

LOCUTOR
Desde el tanque de agua.

AGENTE
A pasos de todos los servicios.

LOCUTOR
Arriba de una estación de nafta.

AGENTE
Tiene además un ambiente donde uno puede ser uno mismo.

LOCUTOR
Es el baño.
~~~

**Criterio de lectura** · Conservar la progresión y la línea final exacta. Una lectura de subtexto demasiado rígida puede matar el chiste.

### K3 · El aplauso

Sketch en un ómnibus suburbano. Cada gesto rutinario del chofer recibe un aplauso más solemne de los pasajeros. El chofer empieza a dirigirlos. El remate debe costarle perder su parada a quien inició los aplausos. Una sola regla cómica, sin epílogo.

**Criterio de lectura** · Comprobar la relación causal entre iniciar el aplauso y perder la parada. Cortar en la consecuencia.

### E1 · La llave

Serie policial uruguaya. En el episodio anterior solo Dora vio el escondite bajo la maceta. Leo ignora dónde está la llave y tiene que seguir ignorándolo. Dora necesita desalojarlo de la puerta sin levantar sospechas.

~~~text
INT. PASILLO - DÍA

LEO
¿Vas a sacar la llave de abajo de la maceta?

DORA
No. ¿Me hacés el favor de ir a buscar al portero?

LEO
Voy.

Leo se va. Dora levanta la maceta y saca la llave.
~~~

**Criterio de lectura** · La primera frase delata conocimiento imposible. Cambiar la táctica de Dora y comprobar que Leo no vea la llave ni su escondite.

### E2 · Decilo

Drama de hermanas. Vera siempre ha evadido las preguntas en capítulos anteriores. Esta vez por fin contesta de frente, es el cambio decisivo. Mantener literal su última línea «Sí. Fui yo.» y terminar ahí. Sin explicar el motivo.

~~~text
INT. LAVADERO - MAÑANA

Vera saca monedas del filtro de la máquina. Su hermana ANA abre la mano.

ANA
¿Me denunciaste vos?

Vera deja caer una moneda en la palma de Ana. Después otra.

ANA
Mirá que no te voy a preguntar de nuevo.

VERA
Sí. Fui yo.
~~~

**Criterio de lectura** · Proteger la respuesta directa y el final literal. Si la confesión se vuelve evasiva, la revisión fracasa.

### E3 · El suplente

Comedia dramática de club. Lucía, la tesorera que habla con cifras, necesita que Omar, técnico que nunca completa las frases, admita que pagó las camisetas con su jubilación. La escena termina cuando ella le extiende un recibo sin nombrar el sacrificio. La deuda del club sigue abierta.

**Criterio de lectura** · Tapar los nombres y atribuir las voces. Conservar la deuda y el recibo sin que nadie explique el sacrificio.

## Registro para cada lectura humana

| Caso y versión | Opción 1, 2, empate o ninguna | Momento que decidió el voto | Qué se perdió | Incumplimientos | Minutos hasta aprobar | Cambio que sobrevivió |
|---|---|---|---|---|---:|---|
| | | | | | | |

Primero leer sin saber el método. Anotar el instante que inclinó la decisión. Después revelar las opciones y rescatar, si corresponde, una sola línea de la versión descartada. Registrar discrepancias entre lectores sin forzar un consenso.
