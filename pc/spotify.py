"""Musica dall'account Spotify: segue il brano su qualunque dispositivo, telefono compreso.

Serve un Client ID gratuito di developer.spotify.com (con un account Premium).
L'accesso si fa nel browser, sulla pagina di Spotify: qui non passa la password.
Il permesso resta in spotify.json, vicino a config.json: non condividerlo.
"""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

RITORNO = "http://127.0.0.1:8888/callback"
PERMESSI = "user-read-playback-state user-modify-playback-state"
CONTI = "https://accounts.spotify.com"
API = "https://api.spotify.com/v1/me/player"


def chiedi_token(**campi):
    r = urllib.request.Request(CONTI + "/api/token", urllib.parse.urlencode(campi).encode())
    with urllib.request.urlopen(r, timeout=15) as f:
        return json.load(f)


def collega(client_id, archivio, apri=webbrowser.open, attesa=240):
    """Apre la pagina di Spotify e salva il permesso. Solleva RuntimeError se non riesce."""
    client_id = client_id.strip()
    if len(client_id) != 32 or not client_id.isalnum():
        raise RuntimeError("il Client ID è fatto di 32 lettere e numeri: ricopialo dalla pagina della tua app")
    verifica, stato, esito = secrets.token_urlsafe(64), secrets.token_urlsafe(16), {}
    sfida = base64.urlsafe_b64encode(hashlib.sha256(verifica.encode()).digest()).rstrip(b"=").decode()

    class Pagina(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            buono = u.path == "/callback" and q.get("state") == stato
            if buono:
                esito.update(q)
            self.send_response(200 if buono else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>Fatto. Puoi chiudere questa pagina.</h2>".encode() if buono else b"")

        def log_message(self, *_):
            pass

    try:
        server = HTTPServer(("127.0.0.1", 8888), Pagina)
    except OSError:
        raise RuntimeError("la porta 8888 è occupata da un altro programma: chiudilo e riprova") from None
    with server:
        server.timeout = 1
        apri(CONTI + "/authorize?" + urllib.parse.urlencode({
            "client_id": client_id, "response_type": "code", "redirect_uri": RITORNO, "state": stato,
            "scope": PERMESSI, "code_challenge_method": "S256", "code_challenge": sfida}))
        fine = time.monotonic() + attesa
        while not esito and time.monotonic() < fine:
            server.handle_request()
    if "code" not in esito:
        raise RuntimeError("accesso non completato" + (f" ({esito['error']})" if "error" in esito else ""))
    try:
        t = chiedi_token(grant_type="authorization_code", code=esito["code"], redirect_uri=RITORNO,
                         client_id=client_id, code_verifier=verifica)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Spotify ha rifiutato il collegamento (errore {e.code})") from None
    archivio.write_text(json.dumps({"client_id": client_id, "refresh_token": t["refresh_token"]}), encoding="utf-8")


class Account(threading.Thread):
    solo = "spotify"

    def __init__(self, archivio):
        super().__init__(daemon=True)
        self.archivio, self.dati, self.letto = archivio, {}, None
        self.token, self.scade = "", 0.0
        self.titolo, self.artista, self.stato, self.durata = "Collego Spotify...", "", 1, 0
        self.copertina, self.indirizzo = None, None
        self.base, self.da = 0.0, time.monotonic()
        self.sveglia, self.guasto = threading.Event(), ""

    @property
    def attivo(self):
        return bool(self.dati)

    @property
    def pos(self):
        p = self.base + (time.monotonic() - self.da if self.stato == 2 else 0)
        return int(min(p, self.durata) if self.durata else p)

    def carica(self):
        """Segue spotify.json: compare quando si collega l'account."""
        try:
            quando = self.archivio.stat().st_mtime
        except OSError:
            self.dati, self.letto = {}, None
            return
        if quando != self.letto:
            self.letto, self.token = quando, ""
            try:
                self.dati = json.loads(self.archivio.read_text(encoding="utf-8"))
            except ValueError:
                self.dati = {}

    def chiama(self, metodo="GET", coda=""):
        if not self.token or time.monotonic() > self.scade:
            t = chiedi_token(grant_type="refresh_token", refresh_token=self.dati["refresh_token"],
                             client_id=self.dati["client_id"])
            self.token, self.scade = t["access_token"], time.monotonic() + t.get("expires_in", 3600) - 60
            if t.get("refresh_token", self.dati["refresh_token"]) != self.dati["refresh_token"]:
                self.dati["refresh_token"] = t["refresh_token"]
                self.archivio.write_text(json.dumps(self.dati), encoding="utf-8")
                self.letto = self.archivio.stat().st_mtime
        r = urllib.request.Request(API + coda, b"" if metodo != "GET" else None,
                                   {"Authorization": "Bearer " + self.token}, method=metodo)
        with urllib.request.urlopen(r, timeout=10) as f:
            testo = f.read()
        return json.loads(testo) if metodo == "GET" and testo.strip() else None

    def scrivi(self, titolo, artista="", stato=1, pos=0.0, durata=0):
        self.titolo, self.artista, self.stato = titolo, artista, stato
        self.base, self.da, self.durata = pos, time.monotonic(), durata

    def scarica(self, indirizzo):
        if indirizzo != self.indirizzo:
            self.indirizzo = indirizzo
            try:
                with urllib.request.urlopen(indirizzo, timeout=10) as f:
                    self.copertina = f.read(5_000_000)
            except (OSError, ValueError, AttributeError):
                self.copertina = None

    def leggi(self):
        d = self.chiama(coda="?additional_types=track,episode")
        b = (d or {}).get("item")
        if not d:
            self.scrivi("Spotify è fermo", "Tocca play per aprirlo")
        elif not b:
            self.scrivi("Pubblicità" if d.get("currently_playing_type") == "ad" else "Spotify", "", 2 if d.get("is_playing") else 1)
        else:
            foto = (b.get("album") or b.get("show") or {}).get("images") or [{}]
            self.scarica(min(foto, key=lambda f: abs((f.get("width") or 640) - 300)).get("url"))
            artisti = ", ".join(a["name"] for a in b.get("artists", [])) or b.get("show", {}).get("name", "")
            self.scrivi(b["name"], artisti, 2 if d.get("is_playing") else 1,
                        (d.get("progress_ms") or 0) / 1000, b.get("duration_ms", 0) // 1000)

    def run(self):
        while True:
            pausa = 5
            self.carica()
            if self.attivo:
                try:
                    self.leggi()
                    self.guasto = ""
                    if self.stato == 2:  # si affretta quando il brano sta per finire
                        pausa = max(1, min(3, self.durata - self.pos + 0.5)) if self.durata else 3
                except urllib.error.HTTPError as e:
                    pausa = self.errore(e)
                except (OSError, ValueError, KeyError) as e:
                    self.avvisa(f"Spotify: {e}")
                    self.stato, pausa = min(self.stato, 1), 10
            self.sveglia.wait(pausa)
            self.sveglia.clear()

    def avvisa(self, testo):
        if testo != self.guasto:
            self.guasto = testo
            print(testo)

    def errore(self, e):
        if e.code == 429:
            return int(e.headers.get("Retry-After") or 30) + 1
        self.token = ""
        if e.code in (400, 401) and "/api/token" in (e.url or ""):  # permesso scaduto o tolto
            self.scrivi("Spotify da ricollegare", "Vedi le istruzioni")
            self.avvisa("Spotify: il permesso è scaduto, ricollega l'account")
            return 60
        if e.code == 403:
            self.scrivi("Spotify non risponde", "Serve un account Premium")
            self.avvisa("Spotify: accesso negato. Serve Premium, e il tuo account tra gli utenti dell'app")
            return 60
        self.avvisa(f"Spotify: errore {e.code}")
        return 10

    def comanda(self, cosa):
        threading.Thread(target=self.manda, args=(cosa,), daemon=True).start()
        return True

    def manda(self, cosa):
        metodo, coda = {"prev": ("POST", "/previous"), "next": ("POST", "/next"),
                        "play": ("PUT", "/pause" if self.stato == 2 else "/play")}[cosa]
        try:
            self.chiama(metodo, coda)
            if cosa == "play":  # lo schermo reagisce subito
                self.base, self.da, self.stato = self.pos, time.monotonic(), 1 if self.stato == 2 else 2
            time.sleep(0.5)
        except urllib.error.HTTPError as e:
            if e.code == 404 and cosa == "play" and os.name == "nt":  # nessun dispositivo attivo
                os.startfile("spotify:")
            else:
                print(f"Spotify: comando non riuscito (errore {e.code})")
        except OSError as e:
            print(f"Spotify: {e}")
        self.sveglia.set()


class Brani:
    """L'account se e' collegato, altrimenti l'app di Spotify aperta sul PC."""

    def __init__(self, account, locale):
        self.account, self.locale = account, locale

    def start(self):
        self.account.carica()
        self.account.start()
        self.locale.start()

    def __getattr__(self, nome):
        return getattr(self.account if self.account.attivo else self.locale, nome)
