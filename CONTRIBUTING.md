# Contributing

This is a very early project and **any suggestion or contribution helps a lot**. The author cannot program: they bring the idea and the decisions, and AI writes the code. If you know Factorio, Lua, Python or AI agents better than we do, you will probably see something we have missed.

You do not need to write code to help:

- **Tell us an idea** in an issue: a better way to design factories, belts or defences, or a completely different approach.
- **Report a bug:** what you asked for, what happened, your Factorio version and the model you used. Attach the lines of `resultados/avisos.jsonl` about it if there are any. Check first that nothing you attach is private.
- **Try another model** and tell us how far it got. We learn a lot from where a model gets stuck.

## Where help is needed most

- **Defence:** it holds, but it needs constant repairs.
- **Speed:** the first rocket took about 47 hours of game time. Red and green science start far too slowly.
- **Layout:** factories are designed one by one. There is no main bus, and long belts end up crowding the base.
- **What the AI is not told:** when a model hesitates, it is usually because a tool left out something. [PROYECTO.md](PROYECTO.md) lists the gaps we know.
- **Reading the code:** no person has reviewed it line by line.

## If you send code

- One change per pull request, with a test when it can be tested.
- Run the tests: `python -m pruebas.todas --rapido` takes seconds and does not open the game. Without `--rapido` they also run inside Factorio.
- Say if AI wrote it. It is welcome, and most of this project was made that way.
- Only send work you have the right to share. If it adapts someone else's, say whose, with a link and its licence, and add it to [NOTICE](NOTICE).
- Contributions are accepted under the project's licence, [Apache 2.0](LICENSE).
- **The AI only touches the game.** Nothing may let it read or change anything else on the computer.
