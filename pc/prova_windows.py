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
import controlla
controlla.main()
print("tutto a posto")
