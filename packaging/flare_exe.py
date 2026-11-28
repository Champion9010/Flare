"""PyInstaller entry point for Flare.exe (a windowed app: no console).

Double-clicking runs the desktop app. Output that would go to a console is
written to %USERPROFILE%\\.flare\\flare.log; fatal errors are shown in a dialog.
"""
import os
import sys
from pathlib import Path


def _fallback_streams():
    if sys.stdout is None or sys.stderr is None:      # windowed exe has no console
        home = Path(os.environ.get("FLARE_HOME", Path.home() / ".flare"))
        home.mkdir(parents=True, exist_ok=True)
        f = open(home / "console.log", "a", encoding="utf-8", errors="replace", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass


if __name__ == "__main__":
    _fallback_streams()
    try:
        from flare.cli import main
        code = main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    except Exception:
        import traceback
        tb = traceback.format_exc()
        sys.stderr.write(tb)
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "Flare crashed:\n\n" + tb[-1500:], "Flare", 0x10)
        code = 1
    sys.exit(code or 0)
