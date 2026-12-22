# Flare — landing analysis for MSFS 2020 / 2024

Flare watches your flight through SimConnect. At touchdown it pops up your landing rate, and when the rollout ends (or you go around) it saves a full report to your logbook.

## What it measures

| | |
|---|---|
| **Touchdown** | Landing rate, taken from the sim's own latched *PLANE TOUCHDOWN NORMAL VELOCITY*. If that value is missing it falls back to vertical speed. Also: peak G, IAS/GS, pitch, bank, crab/drift angle, sideslip, wind, and head/tail/crosswind relative to the **runway** heading. |
| **Bounces** | Every re-contact, with its own sink rate, G, time airborne and height. |
| **Runway** | Airport and runway identified automatically. Distance past the threshold (accounts for displaced thresholds), centerline offset, touchdown-zone check, threshold crossing height and runway remaining. |
| **Flare** | Approach sink rate, flare height, how much the sink rate was reduced, time and distance from 50 ft to touchdown (float detection). |
| **Approach** | Stabilised-approach gates at 1000 ft and 500 ft: gear, sink > 1000 fpm, bank, speed band around your approach speed, glidepath (±0.7° of 3°) and lateral deviation. |
| **Rollout** | Distance and time to 30 kt, max and average deceleration, max centerline deviation. |
| **Score** | 0–100 score and grade, with a per-category breakdown. |

You also get a live web dashboard with charts for the vertical profile vs the 3° path, sink rate, speed/G and a top-down runway diagram. The logbook can be sorted and exported to CSV, and there's a compact overlay page for a second screen, a VR desktop tool or an OBS browser source.

## Download (Windows)

Grab **Flare.exe** from the [Releases](https://github.com/Champion9010/Flare/releases) page and double-click it. You don't need Python, and `SimConnect.dll` is bundled. Flare opens as its own desktop app using the Edge WebView2 engine that comes with Windows 10/11.

Windows SmartScreen may warn the first time you run it because the exe isn't code-signed. Choose *More info → Run anyway*.

**Code signing.** Release builds are signed automatically once the signing secrets are set. Flare uses [Azure Artifact Signing](https://learn.microsoft.com/azure/artifact-signing/) (formerly Trusted Signing), because certificate authorities no longer issue code-signing keys as downloadable files. Create an Artifact Signing account, an identity validation and a certificate profile in Azure. Then create an app registration with the *Artifact Signing Certificate Profile Signer* role and add these repository secrets: `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `SIGNING_ENDPOINT` (e.g. `https://eus.codesigning.azure.net/`), `SIGNING_ACCOUNT` and `SIGNING_PROFILE`. Without them, builds are unsigned as before.

- **Auto-update:** Flare checks GitHub for new releases at start-up and every hour, and shows a notice at the top of the map when one is out. It downloads them in the background and verifies their SHA-256. New versions are installed when you restart Flare, or straight away if you click **Restart now**. It never restarts by itself mid-flight. You can turn this off in ⚙ Settings. Keep `Flare.exe` in a folder you can write to (e.g. Desktop or Documents, not Program Files) so it can replace itself.
- **SimBrief:** enter your SimBrief username in ⚙ Settings and click **Import latest flight**. Each landing is then tagged with your flight number, route, aircraft and planned landing weight, and checked against the planned destination and runway (including diversions to the alternate). Re-import after generating a new OFP; Flare also re-imports automatically at start-up.
- **Map:** Flare opens on the 🗺 Map page, where you plan, start and follow a flight. It shows:
  - your aircraft live, with an altitude-coloured trail and your SimBrief route (curved SIDs and STARs with fix symbols, frequencies and altitudes; choose Simple, Detailed or Custom under the map's layers);
  - traffic and your own aircraft drawn with an icon for their type (see **✈ Map icons** in the Hangar);
  - any logged flight, with playback and departure and landing markers;
  - optional VATSIM and IVAO traffic and online ATC sectors;
  - your plan's SIDs and STARs (from SimBrief), drawn in their own colours and named.

  The flight card's ⋯ menu has the flight's actions: report a diversion, edit the route, copy the plan, cancel it, pause tracking, autosave and real-time sync.
- **Hangar:** the 🛩 Hangar page keeps your aircraft by registration, with where each one is parked, its flight hours, flights and distance. Pick one when you plan a flight on the map. Every logged flight moves its aircraft to the arrival airport and adds the block time; a registration Flare hasn't seen is added automatically. Flights logged against the wrong aircraft can be moved to the right one from the aircraft's page, with their hours.

  Maps come from **Mapbox** (Dark, Light, Streets and Satellite) when a token is available, otherwise from free CARTO/OpenStreetMap tiles. Map data is © OpenStreetMap contributors, and the ATC sector data comes from the VATSpy data project. Tower airspace is Flare's own set, `flare/data/airspace.json.gz`, built by `tools/build_airspace.py` from the FAA's class B, C and D airspace (public domain) and [openAIP](https://www.openaip.net)'s control zones ([CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), changed: matched to airports, joined and simplified; credited on the map), and refreshed weekly by the *Airspace data* workflow. Zones missing from both, worked out from the descriptions countries publish in their AIPs (Thailand, Viet Nam, Chile, Mongolia and Brazil so far), are in `tools/airspace_fixes.json` with their source; never copy them from VATGlasses, Navigraph or other licensed data. The approach areas that a tower also works when no approach controller is on (Faro and Madeira, as Portugal's AIP says) are listed in `SHARED` in the build script. For airports it doesn't have, control zones are read from the Navigraph or X-Plane navdata on your PC, where there is any.

  To build the Mapbox map into releases, create a free account at mapbox.com. Then add a **public** token (it starts with `pk.`) as a repository secret named `MAPBOX_TOKEN` (GitHub → Settings → Secrets and variables → Actions). Restrict the token's scopes to reading styles and tiles.

  **Flare pilots on the map** come from the Flare live service in `server/`, a Cloudflare Worker with one Durable Object that holds positions in memory. CI deploys it on every push to `main` and builds its address into the app. To set this up, add a Cloudflare API token as the repository secret `CLOUDFLARE_API_TOKEN`, made from the "Edit Cloudflare Workers" template. If the token can see more than one Cloudflare account, also add `CLOUDFLARE_ACCOUNT_ID`. To test the service locally, run `npm install` and then `npx wrangler dev` in `server/`, and point Flare at it with `FLARE_SERVER=http://127.0.0.1:8787`.

  **Leaderboard and Flare Premium.** The same service stores completed flights for the leaderboard, using SQLite inside its Durable Object. Premium is a flag on each pilot. Set it with `python tools/premium.py <Flare ID> on` (add `--days 30` for a time-limited membership) or `off`. Those commands need the admin password, which is the `FLARE_ADMIN_TOKEN` repository secret; CI copies it into the service as its `ADMIN_TOKEN` secret.

  **Flare Premium is free and not for sale.** Pilots turn it on for themselves in Settings. Before selling anything again, get openAIP's OK in writing for its airspace data: its licence is non-commercial, though openaip.net says paid apps may ship the data as long as the data itself isn't what's sold. The service still handles Lemon Squeezy webhooks at `/v1/billing/lemonsqueezy` and licence keys, only so that subscriptions and keys from before keep working until they end (secrets `LS_WEBHOOK_SECRET`, `LS_STORE_ID`, `LS_PRODUCT_ID`; `LS_CHECKOUT_MONTHLY` only gives the billing page's address). The admin password (`FLARE_ADMIN_TOKEN`) must be at least 16 characters.

  **Discord status** needs a Discord application. Create one at discord.com/developers/applications, upload Flare's logo as a Rich Presence art asset named `flare`, and add the Application ID as the repository secret `DISCORD_CLIENT_ID`.
- **Friends:** the 👥 Friends page shows your friends and, once you've both added each other's Flare ID, their flight history with their full flight, departure and landing reports (charts, coaching and replay included). Your own flights are shared with friends who've added you back, newest 300, never with your network ID; your flight notes go along as remarks only if you switch on *Share notes as remarks*. Switch off *Share my flights* there to stop and remove them. When someone adds you, a notification pops up (Add back or Ignore) and the Friends button shows a count of new requests; you're also told when someone you added adds you back. Friends also show in green on the map, and the map's **Friends flying** button (or **Show on map** on the Friends page) jumps to a friend's aircraft and follows it.
- **Other pilots' flights:** hover an aircraft on the map for a card with a photo of the airframe, the Flare pilot's name, callsign, route, type, altitude and network. Click a Flare pilot for their flight: block times against the schedule, the flight plan with both airports' weather, the flight's statistics and the screenshots they posted on this flight, with a link to their profile.
- **Screenshots on the map:** **📷 Post a screenshot** on the map (or paste one with Ctrl+V) pins it where your aircraft is, as a camera on every Flare pilot's map until your flight is over (it comes off the map when the flight is logged), and adds it to your profile's gallery, where it stays. Hover a camera for a preview, click it to see it big and give it a ♥; your most liked screenshots lead your profile. The service keeps the pictures for 30 days.
- **Teams:** the 🛡 Teams page starts a team (a virtual airline, squadron or group of friends) or joins one with its invite code. Each team shows its members and who's flying now, its totals for the week, month, year or all time and its latest flights; teammates show on the map in the team's colour, and the 🏆 Ranks page has a team leaderboard, and each team has its own chat.
- **Themes:** light and dark (neutral greys, or white), with Flare orange as the accent.
- **Setup wizard and auto-start:** on first start, a short wizard helps you:
  - pick your language and simulator;
  - import your SimBrief flight;
  - install the in-sim panel;
  - choose to start Flare automatically with MSFS (through the sim's `exe.xml`, keeping other add-ons' entries) and/or with Windows.
- **Changelog:** see [CHANGELOG.md](CHANGELOG.md). Flare shows "What's new" after each update, and the full history in Settings.
- **X-Plane 12 and 11:** Flare reads X-Plane over its built-in UDP data protocol, so no plugin is needed. By default Flare listens for MSFS and X-Plane at the same time and uses whichever one is flying. For X-Plane on another PC, set its address in ⚙ Settings → Simulator. From the command line: `Flare.exe run --sim xplane --xplane 192.168.1.20`. The MSFS-only parts are the in-sim panel and the sim's own touchdown-rate value; for X-Plane, Flare measures the landing rate from vertical speed.
- **Languages:** English, Deutsch, Français and Español. Flare follows your Windows language automatically, or you can pick one in ⚙ Settings → Language. Coaching tips, badges, the welcome tour, share cards and the in-sim panel are all translated.
- **Stats and personal bests:** the 📈 Stats page shows your all-time bests (softest landing, best landing and departure, longest flight), your weekly trends (average score and landing rate) and a table per aircraft and per airport. A 🏅 pop-up appears when you set a new personal best.
- **Weather at touchdown:** each landing shows the wind written like a weather report (METAR), with gusts measured over the last minute, plus visibility, temperature, QNH and precipitation. There's a new "Gust Buster" badge, and coaching for gusty days.
- **Backup and restore:** in ⚙ Settings, back up your whole logbook and settings to `Documents\Flare Backups`, or restore from a backup. Your current logbook is kept as a copy.
- **Welcome tour:** a short tour on first start; you can replay it from Settings.
- **Replay:** **▶ Replay** on any landing or departure plays back the last minute and a half of the approach, or the whole takeoff roll and climb-out. You get:
  - **Two views:** a side view with the aircraft at its real pitch against the 3° glidepath, and a top-down view of the runway.
  - **Live readouts:** height, V/S, IAS, GS, pitch, bank and G.
  - **Controls:** play/pause (space bar), speeds from 0.5× to 4×, a scrubber, and a zoom to the final 30 s or the rotation.
- **Aircraft profiles and coaching:** Flare works out the class of aircraft from its title and your SimBrief type: light aircraft, turboprop, business jet, narrow-body or wide-body. You can override it in Settings. Each class has its own targets:
  - **Landing:** the ideal landing rate range and flare height.
  - **Takeoff:** the ideal rotation rate.
  - **Tail-strike pitch:** set per class, with specific limits for long types like the A321, 737-900 and 777-300.

  Every landing and departure gets plain-English coaching tips: what went well, and what to change next time (flare height, float, crab, centerline, touchdown point, stability, rotation, gear, tailwind and more). The top tip also shows in the in-sim panel.
- **Flights:** each departure is paired with its landing into one flight, from block-off to block-on. A flight shows:
  - **Times:** taxi-out, air time, taxi-in and block time.
  - **Distance:** flown and great-circle.
  - **Altitude, speed and fuel:** cruise altitude, max ground speed, and fuel used and remaining.
  - **Grade:** a combined flight grade (40% departure, 60% landing).
  - **Charts:** altitude, speed and fuel, plus a route map.
  - **SimBrief comparison:** route, trip burn and block time against the plan.

  Spawning on approach still logs a flight, and slewing in the air doesn't break one. The logbook has a **Flights** tab with totals (block hours, distance, airports) and CSV export.
- **Departures:** every takeoff is analysed and logged automatically, alongside your landings. You get:
  - **Runway and roll:** departure runway, intersection departures, ground-roll distance and time, runway remaining at liftoff, and centerline tracking.
  - **Rotation and liftoff:** Vr, liftoff speed and rotation rate (°/s). Pitch at liftoff is shown as a tail-strike check.
  - **Initial climb:** time to 1,000 ft, climb rate, bank, any sink after liftoff, and gear-up time.
  - **Wind:** head/tail/crosswind on the runway.
  - **Score:** a departure score with a breakdown, and its own share card.
  - **SimBrief check:** whether you departed from the planned origin and runway, and actual takeoff weight against the plan and maximum.

  The logbook has **Landings** and **Departures** tabs, each with stats and CSV export. Landings now also show the actual landing weight and flag overweight landings.
- **Badges:** there are 38 achievements in bronze, silver, gold and platinum, across Milestones, Landing skill, Streaks, Departures, Explorer and Just for fun. Examples: Butter, Greaser, Bullseye, Crosswind Master, Butter Streak, Straight A's, Textbook Rotation, Gate to Gate, Perfect Flight and Kangaroo.
  - **Unlocking:** they're earned automatically, with a pop-up when you unlock one.
  - **Where to see them:** the 🏆 Badges page shows progress bars and the landing or departure that earned each badge. Reports list the badges they earned, and the Logbook page shows your latest ones.
  - **Existing logbooks:** your existing history is scored when you update, so you start with the badges you've already earned.
- **Search, tags and trash:** search the logbook by anything, or with filters such as `route:EGLL-KJFK`, `tag:cargo`, `aircraft:A320` and `after:2026-01-01` (click **?** for the full list). Tag flights from their report. Deleted flights, landings and takeoffs go to the 🗑 Trash for 30 days, where you can restore them.
- **Import from CSV:** **⇪ Import CSV** brings in flights from another logbook or a spreadsheet, with a preview of what Flare found before anything is saved.
- **Punctuality:** flights flown to a schedule show how early or late they arrived, and the logbook shows your on-time percentage and average delay.
- **Add-on scenery:** Flare finds the add-on airports installed in MSFS (Community folder) and X-Plane (Custom Scenery), marks them on the map and your flight card, and lists them in ⚙ Settings.
- **Go-around altitude:** the arrival airport on the map shows its published missed-approach altitude, from MSFS's own approach data or X-Plane's procedure files.
- **Logbook:** the 📒 Logbook page (the old Home screen) shows your next SimBrief flight (or a prompt to import one), a ready check (sim connection, runway data, SimBrief, in-sim panel), your stats and recent landings. Away from the map, touching down switches to the analysis automatically.
- **Share card:** the **Share** button on any landing makes a 1200×630 image of the landing, with the rate, grade, G, wind, touchdown distance, centerline and a runway strip. **Copy image** puts it on the clipboard to paste into Discord. **Save PNG** saves it to `Pictures\Flare`. **Copy text** gives a one-line summary.
- **In-sim panel:** open ⚙ Settings → **In-sim panel** → **Install**, then restart MSFS. A Flare button appears in the MSFS toolbar. It shows live AGL, V/S, IAS and G, plus your last landing (rate, grade, G, wind, runway, touchdown distance and centerline). It works in VR and on a single monitor. The panel shows whatever Flare serves, so it updates along with Flare. It supports MSFS 2020 and 2024 (Microsoft Store and Steam).
- **Overlay:** the **Overlay** button opens a small always-on-top window with live data and your last landing. It shows the same view as the in-sim panel. For OBS, use `http://localhost:8765/overlay?bg=transparent`, which appears only on touchdown.
- **Runway database:** downloaded automatically on first start. You can refresh it from Settings.

Your logbook, settings and log file (`flare.log`) are kept in `%USERPROFILE%\.flare`.

Command-line options still work: `Flare.exe run --demo`, `--ui browser` (dashboard in your browser instead), and `--host 0.0.0.0` (view from a tablet).

## Releasing a new version

1. Bump `version` in `pyproject.toml` and `__version__` in `flare/__init__.py`.
2. Add a section for the new version at the top of `CHANGELOG.md`. A test fails if it's missing.
3. Merge to `main`. When the Windows build passes, CI creates the `v<version>` tag and release, uses the changelog section as the release notes, and attaches `Flare.exe`. Every running copy then auto-updates and shows "What's new".

## Install & run from source (Windows, with MSFS)

Requires Python 3.10+. No third-party packages are needed.

```bat
pip install .
flare update-runways      :: one-time download of the worldwide runway database (OurAirports)
flare run                 :: opens http://localhost:8765
```

Flare also needs `SimConnect.dll`. It looks for it in these places, in order:
1. `FLARE_SIMCONNECT_DLL`
2. next to the package
3. the MSFS SDK (`C:\MSFS SDK\SimConnect SDK\lib`)
4. the copy bundled with `pip install SimConnect`

Options:
- `--host 0.0.0.0`: view the dashboard from a phone or tablet
- `--port`, `--db`, `--runways`, `--no-browser`

Overlay: `http://localhost:8765/overlay`. Add `?hold=1` to keep the card visible, or `?bg=transparent` for OBS.

## Try it without the sim

```
flare run --demo --speed 4
```

Demo mode flies endless synthetic approaches into EGLL and EGKK. These runway coordinates are approximate.

## Development

To build the exe yourself on Windows: `pip install pyinstaller` and then `pyinstaller packaging/flare.spec`.
The `Windows exe` workflow does this on every push, then tests the exe and uploads it. Pushing a `v*` tag also publishes a GitHub release.

```
python -m pytest
```

Code layout:
- `flare/detector.py`: state machine that handles pauses, slews, bounces and touch-and-gos
- `flare/analysis.py`: all the metrics and the scoring
- `flare/sources/`: SimConnect via ctypes, with data requested every sim frame, plus the demo generator

## Development

- `python -m pytest -q tests` runs the tests. CI runs them on Python 3.10 to 3.13 (`.github/workflows/checks.yml`).
- `ruff check flare tests tools` and `mypy` check the code; the modules mypy checks are listed in `pyproject.toml`. Add a module there once it passes.
- The app page is `flare/web/index.html`, with its styles in `flare/web/css/flare.css` and its scripts in `flare/web/js/`. The scripts are plain scripts that share globals and load in the order listed in `index.html`; `start.js` runs the start-up and must load last.
- `node tests/ui/smoke.js 8765` opens every view in a real browser against a running `python -m flare run --demo --ui none` and fails on any JavaScript error.

The local web server only accepts requests addressed to `localhost`, an IP address or a local PC name. Changes (POST/DELETE) are accepted only from this PC and only with the `X-Flare: 1` header, so other websites can't drive Flare.
