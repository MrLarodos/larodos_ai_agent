# -*- coding: utf-8 -*-
"""Tool: search_internet
Durchsucht das Web nach aktuellen Informationen via suche_im_internet.py.
Nur verfuegbar, wenn use_web in der Anfrage gesetzt ist.
"""

import subprocess
import sys

SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_internet",
        "description": "Durchsucht das Web nach aktuellen Informationen, falls das interne Wissen nicht ausreicht.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Der Suchbegriff."}
            },
            "required": ["query"]
        }
    }
}

RUNNING_LABEL = "🌐 Websuche läuft…"
DONE_LABEL = "🌐 Websuche abgeschlossen"
CONDITIONAL = "web"


def execute(args, ctx):
    query = args.get("query", "")
    timeout = ctx.get("timeout", 60)
    try:
        import os as _os
        _script = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'suche_im_internet.py')
        res = subprocess.run([sys.executable, _script, query],
                             capture_output=True, text=True, timeout=timeout)
        feedback = res.stdout if res.stdout else res.stderr
        return feedback if feedback else "Keine Ergebnisse gefunden."
    except subprocess.TimeoutExpired:
        return f"FEHLER: Das Websuche-Skript hat das Zeitlimit von {timeout} Sekunden überschritten."
    except Exception as e:
        return f"FEHLER bei der Websuche: {str(e)}"


def status_detail(args):
    return f"🌐 Suche im Web: {args.get('query', '')}"
