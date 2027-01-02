#!/usr/bin/env python3
"""
Skill-Tool: see_image.py (v3: Auto-Modus + num_ctx & think aus config.json)
Ermöglicht der KI, Bilder auf der Platte wirklich visuell zu sehen:
Bild base64 -> Ollama /api/chat.

AUTO-MODUS (Default, effizient):
  1. /api/ps abfragen -> welches Modell ist gerade im VRAM (das Chat-Modell)?
  2. dessen Capabilities via /api/show pruefen -> hat es 'vision'?
  3. ja  -> Anfrage dorthin schicken (Modell ist schon warm, kein VRAM-Thrashing)
  4. nein/kein Modell/Fehler -> Fallback auf FALLBACK_MODEL
  5. num_ctx und think_enabled werden dynamisch aus config.json uebernommen,
     damit Ollama den Runner nicht neu initialisiert.

Aufruf:
  python3 see_image.py "<bild_pfad>" [eigene Frage]
  python3 see_image.py "<bild_pfad>" --model gemma4:12b "Beschreibe das Bild"
"""
import sys
import os
import json
import base64
import requests

FALLBACK_MODEL = "gemma4:12b"
DEFAULT_CONTEXT = 32768
DEFAULT_TIMEOUT = 300
DEFAULT_PROMPT = (
    "Beschreibe dieses Bild so detailliert wie möglich: "
    "was ist zu sehen, Personen, Kleidung, Pose, Hintergrund, "
    "Stimmung, Farben, Bildstil. Antworte auf Deutsch."
)


def _read_config():
    """Liest config.json aus dem Projekt-Hauptverzeichnis (Fallback: leeres Dict)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _get_ollama_url(cfg=None):
    """Ollama-URL: OLLAMA_URL-Env > config.json['ollama_url'] > Default."""
    env = os.environ.get("OLLAMA_URL", "").strip()
    if env:
        return env.rstrip("/")
    cfg = cfg if cfg is not None else _read_config()
    value = cfg.get("ollama_url")
    if isinstance(value, str) and value.strip():
        return value.strip().rstrip("/")
    return "http://localhost:11434"


def _get_runtime_options(cfg=None):
    """Liest num_ctx, think_enabled und timeout dynamisch aus config.json."""
    cfg = cfg if cfg is not None else _read_config()
    try:
        num_ctx = max(1024, int(cfg.get("context", DEFAULT_CONTEXT)))
    except (ValueError, TypeError):
        num_ctx = DEFAULT_CONTEXT
    think_enabled = bool(cfg.get("think_enabled", True))
    try:
        timeout = max(30, int(cfg.get("timeout", DEFAULT_TIMEOUT)))
    except (ValueError, TypeError):
        timeout = DEFAULT_TIMEOUT
    return num_ctx, think_enabled, timeout


def get_model_capabilities(model, ollama_url):
    """Prueft via /api/show, ob ein Modell Vision und Thinking unterstuetzt."""
    try:
        r = requests.post(f"{ollama_url}/api/show", json={"model": model}, timeout=10)
        r.raise_for_status()
        info = r.json()
        caps = info.get("capabilities") or []
        supports_vision = "vision" in caps
        supports_thinking = "thinking" in caps
        thinking_meta = info.get("thinking")
        if isinstance(thinking_meta, dict):
            values = thinking_meta.get("values")
            if isinstance(values, list):
                supports_thinking = any(v is not False for v in values)
        return supports_vision, supports_thinking
    except Exception:
        return False, False


def loaded_models(ollama_url):
    """Listet Modelle, die aktuell im RAM/VRAM geladen sind (/api/ps)."""
    try:
        r = requests.get(f"{ollama_url}/api/ps", timeout=10)
        r.raise_for_status()
        return [m.get("name") for m in r.json().get("models", []) if m.get("name")]
    except Exception:
        return []


def pick_model(ollama_url):
    """Auto-Modus: zuerst das aktuell geladene Chat-Modell (wenn vision-faehig),
    sonst Fallback. So wird VRAM-Thrashing vermieden."""
    for name in loaded_models(ollama_url):
        vision, thinking = get_model_capabilities(name, ollama_url)
        if vision:
            return name, "auto (aktuell geladenes Chat-Modell)", thinking
    _, thinking = get_model_capabilities(FALLBACK_MODEL, ollama_url)
    return FALLBACK_MODEL, "fallback (kein vision-faehiges Modell geladen)", thinking


def _analyze_image(path, prompt, explicit_model=None, quelle_override=None):
    """Gemeinsame Kernlogik fuer CLI und Tool-Aufruf."""
    if not path:
        return None, "FEHLER: 'filepath' ist erforderlich."
    if not os.path.isfile(path):
        return None, f"FEHLER: Datei nicht gefunden: {path}"

    cfg = _read_config()
    ollama_url = _get_ollama_url(cfg)
    num_ctx, think_enabled, timeout = _get_runtime_options(cfg)

    if explicit_model is None:
        model, quelle, supports_thinking = pick_model(ollama_url)
    else:
        model = explicit_model
        quelle = quelle_override or "explizit"
        _, supports_thinking = get_model_capabilities(model, ollama_url)

    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt, "images": [b64]}],
        "stream": False,
        "options": {
            "temperature": 0.4,
            "num_ctx": num_ctx,
        },
    }
    if supports_thinking:
        payload["think"] = think_enabled

    try:
        r = requests.post(f"{ollama_url}/api/chat", json=payload, timeout=timeout)
        r.raise_for_status()
    except Exception as e:
        return None, f"FEHLER: Ollama-Anfrage fehlgeschlagen: {e}"

    text = r.json().get("message", {}).get("content", "").strip()
    if text:
        return f"--- VISUELLE BESCHREIBUNG (Modell: {model}, Quelle: {quelle}) ---\n{text}", None
    return None, "FEHLER: Leere Antwort vom Modell."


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

    result, err = _analyze_image(path, prompt, explicit_model=model, quelle_override=quelle)
    if err:
        print(err)
        sys.exit(1)
    print(result)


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

RUNNING_LABEL = "👁️ Bild wird betrachtet…"
DONE_LABEL = "👁️ Bild betrachtet"
CONDITIONAL = None


def execute(args, ctx):
    path = args.get("filepath", "")
    model = args.get("model")
    prompt = args.get("question") or DEFAULT_PROMPT
    result, err = _analyze_image(path, prompt, explicit_model=model)
    return err if err else result
