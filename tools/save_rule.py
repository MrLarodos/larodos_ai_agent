# -*- coding: utf-8 -*-
"""Tool: save_rule
Speichert zeitlose Betriebsregeln und dauerhafte System-Fakten in rules.md.
"""

SECTIONS = {
    "autobot": "## ⚡ KRITISCH: Autobot & Todos",
    "deploy": "## 🔄 Frontend-Deploy & Reload",
    "hygiene": "## 🧠 Regel- & Gedächtnis-Hygiene",
    "system": "## 🔧 System & Fakten",
}

SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_rule",
        "description": (
            "Speichert eine zeitlose Betriebsregel, Lehre oder einen dauerhaften System-Fakt in rules.md. "
            "rules.md wird immer in den System-Prompt geladen – daher streng kurz halten. "
            "KEINE Datumsangaben, KEINE Ereignisse und KEINE abgeschlossenen Projekte (dafür save_memory nutzen)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "rule": {
                    "type": "string",
                    "description": "Die zeitlose Regel oder der System-Fakt (kurz, präzise, ohne führenden Bindestrich)."
                },
                "section": {
                    "type": "string",
                    "enum": ["autobot", "deploy", "hygiene", "system"],
                    "description": "Passende Sektion in rules.md: 'autobot', 'deploy', 'hygiene' oder 'system'."
                }
            },
            "required": ["rule", "section"]
        }
    }
}

RUNNING_LABEL = "📜 Regel wird gespeichert…"
DONE_LABEL = "📜 Regel gespeichert"
CONDITIONAL = None


def execute(args, ctx):
    rule = (args.get("rule") or "").strip().lstrip("- ").strip()
    if not rule:
        return "FEHLER: Leere Regel wurde nicht gespeichert."

    rules_path = ctx.get("rules_path")
    if not rules_path:
        return "FEHLER: rules_path ist in app.py nicht konfiguriert."

    section_key = args.get("section", "system")
    header = SECTIONS.get(section_key, SECTIONS["system"])
    new_line = f"- {rule}\n"

    try:
        with open(rules_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        lines = []

    # Ende der Zielsektion finden (direkt vor der nächsten '## '-Überschrift)
    insert_idx = None
    in_section = False
    for i, line in enumerate(lines):
        if line.strip() == header:
            in_section = True
            insert_idx = i + 1
            continue
        if in_section:
            if line.startswith("## "):
                break
            if line.strip():
                insert_idx = i + 1

    if insert_idx is not None:
        lines.insert(insert_idx, new_line)
        with open(rules_path, "w", encoding="utf-8") as f:
            f.writelines(lines)
    else:
        ctx["append_file"](rules_path, rule)

    return f"Regel in rules.md ({header}) gespeichert."
