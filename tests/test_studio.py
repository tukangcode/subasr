import io
import json
import threading
import unittest
import urllib.request
from urllib.error import HTTPError
from unittest.mock import patch, Mock
from subasr import engine, studio
from subasr.segment import build_cues, transcript


class StudioTests(unittest.TestCase):
    def test_paragraph(self):
        words = [dict(text="Tes", start=0, end=.2), dict(text="\n\n", join=True),
                 dict(text="Baru", start=.25, end=.5)]
        self.assertEqual(transcript(words), "Tes\n\nBaru")
        self.assertEqual(len(build_cues(words)), 2)

    def test_replay(self):
        with patch.object(engine, "check") as check, patch.object(engine, "detect") as detect:
            lib = check.return_value
            lib.tinyasr_session_push.return_value = b'[]'
            lib.tinyasr_session_finish.return_value = b'[]'
            detect.return_value = ("id", .92)
            live = engine.Live()
            live.push(bytes(64000))
            lib.tinyasr_session_push.assert_not_called()
            live.push(bytes(128000))
            self.assertEqual(sum(c.args[2] for c in lib.tinyasr_session_push.call_args_list), 48000)
            live.push(final=True)
            lib.tinyasr_session_free.assert_called_once()
            lib.tinyasr_free.assert_called_once()

    def test_bad_pcm(self):
        with patch.object(engine, "check"):
            with self.assertRaises(ValueError):
                engine.Live().push(b'x')

    def test_failed_para_frees_model(self):
        lib = Mock()
        lib.tinyasr_set_para_file.return_value = 0
        with self.assertRaises(RuntimeError):
            list(engine.decode(lib, "asr", "vad", "id", 1, 1, io.BytesIO()))
        lib.tinyasr_free.assert_called_once()

    def test_studio_http(self):
        with studio.Studio(0) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = "http://" + server.host
                with urllib.request.urlopen(url) as response:
                    self.assertIn(server.key.encode(), response.read())
                with self.assertRaises(HTTPError) as err:
                    urllib.request.urlopen(url + "/info", b"")
                self.assertEqual(err.exception.code, 403)
                data = dict(format="srt", lang="id", cues=[dict(text="Hari ini", start=0, end=1)])
                req = urllib.request.Request(url + "/export", json.dumps(data).encode(),
                                             headers={"X-Studio":server.key})
                with urllib.request.urlopen(req) as response:
                    self.assertIn(b"Hari ini", response.read())
            finally:
                server.shutdown()
                thread.join()

    def test_replace_and_release(self):
        with studio.Studio(0) as server, patch.object(engine, "Live") as factory:
            fake = factory.return_value
            fake.lang, fake.probability = "id", None
            fake.push.side_effect = [
                [{"type": "commit", "words": [dict(text="Awal", start=0, end=1)]}],
                [{"type": "replace", "words": [dict(text="Final", start=0, end=1)]}]]
            token = server.mic("/start", "", b'{"lang":"id","threads":1,"beam":1,"low":false,"para":true}')["session"]
            server.mic("/pcm", token, b"")
            self.assertEqual(server.mic("/finish", token, b"")["text"], "Final")
            self.assertIsNone(server.live)
