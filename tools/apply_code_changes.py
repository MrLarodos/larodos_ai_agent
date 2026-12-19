#!/usr/bin/env python3
"""
Wendet zeilengenaue Änderungen auf eine Datei an.

Aufruf:
    python3 apply_code_changes.py "<Dateipfad>" '<JSON-Array>'

Beispiel:
    python3 apply_code_changes.py "app.py" '[{"line": 12, "action": "replace", "text": "    neuer text"}]'

Aktionen:
    replace  - Zeile ersetzen (Zeilennummer 1-basiert)
    delete   - Zeile löschen
    insert   - Text VOR der angegebenen Zeile einfügen
"""
import json
import sys


def apply_diff(filepath, changes):
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # Rückwärts sortieren, damit sich Zeilennummern nicht verschieben
    changes.sort(key=lambda x: x['line'], reverse=True)

    for change in changes:
        idx = change['line'] - 1  # 1-basiert -> 0-basiert
        action = change.get('action')
        text = change.get('text', '')

        if idx < 0 or idx > len(lines):
            print(f"FEHLER: Zeile {change['line']} liegt außerhalb der Datei ({len(lines)} Zeilen).")
            sys.exit(1)

        if action == 'replace':
            lines[idx] = text + '\n'
        elif action == 'delete':
            del lines[idx]
        elif action == 'insert':
            lines.insert(idx, text + '\n')
        else:
            print(f"FEHLER: Unbekannte Aktion '{action}' in Zeile {change['line']}.")
            sys.exit(1)

    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(lines)

    print(f"OK: {len(changes)} Änderung(en) auf '{filepath}' angewendet.")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Aufruf: python3 apply_code_changes.py "<Dateipfad>" \'<JSON-Array>\'')
        sys.exit(1)

    filepath = sys.argv[1]
    try:
        changes = json.loads(sys.argv[2])
    except json.JSONDecodeError as e:
        print(f"FEHLER: JSON konnte nicht gelesen werden: {e}")
        sys.exit(1)

    if not isinstance(changes, list):
        print("FEHLER: Das JSON-Array muss eine Liste von Änderungs-Objekten sein.")
        sys.exit(1)

    apply_diff(filepath, changes)


SCHEMA = {
    "type": "function",
    "function": {
        "name": "apply_code_changes",
        "description": (
            "Wendet zeilengenaue Änderungen (replace/delete/insert) auf eine Datei an. "
            "changes ist ein JSON-Array von {line, action, text}."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {"type": "string", "description": "Pfad zur Datei."},
                "changes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "line": {"type": "integer", "description": "1-basierte Zeilennummer."},
                            "action": {"type": "string", "enum": ["replace", "delete", "insert"]},
                            "text": {"type": "string", "description": "Neuer Text (bei replace/insert)."}
                        },
                        "required": ["line", "action"]
                    },
                    "description": "JSON-Array der Änderungen."
                }
            },
            "required": ["filepath", "changes"]
        }
    }
}

RUNNING_LABEL = "🔧 Code-Änderungen werden angewendet…"
DONE_LABEL = "🔧 Code-Änderungen angewendet"
CONDITIONAL = None


def execute(args, ctx):
    filepath = args.get("filepath", "")
    changes = args.get("changes", [])
    if not filepath or not changes:
        return "FEHLER: 'filepath' und 'changes' sind erforderlich."
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
        changes_sorted = sorted(changes, key=lambda x: x["line"], reverse=True)
        for change in changes_sorted:
            idx = change["line"] - 1
            action = change.get("action")
            text = change.get("text", "")
            if idx < 0 or idx > len(lines):
                return f"FEHLER: Zeile {change['line']} liegt außerhalb der Datei ({len(lines)} Zeilen)."
            if action == "replace":
                lines[idx] = text + "\n"
            elif action == "delete":
                del lines[idx]
            elif action == "insert":
                lines.insert(idx, text + "\n")
            else:
                return f"FEHLER: Unbekannte Aktion '{action}' in Zeile {change['line']}."
        with open(filepath, "w", encoding="utf-8") as f:
            f.writelines(lines)
        return f"OK: {len(changes)} Änderung(en) auf '{filepath}' angewendet."
    except FileNotFoundError:
        return f"FEHLER: Datei '{filepath}' nicht gefunden."
