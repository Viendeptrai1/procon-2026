# Remote dev benchmark: E013 / E019, seed 0

This directory distributes an explicitly allowlisted, self-contained snapshot of the 400-instance dev batch `case_batch_v3_seed0` (fingerprint `d36d904f404db87c`) and the original E013/E019 solver code. The archive preserves exact bytes, including the payload hashes expected by the benchmark manifest, across Windows/Linux checkouts. No `.env`, credentials, `.git`, holdout/final datasets or sealed probes are inside the archive. `remote_bench.py` is also provided separately for code review; run the copy extracted from the archive with its accompanying metadata.

The solvers run on **CPU**, not CUDA/T4. Parallelism is across instances. The default worker count is at most 4, limited by CPU affinity/cgroup quota where detectable. Use CPU capacity allocated to your job.

## Download using Git on the SSH server

```bash
git clone --depth 1 --single-branch --branch codex/remote-benchmark-seed0 \
  --filter=blob:none --sparse https://github.com/Viendeptrai1/procon-2026.git ~/procon-benchmark
cd ~/procon-benchmark
git sparse-checkout set tools/remote_benchmark
cd tools/remote_benchmark
sha256sum -c SHA256SUMS

mkdir -p ~/hexudon_seed0_run
tar -xzf hexudon_remote_seed0.tar.gz -C ~/hexudon_seed0_run
cd ~/hexudon_seed0_run/hexudon_remote
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python remote_bench.py --verify-only
```

Python 3.10+ is required; 3.12 is preferred. The repository must be accessible to the server's Git credentials. Use a new checkout/extraction directory for an existing run rather than overwriting active files.

## Run both configurations on the same host

```bash
nohup .venv/bin/python -u remote_bench.py \
  --profiles e013 e019 --out results_seed0 > run.log 2>&1 &
tail -f run.log
```

E013 runs first, E019 second, exactly 400 instances and solver seed 0 each. Add `--jobs N` for an explicitly allocated CPU count. Ctrl+C on `tail` only stops displaying the log. `results_seed0/STATUS.json` records live progress; `SUMMARY.md` and `SUMMARY.json` are updated after each complete solver. Comparisons use 148 cases, with sensitivity analyses excluding heavy and excluding the seven stress cases.

To run only E019, use `--profiles e019 --out results_e019` and a separate log. To resume an interrupted run, rerun the original command with the same output folder, jobs, code, dependencies and host. Completed records are retained in flushed/fsynced checkpoints. A lock prevents two coordinators writing the same output folder. If the machine/process was killed without cleanup, verify the PID in `RUNNING.lock` is stopped before removing that stale lock. A torn checkpoint tail is rejected rather than silently ignored.

## Interpretation and verification

- Compare E013/E019 on the same server and worker count. CPU speed, contention, wall-clock caps and start admission can affect scores; inspect `capped_days` and `skipped_starts`. Original configurations are retained; this is not an equal-compute ablation.
- Server parallel runtimes do not replace the laptop jobs=1 timing gate or include competition network response time.
- This is dev screening with one solver seed, not promotion under the three-seed E023 protocol. Holdout remains unopened.
- The archive was verified against all 400 payloads. Local checks passed for immutable resume plans, duplicate/torn checkpoint rejection and payload mutation detection; two-worker wait/greedy smoke and resume succeeded; original E013/E019 each completed one real dev instance as explicitly PARTIAL technical smoke.

The extracted `README_VI.md` contains Vietnamese SCP alternatives and commands for copying results back to Windows.
