"""Baut die Seite „Burgen, Schlösser und Ruinen“ unter /burgen/.

Liest scripts/burgen/.cache/ (siehe fetch.py) und schreibt:
- burgen/index.html  Karte mit Gruppenfilter und Liste nach Gemeinde
- burgen/daten.json  kompakte Liste aller Objekte (für assets/burgen.js)

Die Gemeinde kommt aus den VG250-Flächen in assets/gemeinden.geojson.
Fehlt der Cache, bleibt die vorhandene Seite stehen. Der Import hat keine
Nebenwirkungen (kein Netz, keine Dateien schreiben).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import re
import sys
import urllib.parse
from pathlib import Path, PurePosixPath

HIER = Path(__file__).resolve().parent
ROOT = HIER.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import R, e, seite  # noqa: E402

GRUPPEN: list[tuple[str, str]] = [
    ("burg", "Burg"),
    ("ruine", "Burgruine"),
    ("burgstall", "Verschwundene Burg (Burgstall)"),
    ("schloss", "Schloss"),
    ("gut", "Gutshaus und Rittergut"),
]

# Wikidata-Klassen, die in die Seite gehören
WD_KLASSEN: dict[str, str] = {
    "Q23413": "burg", "Q15710038": "burg", "Q615810": "burg",
    "Q17715832": "ruine",
    "Q1015644": "burgstall",
    "Q751876": "schloss", "Q1424449": "schloss",
    "Q879050": "gut", "Q2116450": "gut", "Q12292478": "gut",
}

RANG = ["ruine", "burgstall", "burg", "schloss", "gut"]  # bei mehreren Klassen gewinnt der erste
ABSTAND_M = 300
ALLGEMEIN = {"Gutshaus", "Rittergut", "Schloss", "Burg", "Herrenhaus", "Gut"}
ALLGEMEIN_MUSTER = re.compile(r"^(?:(?:Altes|Neues|Großes|Kleines) Schlo(?:ss|ß)|Schlossruine)$")
JAHR_GENAU = 9  # Wikidata-Zeitgenauigkeit: 9 = Jahr; gröber (Jahrzehnt, Jahrhundert) wird nicht gezeigt
PRAEFIXE = ("burgruine", "ruine", "schloss", "schloß", "burg")
# Für die zweite Namensregel (ein Name steckt im anderen): Vorsilben und Lagezusätze weg
KERN_PRAEFIXE = ("burgruine", "ruine", "jagdschloss", "jagdschloß", "schloss", "schloß", "burg")
KERN_ZUSATZ = re.compile(r"\s+(?:(?:auf|an|in|bei|zu)\s+(?:dem|der|den)|am|im|beim|zum|zur)\s.*$")
# Namen von Gütern, in denen „…burg“ nur der Ortsname ist (Domäne Blankenburg, Haus Nienburg)
GUT_NAME = re.compile(r"^(?:gut|gutshaus|rittergut|domäne|haus|herrenhaus)\b", re.I)

# Bekannte Dubletten, die die Regeln nicht finden: (bleibt, wird angehängt), je OSM-ID oder QID.
# Das erste Objekt behält Name, Lage und QID. Jedes Paar ist in osm.json/wikidata.json geprüft.
ZUSAMMEN: list[tuple[str, str]] = [
    # Schloss Elbingerode (Wikidata: Burgruine) und OSM „Schlossruine“ (ruins=yes): ca. 4 m auseinander
    ("Q126721668", "w201379567"),
    # Königsburg (OSM, alt_name Jagdhof Hasselfelde, Q1588655) und Burg Hasselfelde (Burgruine): ca. 10 m
    ("n375526119", "Q126710353"),
    # Schloss Meisdorf (OSM-Punkt mit Q1647249): „Altes Schloss“ und „Neues Schloss“ sind die beiden
    # Hotelgebäude der Anlage, 32 m bzw. 46 m vom Punkt, ohne eigenes Wikidata-Objekt
    ("n6418595613", "w38692473"),
    ("n6418595613", "w38692472"),
    # Ilsestein (Burgruine, Wikipedia „Ilsestein“) und Burg Ilsenstein (ohne Artikel): etwa 45 m auseinander
    ("Q1659244", "Q126916981"),
    # Schloss Hessen: Oberburg und Unterburg sind in OSM die Gebäude „Fürstliches Schloss zu Hessen“,
    # 23 m bzw. 50 m vom Wikidata-Punkt
    ("Q2241546", "w85431383"),
    ("Q2241546", "w85431389"),
]


def gruppe_osm(tags: dict) -> str | None:
    h = tags.get("historic")
    if h == "ruins":
        return "ruine"  # fetch.py filtert Ruinen schon auf Burgen
    if h == "palace":
        return "schloss"
    if h == "manor":
        return "gut"
    if h == "castle":
        if tags.get("ruins") in ("yes", "castle"):
            return "ruine"
        t = tags.get("castle_type")
        if t in ("stately", "palace"):
            return "schloss"
        if t == "manor":
            return "gut"
        return "burg"
    return None


def gruppe_wd(klassen: list[str]) -> str | None:
    gefunden = {WD_KLASSEN[k] for k in klassen if k in WD_KLASSEN}
    for g in RANG:
        if g in gefunden:
            return g
    return None


def gruppe(name: str, osm: str | None, wd: str | None) -> str | None:
    g = wd or osm
    if g == "burg" and osm == "ruine":
        return "ruine"  # Ruine vor Burg gilt auch, wenn nur OSM die Ruine kennt (Lauenburg)
    # Zwischen Burg, Schloss und Gut entscheidet der Name (Wortende: Jagdschloß, Wasserburg;
    # nicht Schlossberg, Burgdorf). Ruine und Burgstall bleiben.
    if g in ("burg", "schloss", "gut") and not GUT_NAME.match(name.strip()):
        if re.search(r"schlo(ss|ß)\b", name, re.I):
            return "schloss"
        if re.search(r"burg\b", name, re.I):
            return "burg"
    return g


def anzeigename(name: str, ort: str) -> str:
    return f"{name} ({ort})" if name in ALLGEMEIN or ALLGEMEIN_MUSTER.match(name) else name


def bild_info(datei: str, commons: dict) -> dict | None:
    """Bild nur mit Urheber und Lizenz; sonst None."""
    m = commons.get(datei)
    if not m or not (m.get("urheber") or "").strip() or not (m.get("lizenz") or "").strip():
        return None
    return {k: m.get(k) for k in ("thumb", "urheber", "lizenz", "lizenz_url", "seite")}


def abstand_m(a: dict, b: dict) -> float:
    """Haversine-Abstand in Metern."""
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def norm(name: str) -> str:
    n = name.strip().lower()
    for p in PRAEFIXE:
        if n.startswith(p + " "):
            n = n[len(p) + 1:]
            break
    return n.strip()


def kern(name: str) -> str:
    """Name ohne Vorsilbe (Burg, Ruine, Schloss …) und ohne Lagezusatz („auf dem …“)."""
    n = name.strip().lower()
    weiter = True
    while weiter:
        weiter = False
        for p in KERN_PRAEFIXE:
            if n.startswith(p + " "):
                n, weiter = n[len(p) + 1:].strip(), True
                break
    return KERN_ZUSATZ.sub("", n).strip()


def namen_passen(a: str, b: str, enthalten: bool = True) -> bool:
    """Gleich nach norm() oder (wenn enthalten) ein Kern steckt als ganze Wörter im anderen."""
    if norm(a) == norm(b):
        return True
    if not enthalten:
        return False
    ka, kb = sorted((kern(a), kern(b)), key=len)
    return len(ka) >= 4 and re.search(rf"(?<!\w){re.escape(ka)}(?!\w)", kb) is not None


def _gleich(a: dict, b: dict) -> bool:
    """Gleicher Ort. Die Regel „ein Name steckt im anderen“ gilt nicht, wenn beide schon
    verschiedene Wikidata-Objekte haben (z. B. Jagdschloss Spiegelsberge und Spiegelsberge 4)."""
    qa, qb = a.get("_qs") or set(), b.get("_qs") or set()
    enthalten = not (qa and qb and not (qa & qb))
    return namen_passen(a["name"], b["name"], enthalten) and abstand_m(a, b) <= ABSTAND_M


def _vereinen(ziel: dict, quelle: dict) -> None:
    ziel["_qs"] |= quelle["_qs"]
    ziel["_os"] |= quelle["_os"]
    ziel["_herkunft"] = {**quelle["_herkunft"], **ziel["_herkunft"]}
    for k in ("_og", "_wg"):
        ziel[k] = _besser(ziel.get(k), quelle.get(k))
    for k in ("o", "_oq", "_wq", "bild", "jahr", "wp"):
        if k in quelle and k not in ziel:
            ziel[k] = quelle[k]


def _besser(a: str | None, b: str | None) -> str | None:
    """Die Gruppe mit dem besseren Rang (ruine vor burg usw.)."""
    if not a or not b:
        return a or b
    return a if RANG.index(a) <= RANG.index(b) else b


def zusammenfuehren(osm: list[dict], wd: list[dict]) -> list[dict]:
    """Führt OSM und Wikidata zu einer Liste zusammen (erst QID, dann Name und Nähe)."""
    # 1. OSM: Objekte ohne Namen oder Gruppe fallen weg, Dubletten werden zusammengelegt
    objekte: list[dict] = []
    for s in osm:
        name = (s.get("name") or "").strip()
        g = gruppe_osm(s.get("tags", {}))
        if not name or not g:
            continue
        o = {"name": name, "lat": s["lat"], "lon": s["lon"], "o": s["o"], "_og": g, "_qs": set(),
             "_os": {s["o"]}, "_herkunft": {s["o"]: (name, s["lat"], s["lon"])}}
        q = s.get("tags", {}).get("wikidata")
        if q:
            o["_oq"] = q
            o["_qs"].add(q)
        for v in objekte:
            if (q and q in v["_qs"]) or _gleich(v, o):
                v["_og"] = _besser(v["_og"], g)
                v["_os"].add(s["o"])
                v["_herkunft"][s["o"]] = (name, s["lat"], s["lon"])
                if q:
                    v["_qs"].add(q)
                    v.setdefault("_oq", q)
                break
        else:
            objekte.append(o)

    # 2. Wikidata: zu vorhandenem Objekt legen oder neu anlegen
    for w in wd:
        name = (w.get("name") or "").strip()
        wg = gruppe_wd(w.get("klassen", []))
        if not name or not wg:
            continue
        ziel = next((v for v in objekte if w["qid"] in v["_qs"]), None)
        hat_ort = w.get("lat") is not None and w.get("lon") is not None
        if ziel is None and hat_ort:
            cand = {"name": name, "lat": w["lat"], "lon": w["lon"], "_qs": {w["qid"]}}
            ziel = next((v for v in objekte if _gleich(v, cand)), None)
        if ziel is None:
            if not hat_ort:
                continue  # ohne Koordinaten nicht darstellbar
            ziel = {"name": name, "lat": w["lat"], "lon": w["lon"], "_qs": set(), "_os": set(), "_herkunft": {}}
            objekte.append(ziel)
        ziel["_qs"].add(w["qid"])
        if hat_ort:
            ziel["_herkunft"].setdefault(w["qid"], (name, w["lat"], w["lon"]))
        ziel.setdefault("_wq", w["qid"])
        ziel["_wg"] = _besser(ziel.get("_wg"), wg)
        if (w.get("jahr_genau") or 0) < JAHR_GENAU:
            w = {**w, "jahr": None}  # nur jahresgenaue Angaben
        for src, dst in (("bild", "bild"), ("jahr", "jahr"), ("wikipedia", "wp")):
            if w.get(src) and dst not in ziel:
                ziel[dst] = w[src]

    # 3. Handliste bekannter Dubletten
    def finde(i: str) -> dict | None:
        return next((v for v in objekte if i in v["_qs"] or i in v["_os"]), None)
    for a, b in ZUSAMMEN:
        za, zb = finde(a), finde(b)
        if za is None or zb is None:
            continue
        if za is not zb:
            _vereinen(za, zb)
            objekte.remove(zb)
        if a in za["_herkunft"]:  # das erste Objekt des Paars gibt Name und Lage vor
            za["name"], za["lat"], za["lon"] = za["_herkunft"][a]
            if a.startswith("Q"):
                za["_oq"] = a

    # 4. Gruppe bestimmen, Hilfsfelder entfernen
    aus = []
    for v in objekte:
        q = v.pop("_oq", None) or v.pop("_wq", None)
        v.pop("_wq", None)
        v.pop("_qs", None)
        v.pop("_os", None)
        v.pop("_herkunft", None)
        g = gruppe(v["name"], v.pop("_og", None), v.pop("_wg", None))
        if g:
            if q:
                v["q"] = q
            v["g"] = g
            aus.append(v)
    return aus


# ---------------------------------------------------------------------------
# Gemeinde per Punkt-in-Fläche (VG250)

def lade_flaechen(pfad: Path) -> list[tuple[str, list]]:
    """Gemeindeflächen als (Name, Polygone). Ein Polygon ist eine Liste von Ringen [[lon, lat], …];
    der erste Ring ist der Rand, weitere Ringe sind Löcher."""
    gj = json.loads(pfad.read_text(encoding="utf-8"))
    aus = []
    for f in gj["features"]:
        geo = f["geometry"]
        polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        aus.append((f["properties"]["name"], polys))
    return aus


def _im_ring(lon: float, lat: float, ring: list) -> bool:
    """Strahlverfahren: zählt die Kanten, die ein Strahl nach Osten schneidet."""
    drin = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            drin = not drin
        j = i
    return drin


def gemeinde_fuer(lat: float, lon: float, flaechen: list[tuple[str, list]]) -> str | None:
    for name, polys in flaechen:
        for ringe in polys:
            if ringe and _im_ring(lon, lat, ringe[0]) and not any(_im_ring(lon, lat, loch) for loch in ringe[1:]):
                return name
    return None


# ---------------------------------------------------------------------------
# Daten für die Seite

ORT_TAGS = ("addr:village", "addr:suburb", "addr:hamlet")
# Für die Einleitung: Einzahl, Mehrzahl
ZAHLWORT: dict[str, tuple[str, str]] = {
    "burg": ("Burg", "Burgen"),
    "ruine": ("Burgruine", "Burgruinen"),
    "burgstall": ("verschwundene Burg", "verschwundene Burgen"),
    "schloss": ("Schloss", "Schlösser"),
    "gut": ("Gutshaus oder Rittergut", "Gutshäuser und Rittergüter"),
}


def ort(tags: dict, gemeinde: str) -> str:
    """Ort für allgemeine Namen: erster vorhandener OSM-Adress-Tag, sonst die Gemeinde."""
    for t in ORT_TAGS:
        if (tags.get(t) or "").strip():
            return tags[t].strip()
    return re.sub(r"\s*\(.*\)$", "", gemeinde)  # „Blankenburg (Harz)“ → „Blankenburg“


def osm_behalten(s: dict) -> bool:
    """Keine Warten und Türme. historic=ruins nur mit Burgbezug: ruins=castle, castle_type oder „…burg“ im Namen, dann aber
    kein Gebäude und keine andere Ruinenart (fetch.py lässt z. B. Bahnhofs- und Wartenruinen durch)."""
    t = s.get("tags", {})
    if t.get("man_made") == "tower" or re.search(r"warte\b", t.get("name") or "", re.I):
        return False  # Warten und Türme gehören nicht dazu (in OSM teils als historic=castle)
    if t.get("historic") != "ruins":
        return True
    if t.get("ruins") == "castle" or t.get("castle_type"):
        return True
    return (bool(re.search(r"burg\b", t.get("name") or "", re.I)) and "building" not in t
            and t.get("ruins") in (None, "yes"))


def stand_fuer(objekte: list, alt: dict | None, heute: str) -> str:
    """Das Datum ändert sich nur, wenn sich die Objekte ändern."""
    if alt and alt.get("objekte") == objekte and alt.get("stand"):
        return alt["stand"]
    return heute


BILDER = ROOT / "burgen" / "bilder"   # Vorschaubilder liegen auf der eigenen Seite (fetch.py lädt sie)
BILDER_URL = "/burgen/bilder/"


def bild_datei(datei: str, thumb: str) -> str:
    """Fester lokaler Dateiname: SHA-1 des Commons-Dateinamens, Endung der Vorschau (z. B. .tif → .jpg)."""
    endung = PurePosixPath(urllib.parse.urlsplit(thumb).path).suffix.lower()
    endung = {".jpeg": ".jpg"}.get(endung, endung)
    if endung not in (".jpg", ".png", ".gif", ".webp"):
        endung = ".jpg"
    return hashlib.sha1(datei.encode("utf-8")).hexdigest()[:16] + endung


def eintrag(v: dict, ort_name: str, k: int, commons: dict, bilder: Path = BILDER) -> dict:
    """Ein Objekt für daten.json. Nur diese Felder werden veröffentlicht. Bilder nur, wenn die Datei
    unter bilder/ liegt."""
    d = {"n": anzeigename(v["name"], ort_name), "g": v["g"],
         "y": round(v["lat"], 6), "x": round(v["lon"], 6), "k": k}
    if v.get("o"):
        d["o"] = v["o"]
    if v.get("q"):
        d["q"] = v["q"]
    if str(v.get("wp") or "").startswith("https://de.wikipedia.org/wiki/"):
        d["wp"] = v["wp"]
    if v.get("jahr"):
        d["j"] = str(v["jahr"])  # nur das Jahr aus Wikidata P571
    b = bild_info(v["bild"], commons) if v.get("bild") else None
    name = bild_datei(v["bild"], b["thumb"]) if b and b.get("thumb") else None
    if name and (bilder / name).is_file():
        d["b"] = {"t": BILDER_URL + name, "u": b["urheber"], "l": b["lizenz"]}
        for k, feld in (("lu", "lizenz_url"), ("s", "seite")):
            if str(b.get(feld) or "").startswith(("http://", "https://")):
                d["b"][k] = b[feld]
    return d


def nahe_paare(objekte: list, grenze_m: float = 50) -> list[tuple[dict, dict, float]]:
    """Paare veröffentlichter Objekte, die näher als grenze_m liegen (Hinweis auf Dubletten)."""
    pos = [{"lat": o["y"], "lon": o["x"]} for o in objekte]
    aus = []
    for i in range(len(objekte)):
        for j in range(i + 1, len(objekte)):
            m = abstand_m(pos[i], pos[j])
            if m < grenze_m:
                aus.append((objekte[i], objekte[j], m))
    return aus


def sortierschluessel(s: str) -> str:
    s = s.casefold()
    for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")):
        s = s.replace(a, b)
    return s


def daten(cache: Path, flaechen: list[tuple[str, list]]) -> tuple[dict, int]:
    """Liefert (daten ohne stand, Anzahl der Objekte außerhalb aller Gemeinden)."""
    osm = json.loads((cache / "osm.json").read_text(encoding="utf-8"))
    wd = json.loads((cache / "wikidata.json").read_text(encoding="utf-8"))
    p = cache / "commons.json"
    commons = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    tags = {s["o"]: s.get("tags", {}) for s in osm}
    roh, draussen = [], 0
    weg = [s for s in osm if not osm_behalten(s)]
    if weg:
        namen = ", ".join(s.get("name") or s["o"] for s in weg)
        print(f"  {len(weg)} OSM-Objekte entfernt (Warten, Ruinen ohne Burgbezug): {namen}")
    for v in zusammenfuehren([s for s in osm if osm_behalten(s)], wd):
        gem = gemeinde_fuer(v["lat"], v["lon"], flaechen)
        if gem is None:
            draussen += 1
            print(f"  außerhalb des Kreises: {v['name']}")
            continue
        roh.append((gem, v))
    gemeinden = sorted({g for g, _ in roh}, key=sortierschluessel)
    index = {g: i for i, g in enumerate(gemeinden)}
    objekte = [eintrag(v, ort(tags.get(v.get("o"), {}), gem), index[gem], commons) for gem, v in roh]
    objekte.sort(key=lambda o: (sortierschluessel(gemeinden[o["k"]]), sortierschluessel(o["n"]), o.get("o", ""),
                                o.get("q", "")))
    return {"gruppen": [list(g) for g in GRUPPEN], "gemeinden": gemeinden, "objekte": objekte}, draussen


# ---------------------------------------------------------------------------
# HTML

GRUPPE_NAME = dict(GRUPPEN)
OSM_TYP = {"n": "node", "w": "way", "r": "relation"}


def datum_de(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[0:4]}" if len(iso) == 10 else "unbekannt"


def zahl_text(g: str, n: int) -> str:
    ein, mehr = ZAHLWORT[g]
    return f"{n} {ein if n == 1 else mehr}"


def aufzaehlung(teile: list[str]) -> str:
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def links(o: dict) -> str:
    aus = []
    if o.get("wp"):
        aus.append(f'<a href="{e(o["wp"])}">Wikipedia</a>')
    if o.get("o"):
        aus.append(f'<a href="https://www.openstreetmap.org/{OSM_TYP[o["o"][0]]}/{e(o["o"][1:])}">OpenStreetMap</a>')
    if o.get("q"):
        aus.append(f'<a href="https://www.wikidata.org/wiki/{e(o["q"])}">Wikidata</a>')
    return " · ".join(aus)


def bild_html(o: dict) -> str:
    b = o.get("b")
    if not b:
        return ""
    u = f'<a href="{e(b["s"])}">{e(b["u"])}</a>' if b.get("s") else e(b["u"])
    lz = f'<a href="{e(b["lu"])}">{e(b["l"])}</a>' if b.get("lu") else e(b["l"])
    return (f'<figure class="bg-bild"><img src="{e(b["t"])}" alt="{e(o["n"])}" loading="lazy" decoding="async">'
            f'<figcaption>Foto: {u}, {lz}</figcaption></figure>')


def eintrag_html(i: int, o: dict) -> str:
    meta = [f'<span class="bg-punkt bg-{o["g"]}" aria-hidden="true"></span>{e(GRUPPE_NAME[o["g"]])}']
    if o.get("j"):
        meta.append(f"entstanden {e(o['j'])} (laut Wikidata)")
    if o["g"] == "burgstall":
        meta.append("Lage ungefähr")
    return (f'      <li class="bg-eintrag" id="b-{i}" data-g="{o["g"]}" data-i="{i}">{bild_html(o)}\n'
            f'        <div><h3>{e(o["n"])}</h3>\n'
            f'        <p class="bg-meta">{" · ".join(meta)}</p>\n'
            f'        <p class="bg-links">{links(o)}</p></div></li>')


def liste_html(d: dict) -> str:
    teile = []
    for k, gem in enumerate(d["gemeinden"]):
        eintraege = [eintrag_html(i, o) for i, o in enumerate(d["objekte"]) if o["k"] == k]
        if not eintraege:
            continue
        teile.append(f'    <section class="bg-gemeinde">\n    <h2>{e(gem)}</h2>\n    <ul class="bg-liste">\n'
                     + "\n".join(eintraege) + "\n    </ul>\n    </section>")
    return "\n".join(teile)


def filter_html(d: dict) -> str:
    zaehl = {g: 0 for g, _ in GRUPPEN}
    for o in d["objekte"]:
        zaehl[o["g"]] += 1
    knoepfe = "\n".join(
        f'      <button type="button" aria-pressed="true" data-g="{g}"><span class="bg-punkt bg-{g}" aria-hidden="true">'
        f'</span>{e(name)} <span class="bg-zahl">{zaehl[g]}</span></button>'
        for g, name in GRUPPEN if zaehl[g])
    # Ohne JavaScript wirken die Knöpfe nicht, deshalb erst burgen.js blendet sie ein.
    return (f'    <div id="bg-filter" role="group" aria-label="Nach Gruppe filtern" hidden>\n{knoepfe}\n    </div>')


def jsonld(d: dict, titel: str) -> dict:
    eintraege = []
    for i, o in enumerate(d["objekte"], 1):
        item = {"@type": "LandmarksOrHistoricalBuildings", "name": o["n"],
                "geo": {"@type": "GeoCoordinates", "latitude": o["y"], "longitude": o["x"]}}
        if o.get("b"):
            item["image"] = R.BASIS_URL + o["b"]["t"]
        same = ([f"https://www.wikidata.org/wiki/{o['q']}"] if o.get("q") else []) + ([o["wp"]] if o.get("wp") else [])
        if same:
            item["sameAs"] = same
        eintraege.append({"@type": "ListItem", "position": i, "item": item})
    return {"@context": "https://schema.org", "@type": "ItemList", "name": titel, "itemListElement": eintraege}


QUELLE = ('Daten: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> '
          '(<a href="https://opendatacommons.org/licenses/odbl/">ODbL</a>), '
          '<a href="https://www.wikidata.org/">Wikidata</a> (CC0), Fotos von '
          '<a href="https://commons.wikimedia.org/">Wikimedia Commons</a> mit der Lizenz am Bild, '
          'Gemeindegrenzen VG250 © GeoBasis-DE / BKG (<a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>). '
          'Ohne Gewähr.')


def inhalt(d: dict, titel: str) -> str:
    zaehl = {g: 0 for g, _ in GRUPPEN}
    for o in d["objekte"]:
        zaehl[o["g"]] += 1
    n = len(d["objekte"])
    teile = aufzaehlung([zahl_text(g, zaehl[g]) for g, _ in GRUPPEN if zaehl[g]])
    return f"""    <h1>{e(titel)}</h1>
    <p class="lead">Die Karte zeigt {n} Burgen, Ruinen, Schlösser und Gutshäuser {e(R.IM_KREIS)}: {teile}.
      Die Angaben stammen aus OpenStreetMap und Wikidata, die Fotos von Wikimedia Commons.</p>
{filter_html(d)}
    <div id="bg-karte" role="region" aria-label="Karte der Burgen und Schlösser"></div>
    <p id="bg-anzahl" aria-live="polite">{n} Orte. Die Karte braucht JavaScript, die Liste unten nicht.</p>

{liste_html(d)}

    <h2>Hinweise</h2>
    <p>Die Lage verschwundener Burgen ist ungefähr. Von ihnen sind oft nur Wälle, Gräben oder ein Flurname
      geblieben. Viele Gutshäuser sind heute Wohnhäuser: Bitte respektiert Privatgrund.</p>
    <p>Welche Bauten unter Denkmalschutz stehen, steht im
      <a href="https://lda.sachsen-anhalt.de/denkmalinformationssystem">Denkmalinformationssystem des Landesamts für
      Denkmalpflege und Archäologie Sachsen-Anhalt</a>. Das ist das amtliche Denkmalverzeichnis. Diese Seite übernimmt
      keine Daten daraus.</p>
    <p>Ohne Gewähr. Stand der Daten: {datum_de(d["stand"])}.</p>

    <h2>Quellen und Lizenzen</h2>
    <ul>
      <li>Lage, Namen und Art: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>,
        Lizenz <a href="https://opendatacommons.org/licenses/odbl/">ODbL</a>.</li>
      <li>Entstehungsjahr, Wikipedia-Artikel und weitere Burgen: <a href="https://www.wikidata.org/">Wikidata</a>,
        Lizenz <a href="https://creativecommons.org/publicdomain/zero/1.0/deed.de">CC0</a>.</li>
      <li>Fotos: <a href="https://commons.wikimedia.org/">Wikimedia Commons</a>. Urheber und Lizenz stehen unter
        jedem Foto. Gezeigt werden nur Fotos, bei denen beides angegeben ist.</li>
      <li>Zuordnung zur Gemeinde: Verwaltungsgebiete VG250 © GeoBasis-DE / BKG, Lizenz
        <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>.</li>
    </ul>

    <h2>Fehlt eine Burg? So tragt ihr sie in OpenStreetMap ein</h2>
    <p>Die Liste entsteht aus <a href="https://www.openstreetmap.org/">OpenStreetMap</a> und Wikidata. Wer eine Burg,
      eine Ruine oder ein Schloss vermisst, kann es selbst in OpenStreetMap eintragen. Hilfreich sind diese Merkmale:</p>
    <ul>
      <li><code>historic=castle</code> für Burgen und Schlösser, dazu <code>castle_type=defensive</code> (Burg),
        <code>stately</code> (Schloss) oder <code>manor</code> (Gutshaus)</li>
      <li><code>ruins=yes</code>, wenn nur noch eine Ruine steht</li>
      <li><code>historic=manor</code> für Gutshäuser und Rittergüter</li>
      <li><code>name</code> und, wenn vorhanden, <code>wikidata</code> mit der Kennung aus Wikidata</li>
    </ul>
    <p>Die Änderungen erscheinen hier nach dem nächsten monatlichen Abgleich.</p>"""


def schreibe(pfad: Path, text: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8", newline="\n")


def pruefen(d: dict, alt: dict | None, cache: Path) -> str | None:
    """Gibt einen Grund zurück, wenn die neue Seite nicht veröffentlicht werden soll (sonst None)."""
    wd = json.loads((cache / "wikidata.json").read_text(encoding="utf-8"))
    if any(e.get("bild") for e in wd) and not (cache / "commons.json").exists():
        return "Wikidata nennt Bilder, aber commons.json fehlt (Commons-Abruf ausgefallen?)."
    if alt:
        for name, zaehle in (("Objekte", lambda x: len(x["objekte"])),
                             ("Bilder", lambda x: sum("b" in o for o in x["objekte"]))):
            vorher, jetzt = zaehle(alt), zaehle(d)
            if jetzt < 0.8 * vorher:
                return f"nur {jetzt} {name} statt bisher {vorher} (unter 80 %)."
    return None


def main() -> None:
    cache = HIER / ".cache"
    if not (cache / "osm.json").exists() or not (cache / "wikidata.json").exists():
        print("Kein Cache, die vorhandene Seite bleibt stehen.")
        return
    d, draussen = daten(cache, lade_flaechen(ROOT / "assets" / "gemeinden.geojson"))
    ziel, pfad = ROOT / "burgen", "/burgen/"
    alt_pfad = ziel / "daten.json"
    alt = json.loads(alt_pfad.read_text(encoding="utf-8")) if alt_pfad.exists() else None
    grund = pruefen(d, alt, cache)
    if grund:
        print(f"Abbruch, die vorhandene Seite bleibt stehen: {grund}", file=sys.stderr)
        return
    d = {"stand": stand_fuer(d["objekte"], alt, datetime.date.today().isoformat()), **d}
    n = len(d["objekte"])
    titel = f"Burgen, Schlösser und Ruinen {R.IN_REGION}"
    html = seite(
        titel=titel, pfad=pfad, index=True, karte=True,
        beschreibung=(f"{n} Burgen, Burgruinen, Schlösser und Gutshäuser {R.IM_KREIS} auf einer Karte, "
                      "mit Foto, Entstehungsjahr und Links zu Wikipedia."),
        brotkrumen=[("Start", "/"), ("Burgen und Schlösser", None)],
        inhalt=inhalt(d, titel), quelle=QUELLE, jsonld=jsonld(d, titel),
        extra_head=('<link rel="stylesheet" href="/assets/burgen.css">\n'
                    '  <link rel="stylesheet" href="/assets/vendor/markercluster/MarkerCluster.Default.css">\n'
                    '  <script src="/assets/burgen.js" defer></script>'))
    schreibe(ziel / "index.html", html)
    schreibe(ziel / "daten.json", json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    for a, b, m in nahe_paare(d["objekte"]):
        print(f"Warnung: {a['n']} und {b['n']} liegen {m:.0f} m auseinander (Dublette?)", file=sys.stderr)
    zaehl = {g: sum(o["g"] == g for o in d["objekte"]) for g, _ in GRUPPEN}
    print(f"{n} Objekte in {len(d['gemeinden'])} Gemeinden: {ziel.relative_to(ROOT)}")
    print("  " + ", ".join(f"{g} {zaehl[g]}" for g, _ in GRUPPEN))
    print(f"  {draussen} außerhalb aller Gemeinden entfernt, Stand {d['stand']}")


if __name__ == "__main__":
    main()
