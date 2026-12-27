#!/bin/bash
# start.sh – Einstiegspunkt für neue Nutzer.
# Führt beim ersten Start ein kurzes Onboarding durch (Name, Username, Ollama-URL),
# startet danach ohne Rückfragen, sobald alle Einstellungen befüllt sind.

DIR="$(cd "$(dirname "$0")" && pwd)"

# --- Hilfsfunktion: prüft, ob eine .md-Datei befüllt ist ---
befüllt() {
    [ -s "$DIR/$1" ] && grep -qm1 '[^[:space:]]' "$DIR/$1"
}

# --- 0) Disclaimer + Zustimmung (nur beim ersten Start, dann in consent.md vermerkt) ---
if ! befüllt consent.md; then
    echo "============================================================"
    echo "  DISCLAIMER – bitte lesen und zustimmen"
    echo "============================================================"
    echo "1. Der Autor übernimmt KEINE Haftung für Schäden, die aus der Nutzung dieses Frameworks entstehen (Datenverlust, Systemveränderungen, Kosten etc.). Nutzung auf eigenes Risiko."
    echo ""
    echo "2. Diese KI kann eigenständig Shell-Befehle ausführen, Dateien"
    echo "   lesen/schreiben und Systemkonfiguration ändern (Auto-Modus)."
    echo "   Betreibe sie NUR, wenn Du weißt, was Du tust, und sichere"
    echo "   Deine Daten (Backups), bevor Du sie arbeiten lässt."
    echo ""
    read -rp "Hast Du das verstanden und stimmst zu? (ja/NEIN zum Abbruch) " CONSENT
    case "$CONSENT" in
        [jJ]*|JA*|Ja*|ja) echo "Zustimmung gespeichert in consent.md ($(date '+%Y-%m-%d %H:%M'))" > "$DIR/consent.md" ;;
        *) echo "Abgebrochen. Keine Zustimmung = kein Start."; exit 1 ;;
    esac
    echo ""
fi

PORT=8080

# --- 1) Name der KI ---
if ! befüllt name.md; then
    echo "Willkommen! Noch ist nichts eingerichtet – wir legen los."
    echo ""
    read -rp "Wie soll Dein KI-Avatar heißen? " KI_NAME
    while [ -z "${KI_NAME//[[:space:]]/}" ]; do
        read -rp "Wie soll Dein KI-Avatar heißen? " KI_NAME || exit 1
    done
    echo "$KI_NAME" > "$DIR/name.md"
    echo "✓ Gespeichert in name.md: $KI_NAME"
    echo ""
fi
KI_NAME="$(grep -m1 '[^[:space:]]' "$DIR/name.md")"

# --- 1b) Avatar-Geschlecht (männlich/weiblich) ---
if ! befüllt avatar_gender.md; then
    while true; do
        read -rp "Soll $KI_NAME ein männlicher oder weiblicher Avatar sein? (m/w) " AVATAR_GENDER_INPUT || exit 1
        case "$AVATAR_GENDER_INPUT" in
            [mM]) AVATAR_GENDER="male"; break ;;
            [wW]) AVATAR_GENDER="female"; break ;;
            *) echo "Bitte m oder w eingeben." ;;
        esac
    done
    echo "$AVATAR_GENDER" > "$DIR/avatar_gender.md"
    echo "✓ Gespeichert in avatar_gender.md: $AVATAR_GENDER"
    echo ""
fi

# --- 2) Name des Nutzers ---
if ! befüllt username.md; then
    read -rp "Wie soll $KI_NAME Dich nennen? " USER_NAME_INPUT
    while [ -z "${USER_NAME_INPUT//[[:space:]]/}" ]; do
        read -rp "Wie soll $KI_NAME Dich nennen? " USER_NAME_INPUT || exit 1
    done
    echo "$USER_NAME_INPUT" > "$DIR/username.md"
    echo "✓ Gespeichert in username.md: $USER_NAME_INPUT"
    echo ""
fi

# --- 3) Ollama-URL + Port (mit Live-Check) ---
if ! befüllt ollama_url.md; then
    while true; do
        read -rp "Host/URL Deines Ollama-Servers (z.B. localhost): " OLLAMA_HOST
        echo ""
        read -rp "Port Deines Ollama-Servers (Standard: 11434): " OLLAMA_PORT
        echo ""
        OLLAMA_PORT="${OLLAMA_PORT:-11434}"
        # Falls der Host schon ein http(s)-Präfix hat, nicht doppelt anhängen
        case "$OLLAMA_HOST" in
            http://*|https://*) URL="$OLLAMA_HOST:$OLLAMA_PORT" ;;
            *) URL="http://$OLLAMA_HOST:$OLLAMA_PORT" ;;
        esac
        echo "Prüfe, ob Ollama unter $URL läuft ..."
        if curl -sf --max-time 5 "$URL/api/tags" > /dev/null 2>&1; then
            echo "$URL" > "$DIR/ollama_url.md"
            echo "✓ Ollama erreichbar. Gespeichert in ollama_url.md: $URL"
            echo ""
            break
        else
            echo "✗ FEHLER: Ollama ist unter $URL nicht erreichbar. Bitte erneut versuchen."
            echo ""
        fi
    done
fi
OLLAMA_URL="$(grep -m1 '[^[:space:]]' "$DIR/ollama_url.md")"

# --- 4) Lokale virtuelle Umgebung (.venv) anlegen + Python-Module prüfen/installieren ---
VENV="$DIR/.venv"
PY="$VENV/bin/python"
if [ ! -x "$PY" ]; then
    echo "Erstelle lokale virtuelle Umgebung (.venv) ..."
    rm -rf "$VENV"
    python3 -m venv "$VENV" || {
        rm -rf "$VENV"
        echo "✗ FEHLER: .venv konnte nicht erstellt werden. Unter Debian/Ubuntu ggf. 'sudo apt install python3-venv' ausführen."
        exit 1
    }
fi
if ! "$PY" -c "import flask, requests, ddgs, PIL, pytesseract, playwright" >/dev/null 2>&1; then
    echo "Installiere Python-Abhängigkeiten in .venv (einmalig) ..."
    "$PY" -m pip install -r "$DIR/requirements.txt" || {
        echo "✗ FEHLER: pip-Installation fehlgeschlagen. Bitte '.venv/bin/python -m pip install -r requirements.txt' manuell ausführen."
        exit 1
    }
fi

# --- 5) Start ---
[ -f /.dockerenv ] && DEFAULT_HOST="0.0.0.0" || DEFAULT_HOST="127.0.0.1"
HOST="${APP_HOST:-$DEFAULT_HOST}"
export APP_HOST="$HOST" APP_PORT="$PORT"
echo ""
echo "=================================================="
echo "  Starte die App ..."
echo "  Web-UI:    http://$HOST:$PORT"
echo "  Ollama:    $OLLAMA_URL"
echo "=================================================="
cd "$DIR"
exec "$PY" app.py
