"""Grant or remove Flare Premium for a pilot, by their Flare ID.

    python tools/premium.py 12345678 on              # premium with no end date
    python tools/premium.py 12345678 on --days 30    # premium for 30 days
    python tools/premium.py 12345678 off

Asks for the admin password (the FLARE_ADMIN_TOKEN repository secret) unless FLARE_ADMIN_TOKEN is set.
"""
import argparse
import getpass
import json
import os
import time
import urllib.error
import urllib.request

SERVER = os.environ.get("FLARE_SERVER", "https://flare-live.flaresim.workers.dev").rstrip("/")

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("flare_id", type=int)
ap.add_argument("state", choices=["on", "off"])
ap.add_argument("--days", type=int, help="premium ends after this many days")
a = ap.parse_args()
token = os.environ.get("FLARE_ADMIN_TOKEN") or getpass.getpass("Admin password: ")
until = int((time.time() + a.days * 86400) * 1000) if a.days else 0
req = urllib.request.Request(SERVER + "/v1/admin/premium", method="POST",
                             data=json.dumps({"fid": a.flare_id, "premium": a.state == "on", "until": until}).encode(),
                             headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}",
                                      "User-Agent": "Flare-admin"})
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        print(json.dumps(json.load(r), indent=2))
except urllib.error.HTTPError as e:
    print(f"Refused ({e.code}): {e.read().decode(errors='replace')}")
