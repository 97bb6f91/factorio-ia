# Factorio AI Companion

An AI model plays Factorio with you as a second player. It looks at the base, decides what is needed and builds it: factories, mines, power plants and labs, connected with belts, pipes and poles.

**The AI decides what to do. The program does the maths and places the pieces.** It does not use ready-made blueprints. Each factory is designed on the spot, tested in a simulator, and only then paid for with your materials and placed on the map.

> **This is a personal hobby experiment, made for fun and out of curiosity:** how far can an AI get in Factorio if it is given the right tools? It is not a finished product, a benchmark or a statement about AI, and it is not an official Factorio project.

> **Very early alpha (0.1).** Expect bugs, rough edges and big changes. Suggestions and contributions are very welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). **It never touches your save:** it always works on a copy.

> **100% of this project's code was written by AI.** The author brings the idea, makes the decisions and tries it out, but has not written the code. Details in [Made with AI](#made-with-ai).

> The commands, settings, and model-facing text are in English. The calculator also has a Spanish locale, and item lookup accepts Spanish names.

## Made with AI

- **Who wrote the code:** mostly Claude (Anthropic). Since late December 2026, many of the fixes and tools have been programmed by Gemini (Google) on Claude's instructions, and Claude reviews them. Some later ones were programmed by GPT (OpenAI). Their commits say so.
- **Also made by AI:** the tests, the documentation and this README. A ChatGPT assistant reviews the code and has found real bugs.
- **What the person does:** the idea, the design decisions and the rules, and trying it out. Some bugs were found by the author just by watching local models play and noticing when they behaved strangely.
- **What this means:** no person has reviewed the code line by line. What backs it are the automated tests, which run inside Factorio before each code change is uploaded. They reduce bugs, but do not rule them out.
- **The exception:** the optional calculator in `mods/factorio-calc-ingame` is an adaptation, made with AI, of other people's work. They are listed in [Credits and licences](#credits-and-licences).

## What it can do

- **Factories:** works out what is needed, designs the factory, tests it in the simulator and connects it.
- **Mines and wells:** iron, copper, coal, stone and oil, up to about 1,000 tiles from the base if the area has been explored.
- **Transport:** belts, pipes (long ones get their pumps) and a shared rail network. `expand` adds the next factory of a chain in one order, for example piercing rounds after normal magazines, and keeps both filling stock. `connect` also shares out what a mine, a factory or a train has to spare.
- **Power:** steam and solar plants. Solar plants get accumulators for the night if there are any.
- **Research:** labs and a technology queue, with a forecast of what will run short.
- **Exploration:** radars, and a list of the known free ore patches.
- **Choosing the place:** factories, mines, labs, refineries, silos and power plants take an optional `near`: one of its constructions, a side of the base or a point. The program still finds a spot that fits there, and refuses one next to a nest.
- **Ore:** each patch and oil field in use has its own name. `ore_left` says how much is left, how many drills are dry and what it will give later on, and a warning comes by itself before it runs out.
- **Defence and attack:** gun, laser and flamethrower turrets and land mines where the enemy has attacked, walls around any construction, repairs, and clearing nests with waves of turrets that advance and are picked up again, or with tanks (`clear_nests`). `combat_stats` works out how fast each defence kills each enemy with the upgrades researched so far.
- **Your blueprints:** it places them and connects their inputs and outputs.

## Where it stands

The goal is for the AI to complete Nauvis: start from nothing and launch a rocket. **It did it once in the tests, on 2026-12-30:** Gemini, playing over MCP from an empty start, launched the rocket after about 47 hours of game time. That run was split into 150 stages, and the tools were being fixed between them, so it is not a clean run yet: that is the final exam, a new game from zero without touching the program. The roadmap is in [PROJECT.md](PROJECT.md). There is also an idea waiting for opinions, not programmed yet: [a computer that you build in the game to switch the AI on](docs/computer-concept.md).

In that game, without gameplay mods, the base reached:

- 105 labs and the six sciences that the rocket needs, although most labs are still waiting for science.
- An advanced refinery, plastic, advanced circuits, processing units, trains, distant mines, 59 MW of steam and solar plants.
- More than 300 gun turrets. Enemies keep destroying pieces, and the AI rebuilds them.

**This is not one uninterrupted game, nor an exam.** It goes in parts: when the AI finds a bug in the tools it reports it, the bug is fixed and the game goes on. The game is also paused while the AI thinks.

**What is next:** faster science and defence that holds without constant repairs, and then the final exam: a new game from zero, on a normal client, without touching the program on the way.

## What you need

- **Factorio 2.1** installed (Steam or the website version). Tested with 2.1.28 on Windows 11.
- **Python 3.12 or newer.** Nothing else to install. Some Linux systems bring an older one (Debian 12 has 3.11): install a newer one next to it, without replacing the one of the system, and use it to run `ia.py`.
- **An AI model** with an OpenAI-compatible API: on your computer (llama.cpp, LM Studio, Ollama...) or in the cloud.
- About 2 GB of free memory for the game and the simulator, besides the model.

## Getting started

1. Download the repository and go into its folder.
2. Start your model.
3. Type:

```
python ia.py play "name of your save"
```

The first run copies `config.example.toml` to `config.toml`. Existing Spanish settings are translated in memory when the file is read. If your model uses a different address from `http://127.0.0.1:8080/v1`, update `url` under `[model]` and repeat the command.

No save? Start a new game, without mods:

```
python ia.py play --new --no-mods
```

To check the installation without using any model, add `--turns 0`: it prepares the copy and shows what the AI would see.

## Choosing the model

In `config.toml`, section `[model]`:

| Field | What it is |
|---|---|
| `url` | API address, for example `http://127.0.0.1:1234/v1` |
| `name` | Name of the model on that server |
| `key` | API key. Better as `"env:MY_VARIABLE"`, which reads it from an environment variable |

**In the cloud this uses your quota.** A 40-turn game takes around 50,000 to 100,000 output tokens, plus what is sent each turn.

If you use llama.cpp, `python ia.py model` starts it and shows live what it is thinking (fill in the `[local]` section first). With `rate` you can limit the tokens per second so that the computer makes less noise.

## Commands

| Command | What it does |
|---|---|
| `python ia.py play SAVE` | Copies the save and lets the AI play. Options include `--turns 40`, `--log NAME`, `--new`, `--no-mods`, and `--seed 123` |
| `python ia.py resume` | Carries on where it stopped. Accepts `--turns` and `--log` |
| `python ia.py status` | Shows what the AI sees |
| `python ia.py watch` | Opens Factorio to watch the copy while it plays |
| `python ia.py save` | Saves the copy |
| `python ia.py start` | Starts the copy and the simulator |
| `python ia.py warnings` | Shows recorded warnings and interrupted turns |
| `python ia.py model` | Starts the configured local model and shows its output live |
| `python ia.py mcp` | MCP server |
| `python ia.py test` | Runs all the tests (about 14 minutes). `--quick`: only those that do not open Factorio |
| `python ia.py stop` | Closes the copy and the simulator |

The copy is in `data/game/saves/current.zip`. Preparing another game keeps the last one as `previous.zip`, only one back, so save the ones you like elsewhere. If you like what the AI has done, copy it to your saves folder yourself under another name. To open it you need the mods `companero-ia` and `simulador-ia`, from the `mods` folder.

Use `FACTORIO_AI_CONFIG`, `FACTORIO_AI_DATA`, and `FACTORIO_AI_RESULTS` to override the config file, data directory, and results directory. The port overrides are `FACTORIO_AI_PORT_GAME`, `FACTORIO_AI_PORT_GAME_RCON`, `FACTORIO_AI_PORT_SIMULATOR`, and `FACTORIO_AI_PORT_SIMULATOR_RCON`.

## Using it from another program (MCP)

The MCP server gives the same actions and the same prompt to any compatible program (Claude Code, Claude Desktop, LM Studio...). **This way of connecting is experimental, and it does not close the other program.** The tools of this server only touch the game, but the AI of your program keeps whatever else you gave it: terminal, files, browser. In our tests, a model whose Factorio server was missing went looking for the game on the disk and used the terminal. So use a program or a profile where this is the only server and the rest is turned off, and never a mode that skips permissions. If you are not sure how, connect the model with an API key in `config.toml` instead: then the AI only has the actions of the game. See [SECURITY.md](SECURITY.md).

First prepare a game with `python ia.py play SAVE --turns 0`, and then:

```
python ia.py mcp --config
```

Copy the output into your program's settings.

## What it costs and what it sends

- **Tokens or quota.** Every turn sends the state of the base and the rules to the model. The actions that only look are free inside the game, but they use tokens too. With a paid provider, start with a few turns and look at the bill.
- **What leaves your computer.** With a model on your own computer, nothing. With a provider, it receives what the AI reads and writes: the state of the game, the names of stations and blueprints, and messages from players. Errors are sent without folder paths or your user name; the full text stays in `results/errors.log`. The program sends no telemetry. If the provider is not on your own computer, use an address that starts with `https://`, so that nobody on the way can read the key.
- **What stays.** `results/` keeps each game, the reasoning of the model, errors and warnings; `data/` keeps the copies and the logs of the server. You can delete both folders when the program is stopped, and the copies go with them. Look inside before sharing any of it.

## Achievements

**With these mods you cannot get the normal Steam achievements.** Factorio disables them in any game with mods, and this program also uses console commands, which disable them too. Since everything happens in a copy, **your original save keeps its own**. If you go on playing in the copy, that one no longer has them.

## What fails or is missing

### It does not yet improve a base reliably

These rounds were played by local models with earlier versions of the tools. **The goal of improving the base in at least 2 out of 3 games was not met.**

The test: Qwen 27B plays 40 turns on an already advanced base with 10 labs. Then the research done in 20 minutes of game time is measured and compared with the best 20-minute stretch of the same base left untouched. It counts as an improvement if it is 5% more, or if a science arrives that did not arrive before. Between rounds, the tools and the prompt were corrected.

| Round | Game 1 | Game 2 | Game 3 | Valid? |
|---|---|---|---|---|
| 1 | 0% | not played | not played | No |
| 2 | +39% | +50% | +49% | No: it announced a factory as finished when it was stopped |
| 3 | −24% | −16% | −15% | No: it used military science, which the measure counts as new, but it researched more slowly and left factories not working |
| 4 | +50% | +7% | +12% | No: there were tool bugs that the counter did not see |
| 5 | −50% | 0% | −11% | No |
| **6** | **−50%** | **−28%** | **+50%** | **No: only 1 of 3 improves** |

In round 6 the tools had no internal errors; they did refuse some actions, explaining why.

**Why it fails.** The AI increases the basic sciences, but the research queue reaches technologies that need military science. In that base only 5 of the 10 labs receive it, so the others stop. The AI notices late and has no time to finish the military chain, which is long. The untouched base also slows down when it reaches those technologies: compared with it over the same minutes, round 6 researches more in all three games. But the measure set before playing is the best stretch, and it has not been changed.

**Another model gives similar results.** Muse Glimmer 1.5 30B, with the same version and the same measure as round 6, gave +17%, +2% and 0%: also 1 of 3. It is much faster (2 to 5 minutes of thinking per game, against 22–37 for Qwen), but in 2 of the 3 games it got stuck for a turn repeating actions until it ran out of tokens.

**What has changed since those tests.** The forecast now counts how many labs have each science, and warns if the others are going to stop. The AI always knows how many actions it has left. And if it starts chaining actions while thinking, it is cut short and asked for the answer; this last one only works if the model is started with `python ia.py model`. **Whether this helps has not been measured yet.**

**Bug reports.** If the model suspects while thinking that a tool is wrong, the program notes it by itself in `results/warnings.jsonl`, with the latest moves, even if the model does not send it and without costing it an action. They are suspicions: some are misunderstandings of its own. That file stays on your computer. The model is also cut short if it keeps changing its mind (only with `python ia.py model`). Each cut, invalid answer or failure is saved there with the reason and what the model was thinking. To go through them all: `python ia.py warnings`. Everything that `python ia.py model` shows on screen is saved in `results/model.log`.

**With those local models, a new game without mods goes very slowly.** In 40 turns Qwen set up a small power plant and a lab, which was left without power. It did not research anything. The same happened to Muse.

### Other limits

- **Nauvis ground only.** It does not build on other planets or on space platforms.
- **Trains.** Each line carries a single material, solid or fluid (one fluid source per line). Lines share a network of double tracks, one for each direction, joined by four-way junctions (34×34) and with signals: there is at most one train in each section, and trains enter a junction one at a time. A track can cross another at ground level, always straight and with a chain signal before it, so a line does not split the base in two. Before starting, and every time the AI looks at the status, the program checks the network in the game; if a signal is missing or there is an extra track or train, it stops all the trains. If there is no room or material for the network, the line is separate, with one train on its own track.
- **What trains do not do.** They do not use elevated rails. In a very full place another line may not fit, and then it says so. Each line loads at one mine or factory, or at two that make the same thing and are close together: each one fills a wagon. The inserters and belts of the stations depend on what has been researched and is in stock; with the best ones, a line can fill a blue belt (2,700 per minute), and it never unloads onto more than one belt. The coal in the chests that refill the locomotives is topped up by hand; without coal for the trip, a train stays at its station. And, as in the normal game, a train can run over anyone crossing the track.
- **Mines.** They make good use of the ore patch: compact rows, horizontal or vertical (with underground belts, if researched), and single drills in the gaps. New belts go around the ore if they can.
- **One row at a time.** A mine takes one row of the patch. To get more out of it, another mine has to be ordered.
- **Radars.** `radar` places one with power on the side of the base that the AI chooses. It uncovers land little by little, up to about 450 tiles away, and the status says which free ore patches are known.
- **Mods.** `inspect` shows the data of any item or machine in the game: recipes, tiles, energy, modules and fluid connections. `build` can only place machines from the normal game; those from mods are placed with your own blueprints.
- **Your blueprints.** Leave them on the "Game blueprints" shelf, or as text (`.txt`) in the `blueprints/` folder. The AI sees what they make and what they need, pays for them, places them and connects their inputs and outputs. It does not use your personal blueprints, or blueprints with rails or with higher-quality pieces; it does not insert modules. If a belt carries two mixed materials, you have to connect that input yourself.
- **Basic defence.** What enemies destroy is left as a ghost, except drills with no ore under them. The status says so, a wait is cut short if there is a new attack, `repair` puts it back and `defend` places gun, laser or flamethrower turrets, or a field of up to 50 land mines, where they attacked and `wall` closes a ring of 1 to 3 layers around a construction, with gates over rails and openings where belts already pass. Ammunition is topped up by hand, all the gun turrets in one order if wanted; flamethrower turrets take oil through a pipe. Tanks are only for clearing nests (next point), and it does not use grenades or robots. It avoids building within 40 tiles of a nest.
- **Clearing nests.** Only those already explored, within 150 tiles of one of its constructions or around a point of the map it chooses. It attacks with waves of gun turrets, or with 1 to 4 tanks that drive there and come back. Turrets are lost, above all against big worms, and tanks do not survive very crowded nests. It does not use grenades or artillery.
- **Refinery.** The advanced one (`refinery`, 1 to 6 refineries) has cracking, a tank for each oil and pumps that open by level, so it does not stop while gas is being used. If nobody uses the gas, it fills up and everything stops; the status says so.
- **Rocket silo.** `silo` places it and `launch` launches the rocket. The AI has done it once, in the split test above; it still has to do it in one clean run.
- **It only connects from belts with a single material.** If everything in your base is mixed, in chests or in trains, it will not see it.
- **One belt per input.** It does not balance lanes or expand factories already placed: it builds another one.
- **It does not use modules, beacons or quality.**
- **It has no body.** It builds, gathers and crafts without walking. But it cannot place a piece that does not exist yet: what is missing from the stock is made by hand first, taking the materials and the same time as a player.
- **With mods that change recipes a lot** it may not know how to design some factories. It says so and spends nothing.
- **Linux:** tested on Debian 12 with Python 3.13 and the version of Factorio without a screen: install, new game, save, stop, resume and the tests in the game. `watch`, which opens the game to look at the AI playing, has not been tested there.
- **macOS:** the code takes it into account, but it has not been tested.

## How it works

```
AI model ──► ia.py ──► copy of your save (Factorio without a window + companero-ia mod)
               └─────► simulator         (Factorio without a window + simulador-ia mod)
```

- `factorio_ia/action_specs.py`: the list of actions and the prompt.
- `factorio_ia/game_player.py`: carries out each action and reports the result.
- `factorio_ia/trains.py`: layouts and rules of the train lines.
- `factorio_ia/rail_network.py`: the shared network: double tracks, junctions and signals, with the rules that prevent crashes and deadlocks.
- `factorio_ia/world.py`: belts, pipes, poles, mines and power plants on the real map.
- `factorio_ia/placer.py`, `workload_split.py`, `belt_router.py`: factory design.
- `mods/factorio-calc-ingame`: in-game calculator. It is **optional** and not needed to play.

The game is paused while the AI thinks.

## Credits and licences

- The calculator in `mods/factorio-calc-ingame` is a derivative work of [factorio-calculator](https://github.com/anthfgreco/factorio-calculator), by anthfgreco, which is based on [Kirk McDonald's](https://github.com/KirkMcDonald/kirkmcdonald.github.io). Apache 2.0 licence: see `LICENSE`, `NOTICE` and `CHANGES.md` in that folder.
- The rest of the code was written for this project, entirely with AI: mostly by Claude, and part of it by Gemini and GPT (see [Made with AI](#made-with-ai)). [Apache 2.0](LICENSE) licence: you can use it, change it and share it, also commercially, as long as you keep the credits in [NOTICE](NOTICE).
- The gameplay advice in the prompt is inspired by the guides and the error analysis of the [Factorio Learning Environment](https://github.com/JackHopkins/factorio-learning-environment) (MIT licence). It has been written anew: no code or text was copied.
- Factorio belongs to Wube Software. This project is not affiliated with them and does not include any game files.
