"""Official scoring calculation for Procon 2026 HEXUDON."""

from __future__ import annotations
from .models import GameScore, SimulationDayResult


class HexudonScorer:
    """Calculates official Procon 2026 HEXUDON ranking criteria.

    Tie-breaker Priority:
      1. distinct_types: Number of distinct Udon types collected over the entire match (Higher is better).
      2. cumulative_daily_types: Sum of daily distinct Udon types (Higher is better).
      3. total_servings: Total number of Udon bowls collected (Higher is better).
      4. cumulative_response_time: Total computation/response time in seconds (Lower is better).
    """

    @staticmethod
    def calculate_match_score(
        day_results: list[SimulationDayResult],
        total_response_time: float = 0.0,
    ) -> GameScore:
        all_brands: set[int] = set()
        cumulative_daily = 0
        total_servings = 0

        for day_res in day_results:
            if not day_res.valid:
                continue
            all_brands.update(day_res.brands_collected_today)
            cumulative_daily += len(day_res.brands_collected_today)
            total_servings += day_res.servings_collected_today

        return GameScore(
            distinct_types=len(all_brands),
            cumulative_daily_types=cumulative_daily,
            total_servings=total_servings,
            cumulative_response_time=total_response_time,
        )

    @staticmethod
    def compare_scores(a: GameScore, b: GameScore) -> int:
        """Compares two scores. Returns 1 if a > b, -1 if a < b, 0 if equal."""
        if a.distinct_types != b.distinct_types:
            return 1 if a.distinct_types > b.distinct_types else -1
        if a.cumulative_daily_types != b.cumulative_daily_types:
            return 1 if a.cumulative_daily_types > b.cumulative_daily_types else -1
        if a.total_servings != b.total_servings:
            return 1 if a.total_servings > b.total_servings else -1
        if a.cumulative_response_time != b.cumulative_response_time:
            return 1 if a.cumulative_response_time < b.cumulative_response_time else -1
        return 0
