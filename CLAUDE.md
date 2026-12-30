# For whoever picks up this project
Read `PROJECT.md` first: goal, roadmap and state. If `data/workshop/README.md` exists, it explains the programs of the automatic shift on this computer.

- Talk to the user in Spanish, clearly and without jargon.
- **The repository is in English** (user's decision, 2026-12-29): documents, commit messages and everything new. Use English for code, comments, settings, commands, and file names. Preserve the Spanish locale and Spanish item-name aliases.
- Only the owner decides whether the repository is public or private: never change it on your own. Never upload personal data, paths of this computer, saves, models, keys or Factorio files.
- Never touch the user's original save or the Factorio folder: only copies, in `data/`.
- Do not change the evaluator, or lower tests so that something passes.
- The AI that plays decides: fix tools and texts, but give it no hints about a particular base.
- One new tool at a time, polished before the next one.
- Spend little of Claude's quota: delegate programming to other models; you design, review and upload.
- Tests: `python ia.py test --quick` (seconds) and `python ia.py test` (all). The local model on the GPU stays off until the user says otherwise.
- Update `PROJECT.md` when the state changes.
