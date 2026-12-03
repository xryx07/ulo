#!/bin/bash
# Ulo Helper launcher (Mac / Linux)
cd "$(dirname "$0")" || exit 1
echo "=== Ulo Helper ==="
if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 nahi mila. Pehle install karo: https://www.python.org/downloads/"
    exit 1
fi
[ -d .venv ] || { echo "Pehli baar setup: virtual environment ban raha hai..."; python3 -m venv .venv || exit 1; }
. .venv/bin/activate
echo "Zaroori packages check ho rahe hain (pehli baar 1-2 minute lagte hain)..."
pip install --quiet --disable-pip-version-check -r requirements.txt || exit 1
python ulo_helper.py
