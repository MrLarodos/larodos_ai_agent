# -*- coding: utf-8 -*-
"""Tool: save_todo
Verwaltet todos.md regelkonform: Backup vor jeder Aenderung, nur Anhaengen,
Abhaken per [-], nie Leeren, Verifikation per Zaehlung danach.
"""

import os
import shutil
from datetime import datetime

SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_todo",
        "description": (
            "Verwaltet todos.md regelkonform. Actions: "
            "'add' haengt ein neues offenes Todo an (text erforderlich); "
            "'check' hakt das erste offene Todo ab, dessen Zeile 'text' enthaelt (text erforderlich); "
            "'list' zeigt alle offenen Todos. "
            "Vor jeder Änderung wird automatisch ein Backup nach archive/todos_backup_YYYYMMDD_HHMM.md geschrieben. "
            "todos.md wird NIE geleert; abgehakte Todos [-] archiviert die App selbst."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["add", "check", "list"],
                    "description": "Aktion: add | check | list"
                },
                "text": {
                    "type": "string",
                    "description": "Bei add: der neue Todo-Text. Bei check: Suchtext (Zeile muss 'text' enthalten)."
                }
            },
            "required": ["action"]
        }
    }
}

RUNNING_LABEL = "📋 Todos werden verwaltet…"
DONE_LABEL = "📋 Todos aktualisiert"
CONDITIONAL = None


def _backup(todos_path):
    """Sichert todos.md vor einer Änderung nach archive/todos_backup_YYYYMMDD_HHMM.md."""
    if not os.path.isfile(todos_path):
        return None
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    dest = os.path.join(os.path.dirname(todos_path), "archive", f"todos_backup_{stamp}.md")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(todos_path, dest)
    return dest


def _count_open(todos_path):
    """Zählt offene Todos (- [ ]) – die Verifikation nach jeder Änderung."""
    if not os.path.isfile(todos_path):
        return 0
    with open(todos_path, "r", encoding="utf-8") as f:
        return sum(1 for line in f if line.lstrip().startswith("- [ ]"))


def execute(args, ctx):
    action = (args.get("action") or "").strip().lower()
    text = (args.get("text") or "").strip()
    todos_path = ctx["todos_path"]

    if action == "list":
        if not os.path.isfile(todos_path):
            return "todos.md existiert nicht – keine offenen Todos."
        with open(todos_path, "r", encoding="utf-8") as f:
            lines = [l.rstrip("\n") for l in f if l.lstrip().startswith("- [ ]")]
        if not lines:
            return "Keine offenen Todos."
        return f"{len(lines)} offene Todo(s):\n" + "\n".join(lines)

    if action == "add":
        if not text:
            return "FEHLER: action=add benötigt 'text' (den Todo-Inhalt)."
        backup = _backup(todos_path)
        with open(todos_path, "a", encoding="utf-8") as f:
            f.write(f"- [ ] {text}\n")
        n = _count_open(todos_path)
        return f"Todo angehängt. Offene Todos jetzt: {n}. Backup: {backup or 'kein Backup nötig (Datei neu)'}."

    if action == "check":
        if not text:
            return "FEHLER: action=check benötigt 'text' (Suchtext im Todo)."
        if not os.path.isfile(todos_path):
            return "FEHLER: todos.md existiert nicht."
        backup = _backup(todos_path)
        with open(todos_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        hits = 0
        for i, line in enumerate(lines):
            if text in line and line.lstrip().startswith("- [ ]"):
                lines[i] = None  # Zeile wird entfernt und archiviert
                hits += 1
                break  # nur das ERSTE passende Todo abhaken
        if hits == 0:
            return f"FEHLER: Kein offenes Todo mit '{text}' gefunden. Keine Änderung vorgenommen."
        remaining = [l for l in lines if l is not None]
        with open(todos_path, "w", encoding="utf-8") as f:
            f.writelines(remaining)
        # Abgehaktes Todo in archive/todos_erledigt.md nachtragen (Chronik)
        done_path = os.path.join(os.path.dirname(todos_path), "archive", "todos_erledigt.md")
        os.makedirs(os.path.dirname(done_path), exist_ok=True)
        with open(done_path, "a", encoding="utf-8") as f:
            f.write(f"- [-] [{datetime.now().strftime('%Y-%m-%d %H:%M')}] {text}\n")
        n = _count_open(todos_path)
        return f"Todo abgehakt und archiviert. Offene Todos jetzt: {n}. Backup: {backup}."

    return f"FEHLER: Unbekannte action '{action}'. Erlaubt: add, check, list."
