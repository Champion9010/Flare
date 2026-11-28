"""PyInstaller entry point for Flare.exe.

Double-clicking the exe runs `flare run`. If startup fails, the window is kept
open so the error can be read instead of vanishing.
"""
import sys

from flare.cli import main

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    try:
        code = main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    except Exception:
        import traceback
        traceback.print_exc()
        code = 1
    if code and getattr(sys, "frozen", False) and len(sys.argv) == 1:
        input("\nFlare stopped with an error. Press Enter to close...")
    sys.exit(code or 0)
