"""Did the AI improve the base? Compare its game with the same game left untouched for the same amount of game time.

Rule set before playing:
- Both runs start from the same save and reach the same game time. Then both run untouched for another 20 minutes. That is the measurement window.
- Work is measured in standard lab minutes spent researching. Pack counts are the science packs consumed by labs.
- The AI improves the base if it does at least 5 % more work in the window than the untouched run, or uses a type of science pack that the untouched run never consumes during the entire observation period and that was absent from the labs at the start.
- A run with no research never counts as an improvement, even if the other run also does no research.
- If the untouched run empties its research queue, its window would score zero and make winning trivial. Use its best 20-minute interval instead.

Usage: python -m tests.evaluate SAVE   (requires data/game/saves/SAVE.zip and start.zip)"""
import json, sys
from factorio_ia import game_server
from factorio_ia.config import RESULTS

WINDOW = 20
def _section(a, b): return {"elapsed_minutes": round((b["tick"] - a["tick"]) / 3600, 1), "work_done": round(b["work_done"] - a["work_done"], 1), "science_packs": {k.replace("-science-pack", ""): round(v - (a["science_packs"] or {}).get(k, 0)) for k, v in (b["science_packs"] or {}).items() if v - (a["science_packs"] or {}).get(k, 0) >= 5}}
def _per_minute(p): return p["work_done"] / p["elapsed_minutes"] if p["elapsed_minutes"] else 0

def compare_runs(ini, fin, fin2, time_marks, already_now):
    """The rule applied to the measurements. Inputs ini, fin, and fin2 are the AI run at the start, at the end, and after the window. time_marks holds successive readings from the untouched run, starting at ini; the last closes its window. already_now holds science packs already in the labs."""
    segments = [_section(a, b) for a, b in zip(time_marks, time_marks[1:])]; lone_segment = segments.pop(); ia = _section(fin, fin2)
    ref = max([lone_segment, *[t for t in segments if t["elapsed_minutes"] >= WINDOW - .5]], key=_per_minute)      # use full intervals only; a short one can capture a temporary spike
    a, b = time_marks[0]["science_packs"] or {}, time_marks[-1]["science_packs"] or {}; other_options = {k.replace("-science-pack", "") for k, v in b.items() if v > a.get(k, 0)}
    r = {"during_run": {"ia": _section(ini, fin), "left_untouched": _section(ini, time_marks[-2])}, "game_window": {"ia": ia, "left_untouched": lone_segment, "best_untouched_segment": ref}, "new_science": sorted(set(ia["science_packs"]) - other_options - already_now)}
    r["improve_plan"] = 0 < _per_minute(ia) >= 1.05 * _per_minute(ref) or bool(r["new_science"]); r["change_amount"] = f"{100 * (_per_minute(ia) / _per_minute(ref) - 1):+.0f}%" if _per_minute(ref) else "no research before"
    return r

def evaluate(name_text, di=print):
    from factorio_ia.game_player import GAME_STATUS, GameSession
    S = game_server.FOLDER["game"] / "saves"; game_server.stop_game(); game_server.start_game("simulator")
    game_server.start_game("game", S / "start.zip"); J = GameSession(); ini = J.W.mod("measurement"); already_now = {k for k in (J.W.J(GAME_STATUS).get("packs") or {})}; game_server._kill("game")
    game_server.start_game("game", S / f"{name_text}.zip"); J = GameSession(); fin = J.W.mod("measurement"); J.run_for(WINDOW); fin2 = J.W.mod("measurement"); failures = J.failures(); game_server._kill("game")
    # the same game left untouched, measured in intervals
    game_server.start_game("game", S / "start.zip"); J = GameSession(); time_marks = [ini]
    while (missing_now := (fin["tick"] - time_marks[-1]["tick"]) / 3600) > .5: J.run_for(min(WINDOW, missing_now)); time_marks.append(J.W.mod("measurement"))
    J.run_for(WINDOW); time_marks.append(J.W.mod("measurement")); game_server.stop_game()
    r = {"name_text": name_text, **compare_runs(ini, fin, fin2, time_marks, already_now), "not_working": failures}
    RESULTS.mkdir(exist_ok=True); (RESULTS / f"{name_text}-evaluation.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8"); di(json.dumps(r, ensure_ascii=False, indent=1)); return r

if __name__ == "__main__": evaluate(sys.argv[1])
