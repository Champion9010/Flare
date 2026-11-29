"""Write release-only values into flare/_build.py from environment variables (used by CI)."""
import json
import os
import re
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "flare" / "_build.py"
src = p.read_text(encoding="utf-8")
for name in ("MAPBOX_TOKEN", "LIVE_SERVER", "DISCORD_CLIENT_ID"):
    value = (os.environ.get(name) or "").strip()
    if value:
        src = re.sub(rf'^{name} = .*$', f"{name} = {json.dumps(value)}", src, flags=re.M)
        print(f"{name}: built in")
    else:
        print(f"{name}: not set")
p.write_text(src, encoding="utf-8")
