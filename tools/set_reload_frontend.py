#!/usr/bin/env python3
"""
Laesst das Frontend (Web-UI) nach x Sekunden neu laden.

Aufruf:
    python3 set_reload_frontend.py <sekunden>

Beispiel:
    python3 set_reload_frontend.py 30

Der Frontend-Poll (alle 30s) erkennt das Flag und reloadet nach <sekunden>.
"""
import sys
import requests

URLS = ["http://127.0.0.1:8080"]

def main():
    if len(sys.argv) != 2:
        print("Aufruf: python3 set_reload_frontend.py <sekunden>")
        sys.exit(1)
    try:
        seconds = int(sys.argv[1])
    except ValueError:
        print(f"FEHLER: '{sys.argv[1]}' ist keine Zahl.")
        sys.exit(1)
    if seconds < 0:
        print("FEHLER: Sekunden muessen >= 0 sein.")
        sys.exit(1)
    for base in URLS:
        try:
            r = requests.post(f"{base}/reload/set", json={"seconds": seconds}, timeout=5)
            d = r.json()
            print(f"OK: Frontend reloadet in {d.get('reload')} Sekunden (via {base}).")
            return
        except Exception:
            continue
    print("FEHLER: App-Server nicht erreichbar (8080).")
    sys.exit(1)

if __name__ == "__main__":
    main()


SCHEMA = {
    "type": "function",
    "function": {
        "name": "set_reload_frontend",
        "description": "Laesst das Frontend (Web-UI) nach x Sekunden neu laden.",
        "parameters": {
            "type": "object",
            "properties": {
                "seconds": {"type": "integer", "description": "Verzoegerung in Sekunden (Standard 10)."}
            },
            "required": []
        }
    }
}

RUNNING_LABEL = "🔄 Frontend-Reload wird geplant…"
DONE_LABEL = "🔄 Frontend-Reload geplant"
CONDITIONAL = None


def execute(args, ctx):
    seconds = args.get("seconds", 10)
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return f"FEHLER: 'seconds' ist keine Zahl: {seconds}"
    if seconds < 0:
        return "FEHLER: Sekunden muessen >= 0 sein."
    for base in URLS:
        try:
            r = requests.post(f"{base}/reload/set", json={"seconds": seconds}, timeout=5)
            d = r.json()
            return f"OK: Frontend reloadet in {d.get('reload')} Sekunden (via {base})."
        except Exception:
            continue
    return "FEHLER: App-Server nicht erreichbar (8080)."
