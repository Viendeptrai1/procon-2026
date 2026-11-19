"""Register the Japan-workflow solvers (`akashi`, `sendai`) in src/solvers/__init__.py. Idempotent:
running it twice changes nothing. Needed once per checkout whose __init__.py predates them."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "solvers" / "__init__.py"
s = p.read_text(encoding="utf-8")
if "<<<<<<<" in s or ">>>>>>>" in s:
    raise SystemExit(f"{p} has unresolved merge-conflict markers; resolve them first")
changed = False
if "from .jp_akashi import AkashiSolver" not in s:
    anchor = "from .base import BaseSolver\n"
    s = s.replace(anchor, anchor + "from .jp_akashi import AkashiSolver\nfrom .jp_sendai import SendaiSolver\n", 1)
    changed = True
if '"akashi": AkashiSolver' not in s:
    i = s.index("SOLVERS: dict")
    j = s.index("\n}", i)
    s = s[:j] + '\n    "akashi": AkashiSolver,\n    "sendai": SendaiSolver,' + s[j:]
    changed = True
if changed:
    p.write_text(s, encoding="utf-8")
print(("registered akashi, sendai in " if changed else "already registered in ") + str(p))
