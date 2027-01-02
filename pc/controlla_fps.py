"""Dice se il gioco viene riconosciuto e se gli FPS si leggono."""
import json
import time
from pathlib import Path

import deck
import fonti
import fps
import guida


def main(attesa=15, giochi=None):
    print(f"1. Stream deck versione {deck.VERSIONE}")
    print("2. PresentMon presente:", "si" if fps.PROGRAMMA.exists() else "NO")
    print("3. Permesso attivo:", "si" if guida.permesso_fps() else "NO (3_configura.bat, rispondi s agli FPS, poi riavvia il PC)")
    if giochi is None:
        giochi = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8-sig")).get("giochi", [])
    p = fonti.PrimoPiano(giochi)
    print(f"4. Passa al gioco e restaci {attesa} secondi...", flush=True)
    visti = []
    for _ in range(attesa):
        p.leggi()
        if p.programma not in visti:
            visti.append(p.programma)
        time.sleep(1)
    print("   Programmi in primo piano:", ", ".join(visti))
    print("5. Gioco riconosciuto:", p.gioco or "NO")
    print("6. FPS:", p.fps if p.fps >= 0 else f"non letti {p.contatore.errore}")
    return p


if __name__ == "__main__":
    main()
