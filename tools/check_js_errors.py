import sys, os, pathlib
from playwright.sync_api import sync_playwright

def check_errors(filepath):
    abs_path = os.path.abspath(filepath)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
        page = browser.new_page()

        errors = []
        # Fängt console.error und console.warn ab
        page.on("console", lambda msg: errors.append(f"[Console {msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)
        # Fängt echte JavaScript-Abstürze ab
        page.on("pageerror", lambda exc: errors.append(f"[JS Error] {exc}"))

        try:
            page.goto(pathlib.Path(abs_path).as_uri())
            page.wait_for_load_state("networkidle", timeout=3000)
        except Exception as e:
            errors.append(f"[Ladefehler] {str(e)}")

        browser.close()

        if errors:
            return "\n".join(errors)
        return "Keine Fehler in der Browser-Konsole gefunden."

if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(check_errors(sys.argv[1]))
    else:
        print("Fehler: Bitte HTML-Dateipfad angeben.")


SCHEMA = {
    "type": "function",
    "function": {
        "name": "check_js_errors",
        "description": (
            "Laedt eine HTML-Datei in einem unsichtbaren (headless) Browser und gibt alle "
            "JavaScript-Fehler aus der Browser-Konsole zurueck. Nutze dies zum Debuggen "
            "von Webprojekten."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Der absolute Pfad zur HTML-Datei, die geprueft werden soll."
                }
            },
            "required": ["filepath"]
        }
    }
}

RUNNING_LABEL = "🔍 JS-Fehler werden geprueft…"
DONE_LABEL = "🔍 JS-Check abgeschlossen"
CONDITIONAL = None


def execute(args, ctx):
    """Framework-Tool-Wrapper: ruft check_errors() fuer den angegebenen Pfad auf."""
    filepath = args.get("filepath", "")
    if not filepath:
        return "FEHLER: Kein 'filepath' uebergeben."
    try:
        result = check_errors(filepath)
        return result if result else "Keine Fehler in der Browser-Konsole gefunden."
    except Exception as e:
        return f"FEHLER beim JS-Check: {e}"
