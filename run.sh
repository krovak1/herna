#!/usr/bin/env bash
# Spuštění Herny ze zdrojáků (použije systémové PyQt6, jinak venv)
cd "$(dirname "$(readlink -f "$0")")"
if python3 -c "import PyQt6.QtWidgets" 2>/dev/null; then
    exec python3 herna.py "$@"
fi
if [ ! -d .venv ]; then
    echo "PyQt6 nenalezeno – vytvářím .venv…"
    python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt || exit 1
fi
exec .venv/bin/python herna.py "$@"
