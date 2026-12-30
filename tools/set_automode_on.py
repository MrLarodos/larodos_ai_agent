#!/usr/bin/env python3
"""
Aktiviert den Auto-Modus (Autobot) - zwei Modi:

    python3 set_automode_on.py reload [sekunden]
        -> mode "reload": Auto-Modus erst nach dem naechsten Frontend-Reload.
           Der Reload MUSS separat getriggert werden (z.B. set_reload_frontend.py).
           [sekunden] = optionales Delay nach dem Reload (Standard 0).

    python3 set_automode_on.py <sekunden>
        -> mode "in_session": Das Frontend konsumiert das Flag per 30s-Poll
           OHNE Reload und aktiviert den Auto-Modus nach <sekunden> Delay.
           0 = sofort beim naechsten Poll (max. ~30s Latenz).

Regel: reload-Flag wird NIE in einer laufenden Session konsumiert (nur onload);
       in_session-Flag wird per Poll konsumiert.

Empfohlene Reihenfolge nach einem app.py-Update:
    1) python3 set_automode_on.py reload
    2) python3 set_reload_frontend.py 10
"""
import sys
import requests

import json
import os


def _resolve_port():
    """Web-UI-Port: APP_PORT-Env > config.json["port"] > 8080."""
    env = os.environ.get("APP_PORT", "").strip()
    if env.isdigit():
        return int(env)
    try:
        cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")
        with open(cfg, "r", encoding="utf-8") as f:
            return int(json.load(f).get("port", 8080))
    except Exception:
        return 8080


PORT = _resolve_port()
URLS = [f"http://127.0.0.1:{PORT}"]

def main():
    if len(sys.argv) != 2:
        print("Aufruf: python3 set_automode_on.py <reload|sekunden>")
        sys.exit(1)
    arg = sys.argv[1].lower()
    if arg == "reload":
        mode = "reload"
        seconds = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    else:
        try:
            seconds = int(arg)
        except ValueError:
            print(f"FEHLER: '{sys.argv[1]}' ist weder 'reload' noch eine Zahl.")
            sys.exit(1)
        if seconds < 0:
            print("FEHLER: Sekunden muessen >= 0 sein.")
            sys.exit(1)
        mode = "in_session"
    for base in URLS:
        try:
            r = requests.post(f"{base}/auto/resume/set", json={"mode": mode, "seconds": seconds}, timeout=5)
            d = r.json()
            if d.get("automode_on"):
                print(f"OK: Auto-Modus wird nach dem Frontend-Reload aktiviert (Modus={d.get('mode')}, Delay={d.get('seconds')}s, via {base}).")
                return
            print("FEHLER: Unerwartete Server-Antwort.")
            sys.exit(1)
        except Exception:
            continue
    print(f"FEHLER: App-Server nicht erreichbar (Port {PORT}).")
    sys.exit(1)

if __name__ == "__main__":
    main()


SCHEMA = {
    "type": "function",
    "function": {
        "name": "set_automode_on",
        "description": (
            "Aktiviert den Auto-Modus (Autobot). mode='reload' = erst nach dem naechsten "
            "Frontend-Reload; mode='in_session' = Frontend konsumiert per 30s-Poll ohne Reload."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["reload", "in_session"], "description": "Aktivierungs-Modus."},
                "seconds": {"type": "integer", "description": "Delay in Sekunden (Standard 0)."}
            },
            "required": ["mode"]
        }
    }
}

RUNNING_LABEL = "🤖 Auto-Modus wird aktiviert…"
DONE_LABEL = "🤖 Auto-Modus aktiviert"
CONDITIONAL = None


def execute(args, ctx):
    mode = args.get("mode", "in_session")
    seconds = args.get("seconds", 0)
    if mode not in ("reload", "in_session"):
        return f"FEHLER: mode muss 'reload' oder 'in_session' sein, nicht '{mode}'."
    for base in URLS:
        try:
            r = requests.post(f"{base}/auto/resume/set", json={"mode": mode, "seconds": seconds}, timeout=5)
            d = r.json()
            if d.get("automode_on"):
                return f"OK: Auto-Modus wird aktiviert (Modus={d.get('mode')}, Delay={d.get('seconds')}s, via {base})."
            return "FEHLER: Unerwartete Server-Antwort."
        except Exception:
            continue
    return f"FEHLER: App-Server nicht erreichbar (Port {PORT})."
