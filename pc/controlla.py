"""Dice cosa vede il PC della musica in ascolto, per capire perche' un brano non compare."""
import asyncio
import json
import sys
from pathlib import Path

import deck
import fonti


async def sessioni(M):
    m = await M.request_async()
    tutte = list(m.get_sessions())
    print(f"3. Programmi con musica per Windows: {len(tutte)}")
    for s in tutte:
        try:
            p = await s.try_get_media_properties_async()
            brano = f"{p.title!r} di {p.artist!r}" if p else "nessun dato"
        except Exception as e:
            brano = f"errore {e!r}"
        print(f"   - {s.source_app_user_model_id}: {brano}, stato {int(s.get_playback_info().playback_status)}")


def main():
    print(f"1. Stream deck versione {deck.VERSIONE}, Python {sys.version.split()[0]}")
    try:
        solo = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8-sig")).get("musica", {}).get("solo", "spotify")
    except (OSError, ValueError) as e:
        solo = f"config.json non leggibile: {e}"
    print(f"2. Impostazione solo: {solo!r}")
    M = fonti.Musica().componente()
    if M:
        try:
            asyncio.run(sessioni(M))
        except Exception as e:
            print(f"3. Lettura da Windows non riuscita: {e!r}")
    else:
        print("3. Componente di Windows non disponibile")
    w, titolo = fonti.finestra_spotify()
    print("4. Finestra di Spotify:", repr(titolo) if w else "non trovata")


if __name__ == "__main__":
    main()
