# Security

**The rule: the AI only touches the game.** It must not see or change anything else on anyone's computer.

## What protects you

- The program works on a copy of your save, and closes only the Factorio it started.
- The AI can only ask for the actions of the game. None of them runs commands, opens files or uses the network.
- Factorio listens only on this computer (`127.0.0.1`), with a random password for the console.
- What comes from the game or from other players is marked as data, not as orders.

## What does not

- **MCP:** this server cannot limit the program that uses it. If your AI program also has a terminal, files or a browser, its model can still use them, even if our prompt forbids it. Leave this server as the only tool, and make it required where your program allows it (`required = true` in Codex), so that nothing starts without it. We do not have a tested closed configuration for every program yet.
- Instructions hidden in names, blueprints or messages can still convince a model to do something silly **inside the game**, such as dismantling a factory. Only the copy is at risk.
- No person has reviewed the code line by line, and nobody has done an outside audit.

## Reporting a problem

If an AI gets out of the game, or you find a way to do it, please use **Security > Report a vulnerability** in this repository instead of a public issue. If that button is not there, open an issue that only says you found a security problem, without details.
