#!/usr/bin/env python3
"""
Skill-Tool: view_image.py  (gebaut am 10.12.2026)
Analysiert Bilddateien auf dem Server: Metadaten + OCR-Text.

Aufruf:
  python3 view_image.py "<bild_pfad>"            -> Metadaten + OCR-Text
  python3 view_image.py "<bild_pfad>" --no-ocr   -> nur Metadaten
  python3 view_image.py --list "<ordner>"        -> alle Bilder im Ordner listen

Hinweis: Echte visuelle Betrachtung ist nur moeglich, wenn das Bild
per Web-UI als Chat-Anhaengung gesendet wird (dann sieht die KI es direkt).
Dieses Tool liefert alles, was sich als TEXT analysieren laesst.
"""
import sys, os

def fmt_bytes(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"

def analyze(path, do_ocr=True):
    from PIL import Image
    if not os.path.isfile(path):
        print(f"FEHLER: Datei nicht gefunden: {path}")
        return False
    try:
        img = Image.open(path)
        img.load()
    except Exception as e:
        print(f"FEHLER: Bild konnte nicht geoeffnet werden: {e}")
        return False
    size = os.path.getsize(path)
    print(f"Datei      : {path}")
    print(f"Format     : {img.format} | Modus: {img.mode} | Groesse: {img.width}x{img.height} px | {fmt_bytes(size)}")
    exif = img.getexif()
    if exif:
        print(f"EXIF       : {len(exif)} Eintraege")
        for tag_id, val in list(exif.items())[:10]:
            try:
                print(f"  - {tag_id}: {val}")
            except Exception:
                pass
    if do_ocr:
        try:
            import pytesseract
            text = pytesseract.image_to_string(img, lang="deu+eng").strip()
            if text:
                print("--- OCR-TEXT ---")
                print(text[:3000])
            else:
                print("OCR: kein Text erkannt (wahrscheinlich reines Foto/Grafik)")
        except Exception as e:
            print(f"OCR fehlgeschlagen: {e}")
    return True

def list_dir(directory):
    from PIL import Image
    exts = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
    if not os.path.isdir(directory):
        print(f"FEHLER: Ordner nicht gefunden: {directory}")
        return
    files = sorted(f for f in os.listdir(directory) if os.path.splitext(f)[1].lower() in exts)
    if not files:
        print(f"Keine Bilder in {directory}")
        return
    print(f"{len(files)} Bilder in {directory}:")
    for f in files:
        p = os.path.join(directory, f)
        try:
            with Image.open(p) as img:
                print(f"  {f:45s} {img.format:5s} {img.width}x{img.height}  {fmt_bytes(os.path.getsize(p))}")
        except Exception as e:
            print(f"  {f:45s} FEHLER: {e}")

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    if args[0] == "--list":
        list_dir(args[1] if len(args) > 1 else ".")
    else:
        analyze(args[0], do_ocr="--no-ocr" not in args)


SCHEMA = {
    "type": "function",
    "function": {
        "name": "view_image",
        "description": (
            "Analysiert eine Bilddatei lokal: Metadaten (Format, Groesse, Modus, EXIF) "
            "und OCR-Text (deu+eng). Alternativ kann ein Ordner gelistet werden. "
            "WICHTIG: Dieses Tool ist AUSSCHLIESSLICH fuer Bilddateien auf der Festplatte gedacht – "
            "NIEMALS fuer Bilder, die bereits direkt in der Chat-Nachricht angehaengt sind "
            "(diese siehst du direkt als Modell)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {"type": "string", "description": "Pfad zur Bilddatei ODER zu einem Ordner (dann list_dir)."},
                "list_dir": {"type": "string", "description": "Optional: Ordnerpfad, dessen Bilder gelistet werden sollen."},
                "no_ocr": {"type": "boolean", "description": "true = nur Metadaten, kein OCR."}
            },
            "required": []
        }
    }
}

RUNNING_LABEL = "🖼️ Bild wird analysiert…"
DONE_LABEL = "🖼️ Bild analysiert"
CONDITIONAL = None


def execute(args, ctx):
    list_path = args.get("list_dir")
    filepath = args.get("filepath", "")
    if list_path:
        import io
        buf = io.StringIO()
        _old = sys.stdout
        sys.stdout = buf
        try:
            list_dir(list_path)
        finally:
            sys.stdout = _old
        return buf.getvalue()
    if not filepath:
        return "FEHLER: 'filepath' oder 'list_dir' erforderlich."
    import io
    buf = io.StringIO()
    _old = sys.stdout
    sys.stdout = buf
    try:
        ok = analyze(filepath, do_ocr=not args.get("no_ocr", False))
    finally:
        sys.stdout = _old
    return buf.getvalue()
