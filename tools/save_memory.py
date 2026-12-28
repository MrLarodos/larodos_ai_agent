# -*- coding: utf-8 -*-
"""Tool: save_memory
Speichert Ereignisse, Meilensteine und Erinnerungen chronologisch in memory.md.
"""
import datetime

SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_memory",
        "description": (
            "Speichert ein Ereignis, einen abgeschlossenen Meilenstein oder eine Erinnerung "
            "mit Zeitstempel im passiven Langzeit-Gedächtnis (memory.md). "
            "NICHT für zeitlose Betriebsregeln verwenden (dafür ist rules.md / save_rule zuständig). "
            "Die letzten 5 Einträge werden automatisch in den System-Prompt geladen; ältere dienen als Chronik zum Nachschlagen."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "note": {
                    "type": "string",
                    "description": "Kurze, sachliche Beschreibung des Ereignisses oder der Erinnerung (ohne eigenes Datum, der Zeitstempel wird automatisch gesetzt)."
                }
            },
            "required": ["note"]
        }
    }
}

RUNNING_LABEL = "🧠 Erinnerung wird gespeichert…"
DONE_LABEL = "🧠 Erinnerung gespeichert"
CONDITIONAL = None


def execute(args, ctx):
    note = (args.get("note") or "").strip()
    if not note:
        return "FEHLER: Leere Erinnerung wurde nicht gespeichert."
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    ctx["append_file"](ctx["memory_path"], f"[{now}] {note}")
    return f"🧠 Erinnerung gespeichert: {note}"
