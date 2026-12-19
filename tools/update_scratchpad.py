# -*- coding: utf-8 -*-
"""Tool: update_scratchpad
Speichert und ueberschreibt Pläne, Zwischenschritte oder ToDos im Arbeitsgedaechtnis.
"""

SCHEMA = {
    "type": "function",
    "function": {
        "name": "update_scratchpad",
        "description": "Speichert und überschreibt Pläne, Zwischenschritte oder ToDos im Arbeitsgedächtnis.",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Der komplette neue Inhalt für das Scratchpad. Enthält die aktuelle Planung."}
            },
            "required": ["content"]
        }
    }
}

RUNNING_LABEL = "📝 Scratchpad wird aktualisiert…"
DONE_LABEL = "📝 Scratchpad aktualisiert"
CONDITIONAL = None


def execute(args, ctx):
    ctx["write_file"](ctx["scratchpad_path"], args.get("content", ""))
    return "Scratchpad wurde erfolgreich aktualisiert."
