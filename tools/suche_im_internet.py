import os
import sys
import datetime
from ddgs import DDGS
from ddgs.exceptions import DDGSException

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "suche_im_internet.log")

def log_suche(suchbegriff):
    zeitstempel = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{zeitstempel}] {suchbegriff}\n")

def suche_im_internet(suchbegriff, max_ergebnisse=5):
    log_suche(suchbegriff)
    try:
        with DDGS() as ddgs:
            return list(ddgs.text(suchbegriff, max_results=max_ergebnisse))
    except DDGSException as e:
        if "No results" in str(e):
            return []
        print(f"Suche fehlgeschlagen für '{suchbegriff}': {e}")
        return None
    except Exception as e:
        print(f"Unerwarteter Fehler bei der Suche nach '{suchbegriff}': {e}")
        return None

if len(sys.argv) > 1:
    suchbegriff = sys.argv[1]
    ergebnisse = suche_im_internet(suchbegriff)
    if ergebnisse is None:
        sys.exit(1)
    if not ergebnisse:
        print(f"Keine Ergebnisse für: {suchbegriff}")
    else:
        for i, ergebnis in enumerate(ergebnisse, 1):
            print(f"[{i}] {ergebnis.get('title', 'Kein Titel')}")
            print(f"    Link: {ergebnis.get('href', 'Kein Link')}")
            print(f"    {ergebnis.get('body', '')}")
            print("---")
