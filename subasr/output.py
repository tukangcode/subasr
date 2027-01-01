"""Shared CLI and Studio output routines."""
from .export.ass import write_ass
from .export.json_io import write_json
from .export.lrc import write_lrc
from .export.metadata import ReleaseMetadata
from .export.srt import write_srt
from .export.vtt import write_vtt


def write_txt(cues, path, metadata=None):
    path.write_text("\n".join(c.text.replace("\n", " ") for c in cues) + "\n", encoding="utf8")


WRITERS = dict(srt=write_srt, vtt=write_vtt, ass=write_ass, lrc=write_lrc,
               json=write_json, txt=write_txt)


def export(fmt, path, cues, lang, text=""):
    if fmt == "txt" and text:
        path.write_text(text + "\n", encoding="utf8")
    else:
        WRITERS[fmt](cues, path, metadata=ReleaseMetadata(language=lang, karaoke=False))
