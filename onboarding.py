#!/usr/bin/env python3
"""Onboarding für Larodos AI Agent (nur Python-Standardbibliothek).

- Migriert alte Einzeldateien (consent.md, name.md, ...) still in config.json.
- Fragt fehlende Setup-Felder interaktiv ab und speichert sie in config.json.
- Beendet sich mit Exit-Code 0, wenn alles vorhanden ist; mit 1 bei Abbruch.
"""

import datetime
import json
import os
import socket
import sys
import urllib.error
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

DEFAULT_OLLAMA_PORT = 11434
DEFAULT_WEB_PORT = 8080
LEGACY_FILES = {
    "consent": "consent.md",
    "name": "name.md",
    "avatar_gender": "avatar_gender.md",
    "username": "username.md",
    "ollama_url": "ollama_url.md",
}

DISCLAIMER = """============================================================
  DISCLAIMER – bitte lesen und zustimmen
============================================================
1. Der Autor übernimmt KEINE Haftung für Schäden, die aus der Nutzung dieses Frameworks entstehen (Datenverlust, Systemveränderungen, Kosten etc.). Nutzung auf eigenes Risiko.

2. Diese KI kann eigenständig Shell-Befehle ausführen, Dateien
   lesen/schreiben und Systemkonfiguration ändern (Auto-Modus).
   Betreibe sie NUR, wenn Du weißt, was Du tust, und sichere
   Deine Daten (Backups), bevor Du sie arbeiten lässt.
"""


# --- config.json ---
def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
        raise ValueError("config.json enthält kein JSON-Objekt")
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        # Defekte Datei nicht stillschweigend überschreiben (UI-Einstellungen gingen verloren)
        print(f"✗ FEHLER: config.json ist nicht lesbar ({e}). Bitte reparieren oder löschen.")
        sys.exit(1)


def save_config(cfg):
    tmp_path = CONFIG_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, CONFIG_FILE)


def has_value(cfg, key):
    value = cfg.get(key)
    if key == "port":
        return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 65535
    return isinstance(value, str) and value.strip() != ""


# --- Migration ---
def first_nonblank_line(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    return line.strip()
    except OSError:
        pass
    return ""


def migrate_legacy(cfg):
    """Übernimmt alte .md-Dateien in cfg. Gibt True zurück, wenn etwas migriert wurde."""
    found = {k: os.path.join(BASE_DIR, fn) for k, fn in LEGACY_FILES.items()
             if os.path.isfile(os.path.join(BASE_DIR, fn))}
    if not found:
        return False
    for key, path in found.items():
        if has_value(cfg, key):
            continue
        value = first_nonblank_line(path)
        if not value:
            continue
        if key == "avatar_gender":
            value = value.lower()
            if value not in ("male", "female"):
                continue
        if key == "ollama_url":
            value = value.rstrip("/")
        cfg[key] = value
    if not has_value(cfg, "port"):
        cfg["port"] = DEFAULT_WEB_PORT
    save_config(cfg)
    for key, path in found.items():
        try:
            os.remove(path)
            print(f"✓ {LEGACY_FILES[key]} nach config.json migriert und gelöscht.")
        except OSError as e:
            print(f"! {LEGACY_FILES[key]} konnte nicht gelöscht werden: {e}")
    return True


# --- Eingabe-Helfer ---
def ask(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\nAbgebrochen.")
        sys.exit(1)


def ask_nonempty(prompt):
    while True:
        value = ask(prompt).strip()
        if value:
            return value


# --- Ports ---
def port_is_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            return s.connect_ex(("127.0.0.1", port)) != 0
        except OSError:
            return True


def find_free_port(start):
    for port in range(start, 65536):
        if port_is_free(port):
            return port
    return start


# --- Onboarding-Schritte ---
def step_consent(cfg):
    print(DISCLAIMER)
    answer = ask("Hast Du das verstanden und stimmst zu? (ja/NEIN zum Abbruch) ").strip().lower()
    if answer not in ("j", "ja"):
        print("Abgebrochen. Keine Zustimmung = kein Start.")
        sys.exit(1)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cfg["consent"] = f"Zustimmung {stamp}"
    save_config(cfg)
    print(f"✓ Zustimmung gespeichert ({stamp})\n")


def step_name(cfg):
    print("Willkommen! Noch ist nicht alles eingerichtet – wir legen los.\n")
    cfg["name"] = ask_nonempty("Wie soll Dein KI-Avatar heißen? ")
    save_config(cfg)
    print(f"✓ Gespeichert: {cfg['name']}\n")


def step_gender(cfg):
    name = cfg.get("name") or "KI"
    while True:
        answer = ask(f"Soll {name} ein männlicher oder weiblicher Avatar sein? (m/w) ").strip().lower()
        if answer == "m":
            cfg["avatar_gender"] = "male"
            break
        if answer == "w":
            cfg["avatar_gender"] = "female"
            break
        print("Bitte m oder w eingeben.")
    save_config(cfg)
    print(f"✓ Gespeichert: {cfg['avatar_gender']}\n")


def step_username(cfg):
    name = cfg.get("name") or "KI"
    cfg["username"] = ask_nonempty(f"Wie soll {name} Dich nennen? ")
    save_config(cfg)
    print(f"✓ Gespeichert: {cfg['username']}\n")


def check_ollama(url):
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=5) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def step_ollama(cfg):
    while True:
        host = ask("Host/URL Deines Ollama-Servers (z.B. localhost): ").strip().rstrip("/")
        if not host:
            continue
        port = ask(f"Port Deines Ollama-Servers (Standard: {DEFAULT_OLLAMA_PORT}): ").strip()
        port = port or str(DEFAULT_OLLAMA_PORT)
        if not port.isdigit():
            print("✗ Ungültiger Port. Bitte erneut versuchen.\n")
            continue
        if not host.lower().startswith(("http://", "https://")):
            host = "http://" + host
        url = f"{host}:{port}"
        print(f"Prüfe, ob Ollama unter {url} läuft ...")
        if check_ollama(url):
            cfg["ollama_url"] = url
            save_config(cfg)
            print(f"✓ Ollama erreichbar. Gespeichert: {url}\n")
            return
        print(f"✗ FEHLER: Ollama ist unter {url} nicht erreichbar. Bitte erneut versuchen.\n")


def step_port(cfg):
    default = find_free_port(DEFAULT_WEB_PORT)
    if default != DEFAULT_WEB_PORT:
        print(f"Port {DEFAULT_WEB_PORT} ist bereits belegt (z.B. andere Instanz). Vorschlag: {default}")
    while True:
        answer = ask(f"Port für die Web-UI (Standard: {default}): ").strip()
        if not answer:
            port = default
        elif answer.isdigit() and 1024 <= int(answer) <= 65535:
            port = int(answer)
        else:
            print("✗ Bitte eine ganze Zahl zwischen 1024 und 65535 eingeben.")
            continue
        if not port_is_free(port):
            print(f"✗ Port {port} ist bereits belegt. Bitte einen anderen wählen.")
            continue
        cfg["port"] = port
        save_config(cfg)
        print(f"✓ Gespeichert: Web-UI-Port {port}\n")
        return


STEPS = (
    ("consent", step_consent),
    ("name", step_name),
    ("avatar_gender", step_gender),
    ("username", step_username),
    ("ollama_url", step_ollama),
    ("port", step_port),
)


def main():
    cfg = load_config()
    migrate_legacy(cfg)
    for key, step in STEPS:
        if not has_value(cfg, key):
            step(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
