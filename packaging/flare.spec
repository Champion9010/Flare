# PyInstaller spec: builds a single-file Flare.exe (run from the repository root).
import os
from pathlib import Path

root = Path(SPECPATH).parent
datas = [
    (str(root / "flare" / "web"), "flare/web"),
    (str(root / "flare" / "data"), "flare/data"),
]
binaries = []
dll = os.environ.get("FLARE_SIMCONNECT_DLL")
if dll and Path(dll).is_file():
    binaries.append((dll, "."))   # lands next to the app; found via sys._MEIPASS

a = Analysis(
    [str(root / "packaging" / "flare_exe.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["flare.sources.simconnect", "flare.sources.demo"],
    excludes=["tkinter", "unittest", "pydoc", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Flare",
    console=True,
    upx=False,
)
