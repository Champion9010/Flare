# Changelog

All notable changes to Flare. Newest first.

## [1.19] - 2026-12-31

### Added
- **Change the aircraft while you're flying.** If the plan has the wrong registration, click the aircraft under your callsign on the flight card (or **⋯ ▸ Change aircraft**), type the right registration or pick one from your hangar, and press **Set**. You can change the type too. The rest of the flight carries on as it was: your SimBrief plan, times, route and trail. The photo and the live map show the new aircraft, and so do the take-off already in your logbook and the finished flight, whose hours go to the right aircraft in your hangar. Importing the same SimBrief plan again keeps your change.

### Fixed
- **A registration typed in Edit route is used.** With an aircraft from your hangar picked, typing a different registration in **Plan your flight** was ignored and the hangar aircraft's stayed.

## [1.18] - 2026-12-28

### Fixed
- **MSFS starts again after you quit it with Flare still open.** When Flare was started by MSFS (**Start Flare when MSFS starts**), Steam and the Xbox app could count the sim as still running until Flare was closed too, so it wouldn't launch again. Flare now moves itself out from under the sim as it starts, so you can leave it open and it reconnects when the sim is back. Flare also no longer reconnects to a sim that's in the middle of closing, which could keep it from closing completely, and it notices sooner when MSFS has gone without saying so.

## [1.17.1] - 2026-12-22

### Added
- **Why a landing was overweight, from your OFP.** An overweight landing's report now has a **Why it was overweight** section that compares the flight with your SimBrief OFP: zero fuel weight, take-off fuel and weight, trip fuel burned, fuel at landing and landing weight, planned and actual. It says in plain words what made the difference: an aircraft loaded heavier than planned, extra fuel, less fuel burned than planned, landing early or diverting, an OFP made for another type, or an OFP that was already at (or over) the maximum landing weight. If you flew without importing your plan, Flare gets your latest OFP from SimBrief after the landing and uses it when it's for that flight (your SimBrief name has to be in Settings). Overweight landings already in your logbook, and your friends', are explained too, from the take-off weight and trip fuel kept with the flight.

### Changed
- **Bigger map in the logbook.** The map of your flights above the logbook list is now about twice as tall on most screens. It grows with Flare's window, taking about two-thirds of its height, so there's more room to see your routes.

## [1.16.14] - 2026-12-21

### Added
- **More ways to start a flight: import a flight plan file, type a route, or plan on SimBrief.** The **New flight** card on the map now offers, alongside **Import from SimBrief**: **Plan on SimBrief**, which opens SimBrief's planner in the Web panel (or your browser) and then waits, so the plan you generate there is imported by itself as soon as it's ready (**Check now** looks straight away, **Stop** gives up waiting); **Import a file**, which reads MSFS (.pln), X-Plane (.fms), Little Navmap (.lnmpln), Navigraph/Aerosoft (.flp) and Garmin (.fpl) flight plans; and **Enter a text route**, where you paste or type a route such as `EGLL/27R N0450F350 CPT3F CPT UL9 KONAN EIDW`. A file or route fills in **Plan your flight** (airports, route and cruise level) so you can check it and add your callsign and aircraft before you start. **Plan your flight** also has a **Plan on SimBrief** button that opens SimBrief with what you've typed already filled in. A flight planned in Flare now draws its whole route on the map: the file's own waypoints, or the route's fixes and airways from the AIRAC navdata on your PC (Navigraph's or X-Plane's), instead of a straight line between the airports.
- **90 aircraft now have their own icon on the map.** Airliners, regionals, bizjets, turboprops, light aircraft, helicopters and a few military types (A320 family, 737 Classic/NG/MAX, 747, 757, 767, 777, 787, A330, A340, A350, A380, A220, E-Jets, CRJs, ERJs, MD-80, MD-11, DC-10, Dash 8, King Air, Caravan, C172, SR22, Global, Gulfstream, C-17, A400M, B-52 with its eight paired engines, Concorde and more) are drawn from their real proportions instead of a shared family shape: the 787's long thin wings, the MD-11's third engine, the CRJ's tail engines, two- or four-engine layouts, and the right size for each type. Close variants (A321neo, 747-200, MD-83 and others) use the nearest one. The **✈ Map icons** list shows them all, and looking a code up highlights its icon.
- **Hover an aircraft to see its route to the destination.** Hovering another pilot on the map now draws their filed flight plan from where they are to where they're going, as a dashed line in their colour with each waypoint named (zoom in a little to see the names) and the destination marked. Airways are followed fix by fix, and oceanic coordinates (50N020W and the like) are placed too. The route stays drawn for the aircraft whose flight you've opened. Waypoints come from the AIRAC navdata on your PC: Navigraph's (from the Fenix and other add-ons that keep it current) or X-Plane's. Without either, the line goes through any coordinates in the route straight to the destination. Flare pilots' routes show once they're on this version.
- **Flare opens on the screen you left it on.** Flare now remembers which screen its window was on, where, how big it was and whether it was maximised, and opens there next time, including when it restarts itself to install an update. The launch screen shows up on that screen too. If that screen isn't connected any more, Flare opens on your main screen as before, and a window that's bigger than its screen now is shrunk to fit.
- **Save a Web panel tab.** Open a page in the Web panel (Navigraph Charts, say) and press **☆** next to the address bar to save the tab under a name ("Charts" is suggested for Navigraph Charts). A saved tab gets its own button on the bar at the map's right edge, under **New Tab**: click it to open the panel straight on that page, and again to put it away. Saved tabs have a ★ instead of a ×, so they can't be closed by accident, and they're kept when you close and reopen Flare. Press **★** to remove one (the page stays open as an ordinary tab). Up to 6 tabs can be saved. **New Tab** on that bar now does what it says: it opens a fresh, empty tab ready for an address (an empty tab you already have is reused), and clicking it again puts the panel away. The **Save** button stays in view when the panel is narrow.

### Changed
- **Flare Premium is free.** It's no longer for sale: open Settings ▸ Flare Premium and press **Turn on Flare Premium** to get all of it (your own colour, cloud logbook, flight parties, stream overlay, autosave and the rest). It stays a switch because it backs your finished flights up to the Flare service; turn it off whenever you like.
- **Towers show their real airspace on the map.** When a tower is online on VATSIM or IVAO, the map now draws the control zone it really works, with a solid outline (Keflavik next to Reykjavik, say), instead of an estimated shape round the runways. The zones are Flare's own set, built into the app and refreshed every week: the FAA's class B, C and D airspace for the US, openAIP's control zones for most of the rest of the world, and zones drawn from the official descriptions in the Thai, Vietnamese, Chilean and Mongolian AIPs: about 3,150 zones including Heathrow, Frankfurt, Paris, Sydney, Toronto, New York, Bangkok, Hanoi and Santiago. For airports it doesn't have (China, Egypt, Ukraine and Ecuador mostly), Flare uses the control zone in the AIRAC navdata on your PC, Navigraph's or X-Plane's. After that come the tower outlines VATSIM's own maps have, and only then an estimate, which is still dashed. Towers that share a control zone are listed together on it. Faro's and Madeira's towers work the approach area around them as well, so it's drawn with their control zone while no approach controller is online. (1.16.11 used the VATGlasses project's data for this; Flare no longer downloads it.)
- **Bigger aircraft look bigger, and aircraft on the ground are smaller.** On the map, an A380 or 777 now draws close to twice the size of an A320, and small aircraft like a Cessna stay big enough to spot, so you can tell the heavies apart at a glance. All aircraft icons are a little bigger than before. Aircraft on the ground (taxiing or parked) draw at about two-thirds of their size, so busy airports are easier to read and the ones flying stand out. Your own aircraft shrinks on the ground too.

### Fixed
- **Drag the map round the world.** Dragging the map east or west used to stop dead at the edge of the world, so you couldn't look across the Pacific or past it. The map now carries on round: the world repeats as you drag, and aircraft, their trails and hover cards, ATC areas, airports, routes and everything else on the map show on whichever side of the date line you're looking at, so Honolulu's ATC no longer vanishes as you drag west past 180°. ATC areas, routes and trails are always drawn in one piece, the short way across 180°, never as long lines across the whole map. North and south still stop at the poles.
- **The estimated on-blocks time matches your aircraft's.** In the air, the flight card worked out your arrival from the straight-line distance to the destination at your current ground speed, so on a long flight it came out close to an hour early (a cruise tailwind counted all the way down, the slow descent and approach not at all). It now follows your plan: with a SimBrief plan it uses the planned time left from where you are along the nav log, which allows for the forecast winds and the descent the way your aircraft's FMS does, then adds the taxi in. Without SimBrief times it uses the distance left along your route, with the descent flown slower. **To go**, **Time to go** and the progress bar follow the route too. Straight to the destination is still used when you're well off the route or diverting.

## [1.15.6] - 2026-12-18

### Added
- **A bar on the map's right edge for the OFP and the Web panel.** A slim bar down the right of the map has **OFP** and **New Tab** buttons: OFP slides your SimBrief OFP out from the right (OFP, Times, Weights, Flight Log, Winds, ICAO FPL, Weather and NOTAMs), and New Tab opens the Web panel beside the map. Click again to put either away. Without a SimBrief plan, OFP says how to get one.
- **STARs, transitions and VIAs from your Navigraph data.** Flare now reads the Navigraph database that the Fenix A320 keeps current through Navigraph Hub, so the arrival lists work with the latest AIRAC (the form says which cycle) even before the sim is running. Without it, Flare asks MSFS or reads X-Plane's data as before. When none of them has the airport, the form now says why.
- **Your arrival from the AIRAC, drawn on the map.** When you set up the arrival, the **STAR**, **TRANS** and **VIA** boxes now offer the arrival airport's STARs (only the ones for the runway you picked), the chosen STAR's transitions and the approach transitions to your runway, read from the sim's own navdata: MSFS's AIRAC (Navigraph's when you have it installed) over SimConnect, or X-Plane's CIFP files. Press **Set** and the map draws the real procedure: the STAR from its transition through to your runway's part (magenta, named with its transition), then the approach from the VIA down the final approach to the runway (orange, e.g. "ILS 12 via BIG"), with every fix named. With no VIA, the best approach to your runway (ILS first) is drawn. The flight card shows the approach next to TRANS, STAR and VIA. You can still type any procedure the navdata doesn't have; it's kept as typed.
- **Web panel: a browser beside Flare, for Navigraph Charts and more.** The new **🌐 Web** button on the left bar opens a panel on the right of the window with an address bar (type an address, or words to search), back, forward and reload, and browser tabs (**+** for a new one, middle-click or **×** to close). It starts on Navigraph Charts, with quick links to SimBrief, ChartFox, SkyVector and VATSIM, and **↗** opens the page in your own browser. Drag the panel's left edge to make it wider; the map and pages make room for it. In the desktop app each tab is a real Edge browser, so sites that can't be shown inside other pages (Navigraph among them) work, and your sign-ins are kept between launches. Your tabs come back next time you open Flare.
- **See which friends have Flare Premium.** On the Friends page, friends with Flare Premium now have the gold Premium badge next to their name, a gold ring round their picture and a **Premium** tag beside **Friends**. Their profile page shows the badge next to their name too. It shows once they've added you back.
- **Every pilot picks a pilot name.** The setup wizard now asks for your pilot name straight after the welcome, and you can't go on without one (at least 2 characters), even if you skip the rest of setup. If you set Flare up before this and never chose a name, Flare asks for it once when it starts, so friends see your name instead of "Flare pilot 12345678". The name can't be cleared in Settings or on your profile any more.
- **Hover your own aircraft for its card.** Your own aircraft on the map now shows the same card as other pilots': the photo of the aircraft from your hangar, your pilot name and Premium badge, callsign, route, type, altitude and ground speed. Clicking it still shows your route.

### Changed
- **STAR, TRANS and VIA are dropdowns.** When Flare has navdata for the arrival airport, the three boxes are now dropdowns like the arrival runway: STAR and VIA list what serves your runway, TRANS lists the chosen STAR's transitions, and they update as you change the runway or STAR. Without navdata they stay boxes you type in.
- **Ground speed on the hover card.** Hovering any aircraft now shows its ground speed next to its altitude.

### Fixed
- **No scrollbar on the flight card.** The flight card on the map still scrolls when it's taller than the window (with the runway and procedure editor open, say), but without the scrollbar down its side, and the navdata note under the editor is down to one short line.
- **The route on the map now ends where your STAR starts.** When the plan has no route through the STAR's first fix, the dashed route line now goes to that fix instead of straight to the airport.
- **The map fills the window again when you close the Web panel.** Closing (or opening) the panel now redraws the map at its new width, instead of leaving a grey strip where the panel was.
- **Other pilots' cards show the photo they've set.** The card and flight panel now show the picture a pilot has for that aircraft in their hangar (their own, or the Planespotters.net one with its credit), sent with their position. Before, Flare looked the registration up on Planespotters.net itself, which often failed and left the plain aircraft icon. When a pilot has no photo set, Flare still looks one up, now also through the window when Planespotters.net turns Flare away.

### Notes
- Flare now also sends the address of your hangar photo for the aircraft you're flying (and its photographer's name, for a Planespotters.net photo) with your position on the live map. The live service needs a deploy for this (`cd server && npm run deploy`).

## [1.14.1] - 2026-12-17

### Added
- **See who's flying when you hover an aircraft on the map.** Hovering an aircraft now shows a card with a photo of the airframe (from Planespotters.net, when the pilot has a registration in their plan), the Flare pilot's name with their Premium badge, their callsign, route, aircraft type, altitude and network. VATSIM and IVAO pilots get the same card, without the Flare name.
- **Click a Flare pilot for their flight.** Clicking a Flare pilot's aircraft (or a VATSIM/IVAO pilot who's also flying with Flare) opens a flight panel: the pilot's name at the top (click it to open their Flare profile if they're your friend, or to add them), the aircraft photo with the photographer's credit, the callsign, flight number, type and registration, and the off and on blocks times, actual or estimated, against the schedule, with **Early**, **On time** or **Late**. Three tabs:
  - **Flight plan**: the departure and arrival airports with their names and live weather (QNH, temperature, wind and VFR/MVFR/IFR). Click one to open its airport panel.
  - **Statistics**: how far they've flown and how far is left, with a progress bar, plus altitude, ground speed, heading, time since off blocks, simulator, network and Flare ID.
  - **Screenshots**: the screenshots they've posted on the map on this flight, the most recent large; click one to see it full size and give it a ♥.

  While it's open, the panel keeps up with the flight, their path so far is drawn on the map with a dashed line to where they're going, **⌖** flies the map to them, **▴** folds the panel away, and **‹ Back** or Esc closes it.

### Changed
- **Screenshots come off the map when the flight is over.** A screenshot you post now shows as a camera on the map only for the flight you took it on: when Flare logs that flight, its cameras come off everyone's map, so the map isn't left full of old cameras. The screenshots stay in your profile's gallery, with their likes, and your most liked still lead your profile. If Flare never logs the flight (for example the sim was closed mid-flight), they come off the map after a day.

### Notes
- To fill in the flight card, Flare now also sends your registration, flight number, off blocks time and scheduled block times with your position on the live map, when your plan has them. Your pilot name shows on the card unless you're hidden from the leaderboard. The live service needs a deploy for this (`cd server && npm run deploy`); until then the card shows what it already has, and screenshots stay on the map for a week as before.

## [1.13.3] - 2026-12-14

### Added
- **Screenshots on the map, with likes.** While the simulator is connected, click **📷 Post a screenshot** at the top right of the map, or just paste one (Ctrl+V) anywhere on the map, drop one on the window or pick a file. Add a caption if you like and click **Post**. The screenshot is pinned where your aircraft is at that moment and shows as a camera on every Flare pilot's map for a week. It's also added to your profile's gallery, with where it was taken. Hover a camera to see a preview, who posted it and how long ago; click it to see it full size with the flight's callsign, route and aircraft, step through the others with **‹ ›**, and give it a **♥**. Your own are orange; you can take one off the map from there (it stays in your gallery), and deleting it from your gallery takes it off the map too. Untick **Show it on the map for other Flare pilots** to only add it to your gallery; that's the default in private mode. (The button only shows while the simulator is connected, because the pin goes where your aircraft is; to add pictures any time, use your profile's Gallery.) Turn the cameras off with **Screenshots** under the map's Layers.
- **Your most liked screenshots lead your profile.** Each screenshot on the map shows its likes on your profile (♥), and your top screenshots are now the ones you've starred, then the most liked, then the newest. Your friends see your total likes with your profile.
- **Worst landings on Ranks.** A new **Worst landings** tab on the Ranks page, all in good fun. Pick what to show: the **hardest touchdowns** and the **most bounces** (each row one landing, with the pilot, aircraft, airport, how long ago, and tags for its bounces and an unstable approach), or the pilots with the most **unstable approaches** (unstable at the 1,000 or 500 ft gate). The worst gets the wooden spoon 🥄, and each comes with a word on how it went, from *Honestly, not bad* to *Call the engineers 🔧*. It counts the flights you fly from this version on; pilots hidden from the leaderboard aren't shown.

### Changed
- **A new look for profiles.** Your profile and your friends' pages share a fresh design. At the top, your background picture (or your colour) with a frosted name card on it: your picture in an orange ring (gold with Premium), your name, your streak 🔥, callsign, Flare ID and badges as small tags, and your bio. Under the cover, one bar with your headline numbers: flights, flight time, distance, average score and streak (a friend's shows their flights, block time, distance, average landing and smoothest landing). Your top screenshots are now a mosaic, the first one large and the next two beside it, each with its caption; **See all ›** opens your gallery. The Statistics, Badges, Flights and Gallery tabs are underlined tabs, and each statistic has its own icon.

### Fixed
- **Top screenshots show the whole picture.** With only one top screenshot, it was stretched across the whole page and cut down to a thin strip. Top screenshots now keep their shape: one is shown as a single picture, two side by side, and three as one large picture with two smaller ones beside it.
- **A friend's numbers no longer sit over their banner.** On a friend's page the Flights, Block time, Distance, Avg landing and Smoothest cards overlapped the bottom of the coloured banner. They're now in their own bar under it.

### Notes
- With each flight uploaded for the leaderboard, Flare now also sends how many times the landing bounced and whether the approach was unstable. Flights already uploaded aren't sent again, so the Worst landings board fills up from the flights you fly from now on.
- The Flare service keeps a smaller copy of each posted screenshot (1,600 px and a 420 px preview), your aircraft's position, altitude, callsign, type and planned airports, and your pilot name, for 30 days; after that the pictures are deleted and only the like count stays. You can post up to 30 screenshots a day.

## [1.12.6] - 2026-12-13

### Added
- **Your profile.** The **Profile** button at the bottom of the left rail now opens a profile page instead of Settings. At the top: your name, a few lines about you (your bio), your callsign, your daily streak 🔥 and your Premium badge, over a background picture of your choice, with your own profile picture (which also shows on the Profile button). **✎ Edit profile** changes your name and bio, your picture and your background, and links to your account settings. Your name is the one shown on the leaderboard, the live map and to your friends. Under that, your top screenshots and four tabs:
  - **Statistics**: flights, flight time, distance, landings, airports, countries, aircraft types, average score, daily streak, smooth landings, days flown and screenshots. Under them, a **Flights flown** graph shows how many flights you flew in each month, January to December, with the year's total; hover a month to see its number, and use **‹ ›** to look back at earlier years.
  - **Badges**: your milestone badges and their levels.
  - **Flights**: every flight, newest or oldest first, with a search box: type a route such as *EGKK-KMCO* (either way round), an airport, aircraft, registration or flight number. Click a route to see every flight on it, and **📷＋** to add screenshots to that flight.
  - **Gallery**: your screenshots. Add them with the button or drop them on the page. Click one to see it full size, give it a caption, link it to a flight, **★ star** it to show it among your top screenshots, or use it as your background. Pictures stay on this PC and are made smaller as they're added (2,560 px at most).
- **Friends see your profile.** On a friend's page you now see their profile picture, their background, their bio, their daily streak 🔥, their best badges and their top screenshots (click one to see it full size, with its caption). Only friends who've added you back can see yours. Your pictures are sent to the Flare service made smaller (screenshots 1,280 px, background 1,600 px, picture 256 px), and only when they change. To keep your profile to yourself, turn off **Share my profile** on the Friends page: what was shared is removed from the service straight away.
- **Click an airport on the map for its details.** Click an airport's code on the map (the airports shown with online traffic or ATC), your plan's departure or arrival airport, or an add-on scenery mark. A panel opens with the airport's ICAO and IATA codes, its name and its live weather (QNH, temperature, wind and VFR/MVFR/IFR/LIFR; hover for the full METAR), and three tabs:
  - **Statistics**: the local time and UTC offset, the country, your rank at the airport (Visitor, Familiar, Regular, Local, Home base, by the flights you've logged to or from it) with your progress to the next one, the Flare pilots who flew there most this month, and Flare flights there this week and today.
  - **Online ATC**: who's controlling the airport on VATSIM and IVAO: the centre and approach sectors that cover it, its tower, ground and delivery, and its ATIS with the full text, each with its frequency.
  - **Live traffic**: arrivals and departures on Flare, VATSIM and IVAO, with callsign, aircraft, pilot, network, where they're coming from or going to, and how far out they are. A Flare pilot also flying on a network is listed once. Click a row to show that aircraft on the map.

  The panel refreshes every 30 seconds while it's open; close it with ✕ or Esc.
- **Turn autosave on or off in Settings.** ⚙ Settings → *In flight* now has **Autosave my flight every … min**: untick it if you don't want Flare saving your MSFS flight, or pick how often it saves (2 to 30 minutes).

### Fixed
- **Friends on VATSIM are listed and drawn once.** A Flare pilot also flying on VATSIM or IVAO could show up twice on the map and in *Friends flying*: once under their Flare name and once under their VATSIM name. This happened on group flights where several pilots load the same plan (so share its callsign), and when the two feeds' altitudes disagreed by more than 600 ft (common at cruise). Flare now matches each pilot to the nearest aircraft with their callsign, allows for the altitude difference, and, while you're connected to a network, shares your network callsign rather than your plan's.
- **Removing an aircraft no longer empties the hangar.** After you removed one, the hangar showed no aircraft at all until you opened it again. The others were never gone: the hangar just failed to reload. It now updates straight away.
- **An aircraft added when you start a flight shows its photo on the map straight away.** When you started a flight in an aircraft that wasn't in your hangar, Flare added it but its photo only appeared on the map's flight card after you'd opened the Hangar and gone back. Planespotters.net often turns Flare's own photo requests away, and only the Hangar page then asked for the photo from Flare's window. The flight card now does that too, and checks for the new aircraft's photo every few seconds until it arrives.

## [1.11.3] - 2026-12-12

### Added
- **Go-around altitude on the map.** The arrival airport now shows its published missed-approach altitude under it, in amber (*↻ Go-around 3,000 ft*): the altitude you climb to after a go-around, for the approach you're most likely to fly (on your arrival runway, ILS first). Hover it to see the altitude for each approach to that runway. In MSFS it comes from the sim's own approach data; in X-Plane (and for MSFS pilots with X-Plane installed, before MSFS is running) from X-Plane's procedure files. Always check the chart.
- **Go-around altitude and decision altitude on the flight card.** Under the runway and procedure chips, the flight card now shows your arrival's **↻ Go-around** altitude (amber) and its **DA** (red): the arrival runway's threshold elevation + 200 ft, the standard CAT I decision height. Hover either one for the details. The chart's published minimums can be higher, so check it.

### Fixed
- **Add-on scenery only lists the scenery you've added.** Some people saw thousands of airports marked as installed. Flare now only looks in your **Community** folder (not the sim's Official folder), and leaves out packages that cover the whole world rather than add airports, such as Navigraph navdata, AIRAC updates and global airport or AI traffic packs (any package with more than 400 airports).
- **Scenery in Community2024 is found.** MSFS 2024 also reads a *Community2024* folder beside Community, and Flare now looks there too. MSFS 2024 packages without BGL files are matched by the airport codes in their scenery folders' names.
- **Exclusion and light-removal packages aren't listed as scenery.** Packages such as BARS removals and XPGuard exclusions only remove things at airports, so they're no longer counted as add-on airports.
- **More of your add-on airports are found.** Packages sorted into folders several levels deep in Community (e.g. *Community/Airports/Europe/UK/…*) are now found, and encrypted payware that's only recognised by the airport code in its name is picked up as soon as the airport database has downloaded, instead of after the next restart.

## [1.10.9] - 2026-12-11

### Added
- **Milestone badges with levels.** Nine badges now grow with you: **Landings**, **Departures**, **Airports**, **Countries**, **Continents**, **Aircraft types**, **Daily streak** (days in a row with a landing), **Smooth landings** (150 fpm or softer) and **Days flown**. Each has 5 to 7 levels, from bronze to platinum. The 🏆 Badges page shows the level you're on, your progress to the next one and a pip for each level (hover it for when you earned it, click it to open that landing). Countries and continents are worked out from the airports' ICAO codes. Your logbook is counted again when you update, so you get the levels you've already flown for, and the old one-off milestone badges (Wheels Down, Centurion, Globetrotter…) are now levels of these.
- **Your daily streak.** The Badges page shows how many days in a row you've landed and your best run.
- **Christmas Delivery Run.** A Christmas event until New Year: land at 12 different airports in at least 4 countries between 1 and 31 December to earn an exclusive 🎅 badge. It unlocks the moment you land the last one, and it's yours to keep after the event ends. The Badges page shows how far you are and the airports you've delivered to; while you fly, the flight card shows your progress and whether your destination would count.
- **Booked ATC on the map (VATSIM).** Positions booked on VATSIM now show from 2 hours before they're due on until they log on (as VATSIM Radar shows them well ahead): their sectors in grey with a dashed edge, and their airport letters in grey. Hover or click one for "Booked from 17:45 to 20:00z". They're also listed, greyed out, in **ATC on your route** with their booked times, and never marked *Now* or *Next*.
- **Hovering a controlled area, or its name, shows a card** with the area's name, then each position: its frequency and controller, or for a booked one its times (e.g. *Budapest Approach · LHBP_APP · Booked from 17:45 to 20:00z*). Clicking the name opens the controller details, like clicking the area. Area names have a layer of their own above the other map markers, and Flare shows their card itself, the way it does for the airports' letters (on some maps the names didn't react at all). An approach area's name now sits along the top of the area, clear of its airport's label (which covered it, so hovering it did nothing), and aircraft under a name no longer show their tooltip over the card.
- **Hover the A to read the ATIS.** Hovering an airport's yellow **A** on the map opens its ATIS: the callsign, frequency, controller and rating, the information letter and the full text, with any web address as a link.
- **Map icons for more types:** the Embraer C-390 (E390), GippsAero Airvan (GA8), Flight Design CT (FDCT) and Falco F8L.

### Changed
- **ATC on your route skips approach areas you'll fly over.** An approach area along the way is only listed if your plan has you below FL195 where you cross it: going by SimBrief's planned altitudes, or by a typical climb and descent for plans without them. In flight, you're only shown as with an approach controller while you're below that height. Departure and arrival approach are always listed.
- **Controllers by the levels they cover.** Many areas say in their name which levels they cover: *London TMA East (Up to FL245)*, *Adria Radar (Upper FL335+)*, *Stavanger Offshore (Below FL85)*. Flare now uses that. **ATC on your route** lists such an area only if your plan has you within its levels where you cross it, and only shows you as *Now* with it while you are. In flight, any area whose levels you're outside is drawn faintly on the map (approach areas that don't say still count as ending at FL195).
- **Approach areas fade on the map while you're above them.** Above FL195, approach areas are drawn faintly so the ones under you don't look like your airspace. They're back to normal once you descend below FL195.
- **ATC on your route drops your departure's controllers once you've left**, instead of keeping them listed as *Passed*.
- **The controller card shows the controller's rating** (S1, C1…) next to their name on VATSIM.
- **End flight is quicker to hold.** The hold is now 0.8 seconds instead of 1.5, and a new setting under ⚙ Settings → *In flight* turns the hold off, so one click ends the flight.
- **New badges and levels show in the badge toast, the flight report and the home tile**, with the level you reached. The home tile's *Next up* shows the milestone closest to its next level and, during an event, your progress in it.
- **The runway diagram follows you to the turn-off.** A landing report's runway diagram now draws your path all the way until you leave the runway, as vAMSYS does, instead of stopping at 40 kt. The landing is logged once you've turned off (or stopped, or after a minute at taxi speed); ending the flight before then still logs it. The rollout figures (distance and time to taxi speed, deceleration) still end at 40 kt.
- **984 ft aiming point.** The aiming point is now 984 ft (300 m) from the threshold, as ICAO paints it and vAMSYS uses, instead of 1000 ft: on the runway diagram, the approach charts' glidepath line and the glidepath check in the stabilised-approach gates.

### Fixed
- **ATC on your route works with SimBrief plans again.** With a SimBrief plan loaded, the panel only said "Flare isn't responding." Since 1.9, SimBrief route points carry extra details about each fix, and the route ATC lookup misread them and failed. It now reads them correctly, and if the lookup ever fails again the panel says so instead of reporting that Flare isn't responding.
- **No more Flare.exe.old left behind after an update.** The new version now keeps trying to delete the old copy until the previous version has fully closed, instead of trying once while it was still locked.

## [1.9.3] - 2026-12-10

### Added
- **Your SimBrief OFP on the map.** When your plan comes from SimBrief, **📄 SimBrief OFP** at the top right of the map slides the full flight plan in from the side, so you can read it without leaving the map. Along the top are the ZFW, payload, fuel, take-off weight, flight time, cruise altitude, cost index and distance, then the route (click it to copy). Tabs show the **OFP** text as SimBrief prints it, **Times** (scheduled against estimated out, off, on and in), **Weights** (load, planned against maximum weights with the margin, and the fuel plan), the **Flight Log** (each fix with its airway, altitude, distance, time, ETA, fuel remaining, wind and ground speed; in flight, the fixes you've passed are dimmed and the next one is highlighted), **Winds** (at each fix and at the levels around your cruise), the **ICAO FPL** (with Copy), **Weather** (METAR and TAF for the departure, arrival and alternate) and **NOTAMs** (with a filter). **PDF** opens SimBrief's PDF of the plan. Press Esc or ✕ to close it. Weights follow your unit setting.

### Fixed
- **Add-on scenery finds more of your airports.** Flare now reads every airport in a scenery file (some files were read as having none), finds packages you keep in folders of their own inside the Community folder ("Community/Airports/…"), packages linked in by add-on managers, Marketplace add-ons in MSFS 2024's Official folder, and Marketplace airports whose package name doesn't include the ICAO code (it's read from the scenery file names instead). Big packages with photo scenery are searched airport files first. In X-Plane, scenery kept outside Custom Scenery (listed in scenery_packs.ini) is found too, and the default Global Airports pack is no longer counted as an add-on. Everything is scanned again once after updating.
- **Aircraft photos: see why there isn't one, and try again.** An aircraft's page in the hangar now says what happened when Flare looked for its photo: found (with the photographer), "Planespotters.net has no photo of OY-KBH", or that Planespotters.net couldn't be reached and why. **Look again** asks straight away. Flare also accepts more of the replies Planespotters.net sends, and problems are written to flare.log.
- **Aircraft photos when Planespotters.net turns Flare away.** Planespotters.net refuses Flare's own photo lookups ("HTTP Error 403: Forbidden") but answers a normal browser, so when that happens Flare's window now asks instead, and Flare checks the answer and keeps the photo (only pictures on Planespotters' own servers, always with the photographer's credit). The hangar does this by itself for aircraft still without a photo, and **Look again** on an aircraft's page does it straight away.

## [1.8.3] - 2026-12-07

### Added
- **Search your logbook.** A search box above the logbook finds flights as you type. Type anything (an airport, aircraft, registration, flight number or tag), or use filters: `route:EGLL-KJFK` (flights between two airports, either way), `from:`, `to:`, `airport:`, `aircraft:A320,B738`, `reg:`, `flight:`, `tag:`, `after:2026-01-01` and `before:`. Combine as many as you like. Click **?** next to the box for the list; click an example to add it. The count shows how many flights match.
- **Tags on flights.** Each flight report has a Tags section: type a tag and press Enter to add it, with suggestions from tags you've already used. Spaces, dashes and slashes are fine ("world tour", "LHR-JFK", "cargo/night"), up to 10 per flight. Tags show next to the flight number in the logbook; click one to see every flight with it.
- **A trash for deleted entries.** Deleting a flight, landing or takeoff now moves it to the trash, where it stays for 30 days. **🗑 Trash** next to Export CSV lists what's there and how long each entry has left, with **Restore** (it comes back under its old number, with its tags, and your friends see a restored flight again) and **Delete for good**, plus **Empty trash**.
- **Move flights to another aircraft.** If flights were logged against the wrong aircraft, open it in the 🛩 Hangar and pick the right one under *Move flights to another aircraft*. Tick flights in its recent flights to move only those, or move them all. Their hours, distance and flight count go with them, the flights' reports name the new registration, and each aircraft is parked where its newest flight ended.
- **Routes drawn the way they're flown.** SIDs and STARs on the map now curve through their turns instead of joining fixes with straight lines: the turn starts before a fly-by fix so the aircraft rolls out on the next leg, and a fly-over fix is crossed before the turn. A departure starts down its runway and turns towards the first fix; an arrival ends on a final approach lined up with the runway, with a base leg when it comes in from the side.
- **Route style.** Under the map's layers, pick **Simple** (a plain line), **Detailed** (curved procedures with symbols for VORs, NDBs and waypoints, their frequencies, planned altitudes and an ILS feather off the landing runway) or **Custom** to choose which of those to show.
- **Aircraft icons by type.** Your aircraft and the traffic on the map are drawn with a silhouette that matches their type (airliners, wide-bodies, four-engined jets, regional and business jets, turboprops, light aircraft, helicopters, gliders, military jets, balloons and more) and sized to match, so an A380 looks bigger than a Cessna. **✈ Map icons** in the 🛩 Hangar shows every icon and which types use it, and each aircraft in your hangar shows its icon.
- **Import flights from a CSV file.** **⇪ Import CSV** above the logbook brings in flights from another logbook or a spreadsheet. Flare recognises the usual column names (date, from and to airports, aircraft, registration, flight number, block and air time, distance, fuel, landing rate, off and on blocks, notes and tags), works out the units (kg or lb, km or nm, "1:35", "95" or "1.6" hours) and whether dates are day/month or month/day, then shows what it found before anything is saved. You can change the date order and fuel unit, see which rows it skipped and why, and flights already in your logbook (same day and route) are left out. Imported flights show **Imported** in the logbook (search `imported:yes`), keep their route, times and figures, and count towards your totals and your aircraft's hours in the 🛩 Hangar, without moving an aircraft that has flown since.
- **Punctuality.** Flights flown to a schedule (from SimBrief or typed in on the map) now show how early or late they arrived next to the flight number in the logbook: green when on time, orange when more than 15 minutes late. A new **On time** figure above the logbook gives the share of flights that arrived on time and the average delay; hover it for the worst delay and how often you left late, or click it to list the late ones. Search `ontime:yes`, `ontime:late` or `ontime:early`.
- **Your add-on scenery.** Flare finds the add-on airports you've installed: in the MSFS 2020 and 2024 Community folder, add-ons bought in the Marketplace, and X-Plane's Custom Scenery. Airports you have scenery for get a green **SCN** mark on your flight card and on airport labels on the map (hover it for the package), and a new **My add-on scenery** layer shows them all. ⚙ Settings → *Add-on scenery* lists what was found, with **Scan again** after you install something. Flare only reads the files; nothing is changed or uploaded.
- **Teams.** A new 🛡 Teams page lets you fly as a group: a virtual airline, a squadron or a few friends. **＋ Start a team** with a name, a short tag (shown on the map) and a colour, then share its invite code; others join by typing the code. Each team has its own page with who's in it and who's flying right now (with **Show on map**), its flight time, flights, distance, average and smoothest landings and airports visited this week, month, year or all time, a table of members and the team's latest flights. Teammates show on the map in the team's colour with its tag on their card. The owner and admins can rename the team, change its colour, make a new invite code and remove members; the owner can make others admins or hand the team over. You can be in up to 10 teams. A new **Teams** tab on the 🏆 Ranks leaderboard ranks teams by flight time, flights or distance (a team can opt out). Your teams see the flights you upload for the leaderboard: while you're in a team they're uploaded even if you've hidden yourself from the public leaderboard, and they stay hidden from it.
- **Team chat.** Each team's page now has a chat for planning group flights and talking shop. Press Enter to send (Shift+Enter for a new line), up to 500 characters. New messages show within a few seconds while the page is open, and a count on the 🛡 Teams button (and 💬 on the team's card) shows which teams have messages you haven't read. Delete your own messages; the team's owner and admins can delete anyone's. Each team keeps its newest 300 messages, and deleting a team deletes its chat.
- **Compact logbook.** The ☰ button next to the logbook search switches the flight list to two lines per flight: the route, flight number, tags and grade on top, then the date, aircraft, block time, distance and fuel. It fits narrow windows without scrolling sideways, and Flare remembers your choice.
- **How often you've flown a route.** The flight card now says when it's your first time on a route, or which time it is ("3rd time on this route"), with when you last flew it, your best grade and your average block time. Click it to see those flights in your logbook.
- **Reset account.** ⚙ Settings → Account → *Reset account* starts you again with an empty logbook: your flights, landings, takeoffs, hangar and badges go, and so do your flights on the leaderboard and the ones you shared with friends. Your Flare ID, friends, teams, Premium, saved flights and settings stay. A backup is saved first, and you have to type RESET to confirm.
- **A CSV template for importing.** **⇪ Import CSV** now opens a short panel first that lists the columns Flare reads, with **Download a template**: a file with Flare's own column names and two example flights to fill in or copy from.

### Changed
- **Hold to end a flight.** The End flight button on the flight card now has to be held for 1.5 seconds; it fills as you hold. A quick click only explains what will happen, so a stray click can't end a flight. Ending a flight from the ⋯ menu still asks first.

### Fixed
- **On-time arrivals measured from the real block times.** Punctuality against the schedule was worked out from when Flare logged the take-off, so the off-blocks delay was out by the taxi time and the arrival by the same amount. It now uses the actual off-blocks and on-blocks times, and is worked out again when you edit a flight's times by hand.
- **A friend flying online no longer shows up twice.** A friend who hadn't set a callsign in Flare showed in **Friends flying** (and on the map) twice: once as "FLARE" on Flare's live map and once under their VATSIM or IVAO callsign. Flare now recognises it's the same aircraft from where it is, its height and its speed, and shows it once. Flare also now shares the callsign you're connected under on VATSIM or IVAO when you haven't set one, instead of "FLARE".

## [1.7] - 2026-12-06

### Added
- **See who's flying in to an airport.** Hover an airport's name on the map (or its traffic counts) and a dashed line runs from it to every aircraft heading there, so you can see at a glance where its arrivals are. The lines stay while its list of arrivals is open and follow the aircraft as the traffic updates.

## [1.6.8] - 2026-12-04

### Added
- **Fix a flight's times and fuel.** If Flare missed part of a flight (for example it was started after take-off), the flight report now says so and offers **Add times**. Enter the off-blocks, airborne, touchdown and on-blocks times (any you know, past midnight is fine), the fuel at off blocks or the fuel used, and the departure airport if Flare didn't see it. Block and air time are worked out for you as you type. Every flight also has **✎ Edit times & fuel** under its figures. Your logbook, the aircraft's hours in your hangar, and what your friends see all update: friends get the new times, fuel and departure airport straight away, and both your report and theirs note that the times were entered by hand.
- **Jump to a friend's flight on the map.** A new **👥 Friends flying** button at the top right of the map shows how many of your friends are in the air. Click it for the list (name, callsign, aircraft, route, altitude and speed) and pick one: the map flies to their aircraft, opens its card and follows them as they fly, until you drag the map or press Stop. The card also has **Their flights** to open their logbook. On the Friends page, a friend who's flying has a **📍 Show on map** button that does the same, as does the banner on their flights page.
- **Know when someone adds you as a friend.** Flare checks every couple of minutes, and when another pilot adds your Flare ID a notification pops up with their name, **Add back** and **View**. A red count on the 👥 Friends button shows new requests until you open the page. When someone you added adds you back, you're told too ("You can now see each other's flights"), with a button to open their flights. You're notified once per request, and requests you don't want can be hidden with **Ignore**.
- **Share your notes as remarks.** A new **Share notes as remarks** switch on the Friends page (off unless you turn it on) shares the notes you wrote for each flight with your friends, like the remarks on a PIREP. They show as Pilot remarks on your flight report and as a preview in your flight list for friends. Turning it on or off updates the flights you've already shared.
- **Friends: see each other's flights.** A new 👥 Friends page lists your friends and lets you open any friend's flight history: every flight with its route, aircraft, block time, distance, landing rate and grade, plus their totals. Click a flight for their full flight report, and from there their departure and landing reports, with the same charts, coaching, approach gates and replay as your own. A friendship counts once you've both added each other's Flare ID; the page shows who's still to add you back, and who has added you so you can add them back in one click. Your own flights are shared with friends automatically (your newest 300); untick **Share my flights with friends** to stop, which also removes what you'd shared. Your network ID is never shared, your flight notes only if you switch on remarks, and deleting a flight from your logbook takes it off what friends see.
- **Your airports are ready before you get there.** Flare now downloads the taxiways, stands and holding points of your departure and destination airports (and your diversion airport) in the background as soon as you plan a flight or import a SimBrief plan, so they're on the map when you zoom in instead of after a long wait.
- **"Loading airport layout…" on the map.** The first time you look at an airport, a small notice at the top of the map shows while Flare downloads its layout from OpenStreetMap, and says so if the download failed and it's trying again, so a bare runway no longer looks like Flare is broken.
- **Layouts start loading before you zoom in.** As soon as you zoom in towards an airport (before its taxiways are drawn), Flare starts downloading its layout, and while you're parked it downloads the airport you're at, so it's usually there by the time you get close.

### Changed
- **A fresh look for Friends.** The Friends page has a new design: a header with your Flare ID and a one-click copy, switches for sharing, friend cards showing who's flying right now, how many flights they've shared and when they last flew, and a search box once you have more than six friends. A friend's page opens with a banner in their colour, tiles with their totals, and their flights as cards with the route, flight number, aircraft, landing rate and grade, plus loading placeholders while it fetches.
- **Airport layouts load faster.** Flare now downloads two parts of an airport at once instead of one after another, switches to the backup OpenStreetMap server after 15 seconds instead of a minute, and retries a failed download after 2 minutes instead of 10.

### Fixed
- **Hangar hours for every flight.** A flight the simulator gave no take-off or block times for (for example after starting in the air, or when the sim's clock was reset mid-flight) was added to the aircraft's flight count with 0h 00m. Flare now uses the length of the flown track instead, and aircraft that were credited no time get their hours counted again the next time Flare starts. Such flights now show a block time in the logbook too.
- **Hangar photos keep looking.** When Planespotters.net had no photo of an aircraft, Flare only asked again a week later. It now asks again after a day, and checks every few hours while it runs, so a photo shows up soon after one is published.
- **No more phantom aircraft on the live map.** After you watched a flight in **Map & playback** (yours or a friend's), its orange playback aircraft could stay on the map when you went back to the live map with the Map button or another page, so a plane seemed to be parked at that flight's departure airport (Biggin Hill, for example) with nobody there. Leaving playback now always removes it.
- **Stands no longer show twice.** Airports such as Guernsey map each stand both as a point ("Stand 1") and as the line leading into it from the taxiway ("1"), so the map showed two of every stand, the second one on the taxiway. Flare now shows each stand once, at the stand, and lead-in lines mark the end at the stand rather than the end at the taxiway. Airports you've already opened are downloaded again once to pick this up, and until that download comes through, the copy Flare already has is tidied up too, so the duplicate row of numbers doesn't come back while you wait. Stand labels now show just the number ("5" rather than "Stand 5"; hover for the full name), so stands next to each other no longer run together into "Stand 5Stand 6Stand 7".

## [1.5.8] - 2026-12-03

### Added
- **Steep approaches judged at their real angle.** The stabilised-approach check and the vertical-profile chart used to assume a 3° glidepath everywhere, so a perfectly flown London City (5.5°) or Lugano (6.65°) approach was marked off the glidepath. Flare now uses the glideslope angle of the ILS you flew in MSFS (when it's the ILS for the runway you landed on), or the published angle of known steep approaches, and only 3° otherwise. The report shows the angle it used next to Stabilised approach, and the chart and replay draw it.
- **Hard-landing inspections, as in real life.** Airliners, business jets and turboprops are built to land at up to 600 fpm (10 ft/s), or 360 fpm (6 ft/s) above their maximum landing weight. Past that, the landing is now marked "Inspection required" with a coaching tip explaining why.
- **Overweight landings without a SimBrief plan.** Flare knows the typical maximum landing weight of common airliners (A320 family, 737, 777, 787, A330, A350, E-Jets, CRJ, ATR, Dash 8 and more), so it can flag an overweight landing even when you haven't imported a plan. With a plan, your SimBrief maximum still counts first.
- **Fuel at landing against your plan.** With a SimBrief plan, the landing report shows your fuel at touchdown next to your final reserve and the fuel you'd need to reach your alternate. Landing below the final reserve gets a warning (a real crew would have declared MAYDAY FUEL), and landing below your divert fuel gets a tip about calling "minimum fuel".
- **Mini METARs on the flight card.** The flight card on the map now shows what you need for your performance page: wind, QNH and temperature at your destination (and your departure airport while you're on the ground), from the live METAR, refreshed every 5 minutes. The QNH is in the unit the airport reports (hPa, or inHg in North America); hover a row for the full METAR, the QNH in the other unit and the dew point.
- **Most flown aircraft.** Your stats on the home page now show your top 3 aircraft by number of flights, with their block time, and the Stats page has a full Most flown aircraft table: flights, block hours, distance, average score and when you last flew each one.
- **Runways with their markings and numbers.** Zoom in on an airport and its runways are now drawn to their real width with the paint you'd see from the cockpit: the runway number at each end (with L, R or C), facing the aircraft landing on it, the dashed centreline, the threshold piano keys, the aiming point blocks, the touchdown zone bars and the edge lines. The numbers show from the first zoom level the airport layout appears at, and the rest of the markings come in as you zoom closer.
- **Runway names along the runways.** Each runway's name ("13/31") now sits along it in a small dark tag, repeated every so often down long runways, so you can tell which runway is which at any zoom.
- **Flare friends flying on VATSIM or IVAO.** Flare now spots a Flare pilot who is also connected to VATSIM or IVAO (same callsign, same place) and treats them as one pilot: add them once, by their Flare ID or their CID, and they show in green on Flare and on that network. Click them on the map to see both, "Flying on VATSIM · CID …" on a Flare pilot and "Flare pilot · Flare ID …" on a VATSIM or IVAO pilot. Add friend on a VATSIM or IVAO pilot who uses Flare saves their Flare ID, which follows them onto any network. With both Flare and VATSIM traffic on, they're drawn once instead of as two aircraft on top of each other.
- **New versions show on the map.** When a new Flare is out, a notice now floats at the top of the map with Update & restart (or Restart now once it's downloaded) and Later, instead of a strip that pushed the bottom of the map off the screen. Flare also checks for new versions every hour instead of every 6 hours, so a release made today shows up while you're still flying.
- **See which friends are online.** Your friends list (⚙ Settings and the map's Layers panel) now shows each friend's status while the map has traffic on: a green dot with their callsign and where they're flying (Flare, VATSIM, IVAO, or Flare + VATSIM), or offline. Clicking a Flare pilot also says whether they're online on VATSIM or IVAO: "Online on VATSIM · CID …", or "Not online on VATSIM or IVAO". Flare now reads every network's traffic for this even when only some of them are ticked; only the ticked ones are drawn.

### Changed
- **Approach controllers are named as on the frequency.** Click an approach controller and Flare now calls it what VATSIM's own maps do, from its approach area: EGPH_APP is "Edinburgh Radar" with facility type Radar (not "Edinburgh" and Approach), EGLL_N_APP is "Heathrow Director", and Jersey's CTR is "Jersey Control". The ATC on your route list uses the same names. Positions whose area has no radio name keep "Approach".

### Fixed
- **Flare no longer thinks you're on VATSIM as someone else.** Without a match by CID or callsign, Flare looked for the aircraft at your position, so parked next to another pilot (say at Biggin Hill) it could show "Connected as" their callsign with their filed plan and squawk. Now, once you've set your VATSIM CID, only that CID counts. Without one, a match by position needs you to be in the air, on the same heading and speed, and not filed to a different airport from your plan.
- **Your own aircraft no longer shows twice when you fly on VATSIM or IVAO.** With VATSIM or IVAO traffic on, the network's copy of your aircraft was drawn a few seconds behind your own (orange) one. Flare now recognises it, by your VATSIM CID in Settings or by your callsign right next to you, and draws you once.
- **Airport layouts that never loaded.** When the OpenStreetMap server Flare asks for an airport's layout was busy, it could answer with nothing but an error note, and Flare saved that as "this airport has no taxiways" for a month, so some airports (such as Biggin Hill) never showed their runways and taxiways. Flare now treats that answer as a failure and tries again shortly, and an airport that comes back empty is checked again after a day, which also fixes airports already stuck. Flare also now loads the layout of airports whose runways have no position in its runway database.
- **Your trail on the map no longer loses its start.** When Flare restarted or restored your trail while the map was open, the map only fetched the newest part of it, so your track could start part-way through the flight until you reopened Flare. It now reloads the whole trail. A break in the trail (after slewing) also no longer stops the newer part from being drawn.

## [1.4.6] - 2026-12-02

### Added
- **Choose kg or lb.** ⚙ Settings → Units shows fuel and weights in metric (kg) or imperial (lb) everywhere in Flare: the logbook, flight reports and their fuel chart, the flight-complete pop-up, the EFB's fuel and weights, and the map. Automatic keeps things as before (Flare's own readings in lb, your SimBrief plan in its own units).
- **Airports on the map, with their traffic.** Each airport shows its ICAO code with its ATC letters under it, and next to them a coloured count of its traffic on VATSIM or IVAO: departures (green ▲, on the ground waiting to leave), locals (purple, flying from and back to the same airport), prefiles (white, VATSIM flight plans filed by pilots who aren't connected yet), arrivals (amber ▼, on their way in) and landed (red ▼). Hover a count for the list: callsign, aircraft, where they're going or coming from (arrivals sorted by distance to go) and the pilot's name, or CID for prefiles. Click a pilot in the list to find them on the map. Airports with ATC always show; zoom in to see quieter ones.
- **Set your own scheduled times.** Click "Scheduled" under off blocks or on blocks on the flight card to type the scheduled times (UTC), or fill them in when you plan a flight in Flare or in the EFB's flight form. A time before the departure counts as the next day, so 23:10 → 01:40 works.
- **Block times on the flight card.** The flight card on the map now shows off blocks and on blocks in real (UTC) time: the actual time once it's happened, an estimate before (on blocks from your distance to go and ground speed in the air, plus taxi-in), each with its scheduled time from your SimBrief plan, and whether you're early, on time or late.
- **Flare's own title bar.** On Windows, Flare no longer has the Windows title bar: minimise, maximise and close are in Flare's top bar. Drag the top bar to move the window, double-click it (or drag it to the top of the screen) to maximise, drag it away to restore, and drag any edge or corner to resize. Maximised, Flare stops at the taskbar. Prefer the standard title bar? Turn it off in ⚙ Settings → Window and restart Flare.

### Changed
- **One landing rate on the landing report.** The report no longer also shows "V/S at contact", which reads higher than the landing rate because the V/S needle jumps as the gear compresses. The landing rate is the one MSFS records at the moment the wheels touch; hover "landing rate from MSFS" for the explanation.
- **The window's title bar matches Flare.** With the standard Windows title bar, on Windows 11 the bar at the top of the Flare window (with minimise, maximise and close) is now the same colour as Flare's own top bar, dark or light with your theme, so it no longer shows as a white strip. Windows 10 gets a dark title bar with the dark theme. The overlay window's bar is dark too.
- **ATIS is yellow and delivery blue.** The airport ATC letters are now coloured by position: D blue, G green, T red and A (ATIS) yellow.

### Fixed
- **The taxi route bar is back at the bottom of the map.** It had moved into the column on the right, on top of Layers and ATC on your route.
- **Flare pilots no longer vanish from the map now and then.** The Flare live service kept everyone's position only in memory, so whenever Cloudflare restarted it (which happens from time to time) every pilot disappeared until their next report, and their recorded path was lost. It now keeps positions and paths in its database and picks them straight back up after a restart.
- **Flare pilots no longer flicker on the map.** When your sim paused, opened a menu or was loading, Flare stopped getting data and took you off the live map within 10 seconds, then put you back when the data returned, so other pilots saw you disappear and come back. Flare now keeps showing your last position for up to 5 minutes while the sim is still connected, and only leaves the map straight away when you go private or close the sim.
- **Click a Flare pilot to see their whole flight.** The Flare live service now records each Flare pilot's path for the flight (up to 12 hours), so clicking them shows their trail from the start, not just the part your Flare saw since you opened it. A new flight plan starts a new path, and going private removes it.
- **Fewer antivirus false alarms when downloading Flare.** Flare.exe is now built with its own copy of the launcher that starts it, instead of the ready-made one many other programs (including some malware) share, which antivirus programs often flag on sight. It also carries its name, version and publisher in its file properties.
- **Scheduled times from SimBrief.** The flight card could show no scheduled off-blocks and on-blocks times for a SimBrief flight. Flare now reads SimBrief's times whether they come as timestamps or as dates and times, and uses SimBrief's estimated times when the plan has no schedule. Import your plan again (or restart Flare) to pick them up.

## [1.3.14] - 2026-12-01

### Added
- **Flare finds you on VATSIM.** With your network set to VATSIM, Flare looks for you in VATSIM's live data: by your CID (new in ⚙ Settings → VATSIM), or otherwise by your callsign or your aircraft's position. The EFB has a new VATSIM box, and the flight card a one-line summary:
  - whether you're connected (and as which callsign, on which server, for how long), or whether your prefile has arrived;
  - your filed plan against your plan in Flare: departure, destination, aircraft, cruise level and route, with the waypoints and airways you didn't file or filed extra;
  - the squawk ATC assigned you, with a warning when your transponder is set to something else.
- **Flights flown on VATSIM are marked.** A flight, landing or departure logged while you're connected to VATSIM says "Flown on VATSIM as BAW123" in its report.
- **Flare reads the ATIS.** For your departure and arrival airports, Flare reads the online ATIS (VATSIM or IVAO) for the information letter, the runways in use for landing and departure, the approach to expect and the QNH. They show in the EFB (with the full ATIS text), on the flight card and in the EFB's Departure & arrival box. When you choose your runways, the ones in use are marked "ATIS K" and the right one is picked for you until you choose another. Airports with separate arrival and departure ATIS (e.g. KJFK_A_ATIS and KJFK_D_ATIS) use each for its own side.
- **New ATIS on your way in.** When your destination's ATIS letter changes while you're flying, Flare pops up a notice, e.g. "EGLL information L is current (was K): landing 27L, ILS approach."
- **Departure & arrival box on the EFB.** Next to Fuel and Weights, the EFB now shows your departure (planned runway and SID) and arrival (planned runway, VIA, STAR and TRANS) side by side in one box (the Flight box's Runways line moved into it). When your plan has no SID or STAR, Flare shows the one at the start or end of your route, marked "from route".
- **The whole arrival, as on the MCDU.** The arrival part of the EFB's flight form (and the flight card's ✎) now has VIA (the approach transition, e.g. BIG) and TRANS (the STAR's transition, e.g. ALESO) alongside the runway and STAR, so for EGLL you can set 27R, VIA BIG, ALES1H, TRANS ALESO. The Arrival box shows all four.
- **VIA and TRANS on the flight card.** The flight card on the map now shows your departure (runway, SID), a dash, then your whole arrival in the order you fly it: TRANS, STAR, VIA and the arrival runway (VIA and TRANS with a dashed outline).
- **Add friends from the map.** The map's Layers panel has a Friends section under Online networks: type a Flare ID or VATSIM/IVAO CID and click Add, or remove one with ✕, without going into Settings.
- **Taxi routes on the map.** Zoom in on an airport, then click the taxiway letters ATC gives you (or type the clearance, e.g. "S D T A V hold W3", in the Taxi route bar at the bottom of the map). Flare draws the way along those taxiways in blue, from where your aircraft is, picking the right turn onto each one, and marks where to stop: the holding point short of the runway ("hold W3", "hold short 04L"), or the end of the last taxiway. The taxiways in your route light up; ↶ removes the last one and Clear starts again. It uses the airport layout from OpenStreetMap, so it's as good as that airport's map data.
- **ATC on your route.** A new tab on the right of the map, under Layers (it moves down when you open Layers), lists the online VATSIM or IVAO controllers along your planned route, in the order you'll meet them: your departure airport's ATIS, delivery, ground and tower, then each centre (and approach area) your route passes through, then your arrival airport's controllers. As you fly it updates every 30 seconds, showing who you're with now (green), who's next and how far away, and greying out the ones you've passed. Click a controller for their details and ATIS. Switch between VATSIM and IVAO at the top of the tab.
- **Tower areas on the map.** When an airport's tower is online on VATSIM or IVAO, the map now draws its area (dashed, in the tower colour) instead of only the airport's badges. The networks don't publish tower areas, so Flare draws each one from the airport's runways, the way real control zones are shaped: a circle around the airfield with a lobe out along each approach. It's a guide, not the airport's real control zone. Click it to see who's on and their frequency.
- **Runway holding points on the map.** Zoomed in on an airport, its holding points show as red dots with their names (e.g. at Heathrow), from OpenStreetMap. Click one to make your taxi route hold there, or type it ("… A hold A10"). A taxi route that ends at a runway now stops at the real holding point when the map has one, instead of an estimate. The first time you open an airport after updating, Flare downloads its layout again to get them.

### Fixed
- **Settings no longer opens behind a map.** The route maps in flight reports and the logbook could draw their routes and zoom buttons over the Settings window (and other pop-ups); every map now stays underneath them.
- **A way back from a flight's departure or landing.** Opening the departure or landing from a flight's report now shows a "← Flight" button that takes you back to the flight.
- **Flight reports with schedule times or stands open again.** A flight whose report showed on-time/late or the stands you used could fail to open.
- **The flight timeline bar fits its labels.** Short taxi times no longer get cut off ("Ta…"); each part is at least as wide as its label.
- **The logbook map shows every route you've flown, and zooms with the mouse wheel.** Each flight's route is a plain line (the flight's own report keeps the altitude colours); hover a flight or its route to make it stand out, with where it started and ended. The map also fits all your routes properly when the logbook first opens: before, it could come up blank until you clicked it.
- **Clearer airport ATC badges.** On the map, an airport's badges are D (delivery), G (ground), T (tower) and A (ATIS; it was "i"). Approach no longer has a letter (it was A): like centre, it shows as its area on the map, and it's listed when you hover or click the airport's badges.
- **Clicking taxiways on the map is easier.** Taxiway lines are thin, so a click a few pixels off now still counts, and they can still be clicked once a taxi route is drawn over the airport.
- **The map remembers your layers.** Every box in the map's Layers panel (Online networks, traffic trails, weather radar, My routes, Busy airports, SIDs & STARs, airport layout, flight plan route) now comes back as you left it when you restart Flare. Before, Flare opened the map before loading your settings, so your network choices were lost, and the other boxes weren't kept reliably.
- **Loading into the sim is no longer logged as a landing.** While a flight loads, MSFS can report the aircraft as off the ground for a moment as it settles onto its gear, and Flare logged that as a 0 kt touchdown. Flare now only treats the aircraft as flying when it really is airborne (above 100 ft or faster than 40 kt).

## [1.2.1] - 2026-11-30

### Security
- **Other websites can no longer reach Flare through a look-alike address.** Flare's built-in server now only answers requests addressed to this PC (`localhost`, an IP address or your PC's network name). This blocks "DNS rebinding", where a web page points its own domain at your PC to read your logbook or change settings. Viewing Flare from a tablet on your network still works.

### Added
- **Route map on the logbook page.** The Flights tab of the logbook now has a map of your flights' routes. Hover a flight in the list to light its route up in altitude colours (with where it started and ended); hover or click a route on the map to see which flight it was and open it.
- **Clear map.** The flight card's ⋯ menu has "Clear map", which removes the trail and landing markers from the live map (your logbook keeps them).
- **Route map in the logbook.** A logged flight's report now shows the route you flew on a real map (the same map style as the live map), coloured by altitude, with where it started and ended. Zoom and drag it; click it first to zoom with the mouse wheel, so the page still scrolls normally.
- **Choose your arrival runway and STAR.** Alongside the departure runway and SID, you can now set the arrival runway (from the destination's runway list) and the STAR (typed from your chart or clearance; Flare suggests one from the end of your route). The flight card asks for them as you get near your destination (within 250 nm, or once you start descending) if your plan doesn't have them; ✎ on the flight card and the EFB's flight form let you set all four at any time. Your landing report then checks the runway you landed on against the one you chose.
- **Choose your departure runway and SID.** When your plan has no departure runway or SID (a flight planned in Flare, or a SimBrief plan without them), the flight card on the map asks for them before you depart, and the EFB's flight form has the same choice. Pick the runway from the airport's list (with its length, and which one is into wind when you're on the ground there) and type the SID from your chart or clearance; Flare suggests one from your route. Change them any time with ✎ on the flight card. Your takeoff report then checks the runway you used against the one you chose.
- **Restart Flare without losing your flight.** If you close Flare mid-flight (to install an update, by accident, or after a crash), it now picks up where it left off when you open it again: your plan and any diversion, the flight so far (block-off, departure, track, fuel, distance) and the trail and landing markers on the map. Flare saves this every 10 seconds and as it closes. When the simulator reconnects, Flare checks it's the same flight (the aircraft is where it could be by now and the sim kept running); if it isn't, the old progress is dropped, and a flight that had already landed is logged instead of lost.
- **Photos of your aircraft.** Aircraft in the hangar that don't have a photo of your own now get one automatically: Flare looks up the registration on Planespotters.net and shows a real photo of that airframe, credited to its photographer (click the credit to open the photo's page). A photo link you add yourself always wins; clear it to go back to the automatic one. Change the registration and Flare finds a photo of the new airframe.
- **Your aircraft on the flight card.** While you fly an aircraft from your hangar, its photo runs across the top of the flight card on the map.
- **Profile button.** The bottom of the left-hand bar has a Profile button with your initials. With Flare Premium it gets a gold ring and the Premium badge, so you can see at a glance whether Premium is on. Click it to open your Account settings.
- **Landing markers on the map.** Every touchdown on your current flight gets a marker on the live map, coloured by its score. Hover it for the landing rate, speed, G, wind, bounces, runway and grade; click it to open the landing report. Touch-and-goes get one too.
- **Account settings.** Settings now opens with an Account section: your pilot name and initials, your Flare ID, and whether you have Premium. Flare still needs no login; the section explains how your identity works and how to move to another PC.
- **Delete account.** Removes your profile, leaderboard flights, cloud logbook, saved flights and flight parties from Flare's service, and gives this PC a new Flare ID, so nothing links the old data to you. Your logbook on this PC is kept unless you choose to delete it too (a backup is saved to Documents\Flare Backups first). Type DELETE to confirm. If you pay for Premium, cancel the subscription first; Flare won't delete an account that can still be charged.
- **Hangar.** A new Hangar page keeps your aircraft: registration, type, airline or livery, home base, a photo link and notes. Each one shows where it's parked now, its flight hours, flights and distance, and its recent flights. When a flight is logged, its aircraft moves to the arrival airport and gains the block time. Flights with a registration in the plan park a new aircraft in the hangar automatically, and the hangar is filled from your past flights the first time you open this version.
- **Pick your aircraft when you plan.** "Plan it here" on the map now starts with an aircraft picker: search your hangar, choose one (its type and registration fill in, and it departs from where you left it), or create a new one. "Fly this aircraft" in the hangar does the same.
- **SIDs and STARs on the map.** Your plan's departure and arrival procedures from SimBrief are drawn in their own colours and named on the map, and shown on the flight card. Toggle them with "SIDs & STARs" in Layers.
- **Flight options menu.** The ⋯ button on the flight card has the flight's actions in one place: report a diversion, edit the route, copy the flight plan, cancel or end the flight, pause tracking, turn autosave on or off, load or save a flight, sync the sim to real time, and settings.
- **Pause tracking.** While paused, your aircraft still shows on the map but nothing is logged.
- **Hover for a trail.** Hovering over an aircraft on the live map previews its trail; click to keep it on screen.
- **VATSIM events.** A new Events page lists what's on across VATSIM: live now, the next 24 hours, this week, or everything upcoming, with banners, times in your local time and Zulu, and the event airports. Search by event, airport or division. Events at your planned airports are highlighted. "Fly this" fills in the flight card with the event's route, and clicking an airport shows it on the map.
- **Launch screen.** Flare opens with a small launch window that shows its progress and checks for updates. If there's a new version, it downloads and installs it before opening, so you're always up to date. Starting minimised with Windows skips it.
- **Start a flight from the map.** The live map has a new flight card with four ways to begin: import from SimBrief, plan the flight right there, just fly without a plan, or join a flight party with a code.
- **Follow your flight from the map.** Once you're flying, the card shows your route with a progress bar, altitude, speed, vertical speed, distance and time to go, and distance to top of descent. It has quick buttons for the EFB, diverting, prefiling, notes and ending the flight, and you can minimise it.
- **Full trails for online traffic.** The Flare live service now records VATSIM and IVAO traffic around the clock. Trails appear as soon as you open the map, and clicking an aircraft shows its whole flight since it connected, not just what Flare has seen since you started it.

### Changed
- **The logbook stays fast as it grows.** Lists, totals, badges and the EFB's aircraft list no longer read every full report (with its charts and track) to show a few numbers. With 5,000 flights, the logbook page opens in 0.03 s instead of 2.5 s, start-up badge checks take 0.4 s instead of 2.3 s, and the EFB's aircraft list takes 0.02 s instead of over 1.6 s. The first time you open this version, Flare indexes your logbook once (a few seconds for a very large one).
- **New version numbers: one version per day.** Each day's changes are now one version with one entry here, starting again from 1.0 (the first day). Today's is 1.2, and the next day's will be 1.3. A second update on the same day is 1.2.1, then 1.2.2, and adds to that day's entry.
- **Faster, safer releases.** Every change is now tested on Python 3.10 to 3.13, type-checked across the whole app, checked for code errors, and loaded in a real browser with every page opened. The app page is split into smaller files, which changes nothing you'll see.
- **Signed Flare.exe (once set up).** Release builds can be code-signed with Azure Artifact Signing, so Windows SmartScreen names Flare as the publisher instead of warning about an unknown app.
- **One logbook list.** The logbook now lists flights only, instead of separate Flights, Landings and Departures tabs. Each flight's takeoff and landing are inside it (open the flight to see them, and click either for its full report). A landing or takeoff that never became part of a whole flight (for example when Flare was started or restarted mid-flight) still appears in the list, marked "Landing only" or "Takeoff only", so nothing goes missing.
- **The live map clears when your flight is finished.** As soon as a flight is logged (engines off after landing, or End flight), its trail and landing markers are removed from the live map, ready for the next flight. The route stays available in the logbook.
- **Your route stays out of the way.** On the live map, your planned route, waypoints and SID/STAR labels are hidden while you fly. Hover your aircraft to see them; click it to keep them shown, and click anywhere on the map to hide them again. With no simulator connected (while you plan), the route still shows.
- **Discord status while Flare is open.** Discord now shows "Playing Flare" the whole time Flare is running: "Idle · Between flights" when the simulator isn't running, "Idle · Parked at the gate" when you're sitting in the sim with no flight, and your flight while you fly: callsign and route (e.g. BAW123 · EGJB → EGLL), the phase of flight (taxiing, climbing, cruising at FL240, on approach, landed with your rate and grade) and an elapsed-time clock that restarts with each flight. Hover the logo to see your aircraft.
- **Shutting down the engines ends the flight.** After you land and stop, Flare logs the flight as soon as every engine is off (MSFS and X-Plane). A pause on the taxiway no longer ends it early; if you leave the engines running, it ends after 10 minutes parked. The finished flight's plan is cleared so the flight card starts fresh.
- **Airline filled in from your plan.** An aircraft added to the hangar from a SimBrief flight now gets its airline too ("BAW" becomes "British Airways"; airlines Flare doesn't know show their code). Hand-planned flights with an airline callsign such as EZY12AB do the same. Aircraft already in the hangar with no airline get it filled in the next time you plan with them; an airline you typed yourself is never replaced.
- **New aircraft join the hangar when you plan.** Planning a flight (by hand or from SimBrief) with a registration that isn't in your hangar now adds that aircraft straight away, with its type, parked at the departure airport, instead of waiting until the flight is logged. The flight is linked to it, so its hours and new location are credited when you land.
- **Flare opens on the map.** The map is where you plan, start and follow a flight, so it's now the first page.
- **New navigation.** Pages are down the left side (along the bottom on narrow screens): Map, Hangar, Logbook (the old Home), EFB, Events, Stats, Badges and Ranks, with Saves, Notes, Settings and Theme below. The top bar keeps your status and live readouts.
- **No plan until you choose one.** Flare no longer imports your SimBrief plan, or reloads the last one, when it starts. The flight card waits for you to press SimBrief, plan it here, or just fly.
- Smoother VATSIM trails: the Flare live service now records VATSIM traffic every 15 seconds, as often as VATSIM updates it, and keeps up to 6 hours of each flight.
- A clicked aircraft's trail shows only the path it has actually flown. The dashed line to its departure airport is gone.
- **Trails only for the aircraft you click.** Other traffic no longer draws trails all over the map; click an aircraft to see its path. Switch "All traffic trails" on in Layers if you want them for everyone.
- **Full-width pages.** Every page now uses the whole window instead of a centred column.
- **Map layers on the right.** The map's layer and traffic controls moved to a collapsible "Layers" panel on the right, and the zoom buttons moved to the bottom right.

### Fixed
- **Pausing in X-Plane before it connects** now says X-Plane isn't connected instead of failing.
- **An old route showing on the map when Flare opens.** After a cancelled flight, the route could come back when Flare started, even with no simulator running. Flare now only brings back a route when there's a flight to carry on, and only once the simulator confirms it's the same flight. Ending or cancelling a flight, or Clear map, also throws away anything saved, so nothing comes back later.
- **Two of today's updates never reached you.** A test of the new update-check fallback failed on the Windows build machine (Python 3.12 follows a redirect differently), so those builds were never published. The fallback now works the same on every Python version.
- **End flight always clears the live map.** Ending a flight now removes its trail and landing markers even when there was nothing to log (for example when the landing wasn't part of a whole flight).
- **Discord shows your landing.** After touchdown, Discord now shows "Landed −218 fpm · A" as intended; it was never appearing.
- **"Update check failed: rate limit exceeded".** GitHub allows 60 update checks an hour from one internet connection for apps that aren't signed in, shared with anything else on that connection that uses GitHub. Flare now uses far fewer: it remembers GitHub's last answer (a "nothing has changed" reply doesn't count towards the limit), and it no longer checks twice when it starts. If GitHub still says no, Flare reads the latest version from the GitHub releases page instead, so updates keep working. If both fail, Settings says GitHub is limiting checks and Flare tries again later.
- **A finished flight's trail stuck on the live map.** Earlier versions kept a logged flight's trail on the map until you moved off, and saved it that way; a later version then put that trail back and it never cleared. A trail from a flight that was already logged is no longer restored.
- **Flare pilots count includes you.** In Layers, the Flare pilots count left you out (your aircraft is drawn as your own plane, not in the traffic), so it read 0 while you were flying and visible. It now counts you whenever you're visible to other Flare pilots.
- **Aircraft photo on the flight card appears sooner.** When a photo is found after the flight card first loaded, it now shows within about 15 seconds instead of up to a minute.
- **Last flight's markers no longer sit under your aircraft.** Once a flight is logged, its trail and landing markers stay on the map until you start moving again; then the map starts fresh for the new flight. The map now also drops the old trail whenever it restarts (after a teleport, or parked for 10 minutes), not only when the sim's clock resets.
- **Discord status more reliable, and it says what's wrong.** Flare now reads Discord's replies in full (a reply split across reads could break the connection) and no longer ignores Discord's error messages. Settings ▸ In flight shows the Discord status live: connected and what's showing, "Discord isn't running", or Discord's own error (such as an invalid application ID). Problems are also written to flare.log.
- **"End flight" after landing.** Once you've landed, the button says "End flight" (not "Cancel flight") and really ends it: the flight is logged straight away and the plan is cleared.
- **Flight card numbers now match the top bar.** The card's altitude, ground speed and V/S were refreshed only every few seconds, so they lagged the live readouts at the top. They now update with every sample. The card's altitude is labelled "Altitude (MSL)" — it's height above sea level, while the top bar shows height above the ground (AGL), so the two differ over high terrain.
- **"Add to hangar" doing nothing.** If saving an aircraft failed, the button silently did nothing. Flare now answers every failed request with an error instead of dropping it, logs the cause, and the aircraft form shows what went wrong ("Saving…", the error, or that Flare can't be reached). The button can't be pressed twice while a save is in progress.
- Typing in the "Plan it here" form on the map no longer gets wiped every few seconds.
- Trails follow taxiways. Every 15-second position from VATSIM is now kept to about a metre; before, positions were rounded to about 100 m and anything closer than 2 km apart was dropped, so ground movement showed as straight lines across the airfield.
- Traffic trails now record continuously. The Flare live service was being unloaded by Cloudflare between its 15-second updates and losing recent points; it now stays loaded, so trails grow every 15 seconds and are there when you reopen Flare.
- Traffic trails no longer disappear when you close and reopen Flare. The Flare live service was running out of memory and restarting every minute or two, losing what it had recorded. It now stores positions far more compactly, saves them every 2 minutes, and is woken every minute so recording never stops.
- Clicking an aircraft shows its whole flight again. The Flare live service now saves the tracks it records, so they survive restarts, and if recording began after take-off a dashed line joins the departure airport to the first recorded point.
- There's now a **Cancel flight** button on the flight card while you're still at the gate or the simulator isn't running.
- Online traffic trails from the Flare live service now fill in reliably, even if its background recorder hasn't run yet.

## [1.1] - 2026-11-29

### Security
- **Checkout links use a secret token.** Each checkout link now carries a private, unguessable token for your account instead of your public Flare ID. Before this, a purchase could have been linked to someone else's account.
- **Only real Flare Premium purchases count.** Payments and licence keys are accepted only for the live Flare Premium product. Test-mode purchases, keys from other products or shops, and anything arriving before the store is configured are all refused.
- **Licence keys can't be shared indefinitely.** A key links at most as many PCs as it allows. Links are removed when you deactivate a PC, and when a key is disabled, refunded or expires.
- **Repeated guessing is limited.** The server now limits licence attempts and admin password attempts per hour.

### Added
- **Autosave and crash recovery (Flare Premium, MSFS).**
  - Flare saves your flight in the sim every few minutes (2–30, your choice) and keeps several recent saves plus copies in the cloud.
  - After a crash, start any flight in MSFS, open 💾 Saves and click **Load into sim**. Cloud saves work on any PC.
- **Pause at top of descent.** Flare can pause the sim when you reach the descent point for your destination. Turn it on in Settings → In flight.
- **EFB page (📋 EFB).**
  - **Your plan:** schedule, block and air time, distance, cruise level, step climbs, cost index, average wind and runways.
  - **Fuel and weights** in full.
  - **Live METARs** with VFR/MVFR/IFR/LIFR tags.
  - **Tools:** bookmarks for your favourite sites, and "Sync sim time to real time" (MSFS).
- **Set up a flight yourself.** Enter callsign, airports, alternate, aircraft type, registration, cruise level and route without SimBrief. You can also change your SimBrief plan here.
- **Online networks.** Choose VATSIM, IVAO or PilotEdge and prefile in one click. SimBrief plans open the network's prefile page with everything filled in. For flights set up in Flare, the plan details are copied ready to paste.
- **Diversions.** Divert to any airport from the EFB. The map draws the way there, and the top-of-descent pause switches to the new airport.
- **Hangar and aircraft location.** Every aircraft you fly, by registration where known, with its flights, hours and where you last parked it, down to the stand. When you're set up somewhere else, Flare reminds you where you left that aircraft.
- **On-time performance.** Flights compare your block times with the SimBrief schedule: on time if you arrive within 15 minutes.
- **Stands.** Flights record the stand or gate you departed from and arrived at, using the airport layout data.
- **Flight notes (📝 Notes).** A scratchpad for clearances, frequencies and anything else, saved with the flight when it's logged.
- **Weather radar** on the map, from RainViewer.
- **My routes** on the map: every airport pair you've flown, brighter the more often you've flown it.
- **Busy airports** on the map, highlighted from VATSIM and IVAO traffic.
- **Discord status.** Your route, aircraft and flight phase on your Discord profile. Available once the Discord app ID is added.
- **1-second flight path** for Flare Premium, for smoother tracks and replays (5 seconds otherwise).
- **Private mode.** Appear offline to other Flare pilots with one click from the live map panel. A 🕶 Private indicator in the top bar shows you're hidden; click it to become visible again. You leave other pilots' maps, and your public live-tracking page, straight away. Your flights are still logged and still count on the leaderboard.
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
- **Leaderboard.** Global rankings across all Flare pilots. Rank pilots by flight time, number of flights, distance, average landing score or smoothest landing, for today, this week, this month, this year or all time. There are also rankings for the busiest airports and the most-flown aircraft. The top three get gold, silver and bronze medals, and your own position and totals are pinned at the top.
- **What counts.** Completed flights count automatically, including ones already in your logbook. Flights where you slewed or teleported don't count.
- **Your name and opting out.** Choose the name shown on the leaderboard, or opt out completely, in Settings → Leaderboard.
- **Flare Premium badge.** Premium members show a gold crown badge on the leaderboard and on the live map, ready for when Flare Premium launches.
- **The Flare live service is switched on.** Flare pilots now appear on each other's maps in orange, and friends added by Flare ID appear in green.
- **Friends.** Add friends by their Flare ID or their VATSIM/IVAO CID, and they show in green on the map. You can also click any aircraft and choose "Add friend". Your own Flare ID is in Settings → Flare live map.
- **Aircraft details.** Click any aircraft to see its callsign, pilot, network, altitude, ground speed, heading, aircraft type, route and CID.
- **Traffic and ATC totals.** Each network shows its own count, plus a total for everything switched on.
- **Flare pilots on the live map.** Everyone flying with Flare now appears on each other's map in orange, showing callsign, aircraft, route and simulator. You can turn this off or set your own callsign in Settings → Flare live map. Only your position, altitude, speed, callsign, aircraft type and planned airports are shared, and you drop off the map a minute after you stop flying.
- **Airport layout.** Zoom in on an airport to see taxiways (with their names), aprons, terminals, numbered stands and gates, from OpenStreetMap.
- **Controller details.** Click an online sector or airport badge to see the callsign, controller name, position, frequency, time online and the controller's info text.
- **Approach and local control areas.** These are now drawn as their own airspace, for example Jersey Control (EGJJ_C_APP / EGJJ_C_CTR) and London Heathrow approach. The outlines come from the SimAware TRACON project.
- **Mapbox maps.** There are Dark, Light, Streets and Satellite styles, with Mapbox and OpenStreetMap credits.
- **Mapbox token:**
  - the release build can include a Mapbox token, so the map works out of the box;
  - users can paste their own public token in Settings → Map instead;
  - without a token, or if Mapbox rejects it, Flare falls back to the free OpenStreetMap-based map automatically.
- **Live map** built on OpenStreetMap data:
  - your aircraft and its trail, coloured by altitude from green on the ground to purple above FL400;
  - your SimBrief route as a dashed line with waypoint names;
  - follow mode, and dark, light and OpenStreetMap styles.
- **Flight maps with playback:** any flight can be opened on the map. You get:
  - the trail coloured by altitude, the planned route, and departure and landing markers with their stats;
  - playback from 10× to 300×, showing elapsed time, altitude, ground speed, distance and fuel.
- **Online networks:** VATSIM, IVAO and POSCON traffic and ATC, each switchable on and off. Online centre and FSS sectors are drawn as outlines from the VATSpy data, and airport controllers (delivery, ground, tower, approach, ATIS) as badges. Feeds refresh every 30 s.
- **Light and dark themes:** neutral greys and blacks, or clean white, with Flare orange as the only accent. Switch between automatic, light and dark from the header.
- **Setup wizard** on first start, replacing the welcome tour. It lets you:
  - pick your language and simulator;
  - enter your SimBrief username and import your flight;
  - install the in-sim panel for each MSFS version found;
  - turn on auto-start.
- The wizard can be run again any time from Settings.
- **Start Flare when MSFS starts:** Flare adds itself to the sim's `exe.xml` launch list. Other add-ons' entries are kept, and a backup is made first.
- **Start Flare with Windows**, minimised.
- **Changelog:** a "What's new" window after each update, and the full history in Settings. GitHub release notes now come from this changelog.
- **X-Plane 12 and 11 support** over X-Plane's built-in UDP data protocol, with no plugin needed.
- **Simulator auto-detection:** Flare listens for MSFS and X-Plane at once and follows whichever is flying.
- **Simulator settings:** a Simulator section in Settings, with an X-Plane address field for X-Plane on another PC. Also available as the `--sim` and `--xplane` options.
- **German, French and Spanish.** This includes coaching tips, badges, the welcome tour, share cards and the in-sim panel. Flare follows your Windows language, or you can pick one in Settings.
- **Personal bests** for softest landing (overall, per aircraft and per airport) and for best landing and departure scores, with pop-ups when you set one.
- **Stats page** with your all-time bests, weekly trends and tables per aircraft and per airport.
- **Weather at touchdown**, written like a weather report (METAR), with gusts measured over the last minute, plus visibility, temperature, QNH and precipitation.
- **"Gust Buster" badge**, and coaching for gusty days.
- **Backup and restore** of the whole logbook and settings. Your current logbook is kept as a copy when you restore.
- **First-run welcome tour.**
- **Approach and takeoff replay:**
  - a side view with the aircraft at its real pitch against the 3° glidepath;
  - a top-down view of the runway;
  - live readouts;
  - play/pause, speeds from 0.5× to 4×, a scrubber, and a zoom to the final 30 s or the rotation.
- **Aircraft classes:** Flare detects light aircraft, turboprops, business jets, narrow-bodies and wide-bodies from the aircraft and your SimBrief type. You can override the class in Settings.
- **Class-specific targets** for landing rate, flare height, touchdown zone, rotation rate and tail-strike pitch.
- **Coaching:** plain-English tips on every landing and departure. The top tip also shows in the in-sim panel.
- **Flights:** each departure is paired with its landing, from block-off to block-on. A flight records:
  - taxi-out, air time, taxi-in and block time;
  - flown and great-circle distance;
  - cruise altitude and fuel used;
  - a combined grade.
- **Flight report** with altitude, speed and fuel charts and a route map, compared with your SimBrief plan.
- **Flights tab** in the logbook, with totals and CSV export.
- **Fuel on board** is now read from the sim.
- **Flare branding:** the new app icon, the wordmark in the header and on share cards, and a navy, sky-blue and orange colour scheme.
- **Badges:** 38 achievements in four tiers, with progress bars, unlock pop-ups and a Badges page. Your existing logbook history counts.
- **Departure analysis:**
  - Vr, liftoff speed and rotation rate;
  - pitch at liftoff (tail-strike check);
  - ground roll and runway remaining;
  - centerline tracking;
  - initial climb and gear-up time.
- **Departures tab** with stats, and departure share cards.
- **Takeoff and landing weight** compared with your SimBrief plan, with an overweight-landing warning.
- **Home screen:** your next SimBrief flight, a ready check, stats and recent landings.
- **Shareable landing card:** copy it as an image, save it as a PNG, or copy it as text.

### Changed
- Header buttons show just their icons on narrower windows.
- Online traffic on the map refreshes every 15 seconds instead of 30.
- The Flare live service has a new address. Update to keep seeing Flare pilots on the map.
- Release builds now set up the Flare live service. This build went out before the service was ready, so it has no changes for users.
- **Smooth zooming.** All traffic is now drawn on a single canvas, so thousands of aircraft no longer make zooming and panning stutter. Wheel zoom also moves in finer steps.
- **Network colours.** Each network has its own colour (VATSIM grey, IVAO sky blue, POSCON purple), with a colour dot by each toggle. Flare pilots are orange and friends are green.
- **Full-window map.** The map now fills the whole window below the header.
- **Theme changes.** Switching between light and dark now re-colours the open map straight away.
- **One world on the map.** Zooming out stops when the world fills the window, instead of repeating the map side by side. You can now zoom in further, down to stand level.
- **Selected sector highlight.** Clicking a sector highlights its own airspace outline instead of drawing a square box around it.
- **New free fallback map.** Without a Mapbox token, Flare now uses OpenStreetMap tiles recoloured to match the theme. CARTO's free tiles had started showing "API key required".
- The flight track is recorded every 5 s, instead of every 10 s.
- A landing or takeoff no longer switches away from the map page; it just shows its pop-up.
- Opening Flare when it's already running no longer shows an error; the second copy just steps aside.
- Flight phases and liftoff decisions are now written to `flare.log`.

### Removed
- POSCON traffic and ATC.

### Fixed
- Importing from SimBrief failed with "'list' object has no attribute 'get'" when parts of the flight plan were empty, for example a plan without a route list.
- Settings and other dialogs opened behind the map when the Map view was showing.
- Every file is now read and written as UTF-8 on Windows.
- Downloads, such as CSV export, now work inside the desktop window.
- Aircraft names like "A320neo" and "777-300ER" are now recognised correctly.
- The MSFS 2024 toolbar button was blank. The icon is now installed where both MSFS 2020 and 2024 look for it.
- A slow flight load in MSFS 2024 could log a fake landing at the gate.
- The Overlay window now shows live data and your last landing straight away.

## [1.0] - 2026-11-28

### Added
- **In-sim toolbar panel** for MSFS 2020 and 2024, installed from Settings. No MSFS SDK is needed.
- **Desktop window** in place of a browser tab.
- **Auto-update** from GitHub releases. Updates are verified with SHA-256 and installed on restart, never mid-flight.
- **SimBrief import:** landings are tagged with your flight and checked against the plan.
- **Settings:** SimBrief, updates and the runway database. The runway database now downloads automatically.
- **First release:** landing analysis for MSFS over SimConnect.
  - **Touchdown:** landing rate, G-force, speeds, wind, pitch, bank and crab.
  - **Bounces** and **runway and touchdown-zone** analysis.
  - **Approach:** flare and stabilised-approach checks.
  - **Rollout** and an overall **score**.
- Local dashboard, logbook with CSV export, and an overlay.
- Single-file Windows `Flare.exe`, built automatically.

### Changed
- **Runway matching** falls back to the aircraft heading when the GPS track isn't available.
- **Charts** keep more detail around touchdown.
- **SimBrief:** the generated date and enroute time now display correctly.

### Fixed
- The rollout now ends at 40 kt taxi speed.
