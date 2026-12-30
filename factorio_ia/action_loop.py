"""The model plays: it observes, decides, and acts until it runs out of turns. It starts with a fresh context after each report."""
import json, time, traceback
from .action_specs import ACTION_SPECS, REPORTING_ACTIONS, SYSTEM_INSTRUCTIONS
from .config import RESULTS, without_paths
from .loop_detection import recorded_suspicions
from .toolbox import action_details, save_suspicion

CONSECUTIVE_QUERIES = 12      # consecutive queries are free up to this limit, then cost turns so a stuck model cannot keep asking forever
OPENING_PROMPT = "Take a look at the base, decide what comes next and try to move it forward. "

def _remember(p, upper_cap=1200):
    """The end of the reasoning from a turn, for the model to see on later turns. Without it, some models think they never reasoned before and stop doing so."""
    p = (p or "").strip()
    return {"reasoning_content": p if len(p) <= upper_cap else "..." + p[-upper_cap:]} if p else {}

def _remaining(n):
    """How many actions are left, including the one about to be sent."""
    if n == 1: return "\n(LAST ACTION: your next reply is the last one. Send answer now; anything else could not be finished or checked.)"
    return f"\n({n} actions left: {n - 1} to play and the last one for answer" + (". Finish what you have started and keep the last one for answer.)" if n <= 6 else ".)")

def play_game(J, M, turn_count, name_text, di=print):
    """J: Game, M: Model. Returns the list of moves."""
    all_contents, status_reports, working_notes, tok, ia, open_questions, cutoffs = [], [], [], 0, 0.0, 0, 0; RESULTS.mkdir(exist_ok=True); f = RESULTS / f"{name_text}.json"
    def begin(still_remaining):
        t = OPENING_PROMPT + f"You have {still_remaining} actions in total; each reply that does something in the game uses one, answer included. Looking things up is free ({', '.join(k for k in ACTION_SPECS if k in REPORTING_ACTIONS)}): ask instead of guessing. "
        if status_reports: t += "The user is away and wants you to keep playing: choose the next goal, different from what is already done. Your earlier reports: " + " || ".join(status_reports[-3:]) + "\n"
        if working_notes: t += "Your notes: " + " || ".join(working_notes[-3:]) + "\n"
        return [{"role": "system", "content": SYSTEM_INSTRUCTIONS}, {"role": "user", "content": t + "Current state:\n" + J.current_status()}]
    msgs = begin(turn_count); spent_actions = consecutive_queries = unoccupied = 0
    while spent_actions < turn_count:
        i = len(all_contents); still_remaining = turn_count - spent_actions - 1
        t0 = time.time(); m, u = M.question_text(msgs); ia += time.time() - t0; tok += u.get("completion_tokens") or 0; failure_detail = None
        a = action_details(m); check_that = bool(a) and a["action"] in REPORTING_ACTIONS; free_of_charge = check_that and consecutive_queries < CONSECUTIVE_QUERIES
        consecutive_queries = consecutive_queries + 1 if check_that else 0; unoccupied += free_of_charge
        if free_of_charge: still_remaining += 1
        else: spent_actions += 1
        if not a: res, a = "Invalid action. Send exactly one JSON action, for example {\"action\":\"status\"}.", {"action": "?"}
        else:
            if a["action"] == "answer" and not still_remaining: J.notified = True      # last turn: send the report now with whatever the program has verified
            try: res = J.execute_action(a)
            except Exception as e:
                failure_detail = f"{type(e).__name__}: {str(e)[:400]}"; res = f"TOOL ERROR (the program failed, not you): {type(e).__name__}: {without_paths(e)}"
                with open(RESULTS / "errors.log", "a", encoding="utf-8") as log: log.write(f"{time.ctime()} {json.dumps(a, ensure_ascii=False, default=str)}\n{traceback.format_exc()}\n")
                try: J.pause_seconds()
                except Exception: pass
            if "TOOL ERROR" in res: failure_detail = failure_detail or res[:400]
        all_contents.append({"action_details": a, "deliberation": m["reasoning_content"], "outcome": res, "tokens": u, "failure_detail": failure_detail}); f.write_text(json.dumps(all_contents, ensure_ascii=False, indent=1), encoding="utf-8")
        di(f"[{i+1}] {json.dumps(a, ensure_ascii=False)[:1500]}\n    -> {res[:600]!r}  ({u.get('completion_tokens')} tok, context {u.get('prompt_tokens')}, {time.time()-t0:.0f}s)")
        if (s := recorded_suspicions(m["reasoning_content"] or "")) or a["action"] == "report_issue":
            open_questions += 1; save_suspicion(name_text, i + 1, s, all_contents); di("    (warning saved: " + (s[0] if s else str(a.get("problem")))[:200] + ")")
        # save what interrupted the model along with its reasoning: it often points to a confusing message
        c = [("cutoff", u.get("cutoff") or ("repeated its reasoning" if u.get("loop_cutoffs") else None)), ("no room", "ran out of tokens before finishing" if u.get("finish_reason") == "length" else None), ("invalid response", (m.get("content") or "(empty)")[:300] if a["action"] == "?" else None), ("failure_detail", failure_detail)]
        for entity_kind, reason_why in c:
            if reason_why: cutoffs += 1; save_suspicion(name_text, i + 1, [reason_why], all_contents, entity_kind); di(f"    ({entity_kind} saved: {reason_why[:200]})")
        if a["action"] == "note": working_notes.append(a["text"])
        if a["action"] == "answer" and not res:
            status_reports.append(a["text"])
            if still_remaining < 6: break
            msgs = begin(still_remaining); continue
        msgs += [{"role": "assistant", "content": json.dumps(a, ensure_ascii=False), **_remember(m["reasoning_content"])}, {"role": "user", "content": "Result: " + res + _remaining(still_remaining) + (f"\n({CONSECUTIVE_QUERIES} look-ups in a row: the next ones use up actions until you do something in the game.)" if free_of_charge and consecutive_queries == CONSECUTIVE_QUERIES else "")}]
        if sum(len(x["content"]) + len(x.get("reasoning_content", "")) for x in msgs) > 90000: msgs = [msgs[0], {"role": "user", "content": "Summary of your last moves: " + " | ".join(json.dumps(x["action_details"], ensure_ascii=False)[:160] + " -> " + x["outcome"].split("\n")[0][:140] for x in all_contents[-14:]) + "\nCurrent state:\n" + J.current_status() + _remaining(still_remaining)}]
    di(f"END: {len(all_contents)} turns ({unoccupied} free queries), {tok} tokens, AI {ia:.0f}s, {sum(bool(x['failure_detail']) for x in all_contents)} tool errors" + (f"\nWARNINGS: {open_questions} turns with suspected tool issues, saved to {RESULTS / 'warnings.jsonl'}" if open_questions else "") + (f"\nINTERRUPTIONS: {cutoffs} turns were cut off or failed. Review them with: python ia.py warnings" if cutoffs else "")); return all_contents
