"""Run all tests with python ia.py test. They use a separate folder and ports, leave your running game alone, and make no model calls."""
import os, subprocess, sys, time

def pass_through(quick_run=False):
    """Starts a separate process with its own folder and ports so nothing points to the live game."""
    from factorio_ia import config
    B = config.ROOT_DIR / "data" / "tests"; e = {**os.environ, "FACTORIO_AI_DATA": str(B), "FACTORIO_AI_RESULTS": str(B / "results"), "FACTORIO_AI_TEST_WORKER": "1", "PYTHONIOENCODING": "utf-8", **{f"FACTORIO_AI_PORT_{k}": v for k, v in (("GAME", "34320"), ("GAME_RCON", "27320"), ("SIMULATOR", "34321"), ("SIMULATOR_RCON", "27321"))}}
    return subprocess.run([sys.executable, "-m", "tests.run_all", *(["--quick"] if quick_run else [])], cwd=config.ROOT_DIR, env=e).returncode

def _pass_through(quick_run):
    from factorio_ia import config
    assert config.DATA_DIR.name == "tests"; failures, n, t0 = [], [0], time.time()
    def check_that(q, good_entries, det=""):
        n[0] += 1
        if not good_entries: failures.append(q); print(f"   FAIL  {q}: {str(det)[:700]}", flush=True)
    def build_section(t): print(f"[{time.time() - t0:.0f}s] {t}", flush=True)
    from . import offline_tests
    build_section("Without the game: configuration, model, MCP, repository"); offline_tests.pass_through(check_that); from . import audit, trains; trains.station_blueprints(check_that); audit.offline_tests(check_that)
    if not quick_run:
        from factorio_ia import game_server
        try:
            build_section("Preparing a fresh unmodded game"); game_server.prepare_game(None, True, "4242"); game_server.launch_game()
            build_section("Design tools: unusual inputs, impossible plans, and every item"); from . import toolbox
            for run_mode in ("fast_ones", "game_server"): k, f = toolbox.pass_through(run_mode); n[0] += k; failures += f
            build_section("New game: from empty hands to automated science"); from factorio_ia.game_player import GameSession; from . import new_game, mcp_client
            new_game.pass_through(GameSession(), check_that); build_section("MCP server with a test client"); mcp_client.pass_through(check_that, lambda t: print("      " + t, flush=True))
            for t, f in (("Trains: one complete line", trains.route_line), ("Trains: three lines on one network", trains.red), ("Trains: two mines on one line", trains.dos), ("Audit failures", audit.with_game)):
                build_section(t); game_server.stop_game(); game_server.prepare_game(None, True, "4242"); game_server.launch_game(); f(GameSession(), check_that)
        except Exception as e: import traceback; traceback.print_exc(); check_that(f"test interrupted: {type(e).__name__}", False, e)
        finally: game_server.stop_game()
    print(f"{n[0] - len(failures)} of {n[0]} tests passed in {time.time() - t0:.0f} s." + (f" FAILED: {failures}" if failures else " All passed.")); return bool(failures)

if __name__ == "__main__": sys.exit((_pass_through if os.environ.get("FACTORIO_AI_TEST_WORKER") == "1" else pass_through)("--quick" in sys.argv))
