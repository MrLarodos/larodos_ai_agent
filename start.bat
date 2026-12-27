@echo off
REM start.bat - Einstiegspunkt für Windows-Nutzer.
REM Onboarding beim ersten Start (Name, Username, Ollama-URL), danach Start ohne Rückfragen.
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
set PORT=8080

REM --- 0) Disclaimer + Zustimmung (nur beim ersten Start) ---
set CONSENT_OK=
if exist "%~dp0consent.md" (
    findstr /r "[^ ]" "%~dp0consent.md" >nul 2>&1 && set CONSENT_OK=1
)
if not defined CONSENT_OK (
    echo ============================================================
    echo   DISCLAIMER – bitte lesen und zustimmen
    echo ============================================================
    echo 1. Der Autor übernimmt KEINE Haftung für Schäden, die aus der
    echo    Nutzung dieses Frameworks entstehen ^(Datenverlust, Systemveränderungen,
    echo    Kosten etc.^). Nutzung auf eigenes Risiko.
    echo.
    echo 2. Diese KI kann eigenständig Shell-Befehle ausführen, Dateien
    echo    lesen/schreiben und Systemkonfiguration ändern ^(Auto-Modus^).
    echo    Betreibe sie NUR, wenn Du weißt, was Du tust, und sichere
    echo    Deine Daten ^(Backups^), bevor Du sie arbeiten lässt.
    echo.
    set /p "CONSENT=Hast Du das verstanden und stimmst zu? (ja/NEIN zum Abbruch) "
    if /i "!CONSENT!"=="ja" set CONSENT_OK=1
    if /i "!CONSENT!"=="j" set CONSENT_OK=1
    if defined CONSENT_OK (
        > "%~dp0consent.md" echo Zustimmung %DATE% %TIME%
    ) else (
        echo Abgebrochen. Keine Zustimmung = kein Start.
        pause
        exit /b 1
    )
    echo.
)

REM --- 1) Name der KI ---
set KI_NAME=
if exist "%~dp0name.md" (
    for /f "usebackq delims=" %%L in ("%~dp0name.md") do if not defined KI_NAME set KI_NAME=%%L
)
if not defined KI_NAME (
    echo Willkommen! Noch ist nichts eingerichtet – wir legen los.
    echo.
) else (
    goto gender
)
:ask_name
set "KI_NAME="
set /p "KI_NAME=Wie soll Dein KI-Avatar heißen? "
if not defined KI_NAME (
    echo Bitte einen Namen eingeben.
    goto ask_name
)
> "%~dp0name.md" echo !KI_NAME!
echo ✓ Gespeichert in name.md: !KI_NAME!
echo.

:gender
set AVATAR_GENDER=
if exist "%~dp0avatar_gender.md" (
    for /f "usebackq delims=" %%L in ("%~dp0avatar_gender.md") do if not defined AVATAR_GENDER set AVATAR_GENDER=%%L
)
if defined AVATAR_GENDER goto username
:ask_gender
set "AVATAR_GENDER_INPUT="
set /p "AVATAR_GENDER_INPUT=Soll !KI_NAME! ein männlicher oder weiblicher Avatar sein? (m/w) "
if /i "!AVATAR_GENDER_INPUT!"=="m" (
    set "AVATAR_GENDER=male"
) else if /i "!AVATAR_GENDER_INPUT!"=="w" (
    set "AVATAR_GENDER=female"
) else (
    echo Bitte m oder w eingeben.
    goto ask_gender
)
> "%~dp0avatar_gender.md" echo !AVATAR_GENDER!
echo ✓ Gespeichert in avatar_gender.md: !AVATAR_GENDER!
echo.

:username
set USER_NAME_INPUT=
if exist "%~dp0username.md" (
    for /f "usebackq delims=" %%L in ("%~dp0username.md") do if not defined USER_NAME_INPUT set USER_NAME_INPUT=%%L
)
if defined USER_NAME_INPUT goto ollama
:ask_user
set "USER_NAME_INPUT="
set /p "USER_NAME_INPUT=Wie soll !KI_NAME! Dich nennen? "
if not defined USER_NAME_INPUT (
    echo Bitte einen Namen eingeben.
    goto ask_user
)
> "%~dp0username.md" echo !USER_NAME_INPUT!
echo ✓ Gespeichert in username.md: !USER_NAME_INPUT!
echo.

:ollama
set OLLAMA_URL=
if exist "%~dp0ollama_url.md" (
    for /f "usebackq delims=" %%L in ("%~dp0ollama_url.md") do if not defined OLLAMA_URL set OLLAMA_URL=%%L
)
if defined OLLAMA_URL goto start
:ask_url
set "OLLAMA_HOST="
set "OLLAMA_PORT="
set /p "OLLAMA_HOST=Host/URL Deines Ollama-Servers (z.B. localhost): "
echo.
set /p "OLLAMA_PORT=Port Deines Ollama-Servers (Standard: 11434): "
echo.
if not defined OLLAMA_PORT set OLLAMA_PORT=11434
echo !OLLAMA_HOST! | findstr /b /i "http://" >nul 2>&1 || echo !OLLAMA_HOST! | findstr /b /i "https://" >nul 2>&1 || set OLLAMA_HOST=http://!OLLAMA_HOST!
set OLLAMA_URL=!OLLAMA_HOST!:!OLLAMA_PORT!
echo Prüfe, ob Ollama unter !OLLAMA_URL! läuft ...
curl -sf --max-time 5 "!OLLAMA_URL!/api/tags" >nul 2>&1
if errorlevel 1 (
    echo ✗ FEHLER: Ollama ist unter !OLLAMA_URL! nicht erreichbar. Bitte erneut versuchen.
    echo.
    goto ask_url
)
> "%~dp0ollama_url.md" echo !OLLAMA_URL!
echo ✓ Ollama erreichbar. Gespeichert in ollama_url.md: !OLLAMA_URL!
echo.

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
set APP_PORT=%PORT%
echo.
echo ==================================================
echo   Starte die App ...
echo   Web-UI:    http://!APP_HOST!:%PORT%
echo   Ollama:    !OLLAMA_URL!
echo ==================================================
"!VENV_PY!" app.py
pause
