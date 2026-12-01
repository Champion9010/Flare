"""Taxi routes: turn an ATC taxi clearance ("S D T A V hold W3") into a line along the airport's taxiways.

Works on the airport layout from ground.py (OpenStreetMap taxiways, each [ref, [[lat, lon], ...]]). Taxiways that
meet share a point, so the taxiways form a graph. The route is found with a shortest-path search whose state is
(point, how far through the clearance we are): on step i you may only roll along taxiway route[i], and you move on to
route[i + 1] where the two meet. Taking the shortest such path settles which way to turn onto each taxiway.

From a stand you usually aren't on a named taxiway yet, so before the first one you may use unnamed taxilanes.
The route ends where the clearance says to hold: at a runway ("hold short 04L"), or, when the last taxiway leads to a
runway, at its holding point short of that runway; otherwise at the far end of the last taxiway.
"""
from __future__ import annotations

import heapq
import math
import re
from typing import Optional

HOLD_WORDS = {"HOLD", "HOLDING", "SHORT", "HS", "AT", "POINT"}
SKIP_WORDS = {"TAXI", "VIA", "TO", "AND", "THEN", "CROSS", "RWY", "RUNWAY", "TWY", "TAXIWAY", "ON", "OF", "UNTIL"}
SNAP_M = 350.0           # how far from a taxiway you can start
JOIN_M = 6.0             # taxiway ends this close together are treated as joined (imperfect mapping)
HOLD_BACK_M = 45.0       # hold this far from the runway edge when the clearance ends at a runway


def _m(a, b) -> float:
    """Metres between two [lat, lon] points (flat-earth: fine across an airport)."""
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111_320, (a[1] - b[1]) * 111_320 * k)


def _seg_dist_m(p, a, b) -> float:
    """Metres from p to the segment a-b."""
    k = math.cos(math.radians(p[0])) * 111_320
    px, py = p[1] * k, p[0] * 111_320
    ax, ay, bx, by = a[1] * k, a[0] * 111_320, b[1] * k, b[0] * 111_320
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def norm_ref(ref: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(ref or "").upper())


def parse_clearance(text: str) -> tuple[list[str], Optional[str]]:
    """'taxi via S, D, T, A, V hold short W3' -> (['S', 'D', 'T', 'A', 'V'], 'W3')."""
    words = [w for w in re.split(r"[\s,;>→/-]+", str(text or "").upper()) if w]
    route: list[str] = []
    hold = None
    holding = False
    for w in words:
        if w in HOLD_WORDS:
            holding = True
            continue
        if w in SKIP_WORDS:
            continue
        w = norm_ref(w)
        if not w:
            continue
        if holding:
            hold = w
            break
        route.append(w)
    return route, hold


def is_runway_ref(ref: str) -> bool:
    return bool(re.fullmatch(r"(0[1-9]|[12][0-9]|3[0-6])[LRC]?", ref))


class TaxiGraph:
    def __init__(self, layouts: list[dict]):
        self.pts: list[list[float]] = []
        self.key: dict[tuple, int] = {}
        self.adj: dict[int, list[tuple[int, float, str]]] = {}
        self.refs: dict[int, set[str]] = {}
        self.runways: list[tuple[str, list, float]] = []
        self.holds: list[tuple[str, list[float]]] = []          # runway holding points: (ref, [lat, lon])
        seen: set[tuple] = set()
        for d in layouts:
            for h in d.get("holds") or []:
                if len(h) >= 3 and ("H", h[1], h[2]) not in seen:
                    seen.add(("H", h[1], h[2]))
                    self.holds.append((norm_ref(h[0]), [h[1], h[2]]))
            for ref, geom in d.get("taxiways") or []:
                sig = (norm_ref(ref), tuple(map(tuple, geom)))
                if sig in seen or len(geom) < 2:     # a taxiway crossing a tile edge comes in both tiles
                    continue
                seen.add(sig)
                r = norm_ref(ref)
                ids = [self._node(p) for p in geom]
                for a, b in zip(ids, ids[1:]):
                    if a != b:
                        w = _m(self.pts[a], self.pts[b])
                        self.adj.setdefault(a, []).append((b, w, r))
                        self.adj.setdefault(b, []).append((a, w, r))
                        self.refs.setdefault(a, set()).add(r)
                        self.refs.setdefault(b, set()).add(r)
            for rw in d.get("runways") or []:
                ref, geom = rw[0], rw[1]
                width = rw[2] if len(rw) > 2 else 45.0
                sig = ("RWY", tuple(map(tuple, geom)))
                if sig not in seen and len(geom) >= 2:
                    seen.add(sig)
                    self.runways.append((str(ref or ""), geom, float(width)))
        self._join_loose_ends()
        self._splice_holds()

    def _node(self, p) -> int:
        k = (round(p[0], 6), round(p[1], 6))
        if k not in self.key:
            self.key[k] = len(self.pts)
            self.pts.append([k[0], k[1]])
        return self.key[k]

    def _join_loose_ends(self) -> None:
        """Taxiways that stop a few metres short of each other in the map data are still joined in real life."""
        ends = [n for n, e in self.adj.items() if len(e) == 1]
        cell: dict[tuple, list[int]] = {}
        for n in self.adj:
            p = self.pts[n]
            cell.setdefault((int(p[0] * 5000), int(p[1] * 5000)), []).append(n)
        for a in ends:
            p = self.pts[a]
            cx, cy = int(p[0] * 5000), int(p[1] * 5000)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for b in cell.get((cx + dx, cy + dy), []):
                        if b != a and _m(p, self.pts[b]) <= JOIN_M and not any(x[0] == b for x in self.adj[a]):
                            w = _m(p, self.pts[b])
                            for r in self.refs.get(a, set()) & self.refs.get(b, set()) or {""}:
                                self.adj[a].append((b, w, r))
                                self.adj[b].append((a, w, r))

    def _splice_holds(self, within_m: float = 15.0) -> None:
        """Put each holding point on the taxiway it sits on, so a route can stop exactly there."""
        for _, h in self.holds:
            k = (round(h[0], 6), round(h[1], 6))
            if k in self.key and self.key[k] in self.adj:
                continue                             # already a point of the taxiway
            best = None
            for a, edges in self.adj.items():
                for b, w, r in edges:
                    if a < b:
                        d = _seg_dist_m(h, self.pts[a], self.pts[b])
                        if d <= within_m and (best is None or d < best[0]):
                            best = (d, a, b, r)
            if best is None:
                continue
            _, a, b, r = best
            n = self._node(h)
            self.adj[a] = [e for e in self.adj[a] if not (e[0] == b and e[2] == r)]
            self.adj[b] = [e for e in self.adj[b] if not (e[0] == a and e[2] == r)]
            for x in (a, b):
                w = _m(self.pts[x], self.pts[n])
                self.adj[x].append((n, w, r))
                self.adj.setdefault(n, []).append((x, w, r))
            self.refs.setdefault(n, set()).add(r)

    def taxiway_refs(self) -> set[str]:
        return {r for rs in self.refs.values() for r in rs if r}

    def runway_dist(self, p, ref: Optional[str] = None) -> tuple[float, float]:
        """(metres from p to the nearest runway's centreline, its half width), optionally only runway `ref`."""
        best = (math.inf, 22.5)
        for rref, geom, width in self.runways:
            if ref and ref not in {norm_ref(x) for x in re.split(r"[/\s]+", rref)}:
                continue
            for a, b in zip(geom, geom[1:]):
                d = _seg_dist_m(p, a, b)
                if d < best[0]:
                    best = (d, width / 2)
        return best

    def nearest(self, p, allowed=None) -> Optional[int]:
        best, best_m = None, SNAP_M
        for n in self.adj:
            if allowed is not None and not (self.refs.get(n, set()) & allowed):
                continue
            m = _m(p, self.pts[n])
            if m < best_m:
                best, best_m = n, m
        return best


def find_route(layouts: list[dict], clearance: str, start=None) -> dict:
    """{path: [[lat, lon], ...], route: [...], hold: ...} or {error: ...}. start is the aircraft's [lat, lon], if known."""
    route, hold = parse_clearance(clearance)
    g = TaxiGraph(layouts)
    if not g.adj:
        return {"error": "No taxiways here yet: zoom in on the airport so Flare can load its layout"}
    hold_rwy = None
    hold_pts: list = []                              # "hold at A10": a named holding point, not a taxiway
    if hold:
        if is_runway_ref(hold) and hold not in g.taxiway_refs():
            hold_rwy = hold
        elif hold not in g.taxiway_refs() and any(r == hold for r, _ in g.holds):
            hold_pts = [p for r, p in g.holds if r == hold]
        elif not route or route[-1] != hold:
            route.append(hold)                       # "hold at W3": W3 is the last taxiway
    if not route:
        return {"error": "Type or click the taxiways ATC gave you, e.g. S D T A V hold W3"}
    known = g.taxiway_refs()
    missing = [r for r in route if r not in known]
    if missing:
        return {"error": f"Taxiway {', '.join(missing)} isn't on Flare's map of this airport"}

    last = len(route) - 1
    dist: dict[tuple[int, int], float] = {}
    prev: dict[tuple[int, int], tuple[int, int]] = {}
    heap: list = []

    def push(state, d, frm=None):
        if d < dist.get(state, math.inf):
            dist[state] = d
            if frm is not None:
                prev[state] = frm
            heapq.heappush(heap, (d, state))

    origin = g.nearest(start) if start is not None else None
    if origin is None:
        start = None                                 # not near a taxiway: draw it from the first one instead
    else:
        push((origin, -1), _m(start, g.pts[origin]))
    if start is None:                                # no aircraft: start anywhere on the first taxiway
        for n, rs in g.refs.items():
            if route[0] in rs:
                push((n, 0), 0.0)
    while heap:
        d, (n, i) = heapq.heappop(heap)
        if d > dist.get((n, i), math.inf):
            continue
        if i + 1 <= last and route[i + 1] in g.refs.get(n, set()):
            push((n, i + 1), d, (n, i))              # turn onto the next taxiway here
        for m, w, r in g.adj.get(n, []):
            if i >= 0:
                if r == route[i]:
                    push((m, i), d + w, (n, i))
            else:                                    # getting to the first taxiway: prefer unnamed taxilanes
                push((m, i), d + w * (1 if r == "" else 3), (n, i))
    finals = [(s, d) for s, d in dist.items() if s[1] == last]
    if not finals:
        return {"error": f"Flare can't find a way along {' '.join(route)} from here"}

    # where to stop on the last taxiway
    end = None
    def on_runway(n, ref=None):
        d, half = g.runway_dist(g.pts[n], ref)
        return d <= half + 5
    if hold_pts:                                     # the point on the last taxiway nearest the holding point
        best = min(((s, min(_m(g.pts[s[0]], h) for h in hold_pts)) for s, _ in finals), key=lambda x: x[1])
        if best[1] > 150:
            return {"error": f"Holding point {hold} isn't on taxiway {route[-1]}"}
        end = best[0]
    elif hold_rwy:
        at = [(s, d) for s, d in finals if on_runway(s[0], hold_rwy)]
        if not at:
            return {"error": f"Taxiway {route[-1]} doesn't reach runway {hold_rwy}"}
        end = min(at, key=lambda x: x[1])[0]
    else:
        at = [(s, d) for s, d in finals if on_runway(s[0])]
        if at:                                       # the last taxiway leads to a runway: hold short of it
            end = min(at, key=lambda x: x[1])[0]
            hold_rwy = "*"
        else:
            end = max(finals, key=lambda x: x[1])[0]
    path: list[list[float]] = []
    s = end
    while True:
        p = g.pts[s[0]]
        if not path or path[-1] != p:
            path.append(p)
        if s not in prev:
            break
        s = prev[s]
    path.reverse()
    if start is not None:
        path.insert(0, [round(start[0], 6), round(start[1], 6)])
    label = hold or (route[-1] if route else None)
    if hold_pts:
        h = min(hold_pts, key=lambda q: _m(path[-1], q))
        if _m(path[-1], h) > 1:
            path.append(h)
    elif hold_rwy:
        ref = None if hold_rwy == "*" else hold_rwy
        hp = _holding_point_on(g, path, ref)
        if hp is not None:                           # stop at the real holding point the map has
            i, href = hp
            path = path[:i + 1]
            if href:                                 # e.g. "A10", or "A10 · 09L" after "hold short 09L"
                label = f"{href} · {ref}" if ref else href
        else:
            path = _trim_before_runway(g, path, ref)
    return {"path": path, "route": route, "hold": label,
            "length_m": round(sum(_m(a, b) for a, b in zip(path, path[1:])))}


def _holding_point_on(g: TaxiGraph, path: list, ref: Optional[str]) -> Optional[tuple[int, str]]:
    """(index in path, its name) of the last holding point before the runway the route ends at, if the map has one."""
    if not g.holds:
        return None
    end = path[-1]
    for i in range(len(path) - 1, -1, -1):
        p = path[i]
        if _m(p, end) > 400:                         # only the stretch leading onto the runway
            break
        d, half = g.runway_dist(p, ref)
        if d <= half + 5:                            # still on the runway
            continue
        for r, h in g.holds:
            if _m(p, h) <= 8:
                return i, r
    return None


def _trim_before_runway(g: TaxiGraph, path: list, ref: Optional[str]) -> list:
    """End the line at the holding point, HOLD_BACK_M before the edge of the runway the route ends on."""
    def clear(p):
        d, half = g.runway_dist(p, ref)
        return d > half + HOLD_BACK_M
    i = len(path) - 1
    while i >= 0 and not clear(path[i]):            # back up out of the runway's protected area
        i -= 1
    if i < 0 or i == len(path) - 1:
        return path
    a, b = path[i], path[i + 1]
    lo, hi = 0.0, 1.0                                # the holding point is on the segment a-b
    for _ in range(30):
        mid = (lo + hi) / 2
        if clear([a[0] + (b[0] - a[0]) * mid, a[1] + (b[1] - a[1]) * mid]):
            lo = mid
        else:
            hi = mid
    return path[:i + 1] + [[round(a[0] + (b[0] - a[0]) * lo, 6), round(a[1] + (b[1] - a[1]) * lo, 6)]]
