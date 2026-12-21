"""Flight plans from a file or a typed route, for the New flight card (planfile.py)."""

from flare.app import AppContext
from flare.planfile import parse_plan, parse_text_route
from flare.routeplan import RoutePlans

from tests.test_routeplan import FakeNav

PLN = """<?xml version="1.0" encoding="UTF-8"?>
<SimBase.Document Type="AceXML" version="1,0"><FlightPlan.FlightPlan>
<FPType>IFR</FPType><CruisingAlt>35000</CruisingAlt><DepartureID>EGLL</DepartureID><DestinationID>EIDW</DestinationID>
<ATCWaypoint id="EGLL"><ATCWaypointType>Airport</ATCWaypointType><WorldPosition>N51° 28' 39.00",W0° 27' 41.00",+000083.00</WorldPosition><ICAO><ICAOIdent>EGLL</ICAOIdent></ICAO></ATCWaypoint>
<ATCWaypoint id="CPT"><ATCWaypointType>VOR</ATCWaypointType><WorldPosition>N51° 29' 31.00",W1° 13' 10.00",+000000.00</WorldPosition><ICAO><ICAOIdent>CPT</ICAOIdent></ICAO></ATCWaypoint>
<ATCWaypoint id="GIBSO"><WorldPosition>N51° 40' 0.00",W2° 0' 0.00",+0</WorldPosition><ATCAirway>UL9</ATCAirway><ICAO><ICAOIdent>GIBSO</ICAOIdent></ICAO></ATCWaypoint>
<ATCWaypoint id="KONAN"><WorldPosition>N52° 0' 0.00",W3° 0' 0.00",+0</WorldPosition><ATCAirway>UL9</ATCAirway><ICAO><ICAOIdent>KONAN</ICAOIdent></ICAO></ATCWaypoint>
<ATCWaypoint id="EIDW"><ATCWaypointType>Airport</ATCWaypointType><WorldPosition>S53° 25' 17.00",W6° 16' 12.00",+000242.00</WorldPosition><ICAO><ICAOIdent>EIDW</ICAOIdent></ICAO></ATCWaypoint>
</FlightPlan.FlightPlan></SimBase.Document>"""

FMS = """I
1100 Version
CYCLE 2312
ADEP EGLL
ADES EIDW
NUMENR 4
1 EGLL ADEP 0.000000 51.477500 -0.461389
3 CPT DRCT 0.000000 51.491944 -1.219444
11 KONAN UL9 35000.000000 52.000000 -3.000000
1 EIDW ADES 0.000000 53.421389 -6.270000
"""

LNM = """<?xml version="1.0" encoding="UTF-8"?>
<LittleNavmap xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><Flightplan><Header><CruisingAlt>24000</CruisingAlt></Header>
<Waypoints>
<Waypoint><Ident>EGJJ</Ident><Type>AIRPORT</Type><Pos Lon="-2.195" Lat="49.208" Alt="276"/></Waypoint>
<Waypoint><Ident>ORTAC</Ident><Type>WAYPOINT</Type><Pos Lon="-2.0" Lat="50.0" Alt="0"/></Waypoint>
<Waypoint><Ident>EGKK</Ident><Type>AIRPORT</Type><Pos Lon="-0.19" Lat="51.148" Alt="200"/></Waypoint>
</Waypoints></Flightplan></LittleNavmap>"""

FLP = """[CoRte]
ArptDep=EGLL
ArptArr=EIDW
DctWpt1=CPT
DctWpt1Coordinates=51.491944,-1.219444
Airway2=UL9
Airway2FROM=CPT
Airway2TO=KONAN
"""

FPL = """<?xml version="1.0"?><flight-plan xmlns="http://www8.garmin.com/xmlschemas/FlightPlan/v1">
<waypoint-table><waypoint><identifier>KJFK</identifier><type>AIRPORT</type><lat>40.64</lat><lon>-73.78</lon></waypoint>
<waypoint><identifier>KBOS</identifier><type>AIRPORT</type><lat>42.36</lat><lon>-71.0</lon></waypoint></waypoint-table>
<route><route-point><waypoint-identifier>KJFK</waypoint-identifier></route-point>
<route-point><waypoint-identifier>KBOS</waypoint-identifier></route-point></route></flight-plan>"""


def test_msfs_pln():
    r = parse_plan("EGLLEIDW.pln", PLN)
    assert (r["origin"], r["destination"], r["cruise_alt"], r["format"]) == ("EGLL", "EIDW", 35000, "MSFS")
    assert r["route"] == "CPT UL9 KONAN"                 # GIBSO is only on the way along UL9
    assert [p[0] for p in r["waypoints"]] == ["EGLL", "CPT", "GIBSO", "KONAN", "EIDW"]
    assert r["waypoints"][1] == ["CPT", 51.49194, -1.21944]
    assert r["waypoints"][-1][1] < 0                     # S in the position is south
    # bytes in another encoding read too
    assert parse_plan("x.pln", PLN.encode("utf-16"))["origin"] == "EGLL"


def test_xplane_fms_littlenavmap_flp_and_garmin():
    r = parse_plan("plan.fms", FMS)
    assert (r["origin"], r["destination"], r["route"]) == ("EGLL", "EIDW", "CPT UL9 KONAN")
    assert len(r["waypoints"]) == 4 and r["waypoints"][2] == ["KONAN", 52.0, -3.0]
    r = parse_plan("plan.lnmpln", LNM)
    assert (r["origin"], r["destination"], r["route"], r["cruise_alt"]) == ("EGJJ", "EGKK", "ORTAC", 24000)
    r = parse_plan("plan.flp", FLP)
    assert (r["origin"], r["destination"], r["route"], r["waypoints"]) == ("EGLL", "EIDW", "CPT UL9 KONAN", [])
    r = parse_plan("plan.fpl", FPL)
    assert (r["origin"], r["destination"], len(r["waypoints"])) == ("KJFK", "KBOS", 2)


def test_text_routes_and_bad_files():
    r = parse_text_route("egll/27r N0450F350 CPT3F CPT UL9 KONAN DCT eidw")
    assert (r["origin"], r["destination"], r["route"], r["cruise_alt"]) == ("EGLL", "EIDW", "CPT3F CPT UL9 KONAN", 35000)
    assert parse_text_route("CPT UL9 KONAN FL240")["origin"] == "" and parse_text_route("CPT FL240")["cruise_alt"] == 24000
    assert parse_plan("route.txt", "EGJJ ORTAC EGKK")["destination"] == "EGKK"
    assert parse_plan("x.pln", "")["error"]
    assert parse_plan("x.pln", "<SimBase.Document><broken")["error"]
    assert parse_plan("x.xml", "<html><body/></html>")["error"]


def test_manual_flight_draws_the_file_or_the_route(tmp_path):
    app = AppContext.__new__(AppContext)
    ends = [["EGLL", 51.4775, -0.4614], ["LFPG", 49.0097, 2.5478]]
    # a file's own waypoints, with the airports put on either end
    wps = parse_plan("p.fms", FMS)["waypoints"][1:3]
    pts = app._plan_points(ends, "EGLL", "LFPG", "", wps, None)
    assert [p[0] for p in pts] == ["EGLL", "CPT", "KONAN", "LFPG"]
    # a typed route looked up in the navdata
    rp = RoutePlans(xplane_roots=lambda: [])
    rp._nav, rp._nav_at = FakeNav(), 1e18
    pts = app._plan_points(ends, "EGLL", "LFPG", "BPK UL9 KONAN", None, rp)
    assert [p[0] for p in pts] == ["EGLL", "BPK", "DVR", "KONAN", "LFPG"]
    # nothing known: just the airports
    assert app._plan_points(ends, "EGLL", "LFPG", "ZZZZZ", None, None) == ends
    assert app._plan_points(ends, "EGLL", "LFPG", "", [["X", "bad", 1]], None) == ends
