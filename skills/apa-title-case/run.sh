#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_ROOT="$(dirname "$SKILL_DIR")"
PYTHON="$SKILLS_ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "error: Python interpreter not found at $PYTHON" >&2
    echo "Setup: from the claude-skills repo root, run:" >&2
    echo "  python -m venv ~/.claude/skills/.venv" >&2
    exit 1
fi

APA_SCRIPTS="$SKILL_DIR/scripts"

if [[ -n "${PYTHONPATH:-}" ]]; then
    export PYTHONPATH="$APA_SCRIPTS:$PYTHONPATH"
else
    export PYTHONPATH="$APA_SCRIPTS"
fi

exec "$PYTHON" -m title_case "$@"
