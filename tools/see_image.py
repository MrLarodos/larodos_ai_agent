#!/usr/bin/env python3
"""
Skill-Tool: see_image.py  (gebaut am 10.12.2026, v2 mit Auto-Modus)
Ermöglicht der KI, Bilder auf der Platte wirklich visuell zu sehen:
Bild base64 -> Ollama /api/chat.

AUTO-MODUS (Default, effizient):
  1. /api/ps abfragen -> welches Modell ist gerade im VRAM (das Chat-Modell)?
  2. dessen Capabilities via /api/show pruefen -> hat es 'vision'?
  3. ja  -> Anfrage dorthin schicken (Modell ist schon warm, kein VRAM-Thrashing)
  4. nein/kein Modell/Fehler -> Fallback auf FALLBACK_MODEL

Aufruf:
  python3 see_image.py "<bild_pfad>" [eigene Frage]
  python3 see_image.py "<bild_pfad>" --model gemma4:12b "Beschreibe das Bild"
"""
import sys, os, json, base64, requests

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
FALLBACK_MODEL = "gemma4:12b"
DEFAULT_PROMPT = ("Beschreibe dieses Bild so detailliert wie möglich: "
                  "was ist zu sehen, Personen, Kleidung, Pose, Hintergrund, "
                  "Stimmung, Farben, Bildstil. Antworte auf Deutsch.")

def has_vision(model):
    """Prueft via /api/show, ob ein Modell Vision-Capability hat."""
    try:
        r = requests.post(f"{OLLAMA_URL}/api/show", json={"model": model}, timeout=10)
        r.raise_for_status()
        return "vision" in r.json().get("capabilities", [])
    except Exception:
        return False

def loaded_models():
    """Listet Modelle, die aktuell im RAM/VRAM geladen sind (/api/ps)."""
    try:
        r = requests.get(f"{OLLAMA_URL}/api/ps", timeout=10)
        r.raise_for_status()
        return [m.get("name") for m in r.json().get("models", []) if m.get("name")]
    except Exception:
        return []

def pick_model():
    """Auto-Modus: zuerst das aktuell geladene Chat-Modell (wenn vision-faehig),
    sonst Fallback. So wird VRAM-Thrashing vermieden."""
    for name in loaded_models():
        if has_vision(name):
            return name, "auto (aktuell geladenes Chat-Modell)"
    return FALLBACK_MODEL, "fallback (kein vision-faehiges Modell geladen)"

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    path = args[0]
    model, quelle = None, None
    prompt = DEFAULT_PROMPT
    rest = args[1:]
    if "--model" in rest:
        i = rest.index("--model")
        model = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
        quelle = "explizit (--model)"
    if rest:
        prompt = " ".join(rest)
    if not os.path.isfile(path):
        print(f"FEHLER: Datei nicht gefunden: {path}")
        sys.exit(1)
    if model is None:
        model, quelle = pick_model()
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt, "images": [b64]}],
        "stream": False,
        "options": {"temperature": 0.4},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
        r.raise_for_status()
    except Exception as e:
        print(f"FEHLER: Ollama-Anfrage fehlgeschlagen: {e}")
        sys.exit(1)
    text = r.json().get("message", {}).get("content", "").strip()
    if text:
        print(f"--- VISUELLE BESCHREIBUNG (Modell: {model}, Quelle: {quelle}) ---")
        print(text)
    else:
        print("FEHLER: Leere Antwort vom Modell.")
        sys.exit(1)

if __name__ == "__main__":
    main()


SCHEMA = {
    "type": "function",
    "function": {
        "name": "see_image",
        "description": (
            "Laesst ein Vision-Modell (Ollama) ein Bild auf der Platte WIRKLICH visuell "
            "beschreiben. Nutze dies, wenn du ein Bild wirklich sehen musst (nicht nur Metadaten/OCR). "
            "WICHTIG: Dieses Tool ist AUSSCHLIESSLICH fuer Bilddateien auf der Festplatte gedacht – "
            "NIEMALS fuer Bilder, die bereits direkt in der Chat-Nachricht angehaengt sind "
            "(diese siehst du direkt als Modell)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {"type": "string", "description": "Pfad zur Bilddatei."},
                "question": {"type": "string", "description": "Optionale eigene Frage zum Bild."},
                "model": {"type": "string", "description": "Optionales explizites Vision-Modell."}
            },
            "required": ["filepath"]
        }
    }
}

RUNNING_LABEL = "👁️ Bild wird visuell betrachtet…"
DONE_LABEL = "👁️ Bild betrachtet"
CONDITIONAL = None


def execute(args, ctx):
    path = args.get("filepath", "")
    if not path:
        return "FEHLER: 'filepath' ist erforderlich."
    if not os.path.isfile(path):
        return f"FEHLER: Datei nicht gefunden: {path}"
    model = args.get("model")
    prompt = args.get("question") or DEFAULT_PROMPT
    if model is None:
        model, quelle = pick_model()
    else:
        quelle = "explizit"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt, "images": [b64]}],
        "stream": False,
        "options": {"temperature": 0.4},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
        r.raise_for_status()
    except Exception as e:
        return f"FEHLER: Ollama-Anfrage fehlgeschlagen: {e}"
    text = r.json().get("message", {}).get("content", "").strip()
    if text:
        return f"--- VISUELLE BESCHREIBUNG (Modell: {model}, Quelle: {quelle}) ---\n{text}"
    return "FEHLER: Leere Antwort vom Modell."
