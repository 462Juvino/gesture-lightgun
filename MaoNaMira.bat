@echo off
rem Mao na Mira - dois cliques: acha o Python, instala na primeira vez e roda.
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Mao na Mira

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY ( python --version >nul 2>&1 && set "PY=python" )
if not defined PY (
  for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-*-64") do set "PY=%%D\python.exe"
)
if not defined PY (
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do set "PY=%%D\python.exe"
)
if not defined PY (
  echo Python nao encontrado.
  echo Instale em https://www.python.org/downloads/ marcando "Add python.exe to PATH"
  echo e abra este arquivo de novo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Primeira vez: preparando o Mao na Mira, espera um pouco...
  %PY% -m venv .venv || goto :erro
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :erro
)

rem Primeira vez: cria o atalho "Mao na Mira" na area de trabalho
rem (icone proprio). Depois e so dois cliques no atalho, sem PowerShell.
if not exist ".atalho-criado" ".venv\Scripts\python.exe" -m gesture_lightgun.shortcut

rem Abre SEM janela preta de console (pythonw): so a interface bonita.
rem Com --console no atalho/comando, abre com console p/ diagnostico.
if "%~1"=="--console" (
  ".venv\Scripts\python.exe" -m gesture_lightgun %*
  if errorlevel 1 pause
  exit /b %errorlevel%
)
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" -m gesture_lightgun %*
) else (
  ".venv\Scripts\python.exe" -m gesture_lightgun %*
  if errorlevel 1 pause
)
exit /b 0

:erro
echo.
echo Algo falhou na instalacao. Confira a internet e abra de novo.
pause
exit /b 1
