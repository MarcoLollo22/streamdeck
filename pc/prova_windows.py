"""Controlli che hanno senso solo su Windows, fatti da GitHub prima di compilare."""
import base64
import ctypes
from ctypes import wintypes
from pathlib import Path

import fonti
import guida
import spotify

p = fonti.PrimoPiano([])
p.leggi()
print("in primo piano:", p.programma or "niente", "- inattivo da", round(p.inattivo), "s")
print("fps:", p.leggi_fps(ctypes, wintypes, ctypes.windll.kernel32))

codice, testo = guida.powershell("Write-Output ciao; exit 7")
assert (codice, testo) == (7, "ciao"), (codice, testo)

script = guida.SENSORI % {"w": guida.WINGET, "gia": guida.GIA, "utente": "PC\\prova"}
b = base64.b64encode(script.encode("utf-16-le")).decode()
codice, testo = guida.powershell(
    f"$e = $null; [void][Management.Automation.Language.Parser]::ParseInput([Text.Encoding]::Unicode.GetString("
    f"[Convert]::FromBase64String('{b}')), [ref]$null, [ref]$e); $e | Out-String; exit $e.Count")
assert codice == 0, testo
assert spotify.Brani(spotify.Account(Path('manca.json')), fonti.Musica()).solo == "spotify"
# una copertina letta come la passa Windows, e preparata per lo schermo
import asyncio
import io

from PIL import Image
from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream, RandomAccessStreamReference

import copertina


async def giro(dati):
    flusso = InMemoryRandomAccessStream()
    w = DataWriter(flusso)
    w.write_bytes(dati)
    await w.store_async()
    return await fonti.Musica().immagine(RandomAccessStreamReference.create_from_stream(flusso))

f = io.BytesIO()
Image.linear_gradient("L").convert("RGB").resize((300, 300)).save(f, "PNG")
letta = asyncio.run(giro(f.getvalue()))
assert letta == f.getvalue(), "copertina letta male"
assert len(copertina.prepara(letta)) == 165
print("copertina letta e preparata")

import controlla
controlla.main()
print("tutto a posto")
