#!/usr/bin/env bash
# Create/reuse .venv, install referia[llm] with lynguine and vongole from
# GitHub main (or local checkouts), optionally serve this review root.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

PYTHON_EXPLICIT=0
if [[ -n "${PYTHON:-}" ]]; then
  PYTHON_EXPLICIT=1
fi
PYTHON="${PYTHON:-python3}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
SKIP_VENV=0
INSTALL_ONLY=0
REINSTALL=0
USE_LOCAL=0
LOCAL_REFERIA="${LOCAL_REFERIA:-$HOME/lawrennd/referia}"
LOCAL_LYNGUINE="${LOCAL_LYNGUINE:-$HOME/lawrennd/lynguine}"
LOCAL_VONGOLE="${LOCAL_VONGOLE:-$HOME/lawrennd/vongole}"
REFERIA_SPEC='referia[llm] @ git+https://github.com/lawrennd/referia.git@main'
LYNGUINE_SPEC='lynguine[documents,parquet,gsheets,fake] @ git+https://github.com/lawrennd/lynguine.git@main'
VONGOLE_SPEC='vongole @ git+https://github.com/lawrennd/vongole.git@main'

usage() {
  cat <<'EOF'
Install referia, lynguine and vongole into .venv under this DODS study
root, then serve it.

The default install takes all three packages from GitHub main. pip does
not honour referia's uv.sources pins, so lynguine and vongole are named
explicitly. Each run fetches current main and reinstalls those three
packages. GitHub lynguine main needs Python 3.11, 3.12 or 3.13.

Usage:
  ./install_and_run.sh [options]

Options:
  --python PATH       Interpreter for the venv (default: python3 / $PYTHON)
  --host HOST         Bind address (default: 127.0.0.1 / $HOST)
  --port PORT         TCP port (default: 8000 / $PORT)
  --local             Editable install from sibling checkouts
                      (LOCAL_REFERIA, LOCAL_LYNGUINE, LOCAL_VONGOLE)
  --referia SPEC      pip requirement for referia (overrides --local / default git)
  --reinstall         Recreate .venv from scratch
  --skip-venv         Reuse existing .venv without recreating
  --install-only      Install only; do not start the server
  -h, --help          Show this help

Environment:
  PYTHON, HOST, PORT, LOCAL_REFERIA, LOCAL_LYNGUINE, LOCAL_VONGOLE

Examples:
  ./install_and_run.sh
  ./install_and_run.sh --install-only
  ./install_and_run.sh --local --install-only
  ./install_and_run.sh --port 8010
  source .venv/bin/activate && referia serve --root .
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python) PYTHON="${2:?}"; PYTHON_EXPLICIT=1; shift 2 ;;
    --host) HOST="${2:?}"; shift 2 ;;
    --port) PORT="${2:?}"; shift 2 ;;
    --local) USE_LOCAL=1; shift ;;
    --referia) REFERIA_SPEC="${2:?}"; USE_LOCAL=0; shift 2 ;;
    --reinstall) REINSTALL=1; shift ;;
    --skip-venv) SKIP_VENV=1; shift ;;
    --install-only) INSTALL_ONLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

python_mm() {
  "$1" -c 'import sys; print("%d.%d" % sys.version_info[:2])'
}

python_supported() {
  local ver major minor
  ver="$(python_mm "$1")"
  major="${ver%%.*}"
  minor="${ver#*.}"
  [[ "$major" -eq 3 && "$minor" -ge 11 && "$minor" -le 13 ]]
}

pick_python() {
  local candidate
  if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "error: interpreter not found: $PYTHON" >&2
    exit 1
  fi
  if python_supported "$PYTHON"; then
    return 0
  fi
  if [[ "$PYTHON_EXPLICIT" -eq 1 ]]; then
    echo "error: GitHub lynguine main needs Python 3.11, 3.12 or 3.13 (found $(python_mm "$PYTHON"))." >&2
    echo "  pandas 2, which that lynguine pins, has wheels for those versions." >&2
    exit 1
  fi
  for candidate in python3.13 python3.12 python3.11; do
    if command -v "$candidate" >/dev/null 2>&1 && python_supported "$candidate"; then
      echo "$PYTHON is $(python_mm "$PYTHON"); using $candidate"
      PYTHON="$candidate"
      return 0
    fi
  done
  echo "error: need Python 3.11, 3.12 or 3.13 (found $(python_mm "$PYTHON"))." >&2
  exit 1
}

pick_python
echo "Using $PYTHON ($(python_mm "$PYTHON"))"

if [[ "$REINSTALL" -eq 1 && -d .venv ]]; then
  echo "Removing existing .venv (--reinstall)"
  rm -rf .venv
fi

if [[ "$SKIP_VENV" -eq 0 ]]; then
  if [[ ! -d .venv ]]; then
    echo "Creating .venv"
    "$PYTHON" -m venv .venv
  else
    echo "Reusing existing .venv"
  fi
elif [[ ! -d .venv ]]; then
  echo "error: --skip-venv set but .venv is missing" >&2
  exit 1
fi

VENV_VER="$(.venv/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
VENV_MAJOR="${VENV_VER%%.*}"
VENV_MINOR="${VENV_VER#*.}"
if [[ "$VENV_MAJOR" -ne 3 || "$VENV_MINOR" -lt 11 || "$VENV_MINOR" -gt 13 ]]; then
  echo "error: .venv is Python $VENV_VER; GitHub lynguine main needs 3.11, 3.12 or 3.13." >&2
  echo "  Recreate it with: ./install_and_run.sh --reinstall --install-only" >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip

report_stack() {
  python - <<'PY'
import importlib.metadata as md
import json
import sys

def source(name):
    dist = md.distribution(name)
    raw = dist.read_text("direct_url.json")
    if not raw:
        return f"{name} {dist.version}  (index)"
    data = json.loads(raw)
    url = data.get("url", "")
    vcs = data.get("vcs_info") or {}
    commit = (vcs.get("commit_id") or "")[:7]
    requested = vcs.get("requested_revision") or ""
    editable = (data.get("dir_info") or {}).get("editable")
    if commit:
        rev = f"{requested}@{commit}" if requested else commit
        return f"{name} {dist.version}  {url}  {rev}"
    if editable:
        return f"{name} {dist.version}  editable {url}"
    return f"{name} {dist.version}  {url}"

for pkg in ("referia", "lynguine", "vongole"):
    print(source(pkg))

import lynguine.access.io as io
if not hasattr(io, "read_parquet_directory"):
    print("error: installed lynguine has no read_parquet_directory", file=sys.stderr)
    sys.exit(1)
PY
}

if [[ "$USE_LOCAL" -eq 1 ]]; then
  if [[ ! -f "$LOCAL_REFERIA/pyproject.toml" ]]; then
    echo "error: local referia not found at $LOCAL_REFERIA" >&2
    echo "  Set LOCAL_REFERIA or omit --local to install GitHub main." >&2
    exit 1
  fi
  if [[ ! -f "$LOCAL_LYNGUINE/pyproject.toml" ]]; then
    echo "error: local lynguine not found at $LOCAL_LYNGUINE" >&2
    echo "  Set LOCAL_LYNGUINE or omit --local to install GitHub main." >&2
    exit 1
  fi
  if [[ ! -f "$LOCAL_VONGOLE/pyproject.toml" ]]; then
    echo "error: local vongole not found at $LOCAL_VONGOLE" >&2
    echo "  Set LOCAL_VONGOLE or omit --local to install GitHub main." >&2
    exit 1
  fi
  echo "Installing editable referia[llm], lynguine and vongole from local checkouts"
  python -m pip install --upgrade \
    -e "${LOCAL_REFERIA}[llm]" \
    -e "${LOCAL_LYNGUINE}[documents,parquet,gsheets,fake]" \
    -e "$LOCAL_VONGOLE"
else
  echo "Installing GitHub main:"
  echo "  $REFERIA_SPEC"
  echo "  $LYNGUINE_SPEC"
  echo "  $VONGOLE_SPEC"
  # --upgrade resolves current main. Package version numbers stay put
  # (referia 0.2.0, lynguine 0.1.2, vongole 0.1.0a12), so a second pass
  # force-reinstalls the three packages from those commits.
  python -m pip install --upgrade \
    "$REFERIA_SPEC" \
    "$LYNGUINE_SPEC" \
    "$VONGOLE_SPEC"
  python -m pip install --upgrade --force-reinstall --no-deps \
    "$REFERIA_SPEC" \
    "$LYNGUINE_SPEC" \
    "$VONGOLE_SPEC"
fi

echo
echo "Installed stack:"
report_stack

echo
echo "Install complete."
echo "  Activate:  source \"$ROOT/.venv/bin/activate\""
echo "  Check:     referia check --root \"$ROOT\""
echo "  Serve:     referia serve --root \"$ROOT\" --host $HOST --port $PORT"

if [[ "$INSTALL_ONLY" -eq 1 ]]; then
  exit 0
fi

echo
echo "Starting referia server (Ctrl-C to stop)…"
exec referia serve --root "$ROOT" --host "$HOST" --port "$PORT"
