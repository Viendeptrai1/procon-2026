"""R-055: a comparison needs every traffic level and every seed on both sides; a missing record must be an error, not a result."""
import pytest

from src.lab.compare import IncompleteResult, check_result, collapse_by, compare

UNIT = {"A_q": "A", "A_h": "A", "B_q": "B", "B_h": "B"}


def res(rows, seeds=(None,)):
    recs = [{"instance": n, "seed": sd, "valid": True, "distinct": d, "cumulative": 0, "servings": 0, "runtime_max_day": .1}
            for n, d, sdl in rows for sd in (sdl if sdl is not None else seeds)]
    return {"set": "x", "set_fingerprint": "f", "solver": "s", "seeds": list(seeds), "records": recs}


BASE = res([("A_q", 5, None), ("A_h", 5, None), ("B_q", 5, None), ("B_h", 5, None)])


def test_codex_case_missing_heavy_turns_a_loss_into_a_win_silently_no_more():
    full = res([("A_q", 6, None), ("A_h", 3, None), ("B_q", 5, None), ("B_h", 5, None)])             # A: mean 4.5 < 5, a loss
    assert compare(collapse_by(BASE, UNIT), collapse_by(full, UNIT))["losses"] == 1
    missing = res([("A_q", 6, None), ("B_q", 5, None), ("B_h", 5, None)])                              # A_h lost on the way
    with pytest.raises(IncompleteResult, match="incomplete"):
        collapse_by(missing, UNIT)
    with pytest.raises(IncompleteResult, match="different instances"):
        compare(BASE, missing)                                                                         # also at instance level


def test_a_missing_seed_is_refused():
    cand = res([("A_q", 6, [0, 1, 2]), ("A_h", 6, [0, 1, 2]), ("B_q", 6, [0, 1]), ("B_h", 6, [0, 1, 2])], seeds=(0, 1, 2))
    with pytest.raises(IncompleteResult, match="seeds"):
        check_result(cand, "cand")


def test_duplicate_records_are_refused():
    dup = res([("A_q", 6, None), ("A_h", 6, None), ("B_q", 6, None), ("B_h", 6, None)])
    dup["records"].append(dict(dup["records"][0]))
    with pytest.raises(IncompleteResult, match="duplicate"):
        check_result(dup)


def test_required_seeds_are_enforced_on_the_candidate():
    cand = res([(n, 6, None) for n in UNIT], seeds=(0, 1, 2))
    compare(BASE, cand, require_seeds=[0, 1, 2])
    with pytest.raises(IncompleteResult, match="required"):
        compare(BASE, cand, require_seeds=[0, 1, 2, 3])


def test_both_sides_must_cover_the_same_instances_even_without_collapse():
    cand = res([("A_q", 6, None), ("A_h", 6, None)])
    with pytest.raises(IncompleteResult):
        compare(BASE, cand)
