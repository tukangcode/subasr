"""Stage exactly one runtime and the shared Indonesian/Malay pack."""
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from subasr.runtime import HOME, LIB, SOURCE, VAD, LID, PAR, model

android = sys.argv[1:] == ["android"]
dest = ROOT / ("dist-android" if android else "dist")
runtime = dest / HOME.relative_to(ROOT)
runtime.mkdir(parents=True)
shutil.copytree(ROOT / "subasr", dest / "subasr", ignore=shutil.ignore_patterns("__pycache__"))
files = ["README.md", "THIRD_PARTY.md"]
if android:
    shutil.copytree(ROOT / "termux", dest / "termux")
    binary = SOURCE / "target/aarch64-linux-android/release/libtinyasr.so"
elif sys.platform == "win32":
    files.extend(["setup_windows.bat", "subasr.bat", "launch_gui.bat"])
    binary = LIB
else:
    files.append("setup_linux.sh")
    binary = LIB
for name in files:
    shutil.copyfile(ROOT / name, dest / name)
for path in (binary, VAD, LID, PAR, model("id"), SOURCE / "LICENSE"):
    shutil.copy(path, runtime)
