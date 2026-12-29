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
- [ ] **Pozos de petróleo** (en curso)
- [ ] Tuberías más largas que el límite del juego, con bombas
- [ ] Refinería completa, sin que un líquido lleno pare los demás
- [ ] Ciencia azul: plástico, azufre, circuitos rojos
- [ ] Limpiar nidos para poder crecer
- [ ] Ciencias morada y amarilla: módulos, ácido, batería, marcos de robot
- [ ] Energía para todo eso: solar o nuclear, uranio
- [ ] Silo y cohete
- [ ] Examen final: partida nueva en bosque, por MCP, con el Factorio real

Después, para la IA local: modo MK I, que mira, explica y avisa.

Experimento posterior: si la IA de la nube completa Nauvis, repetir la misma partida con la IA local, con las herramientas y explicaciones ya pulidas, para ver hasta dónde llega. Su problema es que piensa despacio y no reacciona a tiempo, así que se mide de dos formas: con el juego en pausa mientras piensa (si sabe jugar) y sin pausa (si llega a tiempo).

Aparcado: el ordenador que enciende a la IA, limitar lo que ve y alcanza, vías elevadas, robots, muros y otras torretas, colocar edificios sueltos, varias IA a la vez.

## Multijugador (idea del usuario, para cuando se distribuya)
- Basta con que **un jugador** ponga la IA, con su propio programa por MCP o con una clave de un proveedor (OpenRouter u otros). Sirve para toda la partida.
- Un **icono de robot** en la interfaz de todos: ahí salen los avisos de la IA y ahí escribe cualquiera sus dudas. Viajan al ordenador de quien la aloja, y la respuesta vuelve a los demás.
- Quien no quiera MCP pone una clave, y se puede rotar entre los proveedores que haya configurado cuando uno agota su límite.

Lo que condiciona el diseño:
- Un mod no puede conectarse a internet. Lo hace el programa acompañante, en el ordenador de quien aloja la IA.
- Mod y programa hablan por RCON (servidor) o por UDP local (`--enable-lua-udp`, también desde el cliente de un jugador). Lo que entra por UDP se reparte a todos: mensajes cortos.
- **La clave nunca puede ir en los ajustes del mod ni pasar por el juego**: no son un sitio secreto. Se pone en el programa acompañante, que la guarda con el almacén de credenciales del sistema.
- Por decidir: quién puede dar órdenes, y si construir necesita permiso.

## Cómo se trabaja
1. Un modelo juega solo para probar las herramientas y avisa cuando una falla o falta.
2. Otro modelo programa el arreglo o la herramienta. Las pruebas de aceptación de lo nuevo se escriben antes y no las escribe él.
3. Cada cambio pasa todas las pruebas y se revisa antes de subirlo.
4. Las pruebas no se rebajan para que algo pase. Siempre se juega sobre copias.

## Estado (2026-12-29)
La partida larga de prueba va por la etapa 62, unas 17 horas de juego: 22 laboratorios y tres ciencias. Está parada porque no queda nada que investigar sin petróleo. En cuanto funcionen los pozos, sigue desde ahí.
