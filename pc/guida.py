"""Prima configurazione, da toccare sullo schermo del deck.

Ogni pulsante installa o imposta una cosa. I programmi arrivano da winget, il
gestore di pacchetti di Windows; Windows chiede conferma quando servono i
permessi di amministratore.
"""
import base64
import getpass
import json
import os
import shutil
import subprocess
import threading

NASCOSTA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DA_FARE, ATTESA, FATTO, ERRORE = range(4)

WINGET = "winget install --exact --silent --accept-package-agreements --accept-source-agreements --disable-interactivity --id "
# codici con cui winget dice "c'e' gia', nella versione piu' recente"
GIA = "@(0, -1978335189, -1978335135)"

# LibreHardwareMonitor va in Programmi, dove solo un amministratore puo' modificarlo,
# perche' parte con privilegi elevati a ogni accesso. Risponde solo a questo PC.
SENSORI = r'''
$dir = Join-Path $env:ProgramFiles 'LibreHardwareMonitor'
%(w)snamazso.PawnIO
%(w)sLibreHardwareMonitor.LibreHardwareMonitor --scope machine --location $dir
if ($LASTEXITCODE -notin %(gia)s) { exit 1 }
$exe = @($dir, (Join-Path $env:ProgramFiles 'WinGet\Packages')) | Where-Object { Test-Path $_ } |
  ForEach-Object { Get-ChildItem $_ -Recurse -Filter LibreHardwareMonitor.exe } | Select-Object -First 1
if (-not $exe) { exit 2 }
Get-Process LibreHardwareMonitor -ErrorAction SilentlyContinue | Stop-Process -Force
$cfg = [IO.Path]::ChangeExtension($exe.FullName, '.config')
if (-not (Test-Path $cfg)) {
  '<?xml version="1.0" encoding="utf-8"?><configuration><appSettings>' +
  '<add key="runWebServerMenuItem" value="true" /><add key="listenerIp" value="127.0.0.1" />' +
  '<add key="startMinMenuItem" value="true" /><add key="minTrayMenuItem" value="true" />' +
  '</appSettings></configuration>' | Set-Content $cfg -Encoding UTF8
}
$a = New-ScheduledTaskAction -Execute $exe.FullName
$t = New-ScheduledTaskTrigger -AtLogOn -User '%(utente)s'
$p = New-ScheduledTaskPrincipal -UserId '%(utente)s' -LogonType Interactive -RunLevel Highest
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0
Register-ScheduledTask 'Stream Deck - Sensori' -Action $a -Trigger $t -Principal $p -Settings $s -Force -ErrorAction Stop | Out-Null
Start-ScheduledTask 'Stream Deck - Sensori'
exit 0
'''


def powershell(script, ammin=False):
    """Esegue lo script e restituisce (codice, testo). Con ammin compare la richiesta di Windows."""
    cod = base64.b64encode(script.encode("utf-16-le")).decode()
    if ammin:
        script = ("$ErrorActionPreference='Stop'; $p = Start-Process powershell -Verb RunAs -WindowStyle Hidden -Wait -PassThru "
                  f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','{cod}'; exit $p.ExitCode")
        cod = base64.b64encode(script.encode("utf-16-le")).decode()
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", cod],
                       capture_output=True, text=True, errors="replace", creationflags=NASCOSTA)
    return r.returncode, r.stdout.strip()


def con_winget():
    if not shutil.which("winget"):
        raise RuntimeError("winget non trovato: aggiorna 'Programma di installazione app' dal Microsoft Store")


def temperature():
    con_winget()
    dominio = os.environ.get("USERDOMAIN", "")
    utente = (f"{dominio}\\" if dominio else "") + getpass.getuser()
    codice, _ = powershell(SENSORI % {"w": WINGET, "gia": GIA, "utente": utente.replace("'", "''")}, ammin=True)
    return codice == 0


PERMESSO_FPS = r'''
try { Add-LocalGroupMember -SID S-1-5-32-559 -Member '%s' -ErrorAction Stop }
catch { if ($_.FullyQualifiedErrorId -notlike 'MemberExists*') { exit 1 } }
exit 0
'''


def fps():
    """Permette a questo utente di contare i fotogrammi (gruppo Performance Log Users)."""
    _, sid = powershell("[Security.Principal.WindowsIdentity]::GetCurrent().User.Value")
    if not sid.startswith("S-1-5-"):
        return False
    codice, _ = powershell(PERMESSO_FPS % sid, ammin=True)
    if codice == 0 and not permesso_fps():
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "Fatto. Gli FPS compariranno dopo aver riavviato il PC.", "Stream deck", 0x10040)
    return codice == 0


def permesso_fps():
    """True se il permesso vale gia' in questa sessione di Windows."""
    return "S-1-5-32-559" in powershell("whoami /groups")[1]


def programma(ident):
    def installa():
        con_winget()
        codice, testo = powershell(f"{WINGET}{ident}; if ($LASTEXITCODE -in {GIA}) {{ exit 0 }} else {{ exit 1 }}")
        if codice:
            print(testo[-400:])
        return codice == 0
    return installa


def citta(percorso_config):
    def chiedi():
        _, nome = powershell("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName Microsoft.VisualBasic; "
                             "[Microsoft.VisualBasic.Interaction]::InputBox('Di quale citta vuoi vedere il meteo?','Stream deck')")
        if not nome:
            return None
        cfg = json.loads(percorso_config.read_text(encoding="utf-8"))
        cfg.setdefault("meteo", {})["citta"] = nome
        percorso_config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    return chiedi


class Guida:
    def __init__(self, percorso_config, avvio, alla_fine):
        self.alla_fine = alla_fine
        self.nuova = False  # True quando i pulsanti vanno ridisegnati
        self.voci = [
            ["Temperature", "chart", "#1B4F8A", temperature],
            ["FPS nei giochi", "game", "#1B4F8A", fps],
            ["Meteo", "web", "#1B4F8A", citta(percorso_config)],
            ["Avvio col PC", "start", "#1B4F8A", avvio],
            ["Discord", "chat", "#5865F2", programma("Discord.Discord")],
            ["Spotify", "music", "#3A3F4B", programma("Spotify.Spotify")],
            ["OBS Studio", "rec", "#3A3F4B", programma("OBSProject.OBSStudio")],
        ]
        self.stato = [DA_FARE] * len(self.voci)
        self.fila = threading.Lock()  # un'installazione per volta

    def pulsanti(self):
        fuori = [None] * 12
        for i, (nome, icona, colore, _) in enumerate(self.voci):
            s = self.stato[i]
            fuori[i] = {"nome": (nome, "Attendi...", nome, "Riprova")[s], "icona": "lock" if s == ATTESA else icona,
                        "colore": (colore, "#E8A317", "#1DB954", "#C4302B")[s]}
        fuori[11] = {"nome": "Ho finito", "icona": "next", "colore": "#FF5733"}
        return fuori

    def tocco(self, i):
        if i == 11:
            self.alla_fine()
        elif i < len(self.voci) and self.stato[i] in (DA_FARE, ERRORE):
            self.segna(i, ATTESA)
            threading.Thread(target=self.esegui, args=(i,), daemon=True).start()

    def segna(self, i, s):
        self.stato[i], self.nuova = s, True

    def esegui(self, i):
        with self.fila:
            try:
                esito = self.voci[i][3]()
                self.segna(i, DA_FARE if esito is None else FATTO if esito else ERRORE)
            except Exception as e:
                print(f"{self.voci[i][0]}: {e}")
                self.segna(i, ERRORE)
