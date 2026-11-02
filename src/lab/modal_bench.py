"""Run benchmark tasks on Modal (`bench --modal`): one container per (instance, seed), all in parallel.

Each task runs `_run_one` exactly as a local process would, on 1 CPU, with the local `src` package
(uncommitted changes included, which the git fingerprint marks as dirty). Only the solver code and the
instances are sent; credentials in `.env` are never read or uploaded.

Per-day runtimes are measured on Modal's CPUs, not this machine's. Scores match a local run as long as no
day hits the time cap (`capped_days`), so time gates are still measured locally (`--jobs 1`).
"""

from __future__ import annotations
from pathlib import Path
from typing import Any, Callable, Optional

import modal

ROOT = Path(__file__).resolve().parents[2]

app = modal.App("hexudon-bench")
image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install("tabulate>=0.9.0", "pydantic>=2.0.0", "requests>=2.31.0", "python-dotenv>=1.0.0")
         .add_local_python_source("src"))


@app.function(image=image, cpu=1.0, memory=1024, timeout=3600, retries=1)
def run_task(task: tuple) -> dict[str, Any]:
    from src.lab.benchmark import _run_one
    return _run_one(*task)


def run_remote(tasks: list[tuple], progress: Callable[[int], None]) -> list[Optional[dict[str, Any]]]:
    records: list[Optional[dict[str, Any]]] = []
    with app.run():
        for done, rec in enumerate(run_task.map(tasks), 1):
            records.append(rec)
            progress(done)
    return records
