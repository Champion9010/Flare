# PyInstaller spec: builds a single-file, windowed Flare.exe (run from the repository root).
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH).parent
datas = [
    (str(root / "flare" / "web"), "flare/web"),
    (str(root / "flare" / "data"), "flare/data"),
    (str(root / "CHANGELOG.md"), "flare"),
]
binaries = []
hiddenimports = ["flare.sources.simconnect", "flare.sources.demo", "flare.gui", "flare._build"]

dll = os.environ.get("FLARE_SIMCONNECT_DLL")
if dll and Path(dll).is_file():
    binaries.append((dll, "."))   # lands next to the app; found via sys._MEIPASS

try:  # pywebview (desktop window) and its WebView2 / pythonnet pieces
    for name in ("webview", "clr_loader", "pythonnet"):
        d, b, h = collect_all(name)
        datas += d; binaries += b; hiddenimports += h
    hiddenimports += ["clr"]
except Exception as e:
    print("pywebview not bundled:", e)

a = Analysis(
    [str(root / "packaging" / "flare_exe.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "unittest", "pydoc", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Flare",
    icon=str(root / "packaging" / "flare.ico"),
    console=False,
    upx=False,
)
