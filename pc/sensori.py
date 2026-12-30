"""Legge una volta al secondo i valori per la dashboard, senza bloccare i pulsanti."""
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.request

import psutil

LHM = ["http://127.0.0.1:8085/data.json", "http://localhost:8085/data.json"]
NOMI = "cpu tcpu wcpu gpu tgpu wgpu ram ramtot vram vramtot giu su".split()


def numero(testo):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(testo))
    return float(m[0].replace(",", ".")) if m else None


def foglie(nodo):
    if nodo.get("SensorId"):
        yield nodo["SensorId"].lower(), nodo.get("Text", ""), numero(nodo.get("Value"))
    for figlio in nodo.get("Children", []):
        yield from foglie(figlio)


def scegli(lista, *preferiti):
    """Primo valore il cui nome contiene uno dei preferiti, in ordine."""
    for p in preferiti:
        for nome, v in lista:
            if p in nome.lower() and v is not None:
                return v
    return None


def da_lhm(albero):
    s = list(foglie(albero))

    def tipo(prefisso, quale):
        return [(n, v) for i, n, v in s if i.startswith(prefisso) and f"/{quale}/" in i]

    cpu = next((i for i, _, _ in s if re.match(r"/(amd|intel)cpu/", i)), None)
    d = {}
    if cpu:
        base = "/".join(cpu.split("/")[:3]) + "/"
        temp = tipo(base, "temperature")
        d["tcpu"] = scegli(temp, "tctl/tdie", "tctl", "tdie", "package", "core max")
        if d["tcpu"] is None:
            d["tcpu"] = max((v for _, v in temp if v), default=None)
        d["wcpu"] = scegli(tipo(base, "power"), "package")
    # con piu' GPU (per esempio quella integrata nel Ryzen) vale quella con piu' memoria
    migliore = None
    for base in {"/".join(i.split("/")[:3]) + "/" for i, _, _ in s if i.startswith("/gpu")}:
        mem = tipo(base, "smalldata")
        g = {"vramtot": scegli(mem, "gpu memory total", "dedicated memory total"),
             "vram": scegli(mem, "gpu memory used", "dedicated memory used"),
             "gpu": scegli(tipo(base, "load"), "gpu core", "d3d 3d"),
             "tgpu": scegli(tipo(base, "temperature"), "gpu core", "hot spot"),
             "wgpu": scegli(tipo(base, "power"), "gpu package", "gpu power", "gpu core")}
        if migliore is None or (g["vramtot"] or 0) > (migliore["vramtot"] or 0):
            migliore = g
    if migliore:
        for k in ("vram", "vramtot"):
            if migliore[k] is not None:
                migliore[k] = migliore[k] / 102.4  # MB -> decimi di GB
        d.update(migliore)
    return d


def da_nvidia():
    fuori = subprocess.run(
        ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,power.draw,memory.used,memory.total",
         "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    v = [numero(x) for x in fuori.splitlines()[0].split(",")]
    return {"gpu": v[0], "tgpu": v[1], "wgpu": v[2],
            "vram": v[3] and v[3] / 102.4, "vramtot": v[4] and v[4] / 102.4}


class Sensori(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.valori = [-1] * len(NOMI)
        self.rete = None
        self.lhm = None
        self.riprova = 0.0

    def leggi(self):
        ora = time.monotonic()
        m = psutil.virtual_memory()
        d = {"cpu": psutil.cpu_percent(), "ram": (m.total - m.available) / 2**30 * 10, "ramtot": m.total / 2**30 * 10}
        n = psutil.net_io_counters()
        if self.rete:
            t = max(0.1, ora - self.rete[0])
            d["giu"] = (n.bytes_recv - self.rete[1]) / t / 1000
            d["su"] = (n.bytes_sent - self.rete[2]) / t / 1000
        self.rete = (ora, n.bytes_recv, n.bytes_sent)
        if ora >= self.riprova:
            trovato = False
            for url in LHM:
                try:
                    with urllib.request.urlopen(url, timeout=2) as r:
                        d.update(da_lhm(json.load(r)))
                    trovato = True
                    break
                except (OSError, ValueError):
                    pass
            if not trovato:
                self.riprova = ora + 10
            if trovato != self.lhm:
                self.lhm = trovato
                print("Sensori: LibreHardwareMonitor collegato" if trovato else
                      "Sensori: LibreHardwareMonitor non trovato, la temperatura della CPU mancherà (vedi LEGGIMI.md)")
        if d.get("gpu") is None and shutil.which("nvidia-smi"):
            try:
                d.update(da_nvidia())
            except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                pass
        return [-1 if d.get(k) is None else max(0, round(d[k])) for k in NOMI]

    def run(self):
        psutil.cpu_percent()
        while True:
            time.sleep(1)
            try:
                self.valori = self.leggi()
            except Exception as e:
                print(f"Sensori: {e}")
                time.sleep(5)
