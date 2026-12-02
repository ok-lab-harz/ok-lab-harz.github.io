"""Bus und Bahn, Schritt 2: aus scripts/bahn/.cache/kreis.json (von extrakt.py) die Seite /bus-bahn/ bauen.

Zählt Abfahrten je Haltestelle an einem typischen Werktag (Dienstag), Samstag und Sonntag, fasst Haltepunkte mit
gleichem Namen in der Nähe zu Haltestellen zusammen und wertet je Gemeinde aus. Nur Standardbibliothek.
Daten: gtfs.de, Grundlage DELFI e.V., Lizenz CC BY 4.0. Aufruf: python scripts/bahn/build.py
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import BASIS_URL, R, e, seite  # noqa: E402

CACHE = Path(__file__).resolve().parent / ".cache"
OUT = ROOT / "bus-bahn"
PSEUDO = re.compile(r"\w+_\w+ \d{3} P\d+$")
TYPEN = {0: "Straßenbahn", 2: "Zug", 3: "Bus", 7: "Seilbahn"}
WOCHENTAG = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
TAGNAME = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
# Klassen für die Karte (Abfahrten an einem Werktag), ordinal: eine Farbe hell -> dunkel
KLASSEN = [(0, 0, "keine", "#c3c2b7"), (1, 4, "1–4", "#86b6ef"), (5, 9, "5–9", "#5598e7"), (10, 19, "10–19", "#2a78d6"),
           (20, 49, "20–49", "#1c5cab"), (50, 10**9, "50 und mehr", "#0d366b")]


def de_zahl(x, n=0):
    if x is None:
        return "–"
    return f"{x:,.{n}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def de_datum(d: dt.date) -> str:
    return f"{TAGNAME[d.weekday()]}, {d.day}. {MONATE[d.month - 1]} {d.year}"


def faehrt(dienst: str, tag: dt.date, kal: dict, aus: dict) -> bool:
    s = tag.strftime("%Y%m%d")
    for datum, typ in aus.get(dienst, []):
        if datum == s:
            return typ == 1
    c = kal.get(dienst)
    return bool(c and c["start_date"] <= s <= c["end_date"] and c[WOCHENTAG[tag.weekday()]] == "1")


def stichtage(fahrten: dict, kal: dict, aus: dict, stand: dt.date) -> tuple[dt.date, dt.date, dt.date]:
    """Je ein Dienstag, Samstag und Sonntag aus den zwei Wochen ab Datenstand, jeweils der Tag mit den meisten Fahrten.
    Die Daten mancher Unternehmen reichen nur etwa zwei Wochen voraus; so fallen unvollständige Tage und Feiertage heraus."""
    dienste: dict[str, int] = {}
    for f in fahrten.values():
        dienste[f["dienst"]] = dienste.get(f["dienst"], 0) + 1

    def anzahl(t: dt.date) -> int:
        return sum(n for sid, n in dienste.items() if faehrt(sid, t, kal, aus))

    kandidaten = [stand + dt.timedelta(days=i) for i in range(14)]
    wahl = []
    for wt in (1, 5, 6):
        tage = [t for t in kandidaten if t.weekday() == wt]
        if not tage:
            raise SystemExit("Fahrplandaten reichen nicht für die Stichtage.")
        wahl.append(max(tage, key=lambda t: (anzahl(t), -t.toordinal())))
    return wahl[0], wahl[1], wahl[2]


def aufraeumen(n: str) -> str:
    """„Schierke Schierke Gleis 1“ -> „Schierke“, „Mägdesprung (Harzgerode) (Bus)“ -> „Mägdesprung (Harzgerode)“."""
    n = re.sub(r"\s+Gleis\s+\w+$", "", n)
    n = re.sub(r"\s*\(Bus\)", "", n)
    w = n.split()
    for k in range(1, len(w) // 2 + 1):            # doppelter Ortsname am Anfang
        if w[:k] == w[k:2 * k]:
            w = w[k:]
            break
    return " ".join(w).strip()


def name_norm(n: str) -> str:
    n = aufraeumen(n)
    n = re.sub(r"\s*\([^)]*\)", "", n)            # „Adersleben (Wegeleben), Dorfstr.“ -> „Adersleben, Dorfstr.“
    n = n.replace(",", " ")
    n = re.sub(r"\d+$", "", n.strip())             # „AMEOS Klinikum1“ -> „AMEOS Klinikum“
    return re.sub(r"\s+", " ", n).strip().lower()


def km(a, b) -> float:
    return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 111.2 * math.cos(math.radians(a[0])))


def anzeigename(namen: list[str]) -> str:
    """Den ausführlichsten Namen nehmen, mit Komma zwischen Ort und Haltestelle."""
    mit_komma = [n for n in namen if "," in n]
    n = max(mit_komma or namen, key=len)
    return re.sub(r"\s*\(([^)]*)\),", ",", n).strip()


def main() -> None:
    d = json.loads((CACHE / "kreis.json").read_text("utf-8"))
    kal, aus = d["kalender"], d["ausnahmen"]
    stand = dt.date.fromisoformat(d["stand"])
    tage = stichtage(d["fahrten"], kal, aus, stand)

    # Haltepunkte zu Haltestellen bündeln: gleicher Name (vereinfacht) und höchstens 400 m entfernt
    stellen: list[dict] = []
    zu = {}
    for sid, h in sorted(d["halte"].items(), key=lambda x: x[1]["name"]):
        key = name_norm(h["name"])
        p = (h["lat"], h["lon"])
        st = next((s for s in stellen if km(s["p"], p) < 0.4 and (s["key"] == key or (
            km(s["p"], p) < 0.2 and (s["key"].endswith(key) or key.endswith(s["key"]))))), None)
        if not st:
            st = {"key": key, "p": p, "namen": [], "g": h["g"], "ids": [], "abf": [0, 0, 0], "zeiten": [[], [], []],
                  "zug": [0, 0, 0], "hsb": [0, 0, 0],
                  "linien": set(), "typen": set()}
            stellen.append(st)
        st["namen"].append(aufraeumen(h["name"]))
        st["ids"].append(sid)
        zu[sid] = st

    linien_typ = {}
    brocken_zeiten = [set(), set(), set()]
    gesehen = set()
    zug_gezaehlt = set()
    for tid, f in sorted(d["fahrten"].items()):
        r = d["routen"][f["route"]]
        aktiv = [faehrt(f["dienst"], t, kal, aus) for t in tage]
        if not any(aktiv):
            continue
        # Hilfspunkte ohne Fahrgastwechsel (z. B. „Wernigerode Wd_Wdt 001 P1“) weglassen
        halte_f = [h for h in f["halte"] if not PSEUDO.search(d["halte"][h[1]]["name"])]
        if not halte_f:
            continue
        # Dieselbe Fahrt kann in beiden Fahrplänen oder unter zwei Betreibern stehen: über Lage und Zeiten erkennen
        sig = (tuple(aktiv), tuple((round(d["halte"][sid]["lat"], 2), round(d["halte"][sid]["lon"], 2), z[:5])
                                    for _, sid, z, _, _ in halte_f))
        if sig in gesehen:
            continue
        gesehen.add(sig)
        ist_hsb = "schmalspur" in d["agencies"].get(r["agency"], "").lower()
        if ist_hsb and "brocken" in d["halte"][halte_f[-1][1]]["name"].lower() and len(halte_f) > 1:
            for k in range(3):
                if aktiv[k]:
                    brocken_zeiten[k].add(halte_f[-1][2][:5])
        for _, sid, zeit, kein_einstieg, _ in halte_f:
            if kein_einstieg:
                continue
            st = zu[sid]
            st["linien"].add((d["agencies"].get(r["agency"], ""), r["kurz"]))
            st["typen"].add(r["typ"])
            for k in range(3):
                if aktiv[k]:
                    # Züge stehen teils doppelt (zwei Datenquellen je Betreiber): gleiche Abfahrtsminute nur einmal zählen
                    if r["typ"] == 2:
                        schluessel = (id(st), k, zeit[:5])
                        if schluessel in zug_gezaehlt:
                            continue
                        zug_gezaehlt.add(schluessel)
                    st["abf"][k] += 1
                    st["zeiten"][k].append(zeit)
                    if ist_hsb:
                        st["hsb"][k] += 1
                    elif r["typ"] == 2:
                        st["zug"][k] += 1
        linien_typ[(r["agency"], r["kurz"])] = r["typ"]
    brocken = [len(z) for z in brocken_zeiten]

    for st in stellen:
        st["name"] = anzeigename(st["namen"])
        st["erste"] = min(st["zeiten"][0])[:5] if st["zeiten"][0] else None
        st["letzte"] = max(st["zeiten"][0])[:5] if st["zeiten"][0] else None
        st["abends"] = sum(1 for z in st["zeiten"][0] if z >= "20:00:00")
    stellen = [s for s in stellen if any(s["abf"])] + [s for s in stellen if not any(s["abf"])]
    bedient = [s for s in stellen if s["abf"][0] > 0]

    # je Gemeinde
    namen_g = sorted({s["g"] for s in stellen})
    gem = []
    for g in namen_g:
        ss = [s for s in stellen if s["g"] == g]
        w = [s["abf"][0] for s in ss]
        gem.append({"name": g, "stellen": len(ss), "werktag": sum(w),
                    "median": statistics.median(w) if w else 0,
                    "ohne_so": sum(1 for s in ss if s["abf"][0] > 0 and s["abf"][2] == 0),
                    "wenig": sum(1 for s in ss if 0 < s["abf"][0] < 5),
                    "abends": sum(1 for s in ss if s["abends"] > 0)})
    for g in gem:
        g["anteil_so"] = 100 * (1 - g["ohne_so"] / max(1, sum(1 for s in stellen if s["g"] == g["name"] and s["abf"][0] > 0)))

    n = len(bedient)
    ohne_so = sum(1 for s in bedient if s["abf"][2] == 0)
    ohne_sa = sum(1 for s in bedient if s["abf"][1] == 0)
    wenig = sum(1 for s in bedient if s["abf"][0] < 5)
    kein_abend = sum(1 for s in bedient if s["abends"] == 0)
    summe = [sum(s["abf"][k] for s in stellen) for k in range(3)]
    top = sorted(bedient, key=lambda s: -s["abf"][0])[:5]
    betreiber = sorted({a for s in stellen for a, _ in s["linien"] if a})
    linien = {(a, k) for s in stellen for a, k in s["linien"]}
    bus = sum(1 for x in linien_typ.values() if x == 3)
    tram = any(x == 0 for x in linien_typ.values())
    bahnhoefe = sorted((s for s in stellen if s["zug"][0] or s["hsb"][0] or s["zug"][2] or s["hsb"][2]),
                       key=lambda s: -(s["zug"][0] + s["hsb"][0]))
    n_bf = sum(1 for s in bahnhoefe if any(s["zug"]))
    n_hsb = sum(1 for s in bahnhoefe if any(s["hsb"]))
    bf_tab = "".join(
        f'<tr><th scope="row">{e(s["name"])}</th><td>{de_zahl(s["zug"][0])}</td><td>{de_zahl(s["zug"][2])}</td>'
        f'<td>{de_zahl(s["hsb"][0])}</td><td>{de_zahl(s["hsb"][2])}</td></tr>' for s in bahnhoefe)
    zug_top = max(bahnhoefe, key=lambda s: s["zug"][0]) if bahnhoefe else None

    def klasse(w):
        return next(i for i, (a, b, *_rest) in enumerate(KLASSEN) if a <= w <= b)

    punkte = [[round(s["p"][0], 5), round(s["p"][1], 5), s["name"], s["abf"][0], s["abf"][1], s["abf"][2],
               s["erste"] or "", s["letzte"] or "", klasse(s["abf"][0])] for s in stellen]
    legende = "".join(f'<li><i style="background:{f}"></i>{e(t)}</li>' for _, _, t, f in KLASSEN)

    gmax = max(100 - g["anteil_so"] for g in gem) or 1
    gem_sort = sorted(gem, key=lambda g: g["anteil_so"])
    g_balken = "".join(
        f'<li><span class="n"><a href="/orte/{e(slug(g["name"]))}/">{e(g["name"])}</a></span>'
        f'<span class="b"><span style="width:{(100 - g["anteil_so"]) / gmax * 100:.1f}%"></span></span>'
        f'<span class="w">{de_zahl(100 - g["anteil_so"])} %</span></li>' for g in gem_sort)
    g_tab = "".join(
        f'<tr><th scope="row">{e(g["name"])}</th><td>{g["stellen"]}</td><td>{de_zahl(g["werktag"])}</td>'
        f'<td>{de_zahl(g["median"])}</td><td>{g["wenig"]}</td><td>{g["ohne_so"]}</td><td>{g["abends"]}</td></tr>'
        for g in sorted(gem, key=lambda g: g["name"]))
    di, sa, so = tage

    faq = [
        ("Wie oft fährt der Bus in meinem Ort?",
         f"Auf der Karte steht jede Haltestelle mit der Zahl der Abfahrten an einem Werktag ({de_datum(di)}), am Samstag und "
         f"am Sonntag sowie der ersten und letzten Abfahrt. Grundlage ist der Fahrplan aller Verkehrsunternehmen."),
        ("Warum fährt bei mir am Wochenende kaum etwas?",
         f"Viele Linien im ländlichen Raum sind vor allem Schulbusse. Sie fahren an Schultagen, abends und am Wochenende "
         f"kaum. Von {de_zahl(n)} Haltestellen, an denen werktags etwas fährt, haben {de_zahl(ohne_so)} am Sonntag keine "
         f"einzige Abfahrt."),
        ("Sind Rufbusse enthalten?",
         "Nur, wenn sie mit festen Zeiten im Fahrplan stehen. Fahrten, die man vorher bestellen muss, sind im Fahrplan oft "
         "nicht von normalen Fahrten zu unterscheiden. Ob eine Fahrt angemeldet werden muss, steht in der Fahrplanauskunft "
         "des Verkehrsunternehmens."),
        ("Woher kommen die Daten?",
         "Aus den bundesweiten Fahrplänen für Nah- und Regionalverkehr im Format GTFS, den gtfs.de aus den Daten von DELFI e.V. erstellt, dem Verbund der "
         "Länder für die Fahrplanauskunft. Lizenz: CC BY 4.0. Diese Seite wird wöchentlich neu berechnet."),
    ]
    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset", "name": f"Abfahrten an Haltestellen {R.IM_KREIS}",
         "description": "Abfahrten je Haltestelle an einem Werktag, Samstag und Sonntag aus dem GTFS-Fahrplan.",
         "url": f"{BASIS_URL}/bus-bahn/", "inLanguage": "de", "isAccessibleForFree": True,
         "license": "https://creativecommons.org/licenses/by/4.0/", "dateModified": stand.isoformat(),
         "creator": {"@type": "Organization", "name": R.MARKE, "url": f"{BASIS_URL}/"},
         "isBasedOn": "https://gtfs.de/",
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASIS_URL}/bus-bahn/data.json"}]},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
    top_html = "".join(f"<li>{e(s['name'])} <span class=\"zusatz\">{de_zahl(s['abf'][0])} Abfahrten</span></li>" for s in top)

    inhalt = f"""<header class="dm-kopf">
  <h1>Bus und Bahn {R.IN_REGION}: Wie oft fährt was?</h1>
  <p class="lead">Jede Haltestelle im {R.KREIS} mit der Zahl der Abfahrten an einem Werktag, am Samstag und am Sonntag. Wo fährt den ganzen Tag etwas, wo nur der Schulbus, und wo steht man am Wochenende allein an der Haltestelle?</p>
</header>

<aside class="ws-hinweis" aria-label="Hinweis zu den Daten">
  <p><strong>Was der Fahrplan nicht verrät:</strong> Rufbusse, die man vorher bestellen muss, sind nicht immer als solche erkennbar, und Ausfälle oder Verspätungen stehen in keinem Fahrplan. Gezählt wird, was laut Plan fahren soll.</p>
</aside>

<section aria-labelledby="bb-kurz">
  <h2 id="bb-kurz">Das Wichtigste in Zahlen</h2>
  <div class="kacheln">
    <div class="kachel"><span class="zahl">{de_zahl(n)}</span><span>Haltestellen mit Abfahrten am Werktag</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(summe[0])}</span><span>Abfahrten an einem Werktag, {de_zahl(summe[2])} am Sonntag</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(100 * ohne_so / n)} %</span><span>der Haltestellen ohne Sonntagsverkehr</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(100 * kein_abend / n)} %</span><span>ohne Abfahrt nach 20 Uhr (werktags)</span></div>
  </div>
  <p>Gezählt wurde am {de_datum(di)}, {de_datum(sa)} und {de_datum(so)}. {de_zahl(wenig)} Haltestellen haben werktags weniger als fünf Abfahrten, {de_zahl(ohne_sa)} am Samstag gar keine. Unterwegs sind {bus} Buslinien{', die Straßenbahn Halberstadt' if tram else ''}, Regionalzüge und die Harzer Schmalspurbahnen, betrieben von {len(betreiber)} Unternehmen. Am meisten fährt an diesen Haltestellen:</p>
  <ol class="eintraege">{top_html}</ol>
</section>

<section aria-labelledby="bb-karte">
  <h2 id="bb-karte">Alle Haltestellen auf der Karte</h2>
  <form class="suche" id="bb-filter" role="search" aria-label="Haltestellen anzeigen">
    <label>Tag<select id="bb-tag"><option value="0">Werktag</option><option value="1">Samstag</option><option value="2">Sonntag</option></select></label>
    <label>Haltestelle suchen<input type="search" id="bb-q" placeholder="z. B. Thale, Bahnhof" autocomplete="off"></label>
  </form>
  <div class="wa-karte" id="bb-karte-box" role="region" aria-label="Karte der Haltestellen nach Zahl der Abfahrten"></div>
  <ul class="dm-legende wa-legende" aria-label="Legende: Abfahrten am gewählten Tag">{legende}</ul>
  <script type="application/json" id="bb-daten">{json.dumps({"punkte": punkte, "klassen": [[a, b, f] for a, b, _, f in KLASSEN]}, ensure_ascii=False, separators=(",", ":"))}</script>
  <p class="klein">Ein Klick auf einen Punkt zeigt Abfahrten, erste und letzte Fahrt. Kartengrundlage © OpenStreetMap-Mitwirkende.</p>
</section>

<section aria-labelledby="bb-zug">
  <h2 id="bb-zug">Züge und Harzer Schmalspurbahnen</h2>
  <p>{de_zahl(n_bf)} Bahnhöfe und Haltepunkte im Landkreis werden von Regionalzügen angefahren, {de_zahl(n_hsb)} von den Harzer Schmalspurbahnen.{(' Am meisten Züge halten in ' + e(zug_top['name']) + ' (' + de_zahl(zug_top['zug'][0]) + ' Abfahrten am Werktag).') if zug_top and zug_top['zug'][0] else ''} Auf den Brocken fahren laut Fahrplan {de_zahl(brocken[0])} Züge an einem Werktag, {de_zahl(brocken[1])} am Samstag und {de_zahl(brocken[2])} am Sonntag. Die Schmalspurbahnen sind zugleich Ausflugsziel und Nahverkehr: Sie verbinden Wernigerode, Nordhausen und Quedlinburg über den Harz und halten in vielen kleinen Orten, die sonst nur der Bus erreicht.</p>
  <details class="ws-tabelle"><summary>Alle {len(bahnhoefe)} Bahnhöfe und Haltepunkte</summary>
  <div class="dm-tabelle-wrap"><table class="dm-tabelle ws-tab bb-bf">
    <caption>Abfahrten je Bahnhof: Regionalzüge und Harzer Schmalspurbahnen (HSB)</caption>
    <thead><tr><th scope="col">Bahnhof</th><th scope="col">Züge werktags</th><th scope="col">Züge sonntags</th><th scope="col">HSB werktags</th><th scope="col">HSB sonntags</th></tr></thead>
    <tbody>{bf_tab}</tbody>
  </table></div>
  </details>
</section>

<section aria-labelledby="bb-gemeinden">
  <h2 id="bb-gemeinden">Sonntags abgehängt: die Gemeinden im Vergleich</h2>
  <p>Anteil der Haltestellen, an denen werktags etwas fährt, sonntags aber nicht.</p>
  <figure class="dm-figur">
    <ol class="wa-vergleich alle">{g_balken}</ol>
    <figcaption>Haltestellen mit Werktagsverkehr, aber ohne Abfahrt am {de_datum(so)}. Daten: gtfs.de / DELFI e.V., CC BY 4.0.</figcaption>
  </figure>
  <details class="ws-tabelle"><summary>Alle Werte je Gemeinde</summary>
  <div class="dm-tabelle-wrap"><table class="dm-tabelle ws-tab"><thead><tr><th scope="col">Gemeinde</th><th scope="col">Haltestellen</th><th scope="col">Abfahrten werktags</th><th scope="col">Median je Haltestelle</th><th scope="col">unter 5 werktags</th><th scope="col">ohne Sonntag</th><th scope="col">mit Abfahrt nach 20 Uhr</th></tr></thead><tbody>{g_tab}</tbody></table></div>
  </details>
</section>

<section class="dm-text" aria-labelledby="bb-faq">
  <h2 id="bb-faq">Häufige Fragen</h2>
  <div class="dm-faq">{faq_html}</div>
</section>

<section class="dm-text" aria-labelledby="bb-daten-h">
  <h2 id="bb-daten-h">Über die Daten</h2>
  <p>Grundlage sind die Fahrpläne für Nah- und Regionalverkehr in Deutschland im Format GTFS von gtfs.de, erstellt aus den Daten von DELFI e.V. (Lizenz CC BY 4.0, Haltestellenlagen teils aus OpenStreetMap). Haltepunkte mit gleichem Namen, die höchstens 400 m auseinanderliegen, sind zu einer Haltestelle zusammengefasst, etwa beide Straßenseiten. Gezählt werden Abfahrten, an denen man einsteigen kann. Als Stichtage dienen ein Dienstag, ein Samstag und ein Sonntag aus den zwei Wochen nach dem Datenstand, jeweils der Tag mit den meisten Fahrten, damit Feiertage und unvollständige Fahrplandaten nicht verzerren.</p>
  <p>Fahrplandaten Stand {de_datum(stand)}. Alle Werte je Haltestelle gibt es als <a href="/bus-bahn/data.json">JSON-Datei</a>.</p>
</section>"""

    quelle = ('Daten: <a href="https://gtfs.de/">gtfs.de</a>, Grundlage DELFI e.V., '
              '<a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, ausgewertet. Ohne Gewähr.')
    html = seite(
        titel=f"Bus und Bahn {R.IN_REGION}: Abfahrten an jeder Haltestelle | {R.MARKE}",
        beschreibung=(f"Wie oft fährt der Bus? {de_zahl(n)} Haltestellen {R.IM_KREIS} mit Abfahrten werktags, samstags und "
                      f"sonntags. {de_zahl(100 * ohne_so / n)} % haben sonntags keinen Bus."),
        pfad="/bus-bahn/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Bus und Bahn", None)], jsonld=jsonld, karte=True,
        extra_head=('<link rel="stylesheet" href="/assets/duerre.css">\n  <link rel="stylesheet" href="/assets/wasser.css">\n'
                    '  <link rel="stylesheet" href="/assets/wald.css">\n  <script defer src="/assets/bus-bahn.js"></script>'),
        quelle=quelle)
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")
    daten = {"quelle": "gtfs.de, Grundlage DELFI e.V., CC BY 4.0", "stand": stand.isoformat(),
             "stichtage": [t.isoformat() for t in tage],
             "haltestellen": [{"name": s["name"], "gemeinde": s["g"], "lat": s["p"][0], "lon": s["p"][1],
                               "abfahrten": dict(zip(("werktag", "samstag", "sonntag"), s["abf"])),
                               "erste": s["erste"], "letzte": s["letzte"]} for s in stellen],
             "gemeinden": gem}
    (OUT / "data.json").write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")
    print(f"{len(stellen)} Haltestellen ({n} werktags bedient), Werktag {summe[0]} Abfahrten, ohne Sonntag {ohne_so}, "
          f"Stichtage {', '.join(map(str, tage))}")


def slug(text: str) -> str:
    import unicodedata
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60].strip("-") or "eintrag"


if __name__ == "__main__":
    main()
