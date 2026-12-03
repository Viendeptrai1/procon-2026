#!/usr/bin/env python3
"""HEXUDON contest dashboard, served only on loopback."""

from __future__ import annotations

import argparse
import json
import mimetypes
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.lab.contest import Contest, failure


class Handler(BaseHTTPRequestHandler):
    server_version = "HEXUDON"

    def respond(self, code, data, mime="application/json"):
        body = (
            data
            if isinstance(data, bytes)
            else json.dumps(data, ensure_ascii=False).encode()
        )
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        port = self.server.server_address[1]
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        return self.headers.get("Origin", "http://" + host) == "http://" + host

    def do_GET(self):
        if not self.local():
            return self.respond(403, {"error": "Chỉ truy cập từ localhost."})
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        controller = self.server.controller
        try:
            if url.path == "/api/state":
                return self.respond(200, controller.state())
            if url.path == "/api/run":
                return self.respond(200, controller.detail(query.get("id", [""])[0]))
            if url.path == "/api/official-replay":
                archive = controller.official_replay(query.get("id", [""])[0])
                with archive.open("rb") as stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header(
                        "Content-Disposition",
                        'attachment; filename="hexudon-replay.json"',
                    )
                    self.send_header("Content-Length", str(archive.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(stream, self.wfile)
                return
            if url.path == "/api/replay":
                return self.respond(
                    200,
                    controller.history.replay(
                        query.get("id", [""])[0], int(query.get("day", ["-1"])[0])
                    ),
                )
            files = {
                "/": "index.html",
                "/index.html": "index.html",
                "/styles.css": "styles.css",
                "/app.js": "app.js",
            }
            if url.path not in files:
                return self.respond(404, {"error": "Không tìm thấy."})
            path = ROOT / "web" / "contest" / files[url.path]
            self.respond(
                200,
                path.read_bytes(),
                mimetypes.guess_type(path)[0] or "application/octet-stream",
            )
        except FileNotFoundError:
            self.respond(404, {"error": "Phiên chưa có dữ liệu."})
        except (ValueError, KeyError) as exc:
            self.respond(400, {"error": str(exc)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.respond(500, {"error": failure(exc)})

    def do_POST(self):
        if not self.local() or self.headers.get_content_type() != "application/json":
            return self.respond(
                403, {"error": "Yêu cầu phải đến từ ứng dụng localhost."}
            )
        c = self.server.controller
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError("Kích thước yêu cầu không hợp lệ.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Cần một object JSON.")
            result = {"ok": True}
            if self.path == "/api/connect":
                c.connect(data)
            elif self.path == "/api/disconnect":
                c.disconnect()
            elif self.path == "/api/refresh-matches":
                c.refresh_matches()
            elif self.path == "/api/refresh-questions":
                c.refresh_questions()
            elif self.path == "/api/check":
                result["engine"] = c.check()
            elif self.path == "/api/settings":
                c.configure(data)
            elif self.path == "/api/match":
                c.select(data["match_id"])
            elif self.path == "/api/auto":
                c.arm(data["match_id"])
            elif self.path == "/api/one":
                c.arm(data["match_id"], str(data["game_id"]))
            elif self.path == "/api/disarm":
                c.disarm(data["match_id"], str(data["game_id"]))
            elif self.path == "/api/stop":
                c.stop()
            elif self.path == "/api/demo":
                res = c.demo(
                    data.get("question"),
                    questions=data.get("questions"),
                    day_seconds=data.get("day_seconds", 10.0),
                    selection_seconds=data.get("selection_seconds", 6.0),
                    flaky=bool(data.get("flaky", False)),
                    stagger_seconds=data.get("stagger_seconds", 0.0),
                )
                if isinstance(res, list):
                    result["games"] = res
                else:
                    result["run"] = res
            elif self.path == "/api/clear-demos":
                c.clear_demos()
            else:
                return self.respond(404, {"error": "Không tìm thấy."})
            self.respond(200, result)
        except (ValueError, KeyError) as exc:
            self.respond(400, {"error": str(exc)})
        except Exception as exc:
            self.respond(502, {"error": failure(exc)})

    def log_message(self, fmt, *args):
        if args and len(args) > 1 and str(args[1]) not in ("200", "304", "404"):
            super().log_message(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.controller = Contest(ROOT)
    print(
        f"HEXUDON  http://127.0.0.1:{server.server_address[1]}  (Ctrl+C để thoát)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
