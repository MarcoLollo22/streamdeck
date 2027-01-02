"""Musica, gioco e programma in primo piano, stampante e meteo.

Ogni fonte gira per conto suo e, se le manca qualcosa, resta vuota senza
fermare il resto. Su sistemi diversi da Windows musica e gioco sono vuoti.
"""
import asyncio
import importlib
import json
import os
import ssl
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone

from fps import Fps

WIN = os.name == "nt"


class Fonte(threading.Thread):
    pausa = 1

    def __init__(self):
        super().__init__(daemon=True)
        self.errore = None

    def run(self):
        while True:
            try:
                self.leggi()
                self.errore = None
            except Exception as e:
                if str(e) != self.errore:
                    self.errore = str(e)
                    print(f"{type(self).__name__}: {e}")
                time.sleep(5)
            time.sleep(self.pausa)


# ---------- musica: solo Spotify, letto e comandato attraverso Windows ----------
def finestra_spotify(programma="spotify.exe"):
    """(finestra, titolo) dell'app di Spotify, anche se ridotta a icona; (0, "") se e' chiusa."""
    if not WIN:
        return 0, ""
    import ctypes
    from ctypes import wintypes
    import psutil
    u, trovate = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def guarda(w, _):
        testo, classe, pid = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(80), wintypes.DWORD()
        u.GetWindowTextW(wintypes.HWND(w), testo, 300)
        u.GetClassNameW(wintypes.HWND(w), classe, 80)
        if testo.value and classe.value.startswith("Chrome_WidgetWin"):
            u.GetWindowThreadProcessId(wintypes.HWND(w), ctypes.byref(pid))
            try:
                if psutil.Process(pid.value).name().lower() == programma:
                    trovate.append((" - " in testo.value, w, testo.value))
            except psutil.Error:
                pass
        return True

    u.EnumWindows(guarda, 0)
    return max(trovate)[1:] if trovate else (0, "")


COMPONENTI = {"winrt-runtime", "winrt-windows-foundation", "winrt-windows-foundation-collections",
              "winrt-windows-storage-streams", "winrt-windows-media", "winrt-windows-media-control"}


class Musica(Fonte):
    def __init__(self, solo="spotify"):
        super().__init__()
        self.solo = solo.lower()  # vuoto = qualunque programma
        self.loop = self.sessione = None
        self.nota, self.finestra, self.ultimo = "", 0, ("", 0.0)
        self.copertina, self.brano, self.cambio = None, None, 0.0  # copertina: il file dell'immagine
        self.stato, self.pos, self.durata, self.titolo, self.artista = 0, 0, 0, "", ""

    def run(self):
        M = self.componente()
        if M:
            asyncio.run(self.segui(M))
        while WIN:  # senza il componente resta la finestra di Spotify
            self.da_finestra()
            time.sleep(1)

    def componente(self):
        """Il lettore multimediale di Windows. Se manca o e' incompatibile, lo sistema una volta."""
        if WIN and not getattr(sys, "frozen", False) and self.prova_componente():
            print("Musica: sistemo i componenti di Windows, ci vuole un minuto...")
            self.titolo, self.artista, self.stato = "Un attimo...", "Preparo la musica", 1
            # anche quelli installati da altri programmi: devono essere tutti della stessa generazione
            from importlib import metadata
            altri = {(d.metadata["Name"] or "").lower().replace("_", "-").replace(".", "-") for d in metadata.distributions()}
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "--disable-pip-version-check",
                            *sorted(COMPONENTI | {n for n in altri if n.startswith("winrt-")})], check=False)
            guasto = self.prova_componente()
            if guasto:
                print(f"Musica: componente di Windows non disponibile ({guasto}), leggo dalla finestra di Spotify")
                return None
            importlib.invalidate_caches()
        try:
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
            return M
        except Exception as e:
            if WIN:
                print(f"Musica: componente di Windows non disponibile ({e!r}), leggo dalla finestra di Spotify")
            return None

    @staticmethod
    def prova_componente():
        """Lo carica in un processo a parte. Restituisce "" se funziona, altrimenti l'errore."""
        r = subprocess.run([sys.executable, "-c", "import winrt.windows.foundation.collections, winrt.windows.storage.streams, "
                            "winrt.windows.media.control"], capture_output=True, text=True, errors="replace")
        return "" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["errore sconosciuto"])[-1]

    def da_finestra(self):
        """Riserva: il titolo della finestra di Spotify e' 'Artista - Brano' mentre suona."""
        self.finestra, titolo = finestra_spotify()
        self.pos = self.durata = 0
        self.copertina = self.brano = None
        if not self.finestra:
            self.titolo, self.artista, self.stato = "Spotify è chiuso", "Tocca play per aprirlo", 1
            if self.solo != "spotify":
                self.titolo, self.artista = "Nessuna musica", "Avvia un brano sul PC"
        elif " - " in titolo:
            if self.ultimo[0] != titolo:
                self.ultimo = (titolo, time.monotonic())
            self.artista, self.titolo = titolo.split(" - ", 1)
            self.pos, self.stato = int(time.monotonic() - self.ultimo[1]), 2
        else:
            artista, _, brano = self.ultimo[0].partition(" - ")
            self.titolo, self.artista, self.stato = brano or "Spotify è in pausa", artista or "Tocca play", 1

    async def segui(self, M):
        manager, self.loop = None, asyncio.get_running_loop()
        while True:
            try:
                manager = manager or await M.request_async()
                self.sessione = self.scegli(manager)
                await self.leggi(self.sessione)
            except Exception as e:
                if str(e) != self.nota:
                    self.nota = str(e)
                    print(f"Musica: {e!r}")
                manager = self.sessione = None
                self.da_finestra()
            await asyncio.sleep(1)

    def scegli(self, manager):
        if not self.solo:
            return manager.get_current_session()
        sessioni = list(manager.get_sessions())
        trovata = next((s for s in sessioni if self.solo in s.source_app_user_model_id.lower()), None)
        if trovata:
            nota = f"Musica: leggo il brano da {trovata.source_app_user_model_id}"
        else:
            altri = ", ".join(s.source_app_user_model_id for s in sessioni) or "nessuno"
            nota = f"Musica: l'app di Spotify non risulta aperta. Altri programmi con musica: {altri}"
        if nota != self.nota:
            self.nota = nota
            print(nota)
        return trovata

    async def immagine(self, riferimento):
        if riferimento is None:
            return None
        try:
            from winrt.windows.storage.streams import Buffer, InputStreamOptions
            flusso = await riferimento.open_read_async()
            if not 0 < flusso.size < 5_000_000:
                return None
            b = Buffer(flusso.size)
            letto = await flusso.read_async(b, b.capacity, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(letto))[:letto.length] or None
        except Exception as e:
            print(f"Copertina: {e!r}")
            return None

    def comanda(self, cosa):
        """prev, play o next. False se il programma non e' aperto."""
        if self.loop and self.sessione:
            asyncio.run_coroutine_threadsafe(self.manda(self.sessione, cosa), self.loop)
            return True
        return self.alla_finestra(cosa)

    def alla_finestra(self, cosa):
        """Lo stesso comando dei tasti multimediali, ma diretto a Spotify."""
        if not self.finestra and WIN:
            self.finestra = finestra_spotify()[0]
        if not self.finestra:
            return False
        import ctypes
        from ctypes import wintypes
        codice = {"next": 11, "prev": 12, "play": 14}[cosa]
        return bool(ctypes.windll.user32.PostMessageW(wintypes.HWND(self.finestra), 0x0319, wintypes.WPARAM(self.finestra),
                                                      wintypes.LPARAM(codice << 16)))

    async def manda(self, s, cosa):
        try:
            riuscito = await {"prev": s.try_skip_previous_async, "play": s.try_toggle_play_pause_async,
                              "next": s.try_skip_next_async}[cosa]()
        except Exception as e:
            print(f"Musica: comando non riuscito ({e!r})")
            riuscito = False
        if riuscito is False:
            self.alla_finestra(cosa)
        await asyncio.sleep(0.4)  # il tempo che il nuovo brano compaia
        try:
            await self.leggi(s)
        except Exception:
            pass

    async def leggi(self, s):
        if s is None:
            self.da_finestra()
            return
        p = await s.try_get_media_properties_async()
        if not p or not p.title:  # Windows conosce il programma ma non il brano
            self.da_finestra()
            return
        t = s.get_timeline_properties()
        suona = int(s.get_playback_info().playback_status) == 4
        pos = t.position.total_seconds()
        if suona and t.last_updated_time.year > 2000:
            pos += (datetime.now(timezone.utc) - t.last_updated_time).total_seconds()
        durata = t.end_time.total_seconds()
        self.titolo, self.artista = p.title, p.artist
        if self.brano != (p.title, p.artist):
            self.brano, self.cambio = (p.title, p.artist), time.monotonic()
        passati = time.monotonic() - self.cambio
        if passati < 8:  # la copertina nuova arriva un attimo dopo il titolo
            dati = await self.immagine(p.thumbnail)
            if dati or passati > 4:
                self.copertina = dati
        self.pos = int(max(0, min(pos, durata) if durata else pos))
        self.durata = int(durata)
        self.stato = 2 if suona else 1


# ---------- programma in primo piano, gioco, FPS ----------
CARTELLE = ("\\steamapps\\common\\", "\\epic games\\", "\\riot games\\", "\\xboxgames\\", "\\gog galaxy\\games\\",
            "\\gog games\\", "\\ea games\\", "\\ubisoft game launcher\\games\\")
ESCLUSI = ("launcher", "riotclient", "crash", "wallpaper32", "wallpaper64", "unins", "setup", "steamvr", "obs64")


def e_gioco(percorso, extra=()):
    p = percorso.lower().replace("/", "\\")
    nome = p.rsplit("\\", 1)[-1]
    if nome in {x.lower() for x in extra}:
        return True
    return any(c in p for c in CARTELLE) and not any(x in nome for x in ESCLUSI)


def fps_da_rtss(mem, pid, adesso):
    """Legge la memoria condivisa di RivaTuner Statistics Server (la usa anche MSI Afterburner)."""
    firma, versione, passo, inizio, quanti = struct.unpack_from("<5I", mem, 0)
    if firma != 0x52545353 or versione < 0x20000:
        return None
    for i in range(quanti):
        b = inizio + i * passo
        if b + 284 > len(mem):
            break
        if struct.unpack_from("<I", mem, b)[0] != pid:
            continue
        t0, t1, fotogrammi = struct.unpack_from("<3I", mem, b + 268)
        if t1 > t0 and (adesso - t1) & 0xFFFFFFFF < 2500:
            return round(fotogrammi * 1000 / (t1 - t0))
    return None


# a schermo intero ma non sono giochi
NON_GIOCHI = {"explorer.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "opera_gx.exe", "brave.exe", "vivaldi.exe",
              "vlc.exe", "mpc-hc64.exe", "mpv.exe", "spotify.exe", "discord.exe", "obs64.exe", "code.exe", "powerpnt.exe",
              "python.exe", "pythonw.exe", "py.exe", "cmd.exe", "powershell.exe", "windowsterminal.exe", "streamdeck.exe",
              "applicationframehost.exe", "lockapp.exe", "logonui.exe", "searchhost.exe", "shellexperiencehost.exe",
              "startmenuexperiencehost.exe", "snippingtool.exe", "screenclippinghost.exe", "textinputhost.exe", "mstsc.exe",
              "teams.exe", "ms-teams.exe", "zoom.exe", "acrord32.exe", "acrobat.exe", "photos.exe", "steam.exe",
              "steamwebhelper.exe", "epicgameslauncher.exe", "wallpaper32.exe", "wallpaper64.exe"}


def schermo_intero(u, w):
    """La finestra copre tutto il monitor, barra delle applicazioni compresa."""
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("tutto", wintypes.RECT), ("libero", wintypes.RECT), ("f", wintypes.DWORD)]
    r, i = wintypes.RECT(), Info(n=ctypes.sizeof(Info))
    u.MonitorFromWindow.restype = wintypes.HMONITOR
    m = u.MonitorFromWindow(wintypes.HWND(w), 2)
    if not u.GetWindowRect(wintypes.HWND(w), ctypes.byref(r)) or not u.GetMonitorInfoW(wintypes.HMONITOR(m), ctypes.byref(i)):
        return False
    t = i.tutto
    return r.left <= t.left and r.top <= t.top and r.right >= t.right and r.bottom >= t.bottom


class PrimoPiano(Fonte):
    def __init__(self, giochi):
        super().__init__()
        self.contatore, self.pieno = Fps(), 0
        self.giochi = giochi
        self.programma, self.gioco, self.pid, self.inattivo = "", "", 0, 0.0
        self.fps, self.storia, self.inizio = -1, deque(maxlen=60), 0.0
        self.fuori = 0

    def run(self):
        if WIN:
            super().run()

    def leggi(self):
        import ctypes
        from ctypes import wintypes
        import psutil
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        k.GetTickCount.restype = wintypes.DWORD
        self.misura_inattivo()

        u.GetForegroundWindow.restype = wintypes.HWND
        w = u.GetForegroundWindow()
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(wintypes.HWND(w), ctypes.byref(pid))
        try:
            percorso = psutil.Process(pid.value).exe()
        except (psutil.Error, OSError, ValueError):
            percorso = ""
        if percorso:
            self.programma = os.path.basename(percorso)
        nome = os.path.basename(percorso).lower()
        intero = bool(percorso) and nome not in NON_GIOCHI and schermo_intero(u, w)
        self.pieno = self.pieno + 1 if intero else 0  # qualche secondo di fila, per non scambiare un video per un gioco
        if percorso and (e_gioco(percorso, self.giochi) or self.pieno >= 4):
            if pid.value != self.pid:
                titolo = ctypes.create_unicode_buffer(200)
                u.GetWindowTextW(wintypes.HWND(w), titolo, 200)
                self.pid, self.inizio = pid.value, time.time()
                self.storia.clear()
                self.gioco = titolo.value or os.path.splitext(self.programma)[0]
        elif self.pid and not psutil.pid_exists(self.pid):
            self.pid, self.gioco, self.fps = 0, "", -1
            self.contatore.segui(0)
        if self.pid:
            self.contatore.segui(self.pid)
            f = self.contatore.valore()
            if f is None:  # se e' aperto RivaTuner, va bene anche lui
                f = self.leggi_fps(ctypes, wintypes, k)
            self.fps = -1 if f is None else f
            if f is not None:
                self.storia.append(f)

    def misura_inattivo(self):
        """Secondi passati dall'ultimo uso di mouse o tastiera."""
        if WIN:
            import ctypes
            ult = (ctypes.c_uint32 * 2)(8, 0)
            ctypes.windll.user32.GetLastInputInfo(ctypes.byref(ult))
            self.inattivo = ((ctypes.windll.kernel32.GetTickCount() - ult[1]) & 0xFFFFFFFF) / 1000
        return self.inattivo

    def leggi_fps(self, ctypes, wintypes, k):
        k.OpenFileMappingW.restype = wintypes.HANDLE
        k.MapViewOfFile.restype = ctypes.c_void_p
        k.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
        k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k.OpenFileMappingW(4, False, "RTSSSharedMemoryV2")
        if not h:
            return None
        v = k.MapViewOfFile(h, 4, 0, 0, 0)
        try:
            if not v:
                return None
            _, _, passo, inizio, quanti = struct.unpack("<5I", ctypes.string_at(v, 20))
            totale = inizio + passo * min(quanti, 256)
            if totale > 32_000_000:
                return None
            return fps_da_rtss(ctypes.string_at(v, totale), self.pid, k.GetTickCount())
        finally:
            if v:
                k.UnmapViewOfFile(v)
            k.CloseHandle(h)

    def riga(self):
        s = self.storia
        media, minimo = (round(sum(s) / len(s)), min(s)) if s else (-1, -1)
        return f"FPS {self.fps} {media} {minimo} {int(time.time() - self.inizio)}"


# ---------- stampante Bambu Lab, in sola lettura ----------
STATI = {"RUNNING": 1, "PREPARE": 1, "SLICING": 1, "PAUSE": 2, "FINISH": 3, "FAILED": 4}


class Stampa:
    def __init__(self, cfg):
        self.cfg, self.dati, self.visto, self.stampava, self.finita = cfg, {}, 0.0, False, 0.0

    def start(self):
        c = self.cfg
        if not all(c.get(k) for k in ("ip", "codice", "seriale")):
            return
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            print("Stampante: manca paho-mqtt, rilancia 1_installa.bat")
            return
        m = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        m.username_pw_set("bblp", c["codice"])
        m.tls_set(cert_reqs=ssl.CERT_NONE)  # la stampante usa un certificato suo
        m.tls_insecure_set(True)
        m.on_connect = self.connesso
        m.on_message = lambda _m, _u, msg: self.arriva(msg.payload)
        m.reconnect_delay_set(5, 60)
        m.connect_async(c["ip"], 8883, 30)
        m.loop_start()

    def connesso(self, m, _u, _f, motivo, _p):
        if motivo.is_failure:
            print(f"Stampante: accesso rifiutato ({motivo}), controlla codice e IP")
            return
        print("Stampante collegata")
        s = self.cfg["seriale"]
        m.subscribe(f"device/{s}/report")
        # chiede una volta lo stato completo: la A1 mini poi manda solo cio' che cambia
        m.publish(f"device/{s}/request", json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}))

    def arriva(self, testo):
        try:
            p = json.loads(testo).get("print")
        except (ValueError, AttributeError):
            return
        if isinstance(p, dict):
            self.dati.update(p)
            self.visto = time.time()
            stato = STATI.get(self.dati.get("gcode_state"), 0)
            if stato == 3 and self.stampava:
                self.finita = time.time()
            self.stampava = stato in (1, 2)

    def righe(self):
        d = self.dati
        if not self.visto or time.time() - self.visto > 120:
            return ["PRN -1 0 0 0 0 0 0"]
        stato = STATI.get(d.get("gcode_state"), 0)
        if stato == 3 and time.time() - self.finita > 1800:
            stato = 0  # una stampa finita da un pezzo non e' piu' una notizia

        def n(k):
            try:
                return round(float(d.get(k) or 0))
            except (TypeError, ValueError):
                return 0
        resta = n("mc_remaining_time")
        fine = (datetime.now() + timedelta(minutes=resta)).strftime("%H:%M") if resta else ""
        return [f"PNAME {d.get('subtask_name') or 'Stampa'}", f"PEND {fine}",
                f"PRN {stato} {n('mc_percent')} {resta} {n('layer_num')} {n('total_layer_num')} "
                f"{n('nozzle_temper')} {n('bed_temper')}"]


# ---------- meteo di domani, da Open-Meteo ----------
CIELO = [((0,), 0, "Sereno"), ((1, 2), 1, "Poco nuvoloso"), ((3,), 2, "Nuvoloso"), ((45, 48), 3, "Nebbia"),
         (range(51, 68), 4, "Pioggia"), (range(71, 78), 5, "Neve"), (range(80, 83), 4, "Rovesci"),
         ((85, 86), 5, "Neve"), (range(95, 100), 6, "Temporali")]


class Meteo(Fonte):
    def __init__(self, citta):
        super().__init__()
        self.citta, self.posto, self.righe = citta, None, []
        self.sveglia = threading.Event()

    def imposta(self, citta):
        if citta != self.citta:
            self.citta, self.posto, self.righe = citta, None, []
            self.sveglia.set()

    def run(self):
        while True:
            attesa = 3600
            if self.citta:
                try:
                    self.leggi()
                except Exception as e:
                    print(f"Meteo: {e}")
                    attesa = 300
            self.sveglia.wait(attesa)
            self.sveglia.clear()

    @staticmethod
    def chiedi(url, **q):
        with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(q), timeout=10) as r:
            return json.load(r)

    def leggi(self):
        if not self.posto:
            r = self.chiedi("https://geocoding-api.open-meteo.com/v1/search", name=self.citta, count=1, language="it")
            if not r.get("results"):
                raise ValueError(f"città {self.citta!r} non trovata")
            self.posto = r["results"][0]
        self.righe = self.leggi_giorno(self.chiedi(
            "https://api.open-meteo.com/v1/forecast", latitude=self.posto["latitude"], longitude=self.posto["longitude"],
            daily="weather_code,temperature_2m_max,temperature_2m_min", timezone="auto", forecast_days=2)["daily"])

    @staticmethod
    def leggi_giorno(d):
        codice = d["weather_code"][1]
        icona, testo = next(((i, t) for c, i, t in CIELO if codice in c), (2, "Variabile"))
        return [f"MET {icona} {round(d['temperature_2m_min'][1])} {round(d['temperature_2m_max'][1])}", f"METT {testo}"]
