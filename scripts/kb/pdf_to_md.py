"""Split a PDF book into one Markdown file per chapter using the PDF outline (bookmarks).

python3 scripts/kb/pdf_to_md.py docs/books/_pdf/<file>.pdf <slug> [--depth D] [--heading REGEX]
→ docs/books/<slug>/NN_Chapter_Title.md with `# Chapter N: Title`, sections `N.M` → `##`, `N.M.K` → `###`.
Chapters are outline entries titled "N Title", "Chapter N Title" or "Chapter N: Title". For books whose
outline does not number chapters, `--depth D` takes every entry at outline depth D (0 = outermost) as a
chapter, numbered in order. `--heading REGEX` turns every line that fully matches REGEX into a `##`
heading (e.g. KACTL's per-algorithm `Name.h` lines).
Requires pdftotext (brew install poppler) and pypdf.
"""

from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
CHAPTER = re.compile(r"^(?:Chapter\s+)?(\d+)[:.]?\s+(.+)")


def outline(reader: PdfReader, chapter_depth: int | None = None) -> list[dict]:
    """Every outline entry: start page (1-based), title, depth, and the numbered chapter containing it."""
    out = []

    def walk(items, depth, chapter):
        last = None
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1, last if last and last["is_chapter"] else chapter)
                continue
            try:
                page = reader.get_destination_page_number(it) + 1
            except Exception:
                continue
            title = re.sub(r"\s+", " ", it.title).strip()
            is_chapter = bool(CHAPTER.match(title)) if chapter_depth is None else depth == chapter_depth
            last = {"page": page, "title": title, "depth": depth, "chapter": chapter,
                    "is_chapter": chapter is None and is_chapter}
            out.append(last)
    walk(reader.outline, 0, None)
    return out


def page_text(pdf: Path, first: int, last: int) -> list[str]:
    raw = subprocess.run(["pdftotext", "-enc", "UTF-8", "-f", str(first), "-l", str(last), str(pdf), "-"],
                         check=True, capture_output=True, text=True).stdout
    return raw.split("\f")


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def clean(pages: list[str], number: int, sections: dict[str, int], heading_re: str | None = None) -> str:
    """sections: normalized sub-section title → heading level (2 or 3)."""
    lines_per_page = [p.splitlines() for p in pages]
    # Running headers/footers: short lines repeated at the top/bottom of many pages (digits ignored).
    edge = lambda l: re.sub(r"\d+", "#", l.strip())
    edges = Counter(edge(l) for ls in lines_per_page for l in ls[:2] + ls[-2:] if 0 < len(l.strip()) < 80)
    running = {t for t, c in edges.items() if c >= max(3, len(pages) // 4)}
    lines = [l.rstrip() for ls in lines_per_page for l in ls
             if edge(l) not in running and not re.fullmatch(r"\d{1,4}", l.strip())]
    out, i, seen = [], 0, set()
    while i < len(lines):
        t = lines[i].strip()
        # Section number alone on its line ("5.1" then "MOTIVATION"): join with the next text line.
        if re.fullmatch(rf"{number}\.\d+(\.\d+)?\.?", t):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and 0 < len(lines[j].strip()) < 90:
                t, i = f"{t} {lines[j].strip()}", j
        if heading_re and re.fullmatch(heading_re, t):
            out += ["", f"## {t}", ""]
            i += 1
            continue
        level = sections.get(_norm(t))
        numbered = re.match(rf"^{number}\.\d+(\.\d+)?\.?\s+[A-Z(][^.]{{0,90}}$", t)   # "3.2 Title" or "3.2. Title"
        if level or numbered:
            if _norm(t) not in seen:               # later repeats are running page titles
                seen.add(_norm(t))
                depth = level or (3 if numbered.group(1) else 2)
                out += ["", f"{'#' * depth} {t}", ""]
        elif t.startswith("#"):
            out.append(lines[i].replace("#", "\\#", 1))   # code comment, not a heading
        else:
            out.append(lines[i])
        i += 1
    text = "\n".join(out)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # rejoin hyphenated words
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def ascii_slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def convert(pdf: Path, slug: str, chapter_depth: int | None = None, heading_re: str | None = None) -> list[Path]:
    reader = PdfReader(pdf)
    entries = outline(reader, chapter_depth)
    boundaries = sorted({e["page"] for e in entries if e["chapter"] is None})
    out_dir = ROOT / "docs/books" / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for n, e in enumerate((e for e in entries if e["is_chapter"]), 1):
        if chapter_depth is None:
            m = CHAPTER.match(e["title"])
            number, name = int(m.group(1)), m.group(2).strip()
        else:
            number, name = n, e["title"]
        start = e["page"]
        end = next((p for p in boundaries if p > start), len(reader.pages) + 1) - 1
        kids = [k for k in entries if k["chapter"] is e]
        base = min((k["depth"] for k in kids), default=0)
        sections = {_norm(k["title"]): min(2 + k["depth"] - base, 3) for k in kids}
        body = clean(page_text(pdf, start, end), number, sections, heading_re)
        path = out_dir / f"{number:02d}_{ascii_slug(name)}.md"
        title = f"Chapter {number}: {name}" if chapter_depth is None else name
        parent = next((p["title"] for p in reversed(entries[:entries.index(e)]) if p["depth"] < e["depth"]), None)
        where = f"{parent} · " if parent else ""
        path.write_text(f"# {title}\n\n_{where}PDF pages {start}–{end}._\n\n{body}", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    pdf, slug = Path(sys.argv[1]), sys.argv[2]
    depth = int(sys.argv[sys.argv.index("--depth") + 1]) if "--depth" in sys.argv else None
    heading = sys.argv[sys.argv.index("--heading") + 1] if "--heading" in sys.argv else None
    for p in convert(pdf, slug, depth, heading):
        print(p.relative_to(ROOT), p.stat().st_size)
