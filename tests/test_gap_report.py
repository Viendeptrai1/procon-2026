"""Four-tier generalization report (E023): every tier listed, red flags computed from the pre-registered rules."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.lab.compare import FLAG_WINRATE_GAP, format_gap, generalization_gap

ROOT = Path(__file__).resolve().parents[1]


def cmp_(w, l, t=0, strata=None, invalid=0, name="s"):
    return {"set": name, "wins": w, "losses": l, "ties": t, "p": 0.5, "cand_invalid": invalid, "strata": strata or {}}


def test_missing_tiers_are_listed_and_the_report_says_incomplete():
    g = generalization_gap({"dev": cmp_(30, 10)})
    assert [r["tier"] for r in g["rows"]] == ["dev", "practice", "holdout", "fresh"] and not g["complete"]
    assert "incomplete" in format_gap(g) and "not run" in format_gap(g)


def test_win_rate_gap_flag_uses_the_preregistered_threshold():
    assert FLAG_WINRATE_GAP == 0.15
    ok = generalization_gap({"dev": cmp_(30, 10), "holdout": cmp_(28, 12)})              # 0.75 vs 0.70
    assert ok["red_flags"] == []
    bad = generalization_gap({"dev": cmp_(30, 10), "holdout": cmp_(20, 20)})             # 0.75 vs 0.50
    assert any("win rate" in f for f in bad["red_flags"])


def test_sign_flip_in_a_layer_and_invalid_instances_are_flagged():
    dev = cmp_(30, 10, strata={"L2": (20, 5, 0), "L3": (10, 5, 0)})
    ho = cmp_(30, 10, strata={"L2": (20, 5, 0), "L3": (4, 9, 0)}, invalid=2)
    g = generalization_gap({"dev": dev, "holdout": ho})
    assert any("flips in L3" in f for f in g["red_flags"]) and any("invalid" in f for f in g["red_flags"])


def test_unknown_tier_is_refused():
    with pytest.raises(ValueError, match="unknown tiers"):
        generalization_gap({"dev": cmp_(1, 0), "validation": cmp_(1, 0)})


def test_cli_gap_on_the_saved_dev_results():
    d = ROOT / "experiments/E023_solver_protocol/results"
    r = subprocess.run([sys.executable, "scripts/run_lab.py", "gap", "--tier", "dev", str(d / "case_batch_v3_seed0__wait.json"), str(d / "case_batch_v3_seed0__greedy.json")],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "148/0/0" in r.stdout and "not run" in r.stdout and "incomplete" in r.stdout, r.stdout[-600:] + r.stderr[-300:]
