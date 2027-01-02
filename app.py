#!/usr/bin/env python3
import sys
import logging
import socket

# Konsole auf UTF-8 stellen (Emoji unter Windows ohne Encoding-Fehler)
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import flask.cli
from flask import Flask, request, render_template_string, jsonify, send_file, send_from_directory
import subprocess, os, json, html, re, uuid, base64, datetime, time, difflib, tempfile
from urllib.parse import urlparse
from ai_call import call_ai, OLLAMA_URL

app = Flask(__name__)

# --- CSRF-/Origin-Schutz für schreibende Requests ---
_WRITE_METHODS = ("POST", "PUT", "DELETE", "PATCH")
_LOCAL_HOSTNAMES = ("localhost", "127.0.0.1")
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _origin_is_allowed(origin, host_header):
    """Erlaubt nur Origins vom selben Host (Host-Header) bzw. localhost/127.0.0.1 mit passendem Port."""
    try:
        o = urlparse(origin)
        o_host = (o.hostname or "").lower()
        if o.scheme not in _DEFAULT_PORTS or not o_host:
            return False
        o_port = o.port or _DEFAULT_PORTS[o.scheme]
        h = urlparse("//" + (host_header or ""))
        h_host = (h.hostname or "").lower()
        h_port = h.port or _DEFAULT_PORTS[o.scheme]
    except ValueError:
        return False
    if o_port != h_port:
        return False
    if o_host == h_host:
        return True
    return o_host in _LOCAL_HOSTNAMES and h_host in _LOCAL_HOSTNAMES


@app.before_request
def block_foreign_origins():
    """Weist schreibende Requests mit fremdem Origin-Header mit 403 ab (Schutz vor Cross-Site-Requests).
    Requests ohne Origin-Header (z. B. Tools per requests/curl) bleiben erlaubt."""
    if request.method not in _WRITE_METHODS:
        return None
    origin = request.headers.get("Origin")
    if origin is None:
        return None
    if _origin_is_allowed(origin, request.host):
        return None
    return jsonify({"error": "Forbidden: Origin nicht erlaubt"}), 403

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Zentrale App-Konfiguration ---
# Setup-Keys (vom Onboarding geschrieben) – werden von load_/save_config und /ui_config nie angetastet
SETUP_KEYS = ("consent", "name", "avatar_gender", "username", "ollama_url", "port")


def _read_setup_value(key, default=""):
    """Liest einen Setup-Wert dynamisch aus config.json (Fallback: default)."""
    try:
        with open(os.path.join(BASE_DIR, "config.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
        value = data.get(key) if isinstance(data, dict) else None
        if isinstance(value, str):
            value = value.strip()
        if value not in (None, ""):
            return value
    except Exception:
        pass
    return default


def get_user_name():
    """Liest den Nutzernamen dynamisch aus config.json (Fallback: 'User')."""
    return str(_read_setup_value("username", "User"))


def get_avatar_name():
    """Liest den Avatar-Namen dynamisch aus config.json (Fallback: 'KI')."""
    return str(_read_setup_value("name", "KI"))


def get_avatar_gender():
    """Liest das Avatar-Geschlecht aus config.json ('male'/'female', Fallback: 'male')."""
    gender = str(_read_setup_value("avatar_gender", "male")).strip().lower()
    return gender if gender in ("male", "female") else "male"


def get_web_port():
    """Web-UI-Port: APP_PORT-Env > config.json['port'] > 8080."""
    env = os.environ.get("APP_PORT", "").strip()
    if env:
        try:
            return int(env)
        except ValueError:
            pass
    try:
        return int(_read_setup_value("port", 8080))
    except (TypeError, ValueError):
        return 8080


TODO_DELAY_MS = 30000          # Pause nach abgeschlossenem Todo (30 Sekunden)
FREIZEIT_DELAY_MS = 300000     # Pause im Freizeitmodus bei 0 Todos (5 Minuten)
LOOP_REPEAT_THRESHOLD = 3      # Ab X identischen Tool-Calls in Folge Loop-Alarm auslösen
LOOP_MAX_PATTERN_LEN = 3       # Maximale Länge wiederkehrender Tool-Call-Muster (A / A,B / A,B,C)

# --- Kontext- & Komprimierungs-Konfiguration ---
SUMMARY_THRESHOLD = 0.75       # Ab 75 % Kontext-Auslastung automatisch komprimieren
SUMMARY_KEEP_RECENT = 8        # Anzahl der neuesten Nachrichten, die im Original bleiben
TOOL_OUTPUT_MIN_CHARS = 2000   # Mindestlänge für Tool-Outputs trotz dynamischem Limit
TOOL_OUTPUT_MAX_SHARE = 0.25   # Max. Anteil des freien Rest-Kontexts pro Tool-Output

AVATAR_DIR = os.path.join(BASE_DIR, "avatar")
os.makedirs(AVATAR_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
AUTO_LOG = os.path.join(BASE_DIR, "auto.log")
TOOL_LOG = os.path.join(BASE_DIR, "tool.log")
TOOL_LOG_MAX_CHARS = 1500
auto_active = False
last_activity = datetime.datetime.now()

chat_history = []
history_summary = ""
last_prompt_tokens = 0
last_history_len = 0

TOOLS_DIR = os.path.join(BASE_DIR, "tools")


def load_tool_modules():
    """Laedt zur Laufzeit alle Tool-Module aus dem Ordner tools/.
    Jedes Tool ist eine separate .py-Datei mit SCHEMA, RUNNING_LABEL,
    DONE_LABEL, CONDITIONAL (None|'cmd'|'web') und execute(args, ctx).
    Optional: status_detail(args) fuer eine individuelle Statusmeldung.
    CLI-Hilfsskripte ohne SCHEMA (z.B. suche_im_internet.py) werden still uebersprungen."""
    modules = {}
    if not os.path.isdir(TOOLS_DIR):
        return modules
    import importlib.util
    for fname in sorted(os.listdir(TOOLS_DIR)):
        if not fname.endswith(".py") or fname.startswith("_"):
            continue
        mod_name = "tools_" + fname[:-3]
        try:
            spec = importlib.util.spec_from_file_location(mod_name, os.path.join(TOOLS_DIR, fname))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, "SCHEMA"):
                continue  # CLI-Hilfsskript ohne SCHEMA -> kein Tool-Modul
            fn_name = mod.SCHEMA["function"]["name"]
            modules[fn_name] = mod
        except Exception as e:
            log_auto(f"Tool '{fname}' konnte nicht geladen werden: {e}")
    return modules


DEFAULT_CONFIG = {
    "model": "qwen4:latest",
    "context": 32768,
    "temperature": 0.3,
    "timeout": 600,
    "max_steps": 50,
    "max_steps_enabled": True,
    "think_enabled": True,
    "cmd_enabled": False,
    "web_enabled": False,
    "freizeit_enabled": True,
    "sounds_enabled": True,
    "sys_enabled": True,
    "accent_color": "#5373e4",
    "header_collapsed": False,
}


def _read_config_file():
    """Liest config.json roh. Gibt (dict, ok) zurück; ok=False bei unlesbarer/defekter Datei."""
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            return loaded, True
        return {}, False
    except FileNotFoundError:
        return {}, True
    except Exception:
        return {}, False


def load_config():
    """Lädt config.json (UI- und Setup-Keys) und ergänzt fehlende UI-Keys mit DEFAULT_CONFIG."""
    loaded, _ = _read_config_file()
    return {**DEFAULT_CONFIG, **loaded}


def save_config(cfg):
    """Speichert config.json. Setup-Keys und unbekannte Keys auf der Platte bleiben erhalten:
    Es wird immer der aktuelle Dateiinhalt gelesen und nur mit cfg überlagert; Setup-Keys
    aus der Datei haben dabei Vorrang."""
    on_disk, ok = _read_config_file()
    if not ok:
        raise OSError("config.json ist unlesbar/defekt – Speichern abgebrochen, um Setup-Keys nicht zu verlieren.")
    merged = {**on_disk, **{k: v for k, v in cfg.items() if k not in SETUP_KEYS}}
    for key in SETUP_KEYS:
        if key in on_disk:
            merged[key] = on_disk[key]
        elif key in cfg:
            merged[key] = cfg[key]
    tmp_path = CONFIG_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, CONFIG_FILE)


def log_auto(msg):
    now = datetime.datetime.now().strftime("%d.%m.%Y - %H:%M Uhr")
    try:
        with open(AUTO_LOG, "a", encoding="utf-8") as f:
            f.write(f"- {now}: {msg}\n")
    except Exception as e:
        print(f"auto.log Fehler: {e}")


def log_tool(tool_name, args, output, error=False):
    text = str(output)
    if len(text) > TOOL_LOG_MAX_CHARS:
        text = text[:TOOL_LOG_MAX_CHARS] + " [...]"
    try:
        entry = {
            "ts": datetime.datetime.now().isoformat(timespec="seconds"),
            "tool": tool_name,
            "args": args,
            "error": bool(error),
            "output": text,
        }
        with open(TOOL_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except Exception as e:
        print(f"tool.log Fehler: {e}")




def _resolve_path(filepath):
    """Löst relative Pfade gegen BASE_DIR auf; absolute Pfade bleiben unverändert."""
    if os.path.isabs(filepath):
        return filepath
    return os.path.join(BASE_DIR, filepath)


def read_file(filepath):
    filepath = _resolve_path(filepath)
    try:
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read().strip()
                return content if content else "Keine Einträge vorhanden."
    except Exception:
        pass
    return "Keine Einträge vorhanden."


def append_file(filepath, text):
    filepath = _resolve_path(filepath)
    try:
        with open(filepath, "a", encoding="utf-8") as f:
            f.write(f"- {text}\n")
    except Exception:
        pass


def write_file(filepath, text):
    filepath = _resolve_path(filepath)
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass


def archive_done_todos():
    """Verschiebt erledigte Todos ([-] oder [x]) aus todos.md nach archive/todos_archiv.md."""
    todos_path = _resolve_path("todos.md")
    archive_dir = _resolve_path("archive")
    archive_path = _resolve_path("archive/todos_archiv.md")
    try:
        with open(todos_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception:
        return 0
    done = [l for l in lines if re.match(r"\s*-\s*\[[xX-]\]\s*", l)]
    if not done:
        return 0
    remaining = [l for l in lines if not re.match(r"\s*-\s*\[[xX-]\]\s*", l)]
    os.makedirs(archive_dir, exist_ok=True)
    now = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    try:
        with open(archive_path, "a", encoding="utf-8") as f:
            f.write(f"\n## Archiviert am {now} ({len(done)} erledigte Todos)\n")
            f.writelines(done)
        with open(todos_path, "w", encoding="utf-8") as f:
            f.writelines(remaining)
        log_auto(f"Todos-Archivierung: {len(done)} erledigte Todos nach archive/todos_archiv.md verschoben.")
    except Exception as e:
        log_auto(f"Todos-Archivierung FEHLGESCHLAGEN: {e}")
        return 0
    return len(done)


def load_avatar_states():
    states = {}
    try:
        states_path = _resolve_path("avatar_states.md")
        if os.path.exists(states_path):
            with open(states_path, "r", encoding="utf-8") as f:
                for line in f:
                    match = re.search(r'"([^"]+)"\s*:\s*"([^"]+)"', line)
                    if match:
                        states[match.group(1)] = match.group(2)
    except Exception:
        pass

    if not states:
        states = {"neutral": "Ausgeglichener Standardzustand"}

    return states


def get_avatar_context():
    states = load_avatar_states()
    states_list = "\n".join([f"- {state}: {desc}" for state, desc in states.items()])
    gender = get_avatar_gender()
    return f"""Bilder liegen im Ordner 'avatar/avatar_{gender}/<zustand>.png' (je nach Auswahl bei der Einrichtung gibt es die Unterordner 'avatar/avatar_male/' und 'avatar/avatar_female/'; aktuell aktiv: {gender}).
Wähle für jede deiner Antworten stets genau einen passenden Zustand aus dieser Liste:
{states_list}

HARTE REGEL: Du darfst NUR die exakt aufgeführten Zustände aus der Liste verwenden. Erfinde KEINE eigenen Zustände und verwende KEINE Synonyme oder Varianten (z.B. nicht 'confirming', 'error_occured', 'success_state' o.ä.). Die Liste ist vollständig und final. Wenn du unsicher bist, welchen Zustand du wählen sollst, nutze IMMER 'neutral'. Prüfe vor dem Senden: Steht der Zustand exakt so in der Liste?

ANWEISUNG: Schreibe ganz an den Anfang deiner allerersten Antwortzeile immer das Tag [avatar:<zustand>] (z. B. [avatar:thinking] oder [avatar:coding])."""


def get_sonstiges_context():
    now = datetime.datetime.now()
    quarter = (now.month - 1) // 3 + 1
    weekdays = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    weekday = weekdays[now.weekday()]
    kw = now.isocalendar()[1]

    return f"""Aktuelles Datum: {now.strftime("%d.%m.%Y")}
Aktuelle Uhrzeit: {now.strftime("%H:%M:%S")} Uhr
Wochentag: {weekday}
Kalenderwoche: KW {kw}
Quartal: Q{quarter}"""


MEMORY_MAX_ENTRIES = 5         # Anzahl der letzten memory.md-Einträge im System-Prompt
MEMORY_MAX_CHARS = 1500        # Obergrenze für den gesamten Memory-Block
MEMORY_ENTRY_MAX_CHARS = 500   # Obergrenze pro Eintrag (verhindert Aufblähen durch Einzel-Einträge)
_MEMORY_ENTRY_START = re.compile(r"^\s*(?:[-*+]\s+|#{1,6}\s+|\[\d{4}-\d{2}-\d{2})")


def get_memory_block(filepath="memory.md", max_entries=MEMORY_MAX_ENTRIES,
                     max_chars=MEMORY_MAX_CHARS, entry_max=MEMORY_ENTRY_MAX_CHARS):
    """Liefert die letzten Einträge aus memory.md (Format: '- [YYYY-MM-DD HH:MM] Text').
    Ein Eintrag beginnt bei Aufzählungspunkt, Überschrift oder '[Datum'; Folgezeilen gehören dazu.
    Leer/nicht vorhanden -> leerer String (Block wird weggelassen)."""
    try:
        with open(_resolve_path(filepath), "r", encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        return ""
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    entries = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        if _MEMORY_ENTRY_START.match(line) or not entries:
            entries.append(line.strip())
        else:
            entries[-1] += " " + line.strip()
    if not entries:
        return ""
    picked, total = [], 0
    for entry in reversed(entries[-max_entries:]):
        if len(entry) > entry_max:
            entry = entry[:entry_max - 1].rstrip() + "…"
        cost = len(entry) + 1
        if total + cost > max_chars:
            remaining = max_chars - total - 1
            if not picked and remaining > 20:
                picked.append(entry[:remaining - 1].rstrip() + "…")
            break
        picked.append(entry)
        total += cost
    if not picked:
        return ""
    picked.reverse()
    return "\n".join(picked)


def get_system_prompt(use_cmd, use_web, summary=""):
    user_name = get_user_name()
    avatar_name = get_avatar_name()
    soul_content = read_file("soul.md")
    role_content = read_file("role.md")
    rules_content = read_file("rules.md")
    memory_content = get_memory_block("memory.md")
    memory_block = (
        f"--- DEINE LETZTEN ERINNERUNGEN (memory.md, letzte {MEMORY_MAX_ENTRIES}) ---\n{memory_content}\n\n"
        if memory_content else ""
    )
    user_content = read_file("user.md")
    todo_content = read_file("todos.md")
    skill_content = read_file("tools.md")
    scratchpad_content = read_file("scratchpad.md")
    avatar_context = get_avatar_context()
    sonstiges_context = get_sonstiges_context()

    tool_status = ""
    if not use_cmd or not use_web:
        tool_status = "\n--- WICHTIGE SYSTEM-EINSCHRÄNKUNGEN FÜR DIESE ANFRAGE ---\n"
        if not use_cmd:
            tool_status += "ACHTUNG: Dir steht AKTUELL KEIN Kommandozeilen-Zugriff zur Verfügung. Das Tool 'run_command' existiert in dieser Session NICHT. Plane andere Wege.\n"
        if not use_web:
            tool_status += "ACHTUNG: Dir steht AKTUELL KEIN Internetzugang zur Verfügung. Das Tool 'search_internet' existiert in dieser Session NICHT. Nutze nur dein lokales Wissen.\n"

    summary_block = ""
    if summary:
        summary_block = f"""
--- ZUSAMMENFASSUNG DES BISHERIGEN GESPRÄCHSVERLAUFS ---
{summary}
"""

    return f"""
--- DEIN NAME ---
{avatar_name}

--- DEINE ROLLE (role.md) ---
{role_content}

--- SYSTEM-RAHMEN ---
Unterstütze {user_name} bei Fragen und Aufgaben. Führe Aktionen ausschließlich über die bereitgestellten Tools aus.
{tool_status}

--- DEINE SEELE (soul.md) ---
{soul_content}

--- DEINE REGELN (rules.md) ---
{rules_content}

{memory_block}--- FAKTEN ÜBER {user_name.upper()} (user.md) ---
{user_content}

--- DEINE OFFENEN AUFGABEN (todos.md) ---
{todo_content}

--- DEIN ARBEITSGEDÄCHTNIS / SCRATCHPAD (scratchpad.md) ---
{scratchpad_content}

--- DEINE SKILL-TOOLS ---
{skill_content}

--- AVATAR-SYSTEM ---
{avatar_context}

--- SONSTIGES ---
{sonstiges_context}
{summary_block}"""


# --- Hilfsfunktionen für Kontext-Schätzung, Komprimierung & Tool-Limit ---

def estimate_tokens(text):
    if not text:
        return 0
    return max(1, int(len(text) / 3.5))


def estimate_message_tokens(msg):
    total = estimate_tokens(msg.get("content", "")) + 6
    if msg.get("thinking"):
        total += estimate_tokens(msg["thinking"])
    if msg.get("tool_calls"):
        total += estimate_tokens(json.dumps(msg["tool_calls"], ensure_ascii=False))
    if msg.get("images"):
        total += len(msg["images"]) * 1000
    return total


def estimate_messages_tokens(msgs, tools_list):
    total = sum(estimate_message_tokens(m) for m in msgs)
    if tools_list:
        total += estimate_tokens(json.dumps(tools_list, ensure_ascii=False))
    return total


def estimate_current_tokens(msgs, tools_list):
    """Nutzt den letzten exakten Ollama-Wert plus Schätzung für neu angehängte Nachrichten."""
    if last_prompt_tokens > 0 and len(chat_history) >= last_history_len:
        added = chat_history[last_history_len:]
        return last_prompt_tokens + sum(estimate_message_tokens(m) for m in added)
    return estimate_messages_tokens(msgs, tools_list)


def find_clean_split_index(history, keep_recent):
    """Findet eine saubere Schnittstelle, ohne Tool-Antworten von ihren Tool-Calls zu trennen."""
    if len(history) <= keep_recent:
        return 0
    idx = len(history) - keep_recent
    while idx > 0 and history[idx].get("role") == "tool":
        idx -= 1
    return idx


def format_messages_for_summary(msgs):
    user_name = get_user_name()
    lines = []
    for m in msgs:
        role = m.get("role", "unknown")
        content = (m.get("content") or "").strip()
        if role == "user":
            lines.append(f"{user_name}: {content}")
        elif role == "assistant":
            tc_names = [tc.get("function", {}).get("name", "") for tc in (m.get("tool_calls") or [])]
            tc_info = f" [Tools: {', '.join(n for n in tc_names if n)}]" if tc_names else ""
            clean_content = re.sub(r'\[avatar:[a-zA-Z0-9_.-]+\]\s*', '', content).replace(';P', '😜').strip()
            lines.append(f"Assistent{tc_info}: {clean_content}".strip())
        elif role == "tool":
            snippet = content[:800] + (" [...]" if len(content) > 800 else "")
            lines.append(f"Tool-Ergebnis: {snippet}")
    return "\n".join(lines)


def truncate_tool_output(feedback, current_tokens, ctx_limit):
    """Kürzt übergroße Tool-Outputs dynamisch anhand des freien Kontext-Restbudgets."""
    free_tokens = max(0, ctx_limit - current_tokens)
    max_chars = max(TOOL_OUTPUT_MIN_CHARS, int(free_tokens * 3.5 * TOOL_OUTPUT_MAX_SHARE))
    if len(feedback) <= max_chars:
        return feedback
    head = int(max_chars * 0.8)
    tail = max_chars - head
    omitted = len(feedback) - max_chars
    return f"{feedback[:head]}\n\n[... {omitted} Zeichen wegen Kontext-Limit gekürzt ...]\n\n{feedback[-tail:]}"


def load_ui_html():
    """Lädt ui.html dynamisch pro Request."""
    ui_path = os.path.join(os.path.dirname(__file__), "app_ui", "ui.html")
    with open(ui_path, "r", encoding="utf-8") as f:
        return f.read()


def load_asset(name):
    """Lädt eine Asset-Datei (app.js, style.css) dynamisch pro Request."""
    path = os.path.join(os.path.dirname(__file__), "app_ui", name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


@app.route('/wallpaper.jpeg')
def serve_wallpaper():
    resp = send_file(os.path.join(os.path.dirname(__file__), "app_ui", "wallpaper.jpeg"), mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "no-cache, max-age=0"
    return resp


@app.route('/style.css')
def serve_style_css():
    resp = send_file(os.path.join(os.path.dirname(__file__), "app_ui", "style.css"), mimetype="text/css")
    resp.headers["Cache-Control"] = "no-cache, max-age=0"
    return resp


@app.route('/app.js')
def serve_app_js():
    # app.js enthält Jinja2-Template-Variablen und wird pro Request gerendert
    return app.response_class(
        render_template_string(load_asset("app.js"), **ui_template_context()),
        mimetype="application/javascript",
        headers={"Cache-Control": "no-cache, max-age=0"}
    )


def ui_template_context():
    """Gemeinsame Template-Kontextdaten für ui.html und app.js."""
    avatar_name = get_avatar_name()
    ai_cfg = call_ai("config")
    return {
        "avatar_name": avatar_name,
        "user_name": get_user_name(),
        "todo_delay_ms": TODO_DELAY_MS,
        "todo_delay_s": TODO_DELAY_MS // 1000,
        "ui_config": load_config(),
        "default_model": ai_cfg["default_model"],
        "default_temperature": ai_cfg["default_temperature"],
        "default_top_p": ai_cfg["default_top_p"],
        "default_timeout": ai_cfg["default_chat_timeout"],
    }


@app.route('/')
def index():
    return render_template_string(load_ui_html(), **ui_template_context())


@app.route('/models', methods=['GET'])
def get_models():
    return jsonify(call_ai("models"))


@app.route('/model_info', methods=['GET'])
def get_model_info():
    model = request.args.get('model', '').strip()
    return jsonify(call_ai("model_info", model=model))



@app.route('/avatar/<filename>', methods=['GET'])
def get_avatar(filename):
    if ".." in filename or "/" in filename:
        return "Invalid path", 400
    valid_states = set(load_avatar_states().keys())
    state_name = filename.replace(".png", "")
    if state_name not in valid_states:
        matches = difflib.get_close_matches(state_name, valid_states, n=1, cutoff=0.8)
        if matches:
            state_name = matches[0]
            filename = state_name + ".png"
        else:
            state_name = "neutral"
            filename = "neutral.png"
    gender = get_avatar_gender()
    return send_from_directory(os.path.join(AVATAR_DIR, f"avatar_{gender}"), filename)



@app.route('/clear', methods=['POST'])
def clear_history():
    global chat_history, history_summary, last_prompt_tokens, last_history_len
    chat_history = []
    history_summary = ""
    last_prompt_tokens = 0
    last_history_len = 0
    return jsonify({"status": "ok"})


@app.route('/stop', methods=['POST'])
def stop_generation():
    global chat_history
    chat_history.append({"role": "user", "content": "Systemhinweis: Der User hat den Vorgang hart abgebrochen."})
    return jsonify({"status": "ok"})


def _validate_ui_value(key, value):
    """Validiert/normalisiert einen UI-Config-Wert. Wirft ValueError bei ungültigen Werten."""
    default = DEFAULT_CONFIG[key]
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise ValueError(key)
        return value
    if key == "accent_color":
        value = str(value).strip().lower()
        if not re.fullmatch(r"#[0-9a-f]{6}", value):
            raise ValueError(key)
        return value
    if key == "model":
        value = str(value).strip()
        if not value:
            raise ValueError(key)
        return value
    if isinstance(value, bool):
        raise ValueError(key)
    if key == "temperature":
        return min(2.0, max(0.0, float(value)))
    num = int(value)
    if num < 1:
        raise ValueError(key)
    return num


@app.route("/ui_config", methods=["GET", "POST"])
def ui_config():
    """Zentrale Header-Einstellungen aus config.json lesen bzw. partiell speichern."""
    cfg = load_config()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        changed = False
        for key, value in data.items():
            if key not in DEFAULT_CONFIG:
                continue
            try:
                cfg[key] = _validate_ui_value(key, value)
                changed = True
            except (ValueError, TypeError):
                continue
        if changed:
            save_config(cfg)
    return jsonify({k: cfg[k] for k in DEFAULT_CONFIG})


@app.route("/auto/config", methods=["GET", "POST"])
def auto_config():
    global auto_active
    cfg = load_config()
    if request.method == "POST":
        data = request.json or {}
        if "active" in data:
            new_active = bool(data.get("active", False))
            if new_active != auto_active:
                auto_active = new_active
                log_auto("Auto-Modus aktiviert (per Frontend-Toggle)." if auto_active else "Auto-Modus deaktiviert (per Frontend-Toggle).")
        if "max_steps" in data:
            try:
                cfg["max_steps"] = max(1, int(data["max_steps"]))
                save_config(cfg)
            except Exception:
                pass
        if "max_steps_enabled" in data:
            try:
                cfg["max_steps_enabled"] = bool(data["max_steps_enabled"])
                save_config(cfg)
            except Exception:
                pass
        archive_done_todos()
    return jsonify({
        "max_steps": max(1, int(cfg.get("max_steps", 100))),
        "max_steps_enabled": bool(cfg.get("max_steps_enabled", True)),
        "active": auto_active,
    })


@app.route("/auto/next", methods=["POST"])
def auto_next():
    """Archiviert erledigte Todos und liefert das nächste offene Todo an das Frontend."""
    global last_activity
    last_activity = datetime.datetime.now()
    archive_done_todos()
    todo_content = read_file("todos.md")
    freizeit = bool((request.json or {}).get("freizeit", True))
    m = re.search(r"-\s*\[\s*\]\s*(.+)", todo_content)
    if not m:
        if not freizeit:
            return jsonify({"status": "idle", "delay_ms": TODO_DELAY_MS})
        return jsonify({
            "status": "freizeit",
            "delay_ms": FREIZEIT_DELAY_MS,
            "prompt": "🤖 Autobot: 0 Todos. Freizeit-Modus aktiviert. Was möchtest du tun? Denken? Träumen? Lernen? Aufräumen? Recherchieren? Oder einfach da sein?",
        })
    todo_text = m.group(1).strip()
    log_auto(f"Auto-Modus: Todo an Frontend geliefert: {todo_text}")
    prompt = f"AUTO-MODUS: Bearbeite NUR dieses offene Todo aus todos.md: {todo_text}. Nutze die vorhandenen Tools, arbeite atomar und melde das Ergebnis kurz."
    return jsonify({"status": "todo", "delay_ms": TODO_DELAY_MS, "todo": todo_text, "prompt": prompt})


RELOAD_FLAG_FILE = os.path.join(BASE_DIR, "reload.flag")


@app.route("/reload/check", methods=["GET"])
def reload_check():
    """Frontend pollt hier: Wenn ein Reload-Flag gesetzt ist, wird es gelesen und zurückgesetzt."""
    val = 0
    try:
        with open(RELOAD_FLAG_FILE) as f:
            val = int(f.read().strip() or 0)
    except (FileNotFoundError, ValueError):
        val = 0
    if val > 0:
        try:
            os.remove(RELOAD_FLAG_FILE)
        except OSError:
            pass
        return jsonify({"reload": val})
    return jsonify({"reload": 0})


@app.route("/reload/set", methods=["POST"])
def reload_set():
    """Die KI setzt das Reload-Flag (in Sekunden) nach einem App-Update."""
    data = request.json or {}
    try:
        val = int(data.get("seconds", 0))
    except (ValueError, TypeError):
        val = 0
    val = max(0, min(val, 86400))
    if val > 0:
        with open(RELOAD_FLAG_FILE, "w") as f:
            f.write(str(val))
    else:
        try:
            os.remove(RELOAD_FLAG_FILE)
        except OSError:
            pass
    return jsonify({"reload": val})


AUTOMODE_FLAG_FILE = os.path.join(BASE_DIR, "automode.flag")


@app.route("/auto/resume/set", methods=["POST"])
def auto_resume_set():
    """Die KI setzt das Flag: Nach dem nächsten Frontend-Reload (oder nach Delay) soll der Auto-Modus aktiv sein."""
    data = request.json or {}
    mode = data.get("mode", "reload")
    try:
        seconds = int(data.get("seconds", 0))
    except (ValueError, TypeError):
        seconds = 0
    seconds = max(0, min(seconds, 86400))
    with open(AUTOMODE_FLAG_FILE, "w") as f:
        json.dump({"mode": mode, "seconds": seconds}, f)
    return jsonify({"automode_on": True, "mode": mode, "seconds": seconds})


@app.route("/auto/resume/check", methods=["GET"])
def auto_resume_check():
    """Frontend pollt hier: Wenn das Flag gesetzt ist, wird es gelesen und gelöscht; Auto-Modus aktivieren."""
    try:
        with open(AUTOMODE_FLAG_FILE) as f:
            data = json.load(f)
        poll = request.args.get("poll") == "1"
        if poll and data.get("mode", "reload") == "reload":
            return jsonify({"automode_on": False, "mode": "reload", "seconds": 0})
        os.remove(AUTOMODE_FLAG_FILE)
        return jsonify({"automode_on": True, "mode": data.get("mode", "reload"), "seconds": int(data.get("seconds", 0))})
    except (FileNotFoundError, ValueError):
        return jsonify({"automode_on": False, "mode": "reload", "seconds": 0})


AUTOMODE_STOP_FLAG_FILE = os.path.join(BASE_DIR, "automode_stop.flag")


@app.route("/auto/stop/set", methods=["POST"])
def auto_stop_set():
    """Die KI beendet den Auto-Modus proaktiv: Das Frontend schaltet beim nächsten Poll ab."""
    with open(AUTOMODE_STOP_FLAG_FILE, "w") as f:
        f.write(str(int(time.time())))
    return jsonify({"stop": True})


@app.route("/auto/stop/check", methods=["GET"])
def auto_stop_check():
    """Frontend pollt hier: Wenn das Stop-Flag gesetzt ist, wird es gelesen und gelöscht."""
    try:
        with open(AUTOMODE_STOP_FLAG_FILE) as f:
            f.read()
        os.remove(AUTOMODE_STOP_FLAG_FILE)
        return jsonify({"stop": True})
    except (FileNotFoundError, OSError):
        return jsonify({"stop": False})


@app.route('/run', methods=['POST'])
def run():
    global chat_history, last_activity
    last_activity = datetime.datetime.now()
    data = request.json or {}
    ai_cfg = call_ai("config")

    selected_model = data.get('model') or ai_cfg["default_model"]
    try:
        selected_ctx = int(data.get('context', ai_cfg["default_context"]))
    except (ValueError, TypeError):
        selected_ctx = ai_cfg["default_context"]
    selected_temp = data.get('temperature', ai_cfg["default_temperature"])
    # Top-P ist nicht mehr im UI einstellbar – fester Standardwert (0.9)
    selected_top_p = ai_cfg["default_top_p"]
    try:
        selected_timeout = int(data.get('timeout', ai_cfg["default_chat_timeout"]))
    except (ValueError, TypeError):
        selected_timeout = ai_cfg["default_chat_timeout"]

    use_think = data.get('think', None)
    think_supported = bool(data.get('think_supported', False))
    use_cmd = data.get('use_cmd', False)
    use_web = data.get('use_web', False)
    is_auto = bool(data.get('auto', False))


    task_text = data.get('task', '')
    files_data = data.get('files', [])
    images = []

    for f in files_data:
        safe_name = os.path.basename(f.get('name', 'upload.bin'))
        b64_data = f.get('data')

        if f.get('isImage'):
            images.append(b64_data)
        else:
            unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
            save_path = os.path.join(tempfile.gettempdir(), unique_name)
            try:
                with open(save_path, "wb") as out:
                    out.write(base64.b64decode(b64_data))
                sys_note = f"\n\n[Systemhinweis: Der User hat die Datei '{safe_name}' hochgeladen. Sie wurde unter '{save_path}' gespeichert.]"
                task_text = task_text + sys_note if task_text else sys_note.strip()
            except Exception as e:
                task_text += f"\n\n[Systemhinweis: Fehler beim Speichern der Datei '{safe_name}': {str(e)}]"

    # Autobot-Absender kennzeichnen (gilt für Todo- UND Freizeit-Modus)
    if is_auto or task_text.startswith("AUTO-MODUS:") or task_text.startswith("🤖 Autobot:"):
        task_text = (
            f"[AUTOBOT-ABSENDER: Diese Nachricht kam vom Autobot/Auto-Modus. "
            f"{get_user_name()} hat nicht gesprochen. KEINE Rückfragen stellen – alles selbstständig entscheiden.]\n\n"
            f"{task_text}"
        )

    if task_text.strip():
        _fallback_content = task_text
    elif images:
        _fallback_content = "Bild direkt im Chat angehängt."
    else:
        _fallback_content = "Dateiupload."
    user_msg = {"role": "user", "content": _fallback_content}
    if images:
        user_msg["images"] = images
    chat_history.append(user_msg)

    tool_modules = load_tool_modules()
    tools = []
    active_tool_modules = {}
    for _tname, _mod in tool_modules.items():
        _cond = getattr(_mod, "CONDITIONAL", None)
        if _cond == "cmd" and not use_cmd:
            continue
        if _cond == "web" and not use_web:
            continue
        tools.append(_mod.SCHEMA)
        active_tool_modules[_tname] = _mod

    tool_ctx = {
        "timeout": selected_timeout,
        "read_file": read_file,
        "write_file": write_file,
        "append_file": append_file,
        "archive_done_todos": archive_done_todos,
        "todos_path": os.path.join(BASE_DIR, "todos.md"),
        "scratchpad_path": os.path.join(BASE_DIR, "scratchpad.md"),
        "memory_path": os.path.join(BASE_DIR, "memory.md"),
        "rules_path": os.path.join(BASE_DIR, "rules.md"),
        "user_path": os.path.join(BASE_DIR, "user.md"),
    }

    def generate():
        global chat_history, history_summary, last_prompt_tokens, last_history_len
        cfg = load_config()
        max_steps_enabled = bool(cfg.get("max_steps_enabled", True))
        try:
            max_steps = max(1, int(cfg.get("max_steps", 100)))
        except Exception:
            max_steps = 100
        step = 0
        recent_tool_sigs = []
        loop_aborted = False

        # System-Prompt EINMAL vor der Schleife bauen, damit der Ollama KV-Cache bei Tool-Schritten intakt bleibt
        system_prompt = get_system_prompt(use_cmd, use_web, history_summary)
        messages = [{"role": "system", "content": system_prompt}] + list(chat_history)
        step_thinking_tokens = 0

        try:
            while (not max_steps_enabled) or step < max_steps:
                step += 1

                # --- Dynamische Kontext-Prüfung & Komprimierung ---
                current_tokens = estimate_current_tokens(messages, tools)
                threshold_tokens = int(selected_ctx * SUMMARY_THRESHOLD)

                if current_tokens >= threshold_tokens:
                    split_idx = find_clean_split_index(chat_history, SUMMARY_KEEP_RECENT)
                    if split_idx > 0:
                        pct = min(99, int((current_tokens / max(1, selected_ctx)) * 100))
                        comp_id = uuid.uuid4().hex[:8]
                        yield json.dumps({
                            "type": "compress_status",
                            "id": comp_id,
                            "text": f"📦 Kontext bei {pct}% – Verlauf wird komprimiert…",
                            "active": True,
                        }) + "\n"

                        to_compress = chat_history[:split_idx]
                        summary_sys = (
                            "Du bist ein präziser Zusammenfasser für einen KI-Assistenten-Verlauf. "
                            "Fasse den bisherigen Gesprächsverlauf kompakt, sachlich und auf Deutsch zusammen. "
                            "Behalte alle wichtigen Fakten, Entscheidungen, Dateipfade, Befehle, offenen Probleme "
                            "und den aktuellen Arbeitsstand bei. Lass Smalltalk und unwichtige Details weg."
                        )
                        parts = []
                        if history_summary:
                            parts.append(f"BISHERIGE ZUSAMMENFASSUNG:\n{history_summary}")
                        parts.append(f"NEUE NACHRICHTEN ZUM EINARBEITEN:\n{format_messages_for_summary(to_compress)}")
                        summary_messages = [
                            {"role": "system", "content": summary_sys},
                            {"role": "user", "content": "\n\n".join(parts)},
                        ]

                        t0 = time.perf_counter()
                        new_summary = ""
                        comp_error = None
                        comp_stream = call_ai(
                            "chat",
                            messages=summary_messages,
                            model=selected_model,
                            tools=None,
                            context=selected_ctx,
                            temperature=0.1,
                            top_p=0.9,
                            think=False,
                            think_supported=think_supported,
                            has_images=False,
                            timeout=selected_timeout,
                        )
                        for ev in comp_stream:
                            if ev.get("type") == "done":
                                new_summary = (ev.get("content") or "").strip()
                            elif ev.get("type") == "error":
                                comp_error = ev.get("message", "Unbekannter Fehler")
                                break
                        comp_dur = round(time.perf_counter() - t0, 1)

                        if new_summary and not comp_error:
                            history_summary = new_summary
                            chat_history = chat_history[split_idx:]
                            last_prompt_tokens = 0
                            last_history_len = 0
                            step_thinking_tokens = 0
                            system_prompt = get_system_prompt(use_cmd, use_web, history_summary)
                            messages = [{"role": "system", "content": system_prompt}] + list(chat_history)
                            current_tokens = estimate_messages_tokens(messages, tools)
                            dur_str = str(comp_dur).replace(".", ",")
                            yield json.dumps({
                                "type": "compress_status",
                                "id": comp_id,
                                "text": f"📦 Verlauf komprimiert ({len(to_compress)} Nachrichten → Zusammenfassung, {dur_str} s)",
                                "active": False,
                            }) + "\n"
                        else:
                            yield json.dumps({
                                "type": "compress_status",
                                "id": comp_id,
                                "text": f"⚠️ Komprimierung fehlgeschlagen ({comp_error or 'leere Antwort'}) – fahre unkomprimiert fort.",
                                "active": False,
                            }) + "\n"

                full_content = ""
                full_thinking = ""
                assembled_tool_calls = []
                had_error = False
                repetition_aborted = False
                turn_prompt_tokens = 0
                turn_eval_tokens = 0

                stream = call_ai(
                    "chat",
                    messages=messages,
                    model=selected_model,
                    tools=tools,
                    context=selected_ctx,
                    temperature=selected_temp,
                    top_p=selected_top_p,
                    think=use_think,
                    think_supported=think_supported,
                    has_images=bool(images),
                    timeout=selected_timeout,
                )

                for event in stream:
                    ev_type = event.get("type")
                    if ev_type == "error":
                        had_error = True
                        err_msg = html.escape(event.get("message", "Unbekannter API Fehler."))
                        yield json.dumps({"type": "system", "html": f'<div class="msg-wrapper system-wrapper"><div class="msg system">{err_msg}</div></div>'}) + "\n"
                        break
                    elif ev_type == "repetition_loop":
                        repetition_source = event.get("source", "thinking")
                        source_label = "Denken" if repetition_source == "thinking" else "Text"
                        log_auto(f"Repetitions-Loop im {source_label} erkannt – Stream abgebrochen, Versuch verworfen (nicht in Verlauf gespeichert).")
                        yield json.dumps({"type": "msg_status", "text": "🔁 Endlosschleife erkannt – abgebrochen", "active": False}) + "\n"
                        yield json.dumps({"type": "repetition_loop", "source": repetition_source}) + "\n"
                        repetition_aborted = True
                        break
                    elif ev_type == "started":
                        yield json.dumps({"type": "start_msg", "step": step, "max_steps": max_steps if max_steps_enabled else None}) + "\n"
                    elif ev_type == "thinking":
                        yield json.dumps({"type": "thinking", "text": event["text"]}) + "\n"
                    elif ev_type == "token":
                        yield json.dumps({"type": "token", "text": event["text"]}) + "\n"
                    elif ev_type == "stats":
                        yield json.dumps({
                            "type": "stats",
                            "tps": event.get("tps"),
                            "tokens": event.get("tokens"),
                            "step": step,
                            "max_steps": max_steps if max_steps_enabled else None,
                            "final": False,
                        }) + "\n"
                    elif ev_type == "done":
                        full_content = event.get("content", "")
                        full_thinking = event.get("thinking", "")
                        assembled_tool_calls = event.get("tool_calls", [])
                        stats = event.get("stats") or {}
                        turn_prompt_tokens = stats.get("prompt_tokens") or 0
                        turn_eval_tokens = stats.get("tokens") or 0
                        if stats.get("tps") is not None:
                            yield json.dumps({
                                "type": "stats",
                                "tps": stats.get("tps"),
                                "tokens": turn_eval_tokens,
                                "duration_s": stats.get("duration_s"),
                                "prompt_tokens": turn_prompt_tokens,
                                "context_limit": selected_ctx,
                                "step": step,
                                "max_steps": max_steps if max_steps_enabled else None,
                                "final": True,
                            }) + "\n"

                if had_error:
                    break

                if repetition_aborted:
                    loop_aborted = True
                    break

                # Innerhalb des laufenden Auftrags bleibt thinking in 'messages' erhalten (kein Fadenverlust bei Tool-Schleifen).
                # In 'chat_history' für spätere Runden wird thinking weggelassen, um den Kontext schlank zu halten.
                step_msg = {"role": "assistant", "content": full_content}
                if full_thinking:
                    step_msg["thinking"] = full_thinking
                    step_thinking_tokens += estimate_tokens(full_thinking)
                if assembled_tool_calls:
                    step_msg["tool_calls"] = assembled_tool_calls

                history_msg = {"role": "assistant", "content": full_content}
                if assembled_tool_calls:
                    history_msg["tool_calls"] = assembled_tool_calls

                messages.append(step_msg)
                chat_history.append(history_msg)

                if turn_prompt_tokens > 0:
                    last_prompt_tokens = turn_prompt_tokens + turn_eval_tokens
                    last_history_len = len(chat_history)
                    current_tokens = last_prompt_tokens

                visible_text = re.sub(r'\[avatar:[a-zA-Z0-9_.-]+\]\s*', '', full_content).replace(';P', '😜').strip()

                if not full_content and not full_thinking and not assembled_tool_calls:
                    yield json.dumps({"type": "msg_status", "text": "⚠️ Keine Antwort", "active": False}) + "\n"
                    yield json.dumps({"type": "system", "html": '<div class="msg-wrapper system-wrapper"><div class="msg system">⚠️ Keine Antwort der KI. Loop abgebrochen.</div></div>'}) + "\n"
                    break

                if not assembled_tool_calls:
                    if not visible_text:
                        status_fallback = "💭 Nur Gedankengang" if full_thinking else "⚠️ Keine Antwort"
                        yield json.dumps({"type": "msg_status", "text": status_fallback, "active": False}) + "\n"


                    break

                # --- Loop-Detection: identische Tool-Calls in Folge erkennen ---
                normalized_calls = []
                for tc in assembled_tool_calls:
                    fn = tc.get("function", {})
                    tc_name = fn.get("name", "")
                    tc_args = fn.get("arguments", {})
                    if isinstance(tc_args, str):
                        try:
                            tc_args = json.loads(tc_args)
                        except Exception:
                            pass
                    normalized_calls.append({"name": tc_name, "arguments": tc_args})

                current_tool_sig = json.dumps(normalized_calls, sort_keys=True, ensure_ascii=False)
                step_tool_names = ", ".join(dict.fromkeys(c["name"] for c in normalized_calls if c["name"])) or "unbekannt"
                recent_tool_sigs.append((current_tool_sig, step_tool_names))

                detected_pattern_len = 0
                for pattern_len in range(1, LOOP_MAX_PATTERN_LEN + 1):
                    if len(recent_tool_sigs) >= pattern_len * LOOP_REPEAT_THRESHOLD:
                        window = [sig for sig, _ in recent_tool_sigs[-pattern_len * LOOP_REPEAT_THRESHOLD:]]
                        blocks = [
                            window[i * pattern_len:(i + 1) * pattern_len]
                            for i in range(LOOP_REPEAT_THRESHOLD)
                        ]
                        if all(block == blocks[0] for block in blocks):
                            detected_pattern_len = pattern_len
                            break

                if detected_pattern_len > 0:
                    if detected_pattern_len == 1:
                        tool_names = step_tool_names
                    else:
                        tool_names = " → ".join(names for _, names in recent_tool_sigs[-detected_pattern_len:])
                    for c in normalized_calls:
                        if detected_pattern_len == 1:
                            abort_content = (
                                f"LOOP DETECTION ALARM: Tool-Aufruf '{c['name']}' wurde {LOOP_REPEAT_THRESHOLD}x in Folge "
                                f"mit exakt identischen Parametern wiederholt und automatisch gestoppt."
                            )
                        else:
                            abort_content = (
                                f"LOOP DETECTION ALARM: Das Muster '{tool_names}' wurde {LOOP_REPEAT_THRESHOLD}x in Folge "
                                f"mit exakt identischen Parametern wiederholt (aktueller Tool-Aufruf: '{c['name']}') "
                                f"und automatisch gestoppt."
                            )
                        abort_tool_msg = {
                            "role": "tool",
                            "content": abort_content,
                        }
                        messages.append(abort_tool_msg)
                        chat_history.append(abort_tool_msg)

                    if detected_pattern_len == 1:
                        log_auto(f"Loop-Detection: {LOOP_REPEAT_THRESHOLD}x identischer Tool-Call ({tool_names}) – Schleife unterbrochen.")
                    else:
                        log_auto(f"Loop-Detection: Muster der Länge {detected_pattern_len} ({tool_names}) {LOOP_REPEAT_THRESHOLD}x wiederholt – Schleife unterbrochen.")
                    if not visible_text:
                        yield json.dumps({"type": "msg_status", "text": "🔁 Schleife erkannt – gestoppt", "active": False}) + "\n"
                    yield json.dumps({
                        "type": "loop_detected",
                        "count": LOOP_REPEAT_THRESHOLD,
                        "tools": tool_names,
                    }) + "\n"
                    loop_aborted = True
                    break

                if not visible_text:
                    running_labels = list(dict.fromkeys(
                        getattr(active_tool_modules.get(tc.get('function', {}).get('name', '')), "RUNNING_LABEL", "⚙️ Aktion wird ausgeführt…")
                        for tc in assembled_tool_calls
                    ))
                    yield json.dumps({"type": "msg_status", "text": " · ".join(running_labels), "active": True}) + "\n"

                done_labels = []

                for tc in assembled_tool_calls:
                    try:
                        name = tc.get('function', {}).get('name', '')
                        args = tc.get('function', {}).get('arguments', {})
                        if isinstance(args, str):
                            try:
                                args = json.loads(args)
                            except Exception:
                                args = {}
                    except Exception:
                        name = ""
                        args = {}

                    mod = active_tool_modules.get(name)
                    if mod is None:
                        feedback = f"FEHLER: Das Tool '{name}' existiert nicht oder ist in dieser Session deaktiviert."
                        log_tool(name, args, feedback, error=True)
                        tool_msg = {"role": "tool", "content": feedback}
                        messages.append(tool_msg)
                        chat_history.append(tool_msg)
                        done_labels.append("⚠️ Unbekanntes Tool")
                        continue

                    done_label = getattr(mod, "DONE_LABEL", "⚙️ Aktion ausgeführt")
                    detail_fn = getattr(mod, "status_detail", None)
                    detail = detail_fn(args) if detail_fn else getattr(mod, "RUNNING_LABEL", "⚙️ Aktion wird ausgeführt…")
                    tool_id = uuid.uuid4().hex[:8]
                    yield json.dumps({"type": "tool_start", "id": tool_id, "detail": detail}) + "\n"

                    try:
                        feedback = mod.execute(args, tool_ctx)
                        log_tool(name, args, feedback)
                    except Exception as e:
                        feedback = f"FEHLER bei Tool '{name}': {str(e)}"
                        done_label = "⚠️ Tool-Fehler"
                        log_tool(name, args, feedback, error=True)

                    if name == "finish_task":
                        finish_msg = {"role": "tool", "content": str(feedback)}
                        messages.append(finish_msg)
                        chat_history.append(finish_msg)
                        done_labels.append(done_label)
                        if not visible_text:
                            final_status = " · ".join(dict.fromkeys(done_labels))
                            yield json.dumps({"type": "msg_status", "text": final_status, "active": False}) + "\n"
                        yield json.dumps({"type": "system", "html": '<div class="msg-wrapper system-wrapper"><div class="msg system">✅ Auftrag abgeschlossen, erledigte Todos archiviert & Arbeitsdateien bereinigt.</div></div>'}) + "\n"
                        return

                    # Dynamisches Tool-Output-Limit abhängig vom freien Restbudget
                    feedback = truncate_tool_output(str(feedback), current_tokens, selected_ctx)
                    current_tokens += estimate_tokens(feedback)
                    yield json.dumps({"type": "tool_output", "id": tool_id, "output": feedback}) + "\n"

                    done_labels.append(done_label)
                    tool_msg = {"role": "tool", "content": feedback}
                    messages.append(tool_msg)
                    chat_history.append(tool_msg)

                if not visible_text:
                    final_status = " · ".join(dict.fromkeys(done_labels)) if done_labels else "⚙️ Aktion ausgeführt"
                    yield json.dumps({"type": "msg_status", "text": final_status, "active": False}) + "\n"

            if max_steps_enabled and step >= max_steps and not loop_aborted:
                yield json.dumps({"type": "system", "html": f'<div class="msg-wrapper system-wrapper"><div class="msg system">⚠️ Limit von {max_steps} Schritten erreicht. Vorgang zum Schutz pausiert. Bitte gib mir Anweisungen, wie es weitergehen soll.</div></div>'}) + "\n"
                chat_history.append({"role": "user", "content": f"Systemhinweis: Das Limit von {max_steps} autonomen Schritten wurde erreicht und der Vorgang wurde pausiert. Sammle dich kurz, prüfe ob du noch auf dem richtigen Weg bist, und mach – falls ja – beim nächsten Anstoß sauber weiter."})
        finally:
            # Für den nächsten Auftrag die im aktuellen Lauf entfernten Thinking-Tokens aus dem Schätzwert abziehen
            if last_prompt_tokens > 0 and step_thinking_tokens > 0:
                last_prompt_tokens = max(0, last_prompt_tokens - step_thinking_tokens)

    return app.response_class(generate(), mimetype='application/x-ndjson')


def get_reachable_urls(host, port):
    """Ermittelt die erreichbaren Web-UI-Adressen (bei 0.0.0.0 zusätzlich die lokale IP)."""
    if host not in ("0.0.0.0", ""):
        return [f"http://{host}:{port}"]
    urls = [f"http://127.0.0.1:{port}"]
    ip = ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
    except Exception:
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip = ""
    if ip and ip != "127.0.0.1" and not ip.startswith("0."):
        urls.append(f"http://{ip}:{port}")
    return urls


def print_banner(host, port):
    line_width = 59
    urls = get_reachable_urls(host, port)
    title = "== APP INFOS "
    print()
    print(title + "=" * (line_width - len(title)))
    print(f"  Web-UI:    {urls[0]}")
    for extra in urls[1:]:
        print(f"             {extra}")
    print(f"  Ollama:    {OLLAMA_URL}")
    try:
        import update
        if update.check_update_available(timeout=2):
            print("  Update:    🔄 verfügbar (update.py)")
    except Exception:
        pass
    print("=" * line_width)
    print("  Zum Beenden: Strg+C")
    print(flush=True)


if __name__ == '__main__':
    default_host = '0.0.0.0' if os.path.exists('/.dockerenv') else '127.0.0.1'
    host = os.environ.get('APP_HOST', default_host)
    port = get_web_port()
    # Ruhiges Terminal: Flask-Banner aus, Werkzeug-Zugriffslogs nur bei Fehlern
    flask.cli.show_server_banner = lambda *args, **kwargs: None
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    print_banner(host, port)
    app.run(host=host, port=port)
