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

# Version details in the exe's Properties (publisher, product, version): unsigned programs without them look
# more suspicious to antivirus heuristics.
import re
version = re.search(r'__version__ = "([^"]+)"', (root / "flare" / "__init__.py").read_text(encoding="utf-8")).group(1)
nums = tuple((int(x) for x in re.findall(r"\d+", version)[:4]))
nums = nums + (0,) * (4 - len(nums))
version_info = None
try:
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    version_info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0),
        kids=[StringFileInfo([StringTable("080904B0", [
            StringStruct("CompanyName", "Champion9010"),
            StringStruct("FileDescription", "Flare - landing analysis for flight simulators"),
            StringStruct("FileVersion", version),
            StringStruct("InternalName", "Flare"),
            StringStruct("LegalCopyright", "Champion9010"),
            StringStruct("OriginalFilename", "Flare.exe"),
            StringStruct("ProductName", "Flare"),
            StringStruct("ProductVersion", version)])]),
            VarFileInfo([VarStruct("Translation", [0x0809, 1200])])])
except Exception as e:
    print("No version info in the exe:", e)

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
    version=version_info,
)
