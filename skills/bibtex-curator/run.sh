#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_ROOT="$(dirname "$SKILL_DIR")"
PYTHON="$SKILLS_ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "error: Python interpreter not found at $PYTHON" >&2
    echo "Setup: from the claude-skills repo root, run:" >&2
    echo "  python -m venv ~/.claude/skills/.venv" >&2
    echo "  ~/.claude/skills/.venv/bin/pip install httpx pdfplumber" >&2
    exit 1
fi

APA_SCRIPTS="$SKILLS_ROOT/apa-title-case/scripts"
BIBTEX_SCRIPTS="$SKILL_DIR/scripts"

if [[ -n "${PYTHONPATH:-}" ]]; then
    export PYTHONPATH="$BIBTEX_SCRIPTS:$APA_SCRIPTS:$PYTHONPATH"
else
    export PYTHONPATH="$BIBTEX_SCRIPTS:$APA_SCRIPTS"
fi

exec "$PYTHON" -m bibtex_curator "$@"
