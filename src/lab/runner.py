"""LabRunner: Orchestrates executing solvers either offline or against the live server."""

from __future__ import annotations
import time
from typing import Any, Callable, Optional
from ..core.models import AgentKind, BoardConfig, ExtTraffic, TeamConfig, SimulationMatchResult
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
        *,
        practice_only: bool = False,
        progress: Callable[..., None] | None = None,
    ) -> dict[str, Any]:
        """Run a solver against the live Procon game server."""
        board = None
        if practice_only:
            client.ensure_authenticated()
        game_id = client.format_game_id(question_id)
        if practice_only:
            board = client.get_board(game_id, require_practice=True)
            if not board.is_practice or not board.day_steps:
                raise ValueError("Server không xác nhận đây là đề luyện tập có thể chạy.")

        def report(phase: str, **data: Any) -> None:
            if progress is not None:
                progress(phase, **data)

        def check_response(response: dict[str, Any], action: str) -> None:
            if practice_only and (not isinstance(response, dict) or response.get("ok") is False
                                  or response.get("valid") is False or response.get("error")):
                raise ValueError(f"Server từ chối {action}.")

        if reset_practice:
            report("reset")
            if verbose:
                print(f"[{solver.name}] Resetting practice game: {game_id}...")
            check_response(client.practice_reset(game_id), "đặt lại bài luyện tập")

        if verbose:
            print(f"[{solver.name}] Fetching board and team config...")
        if board is None:
            board = client.get_board(game_id)
        team_config = client.get_config(game_id)

        # 1. Select agent types
        report("selecting", board=board, team=team_config)
        agent_types = solver.select_agent_types(board, team_config.agents)
        if verbose:
            print(f"[{solver.name}] Selecting agent types: {agent_types}...")
        check_response(client.select_agent_types(game_id, agent_types), "chọn loại xe")
        report("types_selected", patrols=sum(kind == AgentKind.PATROL for kind in agent_types))

        total_days = len(board.day_steps)
        day_results = []
        total_response_time = 0.0

        for day_idx in range(total_days):
            # 2. Get day state
            report("reading_day", day=day_idx + 1)
            day_state = client.get_day(game_id)
            if practice_only and day_state.day != day_idx:
                raise ValueError(f"Server đang ở ngày {day_state.day + 1}, dự kiến ngày {day_idx + 1}. Kiểm tra bàn tập trước khi chạy lại.")
            if verbose:
                print(
                    f"[{solver.name}] Day {day_idx + 1}/{total_days} - "
                    f"Required steps: {board.day_steps[day_idx]}"
                )

            # 3. Solve day
            report("solving", day=day_idx + 1)
            t0 = time.perf_counter()
            actions = solver.solve_day(day_idx, day_state, board, team_config)
            elapsed = time.perf_counter() - t0
            total_response_time += elapsed

            # 4. Submit actions
            day_score = {}
            if practice_only:
                sim = HexudonSimulator.from_day_state(board, day_state)
                preview = sim.simulate_day(actions)
                if not preview.valid:
                    raise ValueError(f"Kế hoạch ngày {day_idx + 1} không hợp lệ: {preview.error_message}")
                day_score = {"types": len(preview.brands_collected_today), "servings": preview.servings_collected_today}
            report("submitting", day=day_idx + 1)
            submit_resp = client.submit_actions(game_id, day_state.day, actions, is_practice=board.is_practice)
            check_response(submit_resp, f"kế hoạch ngày {day_idx + 1}")
            if verbose:
                print(f"[{solver.name}] Submitted actions -> {submit_resp}")

            day_results.append({
                "day": day_idx + 1,
                "elapsed": elapsed,
                "response": submit_resp,
            })
            report("accepted", day=day_idx + 1, elapsed=elapsed, **day_score)

        # 5. Read final score
        report("reading_score")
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
