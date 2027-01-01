import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock
import wave

from subasr import engine, runtime
from subasr.__main__ import main, WRITERS
from subasr.segment import build_cues


def word(text, start, join=False):
    return dict(text=text, start=start, end=start + .25, join=join)


class SubtitleTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "tes hari ini.mp4"
        self.source.touch()

    def test_split_and_join(self):
        cues = build_cues([word("Halo", .25), word(",", .5, True), word("bro!", .8),
                           word("Ya", 1.1), word("Terima", 4), word("kasih", 4.5)])
        self.assertEqual([c.text for c in cues], ["Halo, bro!", "Ya", "Terima kasih"])
        self.assertEqual(cues[0].start, .25)
        self.assertEqual(cues[2].end, 4.75)
        self.assertEqual(build_cues([word("你", 0), word("好", .3, True)])[0].text, "你好")

    def test_outputs_and_overwrite(self):
        with patch.object(engine, "recognize", return_value=[word("Selamat", 3661.2)]):
            main(["run", str(self.source), "-f", "all"])
            for fmt in WRITERS:
                data = self.source.with_suffix("." + fmt).read_text(encoding="utf8")
                self.assertIn("Selamat", data)
                if fmt == "srt":
                    self.assertIn("01:01:01,200 --> 01:01:01,450", data)
                if fmt == "json":
                    self.assertEqual(json.loads(data)["metadata"]["language"], "id")
            with self.assertRaises(ValueError):
                main(["run", str(self.source)])

    def test_batch_collision(self):
        other = self.source.with_suffix(".mp3")
        other.touch()
        with self.assertRaisesRegex(ValueError, "bentrok"):
            main(["run", str(other), str(self.source), "--force"])

    def test_silence(self):
        with patch.object(engine, "recognize", return_value=[]), self.assertRaises(ValueError):
            main(["run", str(self.source)])
        self.assertFalse(self.source.with_suffix(".srt").exists())

    def test_models(self):
        self.assertEqual(runtime.model("id"), runtime.model("ms"))
        self.assertEqual(runtime.model("en").name, "en-ru-uk.tzf")

    def test_final_drain(self):
        lib = Mock()
        lib.tinyasr_file_next.side_effect = [None, json.dumps([word("Hai", 0)]).encode(), None]
        out = list(engine.decode(lib, "asr", "vad", "id", 2, 4, io.BytesIO(bytes(64000))))
        self.assertEqual(out[0]["text"], "Hai")
        lib.tinyasr_file_finish.assert_called_once()
        lib.tinyasr_file_free.assert_called_once()
        lib.tinyasr_free.assert_called_once()

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_real_ffmpeg(self):
        wav = self.source.with_suffix(".wav")
        with wave.open(str(wav), "wb") as f:
            f.setparams((2, 2, 44100, 0, "NONE", ""))
            f.writeframes(bytes(44100 * 4))
        lib = Mock()
        lib.tinyasr_file_next.return_value = None
        with patch.object(engine, "check", return_value=lib):
            self.assertEqual(list(engine.recognize(wav, "id", 1, 1)), [])
            self.assertEqual(lib.tinyasr_file_push.call_args.args[2], 16000)
