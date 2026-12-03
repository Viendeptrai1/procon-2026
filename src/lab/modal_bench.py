"""Run benchmark tasks on Modal (`bench --modal`): one container per (instance, seed), all in parallel.

Each task runs `_run_one` exactly as a local process would, with the local `src` package (uncommitted
changes included, which the git fingerprint marks as dirty). Only the solver code and the instances are
sent; credentials in `.env` are never read or uploaded.

Python solvers get 1 CPU. `cpp_planner` gets its own image and function: the image carries a clang build
of `hex_engine.cpp` (portable x86-64-v2, loaded through HEX_ENGINE_LIB instead of the local -march=native
build), and each container gets 4 physical cores (8 threads, about the laptop's 8 cores) as a hard limit,
so the solver's 8 worker threads are not throttled into its time caps.

Per-day runtimes are measured on Modal's CPUs, not this machine's. Scores match a local run as long as no
day hits the time cap (`capped_days`), so time gates are still measured locally (`--jobs 1`). The C++
engine built with clang/libstdc++ on x86 is not bit-identical to the macOS/arm64 build (tie order of
unordered containers and std::sort, FP contraction), so compare cpp_planner runs within one runner.
"""

from __future__ import annotations
from pathlib import Path
from typing import Any, Callable, Optional

import modal

ROOT = Path(__file__).resolve().parents[2]
_CPP_SRC = ROOT / "src" / "solvers" / "cpp_core" / "hex_engine.cpp"
_REMOTE_CPP_DIR = "/opt/hex_engine"
_PIP = ("tabulate>=0.9.0", "pydantic>=2.0.0", "requests>=2.31.0", "python-dotenv>=1.0.0")

app = modal.App("hexudon-bench")
image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install(*_PIP)
         .add_local_python_source("src"))

# The C++ layer is rebuilt only when hex_engine.cpp changes; Python edits are mounted at start-up.
cpp_image = (modal.Image.debian_slim(python_version="3.11")
             .apt_install("clang")
             .pip_install(*_PIP)
             .add_local_file(str(_CPP_SRC), f"{_REMOTE_CPP_DIR}/hex_engine.cpp", copy=True)
             .run_commands(f"clang++ -O3 -march=x86-64-v2 -std=c++17 -pthread -shared -fPIC "
                           f"{_REMOTE_CPP_DIR}/hex_engine.cpp -o {_REMOTE_CPP_DIR}/libhex_engine.so")
             .env({"HEX_ENGINE_LIB": f"{_REMOTE_CPP_DIR}/libhex_engine.so"})
             .add_local_python_source("src"))

CPP_SOLVERS = ("cpp_planner",)
CPP_THREADS = 8


@app.function(image=image, cpu=1.0, memory=1024, timeout=3600, retries=1)
def run_task(task: tuple) -> dict[str, Any]:
    from src.lab.benchmark import _run_one
    return _run_one(*task)


@app.function(image=cpp_image, cpu=(4.0, 4.0), memory=2048, timeout=3600, retries=1)
def run_task_cpp(task: tuple) -> dict[str, Any]:
    from src.lab.benchmark import _run_one
    return _run_one(*task)


def _with_threads(task: tuple) -> tuple:
    """Pin cpp_planner's worker threads (default os.cpu_count(), the Modal host's count) to the container."""
    params = dict(task[4])
    params.setdefault("threads", CPP_THREADS)
    return task[:4] + (params,) + task[5:]


def run_remote(tasks: list[tuple], progress: Callable[[int], None]) -> list[Optional[dict[str, Any]]]:
    cpp = any(t[0] in CPP_SOLVERS for t in tasks)
    fn = run_task_cpp if cpp else run_task
    if cpp:
        tasks = [_with_threads(t) if t[0] in CPP_SOLVERS else t for t in tasks]
    records: list[Optional[dict[str, Any]]] = []
    with app.run():
        for done, rec in enumerate(fn.map(tasks), 1):
            records.append(rec)
            progress(done)
    return records
