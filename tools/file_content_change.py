import sys

def main():
    if len(sys.argv) != 4:
        print("Aufruf: python3 file_line_replace.py <datei> <zeile> <neuer_text>")
        sys.exit(1)

    filename = sys.argv[1]
    
    try:
        line_num = int(sys.argv[2])
    except ValueError:
        print("Fehler: Die Zeilennummer muss eine Zahl sein.")
        sys.exit(1)
        
    new_text = sys.argv[3]

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Fehler: Die Datei '{filename}' wurde nicht gefunden.")
        sys.exit(1)

    target_idx = line_num - 1

    if 0 <= target_idx < len(lines):
        # Die komplette Zeile überschreiben (inkl. Zeilenumbruch)
        lines[target_idx] = new_text + "\n"
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        print(f"Erfolgreich: Zeile {line_num} komplett überschrieben.")
    else:
        print("Fehler: Zeilennummer existiert in der Datei nicht.")

if __name__ == "__main__":
    main()


SCHEMA = {
    "type": "function",
    "function": {
        "name": "file_content_change",
        "description": "Ueberschreibt eine komplette Zeile in einer Datei.",
        "parameters": {
            "type": "object",
            "properties": {
                "datei": {"type": "string", "description": "Pfad zur Datei."},
                "zeile": {"type": "integer", "description": "1-basierte Zeilennummer."},
                "neuer_text": {"type": "string", "description": "Kompletter neuer Zeileninhalt."}
            },
            "required": ["datei", "zeile", "neuer_text"]
        }
    }
}

RUNNING_LABEL = "📝 Zeile wird ersetzt…"
DONE_LABEL = "📝 Zeile ersetzt"
CONDITIONAL = None


def execute(args, ctx):
    datei = args.get("datei", "")
    zeile = args.get("zeile")
    neuer_text = args.get("neuer_text", "")
    if not datei or zeile is None:
        return "FEHLER: 'datei' und 'zeile' sind erforderlich."
    try:
        with open(datei, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        return f"FEHLER: Datei '{datei}' nicht gefunden."
    idx = int(zeile) - 1
    if 0 <= idx < len(lines):
        lines[idx] = neuer_text + "\n"
        with open(datei, "w", encoding="utf-8") as f:
            f.writelines(lines)
        return f"Erfolgreich: Zeile {zeile} in '{datei}' überschrieben."
    return f"FEHLER: Zeile {zeile} existiert nicht ({len(lines)} Zeilen in der Datei)."
