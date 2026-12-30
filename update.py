#!/usr/bin/env python3
"""
Updater für Larodos AI Agent.
Lädt nur freigegebene Kern-Dateien (Whitelist) von GitHub herunter,
legt vorher ein Backup an und lässt alle persönlichen Dateien unangetastet.
"""

import ast
import datetime
import getpass
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

REPO = "MrLarodos/larodos_ai_agent"
BRANCH = "main"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COMMIT_FILE = os.path.join(BASE_DIR, ".update_commit")
TOKEN_FILE = os.path.join(BASE_DIR, ".github_token")
USER_AGENT = "larodos-ai-agent-updater"

WHITELIST_FILES = [
    "app.py",
    "ai_call.py",
    "onboarding.py",
    "requirements.txt",
    "start.sh",
    "start.bat",
    "start.command",
    "README.md",
    "update.py",
    "tools/apply_code_changes.py",
    "tools/ask_doc.py",
    "tools/check_js_errors.py",
    "tools/file_content_change.py",
    "tools/finish_task.py",
    "tools/read_file.py",
    "tools/restart_app.sh",
    "tools/run_command.py",
    "tools/save_memory.py",
    "tools/save_rule.py",
    "tools/save_todo.py",
    "tools/save_user_fact.py",
    "tools/search_internet.py",
    "tools/see_image.py",
    "tools/set_automode_on.py",
    "tools/set_reload_frontend.py",
    "tools/suche_im_internet.py",
    "tools/update_scratchpad.py",
    "tools/view_image.py",
]

# Dateien, die nur kopiert werden, wenn sie lokal noch nicht existieren
KEEP_IF_EXISTS = {
    os.path.normpath("app_ui/wallpaper.jpeg"),
}

EXECUTABLE_FILES = {
    "start.sh",
    "start.command",
    "update.py",
    "onboarding.py",
    "tools/restart_app.sh",
}


def build_headers(token: str) -> dict:
    headers = {"User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_commits(token: str) -> tuple[list, str]:
    url = f"https://api.github.com/repos/{REPO}/commits?sha={BRANCH}&per_page=15"
    req = urllib.request.Request(url, headers=build_headers(token))
    with urllib.request.urlopen(req, timeout=20) as resp:
        expiration = resp.headers.get("github-authentication-token-expiration", "").strip()
        data = json.loads(resp.read().decode("utf-8"))
        return data, expiration


def download_zip(dest_path: str, token: str) -> None:
    if token:
        url = f"https://api.github.com/repos/{REPO}/zipball/{BRANCH}"
    else:
        url = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"
    req = urllib.request.Request(url, headers=build_headers(token))
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest_path, "wb") as out:
        shutil.copyfileobj(resp, out)


def read_local_commit() -> str:
    try:
        with open(COMMIT_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def write_local_commit(sha: str) -> None:
    with open(COMMIT_FILE, "w", encoding="utf-8") as f:
        f.write(sha + "\n")


def read_saved_token() -> str:
    try:
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def save_token(token: str) -> None:
    try:
        with open(TOKEN_FILE, "w", encoding="utf-8") as f:
            f.write(token + "\n")
        if os.name != "nt":
            os.chmod(TOKEN_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def delete_saved_token() -> None:
    try:
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
    except OSError:
        pass


def format_expiration(exp_str: str) -> str:
    for fmt in ("%Y-%m-%d %H:%M:%S %Z", "%Y-%m-%d %H:%M:%S %z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            dt = datetime.datetime.strptime(exp_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            now = datetime.datetime.now(datetime.timezone.utc)
            days_left = (dt - now).days
            date_label = dt.strftime("%d.%m.%Y")
            if days_left <= 7:
                return f"{date_label} (noch {max(days_left, 0)} Tage – läuft bald ab!)"
            return f"{date_label} (noch {days_left} Tage)"
        except ValueError:
            continue
    return exp_str


def read_bytes(path: str):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def find_venv_python() -> str:
    candidates = [
        os.path.join(BASE_DIR, ".venv", "bin", "python"),
        os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


def collect_new_commits(commits: list, local_sha: str) -> list:
    if not local_sha:
        return commits[:10]
    new_ones = []
    for c in commits:
        if c.get("sha") == local_sha:
            break
        new_ones.append(c)
    return new_ones


def backup_file(rel_path: str, backup_root: str) -> None:
    src = os.path.join(BASE_DIR, rel_path)
    if not os.path.isfile(src):
        return
    dst = os.path.join(backup_root, rel_path)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def prompt_for_token(prompt_text: str) -> str:
    token = getpass.getpass(prompt_text).strip()
    print()
    return token


def check_update_available(timeout: float = 2) -> bool:
    """Stille Prüfung: True nur, wenn auf GitHub ein neuerer Commit als lokal vorliegt.
    Keine Ausgabe, keine Rückfragen; bei jedem Fehler (offline, Timeout, Auth) -> False."""
    try:
        local_sha = read_local_commit()
        if not local_sha:
            return False
        token = os.environ.get("GITHUB_TOKEN", "").strip() or read_saved_token()
        url = f"https://api.github.com/repos/{REPO}/commits/{BRANCH}"
        headers = build_headers(token)
        headers["Accept"] = "application/vnd.github.sha"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latest_sha = resp.read().decode("utf-8").strip()
        return bool(latest_sha) and len(latest_sha) >= 7 and latest_sha != local_sha
    except Exception:
        return False


def _is_safe_rel(path: str) -> bool:
    norm = os.path.normpath(path)
    return not os.path.isabs(norm) and not norm.startswith("..")


def read_remote_lists(src_root: str) -> tuple[list, set]:
    """Liest WHITELIST_FILES/EXECUTABLE_FILES aus der frisch heruntergeladenen update.py (per ast,
    ohne Code auszuführen) und vereinigt sie mit den lokalen Listen. So greifen neue Dateien
    bereits im ersten Update-Durchlauf. Bei Fehlern gelten die lokalen Listen."""
    files = list(WHITELIST_FILES)
    execs = set(EXECUTABLE_FILES)
    try:
        with open(os.path.join(src_root, "update.py"), "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Name):
                continue
            if target.id == "WHITELIST_FILES":
                for item in ast.literal_eval(node.value):
                    if isinstance(item, str) and _is_safe_rel(item) and item not in files:
                        files.append(item)
            elif target.id == "EXECUTABLE_FILES":
                execs |= {i for i in ast.literal_eval(node.value) if isinstance(i, str) and _is_safe_rel(i)}
    except Exception:
        pass
    return files, execs


def main() -> int:
    force = "--force" in sys.argv
    env_token = os.environ.get("GITHUB_TOKEN", "").strip()
    saved_token = "" if env_token else read_saved_token()
    token = env_token or saved_token
    token_from_file = bool(saved_token)

    print(f"=== Larodos AI Agent Updater ({REPO}@{BRANCH}) ===\n")
    if os.name == "nt":
        print("Hinweis (Windows): Bitte beende eine laufende App vor dem Update.\n")

    # 1. Commits abrufen (bei privatem Repo oder abgelaufenem Token nachfragen)
    commits = None
    expiration = ""
    try:
        commits, expiration = fetch_commits(token)
    except urllib.error.HTTPError as e:
        if e.code == 401 and token:
            print("❌ Access Token ungültig oder abgelaufen.\n")
            if token_from_file:
                delete_saved_token()
            token = prompt_for_token(
                "Neuen GitHub Personal Access Token eingeben (leer zum Abbrechen): "
            )
            if not token:
                print("Abgebrochen.\n")
                return 1
            try:
                commits, expiration = fetch_commits(token)
                save_token(token)
            except urllib.error.HTTPError as e2:
                print(f"❌ Access Token ungültig (HTTP {e2.code}).\n")
                return 1
        elif e.code in (401, 403, 404) and not token:
            print(f"Repository nicht öffentlich erreichbar (HTTP {e.code}).\n")
            token = prompt_for_token(
                "GitHub Personal Access Token eingeben (leer zum Abbrechen): "
            )
            if not token:
                print("Abgebrochen.\n")
                return 1
            try:
                commits, expiration = fetch_commits(token)
                save_token(token)
            except urllib.error.HTTPError as e2:
                print(f"❌ Access Token ungültig oder fehlende Rechte (HTTP {e2.code}).\n")
                return 1
        else:
            print(f"❌ Fehler beim Abruf der Commit-Daten (HTTP {e.code}).\n")
            return 1
    except urllib.error.URLError as e:
        print(f"❌ Netzwerkfehler: {e.reason}\n")
        return 1

    if expiration:
        print(f"🔑 Token gültig bis: {format_expiration(expiration)}\n")

    if not commits:
        print("Keine Commits gefunden.\n")
        return 1

    latest_sha = commits[0].get("sha", "")
    local_sha = read_local_commit()

    if local_sha and local_sha == latest_sha and not force:
        print(f"✅ Bereits auf dem neuesten Stand ({latest_sha[:7]}).\n")
        print("Mit 'python3 update.py --force' kannst du das Update trotzdem erzwingen.\n")
        return 0

    # 2. Changelog anzeigen
    new_commits = collect_new_commits(commits, local_sha)
    print("--- Änderungen (Changelog) ---")
    for c in new_commits:
        sha_short = c.get("sha", "")[:7]
        date_str = c.get("commit", {}).get("committer", {}).get("date", "")[:10]
        msg = c.get("commit", {}).get("message", "").splitlines()[0]
        print(f"  {sha_short}  {date_str}  {msg}")

    # 3. Warnung & Backup-Hinweis
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    backup_rel = os.path.join("archive", f"update_backup_{stamp}")
    backup_dir = os.path.join(BASE_DIR, backup_rel)

    print("\n--- Achtung: Folgende Dateien werden aktualisiert ---")
    for f in WHITELIST_FILES:
        print(f"  - {f}")
    print("  - app_ui/* (eigenes wallpaper.jpeg bleibt erhalten)")
    print(
        "\nFalls du eigene Änderungen an diesen Dateien vorgenommen hast, "
        "werden sie überschrieben.\n"
    )
    print(f"Vorher wird automatisch ein Backup erstellt unter:\n▶ {backup_rel}/\n")
    print(
        "Unangetastet bleiben: *.md (role, rules, soul, user, memory, todos, …), "
        "config.json, avatar/, projects/ sowie eigene Dateien in tools/ "
        "(die mitgelieferten Standard-Tools in tools/ werden über die Whitelist "
        "inkl. Backup aktualisiert)."
    )

    answer = input("\nUpdate jetzt durchführen? [j/N]: ").strip().lower()
    if answer not in ("j", "ja", "y", "yes"):
        print("\nAbgebrochen.\n")
        return 0

    # 4. ZIP herunterladen & entpacken
    req_path = os.path.join(BASE_DIR, "requirements.txt")
    old_req_bytes = read_bytes(req_path)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "repo.zip")
        print("\nLade Archiv von GitHub herunter …")
        try:
            download_zip(zip_path, token)
        except urllib.error.HTTPError as e:
            print(f"\n❌ Download fehlgeschlagen (HTTP {e.code}).\n")
            return 1
        except urllib.error.URLError as e:
            print(f"\n❌ Netzwerkfehler beim Download: {e.reason}\n")
            return 1

        extract_dir = os.path.join(tmp_dir, "extracted")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        entries = [
            os.path.join(extract_dir, d)
            for d in os.listdir(extract_dir)
            if os.path.isdir(os.path.join(extract_dir, d))
        ]
        if not entries:
            print("\n❌ Fehler: Unerwartete Archiv-Struktur.\n")
            return 1
        src_root = entries[0]

        # 5. Zu kopierende Dateien sammeln (Whitelist aus der NEUEN update.py berücksichtigen)
        whitelist, executables = read_remote_lists(src_root)
        new_entries = [f for f in whitelist if f not in WHITELIST_FILES]
        if new_entries:
            print("Neue Dateien in der Whitelist: " + ", ".join(new_entries))
        files_to_copy = []
        for rel in whitelist:
            src = os.path.join(src_root, rel)
            if os.path.isfile(src):
                files_to_copy.append(os.path.normpath(rel))

        src_ui_dir = os.path.join(src_root, "app_ui")
        if os.path.isdir(src_ui_dir):
            for root, _, filenames in os.walk(src_ui_dir):
                for fname in filenames:
                    full_src = os.path.join(root, fname)
                    rel = os.path.normpath(os.path.relpath(full_src, src_root))
                    if rel in KEEP_IF_EXISTS and os.path.exists(os.path.join(BASE_DIR, rel)):
                        print(f"Übersprungen (lokale Datei geschützt): {rel}")
                        continue
                    files_to_copy.append(rel)

        # 6. Backup & Kopieren
        os.makedirs(backup_dir, exist_ok=True)
        for rel in files_to_copy:
            backup_file(rel, backup_dir)
            src = os.path.join(src_root, rel)
            dst = os.path.join(BASE_DIR, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            print(f"Aktualisiert: {rel}")

        # Ausführbar-Rechte unter Linux/macOS setzen
        if os.name != "nt":
            for rel in executables:
                dst = os.path.join(BASE_DIR, rel)
                if os.path.isfile(dst):
                    mode = os.stat(dst).st_mode
                    os.chmod(dst, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    write_local_commit(latest_sha)

    # 7. Abhängigkeiten prüfen
    new_req_bytes = read_bytes(req_path)
    if new_req_bytes is not None and new_req_bytes != old_req_bytes:
        print("\nrequirements.txt wurde geändert – aktualisiere Abhängigkeiten …")
        venv_py = find_venv_python()
        if venv_py:
            res = subprocess.run([venv_py, "-m", "pip", "install", "-r", req_path])
            if res.returncode != 0:
                print("\n❌ pip install meldete einen Fehler – bitte manuell prüfen.")
        else:
            print("\nKeine .venv gefunden – beim nächsten Start über das Startskript werden die Pakete installiert.")

    print(f"\n✅ Update auf {latest_sha[:7]} abgeschlossen.\n")
    print(f"Backup liegt in: {backup_rel}/\n")
    print("🔄 Bitte starte die App jetzt neu, damit alle Änderungen aktiv werden!\n")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        available = check_update_available()
        print("update available" if available else "no update")
        sys.exit(0 if available else 1)
    os.system("cls" if os.name == "nt" else "clear")
    sys.exit(main())
