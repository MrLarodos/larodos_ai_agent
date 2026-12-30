# Projekt: avatar_gen – Avatar-Zustands-Generator

## Was dieses Script macht

`avatar_gen.py` erzeugt aus **einem Basis-Avatarbild** (`input/avatar_base.png`) automatisch
alle Zustands-Avatare (neutral, happy, thinking, coding, sleeping, … – insgesamt 46 Zustände),
die das Framework für die visuelle Rückmeldung der KI nutzt.

**Technik:**
- **ComfyUI** als Backend für die Bildgenerierung (läuft lokal auf `http://127.0.0.1:8188`)
- **Qwen-Image 2.1** als Diffusionsmodell (int8-quantisierte Varianten), inkl. eigener
  Custom-Node `TextEncodeQwenImage21` für die Bild-zu-Bild-Prompts
- Das Script startet ComfyUI selbst (`COMFY_DIR`), überwacht dauerhaft den
  Ausgabe-Ordner `avatar/` und generiert nur die Bilder, die fehlen (Strg+C beendet,
  danach wird ComfyUI sauber heruntergefahren, um VRAM freizugeben)

## Voraussetzungen (muss der Nutzer selbst einrichten!)

1. **ComfyUI-Installation** – Pfad in `avatar_gen.py` oben anpassen:
   ```python
   COMFY_DIR = "ComfyUI"   # -> Deinen ComfyUI-Wurzelordner eintragen
   ```
2. **Qwen-Modelle** in Deiner ComfyUI-Installation bereitstellen
   (Namen müssen zu `build_workflow()` passen, oder dort angepasst werden):
   - `qwen3vl_8b_int8_convrot.safetensors` (CLIP)
   - `qwen_image_2.1_vae_bf16.safetensors` (VAE)
   - `qwen_image_2.1_int8_convrot.safetensors` (UNET)
3. **Custom-Node** `TextEncodeQwenImage21` in ComfyUI installiert
   (Qwen-Image-Wrapper-Node Deiner ComfyUI-Umgebung)
4. **Python-Abhängigkeiten:** `requests` (`pip install requests`)
5. **Basis-Avatarbild:** ein PNG als `input/avatar_base.png` ablegen –
   dieses Bild bestimmt den Look aller generierten Zustände

## Anpassung durch den Nutzer

- `COMFY_DIR`, `COMFY_URL`, `INPUT_IMAGE_PATH`, `OUTPUT_DIR` oben im Script
  an die eigene Umgebung anpassen
- Die `STATE_PROMPTS`-Prompts (pro Zustand ein Prompt) frei anpassen –
  sie beschreiben Mimik, Kopfhaltung, Handgesten und Symbol-Props
- Das Framework erwartet die fertigen Bilder je nach Auswahl im Onboarding
  (gespeichert als `avatar_gender` in `config.json`) als `avatar/avatar_male/<zustand>.png`
  oder `avatar/avatar_female/<zustand>.png` und zeigt sie passend zum
  aktuellen Zustand der KI an
- Neu generierte Bilder landen im Ausgabe-Ordner `projects/avatar_gen/avatar/`
  und müssen anschließend in den passenden Unterordner kopiert werden

## Hinweise / Learned Facts

- Qwen-Bildgenerierung ignoriert Props (Hände/Objekte) fast immer, solange keine
  Overweight-Notation (`(etwas:1.4-1.5)`) und keine starken Mimik-Adjektive
  ("huge", "wide open", "squeezed shut") verwendet werden.
- Schwache Prompts brauchen: Overweight auf den Gesamtausdruck + Props mit höherem
  Gewicht + symbolische Props (Zzz, Fragezeichen, Regenwolke) als Ausdrucksverstärker.
- Der Prompt-Baustil `(Beschreibung:Gewicht)` steuert die Stärke einzelner
  Bildelemente; Gewichte ~1.3–1.5 haben durchschlagende Wirkung.
