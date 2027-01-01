"""Build a pinned TinyASR C ABI and cache only the selected language packs."""
import gzip
import hashlib
import urllib.request
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

REV = "388ffb2eb7d3ba39d9c6b39272f2d6a47b1dc454"
ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "_runtime" / REV[:12]
SOURCE = HOME / "tinyasr"
LIB = HOME / ("tinyasr.dll" if os.name == "nt" else "libtinyasr.so")
VAD = HOME / "silero_vad.onnx"
LID = HOME / "tinylid.bin"
PAR = HOME / "tinypar.tpar"
PACKS = """id-ms en-ru-uk en-es-it-pt fr-de ja zh ko ar vi th-lo hi-mr-ur
am be bg-sr-hr-bs-sl-mk bn el en-fa en-km gu-bn-pa-si-or-as he hu-fi-et
ka-hy kk-ky ku lt-lv mn my nl-sv-no-da-is-af pl-cs-sk ro-sq ta-te-kn-ml
tg tk tr-az tt-ba uz yue""".split()
LANGS = {}
for pack in PACKS:
    for lang in pack.split("-"):
        LANGS.setdefault(lang, pack)


LANGS.pop("ku")
LANGS.update({"ku-Sorani": "ku", "ku-Kurmanji": "ku", "uz-Latn": "uz", "uz-Cyrl": "uz"})


def installed():
    return sorted(code for code in LANGS if model(code).is_file())


def model(lang):
    return HOME / (LANGS[lang] + ".tzf")


def ffmpeg():
    local = ROOT / "_runtime" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    executable = str(local) if local.is_file() else shutil.which("ffmpeg")
    if not executable:
        raise RuntimeError("Install FFmpeg atau taruh executable di _runtime/")
    return executable


def git(*args):
    return subprocess.check_output(["git", *args], cwd=SOURCE, text=True)


def fetch_source():
    SOURCE.mkdir(parents=True, exist_ok=True)
    if not (SOURCE / ".git").exists():
        git("init", "-q")
        git("remote", "add", "origin", "https://github.com/dkaraush/tinyasr.git")
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:limit=1048576")
    if not (SOURCE / "ready").exists():
        git("fetch", "--depth=1", "--filter=blob:limit=1048576", "origin", REV)
        git("checkout", REV, "--", "src", "Cargo.toml", "LICENSE")
        (SOURCE / "ready").touch()


def build():
    # Upstream builds staticlib by default. ctypes needs a shared library.
    manifest = SOURCE / "Cargo.toml"
    original = manifest.read_text(encoding="utf-8")
    changed = original.replace('["rlib", "staticlib"]', '["cdylib"]')
    if '["cdylib"]' not in changed:
        raise RuntimeError("Unexpected TinyASR Cargo.toml")
    manifest.write_text(changed, encoding="utf-8")
    subprocess.run(["cargo", "build", "--offline", "--release", "--lib",
                    "--features", "c-api", "--target-dir", "target"], cwd=SOURCE, check=True)
    shutil.copyfile(SOURCE / "target" / "release" / LIB.name, LIB)


def unpack(target):
    entries = git("ls-tree", "-r", "--name-only", REV, "models").splitlines()
    rel = "models/" + target.name + ".gz"
    if rel not in entries:
        raise RuntimeError(f"TinyASR pack missing at {REV}: {rel}")
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        out = Path(tmp) / target.name
        # Fetch the selected pack directly. Some Windows Git clients cannot
        # lazily fetch missing objects from a partial checkout.
        expected = git("rev-parse", f"{REV}:{rel}").strip()
        archive = Path(tmp) / "model.gz"
        url = f"https://raw.githubusercontent.com/dkaraush/tinyasr/{REV}/{rel}"
        with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as dst:
            shutil.copyfileobj(response, dst)
        digest = hashlib.sha1(f"blob {archive.stat().st_size}\0".encode())
        with archive.open("rb") as src:
            for chunk in iter(lambda: src.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"Unduhan rusak: {rel}")
        with gzip.open(archive, "rb") as src, out.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        out.replace(target)


def setup(languages, rebuild=False):
    ffmpeg()
    targets = list(dict.fromkeys([VAD, LID, PAR, *map(model, languages)]))
    if rebuild or not LIB.exists() or any(not p.exists() for p in targets):
        fetch_source()
    if rebuild or not LIB.exists():
        build()
    for target in targets:
        if rebuild or not target.exists():
            print("Installing", target.name, flush=True)
            unpack(target)
