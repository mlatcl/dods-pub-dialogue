#!/usr/bin/env bash
# Create/reuse .venv, install referia[llm], optionally serve this review root.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
SKIP_VENV=0
INSTALL_ONLY=0
REINSTALL=0
USE_LOCAL=0
LOCAL_REFERIA="${LOCAL_REFERIA:-$HOME/lawrennd/referia}"
REFERIA_SPEC='referia[llm] @ git+https://github.com/lawrennd/referia.git'

usage() {
  cat <<'EOF'
Install referia into .venv under this DODS study root, then serve it.

Usage:
  ./install_and_run.sh [options]

Options:
  --python PATH       Interpreter for the venv (default: python3 / $PYTHON)
  --host HOST         Bind address (default: 127.0.0.1 / $HOST)
  --port PORT         TCP port (default: 8000 / $PORT)
  --local             Editable install from $LOCAL_REFERIA (default: ~/lawrennd/referia)
  --referia SPEC      pip requirement for referia (overrides --local / default git)
  --reinstall         Recreate .venv from scratch
  --skip-venv         Reuse existing .venv without recreating
  --install-only      Install only; do not start the server
  -h, --help          Show this help

Environment:
  PYTHON, HOST, PORT, LOCAL_REFERIA

Examples:
  ./install_and_run.sh
  ./install_and_run.sh --local --install-only
  ./install_and_run.sh --port 8010
  source .venv/bin/activate && referia serve --root .
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python) PYTHON="${2:?}"; shift 2 ;;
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

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: interpreter not found: $PYTHON" >&2
  exit 1
fi

VER="$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
MAJOR="${VER%%.*}"
MINOR="${VER#*.}"
if [[ "$MAJOR" -lt 3 || ( "$MAJOR" -eq 3 && "$MINOR" -lt 11 ) ]]; then
  echo "error: Referia needs Python 3.11+ (found $VER)." >&2
  exit 1
fi
echo "Using $PYTHON ($VER)"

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

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip

if [[ "$USE_LOCAL" -eq 1 ]]; then
  if [[ ! -f "$LOCAL_REFERIA/pyproject.toml" ]]; then
    echo "error: local referia not found at $LOCAL_REFERIA" >&2
    echo "  Set LOCAL_REFERIA or pass --referia SPEC instead." >&2
    exit 1
  fi
  echo "Installing editable referia[llm] from $LOCAL_REFERIA"
  python -m pip install -e "${LOCAL_REFERIA}[llm]"
  # Prefer local lynguine when present: released wheels still yaml.safe_load
  # whole .md files (frontmatter+body → ComposerError). Editable lynguine
  # routes .md through referia's frontmatter split.
  LOCAL_LYNGUINE="${LOCAL_LYNGUINE:-$HOME/lawrennd/lynguine}"
  if [[ -f "$LOCAL_LYNGUINE/pyproject.toml" ]]; then
    echo "Installing editable lynguine from $LOCAL_LYNGUINE (--no-deps)"
    python -m pip install -e "$LOCAL_LYNGUINE" --no-deps
  fi
else
  echo "Installing $REFERIA_SPEC"
  python -m pip install "$REFERIA_SPEC"
fi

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
