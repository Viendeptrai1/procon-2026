# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Solution lab for **Procon Vietnam 2026 — HEXUDON** (Problem VI): route agents on a hex grid to collect udon from franchise spots, under fuel, terrain, and traffic constraints. The repo contains an offline simulator that mirrors the organizers' game engine, pluggable solvers, a benchmark harness, an HTTP client for the official server, and a canvas-based web visualizer. Prose docs are in Vietnamese.

## Read context first

Start at [context/README.md](context/README.md), the only map of the docs, and then load only the module the task needs. Docs come in three tiers:

- **Rules:** `context/`.
  - [rules.md](context/rules.md) tags every rule with its source: `[Đề]` (official statement), `[API]` (team-written API notes), `[Sim]` (the simulator's interpretation, unverified), or `[Server date]` (verified, with evidence).
  - [OPEN_QUESTIONS.md](context/OPEN_QUESTIONS.md) lists what is still unverified. Traffic in a real match is divided by the teams in the match, not the teams playing (Q4, mostly answered on 2026-10-31); the submission limit (Q7) is still open.
  - Verified on the server on 2026-10-30 ([evidence](docs/evidence/2026-10-30_q10_rules_probe.md)): the simulator matched every replay frame, and a 10-day GreedyBFS run scored the same online and offline.
    - Road traffic counts each agent (refuel agents too) per step on the cell.
    - A patrol parked on a spot overnight collects again at step 1 without moving. This is a real scoring lever.
- **Official sources:** `docs/official/` holds the problem statement (md and pdf), figures, and `API_DOCS.md`. They are read-only.
- **Evidence:** `docs/evidence/` holds dated server experiments. Resolving an open question means writing evidence, retagging the rule, fixing the simulator plus a test, and deleting the question.

Books and papers for algorithm theory live in `docs/books/`: AIMA 4e, Poole & Mackworth 1e, Luke's *Essentials of Metaheuristics*, Brownlee's *Clever Algorithms*, an orienteering-problem survey (arXiv 2512.16865), and a VRP-variants guide (arXiv 1906.06750). The full text is gitignored; only the README and `notes/` are versioned. [notes/hexudon_reading_map.md](docs/books/notes/hexudon_reading_map.md) maps parts of the problem to book sections.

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

python scripts/run_lab.py bench                      # all registered solvers × practice set
python scripts/run_lab.py bench -q Q01 -s greedy -v  # one instance, one solver, per-day output
python scripts/run_lab.py bench --set dev -s greedy --out experiments/E00N_x/results   # save result JSON
python scripts/run_lab.py compare BASE.json CAND.json                # paired lexicographic comparison
python scripts/run_lab.py bench --set holdout ... --reason "..."     # holdout: logged, only for promotion
python scripts/gen_instances.py                      # create missing dev/holdout instances; --replace SET regenerates
python scripts/check_instances.py --set dev --prefix DEV_A --tier A [--plot DIR]   # realism vs official maps of a tier
python scripts/run_lab.py list-maps                  # cached questions in data/questions/
python scripts/run_lab.py test-conn                  # verify server credentials
python scripts/run_lab.py fetch                      # re-download questions from the practice match
python scripts/run_lab.py submit -q Q01 -s greedy    # LIVE: resets the practice game and submits
python scripts/run_lab.py play -q Q06 --set mock --fake --day-seconds 10   # rehearse a real match offline (FakeServer, real clock)
python scripts/run_lab.py play -g <game_id>                          # LIVE real match: champion + safe-first submissions
python scripts/web_server.py 8000                    # visualizer at http://127.0.0.1:8000
```

There is no linter or formatter configured. `-s` takes keys from the solver registry and can be repeated.

`fetch`, `submit`, `play` (without `--fake`), `test-conn`, and the web UI's live submit all hit the real competition server; ask before running them. Everything else runs offline.

## Architecture

Layered as `core` ← `solvers` ← `lab` ← `scripts`/`web`, with `infra` used by `lab` and `scripts`. The detailed write-up with diagrams is in [context/architecture.md](context/architecture.md).

- **`src/core/`**: pure domain logic with no I/O.
  - `models.py`: dataclasses with `from_dict` constructors that map the server's camelCase JSON (`daySteps`, `fuelLimits`, …).
  - `hex_grid.py`: row-offset hex math with flat cell indices `pos = row*width + col`, plus BFS pathfinding that minimizes hop count, not steps or fuel.
  - `simulator.py`: `HexudonSimulator` is the offline ground truth. The flow is `initialize_match(agent_types)`, then for each day `get_day_state()` → `simulate_day(actions)`, then `get_match_result()`. `simulate_day` expands each agent's actions into a per-step position timeline, then for each step t = 1..S checks fuel at move initiation, applies arrivals, collects udon, and refuels. After the day it records road occupancy and computes the next day's traffic, assuming a single team.
  - `scorer.py`: ranks results lexicographically by distinct brands over the whole match, then the sum of daily distinct brands, then total servings, then response time (lower is better).
- **`src/solvers/`**: subclass `BaseSolver` and implement `select_agent_types(board, initial_agents) -> list[int]` (0 = patrol, 1 = refuel) and `solve_day(day, day_state, board, team_config) -> list[list[int]]`. Each action is a direction 0–5 or a wait `-k`.
- **`src/lab/`**: `LabRunner.run_offline` drives a solver through the simulator. `LabRunner.run_online` drives the same solver through the *practice* server, where a day resolves as soon as it is submitted.
  - `live.LiveMatch` plays a *real* match, which is clock-driven: it reads the board from `/config` during the agent-kind window (`/board` answers 409 then), and each day closes at its deadline. Each day it submits a fast safe plan (`greedy_sf`) at once, then the main solver's plan over it only if the simulator says it is valid and no worse. Brand memory comes from the server's `state.teams[id].distinct_types`. Logs go to `runs/` (gitignored).
  - `fake_server.FakeServer` mimics the live server's clock and endpoints on top of the simulator, for `tests/test_live.py` and `play --fake`.
  - `run_benchmark` builds a fresh solver per (instance, seed) and records scores, loose ceilings, per-day runtime and a git fingerprint.
  - `compare` pairs two results per instance under the official lexicographic order and adds a sign test.
  - `instances.load_set` loads `practice` (`data/questions/`, skipping the Q02 = Q01 duplicate), `dev` or `holdout` (`data/instances/`, made by `generator.py`).
- **`src/infra/`**: `ProconClient` handles JWT sign-in and the game endpoints, with game IDs formatted as `{question_id}:{team_id}`. `QuestionStorage` reads `data/questions/<Name>_<uuid>.json`, and `load_question` matches by filename substring, so `"Q01"` works.
- **`scripts/web_server.py` + `web/`**: a stdlib HTTP server. `POST /api/simulate` returns a per-step `timeline_trace` that `web/app.js` animates.

### Adding a solver

Add the class to `SOLVERS` in `src/solvers/__init__.py`. The CLI (`-s`) and the web UI read that dict. Constructor keyword arguments come from `bench --param key=value`, and a `seed` argument is passed from `--seeds` when the constructor accepts one. Stochastic or time-bounded solvers should take `seed` and `time_limit`.

## Developing a solution

Every score-affecting change follows [context/solution_process.md](context/solution_process.md):
1. Write a hypothesis and pre-registered accept/reject criteria in `experiments/ENNN_<slug>/PROTOCOL.md` before running.
2. Compare the candidate against the champion on `dev`.
3. Open `holdout` once, and only to confirm a promotion.
4. Confirm the score on the server.
5. Write `REPORT.md`.

The champion, ledger and rejected ideas live in [experiments/README.md](experiments/README.md).

Instance sets (details in solution_process.md):
- The official generator has at least two difficulty tiers, measured on 12 official maps (practice set + Mock Contest #14 in `data/mock/`, set `mock`; [evidence](docs/evidence/2026-10-31_instance_realism.md)):
  - Tier A: 30–32 cells per side, 10 days, 34/20/25% road/mountain/pond.
  - Tier B: 25 cells, 7 days, 24/15/15%, fuel as low as 68. Only 2 maps seen, so its parameters are a guess.
  - Both tiers: exact terrain counts, every spot adjacent to a road, agents start ≥ 9 hex apart.
- `DEV_A*` (stratified fuel bin × agents × brands) and `DEV_B*` (fuel bin) reproduce these tiers and decide promotion.
- Holdout was regenerated on 2026-11-02 (seed base 5001, 72 instances, twice the old size) after serving 3 promotions; regenerate again after ~3 more.
- `tune` (seed base 7001, 30 instances) is for probes before a PROTOCOL; it never decides a promotion. Probe there, not on practice or mock.
- `lowtune` (7501) and `lowho` (5501), 30 tier-B maps each with fuel 60–149, for changes aimed at low fuel: probe on `lowtune`; `lowho` decides like holdout (`--reason`, logged `[LOWHO]`). Opened once so far (E019).
- `final` (seed base 9001, 72 instances) is sealed: never run it during development. Run it once, just before the contest, to confirm the final champion beats earlier ones (needs `--reason`, logged as `[FINAL]`). Opened once, in E045 (v5.0 vs E019: 70 W / 0 L / 2 T).
- The official contest profiles ([context/contest_2026_config.md](context/contest_2026_config.md), BTC announcement of 2026-12-07) differ from practice: 6 profiles of 20–32 cells, 6–10 days, 30–60 s per day, 4–7 agents, and matches of 4 / 6 / 8 / 10 teams (round 1 / repechage / round 2 / final). Multi-team sets, played as arenas against frozen rivals:
  - `ood_dev` (40, development) and `ood_sealed` (40, blind; logged in `HOLDOUT_LOG.md`), run by `scripts/arena_bench.py` with N2 or N4 teams.
  - `contest_2026` (12 matches over the 6 profiles, N4/N8/N10), run by `scripts/bench_contest_2026.py`. Rivals there are our own older versions, so `#1` counts say nothing about real teams.
  - `tight_dev` / `tight_ho` (20 each, solo, tight on daily types): development and blind.
- `S*` instances are rule-range stress tests, used only to check validity and robustness.
- Re-check realism with `check_instances.py --tier A|B` after touching the generator or when new official maps arrive. A new terrain mix means a new tier in `TIERS`.
- Compare with `compare --prefix DEV_A --prefix DEV_B --by fuel_bin`.

Key findings so far:
- Champion is `cpp_planner` v5.2.1 (label `cpp_v521`, commit `6344eec`; `CHAMPION` in `run_lab.py`: `val_mode=4, val_alpha=1.5, val_root=0.15, last_day_turbo=True`). It is a C++17 engine, `src/solvers/cpp_core/hex_engine.cpp`, loaded through ctypes by `cpp_planner.py`, which rebuilds the library when the source is newer (`HEX_ENGINE_LIB` loads a prebuilt one, as on Modal). Before a match the working tree must be clean, so the library is built from committed code.
  - Core (E037–E040, v5.0): Phase 1 plans the day from about 25–33 starts (plan modes with and without the refuel depot, several fuel prices, beam builds), each improved by 4000 ruin-and-recreate rounds with beam 400. Phase 2 picks among them by a 3-day rollout (320 rounds, beam 120, day weights 0.72 / 0.32 / 0.12 / 0.05) under the traffic each plan creates, with a decongested candidate and the refuel agent's road load. Sealed `final`: 70 W / 0 L / 2 T over E019.
  - Multi-team (E046, v5.1), only when `multi_team`: Voronoi spread of patrols (`spread_mode` 3/4/5) and a shared day 0→1 traffic prior. Solo play stays bit-identical to v5.0. Blind `ood_sealed` N4: +5 C2, +235 C3, #1 on 16 → 21 of 40.
  - Value head (E050), solo only: a 10-weight linear value of the rollout's last state, scaled by `min(3.2, total stock / 50)`. Blind `tight_ho`: 10 W / 8 L / 2 T, +2 C2.
  - Final-day turbo (E057): on the last day only, 8 more deep starts (8000 / 550 rounds) and detour polish, capped at 0.6 × the time limit. The simulator picks the plan, so it never scores below the plan without it. Blind `tight_ho`: 3 W / 0 L / 17 T.
  - Live safety fixes from E051 (its adaptive depth was rejected). A day takes ≤ ~4 s on an M2, a small part of the 30–60 s the contest gives.
- Pattern since E048: ideas that win on `ood_dev` or `contest_2026` lose on blind `ood_sealed` N4 (E048, E049, E051–E056, E058). The bottleneck is valuing a multi-day state under other teams' traffic, not finding more single-day candidates, and deeper search overfits the rollout's traffic guess. E059 (cross-start route-pool packing on the last day) added nothing over E057.
- History up to E019 (Python `planner`: cheapest insertion, ruin-and-recreate, refuel depot, rollout): [experiments/README.md](experiments/README.md) and [context/e019_workflow.md](context/e019_workflow.md).
- `greedy` with `--param refuel_policy='"need"' --param path_metric='"steps_fuel"'` (label `greedy_sf`, champion of E003c) is the safe plan live play submits first each day (`SAFE` in `run_lab.py`). Greedy's defaults (`threshold`, `hops`) are the E000 baseline, kept so old results keep their meaning.
- Path cost must account for fuel: step-only Dijkstra (E003a) was rejected because roads cost 2 fuel per step. `steps + lambda*fuel` with lambda = daySteps × patrols / fuelLimits (E003c) wins in every fuel stratum.
- Every official map needs refuelling: a full tank covers only about 1/5–1/3 of a match. Without a refuel agent, patrols run dry after 2–4 days (E001: tier-A daily types 0.505 → 0.983).
- Criteria 1–2 are near the ceiling on tier A, so servings is where contenders differ. E003d reached ~0.66 of the tight servings bound (`servings_bound` in bench records, E004) at 200 rounds (≤ ~4 s/day). Run score benches on Modal (`bench --modal`, one container per instance and seed; champion dev reproduced local results 180/180); measure time gates on the laptop with `--jobs 1`, only when the user says it is free.
- Very low fuel (mock Q18, fuel 68) is still weak with a single refuel agent.
- Real matches (evidence 2026-10-31): every team starts on the same cells and stocks are per team, so opponents only interact through road traffic.
- Competitors ([evidence](docs/evidence/2026-10-31_competitor_practice.md)): other teams' practice scores and end-of-day replays can be read with `/practice/score` and `/practice/peer` (`{question}:{team}`). On the same boards, Phenikaa 1/2 lead every practice question by 4–47% servings, and on Q03/Q04 they also reach 200/200 daily types while the champion gets 192/199. The champion ranks 2nd–6th. Team 58 ("HCMUTE 2") is us. The gap is already present on day 1 (routing quality) and widens on later days (fuel and positioning).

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

## Cộng tác với Codex

Repo này có hai AI. Claude **viết** (ý tưởng, phương án, code, fix bug, test, thí nghiệm); Codex **phản biện và kiểm tra**. Quy trình đầy đủ nằm trong [COLLAB.md](COLLAB.md).

Trước khi làm:
1. Đọc `COLLAB.md`, `PRODUCT.md`, `TASK.md`.
2. Xem **Trạng thái** ở đầu `TASK.md`. Chỉ hành động khi đến lượt Claude: `PLANNING`, `IMPLEMENTING`, `CHANGES_REQUESTED`. Nếu chưa đến lượt, báo cho người dùng và dừng.
3. Với `CHANGES_REQUESTED`: đọc `REVIEW.md` trước.

Theo từng trạng thái:
- **`PLANNING`:** viết mục *Phương án* trong `TASK.md` (ý tưởng, giả thuyết và tiêu chí chấp nhận/bác bỏ, file sẽ sửa, cách kiểm tra, rủi ro), rồi chuyển sang `PLAN_REVIEW`. Không code trước khi phương án qua phản biện.
- **`IMPLEMENTING`:** code, viết test, chạy thí nghiệm theo mục *Developing a solution*. Commit, ghi `HANDOFF.md` (commit, thay đổi, lệnh đã chạy và kết quả, điểm chưa xong), rồi chuyển sang `IN_REVIEW`.
- **`CHANGES_REQUESTED`:** xử lý từng mã `R-NNN`. Trả lời **mọi** mã trong `HANDOFF.md`: đã sửa (kèm commit) hoặc không sửa (kèm lý do). Commit, rồi chuyển sang `IN_REVIEW`.

Quyền hạn:
- Không sửa `PRODUCT.md`, `COLLAB.md`, `AGENTS.md`, `REVIEW.md`. Trong `TASK.md` chỉ sửa mục *Phương án* và dòng *Trạng thái*.
- Không tự chuyển sang `DONE` hay ra khỏi `BLOCKED`; đó là quyền người dùng.
- Nếu không đồng ý một nhận xét, ghi lý do. Nếu thiếu yêu cầu hoặc cần chạy lệnh đụng server thật, chuyển sang `BLOCKED` và ghi lý do vào `TASK.md`.
