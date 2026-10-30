# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Solution lab for **Procon Vietnam 2026 — HEXUDON** (Problem VI): route agents on a hex grid to collect udon from franchise spots, under fuel, terrain, and traffic constraints. The repo contains an offline simulator that mirrors the organizers' game engine, pluggable solvers, a benchmark harness, an HTTP client for the official server, and a canvas-based web visualizer. Prose docs are in Vietnamese.

## Read context first

Start at [context/README.md](context/README.md), the only map of the docs, and then load only the module the task needs. Docs come in three tiers:

- **Rules:** `context/`.
  - [rules.md](context/rules.md) tags every rule with its source: `[Đề]` (official statement), `[API]` (team-written API notes), `[Sim]` (the simulator's interpretation, unverified), or `[Server date]` (verified, with evidence).
  - [OPEN_QUESTIONS.md](context/OPEN_QUESTIONS.md) lists what is still unverified. The biggest open item is how traffic is divided in multi-team matches (Q4).
  - Verified on the server on 2026-10-30 ([evidence](docs/evidence/2026-10-30_q10_rules_probe.md)): the simulator matched every replay frame, and a 10-day GreedyBFS run scored the same online and offline.
    - Road traffic counts each agent (refuel agents too) per step on the cell.
    - A patrol parked on a spot overnight collects again at step 1 without moving. This is a real scoring lever.
- **Official sources:** `docs/official/` holds the problem statement (md and pdf), figures, and `API_DOCS.md`. They are read-only.
- **Evidence:** `docs/evidence/` holds dated server experiments. Resolving an open question means writing evidence, retagging the rule, fixing the simulator plus a test, and deleting the question.

Books for algorithm theory live in `docs/books/` (AIMA 4e, Poole & Mackworth 1e). The full text is gitignored; only the README and `notes/` are versioned. [notes/hexudon_reading_map.md](docs/books/notes/hexudon_reading_map.md) maps parts of the problem to book sections.

Search books, rules, official docs, and evidence with the KB index, which is diacritic-insensitive:

```bash
python3 scripts/kb/kb.py search "simulated annealing" [--corpus rules|official|evidence|books]
python3 scripts/kb/kb.py read <id> [--context 1]
python3 scripts/kb/pdf_to_md.py docs/books/_pdf/<file>.pdf <slug>   # add a book (needs pdftotext + pypdf)
```

The index lives in `.kb/` and rebuilds itself when any indexed `.md` file is newer than it. Keep one topic in one place: when a rule changes, edit its module and delete the superseded text instead of keeping copies.

## Commands

Python ≥ 3.10. `pytest.ini` sets `pythonpath = .`, so imports are `from src.core...` and commands run from the repo root.

```bash
python3 -m pip install -r requirements.txt

pytest -v                                            # all tests
pytest tests/test_simulator.py -v                    # one file
pytest tests/test_hex_grid.py::test_hex_distance -v  # one test

python scripts/run_lab.py bench                      # all solvers × all cached questions
python scripts/run_lab.py bench -q Q01 -s greedy -v  # one question, one solver, per-day output
python scripts/run_lab.py list-maps                  # cached questions in data/questions/
python scripts/run_lab.py test-conn                  # verify server credentials
python scripts/run_lab.py fetch                      # re-download questions from the practice match
python scripts/run_lab.py submit -q Q01 -s greedy    # LIVE: resets the practice game and submits
python scripts/web_server.py 8000                    # visualizer at http://127.0.0.1:8000
```

There is no linter or formatter configured. `-s` only accepts `wait` or `greedy`. Any other value is silently ignored, and `bench` then runs every solver.

`fetch`, `submit`, `test-conn`, and the web UI's live submit all hit the real competition server; ask before running them. Everything else runs offline.

## Architecture

Layered as `core` ← `solvers` ← `lab` ← `scripts`/`web`, with `infra` used by `lab` and `scripts`. The detailed write-up with diagrams is in [context/architecture.md](context/architecture.md).

- **`src/core/`**: pure domain logic with no I/O.
  - `models.py`: dataclasses with `from_dict` constructors that map the server's camelCase JSON (`daySteps`, `fuelLimits`, …).
  - `hex_grid.py`: row-offset hex math with flat cell indices `pos = row*width + col`, plus BFS pathfinding that minimizes hop count, not steps or fuel.
  - `simulator.py`: `HexudonSimulator` is the offline ground truth. The flow is `initialize_match(agent_types)`, then for each day `get_day_state()` → `simulate_day(actions)`, then `get_match_result()`. `simulate_day` expands each agent's actions into a per-step position timeline, then for each step t = 1..S checks fuel at move initiation, applies arrivals, collects udon, and refuels. After the day it records road occupancy and computes the next day's traffic, assuming a single team.
  - `scorer.py`: ranks results lexicographically by distinct brands over the whole match, then the sum of daily distinct brands, then total servings, then response time (lower is better).
- **`src/solvers/`**: subclass `BaseSolver` and implement `select_agent_types(board, initial_agents) -> list[int]` (0 = patrol, 1 = refuel) and `solve_day(day, day_state, board, team_config) -> list[list[int]]`. Each action is a direction 0–5 or a wait `-k`.
- **`src/lab/`**: `LabRunner.run_offline` drives a solver through the simulator. `LabRunner.run_online` drives the same solver against the live server through `ProconClient`. `BenchmarkHarness` runs a solvers × questions grid.
- **`src/infra/`**: `ProconClient` handles JWT sign-in and the game endpoints, with game IDs formatted as `{question_id}:{team_id}`. `QuestionStorage` reads `data/questions/<Name>_<uuid>.json`, and `load_question` matches by filename substring, so `"Q01"` works.
- **`scripts/web_server.py` + `web/`**: a stdlib HTTP server. `POST /api/simulate` returns a per-step `timeline_trace` that `web/app.js` animates.

### Adding a solver

Solvers aren't discovered automatically. A new one must be wired in by hand in:
1. `src/solvers/__init__.py`
2. `scripts/run_lab.py`: the solver list and the `-s` name matching in `cmd_bench` and `cmd_submit`
3. `scripts/web_server.py`: the `/api/solvers` list and the two `GreedyBfsSolver() if solver_name == "GreedyBFS" else WaitSolver()` ternaries

`BenchmarkHarness` reuses one solver instance across all questions. Any per-match state must be reset in `select_agent_types`, which is called once at the start of every match.

## Plan validity

Breaking any of these invalidates the whole day's submission. The full rules are in [context/rules.md](context/rules.md).
- For every agent, the summed step durations of its actions must equal `board.day_steps[day]` exactly. Pad the end with a wait `-k`.
- Move time and fuel are charged by the cell the move **starts from**:
  - Plain: 2 steps, 1 fuel.
  - Road: 1, 2, or 4 steps depending on that day's traffic, 2 fuel.
  - Mountain: 3 steps, 2 fuel.
- Never enter a pond or leave the map.
- A patrol agent must have enough fuel when each move starts.

## Environment

`ProconClient` reads `.env` (gitignored) for `PROCON_BASE_URL`, `PROCON_ACCOUNT`, `PROCON_PASSWORD`, and optionally `PROCON_TOKEN` and `PROCON_TEAM_ID` (see `.env.example`).
