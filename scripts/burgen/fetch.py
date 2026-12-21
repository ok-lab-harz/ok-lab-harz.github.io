"""Lädt Burgen, Schlösser, Ruinen und Gutshäuser nach scripts/burgen/.cache/.

Quellen:
- OpenStreetMap über die Overpass API (ODbL, © OpenStreetMap-Mitwirkende) → osm.json
- Wikidata (CC0) über SPARQL → wikidata.json
- Wikimedia Commons: Urheber und Lizenz je Bild → commons.json, Vorschaubilder → burgen/bilder/
  (die Seite bindet keine fremden Inhalte ein; bereits geladene Bilder werden nicht erneut geholt)

Aufruf:  python scripts/burgen/fetch.py
Danach:  python scripts/burgen/build.py
Nur Standardbibliothek. Fehlt eine Quelle, bleibt deren alte Cache-Datei stehen.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
sys.path.insert(0, str(HIER))
import region as R  # noqa: E402
from build import BILDER, WD_KLASSEN, bild_datei, bild_info  # noqa: E402

CACHE = HIER / ".cache"
UA = {"User-Agent": f"{R.UA}-burgen/1.0 (+{R.BASIS_URL}/burgen/)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
OVERPASS_MAX_ALTER = timedelta(days=2)
SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"


def http(url: str, data: bytes | None = None, timeout: int = 600, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _json(roh: bytes) -> dict:
    """Antworten, die nicht mit { beginnen (HTML-Fehlerseiten), gelten als Fehler."""
    if not roh.lstrip().startswith(b"{"):
        raise ValueError(f"keine JSON-Antwort: {roh[:60]!r}")
    return json.loads(roh)


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def _overpass_pruefen(antwort: dict) -> dict:
    """Overpass meldet Abbrüche (Timeout, Speicher) als 200 mit remark; das ist kein Ergebnis.
    Ein Server mit veraltetem Datenstand (Ersatzserver hängen teils Monate zurück) gilt als Ausfall,
    sonst gingen inzwischen in OSM ergänzte Angaben wieder verloren."""
    if "runtime error" in str(antwort.get("remark", "")).lower():
        raise ValueError(f"Overpass-Fehler: {antwort['remark'][:80]}")
    stand = antwort.get("osm3s", {}).get("timestamp_osm_base")
    if stand:
        alter = _jetzt() - datetime.fromisoformat(stand.replace("Z", "+00:00"))
        if alter > OVERPASS_MAX_ALTER:
            raise ValueError(f"Overpass-Datenstand veraltet: {stand}")
    return antwort


def overpass(query: str, versuche: int = 3) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode()
    fehler = None
    for versuch in range(versuche):
        for url in OVERPASS:
            try:
                return _overpass_pruefen(_json(http(url, data)))
            except Exception as e:  # noqa: BLE001 – nächster Server, dann neuer Versuch
                fehler = e
                print(f"  {url}: {e}", file=sys.stderr)
                time.sleep(5)
        time.sleep(30 * (versuch + 1))
    raise RuntimeError(f"Overpass nicht erreichbar: {fehler}")


def osm_abfrage() -> str:
    return f"""[out:json][timeout:300];
rel({R.KREIS_RELATION});map_to_area->.k;
(
  nwr["historic"~"^(castle|manor|palace)$"](area.k);
  nwr["castle_type"](area.k);
  nwr["historic"="ruins"](area.k);
);
out center tags;"""


def osm_zeilen(roh: dict) -> list[dict]:
    """Behält Burgen/Schlösser/Güter und Ruinen nur, wenn sie Burgruinen sind."""
    aus = []
    for e in roh.get("elements", []):
        tags = e.get("tags") or {}
        if tags.get("historic") == "ruins" and not (
                tags.get("castle_type") or tags.get("ruins") in ("castle", "yes")
                or "burg" in (tags.get("name") or "").lower()):
            continue
        lat = e.get("lat", (e.get("center") or {}).get("lat"))
        lon = e.get("lon", (e.get("center") or {}).get("lon"))
        if lat is None or lon is None:
            continue
        aus.append({"o": e["type"][0] + str(e["id"]), "name": tags.get("name"),
                    "lat": lat, "lon": lon, "tags": tags})
    return aus


def sparql_abfrage() -> str:
    typen = " ".join(f"wd:{q}" for q in WD_KLASSEN)
    return f"""SELECT ?item ?itemLabel ?typ ?coord ?bild ?jahr ?genau ?artikel WHERE {{
  ?kreis wdt:P440 "{R.AGS}".
  ?item wdt:P131+ ?kreis; wdt:P31 ?typ.
  VALUES ?typ {{ {typen} }}
  OPTIONAL {{ ?item wdt:P625 ?coord. }}
  OPTIONAL {{ ?item wdt:P18 ?bild. }}
  OPTIONAL {{ ?item p:P571 ?st. ?st psv:P571 [wikibase:timeValue ?jahr; wikibase:timePrecision ?genau];
             wikibase:rank ?rang. FILTER(?rang != wikibase:DeprecatedRank) }}
  OPTIONAL {{ ?artikel schema:about ?item; schema:isPartOf <https://de.wikipedia.org/>. }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "de". }}
}}"""


def wikidata(versuche: int = 3) -> dict:
    url = f"{SPARQL}?{urllib.parse.urlencode({'query': sparql_abfrage()})}"
    fehler = None
    for versuch in range(versuche):
        try:
            return _json(http(url, timeout=120, headers={"Accept": "application/sparql-results+json"}))
        except Exception as e:  # noqa: BLE001
            fehler = e
            print(f"  Wikidata: {e}", file=sys.stderr)
            time.sleep(10 * (versuch + 1))
    raise RuntimeError(f"Wikidata nicht erreichbar: {fehler}")


def wd_zeilen(roh: dict) -> list[dict]:
    """Bündelt die SPARQL-Zeilen je Objekt (mehrere Typen, Bilder, Daten)."""
    items: dict[str, dict] = {}
    for z in roh["results"]["bindings"]:
        v = {k: x["value"] for k, x in z.items()}
        qid = v["item"].rsplit("/", 1)[-1]
        e = items.setdefault(qid, {"qid": qid, "name": None, "lat": None, "lon": None, "klassen": [],
                                   "bild": None, "jahr": None, "jahr_genau": None, "wikipedia": None})
        label = v.get("itemLabel")
        if label and label != qid:
            e["name"] = label
        typ = v.get("typ", "").rsplit("/", 1)[-1]
        if typ and typ not in e["klassen"]:
            e["klassen"].append(typ)
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", v.get("coord", ""))
        if m:  # bei mehreren Koordinaten die kleinste (lat, lon), damit das Ergebnis nicht von der Reihenfolge abhängt
            lat, lon = float(m.group(2)), float(m.group(1))
            if e["lat"] is None or (lat, lon) < (e["lat"], e["lon"]):
                e["lat"], e["lon"] = lat, lon
        if v.get("bild"):  # bei mehreren Bildern der kleinste Name, damit das Bild nicht wechselt
            bild = urllib.parse.unquote(v["bild"].rsplit("/", 1)[-1])
            if not e["bild"] or bild < e["bild"]:
                e["bild"] = bild
        # P571 mit Genauigkeit (9 = Jahr, 8 = Jahrzehnt, 7 = Jahrhundert); der genaueste Wert gewinnt
        j = re.match(r"(-?)0*(\d{1,4})-", v.get("jahr", ""))
        genau = int(v["genau"]) if v.get("genau", "").isdigit() else None
        if j and not j.group(1):
            neu = (genau or 0, -int(j.group(2)))  # genauer gewinnt, bei Gleichstand das kleinste Jahr
            alt = (e["jahr_genau"] or 0, -int(e["jahr"])) if e["jahr"] is not None else None
            if alt is None or neu > alt:
                e["jahr"], e["jahr_genau"] = j.group(2), genau
        if v.get("artikel") and (not e["wikipedia"] or v["artikel"] < e["wikipedia"]):
            e["wikipedia"] = v["artikel"]
    return list(items.values())


def _text(wert: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", wert)).strip()


def commons_meta(roh: dict) -> dict:
    """Urheber/Lizenz je Datei. Namen werden auf die angefragte Schreibweise zurückgeführt
    (normalized: Unterstrich/Leerzeichen, redirects: Weiterleitungen)."""
    q = roh.get("query", {})
    zurueck: dict[str, str] = {}  # Seitentitel → angefragter Titel
    for n in q.get("normalized", []):
        zurueck[n["to"]] = n["from"]
    for r in q.get("redirects", []):
        zurueck[r["to"]] = zurueck.get(r["from"], r["from"])
    aus = {}
    for seite in (q.get("pages") or {}).values():
        info = (seite.get("imageinfo") or [None])[0]
        if not info:
            continue
        meta = info.get("extmetadata", {})
        feld = lambda k: _text(meta.get(k, {}).get("value", ""))  # noqa: E731
        titel = seite["title"]
        name = zurueck.get(titel, titel).removeprefix("File:")
        aus[name] = {"thumb": info.get("thumburl"), "urheber": feld("Artist") or None,
                     "lizenz": feld("LicenseShortName") or None, "lizenz_url": feld("LicenseUrl") or None,
                     "seite": info.get("descriptionurl")}
    return aus


def commons(dateien: list[str]) -> tuple[dict, bool]:
    """Liefert (Metadaten, vollständig). vollständig=False, wenn ein Block alle Versuche verbraucht hat."""
    ergebnis = {}
    vollstaendig = True
    for i in range(0, len(dateien), 50):
        q = urllib.parse.urlencode({
            "action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 320,
            "redirects": 1, "titles": "|".join("File:" + d for d in dateien[i:i + 50]), "format": "json"})
        for versuch in range(3):
            try:
                ergebnis.update(commons_meta(_json(http(f"{COMMONS}?{q}", timeout=60))))
                break
            except Exception as e:  # noqa: BLE001
                print(f"  Commons: {e}", file=sys.stderr)
                time.sleep(10 * (versuch + 1))
        else:
            vollstaendig = False
        time.sleep(2)
    return ergebnis, vollstaendig


def bilder_laden(meta: dict, ordner: Path = BILDER) -> tuple[int, int]:
    """Lädt jede Vorschau einmal nach ordner (nur Bilder mit Urheber und Lizenz). Löscht nichts.
    Liefert (neu geladen, fehlgeschlagen)."""
    ordner.mkdir(parents=True, exist_ok=True)
    neu = fehler = 0
    for datei in sorted(meta):
        b = bild_info(datei, meta)
        if not b or not b.get("thumb"):
            continue
        ziel = ordner / bild_datei(datei, b["thumb"])
        if ziel.exists():
            continue
        try:
            roh = http(b["thumb"], timeout=60)
            if not roh or roh.lstrip()[:1] == b"<":
                raise ValueError("keine Bilddatei")
            tmp = ziel.with_name(ziel.name + ".tmp")
            tmp.write_bytes(roh)
            tmp.replace(ziel)
            neu += 1
        except Exception as e:  # noqa: BLE001
            print(f"  Bild {datei}: {e}", file=sys.stderr)
            fehler += 1
        time.sleep(2)
    return neu, fehler


def schreibe(name: str, daten) -> None:
    """Atomar: erst temporäre Datei, dann ersetzen."""
    ziel = CACHE / name
    tmp = ziel.with_name(ziel.name + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ziel)


def commons_zusammenfuehren(alt: dict, neu: dict) -> dict:
    """Neue Einträge gewinnen, für nicht erneuerte Dateien bleiben die alten stehen."""
    return {**alt, **neu}


def main() -> int:
    """Liefert 0, wenn alle Quellen vollständig sind, sonst 1 (der Cache wird trotzdem geschrieben)."""
    fehlgeschlagen = False
    CACHE.mkdir(parents=True, exist_ok=True)
    wd = []
    try:
        print("Overpass …")
        osm = osm_zeilen(overpass(osm_abfrage()))
        if osm:
            schreibe("osm.json", osm)
        print(f"  {len(osm)} Objekte")
    except Exception as e:  # noqa: BLE001
        print(f"OSM fehlgeschlagen, alter Cache bleibt: {e}", file=sys.stderr)
        fehlgeschlagen = True
    time.sleep(2)
    try:
        print("Wikidata …")
        wd = wd_zeilen(wikidata())
        if wd:
            schreibe("wikidata.json", wd)
        print(f"  {len(wd)} Objekte")
    except Exception as e:  # noqa: BLE001
        print(f"Wikidata fehlgeschlagen, alter Cache bleibt: {e}", file=sys.stderr)
        fehlgeschlagen = True
        p = CACHE / "wikidata.json"
        wd = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    dateien = sorted({e["bild"] for e in wd if e.get("bild")})
    time.sleep(2)
    if dateien:
        print(f"Commons: {len(dateien)} Bilder …")
        neu, vollstaendig = commons(dateien)
        p = CACHE / "commons.json"
        alt = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        meta = commons_zusammenfuehren(alt, neu)
        if neu:
            schreibe("commons.json", meta)
        if not vollstaendig:
            print("  Commons unvollständig, alte Einträge bleiben erhalten", file=sys.stderr)
            fehlgeschlagen = True
        print(f"  {len(neu)} neu, {len(meta)} gesamt")
    p = CACHE / "commons.json"
    if p.exists():
        print("Vorschaubilder …")
        geladen, fehler = bilder_laden(json.loads(p.read_text(encoding="utf-8")))
        print(f"  {geladen} neu geladen, {fehler} fehlgeschlagen")
        if fehler:
            fehlgeschlagen = True
    return 1 if fehlgeschlagen else 0


if __name__ == "__main__":
    sys.exit(main())
