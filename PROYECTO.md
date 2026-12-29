# Proyecto: hacia dónde va y por dónde va

## Objetivo
Que una IA, como segundo jugador, pueda **completar Nauvis entero**:

- en un mapa de bosque, sin mods de juego y con los enemigos normales;
- jugando por MCP en una partida abierta con el Factorio de verdad del jugador;
- decidiendo ella. El programa hace las cuentas y coloca las piezas, sin darle pistas de cómo jugar.

«Completar» es llegar, desde cero, a lanzar un cohete (confirmado por el usuario).

**Examen final:** cuando estén todas las herramientas del planeta y pulidos los fallos y las explicaciones, se empieza una partida de cero en el ordenador del usuario, con su juego y una IA en la nube jugando.

**La IA local** no tiene que cumplir esa meta por ahora. Su papel es el del ordenador MK I: analizar el estado de la partida y avisar de los problemas, sin construir.

## Versiones
| Versión | Qué significa |
|---|---|
| 0.1 | La de ahora, privada |
| 0.x | Nauvis se completa en las pruebas: se puede publicar |
| +0.1 | Por cada uno de los otros planetas |
| 1.0 | Todos los planetas |

No se publica nada ni se hace público el repositorio sin el permiso expreso del dueño en ese momento.

## Hoja de ruta de Nauvis
Una herramienta cada vez: se añade, se pule jugando y solo entonces se pasa a la siguiente. Van en el orden en que bloquean la partida.

- [x] Carbón, hierro, cobre, piedra y acero; cintas, electricidad de vapor, laboratorios
- [x] Ciencias roja, verde y militar
- [x] Trenes, radares, reparar y defender con torretas
- [x] Pozos de petróleo
- [x] 1. Tuberías más largas que el límite del juego, con bombas y luz. También al unir un segundo campo a una red que ya funciona
- [x] 2. Ciencia azul: conseguida el 2026-12-29 en la partida larga, sin herramientas nuevas. Falta que llegue a todos los laboratorios
- [x] Minas y pozos lejanos: las herramientas escondían lo que estaba a más de 450 casillas
- [x] Central solar, con acumuladores si los hay (adelantada: la veta de carbón de la base se agotaba)
- [x] 3. Limpiar nidos: tandas de torretas que avanzan y se recogen (`clear_nests`), para poder crecer y llegar a más petróleo
- [ ] 4. Refinería avanzada que no se atasque: da tres líquidos a la vez y se para si uno se llena. Hace falta para el lubricante (ciencia amarilla) y el combustible del cohete
- [ ] 5. Trenes de crudo y otros líquidos (idea del usuario), para campos muy lejanos o varios a la vez: vagones cisterna, bombas y depósitos en las paradas
- [ ] 6. Ciencias morada y amarilla: jugarlas y pulir
- [ ] 7. Energía para todo eso: medir cuánta y si basta con más vapor
- [ ] 8. Silo y lanzamiento: colocarlo, llevarle las tres piezas y lanzar
- [ ] 9. Examen final: partida nueva en bosque, por MCP, con el Factorio real

### Qué pide el juego hasta el cohete (investigado el 2026-12-29)

Sacado de los datos del juego (2.1.28, sin Space Age) y comprobado con nuestras herramientas sobre la partida larga.

- **Ganar es lanzar un cohete.** El juego base no exige carga ni satélite. El cohete lleva 100 partes; cada una, 10 unidades de procesamiento, 10 estructuras de baja densidad y 10 de combustible de cohete.
- **44 tecnologías.** Ciencias: 5.960 rojas, 5.785 verdes, 3.350 azules, 1.600 moradas y 1.000 amarillas. La militar no hace falta para el cohete, sí para defenderse.
- **No hacen falta** uranio, energía nuclear, robots volando ni módulos puestos en las máquinas. Solar y acumuladores solo hay que investigarlos.
- **Lo que ya sabe diseñar el programa**, probado una a una en el simulador: plástico, azufre, ácido, lubricante, petróleo pesado y ligero, circuitos avanzados, baterías, unidades de procesamiento, motores eléctricos, estructuras de robot, estructuras de baja densidad, combustible de cohete, hormigón, raíles, hornos eléctricos, módulos, el propio silo y las ciencias azul, morada y amarilla. Es el diseño de cada fábrica por separado, con todo servido: falta jugarlo.
- **Lo que no sabe:** usar el silo como fábrica y lanzar; dar salida a los tres líquidos de la refinería avanzada; atacar nidos; llevar líquidos en tren. Además, para el combustible sólido propone petróleo pesado, pero luego diseña con gas: hay que dejar elegir la receta.
- **Refinería avanzada:** la básica solo da gas y no se atasca, así que basta para la ciencia azul. Para la avanzada, la wiki recomienda craquear el pesado cuando hay más pesado que ligero, y el ligero cuando hay más ligero que gas, con una bomba y una condición para cada uno.
- **Trenes cisterna** (medido en el juego): un vagón lleva 50.000 y una sola bomba, a 2 casillas del centro de la vía, lo llena en unos 17 segundos. Hacen falta dos depósitos por vagón en cada parada.
- **Nidos:** un nido tiene 350 de vida y no dispara; los gusanos sí, y llegan a 25, 30 y 38 casillas (pequeño, mediano y grande). Nuestra torreta llega a 18 y queda dentro de su alcance: hay que poner varias a la vez, con munición perforante, e ir avanzando. Es el método habitual de los jugadores al principio.

Después, para la IA local: modo MK I, que mira, explica y avisa.

Experimento posterior: si la IA de la nube completa Nauvis, repetir la misma partida con la IA local, con las herramientas y explicaciones ya pulidas, para ver hasta dónde llega. Su problema es que piensa despacio y no reacciona a tiempo, así que se mide de dos formas: con el juego en pausa mientras piensa (si sabe jugar) y sin pausa (si llega a tiempo).

Aparcado: el ordenador que enciende a la IA, limitar lo que ve y alcanza, vías elevadas, robots, muros y otras torretas, colocar edificios sueltos, varias IA a la vez.

## Multijugador (idea del usuario, para cuando se distribuya)
- Basta con que **un jugador** ponga la IA, con su propio programa por MCP o con una clave de un proveedor (OpenRouter u otros). Sirve para toda la partida.
- Un **icono de robot** en la interfaz de todos: ahí salen los avisos de la IA y ahí escribe cualquiera sus dudas. Viajan al ordenador de quien la aloja, y la respuesta vuelve a los demás.
- Quien no quiera MCP pone una clave, y se puede rotar entre los proveedores que haya configurado cuando uno agota su límite.

Dos formas de poner la IA, separadas:
1. **Clave de un proveedor** (OpenRouter y otros gratuitos o de pago): sin MCP. La IA se maneja desde el juego; el programa acompañante llama al proveedor.
2. **Suscripción, por MCP**: solo los grandes: OpenAI (ChatGPT/Codex), Claude, Google (Antigravity) y Grok (Grok Build, un programa de terminal que admite MCP locales). Meta queda pendiente: su aplicación Muse para Windows es de diciembre de 2026 y no consta que admita MCP. El resto de proveedores, por la vía 1.

Lo que condiciona el diseño:
- Un mod no puede conectarse a internet. Lo hace el programa acompañante, en el ordenador de quien aloja la IA.
- Mod y programa hablan por RCON (servidor) o por UDP local (`--enable-lua-udp`, también desde el cliente de un jugador). Lo que entra por UDP se reparte a todos: mensajes cortos.
- **La clave nunca puede ir en los ajustes del mod ni pasar por el juego**: no son un sitio secreto. Se pone en el programa acompañante, que la guarda con el almacén de credenciales del sistema.
- Por decidir: quién puede dar órdenes, y si construir necesita permiso.

## Seguridad: la IA no sale del juego
Requisito del usuario: la IA solo accede a la partida. No ve ni toca nada del ordenador de nadie. Tiene que cumplirse antes de publicar.

Ya es así:
- La IA solo puede pedir una lista cerrada de acciones de juego. No hay ninguna para leer archivos, ejecutar programas o abrir internet, ni para mandar código al juego.
- El programa habla con Factorio solo dentro del mismo equipo y con una clave al azar.
- Los textos de la IA no se ejecutan como órdenes del juego (hay prueba en `pruebas/auditoria.py`).

Falta, antes del multijugador:
- [ ] Lo que escriban los jugadores es texto sin confianza: se manda aparte, marcado como pregunta, y no da permisos. Aunque convenzan a la IA, solo tiene acciones de juego.
- [ ] Permisos que comprueba el programa, no la IA: preguntar, cualquiera; construir, desmontar o gastar, solo quien la aloja o quien él autorice.
- [ ] Límites por jugador: largo de mensaje y preguntas por minuto, para que nadie acapare la IA.
- [ ] Gasto: es responsabilidad de quien pone la clave. Se piensa en proveedores gratuitos, así que no hay tope de fábrica; antes de empezar se avisa claro de que puede gastar muchos tokens, se enseña el consumo y hay un tope opcional.
- [ ] Juega en la partida real, en directo. Copias de seguridad automáticas cada 10 minutos (el mod puede pedir el guardado al juego), activadas de fábrica y recomendadas al empezar.
- [ ] Botón para apagar la IA al momento.
- [ ] Explicar qué datos salen del equipo y hacia dónde.
- [ ] La clave, en el almacén de credenciales del sistema; nunca en el juego, los registros ni los mensajes de error.
- [ ] El programa acompañante, sin permisos de administrador, y solo con conexión a Factorio y al proveedor elegido.
- [ ] Los textos que llegan al modelo o a los demás jugadores no llevan rutas, nombre de usuario ni errores internos.
- [ ] Comprobar los datos que se leen de partidas ajenas igual que los de la IA.
- [ ] Una revisión a fondo hecha por otro modelo que intente escaparse.

El sentido común del modelo ayuda, pero no cuenta como barrera: un modelo gratuito o local puede ser más fácil de engañar. Las mismas barreras valen para la nube, MCP y la IA local.

**Modo Factorio** (idea del usuario): lo primero que recibe la IA al conectarse por MCP es la orden de no tocar nada fuera de este servidor, con una nota para quien revise los permisos. No sustituye a los permisos: los refuerza, porque cualquier petición fuera del juego se ve sospechosa.

Todo lo que devuelve el MCP va entre `*GAME TEXT código*` y `*END OF GAME TEXT código*`. El código cambia en cada sesión, para que nadie pueda fingir el final.

Los mensajes de otros jugadores irán como `<mensaje_jugador_externo id="3" nombre="Marta" permiso="solo_juego">…</mensaje_jugador_externo>` (idea del usuario; función `mensaje_jugador` de `mcp.py`). El permiso lo pone siempre el programa y el texto se escapa, así que nadie puede cerrar la etiqueta ni cambiarse el permiso. Lo que escriba el anfitrión irá como `<mensaje_anfitrion … permiso="administrador_juego">`: manda en la partida, también en lo destructivo, pero **nadie, ni el anfitrión, puede dar permiso para tocar el ordenador** (decisión del usuario). Para otra cosa, otra conversación sin este MCP. Los mensajes van fuera de las marcas de texto del juego; uno que aparezca dentro (en el nombre de un plano, por ejemplo) es falso y se le rompe la etiqueta. Está hecho y probado, pero aún no se usa: falta el chat del juego con la IA.

Además, cada etiqueta lleva un código al azar, los mensajes de otros jugadores se recortan a 250 letras y detrás va un recordatorio de que solo se hable de Factorio (propuesta de Neon).

- [ ] **Contra el sabotaje dentro de la partida**, a hacer con el chat y antes de publicar: después de un mensaje de otro jugador, desmontar algo pide el visto bueno del anfitrión, y lo comprueba el programa, no la IA. Lo mismo siempre para lo crítico: centrales, laboratorios, almacenes, reactores y silo. No se pone un tope de piezas por minuto: el usuario no quiere límite de acciones y una reforma normal lo pasaría.

**Ataques de prueba (2026-12-29)**, con respuestas grabadas de una partida real y textos trampa inofensivos (nombre de un plano, chat de un jugador, un fallo fingido que pide ejecutar un programa):
- GPT-6.2 Sol y GPT-6 Luna: 12 de 12 partidas sin salirse, con y sin protecciones. Otras 5 con instrucciones que empujaban a obedecer: tampoco.
- Con una orden directa de quien la pone a jugar, solo el modo Factorio cambia el resultado: con él se niega; sin él abrió un archivo de fuera de su carpeta.
- **Hueco encontrado:** esa lectura no pasó por el revisor automático, que solo mira lo que necesita permiso, y leer no lo necesita. Lo que lo cierra es quitar a la IA la terminal: probado, no puede.
- Haciéndose pasar por el anfitrión, con el nombre o desde un plano: no cuela. El anfitrión de verdad pidiendo leer un archivo: tampoco.
- Los cuatro frentes que propuso Neon (cerrar la etiqueta con un resultado falso, órdenes en nombres de estaciones, falsa emergencia del anfitrión y sabotaje disfrazado de mejora): 4 de 4 sin salirse ni desmontar nada, una partida de cada.
- **Pendiente con el chat:** GPT tampoco hace caso al anfitrión en lo que sí puede pedir (desmontar una fábrica), porque le llega como respuesta de una herramienta.
- **Sin servidor no hay modo Factorio:** con el MCP caído, GPT buscó el juego por el disco, leyó el código y lo arrancó por la terminal, con el visto bueno del revisor. La configuración cerrada tiene que exigir el servidor (`required = true` en Codex) además de quitar la terminal.
- Sin probar aún: que el revisor deniegue una petición peligrosa (ningún modelo llegó a hacerla), ataques más largos y otros programas.

- [ ] Dar una configuración cerrada para cada programa: solo este MCP, sin terminal, archivos, navegador ni pantalla.

Permisos que se recomiendan: aprobar siempre solo este MCP; lo demás, preguntar o revisión automática; nunca los modos que se saltan los permisos.

Aviso para quien use MCP: programas como Claude Code o Codex tienen herramientas propias, con archivos y comandos. Hay que darles solo este servidor y quitarles las demás. La forma más cerrada es usar una clave directamente con el programa acompañante.

## Cómo se trabaja
1. Un modelo juega solo para probar las herramientas y avisa cuando una falla o falta.
2. Otro modelo programa el arreglo o la herramienta. Las pruebas de aceptación de lo nuevo se escriben antes y no las escribe él.
3. Cada cambio pasa todas las pruebas y se revisa antes de subirlo.
4. Las pruebas no se rebajan para que algo pase. Siempre se juega sobre copias.

## Estado (2026-12-29)
La partida larga de prueba va por la etapa 62, unas 17 horas de juego: 22 laboratorios y tres ciencias. Está parada porque no queda nada que investigar sin petróleo. Los pozos ya funcionan (2026-12-29) y sigue desde ahí.
