# -*- coding: utf-8 -*-
"""Tool: run_command
Fuehrt einen Kommandozeilenbefehl auf dem lokalen System aus (Linux, macOS oder Windows).
Nur verfuegbar, wenn use_cmd in der Anfrage gesetzt ist.
"""

import platform
import subprocess
import html as html_lib

_OS_NAMES = {"Windows": "Windows", "Darwin": "macOS", "Linux": "Linux"}
_OS_NAME = _OS_NAMES.get(platform.system(), platform.system() or "dem Betriebssystem")
_SHELL_NAME = "Windows-Befehl (cmd)" if platform.system() == "Windows" else f"{_OS_NAME}-Befehl"

SCHEMA = {
    "type": "function",
    "function": {
        "name": "run_command",
        "description": f"Führt einen Kommandozeilenbefehl unter {_OS_NAME} aus.",
        "parameters": {
            "type": "object",
            "properties": {
                "cmd": {"type": "string", "description": f"Der vollständige {_SHELL_NAME}."}
            },
            "required": ["cmd"]
        }
    }
}

RUNNING_LABEL = "⚙️ Befehl wird ausgeführt…"
DONE_LABEL = "⚙️ Befehl ausgeführt"
CONDITIONAL = "cmd"


def execute(args, ctx):
    cmd = args.get("cmd", "")
    timeout = ctx.get("timeout", 60)
    try:
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0:
            error_msg = f"FEHLER (Exit Code {res.returncode}):\n{res.stderr}"
            return error_msg + (f"\nStandard Output:\n{res.stdout}" if res.stdout else "")
        return (res.stdout + res.stderr) if (res.stdout or res.stderr) else "Erfolgreich ausgeführt ohne Ausgabe."
    except subprocess.TimeoutExpired:
        return f"FEHLER: Der Befehl '{cmd}' hat das Zeitlimit von {timeout} Sekunden überschritten und wurde abgebrochen."
    except Exception as e:
        return f"FEHLER: Systemausnahme beim Ausführen des Befehls: {str(e)}"


def status_detail(args):
    return f"⚙️ Ausführung: {args.get('cmd', '')}"
