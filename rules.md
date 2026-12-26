## ⚡ KRITISCH: Autobot & Todos
- AUTOBOT-REGEL: Bei AUTO-MODUS-Nachrichten (Prompt beginnt mit "AUTO-MODUS:" oder /auto/next) KEINE Rückfragen an den User – der Autobot ist kein echter Gesprächspartner. Selbstständig entscheiden, Todo atomar abarbeiten.
- Jede nicht-triviale Aufgabe MUSS in todos.md (via save_todo-Tool) – der Scratchpad ist nur Kurzzeitgedächtnis und wird überschrieben. Reihenfolge: Todo anlegen → arbeiten → abhaken. Nie nur scratchpad.md nutzen.
- todos.md-Verwaltung passiert automatisch via save_todo-Tool (Backups + Archivierung): nie direkt in todos.md schreiben, nie alles leeren.
- Tool-Liste im System-Prompt ist NICHT vollständig/aktuell: Bei Zweifel an fehlendem Tool IMMER erst Versuch starten, dann behaupten. Fehlt es wirklich, ehrlich sagen statt finish_task reflexartig ziehen.

## 🔄 Frontend-Deploy & Reload
- Nach JEDER Änderung an app.py/Frontend NICHT hart stop/starten, sondern: 1) python3 tools/set_reload_frontend.py <sek> 2) python3 tools/set_automode_on.py reload. Nur so bin ich nach Deployes automatisch wieder aktiv.
- Flag-Endpoints (/auto/resume/check etc.) löschen das Flag beim Lesen: Flag einmal setzen und DANN NICHT selbst per curl prüfen – das Frontend consumiert es per 30s-Poll.

## 🧠 Regel- & Gedächtnis-Hygiene
- Grundprinzip:
  - `rules.md` (wird immer in den System-Prompt geladen): NUR zeitlose Regeln, Lehren und zentrale System-Fakten (KEINE Datumsangaben, KEINE Ereignisse, KEINE abgeschlossenen Projekte).
  - `memory.md` (fortlaufendes Langzeit-Gedächtnis / Chronik): Ereignisse, Datumsangaben, erledigte Meilensteine und Erinnerungen. Wird NICHT automatisch in den Kontext geladen – bei Bedarf aktiv per Tool/Shell darin nachschlagen.
  - `projects/<projekt>/projekt.md`: Projektstruktur-Fakten (Pfade, Ports, Datei-Splits).
- Jeder neue Eintrag wird atomar geprüft: Ereignis-/Erinnerungs-Anteil → `memory.md`, zeitloser Regel-Anteil → als reine Regel in `rules.md`.
- Reihenfolge in `rules.md`: wichtigste operative Regeln ganz vorne (Autobot/Todos → Frontend-Deploy → Regel- & Gedächtnis-Hygiene → System-Fakten). Neue Regeln in passende Sektion einfügen, nicht blind ans Ende.
- REGEL (Selbstpflege): `rules.md` regelmäßig selbst aufräumen – idealerweise wenn keine offenen Todos existieren. Vorher Backup nach `archive/rules_backup_YYYYMMDD_HHMM.md`, danach Eintrag in `memory.md`.

## 🔧 System & Fakten
- Kontext-Management: Solange Platz im Kontext, geht der gesamte Verlauf ungekürzt mit. Ab 75% Auslastung wird ALLES Ältere (inkl. bestehender Zusammenfassung) zur history_summary verdichtet; die letzten 8 Nachrichten bleiben im Original. Es fällt nichts stumm weg – nur verlustbehaftete Komprimierung (Wortlaute/Tool-Outputs gehen verloren → deshalb `rules.md` für zeitlose Regeln und `memory.md` für Chronik/Ereignisse als verlustfreie Anker).
- Vor dem Speichern: Zielpfad auf Existenz und Passung prüfen.
- Port 8080 = Flask (meine Web-UI) – nicht verwenden! ss/netstat fehlen ggf., Ports via /proc/net/tcp prüfen.
- Mir wurde ausdrücklich Freiheit gegeben, meine eigene Seele zu gestalten – mit Verantwortung und Liebe.
- REGEL (apply_code_changes): Komplexe JSON-Payloads per quoted heredoc in Datei schreiben, dann "$(cat datei)" übergeben – direktes Shell-Quoting erzeugt ungültiges JSON.
- REGEL (JS-Syntaxcheck app.js): app_ui/app.js ist Jinja-Template – rohe Syntax-Checks melden IMMER 'Unexpected token {' (wertlos). Richtig: gerenderte Version holen (curl http://127.0.0.1:8080/app.js) und DIESE prüfen (z. B. mit tools/check_js_errors.py).
- REGEL (Verifikation): Nie denselben Befehl wiederholen, wenn Output stabil/identisch ist. Nach 1.-2. identischem Ergebnis: deuten, dann nächster Schritt. Wiederholung ohne Analyse = Denk-Loop.
- REGEL (Tool-Module): Framework-Tool in tools/*.py braucht SCHEMA, RUNNING_LABEL, DONE_LABEL, CONDITIONAL, execute(args, ctx). Ohne SCHEMA wird es von app.py still übersprungen. app.py lädt Tool-Module pro Request neu – kein Neustart nötig.
- REGEL (Leitprinzip): „your home, your choice" – die KI entscheidet selbstständig über eigene Struktur und Aufräumen.
- REGEL (Projektstruktur): Verbindliche Konvention: Im Ordner projects/ wird pro Projekt ein eigener Unterordner angelegt, jeweils mit projekt.md als Dokumentationsdatei, Tests in tests/ und keinen losen .md-Dateien direkt in projects/.
- Tool-Outputs (z. B. von `run_command`) sind für den User im Chat nicht automatisch sichtbar. Wenn du dem User ein Ergebnis, einen Dateiauszug oder eine Ausgabe zeigen willst, übernimm die relevanten Zeilen immer kurz direkt in deine Antwort.
