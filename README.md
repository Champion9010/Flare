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

Grab **Flare.exe** from the [Releases](https://github.com/Champion9010/Flare/releases) page. Every push also builds one, which you can download under *Actions → Windows exe → Artifacts*. You don't need Python, and `SimConnect.dll` is bundled.

Double-click it to start. You can also run it from a terminal:
- `Flare.exe run --demo`
- `Flare.exe update-runways`
- `Flare.exe export landings.csv`

Windows SmartScreen may warn the first time you run it because the exe isn't code-signed. Choose *More info → Run anyway*.

Your logbook and runway data are kept in `%USERPROFILE%\.flare`.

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
