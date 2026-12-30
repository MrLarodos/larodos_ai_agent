@echo off
REM start.bat - Einstiegspunkt für Windows-Nutzer.
REM Onboarding via onboarding.py (config.json, nur fehlende Felder), danach Start ohne Rückfragen.
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

REM --- 1) Onboarding (nur Python-Stdlib, System-Python, vor dem .venv-Setup) ---
python "%~dp0onboarding.py"
if errorlevel 1 (
    echo Onboarding abgebrochen oder fehlgeschlagen - Start wird beendet.
    pause
    exit /b 1
)

:start
REM --- Lokale virtuelle Umgebung (.venv) anlegen + Python-Module pruefen/installieren ---
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if not exist "!VENV_PY!" (
    echo Erstelle lokale virtuelle Umgebung ^(.venv^) ...
    python -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo ✗ FEHLER: .venv konnte nicht erstellt werden. Ist Python 3.10+ installiert und im PATH?
        if exist "%~dp0.venv" rmdir /s /q "%~dp0.venv"
        pause
        exit /b 1
    )
)
"!VENV_PY!" -c "import flask, requests, ddgs, PIL, pytesseract, playwright" >nul 2>&1
if errorlevel 1 (
    echo Installiere Python-Abhaengigkeiten in .venv ^(einmalig^) ...
    "!VENV_PY!" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo ✗ FEHLER: pip-Installation fehlgeschlagen. Bitte ".venv\Scripts\python.exe -m pip install -r requirements.txt" manuell ausfuehren.
        pause
        exit /b 1
    )
)
if not defined APP_HOST set APP_HOST=127.0.0.1
"!VENV_PY!" app.py
pause
