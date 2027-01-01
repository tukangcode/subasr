"""TinyASR v10 file API. Only the setup command uses the network."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from array import array
import math
import ctypes as c
import json
import subprocess
from pathlib import Path

from .runtime import LIB, VAD, LID, PAR, ffmpeg, model, installed


def bind(path):
    lib = c.CDLL(str(path))
    ptr, string, size, uint = c.c_void_p, c.c_char_p, c.c_size_t, c.c_uint32
    signatures = {
        "version": (uint,),
        "set_para_file": (c.c_int, ptr, string, ptr, size),
        "session_new": (ptr, ptr, string, ptr, uint, c.c_int, ptr, size),
        "session_push": (string, ptr, ptr, size),
        "session_finish": (string, ptr),
        "session_free": (None, ptr),
        "session_set_context": (None, ptr, string, string, string, c.c_float),
        "file_set_context": (None, ptr, string, string, string, c.c_float),
        "file_position": (c.c_float, ptr),
        "file_progress": (c.c_float, ptr),
        "load_file": (ptr, string, string, ptr, size),
        "set_threads": (None, ptr, uint),
        "file_new": (ptr, ptr, string, uint, ptr, size),
        "file_push": (None, ptr, ptr, size),
        "file_finish": (None, ptr),
        "file_next": (string, ptr),
        "file_free": (None, ptr),
        "free": (None, ptr),
    }
    for name, (result, *args) in signatures.items():
        fn = getattr(lib, "tinyasr_" + name)
        fn.argtypes = args
        fn.restype = result
    for name, (result, *args) in {
        "load": (ptr, string, size),
        "free": (None, ptr),
        "set_threads": (None, ptr, uint),
        "set_vad": (c.c_int, ptr, string, size),
        "detect": (c.c_int, ptr, ptr, size, string, ptr, size, ptr),
        "speech": (c.c_int64, ptr, ptr, size, ptr),
    }.items():
        fn = getattr(lib, "tinylid_" + name)
        fn.argtypes, fn.restype = args, result
    if lib.tinyasr_version() != 10:
        raise RuntimeError("TinyASR API v10 required")
    return lib


def drain(lib, handle):
    while (raw := lib.tinyasr_file_next(handle)) is not None:
        yield from json.loads(raw)


@dataclass
class Options:
    para: bool = True
    low_cpu: bool = False
    title: str = ""
    description: str = ""
    caption: str = ""
    score: float = 1.5
    candidates: str = ""


def floats(block):
    if len(block) % 4:
        raise ValueError("PCM float32 tidak lengkap")
    return (c.c_float * (len(block) // 4)).from_buffer_copy(block)


def detect(lib, block, threads=2, candidates="", minimum=0):
    """Choose once among installed packs. Return None if more speech is needed."""
    available = installed()
    choices = [x.strip() for x in candidates.split(",")] if candidates else available
    if not choices or set(choices) - set(available):
        raise ValueError("Periksa paket bahasa yang terpasang dan daftar kandidat")
    raw = LID.read_bytes()
    lid = lib.tinylid_load(raw, len(raw))
    if not lid:
        raise RuntimeError("TinyLID gagal dimuat")
    try:
        vad = VAD.read_bytes()
        if lib.tinylid_set_vad(lid, vad, len(vad)):
            raise RuntimeError("Silero VAD gagal dimuat")
        lib.tinylid_set_threads(lid, threads)
        pcm = floats(block)
        if minimum:
            speech = lib.tinylid_speech(lid, pcm, len(pcm), (c.c_float * len(pcm))())
            if speech < 0:
                raise RuntimeError("TinyLID VAD error")
            if speech < minimum * 16000:
                return None
        result, probability = c.create_string_buffer(64), c.c_float()
        status = lib.tinylid_detect(lid, pcm, len(pcm), ",".join(choices).encode(),
                                    result, len(result), c.byref(probability))
        if status == 0:
            return None
        if status != 1 or result.value.decode() not in choices:
            raise RuntimeError("Deteksi bahasa gagal. Pilih bahasa secara manual.")
        return result.value.decode(), probability.value
    finally:
        lib.tinylid_free(lid)


@contextmanager
def handle(lib, asr, vad, lang, threads, beam, opt, live=False):
    err = c.create_string_buffer(1024)
    models = lib.tinyasr_load_file(str(asr).encode(), str(vad).encode(), err, len(err))
    if not models:
        raise RuntimeError("TinyASR model: " + err.value.decode(errors="replace"))
    try:
        lib.tinyasr_set_threads(models, threads)
        if opt.para and not lib.tinyasr_set_para_file(models, str(PAR).encode(), err, len(err)):
            raise RuntimeError("TinyPar: " + err.value.decode(errors="replace"))
        if live:
            obj = lib.tinyasr_session_new(models, lang.encode(), None, beam, opt.low_cpu, err, len(err))
            configure, free = lib.tinyasr_session_set_context, lib.tinyasr_session_free
        else:
            obj = lib.tinyasr_file_new(models, lang.encode(), beam, err, len(err))
            configure, free = lib.tinyasr_file_set_context, lib.tinyasr_file_free
        if not obj:
            raise RuntimeError("TinyASR language: " + err.value.decode(errors="replace"))
        try:
            if opt.title or opt.description or opt.caption:
                configure(obj, opt.title.encode(), opt.description.encode(), opt.caption.encode(), opt.score)
            yield obj
        finally:
            free(obj)
    finally:
        lib.tinyasr_free(models)


def decode(lib, asr, vad, lang, threads, beam, stream, opt=None, progress=None):
    with handle(lib, asr, vad, lang, threads, beam, opt or Options()) as obj:
        while block := stream.read(64000):
            pcm = floats(block)
            lib.tinyasr_file_push(obj, pcm, len(pcm))
            yield from drain(lib, obj)
            if progress:
                progress(lib.tinyasr_file_position(obj))
        lib.tinyasr_file_finish(obj)
        yield from drain(lib, obj)


def check(lang, para=True):
    paths = [LIB, VAD, LID if lang == "auto" else model(lang)]
    if para:
        paths.append(PAR)
    for path in paths:
        if not path.is_file():
            code = "id" if lang == "auto" else lang
            raise RuntimeError(f"{path.name} belum ada. Jalankan python -m subasr setup {code}")
    return bind(LIB)


@contextmanager
def audio(source, probe=False):
    args = [ffmpeg(), "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
            "-i", str(source.resolve()), "-map", "0:a:0", "-ac", "1", "-ar", "16000",
            "-f", "f32le", "pipe:1"]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        try:
            yield proc.stdout
            if probe and proc.poll() is None:
                proc.kill()
            elif not probe and proc.wait():
                raise RuntimeError(f"FFmpeg gagal membaca {source}")
        finally:
            if proc.poll() is None:
                proc.kill()


def identify(source, threads=2, candidates=""):
    lib = check("auto", False)
    with audio(source, probe=True) as stream:
        while block := stream.read(60 * 64000):
            found = detect(lib, block, threads, candidates)
            if found:
                # Stop decoding immediately. Recognition reopens from sample zero.
                return found
    raise ValueError("Tidak ada ucapan untuk deteksi bahasa")


def recognize(source: Path, lang, threads, beam, opt=None, progress=None):
    opt = opt or Options()
    lib = check(lang, opt.para)
    with audio(source) as stream:
        yield from decode(lib, model(lang), VAD, lang, threads, beam, stream, opt, progress)


class Live:
    """One serialized native session. Never drop the audio used to choose a language."""
    def __init__(self, lang="auto", threads=2, beam=4, opt=None):
        self.opt = opt or Options()
        self.lib = check(lang, self.opt.para)
        self.lang, self.threads, self.beam = lang, threads, beam
        self.resources = ExitStack()
        self.obj = None
        self.buffer = bytearray()
        self.next_probe = 3 * 64000
        self.probability = None
        self.offset = 0
        self.closed = False

    def push(self, block=b"", final=False):
        if self.closed:
            raise RuntimeError("Sesi telah selesai")
        if len(block) % 4 or any(not math.isfinite(v) or abs(v) > 1.01 for v in array("f", block)):
            raise ValueError("PCM tidak valid")
        if self.lang == "auto":
            self.buffer.extend(block)
            if not final and len(self.buffer) < self.next_probe:
                return []
            found = detect(self.lib, self.buffer, self.threads, self.opt.candidates,
                           0 if final or len(self.buffer) >= 15 * 64000 else 1.8)
            if not found:
                if final:
                    raise ValueError("Belum ada ucapan. Coba lagi atau pilih bahasa.")
                if len(self.buffer) >= 15 * 64000:
                    discard = len(self.buffer) - 3 * 64000
                    self.offset += discard / 64000
                    del self.buffer[:discard]
                self.next_probe = len(self.buffer) + 2 * 64000
                return []
            self.lang, self.probability = found
            block, self.buffer = self.buffer, bytearray()
        if self.obj is None:
            self.obj = self.resources.enter_context(handle(
                self.lib, model(self.lang), VAD, self.lang, self.threads, self.beam, self.opt, True))
        events = []
        for start in range(0, len(block), 16000):
            pcm = floats(block[start:start + 16000])
            events.extend(json.loads(self.lib.tinyasr_session_push(self.obj, pcm, len(pcm))))
        if final:
            events.extend(json.loads(self.lib.tinyasr_session_finish(self.obj)))
            self.close()
        for event in events:
            for key in ("words", "open", "tail"):
                for w in event.get(key, []):
                    w["start"] += self.offset
                    w["end"] += self.offset
            if "at" in event:
                event["at"] += self.offset
        return events

    def close(self):
        self.resources.close()
        self.closed = True
