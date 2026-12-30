# Concept: the computer that switches the AI on

> **This is only an idea. None of it is programmed yet.** It is here so that anyone can comment on it or suggest something better: open an [idea](https://github.com/97bb6f91/factorio-ia/issues/new?template=idea.yml).

## Why

Today the AI is there from the first minute. It has no body, reads everything that has been explored and builds at any distance. That makes it useful, but it feels closer to an all-knowing helper than to a second player, and nothing in the game explains where it comes from.

The idea is that **you build your companion inside the game**. It starts small, and you invest in it as you invest in the rest of the factory.

## How it would work

- To invite the AI, you build a computer. It is available early on.
- **Without a computer, or without electricity, the AI is off.** It gets no turns and gives no orders until the building exists and has power again. A blackout leaves you alone.
- There are three levels. Each one sees more, reaches farther and can do more.
- To upgrade, you remove the old computer and use it as an ingredient of the next one, as with assembling machines. Meanwhile the AI is off.

| Level | Look | Size | What it could do | Possible recipe |
|---|---|---|---|---|
| **MK I** | Desktop terminal with a green screen and its circuit board in sight | 2×2 | Looks, explains and warns, without building. It only sees what players and radars see. A small model on your own computer could be enough | Green circuits, iron, cable |
| **MK II** | Two red cabinets with circuit modules and an amber screen | 3×3 | Builds within a limited distance | One MK I, red circuits, steel, plastic |
| **MK III** | Three blue towers with cooling pipes | 5×5 | What the AI does today: the whole explored map, at any distance | One MK II, blue circuits, modules, cooling pipes |

Radars could also extend how far the AI reaches, as roboports do for robots.

## What exists

- Early 3D models and animated sprites of the three levels, made with AI. They are not in this repository. They have been seen working in the game, all of them at 2×2, so the two bigger ones have to be exported again or redesigned.
- No building, recipes, technologies or limits.

## Why it is waiting

The AI has to be useful without limits first. Otherwise this would only put obstacles in its way. The order is: finish Nauvis in one clean run, and then this.

## Open questions

- Is it more fun, or just one more chore before you can play with the AI?
- Is a level that only looks and warns worth building?
- Should the levels limit sight, reach, the kinds of construction, or how often the AI acts?
- How much electricity should it use? Should it use more while the AI is thinking?
- What should happen if enemies destroy it?
- One computer per map, or one for each AI?
