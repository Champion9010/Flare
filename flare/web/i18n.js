/* Flare translations. English is the source language: UI strings are looked up by their
   English text (whitespace-collapsed). Coaching tips are translated from their template id. */
const FLARE_LANGS = { en: "English", de: "Deutsch", fr: "Français", es: "Español" };

const I18N = {
de: {
  "Home": "Start", "⌂ Home": "⌂ Start", "🏆 Badges": "🏆 Abzeichen", "📈 Stats": "📈 Statistik", "⚙ Settings": "⚙ Einstellungen",
  "Overlay": "Overlay", "Settings": "Einstellungen", "Close": "Schließen", "Share": "Teilen", "▶ Replay": "▶ Wiederholung",
  "Connecting…": "Verbinde…", "Disconnected — retrying": "Getrennt — neuer Versuch", "On ground": "Am Boden", "Airborne": "In der Luft",
  "Landing": "Landung", "Demo mode (synthetic flights)": "Demo-Modus (simulierte Flüge)", "Connected to MSFS": "Mit MSFS verbunden",
  "Waiting for simulator": "Warte auf den Simulator", "Simulator disconnected": "Simulator getrennt",
  "AGL ft": "AGL ft", "V/S fpm": "V/S fpm", "IAS kt": "IAS kt", "GS kt": "GS kt", "Wind": "Wind",
  "Latest landing": "Letzte Landung", "No landings yet.": "Noch keine Landungen.",
  "Fly an approach and touch down — the analysis appears here.": "Flieg einen Anflug und setz auf — die Analyse erscheint hier.",
  "Vertical profile": "Vertikalprofil", "Height above touchdown": "Höhe über Aufsetzpunkt", "3° glidepath": "3°-Gleitpfad",
  "Sink rate — last 20 s": "Sinkrate — letzte 20 s", "Speed & G — last 20 s": "Fahrt & G — letzte 20 s",
  "Runway — touchdown & rollout": "Piste — Aufsetzen & Ausrollen", "Logbook": "Flugbuch", "Export CSV": "CSV exportieren",
  "Flights": "Flüge", "Landings": "Landungen", "Departures": "Abflüge", "Date": "Datum", "Flight": "Flug", "Aircraft": "Flugzeug",
  "Airport": "Flughafen", "Rwy": "Piste", "Score": "Punkte", "Type": "Art", "From": "Von", "To": "Nach", "Block": "Block", "Air": "Luft",
  "Distance": "Strecke", "Fuel": "Treibstoff", "Grade": "Note", "Rotation": "Rotation", "C/L max": "Mittellinie max.",
  "full stop": "Landung", "touch & go": "Touch & Go", "Your logbook is empty.": "Dein Flugbuch ist leer.",
  "Average rate": "Ø Sinkrate", "Softest": "Weichste", "Average score": "Ø Punkte", "Best score": "Beste Punktzahl",
  "Block hours": "Blockstunden", "Air hours": "Flugstunden", "Distance flown": "Geflogene Strecke", "Airports": "Flughäfen",
  "Average grade score": "Ø Gesamtnote", "Avg rotation rate": "Ø Rotationsrate", "Avg max centerline dev": "Ø max. Mittellinienabw.",
  "Avg gear-up time": "Ø Fahrwerk-ein-Zeit",
  "Peak G": "Max. G", "IAS / GS": "IAS / GS", "Bounces": "Hüpfer", "Pitch": "Längsneigung", "Bank": "Querneigung",
  "Drift (crab)": "Vorhaltewinkel", "Headwind": "Gegenwind", "Tailwind": "Rückenwind", "Crosswind": "Seitenwind",
  "Touchdown from threshold": "Aufsetzpunkt ab Schwelle", "Centerline": "Mittellinie", "Threshold height": "Schwellenhöhe",
  "Rollout to 40 kt": "Ausrollen bis 40 kt", "Runway remaining": "Restpiste", "Max decel": "Max. Verzögerung", "Rollout": "Ausrollen",
  "Flare": "Abfangen", "Approach sink": "Sinkrate im Anflug", "Flare height": "Abfanghöhe", "Sink reduced": "Sinkrate reduziert",
  "50 ft → touchdown": "50 ft → Aufsetzen", "Float distance": "Schwebestrecke", "Flare duration": "Abfangdauer",
  "Stabilised approach": "Stabilisierter Anflug", "Score breakdown": "Punkteaufschlüsselung", "Landing rate": "Sinkrate",
  "G-force": "G-Kraft", "Alignment": "Ausrichtung", "Touchdown zone": "Aufsetzzone", "Stability": "Stabilität",
  "Rotation rate": "Rotationsrate", "Liftoff attitude": "Abhebelage", "Initial climb": "Anfangssteigflug", "Gear retraction": "Fahrwerk einfahren",
  "Coaching": "Coaching", "Weather at touchdown": "Wetter beim Aufsetzen", "Personal best!": "Persönliche Bestleistung!",
  "Badges earned": "Erhaltene Abzeichen", "Nothing to improve on this one — well flown.": "Hier gibt's nichts zu verbessern — gut geflogen.",
  "Bounces ": "Hüpfer ", "Vr (rotate)": "Vr (Rotation)", "Liftoff speed": "Abhebegeschwindigkeit", "Rotate → liftoff": "Rotation → Abheben",
  "Pitch at liftoff": "Neigung beim Abheben", "Max pitch (10 s)": "Max. Neigung (10 s)", "Bank at liftoff": "Querneigung beim Abheben",
  "Ground roll": "Startrollstrecke", "Roll time": "Rollzeit", "Avg acceleration": "Ø Beschleunigung", "Roll started": "Rollbeginn",
  "Runway left at liftoff": "Restpiste beim Abheben", "Max centerline dev": "Max. Mittellinienabw.",
  "Speed at 35 ft": "Fahrt bei 35 ft", "Time to 1000 ft": "Zeit bis 1000 ft", "Avg climb": "Ø Steigrate", "Max bank < 1000 ft": "Max. Querneigung < 1000 ft",
  "Lowest V/S after 35 ft": "Niedrigste V/S nach 35 ft", "Gear up": "Fahrwerk ein", "fixed gear": "festes Fahrwerk", "not retracted": "nicht eingefahren",
  "Climb profile — height above liftoff": "Steigprofil — Höhe über Abhebepunkt", "Pitch — rotation": "Längsneigung — Rotation",
  "Speed — takeoff roll": "Fahrt — Startlauf", "Runway — takeoff roll": "Piste — Startlauf", "Lateral scale exaggerated.": "Seitlicher Maßstab überhöht.",
  "Lateral scale exaggerated. Green: touchdown zone; bars: 1000 ft aiming point.": "Seitlicher Maßstab überhöht. Grün: Aufsetzzone; Balken: 1000-ft-Zielpunkt.",
  "Block time": "Blockzeit", "Air time": "Flugzeit", "Taxi out / in": "Rollen raus / rein", "Great circle": "Großkreis",
  "Cruise altitude": "Reiseflughöhe", "Max ground speed": "Max. Grundgeschwindigkeit", "Fuel used (block)": "Verbrauch (Block)",
  "Fuel remaining": "Restkraftstoff", "Departure & landing": "Start & Landung", "Flight grade = 40% departure + 60% landing.": "Flugnote = 40 % Start + 60 % Landung.",
  "Altitude profile": "Höhenprofil", "Ground speed": "Grundgeschwindigkeit", "Fuel on board": "Kraftstoff an Bord", "Route": "Route",
  "No departure — this flight started in the air": "Kein Start — dieser Flug begann in der Luft", "View →": "Ansehen →",
  "✓ flown as planned": "✓ wie geplant geflogen", "✗ route differs": "✗ Route weicht ab",
  "Your next flight": "Dein nächster Flug", "Last flight plan — already flown": "Letzter Flugplan — bereits geflogen",
  "Departure runway": "Startbahn", "Arrival runway": "Landebahn", "Alternate": "Ausweichflughafen", "Enroute": "Flugzeit",
  "Cruise": "Reiseflug", "Planned landing weight": "Geplantes Landegewicht", "Import my next flight from SimBrief": "Nächsten Flug aus SimBrief importieren",
  "Re-import from SimBrief": "Erneut aus SimBrief importieren", "Generate your next OFP on SimBrief, then import it here.": "Erstelle deinen nächsten OFP auf SimBrief und importiere ihn hier.",
  "Load up in MSFS and fly — your landing is analysed automatically and checked against this plan.": "Starte MSFS und flieg — deine Landung wird automatisch analysiert und mit diesem Plan verglichen.",
  "Plan with SimBrief, fly in MSFS": "Mit SimBrief planen, in MSFS fliegen",
  "Import your SimBrief flight plan to tag each landing with the flight and check you landed where and on the runway you planned.": "Importiere deinen SimBrief-Flugplan, um jede Landung dem Flug zuzuordnen und zu prüfen, ob du wie geplant gelandet bist.",
  "Import": "Importieren", "Or just fly — Flare analyses every landing either way.": "Oder flieg einfach — Flare analysiert jede Landung so oder so.",
  "Ready check": "Bereitschaftscheck", "Badges": "Abzeichen", "View all": "Alle ansehen", "Your stats": "Deine Statistik",
  "Previous landings": "Frühere Landungen", "Last landing": "Letzte Landung", "Last departure": "Letzter Abflug", "Last flight": "Letzter Flug",
  "View analysis": "Analyse ansehen", "View flight": "Flug ansehen", "Next up:": "Als Nächstes:",
  "Land or take off to earn your first badge.": "Lande oder starte, um dein erstes Abzeichen zu verdienen.",
  "Avg fpm": "Ø fpm", "Softest fpm": "Weichste fpm", "Avg score": "Ø Punkte", "Avg rotation": "Ø Rotation", "Avg C/L dev": "Ø Mittellinienabw.",
  "6 runways loaded": "6 Pisten geladen", "SimBrief plan imported": "SimBrief-Plan importiert", "No SimBrief plan (optional)": "Kein SimBrief-Plan (optional)",
  "In-sim panel installed": "In-Sim-Panel installiert", "In-sim panel not installed": "In-Sim-Panel nicht installiert", "Install": "Installieren",
  "Runway database not loaded": "Pistendatenbank nicht geladen", "Waiting for MSFS…": "Warte auf MSFS…",
  "Personal bests and how you're trending week by week.": "Bestleistungen und deine Entwicklung Woche für Woche.",
  "Softest landing": "Weichste Landung", "Best landing": "Beste Landung", "Best departure": "Bester Abflug", "Longest flight": "Längster Flug",
  "Average score per week": "Ø Punkte pro Woche", "Average landing rate per week (fpm)": "Ø Sinkrate pro Woche (fpm)",
  "Landings per week": "Landungen pro Woche", "By aircraft": "Nach Flugzeug", "By airport": "Nach Flughafen", "Average": "Durchschnitt",
  "Nothing yet.": "Noch nichts.", "No landings yet": "Noch keine Landungen", "Fly a few more to see trends": "Flieg noch ein paar Mal, um Trends zu sehen",
  "SimBrief": "SimBrief", "SimBrief username or pilot ID": "SimBrief-Benutzername oder Piloten-ID", "Import latest flight": "Letzten Flug importieren",
  "Flare tags each landing with your planned flight and checks destination & runway.": "Flare ordnet jede Landung deinem geplanten Flug zu und prüft Ziel & Piste.",
  "Clear flight": "Flug entfernen", "Aircraft class": "Flugzeugklasse", "Detect automatically": "Automatisch erkennen",
  "Light aircraft (GA)": "Leichtflugzeug (GA)", "Turboprop": "Turboprop", "Business jet": "Businessjet", "Narrow-body airliner": "Schmalrumpf-Verkehrsflugzeug",
  "Wide-body airliner": "Großraum-Verkehrsflugzeug", "Light aircraft": "Leichtflugzeug",
  "Scores and coaching use targets for the class of aircraft (landing rate, flare height, rotation rate, tail-strike pitch). Flare detects it from the aircraft and your SimBrief plan; override it here if it guesses wrong.": "Bewertung und Coaching nutzen Zielwerte der Flugzeugklasse (Sinkrate, Abfanghöhe, Rotationsrate, Heckaufsetz-Winkel). Flare erkennt sie anhand des Flugzeugs und deines SimBrief-Plans; korrigiere sie hier, falls nötig.",
  "In-sim panel": "In-Sim-Panel", "Adds a Flare button to the MSFS toolbar, showing live data and your last landing inside the sim (works in VR). Restart MSFS after installing.": "Fügt der MSFS-Werkzeugleiste eine Flare-Schaltfläche mit Live-Daten und deiner letzten Landung hinzu (auch in VR). Starte MSFS nach der Installation neu.",
  "No MSFS installation found on this PC.": "Keine MSFS-Installation auf diesem PC gefunden.", "Not installed": "Nicht installiert", "Installed ✓": "Installiert ✓",
  "Reinstall": "Neu installieren", "Update": "Aktualisieren", "Remove": "Entfernen", "Updates": "Updates", "Check now": "Jetzt prüfen",
  "Restart to update": "Neustart zum Aktualisieren", "Download & restart": "Herunterladen & neu starten",
  "Download updates automatically (installed when you restart Flare — never mid-flight)": "Updates automatisch herunterladen (werden beim Neustart von Flare installiert — nie mitten im Flug)",
  "Checking for updates…": "Suche nach Updates…", "Backup & restore": "Sicherung & Wiederherstellung", "Save backup": "Sicherung speichern",
  "Open folder": "Ordner öffnen", "Restore from backup…": "Aus Sicherung wiederherstellen…", "Restart now": "Jetzt neu starten",
  "Backs up your whole logbook (flights, landings, departures, badges) and settings to Documents\\Flare Backups.": "Sichert dein ganzes Flugbuch (Flüge, Landungen, Abflüge, Abzeichen) und die Einstellungen nach Dokumente\\Flare Backups.",
  "Saving backup…": "Sicherung wird gespeichert…", "Runway database": "Pistendatenbank", "Download / refresh": "Herunterladen / aktualisieren",
  "Help": "Hilfe", "Show the welcome tour again": "Willkommenstour erneut zeigen", "Language": "Sprache",
  "Later": "Später", "Share landing": "Landung teilen", "Share departure": "Abflug teilen", "Paste it into Discord, Reddit or anywhere else.": "Füge es in Discord, Reddit oder anderswo ein.",
  "Copy image": "Bild kopieren", "Save PNG": "PNG speichern", "Copy text": "Text kopieren", "Image copied — paste it with Ctrl+V.": "Bild kopiert — mit Strg+V einfügen.",
  "Text copied.": "Text kopiert.", "Couldn't copy the image here — use Save PNG instead.": "Bild konnte nicht kopiert werden — nutze stattdessen „PNG speichern“.",
  "Replay": "Wiederholung", "Side view": "Seitenansicht", "From above": "Von oben", "(lateral scale exaggerated)": "(seitlicher Maßstab überhöht)",
  "Final 30 s": "Letzte 30 s", "To touchdown": "Bis Aufsetzen", "Since liftoff": "Seit Abheben", "Height": "Höhe",
  "Skip": "Überspringen", "Back": "Zurück", "Next": "Weiter", "Let's fly": "Los geht's",
  "Badges": "Abzeichen", "Milestones": "Meilensteine", "Landing skill": "Landekönnen", "Streaks": "Serien", "Explorer": "Entdecker", "Just for fun": "Nur zum Spaß",
  "Butter": "Butterweich", "Smooth": "Sanft", "Acceptable": "Akzeptabel", "Firm": "Fest", "Hard": "Hart", "Inspection required": "Inspektion nötig", "Fuel at landing": "Treibstoff bei der Landung", "below final reserve": "unter der Endreserve", "below divert fuel": "unter dem Ausweichtreibstoff", "Hard landing": "Harte Landung", 
  "Departure": "Abflug", "Stable": "Stabil", "Not flown (approach started below this height)": "Nicht geflogen (Anflug unterhalb dieser Höhe begonnen)",
  "sim touchdown value": "Sim-Aufsetzwert", "vertical speed": "Vertikalgeschwindigkeit", "Personal best": "Persönliche Bestleistung",
  "Create an image of this landing to share": "Ein Bild dieser Landung zum Teilen erstellen", "Replay the approach or takeoff": "Anflug oder Start erneut abspielen",
  "Settings, SimBrief and updates": "Einstellungen, SimBrief und Updates", "Open a small always-on-top window with live data and your last landing": "Kleines Fenster im Vordergrund mit Live-Daten und deiner letzten Landung öffnen",
  "Source of the landing rate": "Quelle der Sinkrate", "Delete": "Löschen",
  "No flights yet — a flight is logged from block-off to block-on (or from the air if you spawn on approach).": "Noch keine Flüge — ein Flug wird von Off-Block bis On-Block aufgezeichnet (oder ab der Luft, wenn du im Anflug startest).",
  "No departures yet — they're logged automatically when you take off.": "Noch keine Abflüge — sie werden beim Start automatisch aufgezeichnet.",
  "TOUCHDOWN": "AUFSETZEN", "LIFTOFF": "ABHEBEN", "LANDING REPORT": "LANDEBERICHT", "DEPARTURE REPORT": "ABFLUGBERICHT",
  "G-FORCE": "G-KRAFT", "IAS": "IAS", "WIND": "WIND", "FROM THRESHOLD": "AB SCHWELLE", "CENTERLINE": "MITTELLINIE", "BOUNCES": "HÜPFER",
  "PITCH": "NEIGUNG", "CROSSWIND": "SEITENWIND", "VR": "VR", "LIFTOFF ": "ABHEBEN", "PITCH AT LIFTOFF": "NEIGUNG BEIM ABHEBEN",
  "MAX C/L DEV": "MAX. MITTELLINIENABW.", "TO 1000 FT": "BIS 1000 FT", "GEAR UP": "FAHRWERK EIN", "Runway not identified": "Piste nicht erkannt",
},
fr: {
  "Home": "Accueil", "⌂ Home": "⌂ Accueil", "🏆 Badges": "🏆 Badges", "📈 Stats": "📈 Statistiques", "⚙ Settings": "⚙ Réglages",
  "Settings": "Réglages", "Close": "Fermer", "Share": "Partager", "▶ Replay": "▶ Rejouer",
  "Connecting…": "Connexion…", "Disconnected — retrying": "Déconnecté — nouvelle tentative", "On ground": "Au sol", "Airborne": "En vol",
  "Landing": "Atterrissage", "Demo mode (synthetic flights)": "Mode démo (vols simulés)", "Connected to MSFS": "Connecté à MSFS",
  "Waiting for simulator": "En attente du simulateur", "Simulator disconnected": "Simulateur déconnecté", "Wind": "Vent",
  "Latest landing": "Dernier atterrissage", "No landings yet.": "Aucun atterrissage pour l'instant.",
  "Fly an approach and touch down — the analysis appears here.": "Faites une approche et posez-vous — l'analyse apparaît ici.",
  "Vertical profile": "Profil vertical", "Height above touchdown": "Hauteur au-dessus du point de toucher", "3° glidepath": "Plan de descente 3°",
  "Sink rate — last 20 s": "Taux de chute — 20 dernières s", "Speed & G — last 20 s": "Vitesse & G — 20 dernières s",
  "Runway — touchdown & rollout": "Piste — toucher & roulage", "Logbook": "Carnet de vol", "Export CSV": "Exporter CSV",
  "Flights": "Vols", "Landings": "Atterrissages", "Departures": "Décollages", "Date": "Date", "Flight": "Vol", "Aircraft": "Avion",
  "Airport": "Aéroport", "Rwy": "Piste", "Score": "Score", "Type": "Type", "From": "De", "To": "À", "Block": "Bloc", "Air": "Vol",
  "Distance": "Distance", "Fuel": "Carburant", "Grade": "Note", "Rotation": "Rotation", "C/L max": "Axe max",
  "full stop": "complet", "touch & go": "touch & go", "Your logbook is empty.": "Votre carnet de vol est vide.",
  "Average rate": "Taux moyen", "Softest": "Le plus doux", "Average score": "Score moyen", "Best score": "Meilleur score",
  "Block hours": "Heures bloc", "Air hours": "Heures de vol", "Distance flown": "Distance parcourue", "Airports": "Aéroports",
  "Average grade score": "Note moyenne", "Avg rotation rate": "Taux de rotation moyen", "Avg max centerline dev": "Écart d'axe max moyen",
  "Avg gear-up time": "Temps moyen de rentrée du train",
  "Peak G": "G max", "Bounces": "Rebonds", "Pitch": "Assiette", "Bank": "Inclinaison", "Drift (crab)": "Dérive (crabe)",
  "Headwind": "Vent de face", "Tailwind": "Vent arrière", "Crosswind": "Vent de travers",
  "Touchdown from threshold": "Toucher depuis le seuil", "Centerline": "Axe", "Threshold height": "Hauteur au seuil",
  "Rollout to 40 kt": "Roulage jusqu'à 40 kt", "Runway remaining": "Piste restante", "Max decel": "Décélération max", "Rollout": "Roulage",
  "Flare": "Arrondi", "Approach sink": "Taux de chute en approche", "Flare height": "Hauteur d'arrondi", "Sink reduced": "Chute réduite de",
  "50 ft → touchdown": "50 ft → toucher", "Float distance": "Distance de flottement", "Flare duration": "Durée de l'arrondi",
  "Stabilised approach": "Approche stabilisée", "Score breakdown": "Détail du score", "Landing rate": "Taux d'atterrissage",
  "G-force": "Facteur de charge", "Alignment": "Alignement", "Touchdown zone": "Zone de toucher", "Stability": "Stabilité",
  "Rotation rate": "Taux de rotation", "Liftoff attitude": "Assiette au décollage", "Initial climb": "Montée initiale", "Gear retraction": "Rentrée du train",
  "Coaching": "Conseils", "Weather at touchdown": "Météo au toucher", "Personal best!": "Record personnel !",
  "Badges earned": "Badges obtenus", "Nothing to improve on this one — well flown.": "Rien à améliorer — bien piloté.",
  "Vr (rotate)": "Vr (rotation)", "Liftoff speed": "Vitesse de décollage", "Rotate → liftoff": "Rotation → envol",
  "Pitch at liftoff": "Assiette à l'envol", "Max pitch (10 s)": "Assiette max (10 s)", "Bank at liftoff": "Inclinaison à l'envol",
  "Ground roll": "Roulage au sol", "Roll time": "Durée du roulage", "Avg acceleration": "Accélération moyenne", "Roll started": "Début du roulage",
  "Runway left at liftoff": "Piste restante à l'envol", "Max centerline dev": "Écart d'axe max",
  "Speed at 35 ft": "Vitesse à 35 ft", "Time to 1000 ft": "Temps jusqu'à 1000 ft", "Avg climb": "Montée moyenne", "Max bank < 1000 ft": "Inclinaison max < 1000 ft",
  "Lowest V/S after 35 ft": "V/S mini après 35 ft", "Gear up": "Train rentré", "fixed gear": "train fixe", "not retracted": "non rentré",
  "Climb profile — height above liftoff": "Profil de montée — hauteur au-dessus de l'envol", "Pitch — rotation": "Assiette — rotation",
  "Speed — takeoff roll": "Vitesse — roulage au décollage", "Runway — takeoff roll": "Piste — roulage au décollage", "Lateral scale exaggerated.": "Échelle latérale exagérée.",
  "Lateral scale exaggerated. Green: touchdown zone; bars: 1000 ft aiming point.": "Échelle latérale exagérée. Vert : zone de toucher ; barres : point de visée 1000 ft.",
  "Block time": "Temps bloc", "Air time": "Temps de vol", "Taxi out / in": "Roulage départ / arrivée", "Great circle": "Orthodromie",
  "Cruise altitude": "Altitude de croisière", "Max ground speed": "Vitesse sol max", "Fuel used (block)": "Carburant utilisé (bloc)",
  "Fuel remaining": "Carburant restant", "Departure & landing": "Décollage & atterrissage", "Flight grade = 40% departure + 60% landing.": "Note du vol = 40 % décollage + 60 % atterrissage.",
  "Altitude profile": "Profil d'altitude", "Ground speed": "Vitesse sol", "Fuel on board": "Carburant à bord", "Route": "Route",
  "No departure — this flight started in the air": "Pas de décollage — ce vol a commencé en vol", "View →": "Voir →",
  "✓ flown as planned": "✓ volé comme prévu", "✗ route differs": "✗ route différente",
  "Your next flight": "Votre prochain vol", "Last flight plan — already flown": "Dernier plan de vol — déjà effectué",
  "Departure runway": "Piste de départ", "Arrival runway": "Piste d'arrivée", "Alternate": "Dégagement", "Enroute": "En route",
  "Cruise": "Croisière", "Planned landing weight": "Masse à l'atterrissage prévue", "Import my next flight from SimBrief": "Importer mon prochain vol depuis SimBrief",
  "Re-import from SimBrief": "Réimporter depuis SimBrief", "Generate your next OFP on SimBrief, then import it here.": "Générez votre prochain OFP sur SimBrief, puis importez-le ici.",
  "Load up in MSFS and fly — your landing is analysed automatically and checked against this plan.": "Lancez MSFS et volez — votre atterrissage est analysé automatiquement et comparé à ce plan.",
  "Plan with SimBrief, fly in MSFS": "Planifiez avec SimBrief, volez dans MSFS",
  "Import your SimBrief flight plan to tag each landing with the flight and check you landed where and on the runway you planned.": "Importez votre plan de vol SimBrief pour associer chaque atterrissage au vol et vérifier la destination et la piste prévues.",
  "Import": "Importer", "Or just fly — Flare analyses every landing either way.": "Ou volez simplement — Flare analyse chaque atterrissage dans tous les cas.",
  "Ready check": "Vérifications", "Badges": "Badges", "View all": "Tout voir", "Your stats": "Vos statistiques",
  "Previous landings": "Atterrissages précédents", "Last landing": "Dernier atterrissage", "Last departure": "Dernier décollage", "Last flight": "Dernier vol",
  "View analysis": "Voir l'analyse", "View flight": "Voir le vol", "Next up:": "Prochain :",
  "Land or take off to earn your first badge.": "Atterrissez ou décollez pour gagner votre premier badge.",
  "Avg fpm": "fpm moy.", "Softest fpm": "fpm le plus doux", "Avg score": "Score moy.", "Avg rotation": "Rotation moy.", "Avg C/L dev": "Écart d'axe moy.",
  "SimBrief plan imported": "Plan SimBrief importé", "No SimBrief plan (optional)": "Pas de plan SimBrief (facultatif)",
  "In-sim panel installed": "Panneau en jeu installé", "In-sim panel not installed": "Panneau en jeu non installé", "Install": "Installer",
  "Runway database not loaded": "Base de pistes non chargée", "Waiting for MSFS…": "En attente de MSFS…",
  "Personal bests and how you're trending week by week.": "Vos records et votre progression semaine après semaine.",
  "Softest landing": "Atterrissage le plus doux", "Best landing": "Meilleur atterrissage", "Best departure": "Meilleur décollage", "Longest flight": "Vol le plus long",
  "Average score per week": "Score moyen par semaine", "Average landing rate per week (fpm)": "Taux d'atterrissage moyen par semaine (fpm)",
  "Landings per week": "Atterrissages par semaine", "By aircraft": "Par avion", "By airport": "Par aéroport", "Average": "Moyenne",
  "Nothing yet.": "Rien pour l'instant.", "No landings yet": "Aucun atterrissage", "Fly a few more to see trends": "Volez encore un peu pour voir les tendances",
  "SimBrief username or pilot ID": "Nom d'utilisateur ou ID pilote SimBrief", "Import latest flight": "Importer le dernier vol",
  "Flare tags each landing with your planned flight and checks destination & runway.": "Flare associe chaque atterrissage à votre vol prévu et vérifie destination & piste.",
  "Clear flight": "Effacer le vol", "Aircraft class": "Catégorie d'avion", "Detect automatically": "Détection automatique",
  "Light aircraft (GA)": "Avion léger (AG)", "Business jet": "Jet d'affaires", "Narrow-body airliner": "Avion de ligne monocouloir",
  "Wide-body airliner": "Avion de ligne gros-porteur", "Light aircraft": "Avion léger",
  "Scores and coaching use targets for the class of aircraft (landing rate, flare height, rotation rate, tail-strike pitch). Flare detects it from the aircraft and your SimBrief plan; override it here if it guesses wrong.": "Les scores et conseils utilisent des cibles adaptées à la catégorie d'avion (taux d'atterrissage, hauteur d'arrondi, taux de rotation, assiette de tail-strike). Flare la détecte via l'avion et votre plan SimBrief ; corrigez-la ici si besoin.",
  "In-sim panel": "Panneau en jeu", "Adds a Flare button to the MSFS toolbar, showing live data and your last landing inside the sim (works in VR). Restart MSFS after installing.": "Ajoute un bouton Flare à la barre d'outils de MSFS avec les données en direct et votre dernier atterrissage (fonctionne en VR). Redémarrez MSFS après l'installation.",
  "No MSFS installation found on this PC.": "Aucune installation de MSFS trouvée sur ce PC.", "Not installed": "Non installé", "Installed ✓": "Installé ✓",
  "Reinstall": "Réinstaller", "Update": "Mettre à jour", "Remove": "Supprimer", "Updates": "Mises à jour", "Check now": "Vérifier",
  "Restart to update": "Redémarrer pour mettre à jour", "Download & restart": "Télécharger & redémarrer",
  "Download updates automatically (installed when you restart Flare — never mid-flight)": "Télécharger les mises à jour automatiquement (installées au redémarrage de Flare — jamais en plein vol)",
  "Checking for updates…": "Recherche de mises à jour…", "Backup & restore": "Sauvegarde & restauration", "Save backup": "Enregistrer une sauvegarde",
  "Open folder": "Ouvrir le dossier", "Restore from backup…": "Restaurer une sauvegarde…", "Restart now": "Redémarrer maintenant",
  "Backs up your whole logbook (flights, landings, departures, badges) and settings to Documents\\Flare Backups.": "Sauvegarde tout votre carnet (vols, atterrissages, décollages, badges) et vos réglages dans Documents\\Flare Backups.",
  "Saving backup…": "Sauvegarde en cours…", "Runway database": "Base de pistes", "Download / refresh": "Télécharger / actualiser",
  "Help": "Aide", "Show the welcome tour again": "Revoir la visite d'accueil", "Language": "Langue",
  "Later": "Plus tard", "Share landing": "Partager l'atterrissage", "Share departure": "Partager le décollage", "Paste it into Discord, Reddit or anywhere else.": "Collez-le sur Discord, Reddit ou ailleurs.",
  "Copy image": "Copier l'image", "Save PNG": "Enregistrer le PNG", "Copy text": "Copier le texte", "Image copied — paste it with Ctrl+V.": "Image copiée — collez-la avec Ctrl+V.",
  "Text copied.": "Texte copié.", "Couldn't copy the image here — use Save PNG instead.": "Impossible de copier l'image ici — utilisez « Enregistrer le PNG ».",
  "Replay": "Rejouer", "Side view": "Vue de côté", "From above": "Vue de dessus", "(lateral scale exaggerated)": "(échelle latérale exagérée)",
  "Final 30 s": "30 dernières s", "To touchdown": "Avant toucher", "Since liftoff": "Depuis l'envol", "Height": "Hauteur",
  "Skip": "Passer", "Back": "Retour", "Next": "Suivant", "Let's fly": "C'est parti",
  "Milestones": "Étapes", "Landing skill": "Technique d'atterrissage", "Streaks": "Séries", "Explorer": "Explorateur", "Just for fun": "Pour le fun",
  "Butter": "Beurre", "Smooth": "Doux", "Acceptable": "Acceptable", "Firm": "Ferme", "Hard": "Dur", "Inspection required": "Inspection requise", "Fuel at landing": "Carburant à l'atterrissage", "below final reserve": "sous la réserve finale", "below divert fuel": "sous le carburant de dégagement", "Hard landing": "Atterrissage dur", 
  "Departure": "Décollage", "Stable": "Stable", "Not flown (approach started below this height)": "Non volé (approche commencée sous cette hauteur)",
  "sim touchdown value": "valeur de toucher du simulateur", "vertical speed": "vitesse verticale", "Personal best": "Record personnel",
  "Create an image of this landing to share": "Créer une image de cet atterrissage à partager", "Replay the approach or takeoff": "Rejouer l'approche ou le décollage",
  "Settings, SimBrief and updates": "Réglages, SimBrief et mises à jour", "Open a small always-on-top window with live data and your last landing": "Ouvrir une petite fenêtre au premier plan avec les données en direct et votre dernier atterrissage",
  "Source of the landing rate": "Source du taux d'atterrissage", "Delete": "Supprimer",
  "No flights yet — a flight is logged from block-off to block-on (or from the air if you spawn on approach).": "Aucun vol — un vol est enregistré du départ du parking à l'arrivée au parking (ou depuis l'air si vous démarrez en approche).",
  "No departures yet — they're logged automatically when you take off.": "Aucun décollage — ils sont enregistrés automatiquement au décollage.",
  "TOUCHDOWN": "TOUCHER", "LIFTOFF": "ENVOL", "LANDING REPORT": "RAPPORT D'ATTERRISSAGE", "DEPARTURE REPORT": "RAPPORT DE DÉCOLLAGE",
  "G-FORCE": "FACTEUR G", "WIND": "VENT", "FROM THRESHOLD": "DEPUIS LE SEUIL", "CENTERLINE": "AXE", "BOUNCES": "REBONDS",
  "PITCH": "ASSIETTE", "CROSSWIND": "VENT DE TRAVERS", "PITCH AT LIFTOFF": "ASSIETTE À L'ENVOL", "MAX C/L DEV": "ÉCART D'AXE MAX",
  "TO 1000 FT": "JUSQU'À 1000 FT", "GEAR UP": "TRAIN RENTRÉ", "Runway not identified": "Piste non identifiée",
},
es: {
  "Home": "Inicio", "⌂ Home": "⌂ Inicio", "🏆 Badges": "🏆 Insignias", "📈 Stats": "📈 Estadísticas", "⚙ Settings": "⚙ Ajustes",
  "Settings": "Ajustes", "Close": "Cerrar", "Share": "Compartir", "▶ Replay": "▶ Repetición",
  "Connecting…": "Conectando…", "Disconnected — retrying": "Desconectado — reintentando", "On ground": "En tierra", "Airborne": "En vuelo",
  "Landing": "Aterrizaje", "Demo mode (synthetic flights)": "Modo demo (vuelos simulados)", "Connected to MSFS": "Conectado a MSFS",
  "Waiting for simulator": "Esperando al simulador", "Simulator disconnected": "Simulador desconectado", "Wind": "Viento",
  "Latest landing": "Último aterrizaje", "No landings yet.": "Aún no hay aterrizajes.",
  "Fly an approach and touch down — the analysis appears here.": "Haz una aproximación y aterriza — el análisis aparece aquí.",
  "Vertical profile": "Perfil vertical", "Height above touchdown": "Altura sobre el punto de toma", "3° glidepath": "Senda de planeo de 3°",
  "Sink rate — last 20 s": "Régimen de descenso — últimos 20 s", "Speed & G — last 20 s": "Velocidad y G — últimos 20 s",
  "Runway — touchdown & rollout": "Pista — toma y carrera", "Logbook": "Libro de vuelo", "Export CSV": "Exportar CSV",
  "Flights": "Vuelos", "Landings": "Aterrizajes", "Departures": "Despegues", "Date": "Fecha", "Flight": "Vuelo", "Aircraft": "Avión",
  "Airport": "Aeropuerto", "Rwy": "Pista", "Score": "Puntos", "Type": "Tipo", "From": "Desde", "To": "Hasta", "Block": "Calzos", "Air": "Vuelo",
  "Distance": "Distancia", "Fuel": "Combustible", "Grade": "Nota", "Rotation": "Rotación", "C/L max": "Eje máx.",
  "full stop": "completo", "touch & go": "toque y despegue", "Your logbook is empty.": "Tu libro de vuelo está vacío.",
  "Average rate": "Régimen medio", "Softest": "Más suave", "Average score": "Puntuación media", "Best score": "Mejor puntuación",
  "Block hours": "Horas calzo a calzo", "Air hours": "Horas de vuelo", "Distance flown": "Distancia volada", "Airports": "Aeropuertos",
  "Average grade score": "Nota media", "Avg rotation rate": "Ritmo de rotación medio", "Avg max centerline dev": "Desv. máx. del eje media",
  "Avg gear-up time": "Tiempo medio de subida del tren",
  "Peak G": "G máx.", "Bounces": "Rebotes", "Pitch": "Cabeceo", "Bank": "Alabeo", "Drift (crab)": "Deriva (cangrejeo)",
  "Headwind": "Viento de cara", "Tailwind": "Viento de cola", "Crosswind": "Viento cruzado",
  "Touchdown from threshold": "Toma desde el umbral", "Centerline": "Eje", "Threshold height": "Altura sobre el umbral",
  "Rollout to 40 kt": "Carrera hasta 40 kt", "Runway remaining": "Pista restante", "Max decel": "Deceleración máx.", "Rollout": "Carrera",
  "Flare": "Enderezada", "Approach sink": "Descenso en aproximación", "Flare height": "Altura de enderezada", "Sink reduced": "Descenso reducido",
  "50 ft → touchdown": "50 ft → toma", "Float distance": "Distancia flotando", "Flare duration": "Duración de la enderezada",
  "Stabilised approach": "Aproximación estabilizada", "Score breakdown": "Desglose de puntos", "Landing rate": "Régimen de toma",
  "G-force": "Fuerza G", "Alignment": "Alineación", "Touchdown zone": "Zona de toma", "Stability": "Estabilidad",
  "Rotation rate": "Ritmo de rotación", "Liftoff attitude": "Actitud al despegar", "Initial climb": "Ascenso inicial", "Gear retraction": "Subida del tren",
  "Coaching": "Consejos", "Weather at touchdown": "Tiempo en la toma", "Personal best!": "¡Récord personal!",
  "Badges earned": "Insignias obtenidas", "Nothing to improve on this one — well flown.": "Nada que mejorar — bien volado.",
  "Vr (rotate)": "Vr (rotación)", "Liftoff speed": "Velocidad de despegue", "Rotate → liftoff": "Rotación → despegue",
  "Pitch at liftoff": "Cabeceo al despegar", "Max pitch (10 s)": "Cabeceo máx. (10 s)", "Bank at liftoff": "Alabeo al despegar",
  "Ground roll": "Carrera de despegue", "Roll time": "Tiempo de carrera", "Avg acceleration": "Aceleración media", "Roll started": "Inicio de carrera",
  "Runway left at liftoff": "Pista restante al despegar", "Max centerline dev": "Desv. máx. del eje",
  "Speed at 35 ft": "Velocidad a 35 ft", "Time to 1000 ft": "Tiempo hasta 1000 ft", "Avg climb": "Ascenso medio", "Max bank < 1000 ft": "Alabeo máx. < 1000 ft",
  "Lowest V/S after 35 ft": "V/S mínima tras 35 ft", "Gear up": "Tren arriba", "fixed gear": "tren fijo", "not retracted": "no subido",
  "Climb profile — height above liftoff": "Perfil de ascenso — altura sobre el despegue", "Pitch — rotation": "Cabeceo — rotación",
  "Speed — takeoff roll": "Velocidad — carrera de despegue", "Runway — takeoff roll": "Pista — carrera de despegue", "Lateral scale exaggerated.": "Escala lateral exagerada.",
  "Lateral scale exaggerated. Green: touchdown zone; bars: 1000 ft aiming point.": "Escala lateral exagerada. Verde: zona de toma; barras: punto de visada de 1000 ft.",
  "Block time": "Tiempo calzo a calzo", "Air time": "Tiempo de vuelo", "Taxi out / in": "Rodaje salida / llegada", "Great circle": "Ortodrómica",
  "Cruise altitude": "Altitud de crucero", "Max ground speed": "Velocidad suelo máx.", "Fuel used (block)": "Combustible usado (calzos)",
  "Fuel remaining": "Combustible restante", "Departure & landing": "Despegue y aterrizaje", "Flight grade = 40% departure + 60% landing.": "Nota del vuelo = 40 % despegue + 60 % aterrizaje.",
  "Altitude profile": "Perfil de altitud", "Ground speed": "Velocidad suelo", "Fuel on board": "Combustible a bordo", "Route": "Ruta",
  "No departure — this flight started in the air": "Sin despegue — este vuelo empezó en el aire", "View →": "Ver →",
  "✓ flown as planned": "✓ volado según el plan", "✗ route differs": "✗ la ruta difiere",
  "Your next flight": "Tu próximo vuelo", "Last flight plan — already flown": "Último plan de vuelo — ya volado",
  "Departure runway": "Pista de salida", "Arrival runway": "Pista de llegada", "Alternate": "Alternativo", "Enroute": "En ruta",
  "Cruise": "Crucero", "Planned landing weight": "Peso de aterrizaje previsto", "Import my next flight from SimBrief": "Importar mi próximo vuelo de SimBrief",
  "Re-import from SimBrief": "Volver a importar de SimBrief", "Generate your next OFP on SimBrief, then import it here.": "Genera tu próximo OFP en SimBrief y luego impórtalo aquí.",
  "Load up in MSFS and fly — your landing is analysed automatically and checked against this plan.": "Arranca MSFS y vuela — tu aterrizaje se analiza automáticamente y se compara con este plan.",
  "Plan with SimBrief, fly in MSFS": "Planifica con SimBrief, vuela en MSFS",
  "Import your SimBrief flight plan to tag each landing with the flight and check you landed where and on the runway you planned.": "Importa tu plan de vuelo de SimBrief para asociar cada aterrizaje al vuelo y comprobar destino y pista previstos.",
  "Import": "Importar", "Or just fly — Flare analyses every landing either way.": "O simplemente vuela — Flare analiza cada aterrizaje igualmente.",
  "Ready check": "Comprobación", "Badges": "Insignias", "View all": "Ver todas", "Your stats": "Tus estadísticas",
  "Previous landings": "Aterrizajes anteriores", "Last landing": "Último aterrizaje", "Last departure": "Último despegue", "Last flight": "Último vuelo",
  "View analysis": "Ver análisis", "View flight": "Ver vuelo", "Next up:": "Siguiente:",
  "Land or take off to earn your first badge.": "Aterriza o despega para ganar tu primera insignia.",
  "Avg fpm": "fpm medio", "Softest fpm": "fpm más suave", "Avg score": "Puntos medios", "Avg rotation": "Rotación media", "Avg C/L dev": "Desv. eje media",
  "SimBrief plan imported": "Plan de SimBrief importado", "No SimBrief plan (optional)": "Sin plan de SimBrief (opcional)",
  "In-sim panel installed": "Panel en el simulador instalado", "In-sim panel not installed": "Panel en el simulador no instalado", "Install": "Instalar",
  "Runway database not loaded": "Base de pistas no cargada", "Waiting for MSFS…": "Esperando a MSFS…",
  "Personal bests and how you're trending week by week.": "Tus récords y tu evolución semana a semana.",
  "Softest landing": "Aterrizaje más suave", "Best landing": "Mejor aterrizaje", "Best departure": "Mejor despegue", "Longest flight": "Vuelo más largo",
  "Average score per week": "Puntuación media por semana", "Average landing rate per week (fpm)": "Régimen de toma medio por semana (fpm)",
  "Landings per week": "Aterrizajes por semana", "By aircraft": "Por avión", "By airport": "Por aeropuerto", "Average": "Media",
  "Nothing yet.": "Nada todavía.", "No landings yet": "Aún no hay aterrizajes", "Fly a few more to see trends": "Vuela algunas veces más para ver tendencias",
  "SimBrief username or pilot ID": "Usuario o ID de piloto de SimBrief", "Import latest flight": "Importar último vuelo",
  "Flare tags each landing with your planned flight and checks destination & runway.": "Flare asocia cada aterrizaje a tu vuelo previsto y comprueba destino y pista.",
  "Clear flight": "Quitar vuelo", "Aircraft class": "Categoría de avión", "Detect automatically": "Detectar automáticamente",
  "Light aircraft (GA)": "Avioneta (GA)", "Business jet": "Reactor ejecutivo", "Narrow-body airliner": "Avión de pasillo único",
  "Wide-body airliner": "Avión de fuselaje ancho", "Light aircraft": "Avioneta",
  "Scores and coaching use targets for the class of aircraft (landing rate, flare height, rotation rate, tail-strike pitch). Flare detects it from the aircraft and your SimBrief plan; override it here if it guesses wrong.": "La puntuación y los consejos usan objetivos según la categoría del avión (régimen de toma, altura de enderezada, ritmo de rotación, cabeceo de golpe de cola). Flare la detecta por el avión y tu plan de SimBrief; cámbiala aquí si se equivoca.",
  "In-sim panel": "Panel en el simulador", "Adds a Flare button to the MSFS toolbar, showing live data and your last landing inside the sim (works in VR). Restart MSFS after installing.": "Añade un botón de Flare a la barra de herramientas de MSFS con datos en directo y tu último aterrizaje (funciona en RV). Reinicia MSFS tras instalarlo.",
  "No MSFS installation found on this PC.": "No se encontró MSFS en este PC.", "Not installed": "No instalado", "Installed ✓": "Instalado ✓",
  "Reinstall": "Reinstalar", "Update": "Actualizar", "Remove": "Quitar", "Updates": "Actualizaciones", "Check now": "Comprobar",
  "Restart to update": "Reiniciar para actualizar", "Download & restart": "Descargar y reiniciar",
  "Download updates automatically (installed when you restart Flare — never mid-flight)": "Descargar actualizaciones automáticamente (se instalan al reiniciar Flare — nunca en pleno vuelo)",
  "Checking for updates…": "Buscando actualizaciones…", "Backup & restore": "Copia de seguridad", "Save backup": "Guardar copia",
  "Open folder": "Abrir carpeta", "Restore from backup…": "Restaurar copia…", "Restart now": "Reiniciar ahora",
  "Backs up your whole logbook (flights, landings, departures, badges) and settings to Documents\\Flare Backups.": "Guarda todo tu libro de vuelo (vuelos, aterrizajes, despegues, insignias) y ajustes en Documentos\\Flare Backups.",
  "Saving backup…": "Guardando copia…", "Runway database": "Base de pistas", "Download / refresh": "Descargar / actualizar",
  "Help": "Ayuda", "Show the welcome tour again": "Ver de nuevo la bienvenida", "Language": "Idioma",
  "Later": "Más tarde", "Share landing": "Compartir aterrizaje", "Share departure": "Compartir despegue", "Paste it into Discord, Reddit or anywhere else.": "Pégalo en Discord, Reddit o donde quieras.",
  "Copy image": "Copiar imagen", "Save PNG": "Guardar PNG", "Copy text": "Copiar texto", "Image copied — paste it with Ctrl+V.": "Imagen copiada — pégala con Ctrl+V.",
  "Text copied.": "Texto copiado.", "Couldn't copy the image here — use Save PNG instead.": "No se pudo copiar la imagen — usa «Guardar PNG».",
  "Replay": "Repetición", "Side view": "Vista lateral", "From above": "Vista superior", "(lateral scale exaggerated)": "(escala lateral exagerada)",
  "Final 30 s": "Últimos 30 s", "To touchdown": "Hasta la toma", "Since liftoff": "Desde el despegue", "Height": "Altura",
  "Skip": "Saltar", "Back": "Atrás", "Next": "Siguiente", "Let's fly": "¡A volar!",
  "Milestones": "Hitos", "Landing skill": "Técnica de aterrizaje", "Streaks": "Rachas", "Explorer": "Explorador", "Just for fun": "Por diversión",
  "Butter": "Mantequilla", "Smooth": "Suave", "Acceptable": "Aceptable", "Firm": "Firme", "Hard": "Duro", "Inspection required": "Requiere inspección", "Fuel at landing": "Combustible al aterrizar", "below final reserve": "por debajo de la reserva final", "below divert fuel": "por debajo del combustible para desviarse", "Hard landing": "Aterrizaje duro", 
  "Departure": "Despegue", "Stable": "Estable", "Not flown (approach started below this height)": "No volado (aproximación iniciada por debajo de esta altura)",
  "sim touchdown value": "valor de toma del simulador", "vertical speed": "velocidad vertical", "Personal best": "Récord personal",
  "Create an image of this landing to share": "Crear una imagen de este aterrizaje para compartir", "Replay the approach or takeoff": "Repetir la aproximación o el despegue",
  "Settings, SimBrief and updates": "Ajustes, SimBrief y actualizaciones", "Open a small always-on-top window with live data and your last landing": "Abrir una pequeña ventana siempre visible con datos en directo y tu último aterrizaje",
  "Source of the landing rate": "Origen del régimen de toma", "Delete": "Borrar",
  "No flights yet — a flight is logged from block-off to block-on (or from the air if you spawn on approach).": "Aún no hay vuelos — un vuelo se registra de calzos fuera a calzos dentro (o desde el aire si empiezas en aproximación).",
  "No departures yet — they're logged automatically when you take off.": "Aún no hay despegues — se registran automáticamente al despegar.",
  "TOUCHDOWN": "TOMA", "LIFTOFF": "DESPEGUE", "LANDING REPORT": "INFORME DE ATERRIZAJE", "DEPARTURE REPORT": "INFORME DE DESPEGUE",
  "G-FORCE": "FUERZA G", "WIND": "VIENTO", "FROM THRESHOLD": "DESDE EL UMBRAL", "CENTERLINE": "EJE", "BOUNCES": "REBOTES",
  "PITCH": "CABECEO", "CROSSWIND": "VIENTO CRUZADO", "PITCH AT LIFTOFF": "CABECEO AL DESPEGAR", "MAX C/L DEV": "DESV. MÁX. EJE",
  "TO 1000 FT": "HASTA 1000 FT", "GEAR UP": "TREN ARRIBA", "Runway not identified": "Pista no identificada",
},
};

/* Badge names and descriptions */
const I18N_BADGES = {
  de: {
    first_landing: ["Räder unten", "Erste Landung aufzeichnen"], landings_10: ["Stammgast", "10 Landungen aufzeichnen"],
    landings_50: ["Vielflieger", "50 Landungen aufzeichnen"], landings_100: ["Centurion", "100 Landungen aufzeichnen"],
    landings_250: ["Veteran", "250 Landungen aufzeichnen"], first_departure: ["Räder hoch", "Ersten Abflug aufzeichnen"],
    departures_25: ["Abflug-Profi", "25 Abflüge aufzeichnen"], smooth: ["Sanfte Hand", "Mit 200 fpm oder weicher landen"],
    butter: ["Butterweich", "Mit 100 fpm oder weicher landen"], greaser: ["Federleicht", "Mit 60 fpm oder weicher ohne Hüpfer landen"],
    perfect_landing: ["Perfekte Landung", "95 oder mehr Punkte bei einer Landung"], on_the_line: ["Auf der Linie", "Innerhalb von 3 ft der Mittellinie aufsetzen"],
    bullseye: ["Volltreffer", "900–1.300 ft nach der Schwelle und innerhalb 5 ft der Mittellinie aufsetzen"],
    by_the_book: ["Nach Lehrbuch", "Stabil auf 1.000 und 500 ft und 85+ Punkte"], no_float: ["Kein Schweben", "Innerhalb 6 s nach 50 ft aufsetzen und 80+ Punkte"],
    crosswind_15: ["Seitenwind-Profi", "Mit 15+ kt Seitenwind landen und 80+ Punkte"], crosswind_25: ["Seitenwind-Meister", "Mit 25+ kt Seitenwind, ohne Hüpfer, 300 fpm oder weicher landen"],
    gust_buster: ["Böenbezwinger", "In Böen von 10+ kt über dem Mittelwind landen und 80+ Punkte"], tailwind: ["Rückenwind-Bändiger", "Mit 10+ kt Rückenwind landen und 75+ Punkte"],
    butter_streak_3: ["Butter-Serie", "3 Landungen in Folge mit 150 fpm oder weicher"], butter_streak_5: ["Butter-Maschine", "5 Landungen in Folge mit 150 fpm oder weicher"],
    straight_a: ["Einserschüler", "5 Landungen in Folge mit A oder besser"], clean_10: ["Weiße Weste", "10 Landungen in Folge ohne Hüpfer"],
    improver: ["Auf dem Weg nach oben", "Schnitt der letzten 10 Landungen 10+ Punkte über den 10 davor"],
    textbook_rotation: ["Lehrbuch-Rotation", "Mit 2–3°/s rotieren und höchstens 10° Neigung beim Abheben"],
    on_rails: ["Wie auf Schienen", "Den ganzen Startlauf innerhalb 5 ft der Mittellinie bleiben"], perfect_departure: ["Makelloser Start", "95 oder mehr Punkte bei einem Abflug"],
    positive_rate: ["Positive Rate, Gear Up", "Fahrwerk innerhalb 5 s nach dem Abheben einfahren"], short_cut: ["Abkürzung", "Intersection-Start durchführen"],
    airports_10: ["Weltenbummler", "Auf 10 verschiedenen Flughäfen landen"], airports_25: ["Welttournee", "Auf 25 verschiedenen Flughäfen landen"],
    types_5: ["Mehrfach-Rating", "5 verschiedene Flugzeuge landen"], as_filed: ["Wie aufgegeben", "Am SimBrief-Ziel auf der geplanten Piste landen"],
    gate_to_gate: ["Gate zu Gate", "Start und Landung auf demselben SimBrief-Flug, am Ziel"], perfect_flight: ["Perfekter Flug", "90+ Punkte bei Start und Landung eines Flugs"],
    diversion: ["Ausweichlandung", "Auf dem geplanten Ausweichflughafen landen"], kangaroo: ["Känguru", "Zweimal oder öfter bei einer Landung hüpfen"],
    inspection: ["Inspektion nötig", "Härter als 600 fpm landen"], tail_scraper: ["Heckkratzer", "Mehr als 12° Neigung beim Abheben"],
  },
  fr: {
    first_landing: ["Roues au sol", "Enregistrer votre premier atterrissage"], landings_10: ["Habitué", "Enregistrer 10 atterrissages"],
    landings_50: ["Grand voyageur", "Enregistrer 50 atterrissages"], landings_100: ["Centurion", "Enregistrer 100 atterrissages"],
    landings_250: ["Vétéran", "Enregistrer 250 atterrissages"], first_departure: ["Roues rentrées", "Enregistrer votre premier décollage"],
    departures_25: ["Habitué du décollage", "Enregistrer 25 décollages"], smooth: ["Tout en douceur", "Atterrir à 200 fpm ou moins"],
    butter: ["Beurre", "Atterrir à 100 fpm ou moins"], greaser: ["Plume", "Atterrir à 60 fpm ou moins sans rebond"],
    perfect_landing: ["Atterrissage parfait", "95 points ou plus à l'atterrissage"], on_the_line: ["Sur l'axe", "Toucher à moins de 3 ft de l'axe"],
    bullseye: ["Dans le mille", "Toucher entre 900 et 1 300 ft après le seuil et à moins de 5 ft de l'axe"],
    by_the_book: ["Dans les règles", "Stable à 1 000 et 500 ft et 85+ points"], no_float: ["Sans flotter", "Toucher dans les 6 s après 50 ft et 80+ points"],
    crosswind_15: ["Pro du vent de travers", "Atterrir avec 15+ kt de vent de travers et 80+ points"], crosswind_25: ["Maître du vent de travers", "Atterrir avec 25+ kt de vent de travers, sans rebond, à 300 fpm ou moins"],
    gust_buster: ["Dompteur de rafales", "Atterrir avec des rafales de 10+ kt au-dessus du vent moyen et 80+ points"], tailwind: ["Dompteur de vent arrière", "Atterrir avec 10+ kt de vent arrière et 75+ points"],
    butter_streak_3: ["Série beurre", "3 atterrissages d'affilée à 150 fpm ou moins"], butter_streak_5: ["Machine à beurre", "5 atterrissages d'affilée à 150 fpm ou moins"],
    straight_a: ["Premier de la classe", "5 atterrissages d'affilée notés A ou mieux"], clean_10: ["Sans faute", "10 atterrissages d'affilée sans rebond"],
    improver: ["En progrès", "Moyenne des 10 derniers atterrissages 10+ points au-dessus des 10 précédents"],
    textbook_rotation: ["Rotation exemplaire", "Rotation à 2–3°/s et 10° d'assiette max à l'envol"],
    on_rails: ["Sur des rails", "Rester à moins de 5 ft de l'axe pendant tout le roulage"], perfect_departure: ["Décollage parfait", "95 points ou plus au décollage"],
    positive_rate: ["Positive rate, gear up", "Rentrer le train dans les 5 s après l'envol"], short_cut: ["Raccourci", "Décoller depuis une intersection"],
    airports_10: ["Globe-trotter", "Atterrir sur 10 aéroports différents"], airports_25: ["Tour du monde", "Atterrir sur 25 aéroports différents"],
    types_5: ["Multi-qualifié", "Faire atterrir 5 avions différents"], as_filed: ["Comme déposé", "Atterrir à la destination SimBrief sur la piste prévue"],
    gate_to_gate: ["Porte à porte", "Décoller et atterrir sur le même vol SimBrief, à destination"], perfect_flight: ["Vol parfait", "90+ points au décollage et à l'atterrissage d'un même vol"],
    diversion: ["Déroutement", "Atterrir sur le terrain de dégagement prévu"], kangaroo: ["Kangourou", "Rebondir deux fois ou plus lors d'un atterrissage"],
    inspection: ["Inspection requise", "Atterrir à plus de 600 fpm"], tail_scraper: ["Racle-queue", "Plus de 12° d'assiette à l'envol"],
  },
  es: {
    first_landing: ["Ruedas abajo", "Registra tu primer aterrizaje"], landings_10: ["Habitual", "Registra 10 aterrizajes"],
    landings_50: ["Viajero frecuente", "Registra 50 aterrizajes"], landings_100: ["Centurión", "Registra 100 aterrizajes"],
    landings_250: ["Veterano", "Registra 250 aterrizajes"], first_departure: ["Ruedas arriba", "Registra tu primer despegue"],
    departures_25: ["Despegue habitual", "Registra 25 despegues"], smooth: ["Mano suave", "Aterriza a 200 fpm o menos"],
    butter: ["Mantequilla", "Aterriza a 100 fpm o menos"], greaser: ["Pluma", "Aterriza a 60 fpm o menos sin rebote"],
    perfect_landing: ["Aterrizaje perfecto", "95 puntos o más en un aterrizaje"], on_the_line: ["Sobre el eje", "Toma a menos de 3 ft del eje"],
    bullseye: ["Diana", "Toma entre 900 y 1.300 ft tras el umbral y a menos de 5 ft del eje"],
    by_the_book: ["De manual", "Estable a 1.000 y 500 ft y 85+ puntos"], no_float: ["Sin flotar", "Toma en menos de 6 s tras 50 ft y 80+ puntos"],
    crosswind_15: ["Experto en viento cruzado", "Aterriza con 15+ kt de viento cruzado y 80+ puntos"], crosswind_25: ["Maestro del viento cruzado", "Aterriza con 25+ kt de viento cruzado, sin rebote, a 300 fpm o menos"],
    gust_buster: ["Domador de ráfagas", "Aterriza con ráfagas de 10+ kt sobre el viento medio y 80+ puntos"], tailwind: ["Domador del viento de cola", "Aterriza con 10+ kt de viento de cola y 75+ puntos"],
    butter_streak_3: ["Racha de mantequilla", "3 aterrizajes seguidos a 150 fpm o menos"], butter_streak_5: ["Máquina de mantequilla", "5 aterrizajes seguidos a 150 fpm o menos"],
    straight_a: ["Sobresaliente", "5 aterrizajes seguidos con A o mejor"], clean_10: ["Expediente limpio", "10 aterrizajes seguidos sin rebote"],
    improver: ["Mejorando", "Media de los últimos 10 aterrizajes 10+ puntos por encima de los 10 anteriores"],
    textbook_rotation: ["Rotación de manual", "Rota a 2–3°/s con 10° de cabeceo máx. al despegar"],
    on_rails: ["Sobre raíles", "Mantente a menos de 5 ft del eje en toda la carrera"], perfect_departure: ["Despegue impecable", "95 puntos o más en un despegue"],
    positive_rate: ["Positive rate, gear up", "Sube el tren en los 5 s tras el despegue"], short_cut: ["Atajo", "Despega desde una intersección"],
    airports_10: ["Trotamundos", "Aterriza en 10 aeropuertos distintos"], airports_25: ["Vuelta al mundo", "Aterriza en 25 aeropuertos distintos"],
    types_5: ["Habilitación múltiple", "Aterriza 5 aviones distintos"], as_filed: ["Según lo presentado", "Aterriza en el destino de SimBrief en la pista prevista"],
    gate_to_gate: ["Puerta a puerta", "Despega y aterriza en el mismo vuelo de SimBrief, en su destino"], perfect_flight: ["Vuelo perfecto", "90+ puntos en despegue y aterrizaje de un vuelo"],
    diversion: ["Desvío", "Aterriza en tu alternativo previsto"], kangaroo: ["Canguro", "Rebota dos o más veces en un aterrizaje"],
    inspection: ["Requiere inspección", "Aterriza a más de 600 fpm"], tail_scraper: ["Rascacolas", "Más de 12° de cabeceo al despegar"],
  },
};

/* Coaching tip templates; {name} placeholders come from the tip's parameters. */
const I18N_TIPS = {
  de: {
    firm: "Feste Landung mit {vs} fpm. Für ein(e) {kind} sind {lo}–{hi} fpm ideal: halte bis 50 ft eine gleichmäßige Sinkrate und fange dann bei {f1}–{f2} ft weich ab.",
    little_firm: "Etwas fest mit {vs} fpm; {lo}–{hi} fpm sind ideal für ein(e) {kind}. Führe das Abfangen ab {f1}–{f2} ft sanft weiter, bis das Hauptfahrwerk aufsetzt.",
    ideal: "{vs} fpm liegt genau im Idealbereich für ein(e) {kind}.",
    float: "Sehr weich, aber du bist ab 50 ft {ft} ft geschwebt. Ein fester Aufsetzer in der Zone ist besser als ein langer Butter-Aufsetzer: nimm bei {f1} ft den Schub raus und lass ihn aufsetzen.",
    early_flare: "Du hast bei {h} ft abgefangen; {f1}–{f2} ft sind für diese Klasse üblich. Zu frühes Abfangen lässt das Flugzeug schweben.",
    late_flare: "Das Abfangen begann spät ({h} ft), so blieb keine Zeit, die Sinkrate abzubauen. Beginne bei {f1}–{f2} ft.",
    weak_flare: "Das Abfangen hat deine Sinkrate nur um {pct} % reduziert. Nimm die Nase beim Annähern an die Piste etwas mehr hoch, etwa 2–3°.",
    bounce: "{n} Hüpfer. Halte nach einem Hüpfer die Landelage (nicht nachdrücken) und lass ihn aufsetzen; prüfe, ob die Spoiler/Bremsklappen scharf sind.",
    crab: "Du hast mit {deg}° Vorhaltewinkel aufgesetzt. Richte bei Seitenwind kurz vor dem Aufsetzen die Nase mit dem Seitenruder auf die Piste aus, mit etwas Querruder in den Wind.",
    bank_td: "{deg}° Querneigung beim Aufsetzen riskieren eine Flügel- oder Triebwerksberührung; halte die Flächen beim Abfangen waagerecht.",
    pitch_td: "{pitch}° Längsneigung beim Aufsetzen sind nahe am Heckaufsetz-Winkel dieses Typs (etwa {lim}°).",
    before_thr: "Du hast {ft} ft vor der Pistenschwelle aufgesetzt.",
    short: "Das Aufsetzen war kurz ({ft} ft nach der Schwelle). Ziele auf die Zone von {lo}–{hi} ft.",
    long: "Das Aufsetzen war lang ({ft} ft nach der Schwelle). Ziele auf {lo}–{hi} ft; überfliege die Schwelle in etwa 50 ft und halte nicht zu lange ab.",
    good_point: "Toller Aufsetzpunkt und nur {cl} ft neben der Mittellinie.",
    off_cl: "Du warst {cl} ft neben der Mittellinie. Korrigiere seitliche Ablage bis 200 ft und halte kleine Seitenruderkorrekturen bis ins Abfangen bei.",
    high_thr: "Du hast die Schwelle in {tch} ft überflogen (normal sind etwa 50 ft), das führt zu einer langen Landung.",
    unstable: "Instabil auf {gate} ft: {why}. Sei bis 1.000 ft konfiguriert, auf Fahrt und auf dem Pfad, und starte durch, wenn du bei 500 ft nicht stabil bist.",
    gust: "Böig: Wind {w} kt mit Böen bis {g} kt. Addiere den halben Böenzuschlag (etwa {add} kt) zur Anfluggeschwindigkeit und korrigiere klein und zügig.",
    tailwind_ldg: "Du bist mit {kt} kt Rückenwind gelandet, das erhöht Fahrt und Schweben; die Gegenrichtung wäre wohl besser gewesen.",
    overweight_ldg: "Übergewichtslandung: über dem maximalen Landegewicht deines SimBrief-Plans.",
    overweight_type: "Übergewichtslandung: etwa {over_kg} kg ({over_lb} lb) über dem typischen maximalen Landegewicht der {type} ({kg} kg, {lb} lb). Verbrenne vor der Landung Treibstoff oder lande sehr sanft.",
    hard_ldg: "Harte Landung: {vs} fpm liegen über den {lim} fpm (10 ft/s), für die das Flugzeug gebaut ist. Ein echtes müsste vor dem nächsten Flug auf eine harte Landung untersucht werden.",
    hard_overweight: "Harte Landung: {vs} fpm mit Übergewicht liegen über den {lim} fpm (6 ft/s), für die das Flugzeug über seinem maximalen Landegewicht gebaut ist. Ein echtes müsste vor dem nächsten Flug auf eine harte Landung untersucht werden.",
    below_reserve: "Du bist mit {fuel} {u} Treibstoff gelandet, weniger als deine Endreserve von {res} {u}. Eine echte Crew hätte vorher MAYDAY FUEL erklärt.",
    below_divert: "Du bist mit {fuel} {u} Treibstoff gelandet, weniger als die {need} {u}, die du bräuchtest, um deinen Ausweichflughafen mit voller Endreserve zu erreichen. Wenn du auf einen Flughafen festgelegt bist und wenig Spielraum hast, melde ATC „minimum fuel“.",
    rot_fast: "Die Rotation war mit {rate}°/s schnell; ziele auf {lo}–{hi}°/s mit gleichmäßigem Zug, damit das Heck frei bleibt.",
    rot_slow: "Die Rotation war mit {rate}°/s langsam und kostet Piste; ziele auf {lo}–{hi}°/s.",
    rot_good: "Lehrbuch-Rotationsrate ({rate}°/s).",
    pitch_lo: "{pitch}° Neigung beim Abheben sind nahe am Heckaufsetz-Winkel dieses Typs (etwa {lim}°). Rotiere sanfter.",
    drift_roll: "Du bist beim Startlauf bis zu {ft} ft von der Mittellinie abgekommen; kleine, frühe Seitenruderausschläge halten dich gerade, besonders bei Seitenwind.",
    straight_roll: "Sehr gerader Startlauf (innerhalb {ft} ft der Mittellinie).",
    short_rwy: "Beim Abheben waren nur noch {ft} ft Piste übrig. Prüfe die Startleistung (Klappen, Schub, Gewicht).",
    gear_late: "Das Fahrwerk kam {s} s nach dem Abheben hoch; fahre es bei positiver Steigrate ein, um den Widerstand zu senken.",
    bank_low: "{deg}° Querneigung unter 1.000 ft; fliege bodennah sanfte Kurven (max. 15°).",
    sink_lo: "Das Flugzeug ist nach dem Abheben abgesackt. Halte die Steigfluglage und fahre die Klappen nicht zu früh ein.",
    tailwind_to: "Du bist mit {kt} kt Rückenwind gestartet, das verlängert den Startlauf; die Gegenrichtung wäre wohl besser gewesen.",
    overweight_to: "Das Startgewicht lag über dem Maximum deines SimBrief-Plans.",
  },
  fr: {
    firm: "Toucher ferme à {vs} fpm. Pour un {kind}, visez {lo}–{hi} fpm : gardez un taux de descente régulier jusqu'à 50 ft, puis arrondissez en douceur à {f1}–{f2} ft.",
    little_firm: "Un peu ferme à {vs} fpm ; {lo}–{hi} fpm est idéal pour un {kind}. Poursuivez l'arrondi en douceur depuis {f1}–{f2} ft jusqu'au contact du train principal.",
    ideal: "{vs} fpm, c'est pile dans la plage idéale pour un {kind}.",
    float: "Très doux, mais vous avez flotté sur {ft} ft depuis 50 ft. Mieux vaut un toucher franc dans la zone qu'un long « beurre » : réduisez la poussée à {f1} ft et laissez-le se poser.",
    early_flare: "Vous avez commencé l'arrondi à {h} ft ; {f1}–{f2} ft est typique pour cette catégorie. Un arrondi trop tôt fait flotter l'avion.",
    late_flare: "L'arrondi a commencé tard ({h} ft), sans le temps de casser la descente. Commencez-le à {f1}–{f2} ft.",
    weak_flare: "L'arrondi n'a réduit votre taux de chute que de {pct} %. Cabrez un peu plus, environ 2–3°, en approchant de la piste.",
    bounce: "{n} rebond(s). Après un rebond, gardez l'assiette d'atterrissage (ne poussez pas) et laissez l'avion se poser ; vérifiez que les spoilers sont armés.",
    crab: "Vous avez touché avec {deg}° de crabe. Par vent de travers, alignez le nez sur la piste au palonnier juste avant le toucher, avec un peu d'aileron dans le vent.",
    bank_td: "{deg}° d'inclinaison au toucher risquent un contact de saumon ou de moteur ; gardez les ailes à plat pendant l'arrondi.",
    pitch_td: "{pitch}° d'assiette au toucher, c'est proche de l'assiette de tail-strike de ce type (environ {lim}°).",
    before_thr: "Vous avez touché {ft} ft avant le seuil de piste.",
    short: "Toucher court ({ft} ft après le seuil). Visez la zone de {lo}–{hi} ft.",
    long: "Toucher long ({ft} ft après le seuil). Visez {lo}–{hi} ft ; passez le seuil vers 50 ft et ne retenez pas trop longtemps.",
    good_point: "Excellent point de toucher, à seulement {cl} ft de l'axe.",
    off_cl: "Vous étiez à {cl} ft de l'axe. Corrigez la dérive latérale avant 200 ft et gardez de petites corrections au palonnier dans l'arrondi.",
    high_thr: "Vous avez passé le seuil à {tch} ft (environ 50 ft est normal), ce qui donne un atterrissage long.",
    unstable: "Instable à {gate} ft : {why}. Soyez configuré, à la bonne vitesse et sur le plan avant 1 000 ft, et remettez les gaz si vous n'êtes pas stable à 500 ft.",
    gust: "Rafales : vent {w} kt avec rafales à {g} kt. Ajoutez la moitié de l'écart de rafale (environ {add} kt) à votre vitesse d'approche et corrigez petit et vite.",
    tailwind_ldg: "Vous avez atterri avec {kt} kt de vent arrière, ce qui ajoute vitesse et flottement ; la piste opposée aurait sans doute été meilleure.",
    overweight_ldg: "Atterrissage en surcharge : au-dessus de la masse maximale à l'atterrissage de votre plan SimBrief.",
    overweight_type: "Atterrissage en surcharge : environ {over_kg} kg ({over_lb} lb) au-dessus de la masse maximale à l'atterrissage typique du {type} ({kg} kg, {lb} lb). Brûlez du carburant avant d'atterrir, ou posez-vous très en douceur.",
    hard_ldg: "Atterrissage dur : {vs} fpm dépasse les {lim} fpm (10 ft/s) pour lesquels l'avion est conçu. Un vrai avion devrait subir une inspection d'atterrissage dur avant son prochain vol.",
    hard_overweight: "Atterrissage dur : {vs} fpm en surcharge dépasse les {lim} fpm (6 ft/s) pour lesquels l'avion est conçu au-dessus de sa masse maximale à l'atterrissage. Un vrai avion devrait subir une inspection d'atterrissage dur avant son prochain vol.",
    below_reserve: "Vous vous êtes posé avec {fuel} {u} de carburant, moins que votre réserve finale de {res} {u}. Un vrai équipage aurait déclaré MAYDAY FUEL avant d'en arriver là.",
    below_divert: "Vous vous êtes posé avec {fuel} {u} de carburant, moins que les {need} {u} nécessaires pour rejoindre votre dégagement en gardant la réserve finale. Quand vous êtes engagé vers un seul aérodrome avec peu de marge, annoncez « minimum fuel » à l'ATC.",
    rot_fast: "Rotation rapide à {rate}°/s ; visez {lo}–{hi}°/s, une traction douce et régulière, pour protéger la queue.",
    rot_slow: "Rotation lente à {rate}°/s, qui consomme de la piste ; visez {lo}–{hi}°/s.",
    rot_good: "Taux de rotation exemplaire ({rate}°/s).",
    pitch_lo: "{pitch}° d'assiette à l'envol, c'est proche de l'assiette de tail-strike de ce type (environ {lim}°). Faites une rotation plus douce.",
    drift_roll: "Vous avez dérivé jusqu'à {ft} ft de l'axe au roulage ; de petites corrections précoces au palonnier gardent la trajectoire, surtout par vent de travers.",
    straight_roll: "Roulage très rectiligne (à moins de {ft} ft de l'axe).",
    short_rwy: "Il ne restait que {ft} ft de piste à l'envol. Vérifiez les performances de décollage (volets, poussée, masse).",
    gear_late: "Le train est rentré {s} s après l'envol ; rentrez-le dès le taux de montée positif pour réduire la traînée.",
    bank_low: "{deg}° d'inclinaison sous 1 000 ft ; gardez des virages doux (15° max) près du sol.",
    sink_lo: "L'avion s'est enfoncé après l'envol. Maintenez l'assiette de montée et ne rentrez pas les volets trop tôt.",
    tailwind_to: "Vous avez décollé avec {kt} kt de vent arrière, ce qui allonge le roulage ; la piste opposée aurait sans doute été meilleure.",
    overweight_to: "La masse au décollage dépassait le maximum de votre plan SimBrief.",
  },
  es: {
    firm: "Toma firme a {vs} fpm. En un {kind} lo ideal son {lo}–{hi} fpm: mantén un descenso constante hasta 50 ft y endereza suavemente a {f1}–{f2} ft.",
    little_firm: "Un poco firme a {vs} fpm; {lo}–{hi} fpm es lo ideal en un {kind}. Continúa la enderezada suave desde {f1}–{f2} ft hasta que toque el tren principal.",
    ideal: "{vs} fpm está justo en el rango ideal para un {kind}.",
    float: "Muy suave, pero flotaste {ft} ft desde los 50 ft. Mejor una toma firme en la zona que una «mantequilla» larga: reduce gases a {f1} ft y deja que se pose.",
    early_flare: "Empezaste la enderezada a {h} ft; lo típico en esta categoría son {f1}–{f2} ft. Enderezar pronto hace flotar el avión.",
    late_flare: "La enderezada empezó tarde ({h} ft) y no dio tiempo a frenar el descenso. Empiézala a {f1}–{f2} ft.",
    weak_flare: "La enderezada solo redujo tu régimen de descenso un {pct} %. Levanta un poco más el morro, unos 2–3°, al acercarte a la pista.",
    bounce: "{n} rebote(s). Tras un rebote, mantén la actitud de aterrizaje (no empujes) y deja que se pose; comprueba que los spoilers estén armados.",
    crab: "Tomaste con {deg}° de cangrejeo. Con viento cruzado, alinea el morro con la pista usando el timón justo antes de la toma, con algo de alerón hacia el viento.",
    bank_td: "{deg}° de alabeo en la toma arriesgan tocar con el ala o un motor; mantén las alas niveladas en la enderezada.",
    pitch_td: "{pitch}° de cabeceo en la toma está cerca del ángulo de golpe de cola de este tipo (unos {lim}°).",
    before_thr: "Tomaste {ft} ft antes del umbral de la pista.",
    short: "La toma fue corta ({ft} ft tras el umbral). Apunta a la zona de {lo}–{hi} ft.",
    long: "La toma fue larga ({ft} ft tras el umbral). Apunta a {lo}–{hi} ft; cruza el umbral a unos 50 ft y no retengas demasiado.",
    good_point: "Gran punto de toma y solo a {cl} ft del eje.",
    off_cl: "Estabas a {cl} ft del eje. Corrige la deriva lateral antes de 200 ft y mantén pequeñas correcciones de timón en la enderezada.",
    high_thr: "Cruzaste el umbral a {tch} ft (lo normal son unos 50 ft), lo que alarga el aterrizaje.",
    unstable: "Inestable a {gate} ft: {why}. Ve configurado, en velocidad y en senda a 1.000 ft, y haz motor y al aire si no estás estable a 500 ft.",
    gust: "Racheado: viento {w} kt con rachas de {g} kt. Suma la mitad del factor de racha (unos {add} kt) a la velocidad de aproximación y corrige poco y rápido.",
    tailwind_ldg: "Aterrizaste con {kt} kt de viento de cola, que añade velocidad y flotación; la pista opuesta quizá habría sido mejor.",
    overweight_ldg: "Aterrizaje con sobrepeso: por encima del peso máximo de aterrizaje de tu plan de SimBrief.",
    overweight_type: "Aterrizaje con sobrepeso: unos {over_kg} kg ({over_lb} lb) por encima del peso máximo de aterrizaje típico del {type} ({kg} kg, {lb} lb). Quema combustible antes de aterrizar o toma muy suave.",
    hard_ldg: "Aterrizaje duro: {vs} fpm supera los {lim} fpm (10 ft/s) para los que está diseñado el avión. Uno real necesitaría una inspección de aterrizaje duro antes de su próximo vuelo.",
    hard_overweight: "Aterrizaje duro: {vs} fpm con sobrepeso supera los {lim} fpm (6 ft/s) para los que está diseñado el avión por encima de su peso máximo de aterrizaje. Uno real necesitaría una inspección de aterrizaje duro antes de su próximo vuelo.",
    below_reserve: "Aterrizaste con {fuel} {u} de combustible, menos que tu reserva final de {res} {u}. Una tripulación real habría declarado MAYDAY FUEL antes de llegar a esto.",
    below_divert: "Aterrizaste con {fuel} {u} de combustible, menos que los {need} {u} que necesitarías para llegar a tu alternativo con la reserva final intacta. Cuando estés comprometido con un solo aeropuerto y con poco margen, avisa a ATC de «minimum fuel».",
    rot_fast: "Rotación rápida a {rate}°/s; apunta a {lo}–{hi}°/s, con un tirón suave y constante, para proteger la cola.",
    rot_slow: "Rotación lenta a {rate}°/s, que consume pista; apunta a {lo}–{hi}°/s.",
    rot_good: "Ritmo de rotación de manual ({rate}°/s).",
    pitch_lo: "{pitch}° de cabeceo al despegar está cerca del ángulo de golpe de cola de este tipo (unos {lim}°). Rota con más suavidad.",
    drift_roll: "Te desviaste hasta {ft} ft del eje en la carrera; pequeñas correcciones tempranas de timón te mantienen recto, sobre todo con viento cruzado.",
    straight_roll: "Carrera de despegue muy recta (a menos de {ft} ft del eje).",
    short_rwy: "Solo quedaban {ft} ft de pista al despegar. Revisa las prestaciones de despegue (flaps, empuje, peso).",
    gear_late: "El tren subió {s} s tras el despegue; súbelo en cuanto tengas régimen de ascenso positivo para reducir la resistencia.",
    bank_low: "{deg}° de alabeo por debajo de 1.000 ft; haz virajes suaves (15° máx.) cerca del suelo.",
    sink_lo: "El avión se hundió tras el despegue. Mantén la actitud de ascenso y no subas los flaps demasiado pronto.",
    tailwind_to: "Despegaste con {kt} kt de viento de cola, que alarga la carrera; la pista opuesta quizá habría sido mejor.",
    overweight_to: "El peso de despegue superaba el máximo de tu plan de SimBrief.",
  },
};
const I18N_CLASS = {
  de: { ga: "Leichtflugzeug", turboprop: "Turboprop", bizjet: "Businessjet", narrowbody: "Schmalrumpf-Verkehrsflugzeug", widebody: "Großraum-Verkehrsflugzeug" },
  fr: { ga: "avion léger", turboprop: "turbopropulseur", bizjet: "jet d'affaires", narrowbody: "avion de ligne monocouloir", widebody: "gros-porteur" },
  es: { ga: "avioneta", turboprop: "turbohélice", bizjet: "reactor ejecutivo", narrowbody: "avión de pasillo único", widebody: "avión de fuselaje ancho" },
};

/* Dynamic strings (numbers inside sentences) */
const I18N_RX = {
  de: [
    [/^· ([\d.,]+)° ILS glidepath$/, "· $1°-ILS-Gleitpfad"], [/^· ([\d.,]+)° published glidepath$/, "· veröffentlichter $1°-Gleitpfad"],
    [/^([\d.,]+)° glidepath$/, "$1°-Gleitpfad"],
    [/^Good morning(, .+)?$/, "Guten Morgen$1"], [/^Good afternoon(, .+)?$/, "Guten Tag$1"], [/^Good evening(, .+)?$/, "Guten Abend$1"],
    [/^Ready for your next flight\? Your last landing is below\.$/, "Bereit für den nächsten Flug? Deine letzte Landung siehst du unten."],
    [/^Welcome to Flare — fly an approach and touch down to get your first landing analysis\.$/, "Willkommen bei Flare — flieg einen Anflug und setz auf für deine erste Landeanalyse."],
    [/^Landing #(\d*) · (.+)$/, "Landung #$1 · $2"], [/^Departure #(\d*) · (.+)$/, "Abflug #$1 · $2"], [/^Flight #(\d*) · (.+)$/, "Flug #$1 · $2"],
    [/^Touchdown \(rollout in progress…\)$/, "Aufsetzen (Ausrollen läuft…)"], [/^of (\d+) earned$/, "von $1 verdient"],
    [/^(\d+) of (\d+) earned — earned automatically from your landings and departures\.$/, "$1 von $2 verdient — automatisch durch deine Landungen und Abflüge."],
    [/^Earned (.+?) · $/, "Verdient $1 · "], [/^landing #(\d+)$/, "Landung #$1"], [/^departure #(\d+)$/, "Abflug #$1"],
    [/^Runway (.+) · ([\d,]+) × ([\d,]+) ft$/, "Piste $1 · $2 × $3 ft"], [/^Takeoff roll · (.+)$/, "Startlauf · $1"], [/^Coaching · (.+)$/, "Coaching · $1"],
    [/^Rotation ([\d.]+°\/s|—)$/, "Rotation $1"], [/^Approach replay · (.*)$/, "Anflug-Wiederholung · $1"], [/^Takeoff replay · (.*)$/, "Start-Wiederholung · $1"],
    [/^([\d,.]+) runway ends loaded$/, "$1 Pistenenden geladen"], [/^([\d,.]+) runways loaded$/, "$1 Pisten geladen"],
    [/^Flare ([\d.]+) — you're up to date$/, "Flare $1 — du bist auf dem neuesten Stand"], [/^Saved to (.+)$/, "Gespeichert unter $1"],
    [/^Version ([\d.]+) is ready — installs when you restart$/, "Version $1 ist bereit — wird beim Neustart installiert"],
    [/^Flare ([\d.]+) is downloaded and ready\.$/, "Flare $1 ist heruntergeladen und bereit."],
    [/^Stable — (.+)$/, "Stabil — $1"], [/^New (.+): $/, "Neu: $1: "], [/^\(was (.+)\)$/, "(vorher $1)"],
    [/^Flight complete · (.+)$/, "Flug beendet · $1"],
  ],
  fr: [
    [/^· ([\d.,]+)° ILS glidepath$/, "· plan de descente ILS $1°"], [/^· ([\d.,]+)° published glidepath$/, "· plan de descente publié $1°"],
    [/^([\d.,]+)° glidepath$/, "Plan de descente $1°"],
    [/^Good morning(, .+)?$/, "Bonjour$1"], [/^Good afternoon(, .+)?$/, "Bon après-midi$1"], [/^Good evening(, .+)?$/, "Bonsoir$1"],
    [/^Ready for your next flight\? Your last landing is below\.$/, "Prêt pour votre prochain vol ? Votre dernier atterrissage est ci-dessous."],
    [/^Welcome to Flare — fly an approach and touch down to get your first landing analysis\.$/, "Bienvenue dans Flare — faites une approche et posez-vous pour votre première analyse."],
    [/^Landing #(\d*) · (.+)$/, "Atterrissage n°$1 · $2"], [/^Departure #(\d*) · (.+)$/, "Décollage n°$1 · $2"], [/^Flight #(\d*) · (.+)$/, "Vol n°$1 · $2"],
    [/^Touchdown \(rollout in progress…\)$/, "Toucher (roulage en cours…)"], [/^of (\d+) earned$/, "sur $1 obtenus"],
    [/^(\d+) of (\d+) earned — earned automatically from your landings and departures\.$/, "$1 sur $2 obtenus — automatiquement grâce à vos atterrissages et décollages."],
    [/^Earned (.+?) · $/, "Obtenu le $1 · "], [/^landing #(\d+)$/, "atterrissage n°$1"], [/^departure #(\d+)$/, "décollage n°$1"],
    [/^Runway (.+) · ([\d,]+) × ([\d,]+) ft$/, "Piste $1 · $2 × $3 ft"], [/^Takeoff roll · (.+)$/, "Roulage au décollage · $1"], [/^Coaching · (.+)$/, "Conseils · $1"],
    [/^Rotation ([\d.]+°\/s|—)$/, "Rotation $1"], [/^Approach replay · (.*)$/, "Rejeu de l'approche · $1"], [/^Takeoff replay · (.*)$/, "Rejeu du décollage · $1"],
    [/^([\d,.]+) runway ends loaded$/, "$1 extrémités de piste chargées"], [/^([\d,.]+) runways loaded$/, "$1 pistes chargées"],
    [/^Flare ([\d.]+) — you're up to date$/, "Flare $1 — vous êtes à jour"], [/^Saved to (.+)$/, "Enregistré dans $1"],
    [/^Version ([\d.]+) is ready — installs when you restart$/, "La version $1 est prête — installée au redémarrage"],
    [/^Flare ([\d.]+) is downloaded and ready\.$/, "Flare $1 est téléchargé et prêt."],
    [/^Stable — (.+)$/, "Stable — $1"], [/^New (.+): $/, "Nouveau : $1 : "], [/^\(was (.+)\)$/, "(avant $1)"],
    [/^Flight complete · (.+)$/, "Vol terminé · $1"],
  ],
  es: [
    [/^· ([\d.,]+)° ILS glidepath$/, "· senda ILS de $1°"], [/^· ([\d.,]+)° published glidepath$/, "· senda publicada de $1°"],
    [/^([\d.,]+)° glidepath$/, "Senda de planeo de $1°"],
    [/^Good morning(, .+)?$/, "Buenos días$1"], [/^Good afternoon(, .+)?$/, "Buenas tardes$1"], [/^Good evening(, .+)?$/, "Buenas noches$1"],
    [/^Ready for your next flight\? Your last landing is below\.$/, "¿Listo para tu próximo vuelo? Tu último aterrizaje está abajo."],
    [/^Welcome to Flare — fly an approach and touch down to get your first landing analysis\.$/, "Bienvenido a Flare — haz una aproximación y aterriza para tu primer análisis."],
    [/^Landing #(\d*) · (.+)$/, "Aterrizaje n.º $1 · $2"], [/^Departure #(\d*) · (.+)$/, "Despegue n.º $1 · $2"], [/^Flight #(\d*) · (.+)$/, "Vuelo n.º $1 · $2"],
    [/^Touchdown \(rollout in progress…\)$/, "Toma (carrera en curso…)"], [/^of (\d+) earned$/, "de $1 obtenidas"],
    [/^(\d+) of (\d+) earned — earned automatically from your landings and departures\.$/, "$1 de $2 obtenidas — automáticamente con tus aterrizajes y despegues."],
    [/^Earned (.+?) · $/, "Obtenida $1 · "], [/^landing #(\d+)$/, "aterrizaje n.º $1"], [/^departure #(\d+)$/, "despegue n.º $1"],
    [/^Runway (.+) · ([\d,]+) × ([\d,]+) ft$/, "Pista $1 · $2 × $3 ft"], [/^Takeoff roll · (.+)$/, "Carrera de despegue · $1"], [/^Coaching · (.+)$/, "Consejos · $1"],
    [/^Rotation ([\d.]+°\/s|—)$/, "Rotación $1"], [/^Approach replay · (.*)$/, "Repetición de la aproximación · $1"], [/^Takeoff replay · (.*)$/, "Repetición del despegue · $1"],
    [/^([\d,.]+) runway ends loaded$/, "$1 cabeceras de pista cargadas"], [/^([\d,.]+) runways loaded$/, "$1 pistas cargadas"],
    [/^Flare ([\d.]+) — you're up to date$/, "Flare $1 — estás al día"], [/^Saved to (.+)$/, "Guardado en $1"],
    [/^Version ([\d.]+) is ready — installs when you restart$/, "La versión $1 está lista — se instala al reiniciar"],
    [/^Flare ([\d.]+) is downloaded and ready\.$/, "Flare $1 está descargado y listo."],
    [/^Stable — (.+)$/, "Estable — $1"], [/^New (.+): $/, "Nuevo: $1: "], [/^\(was (.+)\)$/, "(antes $1)"],
    [/^Flight complete · (.+)$/, "Vuelo completado · $1"],
  ],
};

/* Welcome tour */
const I18N_TOUR = {
  de: [["Willkommen bei Flare", "Flare analysiert jede Landung und jeden Start in Microsoft Flight Simulator, bewertet sie und hilft dir, besser zu werden. Lass es einfach beim Fliegen laufen — alles passiert automatisch."],
       ["Bring deinen SimBrief-Plan mit", "Gib in ⚙ Einstellungen deinen SimBrief-Benutzernamen ein und importiere deinen Flug. Flare ordnet jede Landung zu und prüft, ob du wie geplant gelandet bist — auch auf der richtigen Piste."],
       ["Im Simulator ansehen", "Klicke in ⚙ Einstellungen → In-Sim-Panel auf Installieren und starte MSFS neu. In der Werkzeugleiste erscheint eine Flare-Schaltfläche mit Live-Daten und deiner letzten Landung — ideal in VR."],
       ["Flüge, Landungen & Abflüge", "Jeder Start und jede Landung erhält eine eigene Analyse, Wiederholung und Tipps und wird im Flugbuch unten zu ganzen Flügen zusammengefasst."],
       ["Abzeichen, Bestleistungen & Teilen", "Verdiene Abzeichen, stelle Bestleistungen auf, verfolge deine Entwicklung in 📈 Statistik und teile jede Landung mit einem Klick als Bild."]],
  fr: [["Bienvenue dans Flare", "Flare analyse chaque atterrissage et décollage dans Microsoft Flight Simulator, les note et vous aide à progresser. Laissez-le tourner pendant que vous volez — tout est automatique."],
       ["Apportez votre plan SimBrief", "Ajoutez votre nom d'utilisateur SimBrief dans ⚙ Réglages et importez votre vol. Flare associe chaque atterrissage au vol et vérifie la destination et la piste prévues."],
       ["Voyez-le dans le simulateur", "Dans ⚙ Réglages → Panneau en jeu, cliquez sur Installer puis redémarrez MSFS. Un bouton Flare apparaît dans la barre d'outils avec les données en direct et votre dernier atterrissage — idéal en VR."],
       ["Vols, atterrissages et décollages", "Chaque décollage et atterrissage a sa propre analyse, son rejeu et ses conseils, regroupés en vols complets dans le carnet ci-dessous."],
       ["Badges, records et partage", "Gagnez des badges, battez vos records, suivez votre progression dans 📈 Statistiques et partagez n'importe quel atterrissage en image d'un clic."]],
  es: [["Bienvenido a Flare", "Flare analiza cada aterrizaje y despegue en Microsoft Flight Simulator, los puntúa y te ayuda a mejorar. Déjalo abierto mientras vuelas — todo es automático."],
       ["Trae tu plan de SimBrief", "Añade tu usuario de SimBrief en ⚙ Ajustes e importa tu vuelo. Flare asocia cada aterrizaje al vuelo y comprueba destino y pista previstos."],
       ["Míralo dentro del simulador", "En ⚙ Ajustes → Panel en el simulador, pulsa Instalar y reinicia MSFS. Aparece un botón de Flare en la barra de herramientas con datos en directo y tu último aterrizaje — ideal en RV."],
       ["Vuelos, aterrizajes y despegues", "Cada despegue y aterrizaje tiene su análisis, repetición y consejos, y se agrupan en vuelos completos en el libro de vuelo de abajo."],
       ["Insignias, récords y compartir", "Gana insignias, bate tus récords, sigue tu evolución en 📈 Estadísticas y comparte cualquier aterrizaje como imagen con un clic."]],
};

/* ------------------------------------------------------------------ runtime */
let LANG = "en";
function pickLanguage(setting) {
  if (setting && setting !== "auto" && FLARE_LANGS[setting]) return setting;
  const nav = (navigator.language || "en").slice(0, 2).toLowerCase();
  return FLARE_LANGS[nav] ? nav : "en";
}
function t(s) {
  if (LANG === "en" || s === null || s === undefined) return s;
  const key = String(s).replace(/\s+/g, " ").trim();
  const d = I18N[LANG] || {};
  if (d[key] !== undefined) return d[key];
  for (const [rx, rep] of (I18N_RX[LANG] || [])) if (rx.test(key)) return key.replace(rx, rep);
  return s;
}
function tTip(tip) {
  const tpl = LANG !== "en" && tip.id && (I18N_TIPS[LANG] || {})[tip.id];
  if (!tpl) return tip.text;
  const p = { ...(tip.p || {}) };
  if (p.kind) p.kind = (I18N_CLASS[LANG] || {})[p.kind] || p.kind;
  return tpl.replace(/\{(\w+)\}/g, (m, k) => p[k] === undefined ? m :
    typeof p[k] === "number" ? p[k].toLocaleString(LANG) : (k === "why" ? String(p[k]).toLowerCase() : p[k]));
}
function tBadge(b) {
  const x = LANG !== "en" && (I18N_BADGES[LANG] || {})[b.id];
  return x ? { ...b, name: x[0], desc: x[1] } : b;
}
function tTour(step, fallback) { const x = LANG !== "en" && (I18N_TOUR[LANG] || [])[step]; return x || fallback; }

function translateTree(root) {
  if (LANG === "en" || !root) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => n.parentElement && /^(SCRIPT|STYLE|TEXTAREA)$/.test(n.parentElement.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  for (const n of nodes) {
    const raw = n.nodeValue;
    if (!raw || !/[A-Za-z]/.test(raw)) continue;
    const tr = t(raw);
    if (tr !== raw) {
      const lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
      n.nodeValue = lead + tr + trail;
    }
  }
  if (root.querySelectorAll) {
    root.querySelectorAll("[placeholder],[title]").forEach((el) => {
      for (const a of ["placeholder", "title"]) {
        const v = el.getAttribute(a);
        if (v) { const tr = t(v); if (tr !== v) el.setAttribute(a, tr); }
      }
    });
  }
}
function startTranslation(lang) {
  LANG = lang;
  document.documentElement.lang = lang;
  if (lang === "en") return;
  translateTree(document.body);
  new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) {
      if (n.nodeType === 3) { const tr = t(n.nodeValue); if (tr !== n.nodeValue) n.nodeValue = tr; }
      else if (n.nodeType === 1) translateTree(n);
    }
  }).observe(document.body, { childList: true, subtree: true });
}

/* Stabilised-approach violation messages */
const I18N_VIOL = {
  de: [[/^Gear not down$/, "Fahrwerk nicht ausgefahren"], [/^Sink rate > 1000 fpm for (\d+)s$/, "Sinkrate > 1000 fpm für $1 s"],
       [/^Bank > (\d+)° for (\d+)s$/, "Querneigung > $1° für $2 s"], [/^Speed > Vapp\+15 for (\d+)s$/, "Fahrt > Vapp+15 für $1 s"],
       [/^Speed < Vapp-7 for (\d+)s$/, "Fahrt < Vapp-7 für $1 s"], [/^Off glidepath \(>0\.7°\) for (\d+)s$/, "Außerhalb des Gleitpfads (>0,7°) für $1 s"],
       [/^Off centerline \(>1°\) for (\d+)s$/, "Außerhalb der Mittellinie (>1°) für $1 s"]],
  fr: [[/^Gear not down$/, "Train non sorti"], [/^Sink rate > 1000 fpm for (\d+)s$/, "Taux de chute > 1000 fpm pendant $1 s"],
       [/^Bank > (\d+)° for (\d+)s$/, "Inclinaison > $1° pendant $2 s"], [/^Speed > Vapp\+15 for (\d+)s$/, "Vitesse > Vapp+15 pendant $1 s"],
       [/^Speed < Vapp-7 for (\d+)s$/, "Vitesse < Vapp-7 pendant $1 s"], [/^Off glidepath \(>0\.7°\) for (\d+)s$/, "Hors plan de descente (>0,7°) pendant $1 s"],
       [/^Off centerline \(>1°\) for (\d+)s$/, "Hors axe (>1°) pendant $1 s"]],
  es: [[/^Gear not down$/, "Tren no extendido"], [/^Sink rate > 1000 fpm for (\d+)s$/, "Descenso > 1000 fpm durante $1 s"],
       [/^Bank > (\d+)° for (\d+)s$/, "Alabeo > $1° durante $2 s"], [/^Speed > Vapp\+15 for (\d+)s$/, "Velocidad > Vapp+15 durante $1 s"],
       [/^Speed < Vapp-7 for (\d+)s$/, "Velocidad < Vapp-7 durante $1 s"], [/^Off glidepath \(>0\.7°\) for (\d+)s$/, "Fuera de senda (>0,7°) durante $1 s"],
       [/^Off centerline \(>1°\) for (\d+)s$/, "Fuera del eje (>1°) durante $1 s"]],
};
function tViol(v) {
  for (const [rx, rep] of (I18N_VIOL[LANG] || [])) if (rx.test(v)) return v.replace(rx, rep);
  return v;
}
/* Short labels used by the in-sim panel */
Object.assign(I18N.de, { "AGL": "AGL", "X-wind": "Seitenw.", "From THR": "Ab Schwelle", "C/L": "Mittellinie", "Liftoff": "Abheben",
  "No landing yet — touch down and your analysis appears here.": "Noch keine Landung — setz auf und die Analyse erscheint hier.",
  "Rollout in progress…": "Ausrollen läuft…", "Flare not reachable": "Flare nicht erreichbar", "Runway": "Piste", "G": "G" });
Object.assign(I18N.fr, { "X-wind": "Vent trav.", "From THR": "Depuis seuil", "C/L": "Axe", "Liftoff": "Envol",
  "No landing yet — touch down and your analysis appears here.": "Aucun atterrissage — posez-vous et l'analyse apparaît ici.",
  "Rollout in progress…": "Roulage en cours…", "Flare not reachable": "Flare injoignable", "Runway": "Piste" });
Object.assign(I18N.es, { "X-wind": "Cruzado", "From THR": "Desde umbral", "C/L": "Eje", "Liftoff": "Despegue",
  "No landing yet — touch down and your analysis appears here.": "Aún no hay aterrizaje — aterriza y el análisis aparece aquí.",
  "Rollout in progress…": "Carrera en curso…", "Flare not reachable": "Flare no disponible", "Runway": "Pista" });

Object.assign(I18N.de, { "gusting": "Böen", "rain": "Regen", "snow": "Schnee", "in cloud": "in Wolken", "set in Settings": "in den Einstellungen gewählt" });
Object.assign(I18N.fr, { "gusting": "rafales", "rain": "pluie", "snow": "neige", "in cloud": "dans les nuages", "set in Settings": "choisi dans les réglages" });
Object.assign(I18N.es, { "gusting": "rachas", "rain": "lluvia", "snow": "nieve", "in cloud": "en nubes", "set in Settings": "elegido en Ajustes" });
I18N_RX.de.push([/^([\d.,]+) kt from (L|R)$/, (m, k, d) => `${k} kt von ${d === "L" ? "links" : "rechts"}`]);
I18N_RX.fr.push([/^([\d.,]+) kt from (L|R)$/, (m, k, d) => `${k} kt de ${d === "L" ? "gauche" : "droite"}`]);
I18N_RX.es.push([/^([\d.,]+) kt from (L|R)$/, (m, k, d) => `${k} kt de la ${d === "L" ? "izquierda" : "derecha"}`]);
/* Stable-gate details: must come before the generic "Stable — …" rule */
const STABLE_RX = /^Stable — (\d+) kt, (-?\d+) fpm, gear (down|UP), flaps (\d+)%$/;
I18N_RX.de.unshift([STABLE_RX, (m, a, b, g, f) => `Stabil — ${a} kt, ${b} fpm, Fahrwerk ${g === "down" ? "ausgefahren" : "EINGEFAHREN"}, Klappen ${f} %`]);
I18N_RX.fr.unshift([STABLE_RX, (m, a, b, g, f) => `Stable — ${a} kt, ${b} fpm, train ${g === "down" ? "sorti" : "RENTRÉ"}, volets ${f} %`]);
I18N_RX.es.unshift([STABLE_RX, (m, a, b, g, f) => `Estable — ${a} kt, ${b} fpm, tren ${g === "down" ? "abajo" : "ARRIBA"}, flaps ${f} %`]);

Object.assign(I18N.de, { "Simulator": "Simulator", "X-Plane address": "X-Plane-Adresse", "Waiting for the simulator…": "Warte auf den Simulator…",
  "Connected to X-Plane": "Mit X-Plane verbunden", "Waiting for X-Plane": "Warte auf X-Plane", "Waiting for MSFS or X-Plane": "Warte auf MSFS oder X-Plane",
  "X-Plane needs no plugin: Flare reads it over the network (UDP port 49000). For X-Plane on another PC, enter its address. Restart Flare after changing these.": "X-Plane braucht kein Plugin: Flare liest es über das Netzwerk (UDP-Port 49000). Läuft X-Plane auf einem anderen PC, gib dessen Adresse ein. Starte Flare nach Änderungen neu." });
Object.assign(I18N.fr, { "Simulator": "Simulateur", "X-Plane address": "Adresse X-Plane", "Waiting for the simulator…": "En attente du simulateur…",
  "Connected to X-Plane": "Connecté à X-Plane", "Waiting for X-Plane": "En attente de X-Plane", "Waiting for MSFS or X-Plane": "En attente de MSFS ou X-Plane",
  "X-Plane needs no plugin: Flare reads it over the network (UDP port 49000). For X-Plane on another PC, enter its address. Restart Flare after changing these.": "X-Plane ne nécessite aucun plugin : Flare le lit via le réseau (port UDP 49000). Si X-Plane tourne sur un autre PC, saisissez son adresse. Redémarrez Flare après modification." });
Object.assign(I18N.es, { "Simulator": "Simulador", "X-Plane address": "Dirección de X-Plane", "Waiting for the simulator…": "Esperando al simulador…",
  "Connected to X-Plane": "Conectado a X-Plane", "Waiting for X-Plane": "Esperando a X-Plane", "Waiting for MSFS or X-Plane": "Esperando a MSFS o X-Plane",
  "X-Plane needs no plugin: Flare reads it over the network (UDP port 49000). For X-Plane on another PC, enter its address. Restart Flare after changing these.": "X-Plane no necesita plugin: Flare lo lee por la red (puerto UDP 49000). Si X-Plane está en otro PC, escribe su dirección. Reinicia Flare tras cambiarlo." });

/* Setup wizard & changelog */
Object.assign(I18N.de, {
  "Welcome to Flare": "Willkommen bei Flare",
  "Flare analyses every landing and takeoff you make, scores it and coaches you to get better. Let's get you set up — it takes a minute.": "Flare analysiert jede Landung und jeden Start, bewertet sie und hilft dir, besser zu werden. Lass uns alles einrichten — das dauert nur eine Minute.",
  "Automatic (Windows language)": "Automatisch (Windows-Sprache)", "Your simulator": "Dein Simulator",
  "Flare can read Microsoft Flight Simulator and X-Plane. Leave it on automatic and it follows whichever you fly.": "Flare kann Microsoft Flight Simulator und X-Plane lesen. Lass es auf automatisch, dann folgt es dem Simulator, den du gerade fliegst.",
  "found": "gefunden", "Bring your SimBrief plan": "Bring deinen SimBrief-Plan mit",
  "Add your SimBrief username so Flare can tag each landing with your flight and check you landed where — and on the runway — you planned. You can skip this.": "Gib deinen SimBrief-Benutzernamen ein, damit Flare jede Landung deinem Flug zuordnet und prüft, ob du wie geplant gelandet bist — auch auf der richtigen Piste. Du kannst das überspringen.",
  "Fetching your latest OFP from SimBrief…": "Lade deinen neuesten OFP von SimBrief…", "See Flare inside the sim": "Flare im Simulator sehen",
  "Install the in-sim panel to get a Flare button in the MSFS toolbar with live data and your last landing — great in VR. Restart MSFS after installing.": "Installiere das In-Sim-Panel für eine Flare-Schaltfläche in der MSFS-Werkzeugleiste mit Live-Daten und deiner letzten Landung — ideal in VR. Starte MSFS danach neu.",
  "Update available": "Update verfügbar", "No MSFS installation found on this PC — you can skip this step.": "Keine MSFS-Installation gefunden — du kannst diesen Schritt überspringen.",
  "Start automatically": "Automatisch starten", "So you never forget to open it: Flare can start by itself, in the background.": "Damit du es nie vergisst: Flare kann von selbst im Hintergrund starten.",
  "Start Flare when": "Flare starten, wenn", "starts": "startet", "Start Flare with Windows (minimised)": "Flare mit Windows starten (minimiert)",
  "Auto-start is available in the installed Flare.exe.": "Autostart ist in der installierten Flare.exe verfügbar.", "You're ready to fly": "Du bist startklar",
  "Simulator: automatic": "Simulator: automatisch", "Simulator: MSFS": "Simulator: MSFS", "Simulator: X-Plane": "Simulator: X-Plane",
  "Starts automatically": "Startet automatisch", "Starts manually": "Startet manuell", "Runway database loaded": "Pistendatenbank geladen",
  "Runway database downloading…": "Pistendatenbank wird geladen…",
  "Each landing and takeoff gets its own analysis, replay and coaching, joined into whole flights. Earn badges, beat your personal bests and share your best landings.": "Jede Landung und jeder Start bekommt eine Analyse, Wiederholung und Tipps und wird zu ganzen Flügen zusammengefasst. Verdiene Abzeichen, schlage deine Bestleistungen und teile deine besten Landungen.",
  "Skip this step": "Schritt überspringen", "Skip setup": "Einrichtung überspringen", "Run the setup wizard again": "Einrichtungsassistent erneut starten",
  "What's new & changelog": "Neuigkeiten & Änderungsprotokoll", "What's new in Flare": "Neu in Flare", "Changelog": "Änderungsprotokoll",
  "No changes recorded.": "Keine Änderungen verzeichnet.", "Added": "Neu", "Changed": "Geändert", "Fixed": "Behoben",
  "Microsoft Flight Simulator 2020 / 2024": "Microsoft Flight Simulator 2020 / 2024", "X-Plane 12 / 11": "X-Plane 12 / 11",
});
Object.assign(I18N.fr, {
  "Welcome to Flare": "Bienvenue dans Flare",
  "Flare analyses every landing and takeoff you make, scores it and coaches you to get better. Let's get you set up — it takes a minute.": "Flare analyse chacun de vos atterrissages et décollages, les note et vous aide à progresser. Configurons tout — cela prend une minute.",
  "Automatic (Windows language)": "Automatique (langue de Windows)", "Your simulator": "Votre simulateur",
  "Flare can read Microsoft Flight Simulator and X-Plane. Leave it on automatic and it follows whichever you fly.": "Flare sait lire Microsoft Flight Simulator et X-Plane. En automatique, il suit celui sur lequel vous volez.",
  "found": "trouvé", "Bring your SimBrief plan": "Apportez votre plan SimBrief",
  "Add your SimBrief username so Flare can tag each landing with your flight and check you landed where — and on the runway — you planned. You can skip this.": "Ajoutez votre nom d'utilisateur SimBrief pour que Flare associe chaque atterrissage à votre vol et vérifie la destination et la piste prévues. Étape facultative.",
  "Fetching your latest OFP from SimBrief…": "Récupération de votre dernier OFP SimBrief…", "See Flare inside the sim": "Flare dans le simulateur",
  "Install the in-sim panel to get a Flare button in the MSFS toolbar with live data and your last landing — great in VR. Restart MSFS after installing.": "Installez le panneau en jeu pour un bouton Flare dans la barre d'outils de MSFS avec les données en direct et votre dernier atterrissage — idéal en VR. Redémarrez MSFS ensuite.",
  "Update available": "Mise à jour disponible", "No MSFS installation found on this PC — you can skip this step.": "Aucune installation de MSFS trouvée — vous pouvez passer cette étape.",
  "Start automatically": "Démarrage automatique", "So you never forget to open it: Flare can start by itself, in the background.": "Pour ne jamais l'oublier : Flare peut démarrer tout seul, en arrière-plan.",
  "Start Flare when": "Démarrer Flare quand", "starts": "démarre", "Start Flare with Windows (minimised)": "Démarrer Flare avec Windows (réduit)",
  "Auto-start is available in the installed Flare.exe.": "Le démarrage automatique est disponible dans Flare.exe installé.", "You're ready to fly": "Vous êtes prêt à voler",
  "Simulator: automatic": "Simulateur : automatique", "Simulator: MSFS": "Simulateur : MSFS", "Simulator: X-Plane": "Simulateur : X-Plane",
  "Starts automatically": "Démarre automatiquement", "Starts manually": "Démarrage manuel", "Runway database loaded": "Base de pistes chargée",
  "Runway database downloading…": "Téléchargement de la base de pistes…",
  "Each landing and takeoff gets its own analysis, replay and coaching, joined into whole flights. Earn badges, beat your personal bests and share your best landings.": "Chaque atterrissage et décollage a son analyse, son rejeu et ses conseils, regroupés en vols complets. Gagnez des badges, battez vos records et partagez vos meilleurs atterrissages.",
  "Skip this step": "Passer cette étape", "Skip setup": "Passer la configuration", "Run the setup wizard again": "Relancer l'assistant de configuration",
  "What's new & changelog": "Nouveautés & historique", "What's new in Flare": "Nouveautés de Flare", "Changelog": "Historique des versions",
  "No changes recorded.": "Aucun changement.", "Added": "Ajouts", "Changed": "Modifications", "Fixed": "Corrections",
});
Object.assign(I18N.es, {
  "Welcome to Flare": "Bienvenido a Flare",
  "Flare analyses every landing and takeoff you make, scores it and coaches you to get better. Let's get you set up — it takes a minute.": "Flare analiza cada aterrizaje y despegue, los puntúa y te ayuda a mejorar. Vamos a configurarlo — solo lleva un minuto.",
  "Automatic (Windows language)": "Automático (idioma de Windows)", "Your simulator": "Tu simulador",
  "Flare can read Microsoft Flight Simulator and X-Plane. Leave it on automatic and it follows whichever you fly.": "Flare puede leer Microsoft Flight Simulator y X-Plane. En automático sigue el que estés volando.",
  "found": "encontrado", "Bring your SimBrief plan": "Trae tu plan de SimBrief",
  "Add your SimBrief username so Flare can tag each landing with your flight and check you landed where — and on the runway — you planned. You can skip this.": "Añade tu usuario de SimBrief para que Flare asocie cada aterrizaje a tu vuelo y compruebe destino y pista previstos. Puedes saltarlo.",
  "Fetching your latest OFP from SimBrief…": "Obteniendo tu último OFP de SimBrief…", "See Flare inside the sim": "Flare dentro del simulador",
  "Install the in-sim panel to get a Flare button in the MSFS toolbar with live data and your last landing — great in VR. Restart MSFS after installing.": "Instala el panel en el simulador para tener un botón de Flare en la barra de MSFS con datos en directo y tu último aterrizaje — ideal en RV. Reinicia MSFS después.",
  "Update available": "Actualización disponible", "No MSFS installation found on this PC — you can skip this step.": "No se encontró MSFS — puedes saltar este paso.",
  "Start automatically": "Inicio automático", "So you never forget to open it: Flare can start by itself, in the background.": "Para que nunca olvides abrirlo: Flare puede iniciarse solo, en segundo plano.",
  "Start Flare when": "Iniciar Flare cuando", "starts": "se inicie", "Start Flare with Windows (minimised)": "Iniciar Flare con Windows (minimizado)",
  "Auto-start is available in the installed Flare.exe.": "El inicio automático está disponible en Flare.exe instalado.", "You're ready to fly": "Listo para volar",
  "Simulator: automatic": "Simulador: automático", "Simulator: MSFS": "Simulador: MSFS", "Simulator: X-Plane": "Simulador: X-Plane",
  "Starts automatically": "Se inicia automáticamente", "Starts manually": "Inicio manual", "Runway database loaded": "Base de pistas cargada",
  "Runway database downloading…": "Descargando la base de pistas…",
  "Each landing and takeoff gets its own analysis, replay and coaching, joined into whole flights. Earn badges, beat your personal bests and share your best landings.": "Cada aterrizaje y despegue tiene su análisis, repetición y consejos, agrupados en vuelos completos. Gana insignias, bate tus récords y comparte tus mejores aterrizajes.",
  "Skip this step": "Saltar este paso", "Skip setup": "Saltar configuración", "Run the setup wizard again": "Volver a ejecutar el asistente",
  "What's new & changelog": "Novedades e historial", "What's new in Flare": "Novedades de Flare", "Changelog": "Historial de cambios",
  "No changes recorded.": "Sin cambios registrados.", "Added": "Añadido", "Changed": "Cambiado", "Fixed": "Corregido",
});

/* Map & theme */
Object.assign(I18N.de, { "🗺 Map": "🗺 Karte", "Live map": "Live-Karte", "Follow my aircraft": "Meinem Flugzeug folgen", "SimBrief route": "SimBrief-Route",
  "Online networks": "Online-Netzwerke", "VATSIM traffic": "VATSIM-Verkehr", "VATSIM ATC": "VATSIM-Lotsen", "IVAO traffic": "IVAO-Verkehr", "IVAO ATC": "IVAO-Lotsen",
  "Map style": "Kartenstil", "Match the theme": "Wie das Design", "Dark": "Dunkel", "Light": "Hell",
  "OpenStreetMap": "OpenStreetMap", "Altitude": "Höhe", "Altitude (MSL)": "Höhe (MSL)", "Elapsed": "Vergangen", "Back to live": "Zurück zu live", "🗺 Map & playback": "🗺 Karte & Wiedergabe",
  "pilots": "Piloten", "offline": "offline", "The map couldn't load.": "Die Karte konnte nicht geladen werden.",
  "Theme: automatic": "Design: automatisch", "Theme: light": "Design: hell", "Theme: dark": "Design: dunkel" });
Object.assign(I18N.fr, { "🗺 Map": "🗺 Carte", "Live map": "Carte en direct", "Follow my aircraft": "Suivre mon avion", "SimBrief route": "Route SimBrief",
  "Online networks": "Réseaux en ligne", "VATSIM traffic": "Trafic VATSIM", "VATSIM ATC": "ATC VATSIM", "IVAO traffic": "Trafic IVAO", "IVAO ATC": "ATC IVAO",
  "Map style": "Style de carte", "Match the theme": "Selon le thème", "Dark": "Sombre", "Light": "Clair",
  "Altitude": "Altitude", "Altitude (MSL)": "Altitude (MSL)", "Elapsed": "Écoulé", "Back to live": "Retour au direct", "🗺 Map & playback": "🗺 Carte & lecture",
  "pilots": "pilotes", "offline": "hors ligne", "The map couldn't load.": "La carte n'a pas pu se charger.",
  "Theme: automatic": "Thème : automatique", "Theme: light": "Thème : clair", "Theme: dark": "Thème : sombre" });
Object.assign(I18N.es, { "🗺 Map": "🗺 Mapa", "Live map": "Mapa en directo", "Follow my aircraft": "Seguir mi avión", "SimBrief route": "Ruta de SimBrief",
  "Online networks": "Redes en línea", "VATSIM traffic": "Tráfico VATSIM", "VATSIM ATC": "ATC VATSIM", "IVAO traffic": "Tráfico IVAO", "IVAO ATC": "ATC IVAO",
  "Map style": "Estilo de mapa", "Match the theme": "Según el tema", "Dark": "Oscuro", "Light": "Claro",
  "Altitude": "Altitud", "Altitude (MSL)": "Altitud (MSL)", "Elapsed": "Transcurrido", "Back to live": "Volver al directo", "🗺 Map & playback": "🗺 Mapa y reproducción",
  "pilots": "pilotos", "offline": "sin conexión", "The map couldn't load.": "No se pudo cargar el mapa.",
  "Theme: automatic": "Tema: automático", "Theme: light": "Tema: claro", "Theme: dark": "Tema: oscuro" });

Object.assign(I18N.de, { "Map": "Karte", "Streets": "Straßen", "Satellite": "Satellit", "Mapbox access token (optional)": "Mapbox-Zugangstoken (optional)",
  "Mapbox didn't accept the map token — showing the free map instead.": "Mapbox hat das Token nicht akzeptiert — es wird die freie Karte angezeigt.",
  "Using your own Mapbox token.": "Dein eigenes Mapbox-Token wird verwendet.",
  "Using Flare's built-in Mapbox map. You can paste your own public token (starts with pk.) instead.": "Flare nutzt seine eingebaute Mapbox-Karte. Du kannst stattdessen dein eigenes öffentliches Token (beginnt mit pk.) einfügen.",
  "That doesn't look like a Mapbox public token (it should start with pk.).": "Das sieht nicht nach einem öffentlichen Mapbox-Token aus (es beginnt mit pk.).",
  "No Mapbox token yet — the map uses free OpenStreetMap-based tiles. Paste a Mapbox public token (starts with pk.) to switch.": "Noch kein Mapbox-Token — die Karte nutzt freie OpenStreetMap-Kacheln. Füge ein öffentliches Mapbox-Token (beginnt mit pk.) ein, um zu wechseln." });
Object.assign(I18N.fr, { "Map": "Carte", "Streets": "Rues", "Satellite": "Satellite", "Mapbox access token (optional)": "Jeton d'accès Mapbox (facultatif)",
  "Mapbox didn't accept the map token — showing the free map instead.": "Mapbox a refusé le jeton — affichage de la carte gratuite.",
  "Using your own Mapbox token.": "Votre propre jeton Mapbox est utilisé.",
  "Using Flare's built-in Mapbox map. You can paste your own public token (starts with pk.) instead.": "Flare utilise sa carte Mapbox intégrée. Vous pouvez coller votre propre jeton public (commence par pk.).",
  "That doesn't look like a Mapbox public token (it should start with pk.).": "Ce n'est pas un jeton public Mapbox (il doit commencer par pk.).",
  "No Mapbox token yet — the map uses free OpenStreetMap-based tiles. Paste a Mapbox public token (starts with pk.) to switch.": "Pas encore de jeton Mapbox — la carte utilise des tuiles gratuites basées sur OpenStreetMap. Collez un jeton public Mapbox (commence par pk.) pour changer." });
Object.assign(I18N.es, { "Map": "Mapa", "Streets": "Calles", "Satellite": "Satélite", "Mapbox access token (optional)": "Token de acceso de Mapbox (opcional)",
  "Mapbox didn't accept the map token — showing the free map instead.": "Mapbox no aceptó el token — se muestra el mapa gratuito.",
  "Using your own Mapbox token.": "Usando tu propio token de Mapbox.",
  "Using Flare's built-in Mapbox map. You can paste your own public token (starts with pk.) instead.": "Flare usa su mapa de Mapbox integrado. Puedes pegar tu propio token público (empieza por pk.).",
  "That doesn't look like a Mapbox public token (it should start with pk.).": "Eso no parece un token público de Mapbox (debe empezar por pk.).",
  "No Mapbox token yet — the map uses free OpenStreetMap-based tiles. Paste a Mapbox public token (starts with pk.) to switch.": "Aún no hay token de Mapbox — el mapa usa teselas gratuitas basadas en OpenStreetMap. Pega un token público de Mapbox (empieza por pk.) para cambiar." });

const FLARE_LIVE_MSG = "While your simulator is connected, Flare shares your position, altitude, speed, callsign, aircraft type and planned airports with other Flare users. Nothing else is sent, and you disappear from the map a minute after you stop flying. Leave the callsign empty to use the one from your SimBrief plan.";
Object.assign(I18N.de, { "Flare pilots": "Flare-Piloten", "Flare live map": "Flare-Live-Karte", "Callsign": "Rufzeichen",
  "Show me to other Flare pilots on the live map": "Mich anderen Flare-Piloten auf der Live-Karte zeigen",
  "you're visible": "du bist sichtbar", "you're not sharing": "du teilst nicht", "Flare live service unreachable": "Flare-Live-Dienst nicht erreichbar",
  [FLARE_LIVE_MSG]: "Solange dein Simulator verbunden ist, teilt Flare Position, Höhe, Geschwindigkeit, Rufzeichen, Flugzeugtyp und geplante Flughäfen mit anderen Flare-Nutzern. Sonst wird nichts gesendet, und du verschwindest eine Minute nach dem Flug von der Karte. Lass das Rufzeichen leer, um das aus deinem SimBrief-Plan zu verwenden." });
Object.assign(I18N.fr, { "Flare pilots": "Pilotes Flare", "Flare live map": "Carte en direct Flare", "Callsign": "Indicatif",
  "Show me to other Flare pilots on the live map": "M'afficher aux autres pilotes Flare sur la carte en direct",
  "you're visible": "vous êtes visible", "you're not sharing": "vous ne partagez pas", "Flare live service unreachable": "Service en direct Flare injoignable",
  [FLARE_LIVE_MSG]: "Tant que votre simulateur est connecté, Flare partage votre position, altitude, vitesse, indicatif, type d'avion et aéroports prévus avec les autres utilisateurs de Flare. Rien d'autre n'est envoyé, et vous disparaissez de la carte une minute après la fin du vol. Laissez l'indicatif vide pour utiliser celui de votre plan SimBrief." });
Object.assign(I18N.es, { "Flare pilots": "Pilotos de Flare", "Flare live map": "Mapa en directo de Flare", "Callsign": "Indicativo",
  "Show me to other Flare pilots on the live map": "Mostrarme a otros pilotos de Flare en el mapa en directo",
  "you're visible": "eres visible", "you're not sharing": "no estás compartiendo", "Flare live service unreachable": "Servicio en directo de Flare inaccesible",
  [FLARE_LIVE_MSG]: "Mientras tu simulador esté conectado, Flare comparte tu posición, altitud, velocidad, indicativo, tipo de avión y aeropuertos previstos con otros usuarios de Flare. No se envía nada más y desapareces del mapa un minuto después de dejar de volar. Deja el indicativo vacío para usar el de tu plan de SimBrief." });
Object.assign(I18N.de, { "Airport layout (zoom in)": "Flughafenlayout (hineinzoomen)", "Gate": "Gate" });
Object.assign(I18N.fr, { "Airport layout (zoom in)": "Plan de l'aéroport (zoomer)", "Gate": "Porte" });
Object.assign(I18N.es, { "Airport layout (zoom in)": "Plano del aeropuerto (acercar)", "Gate": "Puerta" });
Object.assign(I18N.de, { "Delivery": "Delivery", "Ground": "Rollkontrolle", "Tower": "Turm", "Approach": "Anflug", "Centre": "Kontrolle",
  "Flight service": "Fluginformation", "Facility type": "Position", "Frequency": "Frequenz", "Time online": "Online seit", "Close": "Schließen" });
Object.assign(I18N.fr, { "Delivery": "Délivrance", "Ground": "Sol", "Tower": "Tour", "Approach": "Approche", "Centre": "Centre",
  "Flight service": "Information de vol", "Facility type": "Type de position", "Frequency": "Fréquence", "Time online": "En ligne depuis", "Close": "Fermer" });
Object.assign(I18N.es, { "Delivery": "Autorizaciones", "Ground": "Rodadura", "Tower": "Torre", "Approach": "Aproximación", "Centre": "Control",
  "Flight service": "Información de vuelo", "Facility type": "Tipo de posición", "Frequency": "Frecuencia", "Time online": "Tiempo en línea", "Close": "Cerrar" });
Object.assign(I18N.de, { "Dew point": "Taupunkt", "Temp": "Temp.", "Calm": "Windstill", "No METAR": "Kein METAR", "Most flown aircraft": "Meistgeflogene Flugzeuge", "Last flown": "Zuletzt geflogen", "Complete a flight to see your aircraft here.": "Schließe einen Flug ab, um deine Flugzeuge hier zu sehen.", "Online on": "Online auf", "Not online on": "Nicht online auf", "or": "oder", "Flying on": "Fliegt auf", "Showing": "Angezeigt", "friend": "Freund", "friends": "Freunde", "Friends": "Freunde", "Add friend": "Als Freund hinzufügen",
  "Remove friend": "Freund entfernen", "Flare ID": "Flare-ID", "Your Flare ID:": "Deine Flare-ID:", "Copy": "Kopieren", "Ground speed": "Grundgeschwindigkeit",
  "Heading": "Kurs", "No friends added yet.": "Noch keine Freunde hinzugefügt.", "Flare ID or VATSIM/IVAO CID": "Flare-ID oder VATSIM/IVAO-CID",
  "You're visible to other Flare pilots": "Andere Flare-Piloten sehen dich", "You're not sharing your position": "Du teilst deine Position nicht",
  "The Flare live map isn't available in this build": "Die Flare-Live-Karte ist in dieser Version nicht verfügbar",
  "Friends show in green on the map. Add their Flare ID (they'll find it here in Settings), or their VATSIM or IVAO CID to spot them on those networks. You can also click any aircraft on the map and choose Add friend.": "Freunde erscheinen auf der Karte grün. Füge ihre Flare-ID hinzu (sie steht hier in den Einstellungen) oder ihre VATSIM- bzw. IVAO-CID, um sie in diesen Netzwerken zu sehen. Du kannst auch ein Flugzeug auf der Karte anklicken und „Als Freund hinzufügen“ wählen." });
Object.assign(I18N.fr, { "Dew point": "Point de rosée", "Temp": "Temp.", "Calm": "Calme", "No METAR": "Pas de METAR", "Most flown aircraft": "Avions les plus pilotés", "Last flown": "Dernier vol", "Complete a flight to see your aircraft here.": "Terminez un vol pour voir vos avions ici.", "Online on": "En ligne sur", "Not online on": "Pas en ligne sur", "or": "ou", "Flying on": "En vol sur", "Showing": "Affichés", "friend": "ami", "friends": "amis", "Friends": "Amis", "Add friend": "Ajouter en ami",
  "Remove friend": "Retirer des amis", "Flare ID": "ID Flare", "Your Flare ID:": "Votre ID Flare :", "Copy": "Copier", "Ground speed": "Vitesse sol",
  "Heading": "Cap", "No friends added yet.": "Aucun ami pour l'instant.", "Flare ID or VATSIM/IVAO CID": "ID Flare ou CID VATSIM/IVAO",
  "You're visible to other Flare pilots": "Les autres pilotes Flare vous voient", "You're not sharing your position": "Vous ne partagez pas votre position",
  "The Flare live map isn't available in this build": "La carte en direct Flare n'est pas disponible dans cette version",
  "Friends show in green on the map. Add their Flare ID (they'll find it here in Settings), or their VATSIM or IVAO CID to spot them on those networks. You can also click any aircraft on the map and choose Add friend.": "Vos amis apparaissent en vert sur la carte. Ajoutez leur ID Flare (visible ici dans les Paramètres) ou leur CID VATSIM ou IVAO pour les repérer sur ces réseaux. Vous pouvez aussi cliquer sur un avion et choisir Ajouter en ami." });
Object.assign(I18N.es, { "Dew point": "Punto de rocío", "Temp": "Temp.", "Calm": "Calma", "No METAR": "Sin METAR", "Most flown aircraft": "Aviones más volados", "Last flown": "Último vuelo", "Complete a flight to see your aircraft here.": "Completa un vuelo para ver tus aviones aquí.", "Online on": "En línea en", "Not online on": "No está en línea en", "or": "o", "Flying on": "Volando en", "Showing": "Mostrando", "friend": "amigo", "friends": "amigos", "Friends": "Amigos", "Add friend": "Añadir amigo",
  "Remove friend": "Quitar amigo", "Flare ID": "ID de Flare", "Your Flare ID:": "Tu ID de Flare:", "Copy": "Copiar", "Ground speed": "Velocidad respecto al suelo",
  "Heading": "Rumbo", "No friends added yet.": "Aún no has añadido amigos.", "Flare ID or VATSIM/IVAO CID": "ID de Flare o CID de VATSIM/IVAO",
  "You're visible to other Flare pilots": "Otros pilotos de Flare te ven", "You're not sharing your position": "No estás compartiendo tu posición",
  "The Flare live map isn't available in this build": "El mapa en directo de Flare no está disponible en esta versión",
  "Friends show in green on the map. Add their Flare ID (they'll find it here in Settings), or their VATSIM or IVAO CID to spot them on those networks. You can also click any aircraft on the map and choose Add friend.": "Tus amigos aparecen en verde en el mapa. Añade su ID de Flare (lo encuentran aquí en Ajustes) o su CID de VATSIM o IVAO para verlos en esas redes. También puedes hacer clic en cualquier avión y elegir Añadir amigo." });
Object.assign(I18N.de, { "🏅 Leaderboard": "🏅 Bestenliste", "Leaderboard": "Bestenliste", "Rankings across Flare pilots, airports and aircraft.": "Ranglisten der Flare-Piloten, Flughäfen und Flugzeuge.",
  "Pilots": "Piloten", "Airports": "Flughäfen", "Aircraft": "Flugzeuge", "Time period": "Zeitraum", "Today": "Heute", "This week": "Diese Woche",
  "This month": "Dieser Monat", "This year": "Dieses Jahr", "All time": "Gesamt", "Sort by": "Sortieren nach", "Flight time": "Flugzeit", "Flights": "Flüge",
  "Distance": "Strecke", "Landing score (average)": "Landewertung (Durchschnitt)", "Smoothest landing": "Sanfteste Landung", "Per page": "Pro Seite",
  "‹ Previous": "‹ Zurück", "Next ›": "Weiter ›", "Your position": "Deine Position", "Avg landing": "Ø Landung", "you": "du", "flight": "Flug", "flights": "Flüge",
  "Flare pilot": "Flare-Pilot", "Flare Premium": "Flare Premium", "Loading…": "Lädt…", "No flights in this period yet — be the first!": "Noch keine Flüge in diesem Zeitraum — sei der Erste!",
  "Leaderboard unreachable": "Bestenliste nicht erreichbar", "The leaderboard isn't available in this build": "Die Bestenliste ist in dieser Version nicht verfügbar",
  "You're hidden from the leaderboard (Settings → Leaderboard).": "Du bist in der Bestenliste ausgeblendet (Einstellungen → Bestenliste).",
  "Set your pilot name in Settings → Leaderboard.": "Lege deinen Pilotennamen unter Einstellungen → Bestenliste fest.",
  "Show my flights on the Flare leaderboard": "Meine Flüge in der Flare-Bestenliste zeigen", "Pilot name (shown on the leaderboard)": "Pilotenname (in der Bestenliste)",
  "Completed flights (block time, distance, landing score and touchdown rate, aircraft and airports) count towards the rankings. Flights where you slewed or teleported don't count. Turning this off hides you from every board.": "Abgeschlossene Flüge (Blockzeit, Strecke, Landewertung und Aufsetzrate, Flugzeug und Flughäfen) zählen für die Ranglisten. Flüge mit Slew oder Teleport zählen nicht. Ausschalten blendet dich in allen Listen aus." });
Object.assign(I18N.fr, { "🏅 Leaderboard": "🏅 Classement", "Leaderboard": "Classement", "Rankings across Flare pilots, airports and aircraft.": "Classements des pilotes Flare, aéroports et avions.",
  "Pilots": "Pilotes", "Airports": "Aéroports", "Aircraft": "Avions", "Time period": "Période", "Today": "Aujourd'hui", "This week": "Cette semaine",
  "This month": "Ce mois-ci", "This year": "Cette année", "All time": "Depuis toujours", "Sort by": "Trier par", "Flight time": "Temps de vol", "Flights": "Vols",
  "Distance": "Distance", "Landing score (average)": "Note d'atterrissage (moyenne)", "Smoothest landing": "Atterrissage le plus doux", "Per page": "Par page",
  "‹ Previous": "‹ Précédent", "Next ›": "Suivant ›", "Your position": "Votre position", "Avg landing": "Atterr. moyen", "you": "vous", "flight": "vol", "flights": "vols",
  "Flare pilot": "Pilote Flare", "Flare Premium": "Flare Premium", "Loading…": "Chargement…", "No flights in this period yet — be the first!": "Aucun vol sur cette période — soyez le premier !",
  "Leaderboard unreachable": "Classement injoignable", "The leaderboard isn't available in this build": "Le classement n'est pas disponible dans cette version",
  "You're hidden from the leaderboard (Settings → Leaderboard).": "Vous êtes masqué du classement (Paramètres → Classement).",
  "Set your pilot name in Settings → Leaderboard.": "Choisissez votre nom de pilote dans Paramètres → Classement.",
  "Show my flights on the Flare leaderboard": "Afficher mes vols dans le classement Flare", "Pilot name (shown on the leaderboard)": "Nom de pilote (affiché au classement)",
  "Completed flights (block time, distance, landing score and touchdown rate, aircraft and airports) count towards the rankings. Flights where you slewed or teleported don't count. Turning this off hides you from every board.": "Les vols terminés (temps bloc, distance, note et taux d'atterrissage, avion et aéroports) comptent pour les classements. Les vols avec slew ou téléportation ne comptent pas. Désactiver vous masque de tous les classements." });
Object.assign(I18N.es, { "🏅 Leaderboard": "🏅 Clasificación", "Leaderboard": "Clasificación", "Rankings across Flare pilots, airports and aircraft.": "Clasificaciones de pilotos de Flare, aeropuertos y aviones.",
  "Pilots": "Pilotos", "Airports": "Aeropuertos", "Aircraft": "Aviones", "Time period": "Periodo", "Today": "Hoy", "This week": "Esta semana",
  "This month": "Este mes", "This year": "Este año", "All time": "Siempre", "Sort by": "Ordenar por", "Flight time": "Tiempo de vuelo", "Flights": "Vuelos",
  "Distance": "Distancia", "Landing score (average)": "Nota de aterrizaje (media)", "Smoothest landing": "Aterrizaje más suave", "Per page": "Por página",
  "‹ Previous": "‹ Anterior", "Next ›": "Siguiente ›", "Your position": "Tu posición", "Avg landing": "Aterrizaje medio", "you": "tú", "flight": "vuelo", "flights": "vuelos",
  "Flare pilot": "Piloto de Flare", "Flare Premium": "Flare Premium", "Loading…": "Cargando…", "No flights in this period yet — be the first!": "Aún no hay vuelos en este periodo: ¡sé el primero!",
  "Leaderboard unreachable": "Clasificación inaccesible", "The leaderboard isn't available in this build": "La clasificación no está disponible en esta versión",
  "You're hidden from the leaderboard (Settings → Leaderboard).": "Estás oculto en la clasificación (Ajustes → Clasificación).",
  "Set your pilot name in Settings → Leaderboard.": "Elige tu nombre de piloto en Ajustes → Clasificación.",
  "Show my flights on the Flare leaderboard": "Mostrar mis vuelos en la clasificación de Flare", "Pilot name (shown on the leaderboard)": "Nombre de piloto (se muestra en la clasificación)",
  "Completed flights (block time, distance, landing score and touchdown rate, aircraft and airports) count towards the rankings. Flights where you slewed or teleported don't count. Turning this off hides you from every board.": "Los vuelos completados (tiempo calzo a calzo, distancia, nota y régimen de aterrizaje, avión y aeropuertos) cuentan para las clasificaciones. Los vuelos con slew o teletransporte no cuentan. Desactivarlo te oculta de todas las clasificaciones." });

// Flare Premium
Object.assign(I18N.de, { "Flare Premium": "Flare Premium", "Get Flare Premium": "Flare Premium holen", "Support Flare and unlock:": "Unterstütze Flare und schalte frei:",
  "Monthly": "Monatlich", "Yearly": "Jährlich", "Checkout opens in your browser. Premium switches on here within a few seconds of paying.": "Die Bezahlseite öffnet sich im Browser. Premium wird wenige Sekunden nach der Zahlung hier aktiviert.",
  "Flare Premium is coming soon.": "Flare Premium kommt bald.", "Already have a licence key?": "Schon einen Lizenzschlüssel?", "Activate": "Aktivieren",
  "Use this on a new PC: your Flare ID, stats and cloud logbook move with the key.": "Nutze ihn auf einem neuen PC: Flare-ID, Statistiken und Cloud-Logbuch ziehen mit um.",
  "You're Flare Premium": "Du hast Flare Premium", "Cancelled — premium until": "Gekündigt — Premium bis", "Subscription active — renews": "Abo aktiv — verlängert sich am",
  "Licence key active on this PC": "Lizenzschlüssel auf diesem PC aktiv", "Premium until": "Premium bis", "Premium granted by Flare": "Premium von Flare freigeschaltet",
  "Manage subscription": "Abo verwalten", "Remove licence from this PC": "Lizenz von diesem PC entfernen", "Refresh": "Aktualisieren", "Your style": "Dein Stil",
  "Custom colour": "Eigene Farbe", "Home airport": "Heimatflughafen", "Short bio for your profile": "Kurze Beschreibung für dein Profil",
  "Public profile with live flight tracking": "Öffentliches Profil mit Live-Flugverfolgung", "Open": "Öffnen", "Copy link": "Link kopieren",
  "Your colour shows on your aircraft and name for other Flare pilots and on the leaderboard.": "Deine Farbe erscheint für andere Flare-Piloten an Flugzeug und Name sowie in der Bestenliste.",
  "Cloud logbook": "Cloud-Logbuch", "Back up now": "Jetzt sichern", "Restore from cloud": "Aus der Cloud wiederherstellen",
  "Every finished flight is backed up automatically.": "Jeder beendete Flug wird automatisch gesichert.", "Stream overlay": "Stream-Overlay",
  "Add it to OBS as a Browser Source (width 1920, height 1080). Options: ?theme=light, ?layout=card, ?accent=%23e6b422.": "In OBS als Browserquelle hinzufügen (Breite 1920, Höhe 1080). Optionen: ?theme=light, ?layout=card, ?accent=%23e6b422.",
  "Early access: get new versions before everyone else": "Früher Zugang: neue Versionen vor allen anderen", "Backing up…": "Wird gesichert…", "Restoring…": "Wird wiederhergestellt…",
  "flight(s) backed up": "Flug/Flüge gesichert", "flight(s) restored from the cloud": "Flug/Flüge aus der Cloud wiederhergestellt", "Checking your licence…": "Lizenz wird geprüft…",
  "Licence activated. This PC is now linked to your Flare account — your flights are being restored from the cloud.": "Lizenz aktiviert. Dieser PC ist jetzt mit deinem Flare-Konto verbunden — deine Flüge werden aus der Cloud wiederhergestellt.",
  "Flight party": "Fluggruppe", "pilot": "Pilot", "Leave": "Verlassen", "Party members show in purple.": "Gruppenmitglieder erscheinen lila.", "Code": "Code", "Join": "Beitreten", "Create": "Erstellen",
  "Creating a party needs Flare Premium — anyone can join one.": "Eine Gruppe zu erstellen erfordert Flare Premium — beitreten kann jeder.", "Party name": "Gruppenname",
  "No party with that code": "Keine Gruppe mit diesem Code", "That party is full": "Diese Gruppe ist voll", "premium required": "Flare Premium erforderlich",
  "That doesn't look like a licence key": "Das sieht nicht nach einem Lizenzschlüssel aus", "That licence key isn't for Flare Premium": "Dieser Lizenzschlüssel gilt nicht für Flare Premium",
  "That licence key has expired": "Dieser Lizenzschlüssel ist abgelaufen", "Flare service unreachable": "Flare-Dienst nicht erreichbar",
  "Premium badge and your own colour on the map and leaderboard": "Premium-Abzeichen und deine eigene Farbe auf Karte und Bestenliste",
  "Public pilot profile with live flight tracking to share with anyone": "Öffentliches Pilotenprofil mit Live-Flugverfolgung zum Teilen",
  "Cloud logbook: every flight backed up and restored on any PC": "Cloud-Logbuch: jeder Flug gesichert und auf jedem PC wiederherstellbar",
  "Flight parties: fly together and see your group highlighted on the map": "Fluggruppen: gemeinsam fliegen und die Gruppe auf der Karte hervorgehoben sehen",
  "Stream overlay for OBS with live data and your landing results": "Stream-Overlay für OBS mit Live-Daten und Landeergebnissen",
  "Early access to new Flare versions": "Früher Zugang zu neuen Flare-Versionen" });
Object.assign(I18N.fr, { "Flare Premium": "Flare Premium", "Get Flare Premium": "Passer à Flare Premium", "Support Flare and unlock:": "Soutenez Flare et débloquez :",
  "Monthly": "Mensuel", "Yearly": "Annuel", "Checkout opens in your browser. Premium switches on here within a few seconds of paying.": "Le paiement s'ouvre dans votre navigateur. Premium s'active ici quelques secondes après le paiement.",
  "Flare Premium is coming soon.": "Flare Premium arrive bientôt.", "Already have a licence key?": "Vous avez déjà une clé de licence ?", "Activate": "Activer",
  "Use this on a new PC: your Flare ID, stats and cloud logbook move with the key.": "À utiliser sur un nouveau PC : votre ID Flare, vos statistiques et votre carnet cloud suivent la clé.",
  "You're Flare Premium": "Vous êtes Flare Premium", "Cancelled — premium until": "Résilié — Premium jusqu'au", "Subscription active — renews": "Abonnement actif — renouvellement le",
  "Licence key active on this PC": "Clé de licence active sur ce PC", "Premium until": "Premium jusqu'au", "Premium granted by Flare": "Premium offert par Flare",
  "Manage subscription": "Gérer l'abonnement", "Remove licence from this PC": "Retirer la licence de ce PC", "Refresh": "Actualiser", "Your style": "Votre style",
  "Custom colour": "Couleur personnalisée", "Home airport": "Aéroport d'attache", "Short bio for your profile": "Courte bio pour votre profil",
  "Public profile with live flight tracking": "Profil public avec suivi de vol en direct", "Open": "Ouvrir", "Copy link": "Copier le lien",
  "Your colour shows on your aircraft and name for other Flare pilots and on the leaderboard.": "Votre couleur apparaît sur votre avion et votre nom pour les autres pilotes Flare et au classement.",
  "Cloud logbook": "Carnet de vol cloud", "Back up now": "Sauvegarder", "Restore from cloud": "Restaurer depuis le cloud",
  "Every finished flight is backed up automatically.": "Chaque vol terminé est sauvegardé automatiquement.", "Stream overlay": "Overlay de stream",
  "Add it to OBS as a Browser Source (width 1920, height 1080). Options: ?theme=light, ?layout=card, ?accent=%23e6b422.": "Ajoutez-le dans OBS comme source navigateur (1920 × 1080). Options : ?theme=light, ?layout=card, ?accent=%23e6b422.",
  "Early access: get new versions before everyone else": "Accès anticipé : les nouvelles versions avant tout le monde", "Backing up…": "Sauvegarde…", "Restoring…": "Restauration…",
  "flight(s) backed up": "vol(s) sauvegardé(s)", "flight(s) restored from the cloud": "vol(s) restauré(s) depuis le cloud", "Checking your licence…": "Vérification de la licence…",
  "Licence activated. This PC is now linked to your Flare account — your flights are being restored from the cloud.": "Licence activée. Ce PC est lié à votre compte Flare — vos vols sont restaurés depuis le cloud.",
  "Flight party": "Groupe de vol", "pilot": "pilote", "Leave": "Quitter", "Party members show in purple.": "Les membres du groupe apparaissent en violet.", "Code": "Code", "Join": "Rejoindre", "Create": "Créer",
  "Creating a party needs Flare Premium — anyone can join one.": "Créer un groupe nécessite Flare Premium — tout le monde peut en rejoindre un.", "Party name": "Nom du groupe",
  "No party with that code": "Aucun groupe avec ce code", "That party is full": "Ce groupe est complet", "premium required": "Flare Premium requis",
  "That doesn't look like a licence key": "Ce n'est pas une clé de licence", "That licence key isn't for Flare Premium": "Cette clé n'est pas pour Flare Premium",
  "That licence key has expired": "Cette clé de licence a expiré", "Flare service unreachable": "Service Flare injoignable",
  "Premium badge and your own colour on the map and leaderboard": "Badge Premium et votre propre couleur sur la carte et au classement",
  "Public pilot profile with live flight tracking to share with anyone": "Profil de pilote public avec suivi en direct à partager",
  "Cloud logbook: every flight backed up and restored on any PC": "Carnet cloud : chaque vol sauvegardé et restaurable sur n'importe quel PC",
  "Flight parties: fly together and see your group highlighted on the map": "Groupes de vol : volez ensemble et voyez votre groupe en évidence sur la carte",
  "Stream overlay for OBS with live data and your landing results": "Overlay OBS avec données en direct et résultats d'atterrissage",
  "Early access to new Flare versions": "Accès anticipé aux nouvelles versions de Flare" });
Object.assign(I18N.es, { "Flare Premium": "Flare Premium", "Get Flare Premium": "Consigue Flare Premium", "Support Flare and unlock:": "Apoya a Flare y desbloquea:",
  "Monthly": "Mensual", "Yearly": "Anual", "Checkout opens in your browser. Premium switches on here within a few seconds of paying.": "El pago se abre en tu navegador. Premium se activa aquí unos segundos después de pagar.",
  "Flare Premium is coming soon.": "Flare Premium llegará pronto.", "Already have a licence key?": "¿Ya tienes una clave de licencia?", "Activate": "Activar",
  "Use this on a new PC: your Flare ID, stats and cloud logbook move with the key.": "Úsala en un PC nuevo: tu ID de Flare, estadísticas y bitácora en la nube se mueven con la clave.",
  "You're Flare Premium": "Tienes Flare Premium", "Cancelled — premium until": "Cancelada — Premium hasta", "Subscription active — renews": "Suscripción activa — se renueva el",
  "Licence key active on this PC": "Clave de licencia activa en este PC", "Premium until": "Premium hasta", "Premium granted by Flare": "Premium concedido por Flare",
  "Manage subscription": "Gestionar suscripción", "Remove licence from this PC": "Quitar la licencia de este PC", "Refresh": "Actualizar", "Your style": "Tu estilo",
  "Custom colour": "Color personalizado", "Home airport": "Aeropuerto base", "Short bio for your profile": "Breve biografía para tu perfil",
  "Public profile with live flight tracking": "Perfil público con seguimiento de vuelo en directo", "Open": "Abrir", "Copy link": "Copiar enlace",
  "Your colour shows on your aircraft and name for other Flare pilots and on the leaderboard.": "Tu color aparece en tu avión y nombre para otros pilotos de Flare y en la clasificación.",
  "Cloud logbook": "Bitácora en la nube", "Back up now": "Copiar ahora", "Restore from cloud": "Restaurar desde la nube",
  "Every finished flight is backed up automatically.": "Cada vuelo terminado se guarda automáticamente.", "Stream overlay": "Overlay para streaming",
  "Add it to OBS as a Browser Source (width 1920, height 1080). Options: ?theme=light, ?layout=card, ?accent=%23e6b422.": "Añádelo en OBS como fuente de navegador (1920 × 1080). Opciones: ?theme=light, ?layout=card, ?accent=%23e6b422.",
  "Early access: get new versions before everyone else": "Acceso anticipado: nuevas versiones antes que nadie", "Backing up…": "Guardando…", "Restoring…": "Restaurando…",
  "flight(s) backed up": "vuelo(s) guardado(s)", "flight(s) restored from the cloud": "vuelo(s) restaurado(s) desde la nube", "Checking your licence…": "Comprobando tu licencia…",
  "Licence activated. This PC is now linked to your Flare account — your flights are being restored from the cloud.": "Licencia activada. Este PC está vinculado a tu cuenta de Flare: tus vuelos se están restaurando desde la nube.",
  "Flight party": "Grupo de vuelo", "pilot": "piloto", "Leave": "Salir", "Party members show in purple.": "Los miembros del grupo aparecen en morado.", "Code": "Código", "Join": "Unirse", "Create": "Crear",
  "Creating a party needs Flare Premium — anyone can join one.": "Crear un grupo requiere Flare Premium; cualquiera puede unirse.", "Party name": "Nombre del grupo",
  "No party with that code": "No hay ningún grupo con ese código", "That party is full": "Ese grupo está lleno", "premium required": "Se requiere Flare Premium",
  "That doesn't look like a licence key": "Eso no parece una clave de licencia", "That licence key isn't for Flare Premium": "Esa clave no es de Flare Premium",
  "That licence key has expired": "Esa clave de licencia ha caducado", "Flare service unreachable": "Servicio de Flare inaccesible",
  "Premium badge and your own colour on the map and leaderboard": "Insignia Premium y tu propio color en el mapa y la clasificación",
  "Public pilot profile with live flight tracking to share with anyone": "Perfil público de piloto con seguimiento en directo para compartir",
  "Cloud logbook: every flight backed up and restored on any PC": "Bitácora en la nube: cada vuelo guardado y recuperable en cualquier PC",
  "Flight parties: fly together and see your group highlighted on the map": "Grupos de vuelo: volad juntos y ved vuestro grupo destacado en el mapa",
  "Stream overlay for OBS with live data and your landing results": "Overlay para OBS con datos en directo y tus aterrizajes",
  "Early access to new Flare versions": "Acceso anticipado a nuevas versiones de Flare" });
Object.assign(I18N.de, { "Traffic trails": "Verkehrsspuren" });
Object.assign(I18N.fr, { "Traffic trails": "Traînées du trafic" });
Object.assign(I18N.es, { "Traffic trails": "Estelas del tráfico" });
Object.assign(I18N.de, { "Visible to Flare pilots": "Für Flare-Piloten sichtbar", "Private mode": "Privatmodus", "Go private": "Privat schalten",
  "Go visible": "Sichtbar schalten", "🕶 Private": "🕶 Privat",
  "Show me to other Flare pilots on the live map (off = private mode)": "Mich anderen Flare-Piloten auf der Live-Karte zeigen (aus = Privatmodus)",
  "Private mode: other Flare pilots can't see you. Click to become visible.": "Privatmodus: Andere Flare-Piloten sehen dich nicht. Klicken, um sichtbar zu werden.",
  "Private mode hides you from other Flare pilots": "Der Privatmodus verbirgt dich vor anderen Flare-Piloten" });
Object.assign(I18N.fr, { "Visible to Flare pilots": "Visible des pilotes Flare", "Private mode": "Mode privé", "Go private": "Passer en privé",
  "Go visible": "Redevenir visible", "🕶 Private": "🕶 Privé",
  "Show me to other Flare pilots on the live map (off = private mode)": "M'afficher aux autres pilotes Flare sur la carte en direct (désactivé = mode privé)",
  "Private mode: other Flare pilots can't see you. Click to become visible.": "Mode privé : les autres pilotes Flare ne vous voient pas. Cliquez pour redevenir visible.",
  "Private mode hides you from other Flare pilots": "Le mode privé vous cache des autres pilotes Flare" });
Object.assign(I18N.es, { "Visible to Flare pilots": "Visible para pilotos de Flare", "Private mode": "Modo privado", "Go private": "Pasar a privado",
  "Go visible": "Hacerme visible", "🕶 Private": "🕶 Privado",
  "Show me to other Flare pilots on the live map (off = private mode)": "Mostrarme a otros pilotos de Flare en el mapa en directo (desactivado = modo privado)",
  "Private mode: other Flare pilots can't see you. Click to become visible.": "Modo privado: otros pilotos de Flare no te ven. Haz clic para ser visible.",
  "Private mode hides you from other Flare pilots": "El modo privado te oculta de otros pilotos de Flare" });
Object.assign(I18N.de, { "Flare Premium licences aren't available yet": "Flare-Premium-Lizenzen sind noch nicht verfügbar",
  "Too many licence attempts — try again in an hour": "Zu viele Lizenzversuche — versuche es in einer Stunde erneut" });
Object.assign(I18N.fr, { "Flare Premium licences aren't available yet": "Les licences Flare Premium ne sont pas encore disponibles",
  "Too many licence attempts — try again in an hour": "Trop de tentatives de licence — réessayez dans une heure" });
Object.assign(I18N.es, { "Flare Premium licences aren't available yet": "Las licencias de Flare Premium aún no están disponibles",
  "Too many licence attempts — try again in an hour": "Demasiados intentos de licencia: vuelve a intentarlo en una hora" });
Object.assign(I18N.de, { "💾 Saves": "💾 Spielstände", "📝 Notes": "📝 Notizen", "Flight saves": "Flug-Spielstände", "Flight notes": "Flugnotizen", "Notes": "Notizen",
  "Autosave and crash recovery": "Automatisches Speichern und Absturz-Wiederherstellung",
  "With Flare Premium, Flare saves your MSFS flight every few minutes and keeps copies in the cloud. If the sim crashes, start any flight, come back here and load your last save.": "Mit Flare Premium speichert Flare deinen MSFS-Flug alle paar Minuten und legt Kopien in der Cloud ab. Stürzt der Simulator ab, starte einen beliebigen Flug und lade hier deinen letzten Spielstand.",
  "After a crash: start MSFS, begin a free flight anywhere, then click Load into sim. Your aircraft, position, fuel and settings come back as they were saved.": "Nach einem Absturz: MSFS starten, irgendwo einen freien Flug beginnen und dann „In den Simulator laden“ klicken. Flugzeug, Position, Treibstoff und Einstellungen werden wiederhergestellt.",
  "Autosave every": "Automatisch speichern alle", "Save now": "Jetzt speichern", "Load into sim": "In den Simulator laden", "Delete": "Löschen", "this PC": "dieser PC", "cloud": "Cloud",
  "manual": "manuell", "on the ground": "am Boden", "just now": "gerade eben", "min ago": "Min. her", "h ago": "Std. her", "Saving…": "Wird gespeichert…", "Saved.": "Gespeichert.",
  "Loaded — the sim is restoring your flight.": "Geladen — der Simulator stellt deinen Flug wieder her.", "Delete this save?": "Diesen Spielstand löschen?",
  "Autosave works with MSFS only.": "Automatisches Speichern funktioniert nur mit MSFS.", "No saves yet — they start once you're flying.": "Noch keine Spielstände — sie beginnen, sobald du fliegst.",
  "Some complex add-on aircraft don't restore every system from a save. Flare keeps several saves in case the newest one caught the problem.": "Manche komplexen Add-on-Flugzeuge stellen nicht jedes System aus einem Spielstand wieder her. Flare behält mehrere Spielstände, falls der neueste das Problem enthält.",
  "Clearances, frequencies, gate, ATIS letter, anything…": "Freigaben, Frequenzen, Gate, ATIS-Buchstabe, alles…",
  "Saved as you type. When the flight is logged, these notes are kept with it and the pad is cleared.": "Wird beim Tippen gespeichert. Beim Speichern des Flugs werden die Notizen übernommen und der Block geleert.",
  "In flight": "Im Flug", "Pause the sim at top of descent (uses your SimBrief destination)": "Simulator am Sinkflugbeginn pausieren (nutzt dein SimBrief-Ziel)",
  "Show my flight on Discord": "Meinen Flug auf Discord zeigen", "Shows your route, aircraft and flight phase on your Discord profile while the Discord app is running.": "Zeigt Route, Flugzeug und Flugphase in deinem Discord-Profil, solange Discord läuft.",
  "Discord status isn't available in this build yet.": "Der Discord-Status ist in dieser Version noch nicht verfügbar.", "Weather radar": "Wetterradar", "Top of descent": "Sinkflugbeginn",
  "Departed from stand": "Abflug von Position", "arrived at stand": "Ankunft an Position", "Flare isn't responding.": "Flare antwortet nicht." });
Object.assign(I18N.fr, { "💾 Saves": "💾 Sauvegardes", "📝 Notes": "📝 Notes", "Flight saves": "Sauvegardes de vol", "Flight notes": "Notes de vol", "Notes": "Notes",
  "Autosave and crash recovery": "Sauvegarde auto et reprise après plantage",
  "With Flare Premium, Flare saves your MSFS flight every few minutes and keeps copies in the cloud. If the sim crashes, start any flight, come back here and load your last save.": "Avec Flare Premium, Flare sauvegarde votre vol MSFS toutes les quelques minutes et garde des copies dans le cloud. Si le simulateur plante, lancez un vol, revenez ici et chargez votre dernière sauvegarde.",
  "After a crash: start MSFS, begin a free flight anywhere, then click Load into sim. Your aircraft, position, fuel and settings come back as they were saved.": "Après un plantage : lancez MSFS, commencez un vol libre n'importe où puis cliquez sur Charger dans le simulateur. Avion, position, carburant et réglages reviennent tels qu'enregistrés.",
  "Autosave every": "Sauvegarde auto toutes les", "Save now": "Sauvegarder", "Load into sim": "Charger dans le simulateur", "Delete": "Supprimer", "this PC": "ce PC", "cloud": "cloud",
  "manual": "manuelle", "on the ground": "au sol", "just now": "à l'instant", "min ago": "min", "h ago": "h", "Saving…": "Sauvegarde…", "Saved.": "Enregistré.",
  "Loaded — the sim is restoring your flight.": "Chargé — le simulateur restaure votre vol.", "Delete this save?": "Supprimer cette sauvegarde ?",
  "Autosave works with MSFS only.": "La sauvegarde auto fonctionne uniquement avec MSFS.", "No saves yet — they start once you're flying.": "Pas encore de sauvegarde — elles commencent dès que vous volez.",
  "Some complex add-on aircraft don't restore every system from a save. Flare keeps several saves in case the newest one caught the problem.": "Certains avions complexes ne restaurent pas tous leurs systèmes depuis une sauvegarde. Flare en garde plusieurs au cas où la plus récente contiendrait le problème.",
  "Clearances, frequencies, gate, ATIS letter, anything…": "Clairances, fréquences, porte, lettre ATIS, tout…",
  "Saved as you type. When the flight is logged, these notes are kept with it and the pad is cleared.": "Enregistré pendant la saisie. Une fois le vol enregistré, les notes y sont jointes et le bloc est vidé.",
  "In flight": "En vol", "Pause the sim at top of descent (uses your SimBrief destination)": "Mettre en pause au point de descente (destination SimBrief)",
  "Show my flight on Discord": "Afficher mon vol sur Discord", "Shows your route, aircraft and flight phase on your Discord profile while the Discord app is running.": "Affiche route, avion et phase de vol sur votre profil Discord tant que Discord est ouvert.",
  "Discord status isn't available in this build yet.": "Le statut Discord n'est pas encore disponible dans cette version.", "Weather radar": "Radar météo", "Top of descent": "Point de descente",
  "Departed from stand": "Départ du poste", "arrived at stand": "arrivée au poste", "Flare isn't responding.": "Flare ne répond pas." });
Object.assign(I18N.es, { "💾 Saves": "💾 Guardados", "📝 Notes": "📝 Notas", "Flight saves": "Vuelos guardados", "Flight notes": "Notas del vuelo", "Notes": "Notas",
  "Autosave and crash recovery": "Autoguardado y recuperación tras un cierre",
  "With Flare Premium, Flare saves your MSFS flight every few minutes and keeps copies in the cloud. If the sim crashes, start any flight, come back here and load your last save.": "Con Flare Premium, Flare guarda tu vuelo de MSFS cada pocos minutos y conserva copias en la nube. Si el simulador se cierra, empieza cualquier vuelo, vuelve aquí y carga tu último guardado.",
  "After a crash: start MSFS, begin a free flight anywhere, then click Load into sim. Your aircraft, position, fuel and settings come back as they were saved.": "Tras un cierre: abre MSFS, empieza un vuelo libre en cualquier sitio y pulsa Cargar en el simulador. Tu avión, posición, combustible y ajustes vuelven como se guardaron.",
  "Autosave every": "Autoguardar cada", "Save now": "Guardar ahora", "Load into sim": "Cargar en el simulador", "Delete": "Eliminar", "this PC": "este PC", "cloud": "nube",
  "manual": "manual", "on the ground": "en tierra", "just now": "ahora mismo", "min ago": "min", "h ago": "h", "Saving…": "Guardando…", "Saved.": "Guardado.",
  "Loaded — the sim is restoring your flight.": "Cargado: el simulador está restaurando tu vuelo.", "Delete this save?": "¿Eliminar este guardado?",
  "Autosave works with MSFS only.": "El autoguardado solo funciona con MSFS.", "No saves yet — they start once you're flying.": "Aún no hay guardados: empiezan cuando estés volando.",
  "Some complex add-on aircraft don't restore every system from a save. Flare keeps several saves in case the newest one caught the problem.": "Algunos aviones complejos no restauran todos sus sistemas desde un guardado. Flare guarda varios por si el más reciente captó el problema.",
  "Clearances, frequencies, gate, ATIS letter, anything…": "Autorizaciones, frecuencias, puerta, letra ATIS, lo que sea…",
  "Saved as you type. When the flight is logged, these notes are kept with it and the pad is cleared.": "Se guarda mientras escribes. Al registrar el vuelo, las notas se adjuntan y el bloc se vacía.",
  "In flight": "En vuelo", "Pause the sim at top of descent (uses your SimBrief destination)": "Pausar el simulador al inicio del descenso (usa tu destino de SimBrief)",
  "Show my flight on Discord": "Mostrar mi vuelo en Discord", "Shows your route, aircraft and flight phase on your Discord profile while the Discord app is running.": "Muestra ruta, avión y fase de vuelo en tu perfil de Discord mientras Discord esté abierto.",
  "Discord status isn't available in this build yet.": "El estado de Discord aún no está disponible en esta versión.", "Weather radar": "Radar meteorológico", "Top of descent": "Inicio del descenso",
  "Departed from stand": "Salida del puesto", "arrived at stand": "llegada al puesto", "Flare isn't responding.": "Flare no responde." });

// EFB, hangar, flight setup, map extras
Object.assign(I18N.de, {"📋 EFB": "📋 EFB", "Hangar": "Hangar", "Aircraft": "Flugzeug", "Type": "Typ", "Flights": "Flüge", "Hours": "Stunden", "Last parked": "Zuletzt geparkt", "stand": "Position", "Your aircraft appear here after your first logged flight. With a registration in your SimBrief plan, Flare also remembers where you left each one.": "Deine Flugzeuge erscheinen hier nach dem ersten Flug. Mit Kennzeichen im SimBrief-Plan merkt sich Flare auch, wo du jedes abgestellt hast.", "Import your SimBrief flight (Settings → SimBrief) to see your plan, fuel, weights, weather and prefiling here.": "Importiere deinen SimBrief-Flug (Einstellungen → SimBrief), um Plan, Treibstoff, Gewichte, Wetter und Vorabanmeldung hier zu sehen.", "Open Settings": "Einstellungen öffnen", "Sync sim time to real time": "Simulatorzeit mit Echtzeit synchronisieren", "alt": "Ausw.", "Diverting to": "Ausweichen nach", "the map and top-of-descent pause now use it.": "Karte und Sinkflug-Pause nutzen jetzt dieses Ziel.", "Cancel diversion": "Ausweichen abbrechen", "Flight": "Flug", "Scheduled out": "Plan. Abfahrt", "Scheduled in": "Plan. Ankunft", "Block time": "Blockzeit", "Air time": "Flugzeit", "Initial altitude": "Anfangsflughöhe", "Step climbs": "Stufensteigflüge", "Cost index": "Kostenindex", "Average wind": "Mittlerer Wind", "Runways": "Pisten", "Fuel": "Treibstoff", "Taxi": "Rollen", "Trip": "Strecke", "Contingency": "Reserve (Strecke)", "Alternate": "Ausweichflughafen", "Reserve": "Endreserve", "Extra": "Zusätzlich", "Minimum takeoff": "Minimum Start", "Planned takeoff": "Geplant Start", "Block (ramp)": "Block (Rampe)", "Planned landing": "Geplant Landung", "Weights": "Gewichte", "Passengers": "Passagiere", "Payload": "Nutzlast", "Zero fuel weight": "Leergewicht ohne Treibstoff", "Takeoff weight": "Startgewicht", "Max takeoff weight": "Max. Startgewicht", "Landing weight": "Landegewicht", "Max landing weight": "Max. Landegewicht", "Weather": "Wetter", "origin": "Abflug", "destination": "Ziel", "alternate": "Ausweich", "Live METARs from aviationweather.gov, refreshed every 5 minutes.": "Live-METARs von aviationweather.gov, alle 5 Minuten aktualisiert.", "Diversion": "Ausweichen", "Divert": "Ausweichen", "Shows the way to the new airport on the map and uses it for the top-of-descent pause.": "Zeigt den Weg zum neuen Flughafen auf der Karte und nutzt ihn für die Sinkflug-Pause.", "Simulator": "Simulator", "Sets MSFS to today's real date and UTC time.": "Stellt MSFS auf das heutige Datum und die UTC-Zeit.", "Couldn't get live weather": "Live-Wetter nicht verfügbar", "showing the METARs from your SimBrief plan.": "es werden die METARs aus deinem SimBrief-Plan gezeigt.", "Syncing…": "Synchronisiere…", "Sim time set to": "Simulatorzeit gesetzt auf", "On time": "Pünktlich", "Late": "Verspätet", "arrived": "angekommen", "early": "zu früh", "late": "zu spät", "off blocks": "Abblocken", "Set up your flight": "Flug einrichten", "Callsign": "Rufzeichen", "From": "Von", "To": "Nach", "Registration": "Kennzeichen", "Cruise": "Reiseflughöhe", "Route (optional)": "Route (optional)", "Update flight": "Flug aktualisieren", "Set flight": "Flug festlegen", "Network": "Netzwerk", "Offline": "Offline", "Prefile": "Vorab anmelden", "Flight set up in Flare.": "Flug in Flare eingerichtet.", "From your SimBrief plan — change anything here to override it.": "Aus deinem SimBrief-Plan — Änderungen hier überschreiben ihn.", "No SimBrief? Set your flight here: Flare uses it for tracking, the map, top-of-descent and your logbook.": "Kein SimBrief? Lege deinen Flug hier fest: Flare nutzt ihn für Tracking, Karte, Sinkflugbeginn und Logbuch.", "Opening the prefile page with your plan filled in…": "Vorabanmeldung wird mit deinem Plan geöffnet…", "Your flight details are copied — paste them into the prefile form that just opened.": "Deine Flugdaten sind kopiert — füge sie in das geöffnete Formular ein.", "Bookmarks": "Lesezeichen", "Name": "Name", "Add": "Hinzufügen", "Remove": "Entfernen", "My routes": "Meine Routen", "Busy airports": "Belebte Flughäfen", "busy": "belebt", "departing": "Abflüge", "arriving": "Ankünfte", "Enter departure and destination airports": "Abflug- und Zielflughafen eingeben", "This works with MSFS only (in X-Plane, turn on “Always track real date and time”)": "Nur mit MSFS (in X-Plane „Immer Echtzeit verwenden“ einschalten)"});
Object.assign(I18N.fr, {"📋 EFB": "📋 EFB", "Hangar": "Hangar", "Aircraft": "Avion", "Type": "Type", "Flights": "Vols", "Hours": "Heures", "Last parked": "Dernier stationnement", "stand": "poste", "Your aircraft appear here after your first logged flight. With a registration in your SimBrief plan, Flare also remembers where you left each one.": "Vos avions apparaissent ici après votre premier vol. Avec une immatriculation dans votre plan SimBrief, Flare retient aussi où vous avez laissé chacun.", "Import your SimBrief flight (Settings → SimBrief) to see your plan, fuel, weights, weather and prefiling here.": "Importez votre vol SimBrief (Paramètres → SimBrief) pour voir ici plan, carburant, masses, météo et dépôt de plan.", "Open Settings": "Ouvrir les paramètres", "Sync sim time to real time": "Synchroniser l'heure du simulateur", "alt": "dég.", "Diverting to": "Déroutement vers", "the map and top-of-descent pause now use it.": "la carte et la pause au point de descente l'utilisent.", "Cancel diversion": "Annuler le déroutement", "Flight": "Vol", "Scheduled out": "Départ prévu", "Scheduled in": "Arrivée prévue", "Block time": "Temps bloc", "Air time": "Temps de vol", "Initial altitude": "Altitude initiale", "Step climbs": "Montées par paliers", "Cost index": "Cost index", "Average wind": "Vent moyen", "Runways": "Pistes", "Fuel": "Carburant", "Taxi": "Roulage", "Trip": "Étape", "Contingency": "Réserve de route", "Alternate": "Dégagement", "Reserve": "Réserve finale", "Extra": "Supplément", "Minimum takeoff": "Minimum au décollage", "Planned takeoff": "Prévu au décollage", "Block (ramp)": "Bloc (rampe)", "Planned landing": "Prévu à l'atterrissage", "Weights": "Masses", "Passengers": "Passagers", "Payload": "Charge utile", "Zero fuel weight": "Masse sans carburant", "Takeoff weight": "Masse au décollage", "Max takeoff weight": "Masse max. au décollage", "Landing weight": "Masse à l'atterrissage", "Max landing weight": "Masse max. à l'atterrissage", "Weather": "Météo", "origin": "départ", "destination": "destination", "alternate": "dégagement", "Live METARs from aviationweather.gov, refreshed every 5 minutes.": "METAR en direct d'aviationweather.gov, actualisés toutes les 5 minutes.", "Diversion": "Déroutement", "Divert": "Dérouter", "Shows the way to the new airport on the map and uses it for the top-of-descent pause.": "Affiche la route vers le nouvel aéroport sur la carte et l'utilise pour la pause au point de descente.", "Simulator": "Simulateur", "Sets MSFS to today's real date and UTC time.": "Règle MSFS sur la date du jour et l'heure UTC.", "Couldn't get live weather": "Météo en direct indisponible", "showing the METARs from your SimBrief plan.": "affichage des METAR de votre plan SimBrief.", "Syncing…": "Synchronisation…", "Sim time set to": "Heure du simulateur réglée sur", "On time": "À l'heure", "Late": "En retard", "arrived": "arrivé", "early": "en avance", "late": "en retard", "off blocks": "départ du bloc", "Set up your flight": "Configurer votre vol", "Callsign": "Indicatif", "From": "De", "To": "Vers", "Registration": "Immatriculation", "Cruise": "Croisière", "Route (optional)": "Route (facultatif)", "Update flight": "Mettre à jour le vol", "Set flight": "Définir le vol", "Network": "Réseau", "Offline": "Hors ligne", "Prefile": "Pré-déposer", "Flight set up in Flare.": "Vol configuré dans Flare.", "From your SimBrief plan — change anything here to override it.": "Depuis votre plan SimBrief — modifiez ici pour le remplacer.", "No SimBrief? Set your flight here: Flare uses it for tracking, the map, top-of-descent and your logbook.": "Pas de SimBrief ? Définissez votre vol ici : Flare l'utilise pour le suivi, la carte, le point de descente et le carnet.", "Opening the prefile page with your plan filled in…": "Ouverture du dépôt avec votre plan pré-rempli…", "Your flight details are copied — paste them into the prefile form that just opened.": "Les détails du vol sont copiés — collez-les dans le formulaire qui vient de s'ouvrir.", "Bookmarks": "Favoris", "Name": "Nom", "Add": "Ajouter", "Remove": "Retirer", "My routes": "Mes routes", "Busy airports": "Aéroports animés", "busy": "animé", "departing": "départs", "arriving": "arrivées", "Enter departure and destination airports": "Saisissez les aéroports de départ et de destination", "This works with MSFS only (in X-Plane, turn on “Always track real date and time”)": "Uniquement avec MSFS (dans X-Plane, activez « toujours suivre la date et l'heure réelles »)"});
Object.assign(I18N.es, {"📋 EFB": "📋 EFB", "Hangar": "Hangar", "Aircraft": "Avión", "Type": "Tipo", "Flights": "Vuelos", "Hours": "Horas", "Last parked": "Último estacionamiento", "stand": "puesto", "Your aircraft appear here after your first logged flight. With a registration in your SimBrief plan, Flare also remembers where you left each one.": "Tus aviones aparecen aquí tras tu primer vuelo. Con una matrícula en tu plan de SimBrief, Flare recuerda también dónde dejaste cada uno.", "Import your SimBrief flight (Settings → SimBrief) to see your plan, fuel, weights, weather and prefiling here.": "Importa tu vuelo de SimBrief (Ajustes → SimBrief) para ver aquí plan, combustible, pesos, meteo y preenvío.", "Open Settings": "Abrir ajustes", "Sync sim time to real time": "Sincronizar la hora del simulador", "alt": "alt.", "Diverting to": "Desviando a", "the map and top-of-descent pause now use it.": "el mapa y la pausa de descenso lo usan ahora.", "Cancel diversion": "Cancelar desvío", "Flight": "Vuelo", "Scheduled out": "Salida prevista", "Scheduled in": "Llegada prevista", "Block time": "Tiempo calzo a calzo", "Air time": "Tiempo de vuelo", "Initial altitude": "Altitud inicial", "Step climbs": "Ascensos escalonados", "Cost index": "Índice de coste", "Average wind": "Viento medio", "Runways": "Pistas", "Fuel": "Combustible", "Taxi": "Rodaje", "Trip": "Viaje", "Contingency": "Contingencia", "Alternate": "Alternativo", "Reserve": "Reserva", "Extra": "Extra", "Minimum takeoff": "Mínimo al despegue", "Planned takeoff": "Previsto al despegue", "Block (ramp)": "Bloque (rampa)", "Planned landing": "Previsto al aterrizaje", "Weights": "Pesos", "Passengers": "Pasajeros", "Payload": "Carga útil", "Zero fuel weight": "Peso sin combustible", "Takeoff weight": "Peso al despegue", "Max takeoff weight": "Peso máx. al despegue", "Landing weight": "Peso al aterrizaje", "Max landing weight": "Peso máx. al aterrizaje", "Weather": "Meteorología", "origin": "origen", "destination": "destino", "alternate": "alternativo", "Live METARs from aviationweather.gov, refreshed every 5 minutes.": "METAR en directo de aviationweather.gov, actualizados cada 5 minutos.", "Diversion": "Desvío", "Divert": "Desviar", "Shows the way to the new airport on the map and uses it for the top-of-descent pause.": "Muestra el camino al nuevo aeropuerto en el mapa y lo usa para la pausa de descenso.", "Simulator": "Simulador", "Sets MSFS to today's real date and UTC time.": "Ajusta MSFS a la fecha de hoy y la hora UTC.", "Couldn't get live weather": "No se pudo obtener la meteo en directo", "showing the METARs from your SimBrief plan.": "se muestran los METAR de tu plan de SimBrief.", "Syncing…": "Sincronizando…", "Sim time set to": "Hora del simulador ajustada a", "On time": "Puntual", "Late": "Con retraso", "arrived": "llegada", "early": "antes", "late": "tarde", "off blocks": "salida de calzos", "Set up your flight": "Configura tu vuelo", "Callsign": "Indicativo", "From": "Desde", "To": "Hasta", "Registration": "Matrícula", "Cruise": "Crucero", "Route (optional)": "Ruta (opcional)", "Update flight": "Actualizar vuelo", "Set flight": "Fijar vuelo", "Network": "Red", "Offline": "Sin conexión", "Prefile": "Preenviar", "Flight set up in Flare.": "Vuelo configurado en Flare.", "From your SimBrief plan — change anything here to override it.": "De tu plan de SimBrief: cambia lo que quieras aquí para sustituirlo.", "No SimBrief? Set your flight here: Flare uses it for tracking, the map, top-of-descent and your logbook.": "¿Sin SimBrief? Configura tu vuelo aquí: Flare lo usa para el seguimiento, el mapa, el descenso y la bitácora.", "Opening the prefile page with your plan filled in…": "Abriendo el preenvío con tu plan rellenado…", "Your flight details are copied — paste them into the prefile form that just opened.": "Los datos del vuelo están copiados: pégalos en el formulario que se acaba de abrir.", "Bookmarks": "Marcadores", "Name": "Nombre", "Add": "Añadir", "Remove": "Quitar", "My routes": "Mis rutas", "Busy airports": "Aeropuertos concurridos", "busy": "concurrido", "departing": "salidas", "arriving": "llegadas", "Enter departure and destination airports": "Introduce los aeropuertos de salida y destino", "This works with MSFS only (in X-Plane, turn on “Always track real date and time”)": "Solo con MSFS (en X-Plane, activa «seguir siempre la fecha y hora reales»)"});

// header buttons show their label separately from the icon: also translate the plain label
for (const lang of ["de", "fr", "es"]) {
  for (const [k, v] of Object.entries(I18N[lang])) {
    const m = k.match(/^(\S+)\s+(.+)$/), n = String(v).match(/^(\S+)\s+(.+)$/);
    if (m && n && !/[A-Za-z0-9]/.test(m[1]) && !(m[2] in I18N[lang])) I18N[lang][m[2]] = n[2];
  }
}

// flight deck and launch screen
Object.assign(I18N.de, {"Layers": "Ebenen", "New flight": "Neuer Flug", "Simulator connected": "Simulator verbunden", "Flare starts tracking by itself the moment you move — choose how you'd like to fly:": "Flare beginnt automatisch mit der Aufzeichnung, sobald du dich bewegst — wie möchtest du fliegen?", "Import the latest plan for": "Neuesten Plan importieren für", "Add your SimBrief username to import plans": "SimBrief-Benutzernamen hinzufügen, um Pläne zu importieren", "Plan it here": "Hier planen", "Callsign, aircraft, airports and route": "Rufzeichen, Flugzeug, Flughäfen und Route", "Just fly": "Einfach fliegen", "Track the flight without a plan": "Flug ohne Plan aufzeichnen", "Join a flight party": "Einer Fluggruppe beitreten", "Fly together using a party code": "Mit einem Gruppencode gemeinsam fliegen", "Importing from SimBrief…": "Import von SimBrief…", "You've joined": "Beigetreten:", "Plan your flight": "Flug planen", "Start flight": "Flug starten", "Back": "Zurück", "Your flight": "Dein Flug", "Free flight": "Freier Flug", "Tracking without a plan": "Aufzeichnung ohne Plan", "To go": "Verbleibend", "Time to go": "Restzeit", "Descend": "Sinkflug!", "Add a plan": "Plan hinzufügen", "End flight": "Flug beenden", "Minimise": "Minimieren", "Waiting for the simulator — your flight is logged automatically from block-off to block-on.": "Warte auf den Simulator — dein Flug wird automatisch von Off-Block bis On-Block aufgezeichnet.", "Divert to which airport? (ICAO)": "Zu welchem Flughafen ausweichen? (ICAO)", "End this flight? Flare clears the plan; anything already flown is still logged.": "Diesen Flug beenden? Flare löscht den Plan; bereits Geflogenes bleibt gespeichert.", "Launching…": "Wird gestartet…", "Checking for updates…": "Suche nach Updates…", "Getting your logbook ready…": "Logbuch wird vorbereitet…", "Ready": "Bereit", "Landing analysis · Flight tracking": "Landeanalyse · Flugverfolgung"});
Object.assign(I18N.fr, {"Layers": "Calques", "New flight": "Nouveau vol", "Simulator connected": "Simulateur connecté", "Flare starts tracking by itself the moment you move — choose how you'd like to fly:": "Flare commence le suivi dès que vous bougez — comment voulez-vous voler ?", "Import the latest plan for": "Importer le dernier plan de", "Add your SimBrief username to import plans": "Ajoutez votre identifiant SimBrief pour importer des plans", "Plan it here": "Planifier ici", "Callsign, aircraft, airports and route": "Indicatif, avion, aéroports et route", "Just fly": "Voler simplement", "Track the flight without a plan": "Suivre le vol sans plan", "Join a flight party": "Rejoindre un groupe de vol", "Fly together using a party code": "Voler ensemble avec un code", "Importing from SimBrief…": "Import depuis SimBrief…", "You've joined": "Vous avez rejoint", "Plan your flight": "Planifier votre vol", "Start flight": "Démarrer le vol", "Back": "Retour", "Your flight": "Votre vol", "Free flight": "Vol libre", "Tracking without a plan": "Suivi sans plan", "To go": "Restant", "Time to go": "Temps restant", "Descend": "Descendre", "Add a plan": "Ajouter un plan", "End flight": "Terminer le vol", "Minimise": "Réduire", "Waiting for the simulator — your flight is logged automatically from block-off to block-on.": "En attente du simulateur — votre vol est enregistré automatiquement du départ à l'arrivée au poste.", "Divert to which airport? (ICAO)": "Dérouter vers quel aéroport ? (OACI)", "End this flight? Flare clears the plan; anything already flown is still logged.": "Terminer ce vol ? Flare efface le plan ; ce qui a déjà été volé reste enregistré.", "Launching…": "Lancement…", "Checking for updates…": "Recherche de mises à jour…", "Getting your logbook ready…": "Préparation du carnet de vol…", "Ready": "Prêt", "Landing analysis · Flight tracking": "Analyse d'atterrissage · Suivi de vol"});
Object.assign(I18N.es, {"Layers": "Capas", "New flight": "Nuevo vuelo", "Simulator connected": "Simulador conectado", "Flare starts tracking by itself the moment you move — choose how you'd like to fly:": "Flare empieza a registrar en cuanto te mueves: ¿cómo quieres volar?", "Import the latest plan for": "Importar el último plan de", "Add your SimBrief username to import plans": "Añade tu usuario de SimBrief para importar planes", "Plan it here": "Planificar aquí", "Callsign, aircraft, airports and route": "Indicativo, avión, aeropuertos y ruta", "Just fly": "Simplemente volar", "Track the flight without a plan": "Registrar el vuelo sin plan", "Join a flight party": "Unirse a un grupo de vuelo", "Fly together using a party code": "Volar juntos con un código", "Importing from SimBrief…": "Importando desde SimBrief…", "You've joined": "Te has unido a", "Plan your flight": "Planifica tu vuelo", "Start flight": "Iniciar vuelo", "Back": "Atrás", "Your flight": "Tu vuelo", "Free flight": "Vuelo libre", "Tracking without a plan": "Registro sin plan", "To go": "Restante", "Time to go": "Tiempo restante", "Descend": "Descender", "Add a plan": "Añadir un plan", "End flight": "Terminar vuelo", "Minimise": "Minimizar", "Waiting for the simulator — your flight is logged automatically from block-off to block-on.": "Esperando al simulador: tu vuelo se registra automáticamente de calzos fuera a calzos dentro.", "Divert to which airport? (ICAO)": "¿Desviar a qué aeropuerto? (OACI)", "End this flight? Flare clears the plan; anything already flown is still logged.": "¿Terminar este vuelo? Flare borra el plan; lo ya volado sigue registrado.", "Launching…": "Iniciando…", "Checking for updates…": "Buscando actualizaciones…", "Getting your logbook ready…": "Preparando tu bitácora…", "Ready": "Listo", "Landing analysis · Flight tracking": "Análisis de aterrizaje · Seguimiento de vuelo"});
Object.assign(I18N.de, { "All traffic trails": "Alle Verkehrsspuren", "Cancel flight": "Flug abbrechen", "Cancel this flight? Flare clears the plan.": "Diesen Flug abbrechen? Flare löscht den Plan." });
Object.assign(I18N.fr, { "All traffic trails": "Toutes les traînées du trafic", "Cancel flight": "Annuler le vol", "Cancel this flight? Flare clears the plan.": "Annuler ce vol ? Flare efface le plan." });
Object.assign(I18N.es, { "All traffic trails": "Todas las estelas del tráfico", "Cancel flight": "Cancelar vuelo", "Cancel this flight? Flare clears the plan.": "¿Cancelar este vuelo? Flare borra el plan." });
Object.assign(I18N.de, { "📅 Events": "📅 Events", "VATSIM events": "VATSIM-Events", "What's on across the network — times are shown in your local time.": "Was im Netzwerk los ist — Zeiten in deiner Ortszeit.", "Live now": "Jetzt live", "Next 24 hours": "Nächste 24 Stunden", "This week": "Diese Woche", "All upcoming": "Alle kommenden", "Search": "Suche", "Event, airport (EGLL) or division": "Event, Flughafen (EGLL) oder Division", "ends in": "endet in", "Starts in": "Beginnt in", "days": "Tagen", "On your route": "Auf deiner Route", "Show on the map": "Auf der Karte zeigen", "Fly this": "Fliegen", "Event details": "Event-Details", "Fly to this event": "Zu diesem Event fliegen", "No events are live right now.": "Gerade sind keine Events live.", "No events found.": "Keine Events gefunden.", "Couldn't load VATSIM events": "VATSIM-Events konnten nicht geladen werden" });
Object.assign(I18N.fr, { "📅 Events": "📅 Événements", "VATSIM events": "Événements VATSIM", "What's on across the network — times are shown in your local time.": "Ce qui se passe sur le réseau — heures affichées en heure locale.", "Live now": "En direct", "Next 24 hours": "Prochaines 24 h", "This week": "Cette semaine", "All upcoming": "Tous à venir", "Search": "Rechercher", "Event, airport (EGLL) or division": "Événement, aéroport (EGLL) ou division", "ends in": "se termine dans", "Starts in": "Commence dans", "days": "jours", "On your route": "Sur votre route", "Show on the map": "Voir sur la carte", "Fly this": "Voler", "Event details": "Détails", "Fly to this event": "Voler vers cet événement", "No events are live right now.": "Aucun événement en direct pour le moment.", "No events found.": "Aucun événement trouvé.", "Couldn't load VATSIM events": "Impossible de charger les événements VATSIM" });
Object.assign(I18N.es, { "📅 Events": "📅 Eventos", "VATSIM events": "Eventos de VATSIM", "What's on across the network — times are shown in your local time.": "Lo que pasa en la red — horas en tu hora local.", "Live now": "En directo", "Next 24 hours": "Próximas 24 horas", "This week": "Esta semana", "All upcoming": "Todos los próximos", "Search": "Buscar", "Event, airport (EGLL) or division": "Evento, aeropuerto (EGLL) o división", "ends in": "termina en", "Starts in": "Empieza en", "days": "días", "On your route": "En tu ruta", "Show on the map": "Ver en el mapa", "Fly this": "Volar", "Event details": "Detalles", "Fly to this event": "Volar a este evento", "No events are live right now.": "No hay eventos en directo ahora.", "No events found.": "No se encontraron eventos.", "Couldn't load VATSIM events": "No se pudieron cargar los eventos de VATSIM" });
Object.assign(I18N.de, { "STAR transition": "STAR-Übergang", "Approach transition (VIA)": "Anflugübergang (VIA)", "Departure & arrival": "Abflug & Ankunft", "Arrival": "Ankunft", "VIA": "VIA", "from route": "aus der Route", "Change these under Set up your flight below.": "Ändern unten unter „Flug einrichten“.", "That doesn't look like a VIA (e.g. BIG)": "Das sieht nicht nach einem VIA aus (z. B. BIG)", "TRANS": "TRANS", "That doesn't look like a TRANS (e.g. ALESO)": "Das sieht nicht nach einem TRANS aus (z. B. ALESO)" });
Object.assign(I18N.fr, { "STAR transition": "Transition de STAR", "Approach transition (VIA)": "Transition d'approche (VIA)", "Departure & arrival": "Départ et arrivée", "Arrival": "Arrivée", "VIA": "VIA", "from route": "d'après la route", "Change these under Set up your flight below.": "Modifiez-les plus bas dans « Configurer votre vol ».", "That doesn't look like a VIA (e.g. BIG)": "Ce n'est pas un VIA valide (ex. BIG)", "TRANS": "TRANS", "That doesn't look like a TRANS (e.g. ALESO)": "Ce n'est pas un TRANS valide (ex. ALESO)" });
Object.assign(I18N.es, { "STAR transition": "Transición de STAR", "Approach transition (VIA)": "Transición de aproximación (VIA)", "Departure & arrival": "Salida y llegada", "Arrival": "Llegada", "VIA": "VIA", "from route": "de la ruta", "Change these under Set up your flight below.": "Cámbialos abajo en «Configura tu vuelo».", "That doesn't look like a VIA (e.g. BIG)": "Eso no parece un VIA (p. ej. BIG)", "TRANS": "TRANS", "That doesn't look like a TRANS (e.g. ALESO)": "Eso no parece un TRANS (p. ej. ALESO)" });
// taxi route on the map
Object.assign(I18N.de, { "Holding point": "Haltepunkt", "click to hold here": "anklicken, um hier zu halten", "Taxi route": "Rollweg", "Click the taxiway letters, or type e.g. S D T A V hold W3": "Rollwege anklicken oder eintippen, z. B. S D T A V hold W3", "Remove the last taxiway": "Letzten Rollweg entfernen", "Clear": "Löschen", "Hold": "Halt", "click to add to your taxi route": "anklicken, um ihn zum Rollweg hinzuzufügen",
  "No taxiways here yet: zoom in on the airport so Flare can load its layout": "Hier sind noch keine Rollwege: zoome auf den Flughafen, damit Flare den Plan laden kann", "Type or click the taxiways ATC gave you, e.g. S D T A V hold W3": "Tippe oder klicke die Rollwege von ATC, z. B. S D T A V hold W3", "You're too far from a taxiway to start the route": "Du bist zu weit von einem Rollweg entfernt, um die Route zu beginnen" });
Object.assign(I18N.fr, { "Holding point": "Point d'arrêt", "click to hold here": "cliquez pour vous arrêter ici", "Taxi route": "Roulage", "Click the taxiway letters, or type e.g. S D T A V hold W3": "Cliquez les taxiways ou tapez, ex. S D T A V hold W3", "Remove the last taxiway": "Retirer le dernier taxiway", "Clear": "Effacer", "Hold": "Arrêt", "click to add to your taxi route": "cliquez pour l'ajouter à votre roulage",
  "No taxiways here yet: zoom in on the airport so Flare can load its layout": "Pas encore de taxiways ici : zoomez sur l'aéroport pour que Flare charge son plan", "Type or click the taxiways ATC gave you, e.g. S D T A V hold W3": "Tapez ou cliquez les taxiways donnés par l'ATC, ex. S D T A V hold W3", "You're too far from a taxiway to start the route": "Vous êtes trop loin d'un taxiway pour commencer le roulage" });
Object.assign(I18N.es, { "Holding point": "Punto de espera", "click to hold here": "haz clic para esperar aquí", "Taxi route": "Rodaje", "Click the taxiway letters, or type e.g. S D T A V hold W3": "Haz clic en las calles de rodaje o escribe, p. ej. S D T A V hold W3", "Remove the last taxiway": "Quitar la última calle", "Clear": "Borrar", "Hold": "Espera", "click to add to your taxi route": "haz clic para añadirla a tu rodaje",
  "No taxiways here yet: zoom in on the airport so Flare can load its layout": "Aún no hay calles de rodaje: acerca el mapa al aeropuerto para que Flare cargue su plano", "Type or click the taxiways ATC gave you, e.g. S D T A V hold W3": "Escribe o haz clic en las calles que te dio ATC, p. ej. S D T A V hold W3", "You're too far from a taxiway to start the route": "Estás demasiado lejos de una calle de rodaje para empezar" });
I18N_RX.de.push([/^Taxiway (.+) isn't on Flare's map of this airport$/, "Rollweg $1 ist nicht auf Flares Plan dieses Flughafens"], [/^Flare can't find a way along (.+) from here$/, "Flare findet von hier keinen Weg über $1"], [/^Taxiway (.+) doesn't reach runway (.+)$/, "Rollweg $1 führt nicht zur Piste $2"]);
I18N_RX.fr.push([/^Taxiway (.+) isn't on Flare's map of this airport$/, "Le taxiway $1 n'est pas sur le plan de cet aéroport"], [/^Flare can't find a way along (.+) from here$/, "Flare ne trouve pas de chemin par $1 d'ici"], [/^Taxiway (.+) doesn't reach runway (.+)$/, "Le taxiway $1 ne mène pas à la piste $2"]);
I18N_RX.es.push([/^Taxiway (.+) isn't on Flare's map of this airport$/, "La calle $1 no está en el plano de este aeropuerto"], [/^Flare can't find a way along (.+) from here$/, "Flare no encuentra un camino por $1 desde aquí"], [/^Taxiway (.+) doesn't reach runway (.+)$/, "La calle $1 no llega a la pista $2"]);
// ATC on your route
Object.assign(I18N.de, { "Tower area (approximate)": "Turmbereich (ungefähr)", "ATC on your route": "ATC auf deiner Route", "En route": "Unterwegs", "Arrival": "Ankunft", "Now": "Jetzt", "Passed": "Vorbei", "Next": "Als Nächstes", "online": "online",
  "No controllers online along your route right now.": "Gerade sind keine Lotsen entlang deiner Route online.", "Plan a flight to see the ATC on your route": "Plane einen Flug, um die ATC auf deiner Route zu sehen", "Your plan has no route to follow": "Dein Plan hat keine Route" });
Object.assign(I18N.fr, { "Tower area (approximate)": "Zone de la tour (approximative)", "ATC on your route": "ATC sur votre route", "En route": "En route", "Arrival": "Arrivée", "Now": "Maintenant", "Passed": "Passé", "Next": "Suivant", "online": "en ligne",
  "No controllers online along your route right now.": "Aucun contrôleur en ligne sur votre route pour l'instant.", "Plan a flight to see the ATC on your route": "Planifiez un vol pour voir l'ATC sur votre route", "Your plan has no route to follow": "Votre plan n'a pas de route" });
Object.assign(I18N.es, { "Tower area (approximate)": "Zona de torre (aproximada)", "ATC on your route": "ATC en tu ruta", "En route": "En ruta", "Arrival": "Llegada", "Now": "Ahora", "Passed": "Pasado", "Next": "Siguiente", "online": "en línea",
  "No controllers online along your route right now.": "No hay controladores en línea en tu ruta ahora mismo.", "Plan a flight to see the ATC on your route": "Planifica un vuelo para ver el ATC en tu ruta", "Your plan has no route to follow": "Tu plan no tiene ruta" });
I18N_RX.de.push([/^Holding point (.+) isn't on taxiway (.+)$/, "Haltepunkt $1 liegt nicht am Rollweg $2"]);
I18N_RX.fr.push([/^Holding point (.+) isn't on taxiway (.+)$/, "Le point d'arrêt $1 n'est pas sur le taxiway $2"]);
I18N_RX.es.push([/^Holding point (.+) isn't on taxiway (.+)$/, "El punto de espera $1 no está en la calle $2"]);
// You on VATSIM and the ATIS
Object.assign(I18N.de, { "ATIS": "ATIS", "landing": "Landung", "departing": "Abflug", "Squawk": "Squawk", "assigned": "zugewiesen", "Not on VATSIM": "Nicht bei VATSIM",
  "Filed plan differs": "Aufgegebener Plan weicht ab", "Looking for you on the network…": "Suche dich im Netzwerk…", "Not connected": "Nicht verbunden",
  "Flare can't see your CID on VATSIM yet: it shows here a few seconds after you connect or prefile.": "Flare sieht deine CID noch nicht bei VATSIM: Sie erscheint hier ein paar Sekunden, nachdem du dich verbindest oder einen Plan aufgibst.",
  "Add your VATSIM CID in Settings so Flare can find your prefile too. Until then it looks for your callsign and your aircraft's position.": "Trag deine VATSIM-CID in den Einstellungen ein, damit Flare auch deinen aufgegebenen Plan findet. Bis dahin sucht Flare nach deinem Rufzeichen und der Position deines Flugzeugs.",
  "Connected as": "Verbunden als", "Flight plan received for": "Flugplan erhalten für", "Filed": "Aufgegeben", "rev.": "Rev.",
  "Set your transponder to the code ATC assigned:": "Stell deinen Transponder auf den von ATC zugewiesenen Code:", "Your filed plan differs from your plan in Flare:": "Dein aufgegebener Plan weicht von deinem Plan in Flare ab:",
  "Destination": "Ziel", "Cruise level": "Reiseflughöhe", "not filed": "nicht aufgegeben", "only filed": "nur aufgegeben", "filed": "aufgegeben", "planned": "geplant",
  "Your filed plan matches your plan in Flare.": "Dein aufgegebener Plan stimmt mit deinem Plan in Flare überein.", "Departing": "Abflug", "Runways not found in the ATIS": "Keine Pisten im ATIS gefunden",
  "approach": "Anflug", "Full ATIS": "Ganzes ATIS", "New ATIS": "Neues ATIS", "information": "Information", "is current": "ist aktuell", "was": "vorher", "Flown on": "Geflogen bei", "as": "als",
  "Your VATSIM CID": "Deine VATSIM-CID",
  "With your CID, Flare finds you on VATSIM: it checks your prefile and filed plan against your plan, shows the squawk ATC gave you, and marks flights flown online in your logbook. Without it, Flare looks for your callsign and your aircraft's position.": "Mit deiner CID findet Flare dich bei VATSIM: Es vergleicht deinen aufgegebenen Plan mit deinem Plan, zeigt den Squawk, den ATC dir gegeben hat, und markiert online geflogene Flüge im Flugbuch. Ohne sie sucht Flare nach deinem Rufzeichen und der Position deines Flugzeugs." });
Object.assign(I18N.fr, { "ATIS": "ATIS", "landing": "atterrissage", "departing": "décollage", "Squawk": "Transpondeur", "assigned": "assigné", "Not on VATSIM": "Pas sur VATSIM",
  "Filed plan differs": "Le plan déposé diffère", "Looking for you on the network…": "Recherche sur le réseau…", "Not connected": "Non connecté",
  "Flare can't see your CID on VATSIM yet: it shows here a few seconds after you connect or prefile.": "Flare ne voit pas encore votre CID sur VATSIM : il apparaît ici quelques secondes après votre connexion ou votre dépôt de plan.",
  "Add your VATSIM CID in Settings so Flare can find your prefile too. Until then it looks for your callsign and your aircraft's position.": "Ajoutez votre CID VATSIM dans les Réglages pour que Flare trouve aussi votre plan déposé. En attendant, il cherche votre indicatif et la position de votre avion.",
  "Connected as": "Connecté en tant que", "Flight plan received for": "Plan de vol reçu pour", "Filed": "Déposé", "rev.": "rév.",
  "Set your transponder to the code ATC assigned:": "Réglez votre transpondeur sur le code assigné par l'ATC :", "Your filed plan differs from your plan in Flare:": "Votre plan déposé diffère de votre plan dans Flare :",
  "Destination": "Destination", "Cruise level": "Niveau de croisière", "not filed": "non déposé", "only filed": "seulement déposé", "filed": "déposé", "planned": "prévu",
  "Your filed plan matches your plan in Flare.": "Votre plan déposé correspond à votre plan dans Flare.", "Departing": "Décollage", "Runways not found in the ATIS": "Pistes introuvables dans l'ATIS",
  "approach": "approche", "Full ATIS": "ATIS complet", "New ATIS": "Nouvel ATIS", "information": "information", "is current": "en vigueur", "was": "avant", "Flown on": "Volé sur", "as": "en tant que",
  "Your VATSIM CID": "Votre CID VATSIM",
  "With your CID, Flare finds you on VATSIM: it checks your prefile and filed plan against your plan, shows the squawk ATC gave you, and marks flights flown online in your logbook. Without it, Flare looks for your callsign and your aircraft's position.": "Avec votre CID, Flare vous trouve sur VATSIM : il compare votre plan déposé à votre plan, affiche le code transpondeur donné par l'ATC et marque les vols effectués en ligne dans votre carnet. Sans lui, Flare cherche votre indicatif et la position de votre avion." });
Object.assign(I18N.es, { "ATIS": "ATIS", "landing": "aterrizaje", "departing": "despegue", "Squawk": "Squawk", "assigned": "asignado", "Not on VATSIM": "No estás en VATSIM",
  "Filed plan differs": "El plan presentado es distinto", "Looking for you on the network…": "Buscándote en la red…", "Not connected": "No conectado",
  "Flare can't see your CID on VATSIM yet: it shows here a few seconds after you connect or prefile.": "Flare aún no ve tu CID en VATSIM: aparece aquí unos segundos después de conectarte o presentar el plan.",
  "Add your VATSIM CID in Settings so Flare can find your prefile too. Until then it looks for your callsign and your aircraft's position.": "Añade tu CID de VATSIM en Ajustes para que Flare encuentre también tu plan presentado. Mientras tanto busca tu indicativo y la posición de tu avión.",
  "Connected as": "Conectado como", "Flight plan received for": "Plan de vuelo recibido para", "Filed": "Presentado", "rev.": "rev.",
  "Set your transponder to the code ATC assigned:": "Pon el transpondedor en el código que te asignó ATC:", "Your filed plan differs from your plan in Flare:": "Tu plan presentado es distinto de tu plan en Flare:",
  "Destination": "Destino", "Cruise level": "Nivel de crucero", "not filed": "no presentado", "only filed": "solo presentado", "filed": "presentado", "planned": "previsto",
  "Your filed plan matches your plan in Flare.": "Tu plan presentado coincide con tu plan en Flare.", "Departing": "Despegue", "Runways not found in the ATIS": "No se encontraron pistas en el ATIS",
  "approach": "aproximación", "Full ATIS": "ATIS completo", "New ATIS": "Nuevo ATIS", "information": "información", "is current": "en vigor", "was": "antes", "Flown on": "Volado en", "as": "como",
  "Your VATSIM CID": "Tu CID de VATSIM",
  "With your CID, Flare finds you on VATSIM: it checks your prefile and filed plan against your plan, shows the squawk ATC gave you, and marks flights flown online in your logbook. Without it, Flare looks for your callsign and your aircraft's position.": "Con tu CID, Flare te encuentra en VATSIM: compara tu plan presentado con tu plan, muestra el squawk que te dio ATC y marca en el libro de vuelo los vuelos hechos en línea. Sin él, Flare busca tu indicativo y la posición de tu avión." });
// Airports on the map
Object.assign(I18N.de, { "Locals": "Lokal", "Prefiles": "Vorab aufgegeben", "Arrivals": "Ankünfte", "Landed": "Gelandet", "No flight plan": "Kein Flugplan", "to": "nach", "from": "von" });
Object.assign(I18N.fr, { "Locals": "Locaux", "Prefiles": "Plans déposés", "Arrivals": "Arrivées", "Landed": "Posés", "No flight plan": "Pas de plan de vol", "to": "vers", "from": "de" });
Object.assign(I18N.es, { "Locals": "Locales", "Prefiles": "Planes presentados", "Arrivals": "Llegadas", "Landed": "Aterrizados", "No flight plan": "Sin plan de vuelo", "to": "a", "from": "de" });
// Block times on the flight card
Object.assign(I18N.de, { "Off blocks": "Off-Block", "On blocks": "On-Block", "est": "ca.", "Scheduled": "Geplant", "Early": "Früh" });
Object.assign(I18N.fr, { "Off blocks": "Départ cales", "On blocks": "Arrivée cales", "est": "est.", "Scheduled": "Prévu", "Early": "En avance" });
Object.assign(I18N.es, { "Off blocks": "Fuera calzos", "On blocks": "En calzos", "est": "est.", "Scheduled": "Programado", "Early": "Adelantado" });
// Flare's own title bar
Object.assign(I18N.de, { "Window": "Fenster", "Use Flare's own title bar (window buttons in Flare's top bar)": "Flares eigene Titelleiste verwenden (Fensterknöpfe in Flares oberer Leiste)",
  "Turn this off to get the standard Windows title bar back. Restart Flare to apply the change.": "Schalte das aus, um die normale Windows-Titelleiste zurückzubekommen. Starte Flare neu, damit es wirkt.",
  "Minimise": "Minimieren", "Maximise": "Maximieren" });
Object.assign(I18N.fr, { "Window": "Fenêtre", "Use Flare's own title bar (window buttons in Flare's top bar)": "Utiliser la barre de titre de Flare (boutons de la fenêtre dans la barre du haut de Flare)",
  "Turn this off to get the standard Windows title bar back. Restart Flare to apply the change.": "Désactivez pour retrouver la barre de titre Windows standard. Redémarrez Flare pour appliquer le changement.",
  "Minimise": "Réduire", "Maximise": "Agrandir" });
Object.assign(I18N.es, { "Window": "Ventana", "Use Flare's own title bar (window buttons in Flare's top bar)": "Usar la barra de título de Flare (botones de la ventana en la barra superior de Flare)",
  "Turn this off to get the standard Windows title bar back. Restart Flare to apply the change.": "Desactívalo para recuperar la barra de título normal de Windows. Reinicia Flare para aplicar el cambio.",
  "Minimise": "Minimizar", "Maximise": "Maximizar" });
Object.assign(I18N.de, { "Scheduled times (UTC)": "Geplante Zeiten (UTC)", "Set scheduled times": "Geplante Zeiten festlegen", "add": "hinzufügen", "Type times as HH:MM (UTC), e.g. 16:30": "Zeiten als HH:MM (UTC) eingeben, z. B. 16:30" });
Object.assign(I18N.fr, { "Scheduled times (UTC)": "Horaires prévus (UTC)", "Set scheduled times": "Définir les horaires prévus", "add": "ajouter", "Type times as HH:MM (UTC), e.g. 16:30": "Saisissez les heures au format HH:MM (UTC), ex. 16:30" });
Object.assign(I18N.es, { "Scheduled times (UTC)": "Horarios previstos (UTC)", "Set scheduled times": "Fijar horarios previstos", "add": "añadir", "Type times as HH:MM (UTC), e.g. 16:30": "Escribe las horas como HH:MM (UTC), p. ej. 16:30" });
Object.assign(I18N.de, { "Cancel": "Abbrechen" }); Object.assign(I18N.fr, { "Cancel": "Annuler" }); Object.assign(I18N.es, { "Cancel": "Cancelar" });
// Units
Object.assign(I18N.de, { "Units": "Einheiten", "Automatic (Flare in lb, plans in their own units)": "Automatisch (Flare in lb, Pläne in ihren eigenen Einheiten)", "Metric (kg)": "Metrisch (kg)", "Imperial (lb)": "Imperial (lb)",
  "Fuel and weights everywhere in Flare: the logbook, flight reports, the EFB and the map. Altitudes, distances and speeds stay in feet, nautical miles and knots, as in the cockpit.": "Treibstoff und Gewichte überall in Flare: Flugbuch, Flugberichte, EFB und Karte. Höhen, Strecken und Geschwindigkeiten bleiben in Fuß, Seemeilen und Knoten, wie im Cockpit." });
Object.assign(I18N.fr, { "Units": "Unités", "Automatic (Flare in lb, plans in their own units)": "Automatique (Flare en lb, plans dans leurs propres unités)", "Metric (kg)": "Métrique (kg)", "Imperial (lb)": "Impérial (lb)",
  "Fuel and weights everywhere in Flare: the logbook, flight reports, the EFB and the map. Altitudes, distances and speeds stay in feet, nautical miles and knots, as in the cockpit.": "Carburant et masses partout dans Flare : carnet de vol, rapports de vol, EFB et carte. Altitudes, distances et vitesses restent en pieds, milles nautiques et nœuds, comme dans le cockpit." });
Object.assign(I18N.es, { "Units": "Unidades", "Automatic (Flare in lb, plans in their own units)": "Automático (Flare en lb, planes en sus propias unidades)", "Metric (kg)": "Métrico (kg)", "Imperial (lb)": "Imperial (lb)",
  "Fuel and weights everywhere in Flare: the logbook, flight reports, the EFB and the map. Altitudes, distances and speeds stay in feet, nautical miles and knots, as in the cockpit.": "Combustible y pesos en todo Flare: libro de vuelo, informes de vuelo, EFB y mapa. Altitudes, distancias y velocidades siguen en pies, millas náuticas y nudos, como en la cabina." });
Object.assign(I18N.de, { "Loading airport layout…": "Flughafenplan wird geladen…", "Airport layout unavailable right now, trying again shortly": "Flughafenplan gerade nicht verfügbar, neuer Versuch gleich" });
Object.assign(I18N.fr, { "Loading airport layout…": "Chargement du plan de l'aéroport…", "Airport layout unavailable right now, trying again shortly": "Plan de l'aéroport indisponible pour l'instant, nouvel essai sous peu" });
Object.assign(I18N.es, { "Loading airport layout…": "Cargando el plano del aeropuerto…", "Airport layout unavailable right now, trying again shortly": "Plano del aeropuerto no disponible ahora, se reintentará en breve" });
// Friends page
Object.assign(I18N.de, { "Add each other's Flare ID to see each other's flights, landings and departures.": "Fügt gegenseitig eure Flare-IDs hinzu, um eure Flüge, Landungen und Starts zu sehen.",
  "Your Flare ID": "Deine Flare-ID", "Give this to friends so they can add you.": "Gib sie Freunden, damit sie dich hinzufügen können.",
  "Your friends": "Deine Freunde", "← Friends": "← Freunde", "Added you": "Haben dich hinzugefügt", "Add back": "Zurück hinzufügen",
  "add them back to see each other's flights": "füge sie hinzu, um gegenseitig eure Flüge zu sehen", "flying now": "fliegt gerade",
  "Can't check right now": "Gerade nicht prüfbar", "Waiting for them to add you back": "Wartet darauf, dass er/sie dich hinzufügt",
  "Doesn't share their flights": "Teilt keine Flüge", "View flights": "Flüge ansehen",
  "No friends yet. Add a friend's Flare ID above — once they add yours too, you can see each other's flights.": "Noch keine Freunde. Füge oben die Flare-ID eines Freundes hinzu – sobald er/sie deine auch hinzufügt, seht ihr eure Flüge.",
  "Remove this friend?": "Diesen Freund entfernen?", "Avg landing": "Ø Landung", "Smoothest": "Weichste", "Date": "Datum", "Route": "Route", "Aircraft": "Flugzeug",
  "Block": "Block", "Distance": "Strecke", "Landing": "Landung", "Grade": "Note", "Flights": "Flüge", "Flight": "Flug", "Friend": "Freund",
  "No flights shared yet.": "Noch keine Flüge geteilt.", "A Flare ID has 8 digits.": "Eine Flare-ID hat 8 Ziffern.", "That's your own Flare ID.": "Das ist deine eigene Flare-ID.",
  "Stop sharing your flights with friends? What you've shared so far is removed.": "Deine Flüge nicht mehr mit Freunden teilen? Bisher Geteiltes wird entfernt.",
  "You can only see the flights of friends who have added you back": "Du siehst nur die Flüge von Freunden, die dich auch hinzugefügt haben",
  "This friend doesn't share their flights": "Dieser Freund teilt seine Flüge nicht", "That flight isn't shared any more": "Dieser Flug wird nicht mehr geteilt" });
Object.assign(I18N.fr, { "Add each other's Flare ID to see each other's flights, landings and departures.": "Ajoutez mutuellement vos ID Flare pour voir vos vols, atterrissages et décollages.",
  "Your Flare ID": "Votre ID Flare", "Give this to friends so they can add you.": "Donnez-le à vos amis pour qu'ils vous ajoutent.",
  "Your friends": "Vos amis", "← Friends": "← Amis", "Added you": "Vous ont ajouté", "Add back": "Ajouter aussi",
  "add them back to see each other's flights": "ajoutez-le pour voir vos vols mutuellement", "flying now": "en vol",
  "Can't check right now": "Vérification impossible pour l'instant", "Waiting for them to add you back": "En attente de son ajout",
  "Doesn't share their flights": "Ne partage pas ses vols", "View flights": "Voir les vols",
  "No friends yet. Add a friend's Flare ID above — once they add yours too, you can see each other's flights.": "Pas encore d'amis. Ajoutez l'ID Flare d'un ami ci-dessus — dès qu'il ajoute le vôtre, vous voyez vos vols mutuellement.",
  "Remove this friend?": "Retirer cet ami ?", "Smoothest": "Le plus doux", "Date": "Date", "Route": "Route", "Aircraft": "Avion",
  "Block": "Bloc", "Distance": "Distance", "Landing": "Atterrissage", "Departure": "Décollage", "Grade": "Note", "Flights": "Vols", "Flight": "Vol", "Friend": "Ami",
  "No flights shared yet.": "Aucun vol partagé pour l'instant.", "A Flare ID has 8 digits.": "Un ID Flare compte 8 chiffres.", "That's your own Flare ID.": "C'est votre propre ID Flare.",
  "Stop sharing your flights with friends? What you've shared so far is removed.": "Arrêter de partager vos vols avec vos amis ? Ce qui a été partagé est supprimé.",
  "You can only see the flights of friends who have added you back": "Vous ne voyez que les vols des amis qui vous ont aussi ajouté",
  "This friend doesn't share their flights": "Cet ami ne partage pas ses vols", "That flight isn't shared any more": "Ce vol n'est plus partagé" });
Object.assign(I18N.es, { "Add each other's Flare ID to see each other's flights, landings and departures.": "Añadid mutuamente vuestros ID de Flare para ver vuestros vuelos, aterrizajes y despegues.",
  "Your Flare ID": "Tu ID de Flare", "Give this to friends so they can add you.": "Dáselo a tus amigos para que te añadan.",
  "Your friends": "Tus amigos", "← Friends": "← Amigos", "Added you": "Te han añadido", "Add back": "Añadir también",
  "add them back to see each other's flights": "añádelo para ver vuestros vuelos", "flying now": "volando ahora",
  "Can't check right now": "No se puede comprobar ahora", "Waiting for them to add you back": "Esperando a que te añada",
  "Doesn't share their flights": "No comparte sus vuelos", "View flights": "Ver vuelos",
  "No friends yet. Add a friend's Flare ID above — once they add yours too, you can see each other's flights.": "Aún no tienes amigos. Añade arriba el ID de Flare de un amigo: cuando añada el tuyo, veréis vuestros vuelos.",
  "Remove this friend?": "¿Quitar a este amigo?", "Avg landing": "Aterrizaje medio", "Smoothest": "Más suave", "Date": "Fecha", "Route": "Ruta", "Aircraft": "Avión",
  "Block": "Calzos", "Distance": "Distancia", "Landing": "Aterrizaje", "Departure": "Despegue", "Grade": "Nota", "Flights": "Vuelos", "Flight": "Vuelo", "Friend": "Amigo",
  "No flights shared yet.": "Aún no hay vuelos compartidos.", "A Flare ID has 8 digits.": "Un ID de Flare tiene 8 dígitos.", "That's your own Flare ID.": "Ese es tu propio ID de Flare.",
  "Stop sharing your flights with friends? What you've shared so far is removed.": "¿Dejar de compartir tus vuelos con amigos? Lo compartido hasta ahora se elimina.",
  "You can only see the flights of friends who have added you back": "Solo puedes ver los vuelos de amigos que también te han añadido",
  "This friend doesn't share their flights": "Este amigo no comparte sus vuelos", "That flight isn't shared any more": "Ese vuelo ya no se comparte" });
// Friends page, redesigned; notes as remarks
Object.assign(I18N.de, { "👥 Friends": "👥 Freunde", "Fly together, compare landings": "Gemeinsam fliegen, Landungen vergleichen", "Add a friend by their Flare ID": "Freund per Flare-ID hinzufügen",
  "Share my flights": "Meine Flüge teilen", "Friends who've added you back see your flights and reports": "Freunde, die dich auch hinzugefügt haben, sehen deine Flüge und Berichte",
  "Share notes as remarks": "Notizen als Bemerkungen teilen", "Your flight notes show on your flights for friends": "Deine Flugnotizen erscheinen für Freunde bei deinen Flügen",
  "Search friends": "Freunde suchen", "No friends yet": "Noch keine Freunde", "Pending": "Ausstehend", "Private": "Privat", "Offline": "Offline",
  "last flight": "letzter Flug", "No friends match your search.": "Keine Freunde passen zu deiner Suche.", "Pilot remarks": "Bemerkungen des Piloten", "Copied!": "Kopiert!" });
Object.assign(I18N.fr, { "👥 Friends": "👥 Amis", "Fly together, compare landings": "Volez ensemble, comparez vos atterrissages", "Add a friend by their Flare ID": "Ajouter un ami avec son ID Flare",
  "Share my flights": "Partager mes vols", "Friends who've added you back see your flights and reports": "Les amis qui vous ont aussi ajouté voient vos vols et rapports",
  "Share notes as remarks": "Partager mes notes en remarques", "Your flight notes show on your flights for friends": "Vos notes de vol apparaissent sur vos vols pour vos amis",
  "Search friends": "Rechercher des amis", "No friends yet": "Pas encore d'amis", "Pending": "En attente", "Private": "Privé", "Offline": "Hors ligne",
  "last flight": "dernier vol", "No friends match your search.": "Aucun ami ne correspond à votre recherche.", "Pilot remarks": "Remarques du pilote", "Copied!": "Copié !" });
Object.assign(I18N.es, { "👥 Friends": "👥 Amigos", "Fly together, compare landings": "Volad juntos, comparad aterrizajes", "Add a friend by their Flare ID": "Añadir un amigo por su ID de Flare",
  "Share my flights": "Compartir mis vuelos", "Friends who've added you back see your flights and reports": "Los amigos que también te han añadido ven tus vuelos e informes",
  "Share notes as remarks": "Compartir notas como observaciones", "Your flight notes show on your flights for friends": "Tus notas de vuelo aparecen en tus vuelos para tus amigos",
  "Search friends": "Buscar amigos", "No friends yet": "Aún no tienes amigos", "Pending": "Pendiente", "Private": "Privado",
  "last flight": "último vuelo", "No friends match your search.": "Ningún amigo coincide con tu búsqueda.", "Pilot remarks": "Observaciones del piloto", "Copied!": "¡Copiado!" });
// friend notifications
Object.assign(I18N.de, { "New friend request": "Neue Freundschaftsanfrage", "New friend": "Neuer Freund", "new friend request": "neue Freundschaftsanfrage",
  "new friend requests": "neue Freundschaftsanfragen", "Ignore": "Ignorieren", "View": "Ansehen",
  "added you as a friend. Add them back to see each other's flights.": "hat dich als Freund hinzugefügt. Füge ihn/sie hinzu, um eure Flüge zu sehen.",
  "added you back. You can now see each other's flights.": "hat dich auch hinzugefügt. Ihr könnt jetzt eure Flüge sehen." });
Object.assign(I18N.fr, { "New friend request": "Nouvelle demande d'ami", "New friend": "Nouvel ami", "new friend request": "nouvelle demande d'ami",
  "new friend requests": "nouvelles demandes d'ami", "Ignore": "Ignorer", "View": "Voir",
  "added you as a friend. Add them back to see each other's flights.": "vous a ajouté en ami. Ajoutez-le pour voir vos vols mutuellement.",
  "added you back. You can now see each other's flights.": "vous a ajouté aussi. Vous pouvez maintenant voir vos vols mutuellement." });
Object.assign(I18N.es, { "New friend request": "Nueva solicitud de amistad", "New friend": "Nuevo amigo", "new friend request": "nueva solicitud de amistad",
  "new friend requests": "nuevas solicitudes de amistad", "Ignore": "Ignorar", "View": "Ver",
  "added you as a friend. Add them back to see each other's flights.": "te ha añadido como amigo. Añádelo para ver vuestros vuelos.",
  "added you back. You can now see each other's flights.": "también te ha añadido. Ya podéis ver vuestros vuelos." });
// map: Friends flying
Object.assign(I18N.de, { "Friend flying": "Freund in der Luft", "Friends flying": "Freunde in der Luft", "No friends flying": "Keine Freunde in der Luft",
  "None of your friends are flying right now.": "Gerade fliegt keiner deiner Freunde.", "On ground": "Am Boden", "Following": "Folge", "Stop": "Stopp",
  "Show on map": "Auf der Karte zeigen", "📍 Show on map": "📍 Auf der Karte zeigen", "Their flights": "Seine/ihre Flüge",
  "more friend is online on a network layer that's turned off.": "weiterer Freund ist auf einer ausgeblendeten Netzwerkebene online.",
  "more friends are online on network layers that are turned off.": "weitere Freunde sind auf ausgeblendeten Netzwerkebenen online." });
Object.assign(I18N.fr, { "Friend flying": "Ami en vol", "Friends flying": "Amis en vol", "No friends flying": "Aucun ami en vol",
  "None of your friends are flying right now.": "Aucun de vos amis ne vole en ce moment.", "On ground": "Au sol", "Following": "Suivi de", "Stop": "Arrêter",
  "Show on map": "Voir sur la carte", "📍 Show on map": "📍 Voir sur la carte", "Their flights": "Ses vols",
  "more friend is online on a network layer that's turned off.": "autre ami est en ligne sur une couche réseau masquée.",
  "more friends are online on network layers that are turned off.": "autres amis sont en ligne sur des couches réseau masquées." });
Object.assign(I18N.es, { "Friend flying": "Amigo volando", "Friends flying": "Amigos volando", "No friends flying": "Ningún amigo volando",
  "None of your friends are flying right now.": "Ninguno de tus amigos está volando ahora.", "On ground": "En tierra", "Following": "Siguiendo a", "Stop": "Parar",
  "Show on map": "Ver en el mapa", "📍 Show on map": "📍 Ver en el mapa", "Their flights": "Sus vuelos",
  "more friend is online on a network layer that's turned off.": "amigo más está en línea en una capa de red desactivada.",
  "more friends are online on network layers that are turned off.": "amigos más están en línea en capas de red desactivadas." });
Object.assign(I18N.de, { "Edit times & fuel": "Zeiten & Treibstoff bearbeiten", "Edit times &amp; fuel": "Zeiten &amp; Treibstoff bearbeiten", "Touchdown": "Aufsetzen",
  "Fuel at off blocks": "Treibstoff bei Off-Block", "Add times": "Zeiten eintragen", "Departed from (ICAO)": "Abflughafen (ICAO)", "Enter the departure airport's ICAO code": "Gib den ICAO-Code des Abflughafens ein", "Fuel used": "Verbrauchter Treibstoff", "times entered by hand": "Zeiten von Hand eingetragen",
  "Flare didn't see all of this flight": "Flare hat diesen Flug nicht ganz gesehen",
  "If it was started late, add your off-blocks and take-off times and fuel so your hours and hangar are right.": "Wurde Flare zu spät gestartet, trage Off-Block- und Startzeit sowie Treibstoff ein, damit deine Stunden und dein Hangar stimmen.",
  "For when Flare missed part of the flight, for example because it was started after take-off. Times are local, as HH:MM; leave one blank if you don't know it.": "Für den Fall, dass Flare einen Teil des Flugs verpasst hat, z. B. weil es erst nach dem Start gestartet wurde. Ortszeit als HH:MM; leer lassen, wenn unbekannt.",
  "Enter at least when you left (off blocks or airborne) and when you arrived (touchdown or on blocks)": "Gib mindestens die Abflugzeit (Off-Block oder Start) und die Ankunftszeit (Aufsetzen oder On-Block) ein",
  "Enter the fuel used as a number": "Gib den verbrauchten Treibstoff als Zahl ein" });
Object.assign(I18N.fr, { "Edit times & fuel": "Modifier horaires et carburant", "Edit times &amp; fuel": "Modifier horaires et carburant", "Touchdown": "Toucher",
  "Fuel at off blocks": "Carburant au départ du poste", "Add times": "Ajouter les horaires", "Departed from (ICAO)": "Aéroport de départ (OACI)", "Enter the departure airport's ICAO code": "Indiquez le code OACI de l'aéroport de départ", "Fuel used": "Carburant utilisé", "times entered by hand": "horaires saisis à la main",
  "Flare didn't see all of this flight": "Flare n'a pas vu tout ce vol",
  "If it was started late, add your off-blocks and take-off times and fuel so your hours and hangar are right.": "Si Flare a été lancé en retard, ajoutez vos heures de départ du poste et de décollage ainsi que le carburant pour que vos heures et votre hangar soient justes.",
  "For when Flare missed part of the flight, for example because it was started after take-off. Times are local, as HH:MM; leave one blank if you don't know it.": "Quand Flare a manqué une partie du vol, par exemple parce qu'il a été lancé après le décollage. Heures locales, au format HH:MM ; laissez vide si vous ne savez pas.",
  "Enter at least when you left (off blocks or airborne) and when you arrived (touchdown or on blocks)": "Indiquez au moins votre départ (poste ou décollage) et votre arrivée (toucher ou poste)",
  "Enter the fuel used as a number": "Indiquez le carburant utilisé en chiffres" });
Object.assign(I18N.es, { "Edit times & fuel": "Editar horas y combustible", "Edit times &amp; fuel": "Editar horas y combustible", "Touchdown": "Toma",
  "Fuel at off blocks": "Combustible con calzos fuera", "Add times": "Añadir horas", "Departed from (ICAO)": "Aeropuerto de salida (OACI)", "Enter the departure airport's ICAO code": "Indica el código OACI del aeropuerto de salida", "Fuel used": "Combustible usado", "times entered by hand": "horas introducidas a mano",
  "Flare didn't see all of this flight": "Flare no vio todo este vuelo",
  "If it was started late, add your off-blocks and take-off times and fuel so your hours and hangar are right.": "Si se inició tarde, añade la hora de calzos fuera, la de despegue y el combustible para que tus horas y tu hangar sean correctos.",
  "For when Flare missed part of the flight, for example because it was started after take-off. Times are local, as HH:MM; leave one blank if you don't know it.": "Para cuando Flare se perdió parte del vuelo, por ejemplo porque se inició después del despegue. Horas locales, como HH:MM; deja en blanco si no la sabes.",
  "Enter at least when you left (off blocks or airborne) and when you arrived (touchdown or on blocks)": "Indica al menos la salida (calzos fuera o despegue) y la llegada (toma o calzos puestos)",
  "Enter the fuel used as a number": "Indica el combustible usado como número" });

/* logbook search, tags, trash, hold to end, moving flights (1.8) */
Object.assign(I18N.de, {
  "Trash": "Papierkorb", "Back to flights": "Zurück zu den Flügen", "Empty trash": "Papierkorb leeren", "Restore": "Wiederherstellen",
  "Delete for good": "Endgültig löschen", "The trash is empty.": "Der Papierkorb ist leer.", "day": "Tag", "days": "Tage",
  "Deleted": "Gelöscht", "What": "Was", "Kept for": "Noch", "Takeoff": "Start", "Move to trash": "In den Papierkorb",
  "Deleted flights, landings and takeoffs stay here for 30 days, then they're gone for good.": "Gelöschte Flüge, Landungen und Starts bleiben 30 Tage hier, danach sind sie endgültig weg.",
  "Delete everything in the trash for good? This can't be undone.": "Alles im Papierkorb endgültig löschen? Das lässt sich nicht rückgängig machen.",
  "Delete this for good? It can't be restored afterwards.": "Endgültig löschen? Danach lässt es sich nicht wiederherstellen.",
  "Move flight": "Flug", "Move landing": "Landung", "Move takeoff": "Start",
  "to the trash? You can restore it for 30 days. (Its landing and departure stay in the logbook.)": "in den Papierkorb verschieben? Du kannst ihn 30 Tage lang wiederherstellen. (Landung und Start bleiben im Flugbuch.)",
  "to the trash? You can restore it for 30 days.": "in den Papierkorb verschieben? Du kannst ihn 30 Tage lang wiederherstellen.",
  "No flights match your search.": "Keine Flüge passen zu deiner Suche.", "of": "von", "Tags": "Tags", "Add a tag…": "Tag hinzufügen…",
  "10 tags at most": "Höchstens 10 Tags", "Show flights with this tag": "Flüge mit diesem Tag zeigen",
  "flights between two airports, either way": "Flüge zwischen zwei Flughäfen, in beide Richtungen", "departed from": "gestartet in",
  "arrived at": "gelandet in", "from or to": "von oder nach", "type (several with commas)": "Typ (mehrere mit Kommas)",
  "registration": "Kennzeichen", "flight number": "Flugnummer", "dates": "Datum", "and": "und",
  "Anything else is searched everywhere.": "Alles andere wird überall gesucht.",
  "Hold to end": "Gedrückt halten zum Beenden", "Hold the button to cancel the flight.": "Halte die Taste gedrückt, um den Flug abzubrechen.",
  "Hold the button to end the flight. Flare logs it and clears the plan.": "Halte die Taste gedrückt, um den Flug zu beenden. Flare speichert ihn und löscht den Plan.",
  "Hold the button to end the flight. You haven't landed yet, so it won't be logged.": "Halte die Taste gedrückt, um den Flug zu beenden. Du bist noch nicht gelandet, daher wird er nicht gespeichert.",
  "Move flights to another aircraft": "Flüge auf ein anderes Flugzeug verschieben", "Move all": "Alle verschieben:", "Move": "Verschiebe",
  "selected": "ausgewählte", "Choose an aircraft…": "Flugzeug wählen…", "Add another aircraft first": "Füge zuerst ein weiteres Flugzeug hinzu",
  "Loading your hangar…": "Hangar wird geladen…", "Select to move": "Zum Verschieben auswählen", "Move all flights from": "Alle Flüge von",
  "For flights logged against the wrong aircraft: their hours, distance and count move too. Tick flights below to move only those.": "Für Flüge, die beim falschen Flugzeug gelandet sind: Stunden, Strecke und Anzahl wandern mit. Hake unten Flüge an, um nur diese zu verschieben.",
});
Object.assign(I18N.fr, {
  "Trash": "Corbeille", "Back to flights": "Retour aux vols", "Empty trash": "Vider la corbeille", "Restore": "Restaurer",
  "Delete for good": "Supprimer définitivement", "The trash is empty.": "La corbeille est vide.", "day": "jour", "days": "jours",
  "Deleted": "Supprimé", "What": "Quoi", "Kept for": "Reste", "Takeoff": "Décollage", "Move to trash": "Mettre à la corbeille",
  "Deleted flights, landings and takeoffs stay here for 30 days, then they're gone for good.": "Les vols, atterrissages et décollages supprimés restent ici 30 jours, puis disparaissent définitivement.",
  "Delete everything in the trash for good? This can't be undone.": "Supprimer définitivement tout le contenu de la corbeille ? C'est irréversible.",
  "Delete this for good? It can't be restored afterwards.": "Supprimer définitivement ? Impossible de le restaurer ensuite.",
  "Move flight": "Mettre le vol", "Move landing": "Mettre l'atterrissage", "Move takeoff": "Mettre le décollage",
  "to the trash? You can restore it for 30 days. (Its landing and departure stay in the logbook.)": "à la corbeille ? Vous pourrez le restaurer pendant 30 jours. (Son atterrissage et son départ restent dans le carnet.)",
  "to the trash? You can restore it for 30 days.": "à la corbeille ? Vous pourrez le restaurer pendant 30 jours.",
  "No flights match your search.": "Aucun vol ne correspond à votre recherche.", "of": "sur", "Tags": "Étiquettes", "Add a tag…": "Ajouter une étiquette…",
  "10 tags at most": "10 étiquettes maximum", "Show flights with this tag": "Afficher les vols avec cette étiquette",
  "flights between two airports, either way": "vols entre deux aéroports, dans les deux sens", "departed from": "parti de",
  "arrived at": "arrivé à", "from or to": "depuis ou vers", "type (several with commas)": "type (plusieurs avec des virgules)",
  "registration": "immatriculation", "flight number": "numéro de vol", "dates": "dates", "and": "et",
  "Anything else is searched everywhere.": "Tout le reste est cherché partout.",
  "Hold to end": "Maintenir pour terminer", "Hold the button to cancel the flight.": "Maintenez le bouton pour annuler le vol.",
  "Hold the button to end the flight. Flare logs it and clears the plan.": "Maintenez le bouton pour terminer le vol. Flare l'enregistre et efface le plan.",
  "Hold the button to end the flight. You haven't landed yet, so it won't be logged.": "Maintenez le bouton pour terminer le vol. Vous n'avez pas encore atterri, il ne sera donc pas enregistré.",
  "Move flights to another aircraft": "Déplacer des vols vers un autre avion", "Move all": "Déplacer les", "Move": "Déplacer",
  "selected": "sélectionnés", "Choose an aircraft…": "Choisir un avion…", "Add another aircraft first": "Ajoutez d'abord un autre avion",
  "Loading your hangar…": "Chargement du hangar…", "Select to move": "Sélectionner pour déplacer", "Move all flights from": "Déplacer tous les vols de",
  "For flights logged against the wrong aircraft: their hours, distance and count move too. Tick flights below to move only those.": "Pour les vols enregistrés sur le mauvais avion : leurs heures, distance et nombre suivent. Cochez des vols ci-dessous pour ne déplacer que ceux-là.",
});
Object.assign(I18N.es, {
  "Trash": "Papelera", "Back to flights": "Volver a los vuelos", "Empty trash": "Vaciar papelera", "Restore": "Restaurar",
  "Delete for good": "Eliminar para siempre", "The trash is empty.": "La papelera está vacía.", "day": "día", "days": "días",
  "Deleted": "Eliminado", "What": "Qué", "Kept for": "Quedan", "Takeoff": "Despegue", "Move to trash": "Mover a la papelera",
  "Deleted flights, landings and takeoffs stay here for 30 days, then they're gone for good.": "Los vuelos, aterrizajes y despegues eliminados se quedan aquí 30 días y después desaparecen para siempre.",
  "Delete everything in the trash for good? This can't be undone.": "¿Eliminar para siempre todo lo de la papelera? No se puede deshacer.",
  "Delete this for good? It can't be restored afterwards.": "¿Eliminar para siempre? Después no se podrá restaurar.",
  "Move flight": "¿Mover el vuelo", "Move landing": "¿Mover el aterrizaje", "Move takeoff": "¿Mover el despegue",
  "to the trash? You can restore it for 30 days. (Its landing and departure stay in the logbook.)": "a la papelera? Puedes restaurarlo durante 30 días. (Su aterrizaje y su salida siguen en el libro.)",
  "to the trash? You can restore it for 30 days.": "a la papelera? Puedes restaurarlo durante 30 días.",
  "No flights match your search.": "Ningún vuelo coincide con tu búsqueda.", "of": "de", "Tags": "Etiquetas", "Add a tag…": "Añadir etiqueta…",
  "10 tags at most": "10 etiquetas como máximo", "Show flights with this tag": "Ver vuelos con esta etiqueta",
  "flights between two airports, either way": "vuelos entre dos aeropuertos, en ambos sentidos", "departed from": "salió de",
  "arrived at": "llegó a", "from or to": "desde o hacia", "type (several with commas)": "tipo (varios separados por comas)",
  "registration": "matrícula", "flight number": "número de vuelo", "dates": "fechas", "and": "y",
  "Anything else is searched everywhere.": "Lo demás se busca en todas partes.",
  "Hold to end": "Mantén pulsado para terminar", "Hold the button to cancel the flight.": "Mantén pulsado el botón para cancelar el vuelo.",
  "Hold the button to end the flight. Flare logs it and clears the plan.": "Mantén pulsado el botón para terminar el vuelo. Flare lo guarda y borra el plan.",
  "Hold the button to end the flight. You haven't landed yet, so it won't be logged.": "Mantén pulsado el botón para terminar el vuelo. Aún no has aterrizado, así que no se guardará.",
  "Move flights to another aircraft": "Mover vuelos a otro avión", "Move all": "Mover los", "Move": "Mover",
  "selected": "seleccionados", "Choose an aircraft…": "Elige un avión…", "Add another aircraft first": "Primero añade otro avión",
  "Loading your hangar…": "Cargando el hangar…", "Select to move": "Seleccionar para mover", "Move all flights from": "¿Mover todos los vuelos de",
  "For flights logged against the wrong aircraft: their hours, distance and count move too. Tick flights below to move only those.": "Para vuelos registrados en el avión equivocado: sus horas, distancia y número también se mueven. Marca vuelos abajo para mover solo esos.",
});

/* route style and aircraft icons (batch 2) */
Object.assign(I18N.de, {
  "Route style": "Routenstil", "Simple": "Einfach", "Detailed": "Detailliert", "Custom": "Eigene", "Curved turns": "Kurven fliegen",
  "Waypoint, VOR & NDB icons": "Symbole für Wegpunkte, VOR & NDB", "VOR & NDB frequencies": "VOR- & NDB-Frequenzen",
  "Planned altitudes": "Geplante Höhen", "ILS feather": "ILS-Anflugpfeil", "✈ Map icons": "✈ Kartensymbole", "Map icon": "Kartensymbol",
  "Not a type Flare knows: shown as a jet": "Typ unbekannt: wird als Jet gezeigt", "Aircraft icons on the map": "Flugzeugsymbole auf der Karte",
  "ICAO code, e.g. B738": "ICAO-Code, z. B. B738",
  "Flare picks each aircraft's icon from its ICAO type code (from your plan, the network's flight plan, or your simulator's aircraft name), and draws bigger aircraft bigger. Codes Flare doesn't know are shown as a jet.": "Flare wählt das Symbol jedes Flugzeugs nach seinem ICAO-Typcode (aus deinem Plan, dem Flugplan im Netzwerk oder dem Flugzeugnamen im Simulator) und zeichnet größere Flugzeuge größer. Unbekannte Codes werden als Jet gezeigt.",
  "Narrow-body jet": "Schmalrumpfjet", "Wide-body twin jet": "Großraumjet (zweistrahlig)", "Four-engine jet": "Vierstrahliger Jet",
  "Regional jet (rear engines)": "Regionaljet (Heckantrieb)", "Business jet": "Businessjet", "Twin turboprop": "Zweimotoriges Turboprop",
  "Four-engine turboprop": "Viermotoriges Turboprop", "Light twin": "Leichte Zweimot", "Single-engine": "Einmot", "Glider": "Segelflugzeug",
  "Fighter / military jet": "Kampf-/Militärjet", "Delta wing": "Deltaflügel", "Helicopter": "Hubschrauber", "Balloon": "Ballon",
  "Airship": "Luftschiff", "Drone": "Drohne",
});
Object.assign(I18N.fr, {
  "Route style": "Style de route", "Simple": "Simple", "Detailed": "Détaillé", "Custom": "Personnalisé", "Curved turns": "Virages arrondis",
  "Waypoint, VOR & NDB icons": "Icônes points, VOR & NDB", "VOR & NDB frequencies": "Fréquences VOR & NDB",
  "Planned altitudes": "Altitudes prévues", "ILS feather": "Flèche ILS", "✈ Map icons": "✈ Icônes de carte", "Map icon": "Icône sur la carte",
  "Not a type Flare knows: shown as a jet": "Type inconnu : affiché comme un jet", "Aircraft icons on the map": "Icônes d'avions sur la carte",
  "ICAO code, e.g. B738": "Code OACI, ex. B738",
  "Flare picks each aircraft's icon from its ICAO type code (from your plan, the network's flight plan, or your simulator's aircraft name), and draws bigger aircraft bigger. Codes Flare doesn't know are shown as a jet.": "Flare choisit l'icône de chaque avion d'après son code de type OACI (de votre plan, du plan de vol du réseau ou du nom de l'avion dans le simulateur) et dessine les gros avions plus grands. Les codes inconnus sont affichés comme un jet.",
  "Narrow-body jet": "Monocouloir", "Wide-body twin jet": "Gros-porteur biréacteur", "Four-engine jet": "Quadriréacteur",
  "Regional jet (rear engines)": "Jet régional (réacteurs arrière)", "Business jet": "Jet d'affaires", "Twin turboprop": "Turbopropulseur bimoteur",
  "Four-engine turboprop": "Turbopropulseur quadrimoteur", "Light twin": "Bimoteur léger", "Single-engine": "Monomoteur", "Glider": "Planeur",
  "Fighter / military jet": "Chasseur / jet militaire", "Delta wing": "Aile delta", "Helicopter": "Hélicoptère", "Balloon": "Ballon",
  "Airship": "Dirigeable", "Drone": "Drone",
});
Object.assign(I18N.es, {
  "Route style": "Estilo de ruta", "Simple": "Simple", "Detailed": "Detallado", "Custom": "Personalizado", "Curved turns": "Virajes curvos",
  "Waypoint, VOR & NDB icons": "Iconos de puntos, VOR y NDB", "VOR & NDB frequencies": "Frecuencias VOR y NDB",
  "Planned altitudes": "Altitudes previstas", "ILS feather": "Flecha ILS", "✈ Map icons": "✈ Iconos del mapa", "Map icon": "Icono en el mapa",
  "Not a type Flare knows: shown as a jet": "Tipo desconocido: se muestra como un reactor", "Aircraft icons on the map": "Iconos de aviones en el mapa",
  "ICAO code, e.g. B738": "Código OACI, p. ej. B738",
  "Flare picks each aircraft's icon from its ICAO type code (from your plan, the network's flight plan, or your simulator's aircraft name), and draws bigger aircraft bigger. Codes Flare doesn't know are shown as a jet.": "Flare elige el icono de cada avión según su código de tipo OACI (de tu plan, del plan de vuelo de la red o del nombre del avión en el simulador) y dibuja más grandes los aviones grandes. Los códigos desconocidos se muestran como un reactor.",
  "Narrow-body jet": "Reactor de pasillo único", "Wide-body twin jet": "Reactor de fuselaje ancho", "Four-engine jet": "Cuatrirreactor",
  "Regional jet (rear engines)": "Reactor regional (motores traseros)", "Business jet": "Reactor ejecutivo", "Twin turboprop": "Turbohélice bimotor",
  "Four-engine turboprop": "Turbohélice cuatrimotor", "Light twin": "Bimotor ligero", "Single-engine": "Monomotor", "Glider": "Planeador",
  "Fighter / military jet": "Caza / reactor militar", "Delta wing": "Ala delta", "Helicopter": "Helicóptero", "Balloon": "Globo",
  "Airship": "Dirigible", "Drone": "Dron",
});
