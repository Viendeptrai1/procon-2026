"""Solvers package: Base solver interface, algorithm implementations, and the solver registry."""

from __future__ import annotations
import inspect
from typing import Any

from .event_mcts import MCTSGreedySolver, MCTSBeamRolloutSolver, MCTSBeamPolishSolver
from .base import BaseSolver
from .jp_akashi import AkashiSolver
from .jp_sendai import SendaiSolver
from .baseline_wait import WaitSolver
from .greedy_bfs import GreedyBfsSolver
from .route_planner import RoutePlannerSolver
from .cpp_planner import CppRoutePlannerSolver
from .joint_day_beam import JointDayBeamSolver
from .joint_day_pw32 import JointDayPW32Solver

# Short CLI key -> solver class. Register new solvers here only; the CLI and web UI read this dict.
SOLVERS: dict[str, type[BaseSolver]] = {
    "mcts_greedy": MCTSGreedySolver,
    "mcts_beam_rollout": MCTSBeamRolloutSolver,
    "mcts_beam_polish": MCTSBeamPolishSolver,
    "wait": WaitSolver,
    "greedy": GreedyBfsSolver,
    "planner": RoutePlannerSolver,
    "cpp_planner": CppRoutePlannerSolver,
    "joint_day": JointDayBeamSolver,
    "joint_day_pw32": JointDayPW32Solver,
    "akashi": AkashiSolver,
    "sendai": SendaiSolver,
}


def solver_key(name: str) -> str:
    """Resolve a registry key or a solver display name (case-insensitive) to its registry key."""
    wanted = name.lower()
    if wanted in SOLVERS:
        return wanted
    for key, label in solver_labels().items():
        if wanted == label.lower():
            return key
    raise KeyError(f"Unknown solver '{name}'. Available: {', '.join(SOLVERS)}")


def solver_labels() -> dict[str, str]:
    """List names without constructing solvers or building the C++ library."""
    named_in_constructor = {"akashi": "Akashi-style SA", "sendai": "Sendai-style portfolio"}
    labels = {}
    for key, cls in SOLVERS.items():
        name = inspect.signature(cls).parameters.get("name")
        labels[key] = name.default if name and isinstance(name.default, str) else named_in_constructor.get(key, key)
    return labels


def make_solver(name: str, **params: Any) -> BaseSolver:
    """Build a fresh solver. `seed` is dropped for solvers whose constructor does not take one."""
    cls = SOLVERS[solver_key(name)]
    accepted = inspect.signature(cls.__init__).parameters
    if "seed" in params and "seed" not in accepted:
        params = {k: v for k, v in params.items() if k != "seed"}
    return cls(**params)


__all__ = ["BaseSolver", "WaitSolver", "GreedyBfsSolver", "RoutePlannerSolver", "JointDayBeamSolver", "JointDayPW32Solver", "SOLVERS", "solver_key", "make_solver"]
