"""Satellitenauswertung Wald: Baumverlust je Gemeinde und Karte, aus den Rasterdaten von Hansen/UMD (Global Forest Change).

SONDERREGEL: Dieses Skript braucht rasterio und numpy (scripts/satellit/requirements.txt), alle anderen nicht.
Es liest per HTTP-Bereichsabfrage nur den Ausschnitt des Landkreises aus den 10°-Kacheln (lossyear, treecover2000),
lädt also keine ganzen Dateien. Gemeindegrenzen: assets/gemeinden.geojson (VG250, vereinfacht).

Schreibt wald/satellit.json (Verlust je Gemeinde und Jahr) und assets/wald-verlust.png (Karte, Web-Mercator)
sowie wald/satellit-karte.json (Lage des Bildes). Die Wald-Seite (scripts/wald/build.py) baut beides ein.
Aufruf: .venv-satellit/bin/python scripts/satellit/build.py
"""
from __future__ import annotations

import datetime as dt
import json
import math
import struct
import sys
import urllib.request
import zlib
from pathlib import Path

import numpy as np
import rasterio
from rasterio import features
from rasterio.warp import Resampling, calculate_default_transform, reproject
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import region as R  # noqa: E402

BASIS = "https://storage.googleapis.com/earthenginepartners-hansen"
SCHWELLE = 30
# Zeiträume für die Karte (ordinal, ein Farbton hell -> dunkel; Werte aus der geprüften blauen Skala)
KLASSEN = [("2001–2017", 1, 17, (158, 197, 244)), ("2018–2019", 18, 19, (85, 152, 231)),
           ("2020–2021", 20, 21, (28, 92, 171)), ("ab 2022", 22, 99, (13, 54, 107))]
KARTE_BREITE = 1800   # Pixel der PNG-Karte


def kachel(lat: float, lon: float) -> str:
    n = math.ceil(lat / 10) * 10
    e = math.floor(lon / 10) * 10
    return f"{abs(n):02d}{'N' if n >= 0 else 'S'}_{abs(e):03d}{'E' if e >= 0 else 'W'}"


def neueste_version() -> tuple[str, int]:
    """Neueste veröffentlichte Version suchen: GFC-<Jahr>-v1.<Jahr-2012>."""
    for jahr in range(dt.date.today().year, 2022, -1):
        v = f"GFC-{jahr}-v1.{jahr - 2012}"
        url = f"{BASIS}/{v}/Hansen_{v}_gain_{kachel(52, 11)}.tif"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
                if r.status == 200:
                    return v, jahr
        except Exception:  # noqa: BLE001
            continue
    raise SystemExit("Keine Version von Global Forest Change gefunden.")


def lesen(version: str, schicht: str, bbox: tuple[float, float, float, float]):
    lon0, lat0, lon1, lat1 = bbox
    k = kachel(lat1, lon0)
    if k != kachel(lat0, lon1):
        raise SystemExit("Der Kreis liegt über zwei Kacheln – das unterstützt das Skript noch nicht.")
    url = f"/vsicurl/{BASIS}/{version}/Hansen_{version}_{schicht}_{k}.tif"
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        with rasterio.open(url) as ds:
            w = from_bounds(*bbox, ds.transform).round_offsets().round_lengths()
            return ds.read(1, window=w), ds.window_transform(w), ds.crs


def png_schreiben(pfad: Path, bild: np.ndarray, palette: list[tuple[int, int, int]], transparent: int) -> None:
    """Indiziertes PNG mit Palette, nur zlib (klein und ohne weitere Pakete)."""
    h, w = bild.shape
    roh = b"".join(b"\x00" + bild[y].astype(np.uint8).tobytes() for y in range(h))

    def chunk(typ: bytes, daten: bytes) -> bytes:
        return struct.pack(">I", len(daten)) + typ + daten + struct.pack(">I", zlib.crc32(typ + daten) & 0xFFFFFFFF)

    plte = b"".join(bytes(c) for c in palette)
    trns = bytes(0 if i == transparent else 255 for i in range(len(palette)))
    pfad.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
                     + chunk(b"PLTE", plte) + chunk(b"tRNS", trns) + chunk(b"IDAT", zlib.compress(roh, 9)) + chunk(b"IEND", b""))


def main() -> None:
    gem = json.loads((ROOT / "assets" / "gemeinden.geojson").read_text("utf-8"))["features"]
    xs = [c[0] for f in gem for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon"
                                         else [f["geometry"]["coordinates"]]) for ring in poly for c in ring]
    ys = [c[1] for f in gem for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon"
                                         else [f["geometry"]["coordinates"]]) for ring in poly for c in ring]
    bbox = (min(xs) - 0.01, min(ys) - 0.01, max(xs) + 0.01, max(ys) + 0.01)

    version, jahr = neueste_version()
    print("Version", version, "Ausschnitt", [round(b, 3) for b in bbox])
    verlust, tf, crs = lesen(version, "lossyear", bbox)
    bedeckung, tf2, _ = lesen(version, "treecover2000", bbox)
    assert verlust.shape == bedeckung.shape and tf == tf2
    wald = bedeckung >= SCHWELLE
    h, w = verlust.shape
    # Fläche je Pixel (ha) je Zeile, abhängig von der Breite
    lat_mitte = np.array([tf.f + (y + 0.5) * tf.e for y in range(h)])
    px_ha = (abs(tf.e) * 111_320) * (abs(tf.a) * 111_320 * np.cos(np.radians(lat_mitte))) / 10_000
    px_ha = px_ha[:, None]

    kreis = np.zeros((h, w), dtype=bool)
    ergebnisse = []
    for f in gem:
        maske = features.geometry_mask([f["geometry"]], out_shape=(h, w), transform=tf, invert=True, all_touched=False)
        kreis |= maske
        flaeche = float((px_ha * maske).sum())
        wald_ha = float((px_ha * (maske & wald)).sum())
        jahre = {}
        for j in range(1, jahr - 2000 + 1):
            jahre[2000 + j] = round(float((px_ha * (maske & wald & (verlust == j))).sum()), 1)
        ergebnisse.append({"name": f["properties"]["name"], "ags": f["properties"]["ags"],
                           "flaeche_ha": round(flaeche), "wald2000_ha": round(wald_ha), "jahre": jahre})
        print(f"  {f['properties']['name']:<28} Wald 2000 {wald_ha:8.0f} ha, Verlust {sum(jahre.values()):8.0f} ha")

    # Karte: Klassen je Zeitraum, nur Wald im Kreis, nach Web-Mercator umprojiziert
    klasse = np.zeros((h, w), dtype=np.uint8)
    for i, (_, a, b, _) in enumerate(KLASSEN, start=1):
        klasse[(verlust >= a) & (verlust <= b) & wald & kreis] = i
    ziel_crs = "EPSG:3857"
    links, unten, rechts, oben = rasterio.transform.array_bounds(h, w, tf)
    ziel_tf, zw, zh = calculate_default_transform(crs, ziel_crs, w, h, links, unten, rechts, oben)
    faktor = zw / KARTE_BREITE
    zw, zh = KARTE_BREITE, int(round(zh / faktor))
    ziel_tf = ziel_tf * rasterio.Affine.scale(faktor, faktor)
    karte = np.zeros((zh, zw), dtype=np.uint8)
    # Modus statt Mittelwert, damit Klassen erhalten bleiben; „max“ betont kleine Kahlflächen
    reproject(klasse, karte, src_transform=tf, src_crs=crs, dst_transform=ziel_tf, dst_crs=ziel_crs, resampling=Resampling.max)
    palette = [(0, 0, 0)] + [k[3] for k in KLASSEN]
    png_schreiben(ROOT / "assets" / "wald-verlust.png", karte, palette, transparent=0)
    # Lage des Bildes in Grad für Leaflet (imageOverlay erwartet Süd-West und Nord-Ost)
    from rasterio.warp import transform as tr
    x0, y0 = ziel_tf * (0, zh)
    x1, y1 = ziel_tf * (zw, 0)
    (lon0, lon1), (lat0, lat1) = tr(ziel_crs, "EPSG:4326", [x0, x1], [y0, y1])

    out = ROOT / "wald"
    out.mkdir(exist_ok=True)
    (out / "satellit.json").write_text(json.dumps({
        "version": version, "schwelle": SCHWELLE, "bis": jahr,
        "quelle": "Hansen/UMD/Google/USGS/NASA, Global Forest Change, CC BY 4.0",
        "gemeinden": ergebnisse,
        "karte": {"bild": "/assets/wald-verlust.png", "sw": [round(lat0, 6), round(lon0, 6)], "no": [round(lat1, 6), round(lon1, 6)],
                  "klassen": [{"name": k[0], "farbe": "#%02x%02x%02x" % k[3]} for k in KLASSEN]},
    }, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")
    groesse = (ROOT / "assets" / "wald-verlust.png").stat().st_size
    print(f"geschrieben: wald/satellit.json, assets/wald-verlust.png ({zw}x{zh}, {groesse // 1024} KB)")


if __name__ == "__main__":
    main()
