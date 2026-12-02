"""Bus und Bahn, Schritt 1: aus dem bundesweiten GTFS-Fahrplan (gtfs.de, DELFI e.V., CC BY 4.0) alles herausziehen,
was den Landkreis betrifft, und klein zwischenspeichern.

Lädt die Fahrpläne für Nah- und Regionalverkehr von download.gtfs.de (rund 335 und 15 MB, höchstens einmal pro Tag)
nach scripts/bahn/.cache/ und schreibt scripts/bahn/.cache/kreis.json: Haltestellen im Kreis, Fahrten mit Halt im Kreis
(Linie, Verkehrsmittel, Betreiber, Verkehrstage, Halte mit Zeiten). Nur Standardbibliothek.
Aufruf: python scripts/bahn/extrakt.py  (danach scripts/bahn/build.py)
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import region as R  # noqa: E402

CACHE = Path(__file__).resolve().parent / ".cache"
# Nahverkehr (Bus, Straßenbahn, rund 335 MB) und Regionalverkehr (Züge inkl. Harzer Schmalspurbahnen, rund 15 MB)
FEEDS = [("nv", "https://download.gtfs.de/germany/nv_free/latest.zip"),
         ("rv", "https://download.gtfs.de/germany/rv_free/latest.zip")]


def laden(name: str, url: str) -> Path:
    ziel = CACHE / f"{name}_free.zip"
    if ziel.exists() and time.time() - ziel.stat().st_mtime < 20 * 3600:
        return ziel
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_suffix(".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": f"{R.UA}-bahn"})
    with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
    tmp.replace(ziel)
    return ziel


def ringe(geom: dict):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return polys


def im_ring(x: float, y: float, ring: list) -> bool:
    drin = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            drin = not drin
        j = i
    return drin


def gemeinde_von(lon: float, lat: float, gemeinden: list) -> str | None:
    for name, bbox, polys in gemeinden:
        if not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        for poly in polys:
            if im_ring(lon, lat, poly[0]) and not any(im_ring(lon, lat, loch) for loch in poly[1:]):
                return name
    return None


def auslesen(feed: str, zpfad: Path, gem: list, bx: tuple, out: dict) -> None:
    z = zipfile.ZipFile(zpfad)
    p = f"{feed}:"   # Kennungen der beiden Fahrpläne können sich überschneiden

    def lesen(name: str):
        return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", newline=""))

    t = time.time()
    halte = {}
    for s in lesen("stops.txt"):
        lon, lat = float(s["stop_lon"] or 0), float(s["stop_lat"] or 0)
        if not (bx[0] <= lon <= bx[2] and bx[1] <= lat <= bx[3]):
            continue
        g = gemeinde_von(lon, lat, gem)
        if g:
            halte[p + s["stop_id"]] = {"name": s["stop_name"], "lat": round(lat, 5), "lon": round(lon, 5), "g": g}
    print(f"{feed}: {len(halte)} Haltepunkte im Kreis ({time.time() - t:.0f} s)")

    t = time.time()
    fahrten: dict[str, list] = {}
    n = 0
    for st in lesen("stop_times.txt"):
        n += 1
        sid = p + st["stop_id"]
        if sid in halte:
            fahrten.setdefault(p + st["trip_id"], []).append(
                (int(st["stop_sequence"]), sid, st["departure_time"] or st["arrival_time"],
                 st["pickup_type"] == "1", st["drop_off_type"] == "1"))
    print(f"{feed}: {n:,} Halte gelesen, {len(fahrten)} Fahrten mit Halt im Kreis ({time.time() - t:.0f} s)")

    trips = {}
    for tr in lesen("trips.txt"):
        if p + tr["trip_id"] in fahrten:
            trips[p + tr["trip_id"]] = (p + tr["route_id"], p + tr["service_id"], tr.get("trip_headsign", ""))
    routen_ids = {r for r, _, _ in trips.values()}
    dienste = {s for _, s, _ in trips.values()}
    routen = {p + r["route_id"]: {"kurz": r["route_short_name"], "lang": r["route_long_name"], "typ": int(r["route_type"]),
                                   "agency": p + r["agency_id"]} for r in lesen("routes.txt") if p + r["route_id"] in routen_ids}
    agencies = {p + a["agency_id"]: a["agency_name"] for a in lesen("agency.txt")
                if p + a["agency_id"] in {r["agency"] for r in routen.values()}}
    kalender = {p + c["service_id"]: c for c in lesen("calendar.txt") if p + c["service_id"] in dienste}
    ausnahmen: dict[str, list] = {}
    for c in lesen("calendar_dates.txt"):
        if p + c["service_id"] in dienste:
            ausnahmen.setdefault(p + c["service_id"], []).append((c["date"], int(c["exception_type"])))
    out["halte"].update(halte)
    out["routen"].update(routen)
    out["agencies"].update(agencies)
    out["kalender"].update(kalender)
    out["ausnahmen"].update(ausnahmen)
    out["fahrten"].update({tid: {"route": trips[tid][0], "dienst": trips[tid][1], "ziel": trips[tid][2], "halte": sorted(h)}
                           for tid, h in fahrten.items() if tid in trips})


def main() -> None:
    gem = []
    for f in json.loads((ROOT / "assets" / "gemeinden.geojson").read_text("utf-8"))["features"]:
        polys = ringe(f["geometry"])
        xs = [c[0] for p in polys for r in p for c in r]
        ys = [c[1] for p in polys for r in p for c in r]
        gem.append((f["properties"]["name"], (min(xs), min(ys), max(xs), max(ys)), polys))
    bx = (min(g[1][0] for g in gem), min(g[1][1] for g in gem), max(g[1][2] for g in gem), max(g[1][3] for g in gem))
    out = {"halte": {}, "routen": {}, "agencies": {}, "kalender": {}, "ausnahmen": {}, "fahrten": {}}
    stand = None
    for name, url in FEEDS:
        zpfad = laden(name, url)
        stand = min(stand or dt.date.max, dt.date.fromtimestamp(zpfad.stat().st_mtime))
        auslesen(name, zpfad, gem, bx, out)
    out["stand"] = stand.isoformat()
    (CACHE / "kreis.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"geschrieben: {CACHE / 'kreis.json'} ({(CACHE / 'kreis.json').stat().st_size // 1024} KB), "
          f"{len(out['routen'])} Linien, {len(out['agencies'])} Betreiber")


if __name__ == "__main__":
    main()
