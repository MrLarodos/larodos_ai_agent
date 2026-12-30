#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tool: ask_doc (gebaut am 17.12.2026)

Context-Isolations-Tool: Uebergibt ein Dokument + eine konkrete Frage an das
aktuell geladene Ollama-Chat-Modell. Das Modell liest das Dokument in einer
SEPARATEN Session; zurueck kommt NUR die Antwort auf die Frage.
Der Chat-Kontext von der KI wird nicht mit Dokumenteninhalten belastet.

Unterstuetzt: Textdateien (.txt/.md/.py/.json/.csv/.log/...) und PDFs (pdftotext).
"""
import json
import os
import subprocess
import requests

def _read_url_setting():
    """Ollama-URL: OLLAMA_URL-Env > config.json["ollama_url"] > Default."""
    env = os.environ.get("OLLAMA_URL", "").strip()
    if env:
        return env.rstrip("/")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f).get("ollama_url")
        if isinstance(value, str) and value.strip():
            return value.strip().rstrip("/")
    except Exception:
        pass
    return "http://localhost:11434"


OLLAMA_URL = _read_url_setting()
FALLBACK_MODEL = os.environ.get("OLLAMA_DEFAULT_MODEL", "qwen4:latest")
DEFAULT_MAX_CHARS = 60000
CONNECT_TIMEOUT = 10
CHAT_TIMEOUT = 600

SCHEMA = {
    "type": "function",
    "function": {
        "name": "ask_doc",
        "description": (
            "Context-Isolations-Tool: Beantwortet eine konkrete Frage zu einem Dokument "
            "(PDF oder Textdatei) in einer SEPARATEN LLM-Session. Das Dokument wird NICHT "
            "in den Chat-Kontext geladen - es kommt nur die fertige Antwort zurueck. "
            "Bevorzugen, wenn man nur einen Wert/Auszug aus einem grossen Dokument braucht."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {"type": "string", "description": "Pfad zum Dokument (PDF oder Textdatei)."},
                "question": {"type": "string", "description": "Die konkrete Frage an das Dokument."},
                "model": {"type": "string", "description": "Option: explizites Modell. Default: aktuell geladenes Chat-Modell."},
                "max_chars": {"type": "integer", "description": "Option: max. Dokumentzeichen (Default 60000)."}
            },
            "required": ["filepath", "question"]
        }
    }
}

RUNNING_LABEL = "\U0001F4C4 Dokument wird gelesen & Frage beantwortet\u2026"
DONE_LABEL = "\U0001F4C4 Dokument-Frage beantwortet"
CONDITIONAL = None


def _extract_text(path, max_chars):
    ext = os.path.splitext(path)[1].lower()
    text = None
    if ext == ".pdf":
        try:
            r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, timeout=120)
            if r.returncode == 0 and r.stdout.strip():
                text = r.stdout.decode("utf-8", errors="replace")
            else:
                ocr_text = _ocr_pdf(path)
                if ocr_text:
                    text = ocr_text
                else:
                    return None, "PDF ist scan-basiert (kein Textlayer) und OCR ist nicht verfuegbar (tesseract fehlt?)."
        except FileNotFoundError:
            return None, "pdftotext ist nicht installiert - PDF-Unterstuetzung nicht moeglich."
        except Exception as e:
            return None, f"PDF-Konvertierung fehlgeschlagen: {e}"
    else:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except Exception as e:
            return None, f"Datei konnte nicht gelesen werden: {e}"
    if not text or not text.strip():
        return None, "Dokument ist leer oder konnte nicht extrahiert werden."


    if len(text) > max_chars:
        head = int(max_chars * 0.8)
        tail = max_chars - head
        omitted = len(text) - max_chars
        text = text[:head] + f"\n\n[... {omitted} Zeichen gekuerzt ...]\n\n" + text[-tail:]
    return text, None


def _ocr_pdf(path):
    """OCR-Fallback fuer scan-basierte PDFs: pdftoppm (Seiten als PNG) + tesseract (deu+eng)."""
    import shutil
    if not shutil.which("tesseract"):
        return None
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            prefix = os.path.join(tmp, "page")
            r = subprocess.run(["pdftoppm", "-png", "-r", "200", path, prefix],
                               capture_output=True, timeout=300)
            if r.returncode != 0:
                return None
            pages = sorted(f for f in os.listdir(tmp) if f.endswith(".png"))
            parts = []
            for page in pages:
                o = subprocess.run(["tesseract", os.path.join(tmp, page), "-", "-l", "deu+eng"],
                                   capture_output=True, timeout=300)
                if o.returncode == 0 and o.stdout.strip():
                    parts.append(o.stdout.decode("utf-8", errors="replace"))
            return "\n\n".join(parts) if parts else None
    except Exception:
        return None


def _pick_model():
    try:
        r = requests.get(f"{OLLAMA_URL}/api/ps", timeout=CONNECT_TIMEOUT)
        r.raise_for_status()
        names = [m.get("name") for m in r.json().get("models", []) if m.get("name")]
        if names:
            return names[0], "auto (aktuell geladenes Chat-Modell)"
    except Exception:
        pass
    return FALLBACK_MODEL, "fallback"


def execute(args, ctx):
    path = (args.get("filepath") or "").strip()
    question = (args.get("question") or "").strip()
    if not path:
        return "FEHLER: 'filepath' ist erforderlich."
    if not question:
        return "FEHLER: 'question' ist erforderlich."
    if not os.path.isfile(path):
        return f"FEHLER: Datei nicht gefunden: {path}"
    try:
        max_chars = int(args.get("max_chars") or DEFAULT_MAX_CHARS)
    except (TypeError, ValueError):
        max_chars = DEFAULT_MAX_CHARS

    text, err = _extract_text(path, max_chars)
    if err:
        return f"FEHLER: {err}"

    model = (args.get("model") or "").strip()
    if model:
        quelle = "explizit"
    else:
        model, quelle = _pick_model()

    system = ("Du bist ein praeziser Assistent. Beantworte die Frage NUR auf Basis des "
              "bereitgestellten Dokuments. Wenn die Antwort nicht im Dokument steht, sage das klar. "
              "Antwort knapp, konkret und auf Deutsch.")
    user = (f"--- DOKUMENT: {os.path.basename(path)} ---\n{text}\n"
            f"--- ENDE DOKUMENT ---\n\nFRAGE: {question}")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "options": {"temperature": 0.2, "num_ctx": max(8192, len(text) // 2 + 2048)},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=CHAT_TIMEOUT)
        r.raise_for_status()
    except Exception as e:
        return f"FEHLER: Ollama-Anfrage fehlgeschlagen: {e}"

    answer = r.json().get("message", {}).get("content", "").strip()
    if not answer:
        return "FEHLER: Leere Antwort vom Modell."
    return (f"--- ANTWORT (Modell: {model}, Quelle: {quelle}, "
            f"Dokument: {len(text)} Zeichen) ---\n{answer}")


def main():
    """CLI-Einstieg: python3 tools/ask_doc.py <dokument> "<frage>" [--model X] [--max-chars N]"""
    import sys
    argv = sys.argv[1:]
    model, max_chars = None, None
    rest = []
    i = 0
    while i < len(argv):
        if argv[i] == "--model" and i + 1 < len(argv):
            model = argv[i + 1]; i += 2; continue
        if argv[i] == "--max-chars" and i + 1 < len(argv):
            max_chars = argv[i + 1]; i += 2; continue
        rest.append(argv[i]); i += 1
    if len(rest) < 2:
        print(__doc__); sys.exit(1)
    args = {"filepath": rest[0], "question": rest[1]}
    if model: args["model"] = model
    if max_chars: args["max_chars"] = max_chars
    print(execute(args, {}))


if __name__ == "__main__":
    main()
