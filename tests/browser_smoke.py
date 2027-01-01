"""Linux CI only. Chrome's fake input device plays synthetic Indonesian speech."""
from pathlib import Path
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from subasr.studio import Studio

wav = Path("demo.wav").resolve()
with Studio(0) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"), args=[
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
        "--use-file-for-fake-audio-capture=" + str(wav)])
    page = browser.new_page(viewport={"width": 1200, "height": 850})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
    try:
        page.goto("http://" + server.host)
        page.wait_for_selector('#lang option[value=id]', state="attached")
        page.set_input_files("#file", wav)
        page.click("#run")
        page.wait_for_selector(".cue textarea")
        print("File:", page.inner_text("#info"), page.locator(".cue textarea").first.input_value())
        page.locator(".cue textarea").first.fill("Tes suntingan")
        with page.expect_download() as download:
            page.click("#save")
        assert "Tes suntingan" in download.value.path().read_text(encoding="utf8")
        page.set_viewport_size({"width": 360, "height": 760})
        page.click("#micTab")
        page.click("#run")
        page.wait_for_function("document.getElementById('confirmed').textContent.length > 0 || document.getElementById('partial').textContent.length > 0")
        print("Live:", page.inner_text("#live"))
        page.click("#run")
        page.wait_for_selector(".cue textarea")
        print("Final:", page.locator(".cue textarea").first.input_value())
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert not errors, errors
    finally:
        print("Studio:", page.inner_text("#status"), errors)
        browser.close()
        server.shutdown()
