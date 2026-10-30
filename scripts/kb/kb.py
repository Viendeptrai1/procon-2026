"""Search index over books, project rules (context/), official docs, evidence and experiment reports — SQLite FTS5, stdlib only.

python3 scripts/kb/kb.py search "simulated annealing" [--corpus books] [--limit 8]
python3 scripts/kb/kb.py read 123 [--context 1]
python3 scripts/kb/kb.py build            # runs automatically when any source is newer than the index

Markdown is chunked by heading (#, ##, ###); long sections are split by paragraph. PDF books are
converted to Markdown first with pdf_to_md.py. Search ignores Vietnamese diacritics.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KB_DIR = ROOT / ".kb"
DB = KB_DIR / "index.sqlite"
CORPORA = {
    "rules": [ROOT / "context"],
    "official": [ROOT / "docs/official"],
    "evidence": [ROOT / "docs/evidence"],
    "books": [ROOT / "docs/books"],
    "experiments": [ROOT / "experiments"],
}
MAX_CHARS = 3000


def _sources() -> list[tuple[str, Path]]:
    out = []
    for corpus, dirs in CORPORA.items():
        for d in dirs:
            out += [(corpus, p) for p in sorted(d.rglob("*.md")) if p.name != "README.md" or corpus == "rules"]
    return out


def _split_md(text: str) -> list[tuple[str, str]]:
    """[(heading path, body)] by heading levels 1–3; overlong sections are split by paragraph."""
    chunks, path, buf = [], ["", "", ""], []

    def flush():
        body = "\n".join(buf).strip()
        if body:
            heading = " > ".join(h for h in path if h)
            parts, cur = [], ""
            for para in re.split(r"\n\s*\n", body):
                if cur and len(cur) + len(para) > MAX_CHARS:
                    parts.append(cur)
                    cur = ""
                cur = f"{cur}\n\n{para}" if cur else para
            parts.append(cur)
            chunks.extend((heading, p) for p in parts if p.strip())
        buf.clear()

    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else re.match(r"^(#{1,3})\s+(.*)", line)
        if m:
            flush()
            level = len(m.group(1)) - 1
            path[level] = m.group(2).strip()
            for i in range(level + 1, 3):
                path[i] = ""
        else:
            buf.append(line)
    flush()
    return chunks


def build() -> int:
    KB_DIR.mkdir(exist_ok=True)
    tmp = DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.execute("CREATE VIRTUAL TABLE chunks USING fts5(corpus UNINDEXED, source UNINDEXED, heading, body, "
                "tokenize = 'unicode61 remove_diacritics 2')")
    n = 0
    for corpus, path in _sources():
        parts = _split_md(path.read_text(encoding="utf-8", errors="ignore"))
        rel = path.relative_to(ROOT).as_posix()
        con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?)", [(corpus, rel, h, b) for h, b in parts])
        n += len(parts)
    con.commit()
    con.close()
    tmp.replace(DB)
    return n


def _stale() -> bool:
    if not DB.exists():
        return True
    built = DB.stat().st_mtime
    return any(p.stat().st_mtime > built for _, p in _sources())


def _connect() -> sqlite3.Connection:
    if _stale():
        build()
    return sqlite3.connect(DB)


def _fts_query(q: str, op: str) -> str:
    terms = re.findall(r"\w+", q, flags=re.UNICODE)
    return f" {op} ".join(f'"{t}"' for t in terms)


def search(query: str, corpus: str | None = None, limit: int = 8) -> list[dict]:
    con = _connect()
    sql = ("SELECT rowid, corpus, source, heading, snippet(chunks, 3, '[', ']', ' … ', 24), bm25(chunks, 0, 0, 4.0, 1.0) "
           "FROM chunks WHERE chunks MATCH ?" + (" AND corpus = ?" if corpus else "") + " ORDER BY 6 LIMIT ?")
    rows = []
    for op in ("AND", "OR"):           # prefer chunks matching every term, fall back to any term
        q = _fts_query(query, op)
        if not q:
            return []
        rows = con.execute(sql, (q, corpus, limit) if corpus else (q, limit)).fetchall()
        if rows:
            break
    return [{"id": r[0], "corpus": r[1], "source": r[2], "heading": r[3], "snippet": r[4]} for r in rows]


def read(chunk_id: int, context: int = 0) -> str:
    con = _connect()
    src = con.execute("SELECT source FROM chunks WHERE rowid = ?", (chunk_id,)).fetchone()
    if not src:
        return f"No chunk with id={chunk_id}"
    rows = con.execute("SELECT rowid, source, heading, body FROM chunks WHERE source = ? AND rowid BETWEEN ? AND ? "
                       "ORDER BY rowid", (src[0], chunk_id - context, chunk_id + context)).fetchall()
    return "\n\n".join(f"### [{r[0]}] {r[1]} — {r[2]}\n\n{r[3]}" for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--corpus", choices=sorted(CORPORA))
    s.add_argument("--limit", type=int, default=8)
    r = sub.add_parser("read")
    r.add_argument("id", type=int)
    r.add_argument("--context", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "build":
        print(f"{build()} chunks → {DB.relative_to(ROOT)}")
    elif a.cmd == "search":
        for hit in search(a.query, a.corpus, a.limit):
            print(f"[{hit['id']}] ({hit['corpus']}) {hit['source']} — {hit['heading']}\n    {hit['snippet']}")
    else:
        print(read(a.id, a.context))


if __name__ == "__main__":
    main()
