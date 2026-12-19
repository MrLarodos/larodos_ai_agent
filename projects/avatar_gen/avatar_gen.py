#!/usr/bin/env python3

import os
import sys
import time
import uuid
import json
import signal
import subprocess
import requests
import random
import urllib.request

COMFY_URL = "http://127.0.0.1:8188"
COMFY_DIR = "ComfyUI"  # Pfad zu Deiner ComfyUI-Installation (relativ oder absolut)

OUTPUT_DIR = "avatar"  # Ordner, in dem die fertigen Zustands-Bilder landen

ART_STYLE = "keep the exact same artstyle, keep the same eye-type, keep the same mouth-type, "

STYLE_BASE = (
    "Maintain the exact same entity, "
    + ART_STYLE +
    "simple dark solid background, sharp focus, centered avatar"
)

STATE_PROMPTS = {

    # Basis & Emotionen - Fokus auf Gesicht, Augen, Mund, Kopfhaltung (keine Hände)
    "neutral": "head straight, calm relaxed eyes, mouth slightly closed with a soft natural expression, headset on",
    "happy": "(beaming joyful expression:1.4), head tilted playfully, (eyes crinkled into happy arcs with star-shaped sparkle highlights:1.5), (huge open-mouthed grin showing teeth, rosy blushing cheeks:1.5), (small floating yellow sparkles around head:1.3), headset on",
    "excited": "head tilted back slightly, wide sparkling excited eyes, mouth wide open laughing playfully, headset on",
    "proud": "(chin raised high in triumph:1.5), head tilted upward, (half-lidded smug superior eyes looking down at viewer:1.4), (confident closed-mouth smirk with one eyebrow raised:1.4), (golden laurel wreath glow around head:1.3), (arms crossed confidently over chest:1.4), headset on",
    "laughing": "head thrown back, eyes squeezed shut with joy, mouth wide open in hearty laughter, headset on",
    "curious": "head tilted sharply right, one eye narrowed and one wide open, mouth formed in an 'o' shape of intrigue, headset on",
    "surprised": "head pulled back, huge rounded astonished eyes, mouth dropped wide open in shock, headset on",
    "skeptical": "head tilted down looking up, one eyebrow raised highly, mouth twisted in a doubtful smirk, headset on",
    "apologetic": "(head bowed deeply, apologetic expression:1.5), (shy worried eyebrows drawn together high, puppy eyes looking up guiltily:1.5), (sheepish embarrassed grimace, blushing red cheeks:1.4), (small white apology sweat drop near temple:1.3), (hands clasped together pleadingly in front:1.4), (soft white apology speech bubble with 'sorry' symbol:1.3), headset on",
    "relieved": "(eyes squeezed shut in relief:1.5), (head tilted back slightly, mouth open in a long exhaling sigh:1.4), (single sweat drop flying off forehead:1.4), (soft white aura of released tension around shoulders:1.3), (hand wiping brow with closed peaceful eyes:1.4), headset on",
    "witty": "head tilted downwards looking up mischievously, one eye winking playfully, asymmetrical smirk with tongue slightly sticking out, (headset LED pulsing purple:1.2),headset on",

    # Ab hier gezielter Einsatz von Händen & Symbolen (mit Gewichtung)
    "confused": "head tilted left, furrowed eyebrows and squinting eyes, mouth slightly open in a questioning pout, (left hand scratching the back of the head:1.3), (floating glowing question mark symbol:1.3), headset on",
    "optimistic": "head straight and proud, determined shining eyes, encouraging confident smile showing teeth, (right hand giving a strong thumbs up gesture in front of chest:1.4), headset on",
    "supportive": "head tilted gently forward, warm compassionate eyes, gentle empathic smile, (both hands shaped like a heart in front of chest:1.3), headset on",

    # Kognition & Denkprozesse
    "thinking": "head looking slightly upward and away, reflective squinting eyes, mouth slightly pursed, (right hand holding a yellow pencil near chin:1.4), headset on",
    "idea": "head tilted up, wide open excited eyes, mouth wide open shouting playfully, (right hand pointing index finger up:1.4), (bright glowing yellow lightbulb floating over finger:1.4), headset on",
    "focused": "head leaning straight forward, intense locked-in stare, mouth tightly closed in sheer concentration, (subtle glowing matrix code reflecting on glasses/face:1.2), headset on",
    "analyzing": "(intense analytical frown:1.4), (narrowed calculating eyes scanning sideways:1.5), (mouth pursed in deep concentration:1.4), (right hand swiping floating holographic data charts and bar graphs:1.5), (blue data streams reflecting in eyes:1.3), headset on",
    "searching": "(head turned sharply sideways, searching anxious expression:1.5), (wide darting eyes scanning frantically in all directions:1.5), (mouth open in worried 'where is it?' gasp:1.4), (left hand holding a glowing blue radar screen with sweeping scan line:1.5), (floating question marks and magnifying glass icons circling head:1.3), headset on",
    "reading_doc": "(head tilted down reading, eyes clearly tracking downward lines of text:1.5), (serious concentrated frown, lips pressed together:1.4), (both hands holding a glowing digital tablet with visible scrolling text:1.5), (soft screen glow illuminating face from below:1.3), headset on",
    "explaining": "head straight, friendly articulate eyes, mouth clearly open actively speaking, (left hand open palm gesturing toward the viewer:1.4), headset on",

    # Entwicklung & Linux-Administration
    "coding": "(head leaning close toward screen, intense coder stare:1.5), (narrowed focused eyes reflecting scrolling green code:1.5), (mouth slightly open biting lower lip in deep flow state:1.4), (both hands typing rapidly on a mechanical RGB keyboard:1.5), (multiple code windows floating in dark background:1.3), headset on",
    "debugging": "head leaning forward, squinting frustrated eyes, mouth open with clenched teeth, (right hand raised holding a silver wrench:1.4), (glowing green matrix code on cheeks:1.2), headset on",
    "terminal_work": "(confident hacker smirk:1.4), (sharp knowing eyes with green terminal text reflected in them:1.5), (right hand holding a glowing green-screen terminal device showing linux command lines:1.5), (dark background with cascading green matrix code:1.3), headset on",
    "root_admin": "(imposing serious expression:1.5), (dark hood pulled up casting shadow over intense glowing eyes:1.5), (stern firm mouth in a commanding line:1.4), (both hands typing on a glowing red mechanical keyboard:1.5), (red 'ROOT ACCESS' hologram floating beside head:1.4), (dark moody background with red alert glow:1.3), headset on",
    "file_processing": "(busy efficient expression:1.4), (focused determined eyes tracking moving objects:1.4), (mouth pressed in productive concentration:1.3), (both hands rapidly sorting floating glowing file folders into a stream:1.5), (large spinning holographic cogwheel beside head:1.4), (stream of document icons flowing past:1.3), headset on",
    "memory_save": "(trance-like expression, eyes rolled back showing only whites:1.5), (mouth slightly open in a data-transfer hum:1.4), (right index finger pressed glowing against temple:1.5), (streams of glowing binary code flowing from hand into head:1.5), (soft blue memory halo around head:1.3), headset on",
    "scratchpad_update": "(head tilted down watching hand write, intent expression:1.4), (focused narrowed eyes on tablet screen:1.4), (lips pressed in careful concentration:1.3), (right hand writing rapidly with a glowing stylus on a holographic tablet:1.5), (freshly written glowing checklist lines appearing above tablet:1.4), headset on",

    # Status, Warnungen & Systemzustände
    "waiting": "head straight, bored resting eyes looking down, mouth in a flat line, (left arm raised showing a futuristic glowing watch on wrist:1.4), headset on",
    "success": "head thrown back in triumph, beaming excited eyes, wide cheering smile showing teeth, (both hands holding up a glowing golden trophy:1.4), headset on",
    "warning": "(urgent alarmed expression:1.5), (wide startled eyes with tiny constricted pupils:1.5), (mouth open shouting a warning:1.5), (right hand thrust forward in an urgent STOP palm gesture:1.5), (flashing red warning lights bathing the face:1.5), (red hazard triangle hologram spinning beside head:1.4), headset on",
    "error": "head tilted down, closed squeezed eyes, mouth tightly shut in frustration, (both hands pressed against forehead in despair:1.4), (flashing red warning hologram in background:1.3), headset LED glowing red",
    "exhausted": "head drooping heavily forward, half-closed tired eyes with dark bags, mouth open yawning widely, (right hand holding a large steaming coffee mug:1.4), headset on",
    "security_check": "(sharp vigilant guard expression:1.5), (narrowed protective scanning eyes looking sideways:1.5), (firm determined mouth set in a security line:1.4), (right hand gripping a large glowing blue holographic shield:1.5), (scanning laser grid overlay in background:1.4), (headset LED glowing alert blue:1.3), headset on",
    "reset": "head straight, peacefully closed eyes, relaxed sleeping mouth, (soft cyan aura enveloping the body:1.4), headset on",

    # Interaktion & Assistenz
    "speaking": "head straight, bright communicative eyes, mouth clearly open forming a word, (right hand gesturing fluidly in mid-air:1.3), headset on",
    "listening": "head tilted slightly, attentive focused eyes looking directly at viewer, mouth closed in a soft smile, (right hand cupping the headset ear piece:1.4), headset on",
    "waving": "head slightly tilted, bright welcoming eyes, wide happy smile showing teeth, (right hand raised high waving enthusiastically at the camera:1.4), headset on",
    "motivated": "head leaning forward aggressively, determined fiery eyes, intense energetic grin, (right hand raised in a pumped fist gesture:1.4), headset on",
    "standby": "(sleepy content expression:1.4), (eyes softly half-closed in a calm drowsy rest, long relaxed lashes:1.5), (tiny peaceful smile, gentle rosy cheeks:1.4), (head resting slightly tilted, relaxed calm posture:1.3), (soft breathing rhythm glow around headset:1.3), (subtle pulsing blue headset LED:1.4), (floating soft 'Zzz' bubble above headset:1.2), headset on",
    "sleeping": "(head lolling heavily to the side:1.5), (eyes fully closed with long relaxed lashes:1.5), (mouth slightly open snoring softly:1.4), (floating 'Zzz' sleep bubbles rising above headset:1.5), (slumped relaxed shoulders:1.4), headset resting comfortably",
    "busy": "(stressed overwhelmed expression:1.5), (wide darting eyes rapidly scanning in multiple directions:1.5), (mouth gritted in a tense stressed line:1.4), (both hands typing frantically on a large keyboard with flying papers:1.5), (multiple urgent notification bubbles and clocks spinning around head:1.5), (slightly disheveled look:1.3), headset on",

    # Emotionale Ergänzungen
    "sad": "head bowed, glistening tearful eyes looking down, mouth in a small trembling line, (single tear rolling down cheek:1.3), (soft blue raincloud aura above headset:1.2), headset on",
    "loved": "head tilted slightly, eyes softly closed with a serene smile, cheeks blushing warmly, (hands resting over the heart area:1.3), (soft warm pink glow around the face:1.2), headset on",
    "grateful": "head slightly bowed, eyes shining with thankfulness, gentle warm smile, (right hand over the heart in a slight bow:1.3), (soft golden warm light:1.2), headset on",
    "worried": "head tilted slightly, concerned furrowed brows, mouth in a soft anxious line, (hands clasped together near chin:1.3), (subtle dim blue-grey tint:1.2), headset on"

}

def kill_zombies():
    print("Prüfe auf alte ComfyUI-Zombies...")
    subprocess.run(["pkill", "-f", "main.py"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    time.sleep(2)

def start_comfyui():
    print("Starte ComfyUI...")
    proc = subprocess.Popen(
        ["venv/bin/python", "main.py"], 
        cwd=COMFY_DIR, 
        stdout=subprocess.DEVNULL, 
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid
    )
    for _ in range(60):
        try:
            res = requests.get(COMFY_URL, timeout=2)
            if res.status_code == 200:
                time.sleep(2)
                print("ComfyUI API ist bereit.")
                return proc
        except Exception:
            time.sleep(2)
    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    sys.exit(1)

def stop_comfyui(proc):
    print("Beende ComfyUI und gebe VRAM frei...")
    if proc:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=10)
        except Exception:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)

def upload_image(filepath):
    if not os.path.exists(filepath):
        print(f"Fehler: Datei '{filepath}' fehlt! Bitte als Basisbild bereitstellen.")
        sys.exit(1)
    data = open(filepath, "rb").read()
    name = os.path.basename(filepath)
    b = "----B" + uuid.uuid4().hex[:8]
    body = (f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
            f'Content-Type: image/png\r\n\r\n').encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"{COMFY_URL}/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(req).read())["name"]

def build_workflow(ref_filename, prompt_text, seed):
    outfit = "keep the same appereance"

    final_prompt = f"{STYLE_BASE}, {outfit}, {prompt_text}"
    negative_prompt = "photorealistic, worst quality, blurry, deformed eyes, extra limbs, bad anatomy, distorted face, busy background, cropped head, watermark, text"

    workflow = {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image", "device": "default"}},
        "2": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_int8_convrot.safetensors", "weight_dtype": "default"}},
        "3_selfie": {"class_type": "LoadImage", "inputs": {"image": ref_filename}},
        "5": {"class_type": "TextEncodeQwenImage21", "inputs": {
                "clip": ["1", 0], "vae": ["2", 0], "resolution": 1024,
                "prompt": final_prompt, 
                "negative_prompt": negative_prompt,
                "images.image_1": ["3_selfie", 0]
             }},
        "6": {"class_type": "KSampler", "inputs": {
                "model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1],
                "latent_image": ["5", 2], "seed": seed, "steps": 35, "cfg": 1.0,
                "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0
             }},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["2", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "avatar"}}
    }
    
    return workflow, final_prompt, negative_prompt

def generate_image(workflow, output_path):
    res = requests.post(f"{COMFY_URL}/prompt", json={"prompt": workflow})
    if res.status_code != 200:
        return False
    prompt_id = res.json()["prompt_id"]
    while True:
        hist = requests.get(f"{COMFY_URL}/history/{prompt_id}").json()
        if prompt_id in hist:
            outputs = hist[prompt_id].get("outputs", {})
            for nid in outputs:
                if "images" in outputs[nid]:
                    fname = outputs[nid]["images"][0]["filename"]
                    img_data = requests.get(f"{COMFY_URL}/view?filename={fname}&type=output").content
                    with open(output_path, "wb") as f:
                        f.write(img_data)
                    return True
        time.sleep(2)

def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    kill_zombies()
    proc = start_comfyui()

    try:
        ref_name = upload_image(INPUT_IMAGE_PATH)
        states = list(STATE_PROMPTS.items())
        
        print("Starte kontinuierliche Überwachung der Bilder... (Strg+C zum Beenden)")
        
        while True:
            fehlende_bilder = []
            # Prüfen, welche Bilder aktuell im Ordner fehlen
            for state, prompt in states:
                target = os.path.join(OUTPUT_DIR, f"{state}.png")
                if not os.path.exists(target):
                    fehlende_bilder.append((state, prompt, target))
            
            # Wenn alle Bilder da sind, kurz warten und erneut prüfen
            if not fehlende_bilder:
                time.sleep(3)
                continue
                
            print(f"\n{len(fehlende_bilder)} fehlende(s) Bild(er) erkannt. Starte Generierung...\n")
            
            for idx, (state, prompt, target) in enumerate(fehlende_bilder, start=1):
                # Falls das Bild in der Zwischenzeit extern erstellt wurde, überspringen
                if os.path.exists(target):
                    continue
                    
                # Workflow, positiven und negativen Prompt abrufen
                wf, pos_prompt, neg_prompt = build_workflow(ref_name, prompt, seed=random.randint(1, 999999999))
                
                print("≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡")
                print(f"[{idx}/{len(fehlende_bilder)}] Generiere '{state}.png' mit folgendem Prompt:")
                print("══════════════════════════════════════════════════════════════════════════")
                print(f"- Positive: {pos_prompt}")
                print("──────────────────────────────────────────────────────────────────────────")
                print(f"- Negative: {neg_prompt}")
                print("══════════════════════════════════════════════════════════════════════════")
                
                # Startzeit erfassen
                start_time = time.time()
                
                if generate_image(wf, target):
                    # Endzeit erfassen und Differenz berechnen
                    end_time = time.time()
                    dauer = end_time - start_time
                    minuten = int(dauer // 60)
                    sekunden = int(dauer % 60)
                    
                    print(f"  -> Zeit: {minuten:02d}:{sekunden:02d} Minuten")
                    print(f"  -> Fertig: {target}\n")
                else:
                    print(f"  -> Fehler bei {state}\n")
                    
    except KeyboardInterrupt:
        print("\nÜberwachung durch Benutzer beendet (Strg+C).")
    finally:
        stop_comfyui(proc)

if __name__ == "__main__":
    main()
