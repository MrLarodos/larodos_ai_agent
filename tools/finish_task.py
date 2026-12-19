# -*- coding: utf-8 -*-
"""Tool: finish_task
Schliesst den Vorgang ab: archiviert erledigte Todos und bereinigt
Scratchpad bzw. todos.md (nur wenn ALLE Todos abgehakt sind).
"""

SCHEMA = {
    "type": "function",
    "function": {
        "name": "finish_task",
        "description": "Schließt den Vorgang ab. Nutze dies, wenn alle Aufträge erledigt sind.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
}

RUNNING_LABEL = "✅ Auftrag wird abgeschlossen…"
DONE_LABEL = "✅ Auftrag abgeschlossen"
CONDITIONAL = None


def execute(args, ctx):
    ctx["archive_done_todos"]()
    ctx["write_file"](ctx["scratchpad_path"], "")
    import re
    todos = ctx["read_file"](ctx["todos_path"])
    if not any(re.match(r"\s*-\s*\[\s\]\s*", l) for l in todos.splitlines()):
        ctx["write_file"](ctx["todos_path"], "")
    return "Auftrag abgeschlossen, erledigte Todos archiviert & Arbeitsdateien bereinigt."
