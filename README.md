# 🤖 Larodos AI Agent

Ein leichtgewichtiges, selbst erweiterbares KI-Assistenten-Framework mit Web-UI, Werkzeugen (Tools), Gedächtnis-Dateien und Anbindung an ein lokales **Ollama**-Modell.

## 💡 Philosophie

**Larodos AI Agent** ist ganz bewusst als **minimaler, simpler und lokaler Desktop-Assistent für Ollama** im Browser konzipiert – kein überladenes Framework und kein klassischer Server-Daemon. Statt komplexer Datenbanken, Benutzerverwaltung oder schwerer Abhängigkeiten setzt das Projekt auf überschaubaren Code, Klartext-Markdown-Dateien und eine direkte lokale Ausführung auf dem eigenen Rechner (oder in einem lokalen Container), sodass die KI dort bei aktivierten Werkzeugen eigenständig arbeiten kann.

Wo der Ollama-Server selbst läuft, spielt dabei keine Rolle: auf demselben Rechner, auf einem anderen Gerät im Heimnetz oder auf einem entfernten Server im Internet. Der Einfachheit halber ist das Framework aktuell bewusst nur auf Ollama ausgelegt. Da die Modell-Anbindung sauber in `ai_call.py` gekapselt ist, lässt sie sich als Open-Source-Projekt bei Bedarf aber jederzeit auf eigene Backends oder APIs anpassen.

> ## ⚠️ Disclaimer & Haftungsausschluss
>
> **Dieses Projekt wird ohne jegliche Garantie bereitgestellt. Der Autor übernimmt KEINE Haftung für Schäden, die aus der Nutzung dieses Frameworks entstehen** (Datenverlust, Systemveränderungen, Kosten etc.) – Nutzung auf eigenes Risiko.
>
> **Wichtig:** Diese KI kann eigenständig Shell-Befehle ausführen, Dateien lesen/schreiben und Systemkonfiguration ändern (Auto-Modus). Eine KI kann sich potenziell verselbstständigen und unerwartete Aktionen ausführen. **Betreibe sie nur, wenn du weißt, was du tust** – sichere deine Daten (Backups), bevor du sie arbeiten lässt, und behalte den Zugriff auf ihr Handeln im Blick. Beim ersten Start aller Startskripte wirst du daher um ausdrückliche Zustimmung gebeten (wird in `config.json` vermerkt).
>
> **🛡️ Empfehlung: Betreibe den Agenten isoliert** – am besten in einem **Docker-Container oder in einer virtuellen Maschine (VM)**, **nicht als root/Administrator** und ohne Zugriff auf sensible Verzeichnisse, Zugangsdaten oder produktive Systeme. Aktiviere Shell-Zugriff (`cmd_enabled`) nur dort, wo ein Fehlverhalten der KI keinen Schaden anrichten kann.

## ✨ Features

- **Web-UI** (Flask, konfigurierbarer Port – Standard 8080, parallele Instanzen möglich) zum Chatten mit Deiner eigenen KI-Persönlichkeit
- **Onboarding beim ersten Start**: Name der KI, Dein Name, Ollama-URL, Web-UI-Port – danach startet die App direkt
- **Werkzeug-System**: Jedes Python-Modul in `tools/` mit `SCHEMA` + `execute()` wird automatisch geladen – keine Neustarts nötig
- **Gedächtnis als Markdown-Dateien**: `rules.md` (zeitlose Regeln), `memory.md` (Chronik), `user.md` (Fakten über Dich), `scratchpad.md` (Arbeitsgedächtnis)
- **Todos-Verwaltung** mit automatischen Backups und Archivierung
- **Auto-Modus**: Die KI arbeitet Aufgaben selbstständig im Hintergrund ab
- **Plattformunabhängig**: Linux, macOS und Windows werden mit eigenen Startskripten unterstützt

## 📋 Voraussetzungen

| Plattform | Was Du brauchst |
|-----------|-----------------|
| Alle | **Python 3.10+** (mit `pip`), **Ollama** mit einem Chat-Modell – empfohlen: `ollama pull qwen4:latest` |
| Linux | `bash` (vorhanden), optional `curl` |
| macOS | `bash` (vorhanden), `ipconfig` (vorhanden) |
| Windows | PowerShell/cmd (vorhanden) |

Die Python-Abhängigkeiten aus `requirements.txt` (flask, requests, ddgs, playwright, Pillow, pytesseract) werden beim ersten Start **automatisch in einer lokalen `.venv`** im Projektordner installiert – in allen Startskripten. Die App läuft ausschließlich über diese `.venv` (vermeidet auch den Fehler `externally-managed-environment` / PEP 668 unter Linux/macOS).

### Optionale Systemabhängigkeiten

| Abhängigkeit | Wofür | Installation |
|--------------|-------|--------------|
| Playwright-Browser | `tools/check_js_errors.py` (Headless-Browser-Check) | `.venv/bin/python -m playwright install chromium` (Windows: `.venv\Scripts\python.exe -m playwright install chromium`) |
| `tesseract-ocr` | OCR in `tools/view_image.py` / `tools/ask_doc.py` | Linux: `sudo apt install tesseract-ocr tesseract-ocr-deu`, macOS: `brew install tesseract tesseract-lang`, Windows: Installer von UB Mannheim |
| `pdftotext` / `pdftoppm` (`poppler-utils`) | PDFs in `tools/ask_doc.py` | Linux: `sudo apt install poppler-utils`, macOS: `brew install poppler`, Windows: Poppler-Build und `bin/` in den `PATH` |

> 💡 Ohne diese Programme läuft die App trotzdem – nur die jeweiligen Tools sind eingeschränkt.

> ℹ️ `tools/restart_app.sh` ist nur für **Linux/macOS** gedacht (Bash, `pgrep`, `curl`).

## 🚀 Start

| Datei | Plattform | Start |
|-------|-----------|-------|
| `start.sh` | Linux & macOS | `./start.sh` oder `bash start.sh` |
| `start.command` | macOS | Doppelklick im Finder |
| `start.bat` | Windows | Doppelklick |

Beim **allerersten Start** führt das Skript ein kurzes Onboarding durch:

1. **Name der KI** – wie soll Dein Avatar heißen?
2. **Avatar-Geschlecht** – männlich oder weiblich (`m`/`w`)
3. **Dein Name** – wie soll die KI Dich ansprechen?
4. **Ollama-URL** – wird live geprüft (Default: `http://localhost:11434`)
5. **Web-UI-Port** – Vorschlag ist der nächste freie Port ab 8080 (so laufen mehrere Instanzen parallel)

> 💡 **Empfohlenes Modell: `qwen4:latest`** – es hat sich in unseren Tests als das leistungsstärkste für dieses Framework erwiesen (beste Ergebnisse bei Tool-Calling, Logik und Deutsch). Es ist auch der Default in `ai_call.py`. Herunterladen mit: `ollama pull qwen4:latest`

Alle Antworten landen in der zentralen `config.json` (`onboarding.py`, nur Python-Stdlib). Alte Einzeldateien (`name.md`, `username.md`, ...) werden beim nächsten Start automatisch migriert. Ab dem zweiten Start entfällt das Onboarding – die App startet direkt.

Danach im Browser öffnen: **`http://127.0.0.1:<port>`** (Standard: 8080, siehe `port` in `config.json`)

## 🔄 Updates

```bash
python3 update.py          # Linux/macOS auch: ./update.py – Windows: python update.py
python3 update.py --force  # Update erzwingen
```

- **Whitelist-Update:** Aktualisiert nur Kern-Dateien und `app_ui/*` (ein eigenes `app_ui/wallpaper.jpeg` bleibt geschützt).
- **Automatisches Backup** vor dem Überschreiben in `archive/update_backup_<zeitstempel>/`.
- **Persönliche Dateien** (`*.md`, `config.json`, `tools/`, `avatar/`, `projects/`) bleiben unangetastet.
- **Abhängigkeiten:** Änderungen an `requirements.txt` werden erkannt und die `.venv` wird bei Bedarf automatisch aktualisiert.
- **Öffentliches Repo:** Der Updater lädt das öffentliche GitHub-Repository ohne Anmeldung herunter. Optional kannst Du ein GitHub Personal Access Token über die Umgebungsvariable `GITHUB_TOKEN` oder lokal in `.github_token` (über `.gitignore` geschützt) hinterlegen, z. B. um API-Rate-Limits zu umgehen oder einen privaten Fork zu aktualisieren.

## ⚙️ Konfiguration

| Datei | Zweck |
|-------|-------|
| `role.md` | Rolle/Verhalten der KI |
| `soul.md` | Persönlichkeit der KI |
| `rules.md` | Zeitlose Betriebsregeln (wird immer in den System-Prompt geladen) |
| `memory.md` | Langzeit-Chronik der KI |
| `user.md` | Fakten über den Nutzer |
| `config.json` | Zentrale Einstellungen: Setup (`consent`, `name`, `avatar_gender` = `male`/`female`, `username`, `ollama_url`, `port`) und UI-Optionen (Modell, Kontext, Temperatur, ...) |

## 🧰 Eigene Tools schreiben

Lege ein neues Python-Modul in `tools/` an mit:

```python
SCHEMA = {
    "type": "function",
    "function": {
        "name": "mein_tool",
        "description": "Was das Tool tut",
        "parameters": {"type": "object", "properties": {}}
    }
}

def execute(args, ctx):
    return "Ergebnis als String"
```

Die App lädt Tool-Module **pro Request neu** – ein Neustart ist nicht nötig.

## 📁 Projektstruktur

```
larodos_ai_agent/
├── app.py              # Flask-Server (Port aus config.json)
├── ai_call.py          # Anbindung an Ollama
├── onboarding.py       # Onboarding + Migration (config.json, nur Stdlib)
├── update.py           # Updater (Whitelist-Update mit Backup)
├── app_ui/             # Web-Frontend (HTML/JS/CSS)
├── avatar/             # Avatar-Bilder
│   ├── avatar_male/    # Männliche Avatar-Bilder
│   └── avatar_female/  # Weibliche Avatar-Bilder
├── tools/              # Werkzeug-Module
├── projects/           # Ein Ordner pro Projekt mit projekt.md
│   └── avatar_gen/     # Avatar-Generator (siehe Hinweis unten)
├── start.sh / start.bat / start.command
└── requirements.txt
```

## 🩺 Troubleshooting

- **Ollama nicht erreichbar?** Prüfe `ollama serve` und die URL (`ollama_url`) in `config.json`.
- **Port belegt / parallele Instanzen?** Ändere `port` in `config.json` oder setze die Umgebungsvariable `APP_PORT` (hat Vorrang).
- **Zugriff aus dem Netzwerk?** Die App bindet standardmäßig nur an `127.0.0.1`. Mit `APP_HOST=0.0.0.0` (nur in vertrauenswürdigen Netzen, es gibt keine Authentifizierung!) ist sie auch von anderen Geräten erreichbar.
- **Windows: Skript startet nicht?** Rechtsklick → „Eigenschaften → Zulassen“ bzw. mit `cmd` starten: `start.bat`.
- **macOS: „kann nicht ausgeführt werden“?** Einmalig `chmod +x start.command start.sh` ausführen.

## 🎨 Hinweis: Avatar-Generator (`projects/avatar_gen/`)

- ⚠️ **Achtung**: Das Script läuft sicher nicht ohne Anpassung!
- Der Avatar-Generator ist ein reines Beispiel-/Bastel-Projekt und muss vor der ersten Nutzung selbst angepasst werden (u. a. ComfyUI-Pfad und Modellnamen eintragen usw.) – einfach mit KI erledigen.
- Man kann mit dem Generator alle für die App notwendigen Statusbilder erzeugen, benötigt aber ein Avatar-Referenz-Bild.
- Weitere Infos unter: `projects/avatar_gen/projekt.md`

## 🔒 Sicherheitshinweis

Dieses Framework ist für den **lokalen Betrieb** (localhost / heimisches Netzwerk) gedacht. Es enthält keine Authentifizierung oder Verschlüsselung und sollte **nicht ungeschützt öffentlich im Internet** erreichbar gemacht werden. Wenn ein Fernzugriff nötig ist, nutze bitte einen Reverse Proxy mit Auth oder ein VPN (z. B. WireGuard/Tailscale).

## 🤖 Transparenzhinweis

Der Code dieses Frameworks wurde **mit Unterstützung von KI** entwickelt. Nutzung, Prüfung und Anpassung erfolgen auf eigene Verantwortung – bitte immer den Quellcode vor dem Einsatz prüfen.

## 📄 Lizenz

Veröffentlicht unter der MIT-Lizenz – Details siehe [LICENSE](LICENSE).

**Bilder:** Die mitgelieferten Avatare (`avatar/`, `projects/avatar_gen/input/`) und das Wallpaper (`app_ui/wallpaper.jpeg`) sind selbst KI-generiert bzw. selbst erstellt und stehen ebenfalls unter der Projekt-Lizenz (MIT).
