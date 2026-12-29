# Compañero IA de Factorio

Un modelo de IA juega contigo a Factorio como segundo jugador. Mira la base, decide qué hace falta y lo construye: fábricas, minas, centrales eléctricas y laboratorios, conectados con cintas, tubos y postes.

**La IA decide qué hacer. El programa hace las cuentas y coloca las piezas.** No usa planos hechos. Cada fábrica se diseña en el momento, se prueba en un simulador y solo después se paga con tus materiales y se pone en el mapa.

> Versión 0.1, en desarrollo. **Nunca toca tu partida:** siempre trabaja sobre una copia.

> **El 100 % del código de este proyecto lo ha escrito una IA.** El autor pone la idea, decide y prueba, pero no ha escrito el código. Los detalles están en [Hecho con IA](#hecho-con-ia).

## Hecho con IA

- **Quién ha escrito el código:** sobre todo Claude (Anthropic). Desde finales de diciembre de 2026, buena parte de los arreglos y herramientas los programa Gemini (Google) por encargo de Claude, que los revisa. Los cambios de Gemini lo dicen en su commit.
- **También son de IA** las pruebas, la documentación y este README. Un asistente de ChatGPT revisa el código y ha encontrado fallos reales.
- **Qué hace la persona:** la idea, las decisiones de diseño, las reglas y las pruebas de uso.
- **Qué implica:** ninguna persona ha revisado el código línea a línea. Lo que lo respalda son las pruebas automáticas, que se pasan dentro de Factorio antes de subir cada cambio. Reducen los fallos, pero no los descartan.
- **La excepción:** la calculadora opcional de `mods/factorio-calc-ingame` es una adaptación, hecha con IA, del trabajo de otras personas. Están en [Créditos y licencias](#créditos-y-licencias).

## Qué sabe hacer

- **Fábricas:** calcula lo que hace falta, diseña la fábrica, la prueba en el simulador y la conecta.
- **Minas y pozos:** hierro, cobre, carbón, piedra y petróleo, hasta unas 1.000 casillas de la base si la zona está explorada.
- **Transporte:** cintas, tuberías (las largas, con sus bombas) y una red de trenes compartida. `connect` también reparte lo que le sobra a una mina, una fábrica o un tren.
- **Electricidad:** centrales de vapor y solares. Las solares llevan acumuladores para la noche si los hay.
- **Investigación:** laboratorios y cola de tecnologías, con una previsión de lo que va a faltar.
- **Exploración:** radares, y la lista de vetas libres que se conocen.
- **Defensa y ataque:** torretas donde han atacado, reparaciones, y limpieza de nidos con tandas de torretas que avanzan y se recogen (`clear_nests`).
- **Tus planos:** los coloca y conecta sus entradas y salidas.

## Por dónde va

El objetivo es que la IA complete Nauvis: empezar de cero y lanzar un cohete. **Todavía no lo ha hecho.** La hoja de ruta está en [PROYECTO.md](PROYECTO.md).

En la partida larga de prueba, empezada de cero y sin mods de juego, juega Gemini por MCP. A 29 de diciembre de 2026 lleva unas 19,5 horas de juego:

- Ha llegado a la ciencia azul, aunque hace poca y no llega a todos sus laboratorios.
- Tiene refinería, plástico, circuitos avanzados, trenes, minas lejanas y centrales solares.
- Un ataque le rompió 884 piezas y las rehízo ella sola.

**No es una partida seguida ni un examen.** Va por partes: cuando la IA encuentra un fallo de las herramientas, avisa, se arregla y continúa. Además, el juego se para mientras piensa.

**Lo que falta para el cohete:** una refinería avanzada que no se atasque, trenes de líquidos, las ciencias morada y amarilla, más electricidad, y el silo con su lanzamiento.

## Qué necesitas

- **Factorio 2.1** instalado (Steam o la versión de la web). Probado con 2.1.28 en Windows 11.
- **Python 3.12 o más nuevo.** No hay que instalar nada más.
- **Un modelo de IA** con una API compatible con OpenAI: en tu equipo (llama.cpp, LM Studio, Ollama...) o en la nube.
- Unos 2 GB de memoria libre para el juego y el simulador, aparte del modelo.

## Empezar

1. Descarga el repositorio y entra en su carpeta.
2. Pon en marcha tu modelo.
3. Escribe:

```
python ia.py jugar "nombre de tu partida"
```

La primera vez se crea `config.toml`. Si tu modelo no está en `http://127.0.0.1:8080/v1`, cambia la dirección ahí y repite el comando.

¿Sin partida? Empieza una nueva, sin mods:

```
python ia.py jugar --nueva --sin-mods
```

Para comprobar la instalación sin usar ningún modelo, añade `--turnos 0`: prepara la copia y enseña lo que vería la IA.

## Elegir el modelo

En `config.toml`, sección `[modelo]`:

| Campo | Qué es |
|---|---|
| `url` | Dirección de la API, por ejemplo `http://127.0.0.1:1234/v1` |
| `nombre` | Nombre del modelo en ese servidor |
| `clave` | Clave de la API. Mejor `"env:MI_VARIABLE"`, que la lee de una variable de entorno |

**En la nube se gasta tu cuota.** Una partida de 40 turnos ronda los 50.000 o 100.000 tokens de respuesta, más lo que se envía en cada turno.

Si usas llama.cpp, `python ia.py modelo` lo arranca y enseña en directo lo que piensa (rellena antes la sección `[local]`). Con `ritmo` puedes limitar los tokens por segundo para que el equipo haga menos ruido.

## Comandos

| Comando | Qué hace |
|---|---|
| `python ia.py jugar PARTIDA` | Copia la partida y deja jugar a la IA. `--turnos 40`, `--nueva`, `--sin-mods`, `--semilla 123` |
| `python ia.py seguir` | Sigue donde lo dejó |
| `python ia.py estado` | Enseña lo que ve la IA |
| `python ia.py ver` | Abre Factorio para mirar la copia mientras juega |
| `python ia.py mcp` | Servidor MCP |
| `python ia.py probar` | Pasa todas las pruebas (unos 14 minutos). `--rapido`: solo las que no abren Factorio |
| `python ia.py parar` | Cierra la copia y el simulador |

La copia queda en `datos/partida/saves/actual.zip`. Si te gusta lo que ha hecho, cópiala tú a tu carpeta de partidas con otro nombre. Para abrirla tendrás que tener los mods `companero-ia` y `simulador-ia`, de la carpeta `mods`.

## Usarlo desde otro programa (MCP)

El servidor MCP da las mismas acciones y el mismo prompt a cualquier programa compatible (Claude Code, Claude Desktop, LM Studio...). Prepara antes una partida con `python ia.py jugar PARTIDA --turnos 0` y después:

```
python ia.py mcp --config
```

Copia lo que sale en la configuración de tu programa.

## Logros

**Con estos mods no se consiguen los logros normales de Steam.** Factorio los desactiva en cualquier partida con mods, y además este programa usa comandos de consola, que también los desactivan. Como todo ocurre en una copia, **tu partida original conserva los suyos**. Si sigues jugando en la copia, ahí ya no.

## Qué falla o falta

### Todavía no mejora una base de forma fiable

Estas rondas son con modelos locales y con versiones anteriores de las herramientas. **No se ha cumplido el objetivo de mejorar la base en al menos 2 de cada 3 partidas**.

La prueba: Qwen 27B juega 40 turnos sobre una base ya avanzada, con 10 laboratorios. Después se mide cuánto investiga en 20 minutos de juego y se compara con el mejor tramo de 20 minutos de la misma base sin tocar. Cuenta como mejora un 5 % más, o que llegue una ciencia que antes no llegaba. Entre ronda y ronda se corrigieron las herramientas y el prompt.

| Ronda | Partida 1 | Partida 2 | Partida 3 | ¿Vale? |
|---|---|---|---|---|
| 1 | 0 % | no se jugó | no se jugó | No |
| 2 | +39 % | +50 % | +49 % | No: anunció como terminada una fábrica que estaba parada |
| 3 | −24 % | −16 % | −15 % | No: gastó ciencia militar, que la medida cuenta como nueva, pero investigó más despacio y dejó fábricas sin funcionar |
| 4 | +50 % | +7 % | +12 % | No: había fallos de las herramientas que el contador no veía |
| 5 | −50 % | 0 % | −11 % | No |
| **6** | **−50 %** | **−28 %** | **+50 %** | **No: solo mejora 1 de 3** |

En la ronda 6 no hubo errores internos de las herramientas; sí rechazaron algunas acciones, explicando el motivo.

**Por qué falla.** La IA aumenta las ciencias básicas, pero la cola de investigación llega a tecnologías que piden ciencia militar. En esa base solo la reciben 5 de los 10 laboratorios, así que los demás se paran. La IA lo ve tarde y no le da tiempo a terminar la cadena militar, que es larga. La base sin tocar también se frena al llegar a esas tecnologías: comparada con ella en los mismos minutos, la ronda 6 investiga más en las tres partidas, pero la medida fijada antes de jugar es la del mejor tramo y no se ha cambiado.

**Con otro modelo pasa algo parecido.** Muse Glimmer 1.5 30B, con la misma versión y la misma medida que la ronda 6, dio +17 %, +2 % y 0 %: también 1 de 3. Es bastante más rápido (de 2 a 5 minutos pensando por partida, frente a 22–37 de Qwen), pero en 2 de las 3 partidas se atascó un turno repitiendo acciones hasta agotar el límite de tokens.

**Qué ha cambiado desde esas pruebas.** La previsión ya cuenta cuántos laboratorios tienen cada ciencia, y avisa si los demás se van a parar. La IA sabe en todo momento cuántas acciones le quedan. Y si se pone a encadenar acciones al pensar, se corta y se le pide la respuesta; esto último solo funciona si el modelo se arranca con `python ia.py modelo`. **Todavía no se ha medido si con esto mejora.**

**Avisos de fallos.** Si al pensar el modelo sospecha que una herramienta se equivoca, el programa lo apunta solo en `resultados/avisos.jsonl`, con las últimas jugadas, aunque el modelo no lo mande y sin gastarle una acción. Son sospechas: algunas son malentendidos suyos. Ese archivo se queda en tu equipo. También se corta al modelo si cambia de opinión sin parar (solo con `python ia.py modelo`). Cada corte, respuesta no válida o fallo se guarda ahí con el motivo y lo que estaba pensando. Para repasarlo todo: `python ia.py avisos`. Lo que sale por la pantalla de `python ia.py modelo` se guarda entero en `resultados/modelo.log`.

**En una partida nueva, sin mods, avanza muy despacio.** En 40 turnos montó una central pequeña y un laboratorio, que se quedó sin conectar a la luz. No llegó a investigar nada. A Muse le pasó lo mismo.

### Otros límites

- **Solo suelo de Nauvis.** No construye en otros planetas ni en plataformas espaciales.
- **Trenes.** Cada línea lleva un solo material sólido. Las líneas comparten una red de vías dobles, una por sentido, unidas por cruces de cuatro brazos (34×34) y con semáforos: en cada tramo hay un tren como mucho, y en un cruce entra uno cada vez. Una vía puede atravesar a otra a nivel, siempre en recto y con semáforo de cadena antes, así que una línea no parte la base en dos. Antes de arrancar, y cada vez que la IA mira el estado, el programa recorre la red en el juego; si falta un semáforo o hay una vía o un tren de más, para todos los trenes. Si no hay sitio o material para la red, la línea va suelta, con un tren en su propia vía.
- **Lo que no hacen los trenes.** No usan vías elevadas. En un sitio muy lleno puede no caber otra línea, y entonces lo dice. Cada línea carga en una mina o fábrica, o en dos que hagan lo mismo y estén cerca: cada una llena un vagón. Los brazos y las cintas de las estaciones dependen de lo que haya investigado y en el almacén; con lo mejor, una línea llega a llenar una cinta azul (2.700 por minuto), y nunca descarga en más de una cinta. El carbón de los cofres que rellenan las locomotoras se repone a mano; sin carbón para el viaje, un tren se queda en su estación. Y, como en el juego normal, un tren sí puede atropellar a quien cruce la vía.
- **Minas.** Aprovechan la veta: filas compactas en horizontal o vertical (con cintas subterráneas, si están investigadas) y taladros sueltos en los huecos. Las cintas nuevas rodean el mineral si pueden.
- **Radares.** `radar` pone uno con luz en el lado de la base que elija la IA. Descubre terreno poco a poco, hasta unas 450 casillas, y el estado dice qué vetas libres se conocen.
- **Mods.** `inspect` enseña la ficha de cualquier objeto o máquina de la partida: recetas, casillas, energía, módulos y bocas de fluidos. `build` solo sabe colocar máquinas del juego normal; las de mods se ponen con planos tuyos.
- **Tus planos.** Déjalos en el estante «Planos de la partida» o como texto (`.txt`) en la carpeta `planos`. La IA ve qué hacen y qué piden, los paga, los coloca y conecta sus entradas y salidas. No usa tus planos personales, ni planos con vías, ni con piezas de calidad superior; los módulos no los pone. Si una cinta lleva dos materiales mezclados, esa entrada la tienes que unir tú.
- **Defensa básica.** Lo que destruyen los enemigos queda como fantasma, menos los mineros sin mineral debajo. El estado lo dice, la espera se corta si hay un ataque nuevo, `repair` lo vuelve a poner y `defend` coloca torretas con munición donde han atacado. La munición se repone a mano. No levanta muros ni usa robots, y evita construir a menos de 40 casillas de un nido.
- **Limpiar nidos.** Solo los que ya se han explorado, a 150 casillas o menos de una construcción suya. Se pierden torretas, sobre todo contra gusanos grandes. No usa tanques ni artillería.
- **Refinería.** La básica funciona. La avanzada da tres líquidos y se para si uno se llena; la herramienta avisa, pero aún no lo resuelve. Tampoco sabe usar el silo de cohetes.
- **Solo conecta desde cintas con un único material.** Si en tu base todo va mezclado, en cofres o en trenes, no lo verá.
- **Una cinta por entrada.** No equilibra carriles ni amplía fábricas ya puestas: construye otra.
- **No usa módulos, balizas ni calidad.**
- **La mina coge una fila de la veta.** Para sacar más hay que pedir otra.
- **Al trabajar a mano no camina.** Construye, recoge y fabrica sin desplazarse. Fabricar gasta los materiales y el mismo tiempo que un jugador, pero hoy ese tiempo se cuenta después de colocar la pieza; se está cambiando para que sea antes.
- **Con mods que cambian mucho las recetas** puede no saber diseñar algunas fábricas. Lo dice y no gasta nada.
- **macOS y Linux:** el código los contempla, pero no se han probado.

## Cómo funciona

```
modelo de IA ──► ia.py ──► copia de tu partida (Factorio sin ventana + mod companero-ia)
                   └─────► simulador          (Factorio sin ventana + mod simulador-ia)
```

- `factorio_ia/acciones.py`: la lista de acciones y el prompt.
- `factorio_ia/jugador.py`: ejecuta cada acción y cuenta el resultado.
- `factorio_ia/trenes.py`: planos y reglas de las líneas de tren.
- `factorio_ia/redes.py`: la red compartida: vías dobles, cruces y semáforos, con las reglas que evitan choques y atascos.
- `factorio_ia/mundo.py`: cintas, tubos, postes, minas y centrales sobre el mapa real.
- `factorio_ia/colocador.py`, `reparto.py`, `unir.py`: diseño de las fábricas.
- `mods/factorio-calc-ingame`: calculadora dentro del juego. Es **opcional** y no hace falta para jugar.

El juego está en pausa mientras la IA piensa.

## Créditos y licencias

- La calculadora de `mods/factorio-calc-ingame` es una obra derivada de [factorio-calculator](https://github.com/anthfgreco/factorio-calculator), de anthfgreco, que parte de la de [Kirk McDonald](https://github.com/KirkMcDonald/kirkmcdonald.github.io). Licencia Apache 2.0: ver `LICENSE`, `NOTICE` y `CAMBIOS.md` en esa carpeta.
- El resto del código está escrito para este proyecto, totalmente con IA: sobre todo por Claude, y una parte por Gemini (ver [Hecho con IA](#hecho-con-ia)). Todavía no tiene licencia de uso público.
- Los consejos de juego del prompt se inspiran en las guías y el análisis de errores del [Factorio Learning Environment](https://github.com/JackHopkins/factorio-learning-environment) (licencia MIT). Están escritos de nuevo: no se ha copiado código ni texto.
- Factorio es de Wube Software. Este proyecto no tiene relación con ellos y no incluye archivos del juego.
