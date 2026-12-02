"""Klima am Brocken: lange Messreihe der DWD-Station Brocken (722) im Vergleich zu Quedlinburg (4032).

Lädt die Klima-Tageswerte (KL) vom Open-Data-Server des Deutschen Wetterdienstes, rechnet Jahreswerte
(Temperatur, Frost-, Eis- und Sommertage, Niederschlag, Sonnenscheindauer) und Winterwerte (Schneetage)
und erzeugt `brocken/index.html` und `brocken/data.json`.
Nur Standardbibliothek. Aufruf: python scripts/brocken/build.py
"""
from __future__ import annotations

import datetime as dt
import io
import json
import statistics
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import BASIS_URL, R, e, seite  # noqa: E402

CACHE = Path(__file__).resolve().parent / ".cache"
OUT = ROOT / "brocken"
KLIMA = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl"
REFERENZ = (1961, 1990)     # WMO-Referenzperiode, Basis für die Abweichungen
NEU = (1991, 2020)          # aktuelle Vergleichsperiode

GIPFEL = R.KLIMA_GIPFEL          # (722, "Brocken", 1141)
VORLAND = R.KLIMA_VORLAND        # (4032, "Quedlinburg", 122)


# ---------------------------------------------------------------- Laden

def holen(url: str, ziel: Path, max_alter_h: float) -> bytes:
    if ziel.exists() and (dt.datetime.now().timestamp() - ziel.stat().st_mtime) < max_alter_h * 3600:
        return ziel.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": f"{R.UA}-brocken"})
    with urllib.request.urlopen(req, timeout=180) as r:
        daten = r.read()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_bytes(daten)
    return daten


def verzeichnis(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": f"{R.UA}-brocken"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def zahl(w: str | None) -> float | None:
    try:
        x = float(w)
    except (TypeError, ValueError):
        return None
    return None if x <= -999 else x


def tageswerte(sid: int) -> dict[dt.date, dict]:
    """Alle Klima-Tageswerte einer Station: historisch (wöchentlich neu) und aktuell (täglich neu)."""
    sid5 = f"{sid:05d}"
    liste = verzeichnis(f"{KLIMA}/historical/")
    hist = sorted({t.split('"')[0] for t in liste.split('href="')[1:] if t.startswith(f"tageswerte_KL_{sid5}_")})
    werte: dict[dt.date, dict] = {}
    for teil, name, alter in [("historical", n, 24 * 7) for n in hist] + [("recent", f"tageswerte_KL_{sid5}_akt.zip", 6)]:
        z = zipfile.ZipFile(io.BytesIO(holen(f"{KLIMA}/{teil}/{name}", CACHE / name, alter)))
        produkt = next(n for n in z.namelist() if n.startswith("produkt_"))
        zeilen = [l for l in z.read(produkt).decode("latin-1").splitlines() if l.strip()]
        kopf = [k.strip() for k in zeilen[0].split(";")]
        for l in zeilen[1:]:
            d = dict(zip(kopf, (w.strip() for w in l.split(";"))))
            s = d["MESS_DATUM"]
            tag = dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
            werte[tag] = {k: zahl(d.get(k)) for k in ("TMK", "TXK", "TNK", "RSK", "SHK_TAG", "SDK", "FX")}
    return werte


# ---------------------------------------------------------------- Rechnen

def rund(x: float | None, n: int = 1) -> float | None:
    return None if x is None else round(x, n)


def tage_im_jahr(j: int) -> int:
    return 366 if (j % 4 == 0 and (j % 100 != 0 or j % 400 == 0)) else 365


def jahreswerte(werte: dict[dt.date, dict], bis: dt.date) -> list[dict]:
    """Jahreswerte; ein Wert gilt nur, wenn höchstens 5 Tage fehlen. Das laufende Jahr wird nicht gewertet."""
    nach_jahr: dict[int, list[dict]] = {}
    for d, w in werte.items():
        nach_jahr.setdefault(d.year, []).append(w)
    out = []
    for j in sorted(nach_jahr):
        if j >= bis.year:
            continue
        ws, voll = nach_jahr[j], tage_im_jahr(j) - 5

        def reihe(k):
            v = [w[k] for w in ws if w[k] is not None]
            return v if len(v) >= voll else None

        tm, tx, tn, rr, sd = reihe("TMK"), reihe("TXK"), reihe("TNK"), reihe("RSK"), reihe("SDK")
        out.append({
            "jahr": j,
            "tm": rund(statistics.fmean(tm), 2) if tm else None,
            "frost": sum(v < 0 for v in tn) if tn else None,
            "eis": sum(v < 0 for v in tx) if tx else None,
            "sommer": sum(v >= 25 for v in tx) if tx else None,
            "tmax": max(tx) if tx else None,
            "tmin": min(tn) if tn else None,
            "rr": round(sum(rr)) if rr else None,
            "sonne": round(sum(sd)) if sd else None,
        })
    return out


def winterwerte(werte: dict[dt.date, dict], bis: dt.date) -> list[dict]:
    """Schneewinter von Juli bis Juni, benannt nach dem Endjahr (2025 = Winter 2024/25).
    Gültig, wenn die Schneehöhe von November bis März an mindestens 145 Tagen gemeldet ist
    (manche Stationen melden im Sommer keine Schneehöhe)."""
    nach: dict[int, list[float]] = {}
    kern: dict[int, int] = {}
    for d, w in werte.items():
        ende = d.year + 1 if d.month >= 7 else d.year
        if w["SHK_TAG"] is not None:
            nach.setdefault(ende, []).append(w["SHK_TAG"])
            if d.month in (11, 12, 1, 2, 3):
                kern[ende] = kern.get(ende, 0) + 1
    out = []
    for ende in sorted(nach):
        if dt.date(ende, 6, 30) >= bis:
            continue
        v = nach[ende]
        if kern.get(ende, 0) < 145:
            continue
        out.append({"winter": ende, "schneetage": sum(x >= 1 for x in v), "max": round(max(v))})
    return out


def mittel(reihe: list[dict], key: str, von: int, bis: int, feld: str = "jahr", anteil: float = 0.75) -> float | None:
    """Mittelwert über einen Zeitraum; nur, wenn mindestens `anteil` der Jahre gültig sind."""
    v = [r[key] for r in reihe if von <= r[feld] <= bis and r[key] is not None]
    return statistics.fmean(v) if v and len(v) >= (bis - von + 1) * anteil else None


def auswerten(sid: int, name: str) -> dict:
    werte = tageswerte(sid)
    stand = max(d for d, w in werte.items() if w["TMK"] is not None)
    jahre = jahreswerte(werte, stand)
    winter = winterwerte(werte, stand)
    ref = mittel(jahre, "tm", *REFERENZ)
    for j in jahre:
        j["abw"] = rund(j["tm"] - ref, 2) if j["tm"] is not None and ref is not None else None
    # Rekorde über die ganze Reihe (nur gültige Tage)
    tx = [(w["TXK"], d) for d, w in werte.items() if w["TXK"] is not None]
    tn = [(w["TNK"], d) for d, w in werte.items() if w["TNK"] is not None]
    sh = [(w["SHK_TAG"], d) for d, w in werte.items() if w["SHK_TAG"] is not None]
    fx = [(w["FX"], d) for d, w in werte.items() if w["FX"] is not None]
    rek = lambda paar: {"wert": paar[0], "datum": paar[1].isoformat()}  # noqa: E731
    return {
        "id": sid, "name": name, "stand": stand.isoformat(), "beginn": min(werte).isoformat(),
        "jahre": jahre, "winter": winter, "referenz_tm": rund(ref, 2),
        "rekorde": {"tmax": rek(max(tx)), "tmin": rek(min(tn)), "schnee": rek(max(sh)) if sh else None,
                    "wind": rek(max(fx)) if fx else None},
    }


# ---------------------------------------------------------------- Text

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


def de_zahl(x: float | None, nach: int = 0) -> str:
    if x is None:
        return "–"
    s = f"{x:,.{nach}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return s.replace("-", "−")


def de_datum(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def zeitraeume(stand: dt.date) -> list[tuple[int, int, str]]:
    letzt = stand.year - 1
    return [(1901, 1930, "1901–1930"), (1931, 1960, "1931–1960"), (REFERENZ[0], REFERENZ[1], f"{REFERENZ[0]}–{REFERENZ[1]}"),
            (NEU[0], NEU[1], f"{NEU[0]}–{NEU[1]}"), (letzt - 9, letzt, f"{letzt - 9}–{letzt}")]


def kennzahlen(s: dict, von: int, bis: int) -> dict:
    zehn = bis - von < 15   # die letzten zehn Jahre: etwas mehr Lücken zulassen
    a = 0.6 if zehn else 0.75
    return {k: mittel(s["jahre"], k, von, bis, anteil=a) for k in ("tm", "frost", "eis", "sommer", "rr", "sonne")} | {
        "schnee": mittel(s["winter"], "schneetage", von, bis, "winter", anteil=a)}


def erzeugen(g: dict, v: dict) -> None:
    stand = dt.date.fromisoformat(g["stand"])
    zr = zeitraeume(stand)
    kg = {z[2]: kennzahlen(g, z[0], z[1]) for z in zr}
    kv = {z[2]: kennzahlen(v, z[0], z[1]) for z in zr}
    ref, letzt = zr[2][2], zr[4][2]
    gref, gl = kg[ref], kg[letzt]
    plus = gl["tm"] - gref["tm"]
    vplus = (kv[letzt]["tm"] - kv[ref]["tm"]) if kv[letzt]["tm"] and kv[ref]["tm"] else None
    gueltig = [j for j in g["jahre"] if j["tm"] is not None]
    waermste = sorted(gueltig, key=lambda j: -j["tm"])[:5]
    kaelteste = sorted(gueltig, key=lambda j: j["tm"])[:3]
    w_text = ", ".join(f"{j['jahr']} ({de_zahl(j['tm'], 1)} °C)" for j in waermste)
    k_text = ", ".join(f"{j['jahr']} ({de_zahl(j['tm'], 1)} °C)" for j in kaelteste)
    in_letzten = sum(1 for j in waermste if j["jahr"] > stand.year - 12)
    fehlend = [j["jahr"] for j in g["jahre"] if j["tm"] is None] + [
        j for j in range(int(g["beginn"][:4]), stand.year) if j not in {x["jahr"] for x in g["jahre"]}]
    fehlend = sorted(set(fehlend))
    v_fehlend = sorted({j for j in range(int(v["beginn"][:4]), stand.year)} - {x["jahr"] for x in v["jahre"] if x["tm"] is not None})
    rk = g["rekorde"]
    hoehe_g, hoehe_v = GIPFEL[2], VORLAND[2]
    rr_g, rr_v = gref["rr"], kv[ref]["rr"]
    schnee_l = gl["schnee"]
    schnee_n = [w for w in g["winter"] if w["winter"] > stand.year - 10]

    def zelle(x, n=0, einheit=""):
        return f"<td>{de_zahl(x, n)}{einheit if x is not None else ''}</td>"

    def zeilen(k: dict) -> str:
        reihen = [("Mitteltemperatur", "tm", 1, " °C"), ("Frosttage (Tiefstwert unter 0 °C)", "frost", 0, ""),
                  ("Eistage (ganztags unter 0 °C)", "eis", 0, ""), ("Sommertage (25 °C und mehr)", "sommer", 1, ""),
                  ("Niederschlag", "rr", 0, " mm"), ("Sonnenstunden", "sonne", 0, " h"),
                  ("Tage mit Schneedecke je Winter", "schnee", 0, "")]
        return "".join(f'<tr><th scope="row">{t}</th>' + "".join(zelle(k[z[2]][key], n, ein) for z in zr) + "</tr>"
                       for t, key, n, ein in reihen)

    kopf = "".join(f'<th scope="col">{z[2]}</th>' for z in zr)
    tab_g, tab_v = zeilen(kg), zeilen(kv)

    faq = [
        ("Wie stark hat sich der Brocken erwärmt?",
         f"Im Mittel der Jahre {zr[4][2]} war es auf dem Brocken {de_zahl(gl['tm'], 1)} °C warm, im Mittel {ref} "
         f"{de_zahl(gref['tm'], 1)} °C. Das sind {de_zahl(plus, 1)} Grad mehr in rund 30 Jahren."
         + (f" In Quedlinburg im Harzvorland waren es im selben Vergleich {de_zahl(vplus, 1)} Grad mehr." if vplus else "")),
        ("Liegt auf dem Brocken noch Schnee?",
         f"Ja, aber kürzer. Im Mittel {ref} lag an {de_zahl(gref['schnee'])} Tagen im Winter eine Schneedecke, in den Wintern "
         f"seit {stand.year - 10}/{str(stand.year - 9)[2:]} waren es im Mittel {de_zahl(schnee_l)} Tage." if schnee_l else
         f"Im Mittel {ref} lag an {de_zahl(gref['schnee'])} Tagen im Winter eine Schneedecke."),
        ("Warum regnet es auf dem Brocken so viel mehr als in Quedlinburg?",
         f"Westwinde treiben feuchte Luft gegen den Harz. Sie steigt auf, kühlt ab und regnet sich ab. Auf dem Brocken fielen "
         f"{ref} im Mittel {de_zahl(rr_g)} mm Niederschlag im Jahr, in Quedlinburg im Regenschatten auf der Ostseite nur "
         f"{de_zahl(rr_v)} mm, also rund ein Viertel." if rr_g and rr_v else
         "Westwinde treiben feuchte Luft gegen den Harz, sie steigt auf und regnet sich ab. Im Osten bleibt es trocken."),
        ("Was war der heißeste und der kälteste Tag auf dem Brocken?",
         f"Den höchsten Wert maß die Station am {de_datum(rk['tmax']['datum'])} mit {de_zahl(rk['tmax']['wert'], 1)} °C, "
         f"den tiefsten am {de_datum(rk['tmin']['datum'])} mit {de_zahl(rk['tmin']['wert'], 1)} °C."
         + (f" Die höchste Schneedecke lag am {de_datum(rk['schnee']['datum'])} mit {de_zahl(rk['schnee']['wert'])} cm."
            if rk.get("schnee") else "")),
        ("Ist eine einzelne Station aussagekräftig?",
         "Für den Trend ja: Die Reihe ist lang, der Standort hat sich kaum verändert, und auf dem Gipfel gibt es weder Stadt "
         "noch Bebauung, die die Werte aufheizt. Für ein einzelnes Jahr gilt das nur eingeschränkt, deshalb vergleicht diese "
         "Seite Mittelwerte über mehrere Jahre."),
        ("Woher kommen die Daten?",
         "Vom Deutschen Wetterdienst (DWD). Er stellt die täglichen Messwerte seiner Stationen frei als Open Data bereit. "
         "Diese Seite lädt sie jeden Tag neu und rechnet daraus Jahres- und Winterwerte."),
    ]

    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset",
         "name": "Klima am Brocken seit 1896",
         "description": (f"Jahreswerte der DWD-Station Brocken ({hoehe_g} m) seit {g['beginn'][:4]}: Mitteltemperatur, Abweichung "
                         f"von {ref}, Frost-, Eis- und Sommertage, Niederschlag, Sonnenscheindauer und Schneetage, im Vergleich "
                         f"mit Quedlinburg ({hoehe_v} m)."),
         "url": f"{BASIS_URL}/brocken/", "inLanguage": "de", "isAccessibleForFree": True,
         "dateModified": stand.isoformat(), "temporalCoverage": f"{g['beginn']}/{stand.isoformat()}",
         "spatialCoverage": {"@type": "Place", "name": "Brocken, Harz",
                             "geo": {"@type": "GeoCoordinates", "latitude": 51.7986, "longitude": 10.6183}},
         "creator": {"@type": "Organization", "name": R.MARKE, "url": f"{BASIS_URL}/"},
         "isBasedOn": KLIMA + "/",
         "license": "https://www.dwd.de/DE/service/copyright/copyright_artikel.html",
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json",
                           "contentUrl": f"{BASIS_URL}/brocken/data.json"}]},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)

    lueckentext = (f"In den Jahren {', '.join(map(str, fehlend))} fehlen am Brocken zu viele Tageswerte für ein Jahresmittel; "
                   f"diese Jahre bleiben in den Grafiken leer.") if fehlend else ""
    v_lueckentext = (f"In Quedlinburg fehlen die Jahre {v_fehlend[0]} bis {v_fehlend[-1]}" if len(v_fehlend) > 2 and
                     v_fehlend[-1] - v_fehlend[0] == len(v_fehlend) - 1 else
                     f"In Quedlinburg fehlen die Jahre {', '.join(map(str, v_fehlend))}") if v_fehlend else ""

    inhalt = f"""<header class="dm-kopf">
  <h1>Klima am Brocken: {de_zahl(plus, 1)} Grad wärmer</h1>
  <p class="lead">Auf dem Brocken misst der Deutsche Wetterdienst seit {g['beginn'][:4]}. Die lange Reihe zeigt, wie sich das Klima auf dem höchsten Berg Norddeutschlands verändert: wärmer, weniger Frost, weniger Schnee. Zum Vergleich: Quedlinburg im Harzvorland, rund 35 km entfernt und fast 1000 m tiefer.</p>
</header>

<section aria-labelledby="kl-kurz">
  <h2 id="kl-kurz">Das Wichtigste in Zahlen</h2>
  <div class="kacheln">
    <div class="kachel"><span class="zahl">{de_zahl(gl['tm'], 1)} °C</span><span>Jahresmittel {letzt}, früher {de_zahl(gref['tm'], 1)} °C ({ref})</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(gl['eis'])}</span><span>Eistage im Jahr (Mittel {letzt}), früher {de_zahl(gref['eis'])}</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(schnee_l)}</span><span>Tage mit Schneedecke je Winter seit {stand.year - 10}/{str(stand.year - 9)[2:]}, früher {de_zahl(gref['schnee'])}</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(rk['tmax']['wert'], 1)} °C</span><span>höchster Wert seit {g['beginn'][:4]}, am {de_datum(rk['tmax']['datum'])}</span></div>
  </div>
</section>

<section aria-labelledby="kl-streifen">
  <h2 id="kl-streifen">Jedes Jahr ein Streifen</h2>
  <p>Jeder Streifen ist ein Jahr auf dem Brocken. Blau heißt kälter, rot wärmer als im Mittel {ref} ({de_zahl(g['referenz_tm'], 1)} °C). Die fünf wärmsten Jahre seit Beginn der Messungen waren {e(w_text)}{f', {in_letzten} davon in den letzten zwölf Jahren' if in_letzten >= 3 else ''}. Die kältesten waren {e(k_text)}.</p>
  <figure class="dm-figur">
    <div class="dm-chart kl-streifen" id="kl-chart-streifen"></div>
    <figcaption>Abweichung der Jahresmitteltemperatur auf dem Brocken vom Mittel {ref}, in Grad. Graue Lücken: Jahre ohne vollständige Messwerte.</figcaption>
  </figure>
</section>

<section aria-labelledby="kl-verlauf">
  <h2 id="kl-verlauf">Gipfel und Vorland im Vergleich</h2>
  <p>Auf dem Brocken ist es im Jahresmittel rund {de_zahl(kv[ref]['tm'] - gref['tm'], 0) if kv[ref]['tm'] else '6'} Grad kälter als in Quedlinburg. Erwärmt haben sich beide Orte ähnlich stark: im Mittel {letzt} gegenüber {ref} um {de_zahl(plus, 1)} Grad auf dem Gipfel{f' und um {de_zahl(vplus, 1)} Grad im Vorland' if vplus else ''}.</p>
  <figure class="dm-figur">
    <div class="dm-chart" id="kl-chart-verlauf"></div>
    <figcaption>Jahresmitteltemperatur in °C. Dünne Linien: einzelne Jahre, kräftige Linien: gleitendes Mittel über elf Jahre. {e(v_lueckentext)}{'.' if v_lueckentext else ''}</figcaption>
  </figure>
</section>

<section aria-labelledby="kl-schnee">
  <h2 id="kl-schnee">Schneewinter auf dem Brocken</h2>
  <p>Gezählt sind die Tage von Juli bis Juni, an denen mindestens 1 cm Schnee lag. Im Mittel {ref} waren es {de_zahl(gref['schnee'])} Tage je Winter, seit dem Winter {stand.year - 10}/{str(stand.year - 9)[2:]} im Mittel {de_zahl(schnee_l)}{f' (aus {len(schnee_n)} Wintern mit vollständigen Daten)' if schnee_n and len(schnee_n) < 10 else ''}. Schneefrei ist der Gipfel deshalb nicht, aber die Schneedecke kommt später und geht früher.</p>
  <figure class="dm-figur">
    <div class="dm-chart" id="kl-chart-schnee"></div>
    <figcaption>Tage mit Schneedecke (mindestens 1 cm) je Winter, benannt nach dem Jahr, in dem der Winter endet. Fehlende Balken: Winter ohne vollständige Schneemessung.</figcaption>
  </figure>
</section>

<section aria-labelledby="kl-tabelle">
  <h2 id="kl-tabelle">Alle Kennzahlen im Überblick</h2>
  <p>Mittelwerte je Zeitraum. Ein Zeitraum wird nur gezeigt, wenn genug Jahre vollständig gemessen sind.</p>
  <div class="dm-tabelle-wrap">
  <table class="dm-tabelle kl-tabelle">
    <caption>Brocken ({hoehe_g} m), Mittel je Jahr</caption>
    <thead><tr><th scope="col">Kennzahl</th>{kopf}</tr></thead>
    <tbody>{tab_g}</tbody>
  </table>
  </div>
  <div class="dm-tabelle-wrap">
  <table class="dm-tabelle kl-tabelle">
    <caption>Quedlinburg ({hoehe_v} m), Mittel je Jahr</caption>
    <thead><tr><th scope="col">Kennzahl</th>{kopf}</tr></thead>
    <tbody>{tab_v}</tbody>
  </table>
  </div>
</section>

<section class="dm-text" aria-labelledby="kl-warum">
  <h2 id="kl-warum">Warum ist der Brocken so anders?</h2>
  <h3>Höhe</h3>
  <p>Mit jedem 100 m Höhe wird es im Mittel um gut ein halbes Grad kälter. Die Station auf dem Brocken liegt {hoehe_g} m hoch, Quedlinburg {hoehe_v} m. Das erklärt den größten Teil des Unterschieds von rund sechs Grad.</p>
  <h3>Lage als erster hoher Berg</h3>
  <p>Von Westen und Nordwesten kommt die Luft vom Meer über das flache Norddeutschland, und der Harz ist das erste Hindernis. Darum ist es auf dem Gipfel oft windig, neblig und nass. Hinter dem Gebirge, im Osten, sinkt die Luft ab und trocknet: Das Harzvorland um Quedlinburg gehört zu den trockensten Gegenden Deutschlands. Mehr dazu im <a href="/duerre/">Dürremonitor</a>.</p>
  <h3>Was die Erwärmung bedeutet</h3>
  <p>Weniger Frost und weniger Schnee verändern den Wasserhaushalt: Schnee speichert Wasser über den Winter und gibt es im Frühjahr langsam an Boden, Bäche und Talsperren ab. Fällt mehr Niederschlag als Regen, fließt er schneller ab. Wärmere und trockenere Sommer setzen den Fichtenwäldern zu, die seit 2018 auf großen Flächen abgestorben sind. Auch Wintersport und Tourismus müssen sich auf kürzere Schneezeiten einstellen.</p>
</section>

<section class="dm-text" aria-labelledby="kl-faq">
  <h2 id="kl-faq">Häufige Fragen</h2>
  <div class="dm-faq">{faq_html}</div>
</section>

<section class="dm-text" aria-labelledby="kl-daten">
  <h2 id="kl-daten">Über die Daten</h2>
  <p>Grundlage sind die Klima-Tageswerte der DWD-Stationen Brocken (Stations-ID {GIPFEL[0]}) und Quedlinburg ({VORLAND[0]}). Ein Jahr zählt nur, wenn höchstens fünf Tageswerte fehlen; ein Winter nur, wenn die Schneehöhe von November bis März fast lückenlos gemeldet ist. Abweichungen beziehen sich auf das Mittel {ref}, die klimatologische Referenzperiode der Weltorganisation für Meteorologie. {e(lueckentext)}</p>
  <p>Frühe Messungen wurden mit anderen Geräten und zu anderen Uhrzeiten gemacht als heute. Der DWD hat die Reihen geprüft, kleine Sprünge sind trotzdem möglich. Für den langfristigen Trend spielt das keine große Rolle.</p>
  <p>Alle Jahres- und Winterwerte gibt es als <a href="/brocken/data.json">JSON-Datei</a>. Aktualisiert wird täglich, Stand der Messwerte: {de_datum(g['stand'])}.</p>
</section>"""

    quelle = ('Daten: <a href="https://opendata.dwd.de/climate_environment/CDC/">Deutscher Wetterdienst</a>, '
              'Klima-Tageswerte der Stationen Brocken und Quedlinburg, verändert und ausgewertet. Ohne Gewähr.')
    html = seite(
        titel=f"Klima am Brocken seit {g['beginn'][:4]}: Temperatur, Schnee, Frost | {R.MARKE}",
        beschreibung=(f"Wie hat sich das Klima auf dem Brocken verändert? Messreihe des DWD seit {g['beginn'][:4]}: "
                      f"{de_zahl(plus, 1)} Grad wärmer als {ref}, weniger Eistage und Schnee, Vergleich mit Quedlinburg."),
        pfad="/brocken/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Klima am Brocken", None)], jsonld=jsonld,
        extra_head=('<link rel="stylesheet" href="/assets/duerre.css">\n  <link rel="stylesheet" href="/assets/brocken.css">\n'
                    '  <script defer src="/assets/brocken.js"></script>'),
        quelle=quelle)
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")

    def kurz(s: dict, hoehe: int) -> dict:
        return {"id": s["id"], "name": s["name"], "hoehe": hoehe, "beginn": s["beginn"], "stand": s["stand"],
                "referenz_tm": s["referenz_tm"], "rekorde": s["rekorde"],
                "jahre": s["jahre"], "winter": s["winter"]}
    daten = {"stand": g["stand"], "referenz": list(REFERENZ), "quelle": "Deutscher Wetterdienst (DWD), opendata.dwd.de",
             "gipfel": kurz(g, hoehe_g), "vorland": kurz(v, hoehe_v)}
    (OUT / "data.json").write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")


def main() -> None:
    g = auswerten(GIPFEL[0], GIPFEL[1])
    v = auswerten(VORLAND[0], VORLAND[1])
    erzeugen(g, v)
    print(f"{g['name']}: Stand {g['stand']}, Referenz {g['referenz_tm']} °C; {v['name']}: Referenz {v['referenz_tm']} °C")
    print("geschrieben:", OUT / "index.html")


if __name__ == "__main__":
    main()
