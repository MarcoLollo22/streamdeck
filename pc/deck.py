"""Stream deck touch: collega lo schermo ai programmi del PC (Windows).

I valori della dashboard arrivano da LibreHardwareMonitor, se e' aperto con
Options > Remote Web Server > Run; altrimenti da psutil e nvidia-smi, che pero'
su Windows non danno la temperatura della CPU.

  python deck.py             avvia il deck
  python deck.py --porte     elenca le porte seriali
  python deck.py --calibra   ricalibra il touch
  python deck.py --gira      ruota lo schermo di 180 gradi
  python deck.py --inverti   inverte i colori, se si vedono in negativo
  python deck.py --regalo    rimette la schermata di benvenuto con il QR code
"""
import json
import os
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import serial
from serial.tools import list_ports

from copertina import prepara
from fonti import Meteo, Musica, PrimoPiano, Stampa
from sensori import Sensori
from spotify import Account, Brani

CONFIG = Path(__file__).with_name("config.json")
VERSIONE = "8 (31 dicembre)"
GUIDA = None  # prima configurazione, la usa solo StreamDeck.exe (vedi guida.py)
CODA = []  # comandi per lo schermo chiesti dal menu dell'icona
COLLEGATO = threading.Event()
MUSICA = {"traccia_prec": "prev", "play": "play", "traccia_succ": "next"}
AZIONI = ("tasti", "apri", "comando", "pagina")

VK = {
    "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
    "invio": 0x0D, "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "spazio": 0x20, "space": 0x20,
    "canc": 0x2E, "backspace": 0x08, "stamp": 0x2C, "home": 0x24, "fine": 0x23,
    "pagsu": 0x21, "paggiu": 0x22, "sinistra": 0x25, "su": 0x26, "destra": 0x27, "giu": 0x28,
    "muto": 0xAD, "volume_giu": 0xAE, "volume_su": 0xAF,
    "traccia_succ": 0xB0, "traccia_prec": 0xB1, "stop": 0xB2, "play": 0xB3,
}
VK.update({f"f{i}": 0x6F + i for i in range(1, 25)})
VK.update({c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"})
ESTESI = {0x5B, 0x2E, 0x2C, *range(0x21, 0x29), *range(0xAD, 0xB4)}


def codici(combinazione):
    nomi = combinazione.lower().replace(" ", "").split("+")
    ignoti = [n for n in nomi if n not in VK]
    if ignoti:
        raise ValueError(f"tasto sconosciuto: {ignoti[0]!r}")
    return [VK[n] for n in nomi]


def premi(combinazione):
    import ctypes
    u = ctypes.windll.user32
    lista = codici(combinazione)

    def evento(vk, su):
        u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), (1 if vk in ESTESI else 0) | (2 if su else 0), 0)

    for vk in lista:
        evento(vk, False)
    time.sleep(0.04)
    for vk in reversed(lista):
        evento(vk, True)


def chiudi_doppioni():
    """Una vecchia finestra del deck terrebbe occupato lo schermo: la chiude."""
    import psutil
    io = {os.getpid(), *(p.pid for p in psutil.Process().parents())}
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        riga = p.info["cmdline"] or []
        if (p.info["pid"] not in io and (p.info["name"] or "").lower() in ("py.exe", "python.exe", "pythonw.exe")
                and any(os.path.basename(x) == "deck.py" for x in riga)):
            print("Chiudo un altro stream deck già aperto")
            try:
                p.terminate()
            except psutil.Error:
                pass


def carica():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    pagine = cfg["pagine"]
    dash = cfg.setdefault("dashboard", {})
    if len(dash.setdefault("rapidi", [])) > 2:
        raise ValueError("i pulsanti rapidi della dashboard sono al massimo 2")
    if cfg["pagina_iniziale"] not in pagine:
        raise ValueError(f"pagina_iniziale {cfg['pagina_iniziale']!r} non esiste")
    profili = cfg.setdefault("profili", {})
    for programma, pagina in profili.items():
        if pagina not in pagine:
            raise ValueError(f"profili: {programma!r} punta alla pagina {pagina!r}, che non esiste")
    for k in ("studio", "stampante", "meteo", "musica"):
        cfg.setdefault(k, {})
    cfg.setdefault("giochi", [])
    for nome, pulsanti in [*pagine.items(), ("dashboard", dash["rapidi"])]:
        if len(pulsanti) > 12:
            raise ValueError(f"la pagina {nome!r} ha più di 12 pulsanti")
        for b in filter(None, pulsanti):
            dove = f"pagina {nome!r}, pulsante {b.get('nome')!r}"
            if sum(a in b for a in AZIONI) != 1:
                raise ValueError(f"{dove}: serve una sola azione tra {', '.join(AZIONI)}")
            if "tasti" in b:
                codici(b["tasti"])
            if b.get("pagina", "dashboard") not in {*pagine, "dashboard"}:
                raise ValueError(f"{dove}: la pagina {b['pagina']!r} non esiste")
            if len(b.get("colore", "#3A3F4B").lstrip("#")) != 6:
                raise ValueError(f"{dove}: colore non valido, usa il formato #RRGGBB")
            int(b.get("colore", "#3A3F4B").lstrip("#"), 16)
    return cfg


GIORNI = "lun mar mer gio ven sab dom".split()
MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


def pulito(testo):
    """Tiene ASCII e lettere accentate occidentali, le sole presenti nel font."""
    fuori = ""
    testo = testo.translate({0x2019: "'", 0x2018: "'", 0x201C: '"', 0x201D: '"', 0x2013: "-", 0x2014: "-"})
    for c in unicodedata.normalize("NFC", testo):
        if "À" <= c <= "ÿ" or c in "°·ºª¡¿£":
            fuori += c
        else:
            fuori += unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode()
    return " ".join(fuori.split())


def riga_pulsante(tipo, i, b):
    colore = b.get("colore", "#3A3F4B").lstrip("#")
    icona = b.get("icona", "punto").split()[0][:11]
    return f"{tipo} {i} {colore} {icona} {pulito(b.get('nome', ''))[:22] or '-'}"


def righe_pagina(nome, pulsanti):
    yield f"PAGE {(pulito(nome).upper() if len(nome) < 4 else pulito(nome).capitalize())[:22]}"
    for i, b in enumerate(pulsanti):
        if b:
            yield riga_pulsante("BTN", i, b)
    yield "SHOW"


def righe_dashboard(cfg):
    d, t = cfg["dashboard"], cfg["studio"]
    yield f"HW {int(bool(d.get('scorrimento', True)))}"
    yield f"PAGES {6 if cfg['stampante'].get('mostra', True) else 5}"
    yield f"POMO {int(t.get('minuti', 25))} {int(t.get('pausa', 5))} {int(t.get('pausa_lunga', 15))}"
    yield f"LIM {int(d.get('allarme_temp', 85))}"
    yield f"LUM {int(d.get('luminosita', 100))}"
    yield f"IDLE {int(d.get('torna_dopo', 0))}"
    for i, b in enumerate(d["rapidi"]):
        if b:
            yield riga_pulsante("QBTN", i, b)


def esegui(b):
    if "tasti" in b:
        premi(b["tasti"])
    elif "apri" in b:
        os.startfile(os.path.expandvars(b["apri"]))
    elif "comando" in b:
        subprocess.Popen(os.path.expandvars(b["comando"]), shell=True)


def trova_porta(cfg):
    if cfg.get("porta", "auto") != "auto":
        return cfg["porta"]
    for p in list_ports.comports():
        if p.vid == 0x1A86:  # CH340, il chip USB della scheda
            return p.device
    return None


def apri(porta):
    s = serial.serial_for_url(porta, 115200, timeout=0.1, write_timeout=2, do_not_open=True)
    s.dtr = s.rts = False  # evita di riavviare la scheda all'apertura
    s.open()
    return s


class Deck:
    def __init__(self, s, f):
        self.s = s
        self.f = f  # le fonti dei dati, vedi main()
        self.vista, self.prima, self.gioco, self.programma = 1, 1, "", ""
        self.salva, self.inviate, self.musica = False, {}, (0, 0.0)
        self.toccato = float("-inf")  # ultimo uso dello schermo
        self.copertina, self.arte = False, []  # copertina mostrata e righe ancora da inviare
        self.cfg = carica()
        self.data_cfg = CONFIG.stat().st_mtime
        self.pagina = self.cfg["pagina_iniziale"]
        self.buf = b""
        self.ping = self.controllo = self.stat = 0.0
        self.minuto = None

    def invia(self, *righe):
        self.s.write("".join(r + "\n" for r in righe).encode("latin-1", "ignore"))

    def mostra(self):
        if GUIDA:
            self.invia(*righe_pagina("Benvenuto", GUIDA.pulsanti()))
            return
        self.invia(*righe_pagina(self.pagina, self.cfg["pagine"][self.pagina]))

    def cambiata(self, *righe):
        """Invia solo cio' che e' cambiato dall'ultima volta."""
        for r in righe:
            chiave, _, valore = r.partition(" ")
            r = f"{chiave} {pulito(valore)}"
            if self.inviate.get(chiave) != r:
                self.inviate[chiave] = r
                self.invia(r)

    def pagina_giusta(self):
        """La pagina del programma in primo piano, o quella iniziale."""
        profili = {k.lower(): v for k, v in self.cfg["profili"].items()}
        if self.gioco and "gioco" in profili:
            return profili["gioco"]
        return profili.get(self.programma.lower(), self.cfg["pagina_iniziale"])

    def vai(self, pagina):
        if pagina != self.pagina:
            self.pagina = pagina
            self.mostra()

    def tutto(self):
        self.minuto = None
        self.inviate.clear()
        self.salva = False
        self.copertina, self.arte = False, []
        self.invia(*righe_dashboard(self.cfg))
        self.mostra()
        if GUIDA:
            self.invia("MODE 0")

    def premuto(self, b):
        print("->", b.get("nome"))
        if b.get("pagina") == "dashboard":
            self.invia("MODE 1")
        elif "pagina" in b:
            self.pagina = b["pagina"]
            self.mostra()
        else:
            try:
                comando = MUSICA.get(b.get("tasti", "").lower())
                if comando and self.f["musica"].comanda(comando):
                    return
                if comando == "play" and self.f["musica"].solo == "spotify":
                    b = {"apri": "spotify:"}  # chiuso: play lo apre
                esegui(b)
            except Exception as e:
                print(f"   non riuscito: {e}")

    def valori(self):
        adesso = time.localtime()
        if adesso.tm_min != self.minuto:
            self.minuto = adesso.tm_min
            self.invia(time.strftime("TIME %H:%M ", adesso)
                       + f"{GIORNI[adesso.tm_wday]} {adesso.tm_mday} {MESI[adesso.tm_mon - 1]}")
        self.invia("STAT " + " ".join(map(str, self.f["sensori"].valori)))
        self.cambiata(*self.f["stampa"].righe(), *self.f["meteo"].righe)

        m = self.f["musica"]
        self.cambiata(f"MTIT {m.titolo}", f"MART {m.artista}")
        previsto = self.musica[0] + (time.monotonic() - self.musica[1] if m.stato == 2 else 0)
        if self.inviate.get("MUS") != (m.stato, m.durata) or abs(m.pos - previsto) > 2:
            self.inviate["MUS"], self.musica = (m.stato, m.durata), (m.pos, time.monotonic())
            self.invia(f"MUS {m.stato} {m.pos} {m.durata}")

        if m.copertina != self.copertina:
            self.copertina = m.copertina
            self.arte = ["ART 0"]
            if self.copertina:
                try:
                    self.arte = prepara(self.copertina)
                except Exception as e:  # senza Pillow, o immagine illeggibile: resta il disco
                    print(f"Copertina: {e!r}")

        p = self.f["primo"]
        if p.gioco != self.gioco:
            iniziato, self.gioco = not self.gioco, p.gioco
            self.cambiata(f"GNAME {p.gioco}")
            if p.gioco and iniziato:
                self.prima = self.vista
                self.invia("MODE 2")
            elif not p.gioco and self.vista == 2:
                self.invia(f"MODE {self.prima}")
            self.vai(self.pagina_giusta())
        if p.gioco:
            self.invia(p.riga())
        if p.programma != self.programma:
            self.programma = p.programma
            self.vai(self.pagina_giusta())
        self.salvaschermo()

    def riga(self, testo):
        if testo == "READY":
            self.tutto()
        elif testo == "SVEGLIA":
            self.toccato = time.monotonic()
        elif testo.startswith("VIEW "):
            self.toccato = time.monotonic()
            self.vista = int(testo[5:])
            if self.vista:
                self.vai(self.pagina_giusta())
        elif testo.startswith("MEDIA "):
            tasto = {"prev": "traccia_prec", "play": "play", "next": "traccia_succ"}.get(testo[6:])
            if tasto:
                self.premuto({"nome": testo[6:], "tasti": tasto})
        elif testo.startswith("TIMER "):
            print("Timer: fine", testo[6:])
            if os.name == "nt":
                import winsound
                winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
        elif testo.startswith(("PRESS ", "QPRESS ")):
            tipo, i = testo.split()
            if GUIDA and tipo == "PRESS":
                GUIDA.tocco(int(i))
                if not GUIDA:  # "Ho finito"
                    self.pagina = self.pagina_giusta()
                    self.mostra()
                    self.invia("MODE 1")
                return
            lista = self.cfg["dashboard"]["rapidi"] if tipo == "QPRESS" else self.cfg["pagine"][self.pagina]
            if int(i) < len(lista) and lista[int(i)]:
                self.premuto(lista[int(i)])

    def aggiorna_config(self):
        """Rilegge config.json quando lo salvi, senza riavviare."""
        try:
            data = CONFIG.stat().st_mtime
            if data == self.data_cfg:
                return
            self.data_cfg = data
            self.cfg = carica()
        except (OSError, ValueError, KeyError) as e:
            print(f"config.json non valido, tengo quello di prima: {e}")
            return
        self.f["meteo"].imposta(self.cfg["meteo"].get("citta", ""))
        self.pagina = self.pagina_giusta()
        print("config.json aggiornato")
        self.tutto()

    def salvaschermo(self):
        p, limite = self.f["primo"], float(self.cfg["dashboard"].get("salvaschermo", 5)) * 60
        fermo = min(p.misura_inattivo(), time.monotonic() - self.toccato)
        salva = bool(limite) and not p.gioco and fermo > limite
        if salva != self.salva:
            self.salva = salva
            self.invia(f"SAVE {int(salva)}")

    def passo(self):
        self.buf += self.s.read(self.s.in_waiting or (0 if self.arte else 1))
        if self.arte:  # poche righe per volta, cosi' i tocchi non aspettano
            self.invia(*self.arte[:6])
            del self.arte[:6]
        *righe, self.buf = self.buf.split(b"\n")
        for r in righe:
            self.riga(r.decode("ascii", "ignore").strip())
        ora = time.monotonic()
        while CODA:
            c = CODA.pop(0)
            if c:
                self.invia(c)
            else:
                self.tutto()
        if GUIDA and GUIDA.nuova:
            GUIDA.nuova = False
            self.mostra()
        if self.salva:  # appena si torna al PC, lo schermo si riaccende
            self.salvaschermo()
        if ora - self.ping > 3:
            self.ping = ora
            self.invia("PING")
        if ora - self.stat >= 1:
            self.stat = ora
            self.valori()
        if ora - self.controllo > 1:
            self.controllo = ora
            self.aggiorna_config()


def main(args=None):
    args = sys.argv[1:] if args is None else args
    if "--porte" in args:
        for p in list_ports.comports():
            print(p.device, "-", p.description)
        return
    cfg = carica()
    extra = [c for a, c in (("--calibra", "CAL"), ("--gira", "ROT"), ("--inverti", "INV"),
                               ("--regalo", "GIFT " + pulito(" ".join(a for a in args if a[:2] != "--"))[:18])) if a in args]
    if extra:
        porta = trova_porta(cfg)
        if not porta:
            sys.exit("Schermo non trovato: controlla il cavo USB.")
        with apri(porta) as s:
            time.sleep(1.5)
            s.write(("\n" + extra[0] + "\n").encode())
            s.flush()
            time.sleep(0.5)
        print("Fatto." if extra[0] != "CAL" else "Ora tocca le frecce sullo schermo, poi riavvia deck.py.")
        return
    print(f"Stream deck, versione {VERSIONE}")
    if os.name == "nt":
        chiudi_doppioni()
    else:
        print("Attenzione: tasti e apertura programmi funzionano solo su Windows.")
    musica = Brani(Account(CONFIG.with_name("spotify.json")), Musica(cfg["musica"].get("solo", "spotify")))
    fonti = {"sensori": Sensori(), "musica": musica, "primo": PrimoPiano(cfg["giochi"]),
             "stampa": Stampa(cfg["stampante"]), "meteo": Meteo(cfg["meteo"].get("citta", ""))}
    for f in fonti.values():
        f.start()
    avvisato = False
    while True:
        porta = trova_porta(cfg)
        try:
            if not porta:
                raise serial.SerialException("schermo non trovato")
            with apri(porta) as s:
                print("Collegato a", porta)
                avvisato = False
                COLLEGATO.set()
                d = Deck(s, fonti)
                d.tutto()
                while True:
                    d.passo()
        except (serial.SerialException, OSError) as e:
            if not avvisato:
                print("Schermo occupato: chiudi gli altri programmi che lo usano" if "PermissionError" in str(e)
                      else f"In attesa dello schermo ({e})")
                avvisato = True
            time.sleep(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, KeyError) as e:
        sys.exit(f"Errore in config.json: {e}")
