"""TinyASR v10 file API. Only the setup command uses the network."""
import ctypes as c
import json
import subprocess
from pathlib import Path

from .runtime import LIB, VAD, ffmpeg, model


def bind(path):
    lib = c.CDLL(str(path))
    ptr, string, size, uint = c.c_void_p, c.c_char_p, c.c_size_t, c.c_uint32
    signatures = {
        "version": (uint,),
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
    if lib.tinyasr_version() != 10:
        raise RuntimeError("TinyASR API v10 required")
    return lib


def drain(lib, handle):
    while (raw := lib.tinyasr_file_next(handle)) is not None:
        yield from json.loads(raw)


def decode(lib, asr, vad, lang, threads, beam, stream):
    err = c.create_string_buffer(1024)
    models = lib.tinyasr_load_file(str(asr).encode(), str(vad).encode(), err, len(err))
    if not models:
        raise RuntimeError("TinyASR model: " + err.value.decode(errors="replace"))
    try:
        lib.tinyasr_set_threads(models, threads)
        handle = lib.tinyasr_file_new(models, lang.encode(), beam, err, len(err))
        if not handle:
            raise RuntimeError("TinyASR language: " + err.value.decode(errors="replace"))
        try:
            while block := stream.read(64000):
                if len(block) % 4:
                    raise RuntimeError("Truncated float32 audio")
                pcm = (c.c_float * (len(block) // 4)).from_buffer_copy(block)
                lib.tinyasr_file_push(handle, pcm, len(pcm))
                yield from drain(lib, handle)
            lib.tinyasr_file_finish(handle)
            yield from drain(lib, handle)
        finally:
            lib.tinyasr_file_free(handle)
    finally:
        lib.tinyasr_free(models)


def check(lang):
    for path in (LIB, VAD, model(lang)):
        if not path.is_file():
            raise RuntimeError(f"{path.name} belum ada. Jalankan python -m subasr setup {lang}")
    ffmpeg()
    return bind(LIB)


def recognize(source: Path, lang, threads, beam):
    lib = check(lang)
    args = [ffmpeg(), "-nostdin", "-v", "error", "-xerror", "-i", str(source.resolve()),
            "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        try:
            yield from decode(lib, model(lang), VAD, lang, threads, beam, proc.stdout)
            if proc.wait():
                raise RuntimeError(f"FFmpeg gagal membaca {source}")
        finally:
            if proc.poll() is None:
                proc.kill()
