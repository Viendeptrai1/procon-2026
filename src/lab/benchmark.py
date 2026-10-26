"""Benchmarking harness: Compares multiple solvers across diverse map configurations."""

from __future__ import annotations
from typing import Sequence
from tabulate import tabulate

from ..core.models import BoardConfig, TeamConfig, SimulationMatchResult
from ..solvers.base import BaseSolver
from .runner import LabRunner


class BenchmarkHarness:
    """Runs solvers across test maps and produces comparison tables."""

    def __init__(self, solvers: Sequence[BaseSolver]):
        self.solvers = list(solvers)

    def run_suite(
        self,
        questions: list[tuple[str, BoardConfig, TeamConfig]],
        verbose: bool = False,
    ) -> list[dict[str, any]]:
        """Run all registered solvers on a list of questions (question_name, board, team_config)."""
        records = []

        for q_name, board, team_config in questions:
            for solver in self.solvers:
                res: SimulationMatchResult = LabRunner.run_offline(
                    solver=solver,
                    board=board,
                    team_config=team_config,
                    verbose=verbose,
                )
                records.append({
                    "question": q_name,
                    "solver": solver.name,
                    "valid": "YES" if res.valid else "NO",
                    "distinct_brands": res.score.distinct_types,
                    "cumulative_brands": res.score.cumulative_daily_types,
                    "servings": res.score.total_servings,
                    "runtime_sec": round(res.score.cumulative_response_time, 4),
                    "error": res.error_message or "",
                })

        return records

    @staticmethod
    def format_table(records: list[dict[str, any]], fmt: str = "github") -> str:
        """Format benchmark records into a GitHub markdown or terminal table."""
        if not records:
            return "No benchmark records available."

        headers = [
            "Question",
            "Solver",
            "Valid",
            "Distinct Brands",
            "Cumulative Brands",
            "Total Servings",
            "Runtime (s)",
            "Notes",
        ]
        rows = [
            [
                r["question"],
                r["solver"],
                r["valid"],
                r["distinct_brands"],
                r["cumulative_brands"],
                r["servings"],
                r["runtime_sec"],
                r["error"] if r["error"] else "-",
            ]
            for r in records
        ]
        return tabulate(rows, headers=headers, tablefmt=fmt)
