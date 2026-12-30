"""Factorio AI companion. Help: python ia.py"""
import argparse, json, sys, time
if sys.version_info < (3, 12): sys.exit("Python 3.12 or later is required.")
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace")
from factorio_ia import config, game_server

def play(a):
    if a.cli_command == "play":
        if not a.game_session and not a.new_one: raise config.MissingAmount("Choose a save (python ia.py play \"my save\") or start a new one (python ia.py play --new).")
        print("Preparing the copy and simulator (this takes a while the first time)...", flush=True); game_server.prepare_game(a.game_session, a.without_mods, a.map_seed)
    from factorio_ia.model_client import Model
    M = Model() if a.turn_count else None; game_server.launch_game(); from factorio_ia.game_player import GameSession; J = GameSession()
    if not a.turn_count: print(J.current_status()); return
    from factorio_ia.action_loop import play_game
    name_text = a.run_log or time.strftime("game-%Y%m%d-%H%M")
    try: play_game(J, M, a.turn_count, name_text, lambda t: print(t, flush=True))
    except KeyboardInterrupt: print("Stopped by the user.")
    finally: J.pause_seconds(); game_server.save_game(name_text); print("Copy saved in", game_server.save_game())

def main():
    p = argparse.ArgumentParser(prog="ia.py", description="An AI model plays Factorio with you using a copy of your save."); s = p.add_subparsers(dest="cli_command", metavar="COMMAND")
    for n, h in (("play", "copy one of your saves (or create one) and let the AI play"), ("resume", "resume where the AI left off")):
        q = s.add_parser(n, help=h); q.add_argument("--turns", dest="turn_count", metavar="N", type=int, default=40, help="number of actions to take (0: set up and show status only)"); q.add_argument("--log", dest="run_log", metavar="NAME", help="results filename")
        if n == "play": q.add_argument("game_session", metavar="SAVE", nargs="?", help="name of your save"); q.add_argument("--new", dest="new_one", action="store_true", help="create a new map"); q.add_argument("--no-mods", dest="without_mods", action="store_true", help="base game only"); q.add_argument("--seed", dest="map_seed", metavar="SEED", help="seed for the new map")
    for n, h in (("status", "show what the AI sees"), ("watch", "open the game to inspect the copy"), ("save", "save the copy"), ("start", "start the copy and the simulator"), ("warnings", "show model suspicions and when it had to be cut off"), ("stop", "stop both"), ("model", "start llama.cpp and show its thinking live"), ("mcp", "MCP server for use from another program"), ("test", "run all tests")):
        q = s.add_parser(n, help=h)
        if n == "mcp": q.add_argument("--config", action="store_true", help="show what to paste into the program that will use it")
        if n == "test": q.add_argument("--quick", dest="quick_run", action="store_true", help="only run tests that do not open Factorio")
    a = p.parse_args(); c = a.cli_command
    try:
        if not c: p.print_help()
        elif c in ("play", "resume"): play(a)
        elif c == "start": game_server.launch_game(); print("Started.")
        elif c == "stop": game_server.stop_game(); print("Stopped.")
        elif c == "warnings":
            from factorio_ia.toolbox import notice_summary; print(notice_summary())
        elif c == "save": print("Saved in", game_server.save_game())
        elif c == "watch": game_server.launch_game(); game_server.game_window(); print("Opening Factorio...")
        elif c == "status":
            game_server.launch_game(); from factorio_ia.game_player import GameSession; print(GameSession().current_status())
        elif c == "model":
            from factorio_ia import live_view; live_view.start_game()
        elif c == "mcp":
            if a.config: print(json.dumps({"mcpServers": {"factorio": {"command": sys.executable, "args": [str(config.ROOT_DIR / "ia.py"), "mcp"]}}}, indent=2, ensure_ascii=False))
            else: from factorio_ia import mcp; mcp.serve()
        elif c == "test":
            from tests import run_all; sys.exit(run_all.pass_through(a.quick_run))
    except config.MissingAmount as e: print("\n" + str(e), file=sys.stderr); sys.exit(2)

if __name__ == "__main__": main()
