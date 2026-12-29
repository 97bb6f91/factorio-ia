# For whoever picks up this project
Read `PROYECTO.md` first: goal, roadmap and state. If `datos/taller/LEEME.md` exists, it explains the programs of the automatic shift on this computer.

- Talk to the user in Spanish, clearly and without jargon.
- **The repository is in English** (user's decision, 2026-12-29): documents, commit messages and everything new. The old code is still in Spanish and will be translated in one go, with no other changes under way. Do not translate it bit by bit.
- The repository is private and stays that way. Never upload personal data, paths of this computer, saves, models, keys or Factorio files.
- Never touch the user's original save or the Factorio folder: only copies, in `datos/`.
- Do not change the evaluator, or lower tests so that something passes.
- The AI that plays decides: fix tools and texts, but give it no hints about a particular base.
- One new tool at a time, polished before the next one.
- Spend little of Claude's quota: delegate programming to other models; you design, review and upload.
- Tests: `python ia.py probar --rapido` (seconds) and `python ia.py probar` (all). The local model on the GPU stays off until the user says otherwise.
- Update `PROYECTO.md` when the state changes.
