#!/usr/bin/env python3
"""Zentrale Schnittstelle für alle Ollama-KI-Aufrufe von der KI."""

import json
import os
import time
import requests

# --- Zentrale Ollama-Konfiguration ---
def _read_url_setting():
    """Ollama-URL: OLLAMA_URL-Env > config.json["ollama_url"] > Default."""
    env = os.environ.get("OLLAMA_URL", "").strip()
    if env:
        return env.rstrip("/")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f).get("ollama_url")
        if isinstance(value, str) and value.strip():
            return value.strip().rstrip("/")
    except Exception:
        pass
    return "http://localhost:11434"

OLLAMA_URL = _read_url_setting()
DEFAULT_MODEL = os.environ.get("OLLAMA_DEFAULT_MODEL", "qwen4:latest")
DEFAULT_CONTEXT = 32768
DEFAULT_TEMPERATURE = 0.3
DEFAULT_TOP_P = 0.9
DEFAULT_API_TIMEOUT = 10      # Sekunden für /api/tags und /api/show
DEFAULT_CHAT_TIMEOUT = 600    # Read-Timeout (Sekunden) für /api/chat-Streams
CONNECT_TIMEOUT = 10          # Connect-Timeout (Sekunden)

RETRYABLE_STATUS_CODES = {429, 502, 503, 504}
CHAT_RETRY_DELAYS = (5, 10, 20, 40)
API_RETRY_DELAYS = (2, 5, 10)
MAX_RETRY_AFTER = 120

THINKING_FALLBACK_KEYWORDS = ("qwen", "gemma", "deepseek", "think", "reason")

# --- Repetitions-Loop-Erkennung (Thinking / Content) ---
REPEAT_MIN_BLOCK = 150        # Mindestlänge eines sich wiederholenden Blocks (Zeichen)
REPEAT_MAX_BLOCK = 2500       # Maximale Länge eines sich wiederholenden Blocks (Zeichen)
REPEAT_COUNT = 3              # So oft muss der Block direkt hintereinander vorkommen
REPEAT_WINDOW = 8000          # Es werden nur die letzten N Zeichen geprüft
REPEAT_CHECK_INTERVAL = 200   # Prüfung erst nach je ~N neuen Zeichen


def _detect_repetition(text, min_len=REPEAT_MIN_BLOCK, max_len=REPEAT_MAX_BLOCK,
                       repeats=REPEAT_COUNT, window=REPEAT_WINDOW):
    """True, wenn das Ende von text aus einem Block (min_len..max_len Zeichen) besteht,
    der `repeats`x direkt hintereinander exakt wiederholt wurde."""
    tail = text[-window:] if len(text) > window else text
    n = len(tail)
    for p in range(min_len, min(max_len, n // repeats) + 1):
        if tail[n - 1] != tail[n - 1 - p]:
            continue
        block = tail[n - p:]
        if all(tail[n - (i + 1) * p:n - i * p] == block for i in range(1, repeats)):
            return True
    return False


def _get_retry_delay(response, default_delay):
    """Liest optionalen Retry-After-Header (Sekunden), sonst Fallback auf default_delay."""
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return max(1, min(int(float(retry_after.strip())), MAX_RETRY_AFTER))
            except (ValueError, TypeError):
                pass
    return default_delay


def _request_with_retry(method, url, retry_delays=API_RETRY_DELAYS, **kwargs):
    """Führt einen HTTP-Request mit Retry bei 429/502/503/504 und Verbindungsfehlern aus."""
    for attempt in range(len(retry_delays) + 1):
        try:
            r = requests.request(method, url, **kwargs)
            if r.status_code in RETRYABLE_STATUS_CODES and attempt < len(retry_delays):
                delay = _get_retry_delay(r, retry_delays[attempt])
                r.close()
                time.sleep(delay)
                continue
            r.raise_for_status()
            return r
        except requests.exceptions.ConnectionError:
            if attempt < len(retry_delays):
                time.sleep(retry_delays[attempt])
                continue
            raise


def _get_config():
    return {
        "ollama_url": OLLAMA_URL,
        "default_model": DEFAULT_MODEL,
        "default_context": DEFAULT_CONTEXT,
        "default_temperature": DEFAULT_TEMPERATURE,
        "default_top_p": DEFAULT_TOP_P,
        "default_chat_timeout": DEFAULT_CHAT_TIMEOUT,
    }


def _get_models():
    try:
        r = _request_with_retry(
            "GET",
            f"{OLLAMA_URL}/api/tags",
            timeout=(CONNECT_TIMEOUT, DEFAULT_API_TIMEOUT),
        )
        return r.json()
    except Exception:
        return {"models": []}


def _get_model_info(model):
    model = (model or "").strip()
    if not model:
        return {"supports_thinking": False}
    try:
        r = _request_with_retry(
            "POST",
            f"{OLLAMA_URL}/api/show",
            json={"model": model},
            timeout=(CONNECT_TIMEOUT, DEFAULT_API_TIMEOUT),
        )
        info = r.json()
        caps = info.get("capabilities") or []
        supports = "thinking" in caps

        thinking_meta = info.get("thinking")
        if isinstance(thinking_meta, dict):
            values = thinking_meta.get("values")
            if isinstance(values, list):
                supports = any(v is not False for v in values)

        context_length = None
        model_info = info.get("model_info")
        if isinstance(model_info, dict):
            for key, value in model_info.items():
                if (
                    key.endswith(".context_length")
                    and isinstance(value, int)
                    and not isinstance(value, bool)
                    and value > 0
                ):
                    context_length = value
                    break

        return {
            "supports_thinking": supports,
            "capabilities": caps,
            "thinking": thinking_meta,
            "context_length": context_length,
        }
    except Exception:
        low = model.lower()
        fallback = any(k in low for k in THINKING_FALLBACK_KEYWORDS)
        return {"supports_thinking": fallback, "fallback": True, "context_length": None}


def _stream_chat(
    messages,
    model=None,
    tools=None,
    context=None,
    temperature=None,
    top_p=None,
    think=None,
    think_supported=False,
    has_images=None,
    timeout=None,
):
    selected_model = (model or "").strip() or DEFAULT_MODEL
    try:
        num_ctx = int(context) if context is not None else DEFAULT_CONTEXT
    except (ValueError, TypeError):
        num_ctx = DEFAULT_CONTEXT
    try:
        temp = float(temperature) if temperature is not None else DEFAULT_TEMPERATURE
    except (ValueError, TypeError):
        temp = DEFAULT_TEMPERATURE
    try:
        top_p_val = float(top_p) if top_p is not None else DEFAULT_TOP_P
    except (ValueError, TypeError):
        top_p_val = DEFAULT_TOP_P
    try:
        read_timeout = max(30, int(timeout)) if timeout is not None else DEFAULT_CHAT_TIMEOUT
    except (ValueError, TypeError):
        read_timeout = DEFAULT_CHAT_TIMEOUT

    if has_images is None:
        has_images = any(bool(m.get("images")) for m in (messages or []))

    payload = {
        "model": selected_model,
        "messages": messages,
        "stream": True,
        "options": {
            "num_ctx": num_ctx,
            "temperature": temp,
            "top_p": top_p_val,
        },
    }
    if tools:
        payload["tools"] = tools
    if think_supported and think is not None:
        payload["think"] = bool(think)

    for attempt in range(len(CHAT_RETRY_DELAYS) + 1):
        stream_started = False
        try:
            with requests.post(
                f"{OLLAMA_URL}/api/chat",
                json=payload,
                stream=True,
                timeout=(CONNECT_TIMEOUT, read_timeout),
            ) as r:
                if r.status_code in RETRYABLE_STATUS_CODES and attempt < len(CHAT_RETRY_DELAYS):
                    delay = _get_retry_delay(r, CHAT_RETRY_DELAYS[attempt])
                    yield {
                        "type": "status",
                        "message": f"Server ausgelastet (HTTP {r.status_code}), neuer Versuch in {delay} s ({attempt + 1}/{len(CHAT_RETRY_DELAYS)}) …",
                    }
                    time.sleep(delay)
                    continue

                r.raise_for_status()
                stream_started = True
                yield {"type": "started"}

                full_content = ""
                full_thinking = ""
                assembled_tool_calls = []

                stream_start = None
                live_tokens = 0
                last_tps_emit = 0.0
                exact_tps = None
                eval_count = 0
                eval_duration_s = None
                prompt_eval_count = 0
                checked_thinking_len = 0
                checked_content_len = 0

                for line in r.iter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                        msg = chunk.get("message", {})

                        thinking_chunk = msg.get("thinking", "")
                        if thinking_chunk:
                            full_thinking += thinking_chunk
                            yield {"type": "thinking", "text": thinking_chunk}
                            if len(full_thinking) - checked_thinking_len >= REPEAT_CHECK_INTERVAL:
                                checked_thinking_len = len(full_thinking)
                                if _detect_repetition(full_thinking):
                                    yield {"type": "repetition_loop", "source": "thinking"}
                                    return  # verlässt den with-Block -> Verbindung wird geschlossen

                        text = msg.get("content", "")
                        if text:
                            full_content += text
                            yield {"type": "token", "text": text}
                            if len(full_content) - checked_content_len >= REPEAT_CHECK_INTERVAL:
                                checked_content_len = len(full_content)
                                if _detect_repetition(full_content):
                                    yield {"type": "repetition_loop", "source": "content"}
                                    return  # verlässt den with-Block -> Verbindung wird geschlossen

                        if thinking_chunk or text:
                            now = time.perf_counter()
                            if stream_start is None:
                                stream_start = now
                                last_tps_emit = now
                            live_tokens += 1
                            elapsed = now - stream_start
                            if elapsed >= 0.25 and (now - last_tps_emit) >= 0.3:
                                last_tps_emit = now
                                yield {
                                    "type": "stats",
                                    "tps": round(live_tokens / elapsed, 1),
                                    "tokens": live_tokens,
                                    "final": False,
                                }

                        if "tool_calls" in msg:
                            for idx, tc in enumerate(msg["tool_calls"]):
                                fn = tc.get("function", {})
                                if idx >= len(assembled_tool_calls):
                                    assembled_tool_calls.append(
                                        {"function": {"name": fn.get("name", ""), "arguments": {}}}
                                    )
                                elif fn.get("name") and not assembled_tool_calls[idx]["function"]["name"]:
                                    assembled_tool_calls[idx]["function"]["name"] = fn.get("name", "")

                                new_args = fn.get("arguments", {})
                                if isinstance(new_args, str):
                                    try:
                                        new_args = json.loads(new_args)
                                    except Exception:
                                        new_args = {}
                                if isinstance(new_args, dict):
                                    assembled_tool_calls[idx]["function"]["arguments"].update(new_args)

                        if chunk.get("done"):
                            eval_count = chunk.get("eval_count") or 0
                            eval_duration = chunk.get("eval_duration") or 0
                            prompt_eval_count = chunk.get("prompt_eval_count") or 0
                            if eval_count and eval_duration:
                                eval_duration_s = round(eval_duration / 1_000_000_000, 2)
                                exact_tps = round(eval_count / (eval_duration / 1_000_000_000), 1)
                    except Exception:
                        pass

                final_message = {"role": "assistant", "content": full_content}
                if full_thinking:
                    final_message["thinking"] = full_thinking
                if assembled_tool_calls:
                    final_message["tool_calls"] = assembled_tool_calls

                yield {
                    "type": "done",
                    "content": full_content,
                    "thinking": full_thinking,
                    "tool_calls": assembled_tool_calls,
                    "message": final_message,
                    "stats": {
                        "tps": exact_tps,
                        "tokens": eval_count,
                        "duration_s": eval_duration_s,
                        "prompt_tokens": prompt_eval_count,
                        "final": True,
                    },
                }
                return
        except requests.exceptions.ConnectionError as e:
            if not stream_started and attempt < len(CHAT_RETRY_DELAYS):
                delay = CHAT_RETRY_DELAYS[attempt]
                yield {
                    "type": "status",
                    "message": f"Verbindungsfehler zum Modell-Server, neuer Versuch in {delay} s ({attempt + 1}/{len(CHAT_RETRY_DELAYS)}) …",
                }
                time.sleep(delay)
                continue
            yield {
                "type": "error",
                "message": f"API Fehler: {e}",
            }
            return
        except Exception as e:
            if "400" in str(e) and has_images:
                yield {
                    "type": "error",
                    "message": "Fehler: Dieses Modell unterstützt leider keine Bilder.",
                }
            else:
                yield {
                    "type": "error",
                    "message": f"API Fehler: {e}",
                }
            return


def call_ai(action="chat", **kwargs):
    """Einheitlicher Einstiegspunkt für alle KI-/Ollama-Aufrufe.

    Unterstützte Aktionen:
      - "config":     Liefert die zentrale Standard-Konfiguration.
      - "models":     Ruft verfügbare Modelle von Ollama (/api/tags) ab.
      - "model_info": Prüft Fähigkeiten/Thinking-Support eines Modells (/api/show).
      - "chat":       Startet einen Streaming-Chat-Aufruf (/api/chat) und gibt einen Event-Generator zurück.
    """
    if action == "config":
        return _get_config()
    if action == "models":
        return _get_models()
    if action == "model_info":
        return _get_model_info(kwargs.get("model", ""))
    if action == "chat":
        return _stream_chat(
            messages=kwargs.get("messages", []),
            model=kwargs.get("model"),
            tools=kwargs.get("tools"),
            context=kwargs.get("context"),
            temperature=kwargs.get("temperature"),
            top_p=kwargs.get("top_p"),
            think=kwargs.get("think"),
            think_supported=bool(kwargs.get("think_supported", False)),
            has_images=kwargs.get("has_images"),
            timeout=kwargs.get("timeout"),
        )
    raise ValueError(f"Unbekannte ai_call Aktion: {action}")
