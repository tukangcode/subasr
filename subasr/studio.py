"""Local-only Studio. One native job at a time, with a lease for the mic."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import secrets
import tempfile
import threading
import time
import webbrowser

from . import engine, runtime, __version__
from .output import export, WRITERS
from .segment import build_cues, transcript, Cue

WEB = Path(__file__).with_name("web")
STATIC = {"/icon.svg": ("icon.svg", "image/svg+xml"), "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/mic.js": ("mic.js", "text/javascript"), "/app.css": ("app.css", "text/css")}


def settings(data):
    lang = data["lang"]
    if lang != "auto" and lang not in runtime.LANGS:
        raise ValueError("Bahasa tidak dikenal")
    threads, beam = int(data["threads"]), int(data["beam"])
    if not 1 <= threads <= 16 or not 1 <= beam <= 4:
        raise ValueError("Pengaturan CPU tidak valid")
    opt = engine.Options(para=bool(data["para"]), low_cpu=bool(data["low"]),
                         title=data.get("title", "")[:512], caption=data.get("caption", "")[:4096],
                         description=data.get("description", "")[:4096],
                         candidates=data.get("candidates", "")[:1024])
    return lang, threads, beam, opt


def result(words, lang, probability):
    cues = build_cues(words)
    if not cues:
        raise ValueError("Tidak ada ucapan terdeteksi")
    return dict(lang=lang, probability=probability, text=transcript(words),
                cues=[asdict(cue) for cue in cues])


def render(data):
    fmt = data["format"]
    if fmt not in WRITERS or data["lang"] not in runtime.LANGS:
        raise ValueError("Format atau bahasa tidak valid")
    cues = []
    for row in data["cues"]:
        start, end = float(row["start"]), float(row["end"])
        if not (0 <= start < end and math.isfinite(end)) or not row["text"].strip():
            raise ValueError("Periksa waktu dan teks baris " + str(len(cues) + 1))
        cues.append(Cue(len(cues) + 1, start, end, row["text"].strip(), row.get("words", [])))
    if not cues:
        raise ValueError("Transkrip kosong")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / ("output." + fmt)
        export(fmt, path, cues, data["lang"], data.get("text", ""))
        return path.read_bytes()


class Studio(ThreadingHTTPServer):
    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.key = secrets.token_hex(24)
        self.lock = threading.Lock()
        self.live = None
        self.progress = ""
        self.cancelled = threading.Event()

    def service_actions(self):
        if self.lock.acquire(False):
            try:
                if self.live and time.monotonic() - self.last > 45:
                    self.release()
            finally:
                self.lock.release()

    def release(self):
        if self.live:
            self.live.close()
        self.live = None
        self.words = []

    def mic(self, route, token, body):
        if route == "/start":
            if self.live:
                raise ValueError("Sesi mikrofon sedang aktif")
            self.live = engine.Live(*settings(json.loads(body)))
            self.words, self.last, self.session = [], time.monotonic(), secrets.token_hex(16)
            return dict(session=self.session)
        if not self.live or token != self.session:
            raise ValueError("Sesi mikrofon kedaluwarsa")
        final = route == "/finish"
        try:
            if route == "/abort":
                self.release()
                return {}
            events = self.live.push(body, final)
            for event in events:
                if event["type"] == "commit":
                    self.words.extend(event["words"])
                elif event["type"] == "replace":
                    self.words = event["words"]
            self.last = time.monotonic()
            if final:
                return result(self.words, self.live.lang, self.live.probability)
            return dict(events=events, lang=self.live.lang, probability=self.live.probability)
        except Exception:
            self.release()
            raise
        finally:
            if final:
                self.release()

    def process(self, path, args):
        lang, threads, beam, opt = settings(args)
        probability = None

        def report(seconds):
            if self.cancelled.is_set():
                raise ValueError("Dibatalkan")
            self.progress = f"{lang.upper()} · {seconds:.1f} detik diproses"

        if lang == "auto":
            self.progress = "TinyLID mendeteksi bahasa…"
            lang, probability = engine.identify(path, threads, opt.candidates)
        words = list(engine.recognize(path, lang, threads, beam, opt, report))
        return result(words, lang, probability)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime="application/json", code=200):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path not in STATIC:
            return self.send_error(404)
        name, mime = STATIC[self.path]
        data = (WEB / name).read_bytes().replace(b"__TOKEN__", self.server.key.encode())
        self.reply(data, mime)

    def do_POST(self):
        srv = self.server
        if (self.headers.get("Host") != srv.host or self.headers.get("X-Studio") != srv.key or
                self.headers.get("Origin", "http://" + srv.host) != "http://" + srv.host):
            return self.send_error(403)
        try:
            self.connection.settimeout(60)
            length = int(self.headers.get("Content-Length", 0))
            limit = {"/file": 8 * 1024**3, "/export": 64 * 1024**2}.get(self.path, 128 * 1024)
            if not 0 <= length <= limit:
                raise ValueError("File terlalu besar untuk Studio. Gunakan CLI.")
            if self.path == "/file":
                data = self.upload(length)
            else:
                body = self.rfile.read(length)
                if self.path == "/export":
                    return self.reply(render(json.loads(body)), "application/octet-stream")
                data = self.action(body)
            self.reply(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as err:
            self.reply({"error": str(err)}, code=400)

    def upload(self, length):
        srv = self.server
        if not srv.lock.acquire(False):
            raise ValueError("Studio sedang sibuk")
        try:
            if srv.live:
                raise ValueError("Hentikan mikrofon terlebih dahulu")
            srv.cancelled.clear()
            srv.progress = "Menyiapkan media…"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "media"
                with path.open("wb") as out:
                    while length:
                        part = self.rfile.read(min(length, 1024**2))
                        if not part or srv.cancelled.is_set():
                            raise ValueError("Unggahan terputus")
                        out.write(part)
                        length -= len(part)
                from urllib.parse import unquote
                return srv.process(path, json.loads(unquote(self.headers["X-Options"])))
        finally:
            srv.progress = ""
            srv.lock.release()

    def action(self, body):
        srv = self.server
        if self.path == "/status":
            return dict(progress=srv.progress)
        if self.path == "/cancel":
            srv.cancelled.set()
            return {}
        if self.path == "/info":
            return dict(languages=sorted(runtime.LANGS), installed=runtime.installed(),
                        ready=all(p.is_file() for p in [runtime.LIB, runtime.LID, runtime.VAD, runtime.PAR]),
                        version=__version__)
        if not srv.lock.acquire(False):
            raise ValueError("Studio sedang sibuk")
        try:
            if self.path in ("/start", "/pcm", "/finish", "/abort"):
                return srv.mic(self.path, self.headers.get("X-Session"), body)
            if self.path == "/install" and not srv.live:
                code = json.loads(body)["lang"]
                if code not in runtime.LANGS:
                    raise ValueError("Bahasa tidak dikenal")
                runtime.setup([code])
                return {}
            raise ValueError("Permintaan tidak tersedia")
        finally:
            srv.lock.release()


def serve(port=8765, launch=True):
    with Studio(port) as server:
        url = "http://" + server.host + "/"
        print("SubASR Studio", url, flush=True)
        if launch:
            webbrowser.open(url)
        try:
            server.serve_forever()
        finally:
            with server.lock:
                server.release()
