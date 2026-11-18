#!/usr/bin/env bash
# Build the two Japanese solvers at pinned commits (benchmark only; the repos carry no licence).
# Needs: git, a C++20 compiler + make (Sendai), and cargo/rustc >= 1.75 (Akashi; installs rustup locally if missing).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
EXT="$HERE/ext"
mkdir -p "$EXT"

AKASHI_URL=https://github.com/Kyopronitac/procon37-public.git
AKASHI_SHA=0ed07b43573fdee16be01f0885f7bb43435a7b40
SENDAI_URL=https://github.com/nitsc-proclub/procon37_kyogi_public.git
SENDAI_SHA=387e5a5fbc510fa9f46d93c2a08ad32938494c50

fetch() {  # url sha dir
  if [ ! -d "$3/.git" ]; then git clone --quiet "$1" "$3"; fi
  git -C "$3" fetch --quiet origin "$2" 2>/dev/null || true
  git -C "$3" checkout --quiet "$2"
  echo "[setup] $(basename "$3") @ $(git -C "$3" rev-parse --short HEAD)"
}

fetch "$SENDAI_URL" "$SENDAI_SHA" "$EXT/sendai"
fetch "$AKASHI_URL" "$AKASHI_SHA" "$EXT/akashi"

echo "[setup] building Sendai (make -j$(nproc)) ..."
make -C "$EXT/sendai" -j"$(nproc)" > "$EXT/sendai.build.log" 2>&1 || { tail -30 "$EXT/sendai.build.log"; exit 1; }
ls "$EXT/sendai/bin"

if ! command -v cargo >/dev/null 2>&1; then
  if [ -x "$HOME/.cargo/bin/cargo" ]; then export PATH="$HOME/.cargo/bin:$PATH"; else
    echo "[setup] installing rustup (user-local) ..."
    curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal >/dev/null
    export PATH="$HOME/.cargo/bin:$PATH"
  fi
fi
echo "[setup] building Akashi (cargo build --release -p solver) ..."
WS="$(dirname "$(grep -l '^\[workspace\]' $(find "$EXT/akashi" -maxdepth 3 -name Cargo.toml -not -path '*/target/*') | head -1)")"
( cd "$WS" && cargo build --release -p solver ) > "$EXT/akashi.build.log" 2>&1 || { tail -30 "$EXT/akashi.build.log"; exit 1; }
echo "$WS/target/release/solver" > "$EXT/akashi_bin.txt"
ls -l "$WS/target/release/solver"
echo "[setup] done"
