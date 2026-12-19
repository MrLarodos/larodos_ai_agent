import os
import sys
import datetime
from ddgs import DDGS

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "suche_im_internet.log")

def log_suche(suchbegriff):
    zeitstempel = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{zeitstempel}] {suchbegriff}\n")

def suche_im_internet(suchbegriff, max_ergebnisse=5):
    log_suche(suchbegriff)
    with DDGS() as ddgs:
        return list(ddgs.text(suchbegriff, max_results=max_ergebnisse))

# Prüft ein Argument, sucht danach und gibt Titel + Link + Text aus
if len(sys.argv) > 1:
    ergebnisse = suche_im_internet(sys.argv[1])
    for i, ergebnis in enumerate(ergebnisse, 1):
        print(f"[{i}] {ergebnis.get('title', 'Kein Titel')}")
        print(f"    Link: {ergebnis.get('href', 'Kein Link')}")
        print(f"    {ergebnis.get('body', '')}")
        print("---")

