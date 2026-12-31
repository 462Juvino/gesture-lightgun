#!/bin/sh
# Mão na Mira no Linux/Batocera: instala num venv e cria atalho.
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cat > "$HOME/.local/share/applications/mao-na-mira.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Mão na Mira
Exec=$PWD/.venv/bin/python -m gesture_lightgun
Path=$PWD
Terminal=false
Categories=Game;
DESK
echo "Pronto! Atalho 'Mão na Mira' criado. Teste: .venv/bin/python -m gesture_lightgun --dry-run"
