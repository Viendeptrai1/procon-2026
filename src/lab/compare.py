"""Paired comparison of two benchmark results under the official lexicographic ranking."""

from __future__ import annotations
from collections import defaultdict
from math import comb
from typing import Any

from tabulate import tabulate

CRITERIA = ("distinct", "cumulative", "servings")


def _per_instance(result: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Mean of each criterion across seeds; an instance counts as valid only if every seed was valid."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in result["records"]:
        groups[r["instance"]].append(r)
    out = {}
    for name, rs in groups.items():
        out[name] = {k: sum(r[k] for r in rs) / len(rs) for k in CRITERIA}
        out[name]["valid"] = all(r["valid"] for r in rs)
        out[name]["runtime_max_day"] = max(r["runtime_max_day"] for r in rs)
    return out


def lexi(a: dict[str, float], b: dict[str, float]) -> tuple[int, str]:
    """(+1 a better / -1 b better / 0 tie, deciding criterion). Invalid loses to valid."""
    if a["valid"] != b["valid"]:
        return (1 if a["valid"] else -1), "valid"
    for k in CRITERIA:
        if a[k] != b[k]:
            return (1 if a[k] > b[k] else -1), k
    return 0, "-"


def sign_test_p(wins: int, losses: int) -> float:
    """Two-sided exact sign test on non-tied pairs."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n * 2
    return min(1.0, p)


def compare(base: dict[str, Any], cand: dict[str, Any]) -> dict[str, Any]:
    if base["set_fingerprint"] != cand["set_fingerprint"]:
        raise ValueError(f"Different instance sets: {base['set_fingerprint']} vs {cand['set_fingerprint']}")
    A, B = _per_instance(base), _per_instance(cand)
    rows, wins, losses, ties, decided = [], 0, 0, 0, defaultdict(int)
    for name in sorted(A):
        if name not in B:
            continue
        s, by = lexi(B[name], A[name])
        wins += s > 0
        losses += s < 0
        ties += s == 0
        if s:
            decided[by] += 1
        rows.append([name, "WIN" if s > 0 else ("LOSS" if s < 0 else "tie"), by,
                     *(f"{A[name][k]:g} → {B[name][k]:g}" for k in CRITERIA),
                     f"{B[name]['runtime_max_day']:g}"])
    return {
        "base": base["solver"], "cand": cand["solver"], "set": base["set"],
        "wins": wins, "losses": losses, "ties": ties, "p": sign_test_p(wins, losses),
        "decided_by": dict(decided), "rows": rows,
        "cand_invalid": sum(1 for v in B.values() if not v["valid"]),
    }


def format_comparison(c: dict[str, Any], fmt: str = "github") -> str:
    head = (f"**{c['cand']} vs {c['base']}** on `{c['set']}`: {c['wins']} W / {c['losses']} L / {c['ties']} T, "
            f"sign test p = {c['p']:.4f}, decided by {c['decided_by'] or '-'}, candidate invalid instances = {c['cand_invalid']}")
    table = tabulate(c["rows"], headers=["Instance", "Result", "Decided by", "Distinct", "Cumulative", "Servings",
                                         "Cand max day (s)"], tablefmt=fmt)
    return head + "\n\n" + table
