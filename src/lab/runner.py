"""LabRunner: Orchestrates executing solvers either offline or against the live server."""

from __future__ import annotations
import time
from typing import Any, Optional
from ..core.models import BoardConfig, ExtTraffic, TeamConfig, SimulationMatchResult
from ..core.simulator import HexudonSimulator
from ..solvers.base import BaseSolver
from ..infra.client import ProconClient


class LabRunner:
    """Executes a solver in offline simulation mode or online competition mode."""

    @staticmethod
    def run_offline(
        solver: BaseSolver,
        board: BoardConfig,
        team_config: TeamConfig,
        verbose: bool = False,
        traffic: Optional[ExtTraffic] = None,
    ) -> SimulationMatchResult:
        """Run a solver completely offline using HexudonSimulator.

        `traffic` is the instance's fixed outside road load (src/lab/traffic.py). Only the simulator
        gets it; the solver sees each day's road status in the day state, as on the server."""
        sim = HexudonSimulator(board, team_config, traffic=traffic)
        agent_types = solver.select_agent_types(board, team_config.agents)
        sim.initialize_match(agent_types)

        total_days = len(board.day_steps)

        for day in range(total_days):
            day_state = sim.get_day_state()
            t0 = time.perf_counter()
            actions = solver.solve_day(day, day_state, board, team_config)
            elapsed = time.perf_counter() - t0

            day_res = sim.simulate_day(actions, response_time_sec=elapsed)
            if verbose:
                status = "OK" if day_res.valid else f"FAIL ({day_res.error_message})"
                print(
                    f"[{solver.name}] Day {day + 1}/{total_days} -> {status} | "
                    f"Brands: {len(day_res.brands_collected_today)} | "
                    f"Servings: {day_res.servings_collected_today} | "
                    f"Time: {elapsed:.3f}s"
                )

            if not day_res.valid:
                break

        return sim.get_match_result()

    @staticmethod
    def run_online(
        solver: BaseSolver,
        client: ProconClient,
        question_id: str,
        reset_practice: bool = True,
        verbose: bool = True,
    ) -> dict[str, Any]:
        """Run a solver against the live Procon game server."""
        game_id = client.format_game_id(question_id)

        if reset_practice:
            if verbose:
                print(f"[{solver.name}] Resetting practice game: {game_id}...")
            client.practice_reset(game_id)

        if verbose:
            print(f"[{solver.name}] Fetching board and team config...")
        board = client.get_board(game_id)
        team_config = client.get_config(game_id)

        # 1. Select agent types
        agent_types = solver.select_agent_types(board, team_config.agents)
        if verbose:
            print(f"[{solver.name}] Selecting agent types: {agent_types}...")
        client.select_agent_types(game_id, agent_types)

        total_days = len(board.day_steps)
        day_results = []
        total_response_time = 0.0

        for day_idx in range(total_days):
            # 2. Get day state
            day_state = client.get_day(game_id)
            if verbose:
                print(
                    f"[{solver.name}] Day {day_idx + 1}/{total_days} - "
                    f"Required steps: {board.day_steps[day_idx]}"
                )

            # 3. Solve day
            t0 = time.perf_counter()
            actions = solver.solve_day(day_idx, day_state, board, team_config)
            elapsed = time.perf_counter() - t0
            total_response_time += elapsed

            # 4. Submit actions
            submit_resp = client.submit_actions(game_id, day_state.day, actions, is_practice=board.is_practice)
            if verbose:
                print(f"[{solver.name}] Submitted actions -> {submit_resp}")

            day_results.append({
                "day": day_idx + 1,
                "elapsed": elapsed,
                "response": submit_resp,
            })

        # 5. Read final score
        try:
            score_data = client.get_score(game_id)
        except Exception as e:
            score_data = {"error": str(e)}

        return {
            "solver": solver.name,
            "game_id": game_id,
            "total_days": total_days,
            "total_response_time": total_response_time,
            "score_data": score_data,
            "day_results": day_results,
        }
