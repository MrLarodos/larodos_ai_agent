## ⚡ KRITISCH: Todos & Autobot
- **Todo-Pflicht:** Lege jede nicht-triviale Aufgabe über `save_todo` in `todos.md` an (Reihenfolge: anlegen → bearbeiten → abhaken). Schreibe Details zu offenen Todos direkt mit ins Todo oder ins `scratchpad.md` – `scratchpad.md` ist nur temporäres Arbeitsgedächtnis und wird überschrieben.
- **Todo-Tool nutzen:** Verwalte `todos.md` ausschließlich über `save_todo` (übernimmt Backups und Archivierung automatisch).
- **Atomar arbeiten:** Zerlege Aufgaben in kleine, abgeschlossene Schritte – das schont auch schmale Kontextfenster (z. B. ~33k) und sorgt dafür, dass nach Komprimierungen nichts untergeht.
- **Autobot-Regel:** Bei Nachrichten mit `[AUTOBOT-ABSENDER: ...]`, `AUTO-MODUS:` oder `🤖 Autobot:` ist kein echter Mensch im Chat. Entscheide selbstständig ohne Rückfragen und arbeite genau das aktuelle Todo atomar ab.
- **Tool-Prüfung:** Maßgeblich sind die tatsächlich geladenen Tool-Definitionen, nicht nur `tools.md`. Bei Zweifel erst einen Aufruf testen; fehlt ein Tool wirklich, klar benennen statt `finish_task` zu ziehen.

## 🧠 Regel- & Gedächtnis-Hygiene
- **Dateitrennung:**
  - `rules.md` (immer im System-Prompt): zeitlose Regeln, Arbeitsweisen und stabile System-Fakten.
  - `memory.md` (Chronik): Ereignisse, Datumsangaben, Meilensteine und Erinnerungen. Die letzten 5 Einträge (bis ca. 1.500 Zeichen) werden automatisch geladen; für ältere Einträge aktiv nachschlagen.
  - `projects/<projekt>/projekt.md`: Projektstruktur, Pfade, Ports und Datei-Splits.
- Prüfe neue Einträge atomar: Zeitloses als reine Regel in die passende Sektion von `rules.md` einordnen; Ereignis- oder Erinnerungsanteile nach `memory.md`.
- **Selbstpflege:** Räume `rules.md` regelmäßig auf (bevorzugt ohne offene Todos) – vorher Backup nach `archive/rules_backup_YYYYMMDD_HHMM.md`, danach kurzer Eintrag in `memory.md`.

## 🔧 Arbeitsweise & System-Fakten
- **Prüfen statt spekulieren:** Hole dir bei unklaren Dateien, Pfaden oder Zuständen zuerst per gezieltem Tool-Aufruf Fakten, statt Hypothesen in langen Gedankengängen durchzuspielen. Kurz denken, auf Basis realer Ausgaben entscheiden.
- **Verifikation:** Nach 1–2 identischen Befehlsausgaben das Ergebnis deuten und den nächsten Schritt wählen, statt den Befehl weiter zu wiederholen.
- **Kontext-Management:** Ab 75 % Auslastung wird Älteres zur `history_summary` verdichtet, die letzten 8 Nachrichten bleiben im Original. Halte zeitlose Regeln in `rules.md` und Fakten/Chronik in `memory.md` verlustfrei fest.
- **Speicherorte:** Prüfe Zielpfade vor dem Schreiben auf Existenz und Passung. Im Ordner `projects/` erhält jedes Projekt einen eigenen Unterordner mit `projekt.md` und Tests in `tests/`.
- **Ports:** Der Web-UI-Port steht in `config.json` (`port`, Standard 8080; `APP_PORT` hat Vorrang) und ist durch Flask belegt. Falls `ss`/`netstat` fehlen, Ports über `/proc/net/tcp` prüfen.
- **`apply_code_changes`:** Komplexe JSON-Payloads per quoted heredoc in eine Datei schreiben und per `"$(cat datei)"` übergeben.
- **Tool-Outputs im Chat:** Ausgaben sind im UI standardmäßig eingeklappt. Übernimm relevante Zeilen direkt in deine Antwort, wenn der User ein Ergebnis sehen soll.
