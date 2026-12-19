# -*- coding: utf-8 -*-
"""Tool: save_user_fact
Speichert einen Fakt ueber den den Nutzer in user.md.
"""

SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_user_fact",
        "description": "Speichert einen Fakt über den den Nutzer in user.md.",
        "parameters": {
            "type": "object",
            "properties": {
                "fact": {"type": "string", "description": "Der Fakt."}
            },
            "required": ["fact"]
        }
    }
}

RUNNING_LABEL = "👤 Profil wird aktualisiert…"
DONE_LABEL = "👤 Profil aktualisiert"
CONDITIONAL = None


def execute(args, ctx):
    ctx["append_file"](ctx["user_path"], args.get("fact", ""))
    return "Profil aktualisiert."
