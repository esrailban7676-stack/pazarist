@echo off
chcp 65001 >nul
title Pazarist testleri
set PYTHONUTF8=1
cd /d "%~dp0backend"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Python ortami bulunamadi. docs\KURULUM.md dosyasindaki 3. adimi uygula.
  pause
  exit /b 1
)
"%PY%" -m pytest -q
echo.
pause
