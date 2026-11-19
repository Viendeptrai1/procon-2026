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
- `final` (seed base 9001, 72 instances) is sealed: never run it during development. Run it once, just before the contest, to confirm the final champion beats earlier ones (needs `--reason`, logged as `[FINAL]`).
- `S*` instances are rule-range stress tests, used only to check validity and robustness.
- Re-check realism with `check_instances.py --tier A|B` after touching the generator or when new official maps arrive. A new terrain mix means a new tier in `TIERS`.
- Compare with `compare --prefix DEV_A --prefix DEV_B --by fuel_bin`.

Key findings so far:
- Champion is `planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts='"0:0,0.5:0,0:1,0:0m"' --param rollout=40 --param admit=1.25 --param mobile_gate=1.3 --param complete=8` (label `planner_e019_mstart`, E005c + E011b + E013 + E015c + E019; `CHAMPION` in `run_lab.py`).
  - Base (E003d): whole-day routes for all patrols by cheapest insertion in ranking order, then 200 ruin-and-recreate rounds per day (seeded, deterministic). It reuses greedy's agent-type rule (`need`) and `steps + lambda*fuel` leg costs.
  - Depot (E005): the refuel agent parks at a depot all day (its own cell or one of 4 central plain cells, picked by the day's objective). Patrol routes may stop there to refill, and must end the day able to get back to it.
  - Rescue: after the depot's last use, the refuel agent leaves to refill overnight the patrol with the least fuel.
  - Guard: each day also plans without the depot (first, same time budget) and submits whichever plan the simulator ranks higher.
  - Depot lambda (E011b): the depot plan prices fuel at a refill round trip (2 × mean steps from spots to the most central plain cell) per tank, about 0.25 instead of 2–3; the guard's plain plan keeps the old lambda. Holdout 28 W / 2 L over E005c; server Q03 20/200/673, matching offline.
  - Beam starts (E013): the depot plan also starts from two per-patrol beam-search builds (width 200; brands first, and servings only) and splits the 200 ruin-and-recreate rounds across the three starts. Cheapest insertion got stuck at 61–64 on Q03 day 1 where a single-patrol beam reaches 70 (the leading team got 69): stocks exceed the patrol count, so patrols should overlap on dense clusters. Holdout 29 W / 1 L over E011b; server Q09 15/150/711, matching offline.
  - Several plans + rollout (E015c): each day plans three times (the plan above; with a planning-only surcharge of 0.5 per move from a road cell; with seed + 1), scores each on today plus tomorrow planned by a quick planner (40 rounds) under the traffic the plan creates (the solver keeps its own road history), and keeps the best that is not worse today on brands. A further plan starts only if the time left is ≥ 1.25 × the first plan's time (`admit`). Diagnosis: our own road traffic costs 10–20% servings (no-traffic runs). Dev 43 W / 4 L, holdout 28 W / 1 L over E013; worst day 27% of daySeconds on the laptop; server Q10 15/150/725, matching offline and tying the practice leader.
  - Two-station refuel as a fourth start + complete brands (E019): on days longer than 1.3 tanks, a fourth plan (`0:0m`) may move the refuel agent between two stations mid-day (E017's schedules); it is kept only if it wins on today + tomorrow in the rollout, since picking it inside each plan by today's objective lost daily types the next short day (E017, E018 rejected). While the kept plan misses a brand today, up to 8 more seeds are tried (`complete`). Low-fuel decision set `lowho` 14 W / 0 L (p = 0.0001), holdout 5001 5 W / 0 L, dev 5 / 0, mock 1 / 0, no instance lost on criteria 1–2; worst day 24% of daySeconds on the laptop; server: all 8 practice questions match offline.
  - Results: dev servings/bound A 0.664 → 0.720, B 0.657 → 0.804; new holdout 22 W / 2 L; server Q06 15/150/708, matching offline. Remaining weakness: the per-day objective still drops a daily type on some short days (holdout HO_A02, HO_A14).
- Known weakness (E003d): the objective is per-day, so a route can end the day badly placed for a short next day; tier-A/B daily types drop on some short days (Q03 −8). E008 (next-day coverage lookahead) was rejected as too noisy; E009 (selective, constraint-style lookahead) is next. E010 (2000 rounds instead of 200) was rejected: the per-day objective does not value end-of-day fuel, so stronger search drains tanks on low-fuel maps and later days collapse; E011 (fuel-aware objective) targets this.
- `greedy` with `--param refuel_policy='"need"' --param path_metric='"steps_fuel"'` (label `greedy_sf`) was the previous champion (E003c). Greedy's defaults (`threshold`, `hops`) are the E000 baseline, kept so old results keep their meaning.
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
