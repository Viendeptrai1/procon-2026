"""Paired comparison of two benchmark results under the official lexicographic ranking."""

from __future__ import annotations
from collections import defaultdict
from math import comb
from typing import Any, Optional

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


def compare(base: dict[str, Any], cand: dict[str, Any], prefix: str | tuple[str, ...] = "",
            groups: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """Paired comparison on instances starting with `prefix` (one or several); `groups` maps instance -> stratum."""
    prefix = prefix or ""   # an empty tuple would match nothing
    if base["set_fingerprint"] != cand["set_fingerprint"]:
        raise ValueError(f"Different instance sets: {base['set_fingerprint']} vs {cand['set_fingerprint']}")
    A, B = _per_instance(base), _per_instance(cand)
    rows, wins, losses, ties, decided = [], 0, 0, 0, defaultdict(int)
    strata: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    gains: dict[str, list[float]] = defaultdict(list)   # stratum -> relative servings change per instance
    for name in sorted(A):
        if name not in B or not name.startswith(prefix):
            continue
        s, by = lexi(B[name], A[name])
        if groups is not None:
            strata[groups.get(name, "-")][0 if s > 0 else (1 if s < 0 else 2)] += 1
            if A[name]["servings"] > 0:
                gains[groups.get(name, "-")].append(B[name]["servings"] / A[name]["servings"] - 1)
        wins += s > 0
        losses += s < 0
        ties += s == 0
        if s:
            decided[by] += 1
        rows.append([name, "WIN" if s > 0 else ("LOSS" if s < 0 else "tie"), by,
                     *(f"{A[name][k]:g} -> {B[name][k]:g}" for k in CRITERIA),
                     f"{B[name]['runtime_max_day']:g}"])
    return {
        "base": base.get("label", base["solver"]), "cand": cand.get("label", cand["solver"]), "set": base["set"] + ("/" + "+".join(f"{p}*" for p in ((prefix,) if isinstance(prefix, str) else prefix)) if prefix else ""),
        "strata": {k: tuple(v) for k, v in sorted(strata.items())},
        # Mean relative change in servings per stratum: the size of the effect, next to its sign.
        "strata_servings": {k: sum(v) / len(v) for k, v in sorted(gains.items()) if v},
        "wins": wins, "losses": losses, "ties": ties, "p": sign_test_p(wins, losses),
        "decided_by": dict(decided), "rows": rows,
        "cand_invalid": sum(1 for k, v in B.items() if not v["valid"] and k.startswith(prefix)),
    }


def format_comparison(c: dict[str, Any], fmt: str = "github") -> str:
    head = (f"**{c['cand']} vs {c['base']}** on `{c['set']}`: {c['wins']} W / {c['losses']} L / {c['ties']} T, "
            f"sign test p = {c['p']:.4f}, decided by {c['decided_by'] or '-'}, candidate invalid instances = {c['cand_invalid']}")
    table = tabulate(c["rows"], headers=["Instance", "Result", "Decided by", "Distinct", "Cumulative", "Servings",
                                         "Cand max day (s)"], tablefmt=fmt)
    if c.get("strata"):
        gain = c.get("strata_servings", {})
        st = tabulate([[k, w, l, t, f"{sign_test_p(w, l):.3f}", f"{gain[k]:+.1%}" if k in gain else "-"]
                       for k, (w, l, t) in c["strata"].items()],
                      headers=["Stratum", "W", "L", "T", "p", "Servings"], tablefmt=fmt)
        head += "\n\n" + st
    return head + "\n\n" + table
