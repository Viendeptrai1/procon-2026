"""E033 (planner + meet=true) against cpp_planner v4.5 on case_batch_v3_seed0, with detailed logs.
Same as run_e033_cpp.sh, but in Python so it runs on Windows (PowerShell) as well as Linux / macOS.

  python run_e033_cpp.py check      # build the C++ engine, load it, play one small instance with each arm
  python run_e033_cpp.py smoke      # 12 instances, seed 0, both arms; checks the logs, estimates the full run
  python run_e033_cpp.py e033       # full run of E033 (seeds --seeds)
  python run_e033_cpp.py cpp        # full run of cpp_planner
  python run_e033_cpp.py all        # e033 then cpp (never both at once)
  python run_e033_cpp.py analyze    # REPORT.md + CSV in <out>/analysis
  python run_e033_cpp.py timing     # time gate: the 12 smoke instances, one match at a time
  python run_e033_cpp.py sweep      # E040: cpp_planner with more search time (see experiments/E040_cpp_time_sweep)

Options: --seeds 0,1,2  --jobs-e033 N (default cores-2)  --jobs-cpp 1  --cpp-threads N (default cores)
         --cpp-budget X (share of daySeconds, solver default 0.35; decide before the full run)  --out results/e033_cpp
Run ONE arm at a time on an otherwise idle machine. Re-running a command resumes where it stopped.
Logs: <out>/logs/<arm>__s<seed>.log"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("REPO", HERE.parents[1])).resolve()
SET = os.environ.get("SET", "case_batch_v3_seed0")
FP = os.environ.get("FP", "d36d904f404db87c")
CH = ["--param", "iterations=200", "--param", "depot=true", "--param", "rescue=true", "--param", "guard=true",
      "--param", "depot_lam=true", "--param", "beam=200", "--param", 'starts="0:0,0.5:0,0:1,0:0m"',
      "--param", "rollout=40", "--param", "admit=1.25", "--param", "mobile_gate=1.3", "--param", "complete=8"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass


def env() -> dict:
    e = dict(os.environ)
    e["PYTHONPATH"] = os.pathsep.join([str(REPO), str(HERE)] + ([e["PYTHONPATH"]] if e.get("PYTHONPATH") else []))
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONUTF8"] = "1"
    return e


def stream(cmd: list[str], log: Path | None) -> int:
    """Run cmd in tools/jpbench, print its output and append it to log."""
    fh = log.open("a", encoding="utf-8") if log else None
    try:
        p = subprocess.Popen(cmd, cwd=HERE, env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", bufsize=1)
        for line in p.stdout:
            print(line, end="", flush=True)
            if fh:
                fh.write(line)
                fh.flush()
        return p.wait()
    finally:
        if fh:
            fh.close()


def arm_args(arm: str, a) -> list[str]:
    if arm == "e033":
        return ["--solver", "planner", *CH, "--param", "meet=true", "--label", "e033"]
    out = ["--solver", "cpp_planner", "--param", f"threads={a.cpp_threads}", "--label", "cpp_v45"]
    if a.cpp_budget:
        out += ["--param", f"budget={a.cpp_budget}"]
    return out


def sweep_args(conf: str, a) -> list[str]:
    """it<N>: C++ search rounds (generation phase); ro<N>: rollout rounds (scoring phase); both may be combined,
    e.g. it16000ro1280. Everything else is the cpp_planner v4.5 default, with budget --sweep-budget."""
    import re
    m = re.fullmatch(r"(?:it(\d+))?(?:ro(\d+))?", conf)
    if not m or not (m.group(1) or m.group(2)):
        raise SystemExit(f"[e033_cpp] bad sweep config {conf!r} (use it<N>, ro<N> or it<N>ro<N>)")
    out = ["--solver", "cpp_planner", "--param", f"threads={a.cpp_threads}", "--label", f"cpp_{conf}",
           "--param", f"budget={a.sweep_budget}"]
    if m.group(1):
        out += ["--param", f"iterations={m.group(1)}"]
    if m.group(2):
        out += ["--param", f"rollout_iters={m.group(2)}"]
    return out


def build_cpp() -> None:
    """Build the C++ engine once, before any parallel run (on Windows a loaded DLL cannot be replaced)."""
    code = ("from src.solvers.cpp_planner import build_and_load_lib, find_compiler, compile_command, _LIB_PATH;"
            "print('[e033_cpp] compiler:', find_compiler());"
            "print('[e033_cpp] command :', ' '.join(compile_command(find_compiler(), _LIB_PATH)));"
            "lib = build_and_load_lib(); print('[e033_cpp] C++ engine loaded:', _LIB_PATH)")
    rc = stream([sys.executable, "-c", code], None)
    if rc:
        raise SystemExit(f"[e033_cpp] building the C++ engine failed (exit {rc}); see the compiler output above")


def run(arm: str, seed: int, jobs: int, out: Path, a, extra: list[str] = (), solver_args: list[str] | None = None,
        detail_dir: Path | None = None) -> None:
    (out / "logs").mkdir(parents=True, exist_ok=True)
    log = out / "logs" / f"{arm}__s{seed}.log"
    res = out / f"{arm}__s{seed}.json"
    head = f"[e033_cpp] {dt.datetime.now():%Y-%m-%d %H:%M:%S} arm={arm} seed={seed} jobs={jobs} -> {res}\n"
    print(head, end="")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(head)
    cmd = [sys.executable, "-m", "jpbench.run", "--team", "repo", *(solver_args or arm_args(arm, a)),
           "--repo-seed", str(seed), "--set", SET, "--jobs", str(jobs),
           "--detail-dir", str(detail_dir or (out / "detail" / arm / f"s{seed}")),
           "--out", str(res), *extra]
    if FP:
        cmd += ["--expect-fingerprint", FP]
    rc = stream(cmd, log)
    if rc:
        raise SystemExit(f"[e033_cpp] {arm} seed {seed} stopped with exit code {rc} (log: {log})")


def complete(res: Path) -> bool:
    if not res.exists() or res.stat().st_size == 0:
        return False
    try:
        import json
        return "partial" not in json.loads(res.read_text(encoding="utf-8"))
    except ValueError:
        return False


def full(arm: str, jobs: int, out: Path, a) -> None:
    for seed in a.seeds:
        if complete(out / f"{arm}__s{seed}.json"):
            print(f"[e033_cpp] {arm} seed {seed} already complete")
            continue
        run(arm, seed, jobs, out, a)


def analyze(out: Path, files_a: list[str], files_b: list[str], extra: list[str] = ()) -> int:
    return stream([sys.executable, "-m", "jpbench.analyze_e033_cpp", "--a", *files_a, "--b", *files_b,
                   "--name-a", "E033", "--name-b", "cpp_v45", "--out", str(out / "analysis"), *extra], None)


def main() -> int:
    ncpu = os.cpu_count() or 4
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["check", "smoke", "e033", "cpp", "all", "analyze", "timing", "sweep",
                                     "sweep-analyze"])
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--jobs-e033", type=int, default=max(1, ncpu - 2))
    ap.add_argument("--jobs-cpp", type=int, default=1)
    ap.add_argument("--cpp-threads", type=int, default=min(8, ncpu))
    ap.add_argument("--cpp-budget", default=None)
    ap.add_argument("--out", default="results/e033_cpp")
    ap.add_argument("--smoke-names", default="sets/e033_cpp_smoke.txt")
    ap.add_argument("--sweep-configs", default="it4000,it8000,it16000,it32000,ro640,ro1280,it16000ro1280",
                    help="E040: cpp_planner settings to run; the first one is the base of the comparison")
    ap.add_argument("--sweep-seeds", default="0,1")
    ap.add_argument("--sweep-budget", default="0.9", help="E040: time cap as a share of daySeconds")
    a = ap.parse_args()
    a.seeds = [int(x) for x in a.seeds.split(",") if x.strip()]
    out = Path(a.out)
    if not out.is_absolute():
        out = HERE / out
    print(f"[e033_cpp] repo {REPO} | set {SET} | {ncpu} cores | jobs e033 {a.jobs_e033} | "
          f"jobs cpp {a.jobs_cpp} x {a.cpp_threads} threads | seeds {a.seeds} | out {out}")
    if a.mode in ("smoke", "cpp", "all", "timing", "check", "sweep") and a.jobs_cpp * a.cpp_threads > ncpu:
        print(f"[e033_cpp] jobs-cpp x cpp-threads = {a.jobs_cpp * a.cpp_threads} > {ncpu} cores", file=sys.stderr)
        return 2
    names = ["--names", "@" + str((HERE / a.smoke_names) if not Path(a.smoke_names).is_absolute() else a.smoke_names)]

    if a.mode == "check":
        build_cpp()
        o = out / "check"
        one = ["--names", "CASE_K085_mid"]
        run("e033", 0, 1, o, a, one)
        run("cpp", 0, 1, o, a, one)
        print(f"[e033_cpp] check OK: both arms played CASE_K085_mid ({o})")
    elif a.mode in ("smoke", "timing"):
        o = out / a.mode
        je, jc = (a.jobs_e033, a.jobs_cpp) if a.mode == "smoke" else (1, 1)
        run("e033", 0, je, o, a, names)
        build_cpp()
        run("cpp", 0, jc, o, a, names)
        fa, fb = [str(o / "e033__s0.json")], [str(o / "cpp__s0.json")]
        if a.mode == "smoke":
            stream([sys.executable, "-m", "jpbench.analyze_e033_cpp", "estimate", "--a", *fa, "--b", *fb], None)
        analyze(o, fa, fb, ["--partial-ok"])
        print(f"[e033_cpp] {a.mode} report: {o / 'analysis' / 'REPORT.md'}")
    elif a.mode == "e033":
        full("e033", a.jobs_e033, out, a)
    elif a.mode == "cpp":
        build_cpp()
        full("cpp", a.jobs_cpp, out, a)
    elif a.mode == "all":
        full("e033", a.jobs_e033, out, a)
        build_cpp()
        full("cpp", a.jobs_cpp, out, a)
    elif a.mode == "sweep":
        o = out / "sweep"
        build_cpp()
        confs = [c.strip() for c in a.sweep_configs.split(",") if c.strip()]
        for seed in [int(x) for x in a.sweep_seeds.split(",") if x.strip()]:
            for conf in confs:
                arm = f"cpp_{conf}"
                if complete(o / f"{arm}__s{seed}.json"):
                    print(f"[e033_cpp] {arm} seed {seed} already complete")
                    continue
                run(arm, seed, 1, o, a, names, solver_args=sweep_args(conf, a),
                    detail_dir=o / f"detail_{arm}_s{seed}")
        return stream([sys.executable, "-m", "jpbench.analyze_e033_cpp", "sweep", "--a", str(o),
                       "--b", ",".join(f"cpp_{c.strip()}" for c in a.sweep_configs.split(",") if c.strip()),
                       "--out", str(o / "analysis")], None)
    elif a.mode == "sweep-analyze":
        o = out / "sweep"
        return stream([sys.executable, "-m", "jpbench.analyze_e033_cpp", "sweep", "--a", str(o),
                       "--b", ",".join(f"cpp_{c.strip()}" for c in a.sweep_configs.split(",") if c.strip()),
                       "--out", str(o / "analysis")], None)
    elif a.mode == "analyze":
        return analyze(out, [str(out / f"e033__s{s}.json") for s in a.seeds],
                       [str(out / f"cpp__s{s}.json") for s in a.seeds])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
