"""Versione installabile (StreamDeck.exe): si copia nel profilo, sta vicino
all'orologio e, la prima volta, guida l'installazione dallo schermo del deck.

  StreamDeck.exe            installa e avvia
  StreamDeck.exe --prova    controlla che ci sia tutto, per la compilazione
"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

CASA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StreamDeck"
EXE = CASA / "StreamDeck.exe"
DATI = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
SITO = "https://github.com/MarcoLollo22/streamdeck"
CHIAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NASCOSTA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def messaggio(testo, tipo=0x40):
    return ctypes.windll.user32.MessageBoxW(None, testo, "Stream deck", tipo | 0x10000)


def avvio_attivo():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE) as k:
            winreg.QueryValueEx(k, "StreamDeck")
        return True
    except OSError:
        return False


def imposta_avvio(si=True):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE, 0, winreg.KEY_SET_VALUE) as k:
        if si:
            winreg.SetValueEx(k, "StreamDeck", 0, winreg.REG_SZ, f'"{EXE}"')
        else:
            try:
                winreg.DeleteValue(k, "StreamDeck")
            except OSError:
                pass
    return True


def installa():
    """Primo doppio clic, dalla cartella Download: copia il programma e lo avvia da li'."""
    if messaggio("Installo il programma dello stream deck su questo PC?\n\n"
                 "Collega lo schermo con il cavo USB, poi premi OK.", 0x41) != 1:
        return
    subprocess.run(["taskkill", "/F", "/IM", EXE.name, "/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"],
                   capture_output=True, creationflags=NASCOSTA)
    CASA.mkdir(parents=True, exist_ok=True)
    for tentativo in range(20):
        try:
            shutil.copy2(sys.executable, EXE)
            break
        except PermissionError:  # la versione precedente si sta ancora chiudendo
            time.sleep(0.5)
    else:
        messaggio("Non riesco a sostituire la versione precedente. Riavvia il PC e riprova.", 0x30)
        return
    # l'exe copiato deve scompattarsi da solo, non riusare i file di questo
    subprocess.Popen([str(EXE)], cwd=CASA, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


def disinstalla(icona):
    if messaggio("Rimuovo il programma dello stream deck?\n\nDiscord, Spotify e gli altri programmi restano: "
                 "si tolgono da Impostazioni > App.", 0x24) != 6:
        return
    imposta_avvio(False)
    from guida import powershell
    powershell("Unregister-ScheduledTask 'Stream Deck - Sensori' -Confirm:$false -ErrorAction SilentlyContinue", ammin=True)
    subprocess.Popen(f'cmd /c timeout /t 4 >nul & rmdir /s /q "{CASA}"', creationflags=NASCOSTA, cwd=os.environ["TEMP"])
    icona.stop()


def immagine():
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (64, 64))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 8, 62, 56), 12, fill="#FF5733")
    for i in range(6):
        x, y = 12 + i % 3 * 15, 18 + i // 3 * 15
        d.rounded_rectangle((x, y, x + 10, y + 10), 3, fill="#171213")
    return im


def main():
    import deck
    from guida import Guida
    if "--prova" in sys.argv:  # la usa la compilazione automatica
        import paho.mqtt.client, pystray, winrt.windows.media.control  # noqa: F401,E401
        deck.CONFIG = DATI / "config.json"
        deck.carica()
        immagine()
        import fps
        assert fps.PROGRAMMA.exists()
        Path("prova.txt").write_text("ok")
        return
    if getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent != CASA.resolve():
        installa()
        return
    ctypes.windll.kernel32.CreateMutexW(None, False, "StreamDeckTouch")
    if ctypes.windll.kernel32.GetLastError() == 183:  # gia' aperto
        return
    CASA.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(CASA / "registro.txt", "w", encoding="utf-8", buffering=1)
    deck.CONFIG = CASA / "config.json"
    if not deck.CONFIG.exists():
        shutil.copy2(DATI / "config.json", deck.CONFIG)
    fatta = CASA / "guida_fatta"

    def fine():
        fatta.touch()
        deck.GUIDA = None

    def rifai(*_):
        deck.GUIDA = Guida(deck.CONFIG, imposta_avvio, fine)
        deck.CODA.append("")

    if not fatta.exists():
        rifai()

    def lavora():
        try:
            deck.main([])
        except Exception as e:
            print(f"Errore: {e!r}")
            messaggio(f"Il programma si è fermato:\n{e}\n\nSe hai modificato la configurazione, controllala.", 0x10)

    def cerca():
        time.sleep(25)
        if not deck.COLLEGATO.is_set():
            r = messaggio("Non trovo lo schermo.\n\nControlla che sia collegato con il suo cavo USB. Se è già collegato, "
                          "manca il driver: apro la pagina che spiega come installarlo?", 0x24)
            if r == 6:
                webbrowser.open(SITO + "#lo-schermo-non-viene-trovato")

    threading.Thread(target=lavora, daemon=True).start()
    if not fatta.exists():
        threading.Thread(target=cerca, daemon=True).start()

    def collega_spotify():
        import spotify
        from guida import powershell
        subprocess.run("clip", input=spotify.RITORNO, text=True, creationflags=NASCOSTA)
        webbrowser.open("https://developer.spotify.com/dashboard")
        _, codice = powershell("Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.Interaction]::InputBox("
                               "'Nella pagina aperta crea una app. Come Redirect URI incolla con Ctrl+V (e gia copiato), "
                               "spunta Web API e salva. Poi incolla qui il Client ID.','Collega Spotify')")
        if not codice:
            return
        try:
            spotify.collega(codice, deck.CONFIG.with_name("spotify.json"))
            messaggio("Spotify è collegato.")
        except RuntimeError as e:
            messaggio(f"Non riuscito: {e}", 0x30)

    import pystray
    from pystray import MenuItem as V, Menu
    pystray.Icon("streamdeck", immagine(), "Stream deck", Menu(
        V("Cambia i pulsanti", lambda: subprocess.Popen(["notepad", str(deck.CONFIG)]), default=True),
        V("Istruzioni", lambda: webbrowser.open(SITO)),
        V("Rifai la configurazione guidata", rifai),
        V("Collega l'account Spotify", lambda: threading.Thread(target=collega_spotify, daemon=True).start()),
        V("Avvia con Windows", lambda: imposta_avvio(not avvio_attivo()), checked=lambda _: avvio_attivo()),
        Menu.SEPARATOR,
        V("Gira lo schermo", lambda: deck.CODA.append("ROT")),
        V("Calibra il tocco", lambda: deck.CODA.append("CAL")),
        Menu.SEPARATOR,
        V("Disinstalla", disinstalla),
        V("Esci", lambda icona: icona.stop()))).run()


if __name__ == "__main__":
    main()
