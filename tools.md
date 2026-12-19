## CLI-Skripte (Aufruf per run_command)
Framework-Tools (wie `save_todo`, `save_rule`, `save_memory`, `search_internet`, `read_file` etc.) stehen direkt als JSON-Tools bereit und brauchen keinen CLI-Aufruf.

- **`python3 tools/apply_code_changes.py "<pfad>" '<json-array>'`**
  Zeilengenaue Änderungen (insert/delete/replace). Bei komplexem JSON per quoted Heredoc in Datei schreiben und `"$(cat datei)"` übergeben.
- **`python3 tools/file_content_change.py <datei> <zeile> "<text>"`**
  Überschreibt eine einzelne Zeile komplett.
- **`python3 tools/check_js_errors.py "<html-pfad>"`**
  Prüft eine HTML-Datei im Headless-Browser auf JS-Konsolenfehler.
- **`python3 tools/see_image.py "<bild>" [--model <modell>] [frage]`**
  Visuelle Bildanalyse per Vision-Modell (nutzt aktives Modell oder Fallback `gemma4:12b`).
- **`python3 tools/view_image.py "<bild>" [--no-ocr]`** / **`--list "<ordner>"`**
  Bild-Metadaten (Format, Größe, EXIF) und OCR-Text (deu+eng).
- **`python3 tools/set_automode_on.py reload [sek]`** / **`<sek>`**
  Aktiviert Auto-Modus nach dem nächsten Frontend-Reload (`reload`) oder laufend per 30s-Poll (`<sek>`).
- **`python3 tools/set_reload_frontend.py <sek>`**
  Löst einen Frontend-Reload nach `<sek>` Sekunden aus.
- **`tools/restart_app.sh [delay_sek]`** (Default: 30)
  Startet `app.py` sauber neu, wartet auf Health-Check und setzt danach Automode (`reload`) + Frontend-Reload (10s). Log: `restart.log`.


Hinweis: `app.py` liest `tools.md` bei jedem Request frisch ein – Änderungen greifen sofort ohne Neustart.
