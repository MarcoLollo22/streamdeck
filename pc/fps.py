"""FPS del gioco con PresentMon di Intel: legge i fotogrammi da Windows, senza toccare il gioco.

Serve che l'utente sia nel gruppo di Windows "Performance Log Users" (ci pensa
guida.fps). PresentMon.exe 2.3.1 viene da github.com/GameTechDev/PresentMon.
"""
import csv
import struct
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from pathlib import Path

PROGRAMMA = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "PresentMon.exe"
NASCOSTA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def lega(processo):
    """Windows chiudera' il processo insieme al deck, comunque si chiuda."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    k.CreateJobObjectW.restype = wintypes.HANDLE
    lavoro = k.CreateJobObjectW(None, None)
    limiti = bytearray(144)
    struct.pack_into("<I", limiti, 16, 0x2000)  # KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(wintypes.HANDLE(lavoro), 9, (ctypes.c_char * 144).from_buffer(limiti), 144)
    k.AssignProcessToJobObject(wintypes.HANDLE(lavoro), wintypes.HANDLE(int(processo._handle)))
    return lavoro


class Fps:
    def __init__(self):
        self.pid, self.processo, self.tempi, self.visto, self.errore = 0, None, deque(maxlen=2000), 0.0, ""

    def segui(self, pid):
        """Comincia a contare i fotogrammi del processo; 0 per smettere."""
        if pid == self.pid:
            return
        self.pid = pid
        self.tempi.clear()
        if self.processo and self.processo.poll() is None:
            self.processo.kill()
            if not pid:  # chiude anche la raccolta di Windows
                subprocess.Popen([str(PROGRAMMA), "--terminate_existing_session", "--session_name", "StreamDeckFPS"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NASCOSTA)
        self.processo = None
        if pid and PROGRAMMA.exists():
            threading.Thread(target=self.conta, args=(pid,), daemon=True).start()

    def conta(self, pid):
        try:
            p = self.processo = subprocess.Popen(
                [str(PROGRAMMA), "--process_id", str(pid), "--output_stdout", "--v1_metrics", "--no_console_stats", "--no_track_input",
                 "--no_track_gpu", "--no_track_display", "--session_name", "StreamDeckFPS", "--stop_existing_session",
                 "--terminate_on_proc_exit"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, errors="replace",
                creationflags=NASCOSTA)
        except OSError as e:
            self.avvisa(f"FPS: PresentMon non parte ({e})")
            return
        try:
            lega(p)
        except (AttributeError, OSError) as e:
            print(f"FPS: {e}")
        for r in csv.DictReader(p.stdout):
            if self.pid != pid:
                break
            try:
                self.tempi.append((float(r["TimeInSeconds"]) * 1000, r["SwapChainAddress"]))
                self.visto = time.monotonic()
            except (KeyError, TypeError, ValueError):
                pass
        if p.wait() == 6:
            self.avvisa("FPS: manca il permesso. Avvia 3_configura.bat, rispondi s agli FPS e riavvia il PC")

    def avvisa(self, testo):
        if testo != self.errore:
            self.errore = testo
            print(testo)

    def valore(self):
        """Fotogrammi nell'ultimo secondo, None se non si sa."""
        t = list(self.tempi)
        if not t or time.monotonic() - self.visto > 4 or t[-1][0] - t[0][0] < 1000:
            return None
        ultimi = [x for x in t if x[0] > t[-1][0] - 1000]
        catena = Counter(c for _, c in ultimi).most_common(1)[0][0]  # un gioco puo' disegnare in piu' finestre
        istanti = sorted({x for x, c in ultimi if c == catena})
        return round((len(istanti) - 1) * 1000 / (istanti[-1] - istanti[0])) if istanti[-1] > istanti[0] else None
