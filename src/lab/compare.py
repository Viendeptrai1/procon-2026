"""Paired comparison of two benchmark results under the official lexicographic ranking."""

from __future__ import annotations
import json
from collections import defaultdict
from math import comb
from typing import Any, Optional

from tabulate import tabulate

CRITERIA = ("distinct", "cumulative", "servings")


class PairMismatch(ValueError):
    """The champion or the candidate is not the same configuration in every tier of a generalization report (H4)."""


class IncompleteResult(ValueError):
    """A result is missing records (instances, traffic levels or seeds) or has duplicates: refusing to compare it, because a
    missing record can turn a loss into a win without anyone noticing (R-055)."""


def check_result(result: dict[str, Any], label: str = "result", require_seeds: Optional[list] = None, allow_partial: bool = False) -> None:
    """Every instance must carry exactly one record per declared seed, and nothing twice. A result of a filtered run (`-q`) is
    stamped `partial` by the runner and is refused unless the caller says it may be partial (it is then not evidence)."""
    if not allow_partial and (result.get("partial") or (result.get("batch") or {}).get("partial")):
        raise IncompleteResult(f"{label}: partial run (-q filter): not accepted as evidence")
    seeds = list(result.get("seeds") or [None])
    if require_seeds is not None and set(seeds) != set(require_seeds):
        raise IncompleteResult(f"{label}: seeds {seeds} differ from the required {list(require_seeds)}")
    if result.get("collapsed"):        # records were already checked before collapse_by merged the levels of a unit
        return
    seen: dict[str, list] = defaultdict(list)
    for r in result["records"]:
        seen[r["instance"]].append(r.get("seed"))
    for name, got in seen.items():
        if len(got) != len(set(got)):
            raise IncompleteResult(f"{label}: duplicate records for {name} (seeds {got})")
        if set(got) != set(seeds):
            raise IncompleteResult(f"{label}: {name} has seeds {sorted(map(str, got))}, expected {sorted(map(str, seeds))}")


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


def check_complete(result: dict[str, Any], reference: dict[str, Any], label: str = "result") -> None:
    """The result must cover EXACTLY the instances of the reference set (taken from the manifest) and carry its fingerprint.
    Two results that both lack the same cases are as wrong as one."""
    got = {r["instance"] for r in result["records"]}
    missing, extra = sorted(reference["names"] - got), sorted(got - reference["names"])
    if missing or extra:
        raise IncompleteResult(f"{label}: covers {len(got)} of {len(reference['names'])} instances of the set (missing {missing[:3]}, unexpected {extra[:3]})")
    if result.get("set_fingerprint") != reference["fingerprint"]:
        raise IncompleteResult(f"{label}: set fingerprint {result.get('set_fingerprint')} is not the set's {reference['fingerprint']}")


def check_same_pair(tiers: dict[str, tuple[dict[str, Any], dict[str, Any]]]) -> None:
    """H4: champion (and candidate) must be the same solver, parameters and seeds in every tier."""
    def ident(r):
        return (r.get("solver"), json.dumps(r.get("params") or {}, sort_keys=True), tuple(map(str, r.get("seeds") or [None])))
    for role, k in (("champion", 0), ("candidate", 1)):
        ids = {t: ident(pair[k]) for t, pair in tiers.items()}
        if len(set(ids.values())) > 1:
            raise PairMismatch(f"{role} differs between tiers: " + "; ".join(f"{t}={v}" for t, v in ids.items()))


def collapse_by(result: dict[str, Any], unit_of: dict[str, str], require_all: bool = True, allow_partial: bool = False) -> dict[str, Any]:
    """Re-label every record's instance with its unit (e.g. the case id), so that `compare` treats the traffic levels of one
    map as ONE paired unit (criteria averaged over its levels and seeds, valid only if all of them are valid). The levels of one
    map share their geometry; counting them as independent samples would overstate the evidence."""
    check_result(result, "result", allow_partial=allow_partial)
    present = {r["instance"] for r in result["records"]}
    missing = sorted(present - set(unit_of))
    if missing:
        raise ValueError(f"no unit for instances {missing[:3]}")
    members: dict[str, set[str]] = defaultdict(set)
    for name, unit in unit_of.items():
        members[unit].add(name)
    for unit in {unit_of[n] for n in present}:
        lacking = sorted(members[unit] - present)
        if lacking:                    # a unit is compared whole or not at all: its traffic levels are averaged together
            raise IncompleteResult(f"unit {unit} is incomplete: missing {lacking}")
    if require_all and present != set(unit_of):
        raise IncompleteResult(f"result covers {len(present)} of {len(unit_of)} instances of the set: a comparison needs all of them")
    return {**result, "collapsed": True, "records": [{**r, "instance": unit_of[r["instance"]]} for r in result["records"]]}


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
            groups: Optional[dict[str, str]] = None, require_seeds: Optional[list] = None, allow_partial: bool = False) -> dict[str, Any]:
    """Paired comparison on instances starting with `prefix` (one or several); `groups` maps instance -> stratum."""
    prefix = prefix or ""   # an empty tuple would match nothing
    if base["set_fingerprint"] != cand["set_fingerprint"]:
        raise ValueError(f"Different instance sets: {base['set_fingerprint']} vs {cand['set_fingerprint']}")
    check_result(base, "base", allow_partial=allow_partial)
    check_result(cand, "cand", require_seeds, allow_partial=allow_partial)
    A, B = _per_instance(base), _per_instance(cand)
    if set(A) != set(B):
        only_a, only_b = sorted(set(A) - set(B)), sorted(set(B) - set(A))
        raise IncompleteResult(f"base and cand cover different instances: only in base {only_a[:4]}, only in cand {only_b[:4]}")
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


# ---- generalization gap across the four tiers (E023 protocol, section 4) -------------------------------------------------
TIERS = ("dev", "practice", "holdout", "fresh")
FLAG_WINRATE_GAP = 0.15        # pre-registered in PROTOCOL.md: win rates of dev and another tier differ by more than this


def _rate(w: int, l: int) -> Optional[float]:
    return w / (w + l) if w + l else None


def generalization_gap(tiers: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """`tiers` maps a tier name (dev, practice, holdout, fresh) to a `compare` result (case level for batches, with `strata` = layer
    when available). Missing tiers are listed as not run. Red flags are reported, never used to accept or reject by themselves."""
    unknown = sorted(set(tiers) - set(TIERS))
    if unknown:
        raise ValueError(f"unknown tiers {unknown}; allowed {list(TIERS)}")
    rows, flags = [], []
    dev = tiers.get("dev")
    dev_rate = _rate(dev["wins"], dev["losses"]) if dev else None
    for name in TIERS:
        c = tiers.get(name)
        if c is None:
            rows.append({"tier": name, "run": False})
            continue
        rate = _rate(c["wins"], c["losses"])
        rows.append({"tier": name, "run": True, "git": c.get("git", "-"), "set": c["set"], "units": c["wins"] + c["losses"] + c["ties"], "wins": c["wins"], "losses": c["losses"],
                     "ties": c["ties"], "win_rate": rate, "p": c["p"], "cand_invalid": c["cand_invalid"]})
        if "+dirty" in str(c.get("git", "")):
            flags.append(f"{name}: results were produced on an uncommitted tree")
        if c["cand_invalid"]:
            flags.append(f"{name}: {c['cand_invalid']} invalid candidate instance(s)")
        if name != "dev" and dev is not None and rate is not None and dev_rate is not None and abs(dev_rate - rate) > FLAG_WINRATE_GAP:
            flags.append(f"{name}: win rate {rate:.2f} vs dev {dev_rate:.2f} (gap > {FLAG_WINRATE_GAP})")
        if name != "dev" and dev is not None:
            for layer, (w, l, _t) in (c.get("strata") or {}).items():
                dw, dl, _ = (dev.get("strata") or {}).get(layer, (0, 0, 0))
                if (w - l) * (dw - dl) < 0:
                    flags.append(f"{name}: sign of the difference flips in {layer} (dev {dw}W/{dl}L, {name} {w}W/{l}L)")
    return {"rows": rows, "red_flags": flags, "complete": all(r["run"] for r in rows)}


def format_gap(g: dict[str, Any], fmt: str = "github") -> str:
    table = tabulate([[r["tier"], "-", "-", "-", "-", "-", "not run"] if not r["run"] else
                      [r["tier"], r["units"], f"{r['wins']}/{r['losses']}/{r['ties']}", "-" if r["win_rate"] is None else f"{r['win_rate']:.2f}",
                       f"{r['p']:.4f}", r["cand_invalid"], r["set"]] for r in g["rows"]],
                     headers=["Tier", "Units", "W/L/T", "Win rate", "p", "Cand invalid", "Set"], tablefmt=fmt)
    flags = "\n".join(f"- RED FLAG: {f}" for f in g["red_flags"]) or "- no red flag"
    return table + "\n\n" + flags + ("" if g["complete"] else "\n- the report is incomplete: some tiers were not run")
