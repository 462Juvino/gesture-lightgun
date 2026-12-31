@echo off
rem Gera dist\MaoNaMira.exe — dois cliques, sem digitar nada.
cd /d %~dp0..
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller installer\mao-na-mira.spec --noconfirm
echo Pronto: dist\MaoNaMira.exe
pause
