"""Detects when a model repeats itself. Checks only the end of the text, so it works as the model writes."""
import re
from collections import Counter

ADJACENT_MESSAGES = re.compile(r'\}\s*\{\s*"action"\s*:')      # one action written immediately after another
DOUBTS = re.compile(r"\breconsider\b|\bre-?think\b|\bactually,? (?:wait|no|hold|let me|you know|i)\b|\bwait\b[,.—-]|\bhold on\b|\bfinal decision\b|\bon second thought|\blet me (?:make a decision|finalize)", re.I)
ITERATIONS = 15                                         # changes of mind in 6000 characters: Qwen 15 of 595 turns, Bonsai 8 of 90, Muse none
# What a model writes when it thinks the tools are wrong: one clear phrase is enough, but vague ones take several.
CLEAR_QUESTION = re.compile(r"[^.\n]*\b(?:contradict\w*|inconsisten(?:t|cy|cies)|discrepanc\w*|a (?:tool )?bug|buggy|misleading|report_issue)\b[^.\n]*", re.I)
VAGUE_QUESTION = re.compile(r"[^.\n]*\b(?:that's (?:odd|strange|weird)|(?:oddly|strangely|weirdly)|(?:doesn't|does not) (?:match|make sense)|confusing)\b[^.\n]*", re.I)
CEILING = 8                                             # Qwen never did it in 755 turns; Muse, while stuck, did it 65, 142, and 179 times

def working_notes(text_body, n=2500):
    """What to keep from cut-off reasoning: if the model started chaining actions, keep what came before and the first action."""
    if len(ADJACENT_MESSAGES.findall(text_body)) >= CEILING: text_body = text_body[:ADJACENT_MESSAGES.search(text_body).start() + 1]
    return text_body[-n:]

def recorded_suspicions(text_body):
    """Phrases that question what the tools report, or [] if there is too little to flag."""
    c, v = ([m[0].strip()[:300] for m in P.finditer(text_body)] for P in (CLEAR_QUESTION, VAGUE_QUESTION))
    return list(dict.fromkeys(c + v))[:12] if c or len(v) >= 3 else []

def in_loop(text_body):
    """Returns the reason if it is looping, or None."""
    pending_queue = text_body[-6000:]
    # 0) Instead of choosing an action, it writes one after another as if playing without waiting for a response.
    if (n := len(ADJACENT_MESSAGES.findall(pending_queue))) >= CEILING: return f"chains {n + 1} actions without waiting for a response"
    # 1) The same text repeated many times in a row ("la la la", or an identical paragraph repeated back to back).
    m = re.search(r"(.{4,600}?)\1{5,}\s*\S{0,40}$", pending_queue[-4200:], re.S)
    if m and re.search(r"\w", m[1]):
        return f"repeats in succession: {m[1].strip()[:60]!r}"
    # 2) The same long sentence over and over, even with other sentences in between. Six is enough if the numbers match;
    #    if only the number changes, it could be a list ("Furnace 0:...", "Furnace 1:..."), so require twice as many.
    text_chunks = re.split(r"[.!?\n]+|(?<=\})\s*(?=\{)", pending_queue)          # adjacent JSON objects also mark a boundary
    for remove_one, upper_cap in ((r"[\W_]+", 6), (r"[\W\d_]+", 14)):
        phrases = [f for f in (re.sub(remove_one, " ", t).strip().lower() for t in text_chunks) if len(f) >= 30]
        if phrases:
            f, n = Counter(phrases).most_common(1)[0]
            if n >= upper_cap:
                return f"same phrase {n} times: {f[:60]!r}"
    # 3) No repeated phrases, but it keeps changing its mind: it has already thought enough to decide.
    if (n := len(DOUBTS.findall(pending_queue))) >= ITERATIONS: return f"changes its mind {n} times"
    return None

if __name__ == "__main__":
    import json, pathlib, sys, time
    sys.stdout.reconfigure(encoding="utf-8")
    base = "Wait, the player cannot place iron plates onto the belt directly. They have to use a splitter for that. "
    bad_ones = {"repeated paragraph": base * 8, "word_text": "iron plate " * 40,
             "interleaved": "".join(f"So we need to use an assembling machine for the gears. Idea {i} about layer {'abcdefgh'[i]} differs here a bit. " for i in range(8)),
             "numbered": "".join(f"Attempt {i}: let me reconsider the layout of the belts again.\n" for i in range(16))}
    good_ones = {"table_text": "| --- | --- | --- | --- | --- | --- | --- | --- |\n" * 3, "three times": base * 3, "separator": "=" * 300,
              "furnace list (real false positive)": "".join(f"- Furnace {i % 4}: North lane: Iron-ore, South lane: Coal.\n" + ("Wait, inserters connect with the adjacent layer.\n" if i % 4 == 3 else "") for i in range(12))}
    # Real text: valid responses and their JSON, in which fields repeat without a loop.
    for p in pathlib.Path("results").glob("qwen.json"):
        for r in json.load(open(p, encoding="utf-8")):
            for i, h in enumerate(r["history"]): good_ones[f"qwen {r['challenge']} {r['rep']}.{i}"] = h["model_reply"] + json.dumps(h["build_design"], indent=1)
    t = time.time()
    failures = [k for k, v in bad_ones.items() if not in_loop(v)] + [f"{k}: {in_loop(v)}" for k, v in good_ones.items() if in_loop(v)]
    print(len(bad_ones), "loops,", len(good_ones), "normal texts. Failures:", failures, f"{(time.time()-t)*1000/len(bad_ones|good_ones):.1f} ms per text")
