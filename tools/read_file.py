# -*- coding: utf-8 -*-
"""Tool: read_file
Liest den Text aus einer lokalen Datei. Unterstuetzt alle Textformate
(.txt, .md, .py, .json, .csv, .html, .css, .js, .log, ...) sowie PDF
(mit automatischem OCR-Fallback fuer Scans).
"""

SCHEMA = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Liest den Text aus einer lokalen Datei. Funktioniert mit allen Textformaten (.txt, .md, .py, .json, .csv, .html, .css, .js, .log, etc.) und mit PDF-Dateien (inkl. automatischem OCR fuer Scans).",
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {"type": "string", "description": "Der absolute Pfad zur Datei auf dem Server."}
            },
            "required": ["filepath"]
        }
    }
}

RUNNING_LABEL = "📄 Datei wird gelesen…"
DONE_LABEL = "📄 Datei gelesen"
CONDITIONAL = None

MAX_CHARS = 15000


def _read_pdf(filepath):
    """Liest eine PDF-Datei; faellt auf OCR zurueck, wenn kein Text extrahierbar ist."""
    from pypdf import PdfReader
    reader = PdfReader(filepath)
    text = ""
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"

    if not text.strip():
        # OCR-Fallback fuer gescannte PDFs
        from pdf2image import convert_from_path
        import pytesseract
        images_ocr = convert_from_path(filepath)
        for img in images_ocr:
            text += pytesseract.image_to_string(img, lang='deu') + "\n"
    return text


def execute(args, ctx):
    filepath = args.get("filepath", "")
    try:
        if filepath.lower().endswith(".pdf"):
            text = _read_pdf(filepath)
            feedback = text if text.strip() else "Die PDF enthält keinen lesbaren Text."
        else:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            feedback = text if text.strip() else "Die Datei ist leer."
    except Exception as e:
        return f"FEHLER beim Lesen der Datei '{filepath}': {str(e)}"

    if len(feedback) > MAX_CHARS:
        feedback = feedback[:MAX_CHARS] + f"\n\n[HINWEIS: Text bei {MAX_CHARS} Zeichen abgeschnitten, um das Kontextfenster zu schonen.]"
    return feedback


def status_detail(args):
    return f"📄 Lese Datei: {args.get('filepath', '')}"
