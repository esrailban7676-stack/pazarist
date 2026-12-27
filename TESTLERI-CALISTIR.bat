@echo off
chcp 65001 >nul
title Pazarist testleri
set PYTHONUTF8=1
cd /d "%~dp0backend"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto calistir

echo Ilk acilis: Python ortami hazirlaniyor. Birkac dakika surebilir, internet gerekir.
py -3.11 -m venv .venv >nul 2>nul
if not exist "%PY%" py -3.12 -m venv .venv >nul 2>nul
if not exist "%PY%" py -3.13 -m venv .venv >nul 2>nul
if not exist "%PY%" python -m venv .venv >nul 2>nul
if not exist "%PY%" goto python_yok
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto paket_yok

:calistir
"%PY%" -m pytest -q
echo.
pause
exit /b 0

:python_yok
echo Python bulunamadi. python.org adresinden Python 3.11, 3.12 ya da 3.13 kur, sonra yeniden dene.
pause
exit /b 1

:paket_yok
echo Paketler kurulamadi. Interneti kontrol et, backend\.venv klasorunu sil ve yeniden dene.
pause
exit /b 1
