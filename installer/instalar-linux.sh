#!/bin/sh
# Mão na Mira no Linux/Batocera: instala num venv e cria o atalho
# "Mão na Mira" (ícone próprio) na área de trabalho + menu de apps.
# Depois é só clicar no atalho, sem terminal.
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m gesture_lightgun.shortcut
echo "Pronto! Atalho 'Mão na Mira' na área de trabalho. Teste: .venv/bin/python -m gesture_lightgun --dry-run"
