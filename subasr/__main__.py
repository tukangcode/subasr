import argparse
import io
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import engine, runtime, __version__
from .export.ass import write_ass
from .export.json_io import write_json
from .export.lrc import write_lrc
from .export.metadata import ReleaseMetadata
from .export.srt import write_srt
from .export.vtt import write_vtt
from .segment import build_cues

WRITERS = dict(srt=write_srt, vtt=write_vtt, ass=write_ass, lrc=write_lrc, json=write_json)


def parse_formats(value):
    formats = list(dict.fromkeys(v.strip().lower() for v in value.split(",")))
    if formats == ["all"]:
        return list(WRITERS)
    if any(f not in WRITERS for f in formats):
        raise argparse.ArgumentTypeError("Format: srt,vtt,ass,lrc,json atau all")
    return formats


def doctor(lang):
    lib = engine.check(lang)
    list(engine.decode(lib, runtime.model(lang), runtime.VAD, lang, 1, 1, io.BytesIO(bytes(64000))))
    print(f"OK | TinyASR v10 | {lang} | {runtime.model(lang)} | {runtime.ffmpeg()}")


def transcribe(args):
    jobs = []
    sources = [Path(p).expanduser().resolve() for p in args.inputs]
    seen = set(sources)
    for source in sources:
        if not source.is_file():
            raise ValueError(f"File tidak ditemukan: {source}")
        folder = args.output.expanduser().resolve() if args.output else source.parent
        paths = {fmt: folder / f"{source.stem}.{fmt}" for fmt in args.formats}
        for path in paths.values():
            if path.resolve() in seen or path.is_symlink() or path.is_dir():
                raise ValueError(f"Nama file bentrok: {path}")
            if path.exists() and not args.force:
                raise ValueError(f"{path} sudah ada. Pakai --force untuk mengganti.")
            seen.add(path.resolve())
        jobs.append((source, folder, paths))

    for source, folder, paths in jobs:
        print(f"[{args.lang}] {source.name}", flush=True)
        folder.mkdir(parents=True, exist_ok=True)
        cues = build_cues(engine.recognize(source, args.lang, args.threads, args.beam))
        if not cues:
            raise ValueError(f"Tidak ada ucapan terdeteksi di {source.name}")
        metadata = ReleaseMetadata(language=args.lang, karaoke=False)
        with TemporaryDirectory(dir=folder) as tmp:
            for fmt, path in paths.items():
                WRITERS[fmt](cues, Path(tmp) / path.name, metadata=metadata)
            for path in paths.values():
                if not args.force and path.exists():
                    raise ValueError(f"{path} sudah ada")
                (Path(tmp) / path.name).replace(path)
                print(f"  {path} ({len(cues)} cue)")


def menu():
    print("SubASR", __version__, "| 1. Transkripsi   2. Pasang model   3. Cek runtime")
    choice = input("Pilih [1] > ").strip() or "1"
    lang = input("Bahasa [id] > ").strip() or "id"
    if choice in ("2", "3"):
        return ["setup" if choice == "2" else "doctor", lang]
    path = input("File video/audio > ").strip().strip('"')
    formats = input("Format [srt] atau all > ").strip() or "srt"
    return ["transcribe", "-l", lang, "-f", formats, "--", path]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="subasr")
    parser.add_argument("--version", action="version", version=__version__)
    cmds = parser.add_subparsers(dest="command", required=True)
    setup = cmds.add_parser("setup", help="Build TinyASR dan unduh model")
    setup.add_argument("languages", nargs="*", metavar="LANG")
    setup.add_argument("--rebuild", action="store_true")
    check = cmds.add_parser("doctor", help="Uji model dan runtime secara offline")
    check.add_argument("lang", nargs="?", default="id", choices=sorted(runtime.LANGS))
    cmds.add_parser("languages")
    cmds.add_parser("tui")
    run = cmds.add_parser("transcribe", aliases=["run"])
    run.add_argument("inputs", nargs="+")
    run.add_argument("-l", "--lang", default="id", choices=sorted(runtime.LANGS))
    run.add_argument("-o", "--output", type=Path)
    run.add_argument("-f", "--formats", type=parse_formats, default="srt")
    run.add_argument("--threads", type=int, choices=range(1, 17), default=2)
    run.add_argument("--beam", type=int, choices=[1, 2, 3, 4], default=4)
    run.add_argument("--force", action="store_true")
    args = parser.parse_args(argv or ["tui"])
    if args.command == "tui":
        return main(menu())
    if args.command == "languages":
        print(" ".join(sorted(runtime.LANGS)))
    elif args.command == "setup":
        langs = args.languages or ["id"]
        if set(langs) - runtime.LANGS.keys():
            parser.error("Kode tidak dikenal. Cek python -m subasr languages")
        runtime.setup(langs, args.rebuild)
        for lang in langs:
            doctor(lang)
    elif args.command == "doctor":
        doctor(args.lang)
    else:
        transcribe(args)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, RuntimeError, OSError, EOFError, subprocess.CalledProcessError) as exc:
        sys.exit(f"SubASR: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
