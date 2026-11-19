"""Web viewer: the case batch is listed and simulated with its outside traffic, and never offered to the live server."""
import importlib.util
import json
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "experiments/E022_cases/results/batch_v3_seed0_manifest.json").exists(), reason="v3 batch not generated")


@pytest.fixture(scope="module")
def server():
    spec = importlib.util.spec_from_file_location("web_server_mod", ROOT / "scripts" / "web_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    srv = HTTPServer(("127.0.0.1", 0), mod.HexudonWebHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield mod, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_web_shows_the_v3_batch_by_default(server):
    mod, url = server
    assert mod.BATCH_NAME == "case_batch_v3_seed0"
    maps = json.load(urllib.request.urlopen(url + "/api/maps"))
    assert any(m["name"] == "CASE_K101_mid" for m in maps if m.get("source") == "case_batch")


def test_lists_all_400_with_layers(server):
    mod, url = server
    maps = json.load(urllib.request.urlopen(url + "/api/maps"))
    b = [m for m in maps if m.get("source") == "case_batch"]
    assert len(b) == 400 and {m["group"] for m in b} == {"L1", "L2", "L3", "L4"}
    assert len({m["name"] for m in b}) == 400


def test_map_detail_and_traffic_changes_the_match(server):
    mod, url = server
    d = json.load(urllib.request.urlopen(url + "/api/maps/CASE_K049_heavy"))
    assert d["case_batch"]["scenario"] == "heavy" and d["case_batch"]["case_id"] == "K049" and d["spots"]
    scores = {}
    for sc in ("quiet", "heavy"):
        code, r = _post(url + "/api/simulate", {"question_id": f"CASE_K049_{sc}", "solver": "wait"})
        assert code == 200 and r["case_batch"]["outside_traffic"] is True
        scores[sc] = r["valid"]
    assert all(scores.values())


def test_batch_map_is_never_sent_to_the_live_server(server):
    mod, url = server
    code, r = _post(url + "/api/submit-live", {"question_id": "CASE_K049_mid", "solver": "wait"})
    assert code == 400 and "Offline" in r["error"]


def test_live_route_refuses_batch_maps_even_when_no_batch_loaded(server, monkeypatch):
    """R-053: a missing or corrupt batch must not open the online branch. The online client is replaced by one that fails the test."""
    mod, url = server
    monkeypatch.setattr(mod.HexudonWebHandler, "batch", {})                     # as if the batch failed to load
    monkeypatch.setattr(mod, "ProconClient", lambda *a, **k: (_ for _ in ()).throw(AssertionError("online client created")))
    for qid in ("CASE_K049_mid", "CASE_K101_quiet", "CASE_K999_heavy", "CASE_anything"):
        code, r = _post(url + "/api/submit-live", {"question_id": qid, "solver": "wait"})
        assert code == 400 and "Offline" in r["error"], (qid, code, r)
    assert mod.is_batch_question("CASE_K049_mid") and not mod.is_batch_question("A01") and not mod.is_batch_question(None)


def test_live_route_refuses_when_batch_files_are_missing(server, monkeypatch):
    mod, url = server
    monkeypatch.setattr(mod.HexudonWebHandler, "batch", {})
    monkeypatch.setattr(mod, "BATCHES", {"x": Path("/nonexistent/manifest.json")})
    monkeypatch.setattr(mod, "ProconClient", lambda *a, **k: (_ for _ in ()).throw(AssertionError("online client created")))
    code, r = _post(url + "/api/submit-live", {"question_id": "CASE_K049_mid", "solver": "wait"})
    assert code == 400
