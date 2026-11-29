# Changelog

All notable changes to Flare. Newest first.

## [0.19.2] - 2026-11-29

### Security
- **Checkout links use a secret token.** Each checkout link now carries a private, unguessable token for your account instead of your public Flare ID. Before this, a purchase could have been linked to someone else's account.
- **Only real Flare Premium purchases count.** Payments and licence keys are accepted only for the live Flare Premium product. Test-mode purchases, keys from other products or shops, and anything arriving before the store is configured are all refused.
- **Licence keys can't be shared indefinitely.** A key links at most as many PCs as it allows. Links are removed when you deactivate a PC, and when a key is disabled, refunded or expires.
- **Repeated guessing is limited.** The server now limits licence attempts and admin password attempts per hour.

## [0.19.1] - 2026-11-29

### Added
- **Private mode.** Appear offline to other Flare pilots with one click from the live map panel. A 🕶 Private indicator in the top bar shows you're hidden; click it to become visible again. You leave other pilots' maps, and your public live-tracking page, straight away. Your flights are still logged and still count on the leaderboard.

## [0.19.0] - 2026-11-29

### Added
- **Flare Premium**, a monthly or yearly subscription, available from Settings → Flare Premium. Checkout runs through Lemon Squeezy, and premium switches on within seconds of paying. Premium includes:
  - **Premium badge and your own colour** on your aircraft and name, on the live map and the leaderboard.
  - **Public pilot profile with live flight tracking**: a link anyone can open in a browser, showing your stats, recent flights and where you're flying right now.
  - **Cloud logbook**: every finished flight is backed up and can be restored on any PC.
  - **Flight parties**: create a party and share its code. Members show in purple on each other's maps. Anyone can join a party.
  - **Stream overlay for OBS**, showing live altitude, speed, vertical speed and heading plus your latest landing result, with themes and layouts to choose from.
  - **Early access** to new Flare versions before everyone else.
- **Licence keys.** Activate your key on a new PC, and your Flare ID, leaderboard stats and cloud logbook move with it.
- **Manage subscription** opens Lemon Squeezy's billing portal, where you can cancel, change your card or download invoices.
- **Traffic trails.** VATSIM, IVAO and Flare aircraft now leave trails. Click any aircraft to see its whole trail since Flare started, coloured by altitude. Trails can be switched off in the map panel.

### Changed
- Online traffic on the map refreshes every 15 seconds instead of 30.

### Removed
- POSCON traffic and ATC.

## [0.18.1] - 2026-11-29

### Fixed
- Importing from SimBrief failed with "'list' object has no attribute 'get'" when parts of the flight plan were empty, for example a plan without a route list.

## [0.18.0] - 2026-11-29

### Added
- **Leaderboard.** Global rankings across all Flare pilots. Rank pilots by flight time, number of flights, distance, average landing score or smoothest landing, for today, this week, this month, this year or all time. There are also rankings for the busiest airports and the most-flown aircraft. The top three get gold, silver and bronze medals, and your own position and totals are pinned at the top.
- **What counts.** Completed flights count automatically, including ones already in your logbook. Flights where you slewed or teleported don't count.
- **Your name and opting out.** Choose the name shown on the leaderboard, or opt out completely, in Settings → Leaderboard.
- **Flare Premium badge.** Premium members show a gold crown badge on the leaderboard and on the live map, ready for when Flare Premium launches.

## [0.17.3] - 2026-11-29

### Changed
- The Flare live service has a new address. Update to keep seeing Flare pilots on the map.

## [0.17.2] - 2026-11-29

### Added
- **The Flare live service is switched on.** Flare pilots now appear on each other's maps in orange, and friends added by Flare ID appear in green.

## [0.17.1] - 2026-11-29

### Changed
- Release builds now set up the Flare live service. This build went out before the service was ready, so it has no changes for users.

## [0.17.0] - 2026-11-29

### Added
- **Friends.** Add friends by their Flare ID or their VATSIM/IVAO CID, and they show in green on the map. You can also click any aircraft and choose "Add friend". Your own Flare ID is in Settings → Flare live map.
- **Aircraft details.** Click any aircraft to see its callsign, pilot, network, altitude, ground speed, heading, aircraft type, route and CID.
- **Traffic and ATC totals.** Each network shows its own count, plus a total for everything switched on.

### Changed
- **Smooth zooming.** All traffic is now drawn on a single canvas, so thousands of aircraft no longer make zooming and panning stutter. Wheel zoom also moves in finer steps.
- **Network colours.** Each network has its own colour (VATSIM grey, IVAO sky blue, POSCON purple), with a colour dot by each toggle. Flare pilots are orange and friends are green.
- **Full-window map.** The map now fills the whole window below the header.
- **Theme changes.** Switching between light and dark now re-colours the open map straight away.

## [0.16.0] - 2026-11-29

### Added
- **Flare pilots on the live map.** Everyone flying with Flare now appears on each other's map in orange, showing callsign, aircraft, route and simulator. You can turn this off or set your own callsign in Settings → Flare live map. Only your position, altitude, speed, callsign, aircraft type and planned airports are shared, and you drop off the map a minute after you stop flying.
- **Airport layout.** Zoom in on an airport to see taxiways (with their names), aprons, terminals, numbered stands and gates, from OpenStreetMap.
- **Controller details.** Click an online sector or airport badge to see the callsign, controller name, position, frequency, time online and the controller's info text.
- **Approach and local control areas.** These are now drawn as their own airspace, for example Jersey Control (EGJJ_C_APP / EGJJ_C_CTR) and London Heathrow approach. The outlines come from the SimAware TRACON project.

### Changed
- **One world on the map.** Zooming out stops when the world fills the window, instead of repeating the map side by side. You can now zoom in further, down to stand level.
- **Selected sector highlight.** Clicking a sector highlights its own airspace outline instead of drawing a square box around it.
- **New free fallback map.** Without a Mapbox token, Flare now uses OpenStreetMap tiles recoloured to match the theme. CARTO's free tiles had started showing "API key required".

### Fixed
- Settings and other dialogs opened behind the map when the Map view was showing.

## [0.15.0] - 2026-11-29

### Added
- **Mapbox maps**, the same map provider Volanta uses. There are Dark, Light, Streets and Satellite styles, with Mapbox and OpenStreetMap credits.
- **Mapbox token:**
  - the release build can include a Mapbox token, so the map works out of the box;
  - users can paste their own public token in Settings → Map instead;
  - without a token, or if Mapbox rejects it, Flare falls back to the free OpenStreetMap-based map automatically.

## [0.14.0] - 2026-11-29

### Added
- **Live map** built on OpenStreetMap data:
  - your aircraft and its trail, coloured by altitude from green on the ground to purple above FL400;
  - your SimBrief route as a dashed line with waypoint names;
  - follow mode, and dark, light and OpenStreetMap styles.
- **Flight maps with playback:** any flight can be opened on the map. You get:
  - the trail coloured by altitude, the planned route, and departure and landing markers with their stats;
  - playback from 10× to 300×, showing elapsed time, altitude, ground speed, distance and fuel.
- **Online networks:** VATSIM, IVAO and POSCON traffic and ATC, each switchable on and off. Online centre and FSS sectors are drawn as outlines from the VATSpy data, and airport controllers (delivery, ground, tower, approach, ATIS) as badges. Feeds refresh every 30 s.
- **Light and dark themes:** neutral greys and blacks, or clean white, with Flare orange as the only accent. Switch between automatic, light and dark from the header.

### Changed
- The flight track is recorded every 5 s, instead of every 10 s.
- A landing or takeoff no longer switches away from the map page; it just shows its pop-up.

## [0.13.0] - 2026-11-29

### Added
- **Setup wizard** on first start, replacing the welcome tour. It lets you:
  - pick your language and simulator;
  - enter your SimBrief username and import your flight;
  - install the in-sim panel for each MSFS version found;
  - turn on auto-start.
- The wizard can be run again any time from Settings.
- **Start Flare when MSFS starts:** Flare adds itself to the sim's `exe.xml` launch list. Other add-ons' entries are kept, and a backup is made first.
- **Start Flare with Windows**, minimised.
- **Changelog:** a "What's new" window after each update, and the full history in Settings. GitHub release notes now come from this changelog.

### Changed
- Opening Flare when it's already running no longer shows an error; the second copy just steps aside.

## [0.12.0] - 2026-11-29

### Added
- **X-Plane 12 and 11 support** over X-Plane's built-in UDP data protocol, with no plugin needed.
- **Simulator auto-detection:** Flare listens for MSFS and X-Plane at once and follows whichever is flying.
- **Simulator settings:** a Simulator section in Settings, with an X-Plane address field for X-Plane on another PC. Also available as the `--sim` and `--xplane` options.

## [0.11.0] - 2026-11-29

### Added
- **German, French and Spanish.** This includes coaching tips, badges, the welcome tour, share cards and the in-sim panel. Flare follows your Windows language, or you can pick one in Settings.

### Fixed
- Every file is now read and written as UTF-8 on Windows.

## [0.10.0] - 2026-11-29

### Added
- **Personal bests** for softest landing (overall, per aircraft and per airport) and for best landing and departure scores, with pop-ups when you set one.
- **Stats page** with your all-time bests, weekly trends and tables per aircraft and per airport.
- **Weather at touchdown**, written like a weather report (METAR), with gusts measured over the last minute, plus visibility, temperature, QNH and precipitation.
- **"Gust Buster" badge**, and coaching for gusty days.
- **Backup and restore** of the whole logbook and settings. Your current logbook is kept as a copy when you restore.
- **First-run welcome tour.**

### Fixed
- Downloads, such as CSV export, now work inside the desktop window.

## [0.9.0] - 2026-11-29

### Added
- **Approach and takeoff replay:**
  - a side view with the aircraft at its real pitch against the 3° glidepath;
  - a top-down view of the runway;
  - live readouts;
  - play/pause, speeds from 0.5× to 4×, a scrubber, and a zoom to the final 30 s or the rotation.

## [0.8.0] - 2026-11-29

### Added
- **Aircraft classes:** Flare detects light aircraft, turboprops, business jets, narrow-bodies and wide-bodies from the aircraft and your SimBrief type. You can override the class in Settings.
- **Class-specific targets** for landing rate, flare height, touchdown zone, rotation rate and tail-strike pitch.
- **Coaching:** plain-English tips on every landing and departure. The top tip also shows in the in-sim panel.

### Fixed
- Aircraft names like "A320neo" and "777-300ER" are now recognised correctly.

## [0.7.0] - 2026-11-29

### Added
- **Flights:** each departure is paired with its landing, from block-off to block-on. A flight records:
  - taxi-out, air time, taxi-in and block time;
  - flown and great-circle distance;
  - cruise altitude and fuel used;
  - a combined grade.
- **Flight report** with altitude, speed and fuel charts and a route map, compared with your SimBrief plan.
- **Flights tab** in the logbook, with totals and CSV export.
- **Fuel on board** is now read from the sim.

## [0.6.2] - 2026-11-29

### Added
- **Flare branding:** the new app icon, the wordmark in the header and on share cards, and a navy, sky-blue and orange colour scheme.

### Fixed
- The MSFS 2024 toolbar button was blank. The icon is now installed where both MSFS 2020 and 2024 look for it.

## [0.6.0] - 2026-11-29

### Added
- **Badges:** 38 achievements in four tiers, with progress bars, unlock pop-ups and a Badges page. Your existing logbook history counts.

## [0.5.1] - 2026-11-29

### Fixed
- A slow flight load in MSFS 2024 could log a fake landing at the gate.

### Changed
- Flight phases and liftoff decisions are now written to `flare.log`.

## [0.5.0] - 2026-11-29

### Added
- **Departure analysis:**
  - Vr, liftoff speed and rotation rate;
  - pitch at liftoff (tail-strike check);
  - ground roll and runway remaining;
  - centerline tracking;
  - initial climb and gear-up time.
- **Departures tab** with stats, and departure share cards.
- **Takeoff and landing weight** compared with your SimBrief plan, with an overweight-landing warning.

## [0.4.1] - 2026-11-29

### Fixed
- The Overlay window now shows live data and your last landing straight away.

## [0.4.0] - 2026-11-29

### Added
- **Home screen:** your next SimBrief flight, a ready check, stats and recent landings.
- **Shareable landing card:** copy it as an image, save it as a PNG, or copy it as text.

## [0.3.0] - 2026-11-28

### Added
- **In-sim toolbar panel** for MSFS 2020 and 2024, installed from Settings. No MSFS SDK is needed.

## [0.2.1] - 2026-11-28

### Fixed
- The rollout now ends at 40 kt taxi speed.

### Changed
- **Runway matching** falls back to the aircraft heading when the GPS track isn't available.
- **Charts** keep more detail around touchdown.
- **SimBrief:** the generated date and enroute time now display correctly.

## [0.2.0] - 2026-11-28

### Added
- **Desktop window** in place of a browser tab.
- **Auto-update** from GitHub releases. Updates are verified with SHA-256 and installed on restart, never mid-flight.
- **SimBrief import:** landings are tagged with your flight and checked against the plan.
- **Settings:** SimBrief, updates and the runway database. The runway database now downloads automatically.

## [0.1.0] - 2026-11-28

### Added
- **First release:** landing analysis for MSFS over SimConnect.
  - **Touchdown:** landing rate, G-force, speeds, wind, pitch, bank and crab.
  - **Bounces** and **runway and touchdown-zone** analysis.
  - **Approach:** flare and stabilised-approach checks.
  - **Rollout** and an overall **score**.
- Local dashboard, logbook with CSV export, and an overlay.
- Single-file Windows `Flare.exe`, built automatically.
