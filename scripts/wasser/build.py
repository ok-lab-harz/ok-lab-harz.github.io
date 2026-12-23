"""Talsperren und Wasser im Harz: Steckbriefe der Talsperren, Flüsse, historische Teiche und Niederschlag am Brocken.

Freie Quellen:
- Niederschlag: DWD-Klima-Tageswerte der Station Brocken (GeoNutzV), täglich neu.
- Zahlen zu den Talsperren: Wikidata (CC0), hier fest eingetragen und mit Wikidata-ID belegt.
- Karte: OpenStreetMap (ODbL).
Aktuelle Füllstände (Talsperrenbetrieb) und Pegel (Hochwasservorhersagezentrale) stehen nicht unter einer offenen
Lizenz; die Seite verlinkt sie nur. Aufruf: python scripts/wasser/build.py
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
sys.path.insert(0, str(ROOT / "scripts" / "brocken"))
from seiten import BASIS_URL, R, e, seite  # noqa: E402
import build as klima  # noqa: E402  (scripts/brocken/build.py: Laden der DWD-Tageswerte)

OUT = ROOT / "wasser"
NORMAL = (1991, 2020)
MON = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
MONATE = klima.MONATE

# Talsperren und Stauanlagen. Zahlen nur, wenn sie in Wikidata (CC0) stehen; Texte eigene Zusammenfassung.
TALSPERREN = [
    {"id": "rappbode", "name": "Rappbodetalsperre", "wd": "Q314596", "lat": 51.7399, "lon": 10.8933,
     "fluss": "Rappbode", "zweck": ["Trinkwasser", "Hochwasserschutz", "Strom"],
     "zahlen": [("Stauraum", "rund 109 Mio. m³", "Q32246691"), ("Seefläche", "3,9 km²", "Q32246691"),
                ("Stauziel", "414 m ü. NHN", "Q32246691"), ("Bau", "1952 bis 1959", None)],
     "text": "Das Herz des Bodesystems und die größte Talsperre im Harz. Ihre Staumauer ist mit 106 m die höchste "
             "Deutschlands. Aus dem See kommt das Trinkwasser für einen großen Teil Sachsen-Anhalts, und bei "
             "Schneeschmelze oder Dauerregen hält sie Hochwasser vom Bodetal und vom Harzvorland fern."},
    {"id": "vorsperren", "name": "Vorsperren Hassel und Rappbode", "wd": "Q879343", "lat": 51.7061, "lon": 10.8303,
     "fluss": "Hassel und Rappbode", "zweck": ["Wasserqualität"],
     "zahlen": [("Stauziel Hassel", "383 m ü. NHN", "Q879343")],
     "text": "Zwei kleine Becken oberhalb des Hauptsees. Hier setzen sich Schwebstoffe und Nährstoffe ab, bevor das "
             "Wasser in die Rappbodetalsperre fließt. Das hält das Trinkwasser sauber."},
    {"id": "koenigshuette", "name": "Talsperre Königshütte", "wd": "Q882286", "lat": 51.7386, "lon": 10.7933,
     "fluss": "Bode (Kalte und Warme Bode)", "zweck": ["Überleitung", "Hochwasserschutz"],
     "zahlen": [("Stauziel", "rund 425 m ü. NHN", "Q882286")],
     "text": "Bei Königshütte fließen Kalte und Warme Bode zusammen. Die Sperre staut die Bode auf und leitet einen Teil "
             "des Wassers durch einen Stollen in die Rappbodetalsperre. So kann der große Speicher auch aus dem "
             "Einzugsgebiet der Bode gefüllt werden."},
    {"id": "mandelholz", "name": "Mandelholztalsperre", "wd": "Q882544", "lat": 51.7456, "lon": 10.7364,
     "fluss": "Kalte Bode", "zweck": ["Hochwasserschutz"],
     "zahlen": [("Stauziel", "511 m ü. NHN", "Q882544")],
     "text": "Ein Hochwasserschutzbecken an der Kalten Bode zwischen Elend und Königshütte. Es fängt Wasser aus dem Brockengebiet ab, das bei "
             "Starkregen schnell zu Tal schießt."},
    {"id": "wendefurth", "name": "Talsperre Wendefurth", "wd": "Q884720", "lat": 51.7422, "lon": 10.9188,
     "fluss": "Bode", "zweck": ["Hochwasserschutz", "Pumpspeicher"],
     "zahlen": [("Stauziel", "rund 356 m ü. NHN", "Q884720")],
     "text": "Unterhalb der Rappbodetalsperre. Sie dämpft Hochwasser, bevor die Bode in das enge Bodetal bei Thale "
             "fließt, und dient als Unterbecken eines Pumpspeicherwerks: Nachts wird Wasser nach oben gepumpt, bei "
             "hohem Strombedarf fließt es durch Turbinen zurück."},
    {"id": "zillierbach", "name": "Zillierbachtalsperre", "wd": "Q896824", "lat": 51.7892, "lon": 10.7767,
     "fluss": "Zillierbach", "zweck": ["Trinkwasser"],
     "zahlen": [("Stauziel", "rund 473 m ü. NHN", "Q896824")],
     "text": "Eine kleine Trinkwassertalsperre im Wald südlich von Wernigerode, die die Stadt mit Wasser versorgt."},
]
NACHBAR = {"id": "ecker", "name": "Eckertalsperre", "wd": "Q277889", "lat": 51.8410, "lon": 10.5791,
           "text": "Knapp hinter der Kreisgrenze in Niedersachsen. Ihre Staumauer ist 57,5 m hoch, in Betrieb ist sie seit 1943. "
                   "Bis 1990 verlief die innerdeutsche Grenze entlang der Ecker mitten durch den See. Stauraum rund 13 Mio. m³."}

TEICHE = [("Frankenteich", "Q1444771", 51.5994, 11.0233, "angelegt 1724"),
          ("Kunstteich Neudorf", "Q1792656", 51.6066, 11.1266, "angelegt 1764"),
          ("Kiliansteiche", "Q1741298", 51.6056, 11.0243, ""),
          ("Birnbaumteich", "Q865783", 51.6141, 11.0911, ""),
          ("Kunstteich Ballenstedt", "Q1792655", 51.7064, 11.2372, "angelegt 1749")]


def niederschlag(sid: int) -> dict:
    werte = klima.tageswerte(sid)
    stand = max(d for d, w in werte.items() if w["RSK"] is not None)
    # Monatssummen; ein Monat zählt nur, wenn höchstens 2 Tage fehlen
    summen: dict[tuple[int, int], list[float]] = {}
    for d, w in werte.items():
        if w["RSK"] is not None:
            summen.setdefault((d.year, d.month), []).append(w["RSK"])

    def monat(j: int, m: int) -> float | None:
        v = summen.get((j, m))
        tage = (dt.date(j + (m == 12), m % 12 + 1, 1) - dt.date(j, m, 1)).days
        return round(sum(v), 1) if v and len(v) >= tage - 2 else None

    normal = []
    for m in range(1, 13):
        v = [x for j in range(NORMAL[0], NORMAL[1] + 1) if (x := monat(j, m)) is not None]
        normal.append(round(statistics.fmean(v), 1) if len(v) >= 20 else None)
    # die letzten 12 vollständigen Monate
    ende = dt.date(stand.year, stand.month, 1)
    if (stand + dt.timedelta(days=1)).month == stand.month:   # laufender Monat unvollständig
        ende = (ende - dt.timedelta(days=1)).replace(day=1)
    letzte = []
    j, m = ende.year, ende.month
    for _ in range(12):
        letzte.append({"jahr": j, "monat": m, "rr": monat(j, m), "normal": normal[m - 1]})
        j, m = (j, m - 1) if m > 1 else (j - 1, 12)
    letzte.reverse()
    # hydrologisches Jahr (1. November bis 31. Oktober), bisher
    hj_start = dt.date(stand.year if stand.month >= 11 else stand.year - 1, 11, 1)
    hj = [w["RSK"] for d, w in werte.items() if hj_start <= d <= stand and w["RSK"] is not None]
    hj_normal = 0.0
    d = hj_start
    while d <= stand:
        n = normal[d.month - 1] or 0
        tage = (dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1) - dt.date(d.year, d.month, 1)).days
        hj_normal += n / tage
        d += dt.timedelta(days=1)
    return {"stand": stand.isoformat(), "normal": normal, "letzte": letzte,
            "hj_start": hj_start.isoformat(), "hj_rr": round(sum(hj)), "hj_normal": round(hj_normal),
            "jahr_normal": round(sum(n for n in normal if n)) if all(normal) else None}


def de_zahl(x, n=0):
    return klima.de_zahl(x, n)


def steckbrief(t: dict) -> str:
    zahlen = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v, _ in t.get("zahlen", []))
    zweck = " ".join(f'<span class="tag">{e(z)}</span>' for z in t.get("zweck", []))
    return (f'<article class="ws-sperre" id="{t["id"]}"><h3>{e(t["name"])}</h3>'
            f'<p class="klein">{e(t["fluss"])}</p><div class="tags">{zweck}</div>'
            f'<p>{e(t["text"])}</p>' + (f"<dl>{zahlen}</dl>" if zahlen else "")
            + f'<p class="klein"><a href="https://www.wikidata.org/wiki/{t["wd"]}">Daten in Wikidata</a> · '
              f'<a href="https://www.openstreetmap.org/#map=14/{t["lat"]}/{t["lon"]}">Karte</a></p></article>')


def erzeugen(rr: dict) -> None:
    g_name = R.KLIMA_GIPFEL[1]
    letzte = rr["letzte"]
    voll = [x for x in letzte if x["rr"] is not None and x["normal"]]
    summe = sum(x["rr"] for x in voll)
    summe_n = sum(x["normal"] for x in voll)
    anteil = round(100 * summe / summe_n) if summe_n else None
    trocken = sorted((x for x in voll), key=lambda x: x["rr"] / x["normal"])[:2]
    nass = max(voll, key=lambda x: x["rr"] / x["normal"]) if voll else None
    zeitraum = (f"{MONATE[letzte[0]['monat'] - 1]} {letzte[0]['jahr']} bis "
                f"{MONATE[letzte[-1]['monat'] - 1]} {letzte[-1]['jahr']}")
    hj_anteil = round(100 * rr["hj_rr"] / rr["hj_normal"]) if rr["hj_normal"] else None
    hj_start = dt.date.fromisoformat(rr["hj_start"])

    def bewertung(p):
        if p is None:
            return ""
        return ("deutlich weniger als üblich" if p < 80 else "etwas weniger als üblich" if p < 95 else
                "etwa so viel wie üblich" if p <= 105 else "etwas mehr als üblich" if p <= 120 else "deutlich mehr als üblich")

    punkte = [[t["lat"], t["lon"], t["name"], f"#{t['id']}"] for t in TALSPERREN] + \
             [[NACHBAR["lat"], NACHBAR["lon"], NACHBAR["name"], "#ecker"]] + \
             [[la, lo, n, "#teiche"] for n, _, la, lo, _ in TEICHE]
    karte = json.dumps({"punkte": punkte}, ensure_ascii=False, separators=(",", ":"))
    teiche = "".join(f'<li><a href="https://www.wikidata.org/wiki/{q}">{e(n)}</a>{(" · " + e(z)) if z else ""}</li>'
                     for n, q, _, _, z in TEICHE)

    faq = [
        ("Wie voll sind die Talsperren im Harz gerade?",
         "Die aktuellen Wasserstände veröffentlicht der Talsperrenbetrieb Sachsen-Anhalt auf seiner Website. Diese Seite "
         "übernimmt sie nicht, weil sie nicht unter einer offenen Lizenz stehen. Einen Hinweis gibt der Niederschlag: "
         f"Auf dem {g_name} fielen von {zeitraum} {de_zahl(summe)} mm, das sind {anteil} % der üblichen Menge."
         if anteil else "Die aktuellen Wasserstände veröffentlicht der Talsperrenbetrieb Sachsen-Anhalt auf seiner Website."),
        ("Woher kommt das Trinkwasser aus dem Harz?",
         "Vor allem aus der Rappbodetalsperre. Von dort fließt es zu einem Wasserwerk am Harzrand und weiter über "
         "Fernleitungen in große Teile Sachsen-Anhalts. Kleinere Talsperren wie die Zillierbachtalsperre versorgen "
         "einzelne Städte."),
        ("Warum braucht der Harz so viele Talsperren?",
         "Der Harz ist das erste hohe Gebirge, auf das feuchte Luft von der Nordsee trifft. Es regnet und schneit viel, und "
         "das Wasser fließt durch steile, enge Täler schnell ab. Früher führte das immer wieder zu Hochwasser im "
         "Vorland. Die Talsperren halten das Wasser zurück, geben es gleichmäßig ab und speichern es für trockene Zeiten."),
        ("Was ist das hydrologische Jahr?",
         "Wasserwirtschaftler rechnen nicht von Januar bis Dezember, sondern vom 1. November bis zum 31. Oktober. Dann "
         "gehören der Winter, in dem sich Böden und Speicher füllen, und der Sommer, in dem sie sich leeren, zum selben Jahr."),
        ("Kann ich in den Talsperren baden?",
         "In Trinkwassertalsperren wie der Rappbodetalsperre ist Baden verboten, damit das Wasser sauber bleibt. Wo es "
         "erlaubt ist, steht es vor Ort ausgeschildert."),
    ]
    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset",
         "name": f"Niederschlag auf dem {g_name} und Talsperren {R.IM_KREIS}",
         "description": f"Monatlicher Niederschlag an der DWD-Station {g_name} im Vergleich zu {NORMAL[0]}–{NORMAL[1]} "
                        f"und Steckbriefe der Talsperren {R.IM_KREIS}.",
         "url": f"{BASIS_URL}/wasser/", "inLanguage": "de", "isAccessibleForFree": True,
         "dateModified": rr["stand"],
         "creator": {"@type": "Organization", "name": R.MARKE, "url": f"{BASIS_URL}/"},
         "isBasedOn": [klima.KLIMA + "/", "https://www.wikidata.org/"],
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json",
                           "contentUrl": f"{BASIS_URL}/wasser/data.json"}]},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
    tab = "".join(f'<tr><th scope="row">{MONATE[x["monat"] - 1]} {x["jahr"]}</th><td>{de_zahl(x["rr"])} mm</td>'
                  f'<td>{de_zahl(x["normal"])} mm</td><td>{(str(round(100 * x["rr"] / x["normal"])) + " %") if x["rr"] is not None and x["normal"] else "–"}</td></tr>'
                  for x in letzte)

    inhalt = f"""<header class="dm-kopf">
  <h1>Talsperren und Wasser {R.IN_REGION}</h1>
  <p class="lead">Der Harz ist der Wasserspeicher Sachsen-Anhalts. Auf dem Brocken fällt viermal so viel Niederschlag wie im Harzvorland, Talsperren fangen ihn auf und machen daraus Trinkwasser, Strom und Schutz vor Hochwasser. Hier steht, welche Talsperren es gibt, wie viel Wasser zuletzt nachkam und wie Bergbau und Flüsse die Region geprägt haben.</p>
</header>

<aside class="ws-hinweis" aria-label="Hinweis zu den Daten">
  <p><strong>Diese Seite ist lückenhaft, und das mit Absicht.</strong> Die aktuellen Füllstände der Talsperren und die Wasserstände an den Pegeln werden zwar veröffentlicht, stehen aber nicht unter einer offenen Lizenz. Wir dürfen sie deshalb nicht übernehmen und verlinken sie nur. Gezeigt wird, was frei verwendet werden darf: Niederschlag vom Deutschen Wetterdienst, Zahlen aus Wikidata und die Karte von OpenStreetMap.</p>
</aside>

<section aria-labelledby="ws-jetzt">
  <h2 id="ws-jetzt">Wie viel Wasser kam zuletzt nach?</h2>
  <p>Die Talsperren füllen sich vor allem aus dem Niederschlag im Hochharz. Die DWD-Station auf dem {g_name} misst ihn seit 1896. Von {zeitraum} fielen dort <strong>{de_zahl(summe)} mm</strong>, {bewertung(anteil)} ({anteil} % des Mittels {NORMAL[0]}–{NORMAL[1]}).{(' Besonders trocken waren ' + ' und '.join(MONATE[x['monat'] - 1] + ' ' + str(x['jahr']) for x in trocken) + ', besonders nass ' + MONATE[nass['monat'] - 1] + ' ' + str(nass['jahr']) + '.') if trocken and nass else ''}</p>
  <div class="kacheln">
    <div class="kachel"><span class="zahl">{de_zahl(summe)} mm</span><span>Niederschlag in 12 Monaten, üblich {de_zahl(summe_n)} mm</span></div>
    <div class="kachel"><span class="zahl">{hj_anteil} %</span><span>der üblichen Menge seit 1. November {hj_start.year} ({de_zahl(rr['hj_rr'])} mm)</span></div>
    <div class="kachel"><span class="zahl">rund 109 Mio. m³</span><span>Stauraum der Rappbodetalsperre</span></div>
    <div class="kachel"><span class="zahl">106 m</span><span>höchste Staumauer Deutschlands</span></div>
  </div>
  <figure class="dm-figur">
    <div class="dm-chart" id="ws-chart"></div>
    <figcaption>Niederschlag je Monat auf dem {g_name} in mm. Balken: gemessene Menge, Strich: Mittel {NORMAL[0]}–{NORMAL[1]} für diesen Monat. Daten: Deutscher Wetterdienst, Stand {klima.de_datum(rr['stand'])}.</figcaption>
  </figure>
  <details class="ws-tabelle"><summary>Werte als Tabelle</summary>
  <div class="dm-tabelle-wrap"><table class="dm-tabelle ws-tab"><thead><tr><th scope="col">Monat</th><th scope="col">gemessen</th><th scope="col">üblich</th><th scope="col">Anteil</th></tr></thead><tbody>{tab}</tbody></table></div>
  </details>
</section>

<section aria-labelledby="ws-stand">
  <h2 id="ws-stand">Aktuelle Füllstände und Pegelstände</h2>
  <p>Füllstand der Rappbodetalsperre und der anderen Talsperren: <a href="https://www.talsperrenbetrieb-lsa.de/wasserstaende-talsperren/">Wasserstände beim Talsperrenbetrieb Sachsen-Anhalt</a> · Pegel an Bode, Selke und Holtemme: <a href="https://hochwasservorhersage.sachsen-anhalt.de/messwerte/wasserstand">Hochwasservorhersagezentrale</a>. Beide Angebote stehen nicht unter einer offenen Lizenz, darum zeigen wir die Werte hier nicht selbst.</p>
</section>

<section aria-labelledby="ws-karte">
  <h2 id="ws-karte">Talsperren und historische Teiche</h2>
  <div class="ok-karte" style="height:min(55vh,460px)" role="region" aria-label="Karte der Talsperren und Teiche"></div>
  <script type="application/json" class="ok-karte-daten">{karte}</script>
  <p class="klein">Ein Klick auf einen Punkt führt zum Steckbrief. Kartengrundlage © OpenStreetMap-Mitwirkende.</p>
</section>

<section aria-labelledby="ws-bode">
  <h2 id="ws-bode">Die Talsperren im Landkreis</h2>
  <p>Die großen Talsperren liegen an der Bode und ihren Quellflüssen und arbeiten als Verbund, das Bodesystem: Oben halten Hochwasserbecken und Vorsperren Wasser und Schlamm zurück, in der Mitte speichert die Rappbodetalsperre, unten gleicht Wendefurth aus, bevor die Bode durch das Bodetal ins Vorland fließt. Dazu kommt die kleine Zillierbachtalsperre für Wernigerode.</p>
  <div class="ws-sperren">{''.join(steckbrief(t) for t in TALSPERREN)}</div>
  <article class="ws-sperre ws-nachbar" id="ecker"><h3>{e(NACHBAR['name'])} <span class="klein">Nachbar in Niedersachsen</span></h3><p>{e(NACHBAR['text'])}</p><p class="klein"><a href="https://www.wikidata.org/wiki/{NACHBAR['wd']}">Daten in Wikidata</a></p></article>
</section>

<section class="dm-text" aria-labelledby="ws-fluesse">
  <h2 id="ws-fluesse">Flüsse vom Brocken ins Vorland</h2>
  <p>Fast alle Flüsse im Landkreis entspringen im Hochharz und fließen nach Norden und Osten ins Vorland. Weil der Harz steil ansteigt, haben sie im Gebirge viel Gefälle: Bei Starkregen oder Schneeschmelze steigen sie schnell an.</p>
  <ul>
    <li><strong>Bode:</strong> Der wichtigste Fluss. Kalte und Warme Bode entspringen am Brocken und vereinigen sich bei Königshütte. Hinter den Talsperren zwängt sich die Bode bei Thale durch das tief eingeschnittene Bodetal und fließt dann durch das Vorland bis zur Saale bei Nienburg.</li>
    <li><strong>Holtemme:</strong> Kommt vom Brocken, fließt durch Wernigerode und Halberstadt und mündet in die Bode.</li>
    <li><strong>Selke:</strong> Entspringt im Unterharz, fließt durch das Selketal an Alexisbad und Mägdesprung vorbei und mündet bei Hedersleben in die Bode. Für sie gibt es keine große Talsperre, nur Hochwasserschutzbecken.</li>
    <li><strong>Ilse und Ecker:</strong> Fließen im Nordwesten nach Norden zur Oker. Die Ilse gab Ilsenburg den Namen.</li>
  </ul>
  <p>Wie die Bodenfeuchte im Vorland gerade aussieht, zeigt der <a href="/duerre/">Dürremonitor</a>. Wie sich Niederschlag, Schnee und Temperatur auf dem Gipfel seit 1896 verändert haben, steht bei <a href="/brocken/">Klima am Brocken</a>.</p>
</section>

<section class="dm-text" aria-labelledby="teiche">
  <h2 id="teiche">Teiche und Gräben aus der Bergbauzeit</h2>
  <p>Lange vor den Talsperren stauten Bergleute im Unterharz Bäche auf. Um Straßberg, Neudorf und Harzgerode wurde jahrhundertelang Silber, Blei und Flussspat abgebaut. Wasserräder trieben Pumpen und Förderanlagen an, und dafür brauchte man das ganze Jahr über Wasser. So entstand ein Netz aus Teichen, Gräben und Stollen, das Unterharzer Teich- und Grabensystem. Viele Teiche gibt es noch heute, einige sind beliebte Badeseen.</p>
  <ul class="eintraege">{teiche}</ul>
  <p class="klein">Jahreszahlen laut Wikidata.</p>
</section>

<section class="dm-text" aria-labelledby="ws-wandel">
  <h2 id="ws-wandel">Wasser im Klimawandel</h2>
  <p>Für die Talsperren zählt vor allem der Winter: Dann regnet und schneit es viel, die Verdunstung ist gering, und die Speicher füllen sich für den Sommer. Fällt mehr Niederschlag als Regen statt als Schnee, fließt er schneller ab. Trockene Jahre wie 2018 bis 2020 haben gezeigt, dass auch große Speicher deutlich sinken können. Gleichzeitig bringen Starkregen in kurzer Zeit sehr viel Wasser. Talsperren müssen deshalb beides können: Wasser für trockene Zeiten halten und genug Platz für Hochwasser freihalten.</p>
</section>

<section class="dm-text" aria-labelledby="ws-faq">
  <h2 id="ws-faq">Häufige Fragen</h2>
  <div class="dm-faq">{faq_html}</div>
</section>

<section class="dm-text" aria-labelledby="ws-daten">
  <h2 id="ws-daten">Über die Daten</h2>
  <p>Niederschlag: Klima-Tageswerte der DWD-Station {g_name} (ID {R.KLIMA_GIPFEL[0]}), täglich aktualisiert. Ein Monat zählt nur, wenn höchstens zwei Tageswerte fehlen. Zahlen zu den Talsperren stammen aus Wikidata (gemeinfrei, CC0) und sind bei jeder Anlage verlinkt; die Höhe der Staumauer der Rappbodetalsperre und die Bauzeit sind allgemein bekannte Angaben. Die Beschreibungen sind eigene Zusammenfassungen.</p>
  <p>Aktuelle Füllstände und Pegelwerte gibt es bisher nicht als offene Daten. Wir würden sie gern zeigen und freuen uns über offene Schnittstellen von Talsperrenbetrieb und Landesbetrieb für Hochwasserschutz.</p>
  <p>Alle Niederschlagswerte gibt es als <a href="/wasser/data.json">JSON-Datei</a>.</p>
</section>"""

    quelle = ('Daten: <a href="https://opendata.dwd.de/climate_environment/CDC/">Deutscher Wetterdienst</a> (Niederschlag, '
              'verändert), <a href="https://www.wikidata.org/">Wikidata</a> (CC0), Karte © OpenStreetMap-Mitwirkende. Ohne Gewähr.')
    html = seite(
        titel=f"Talsperren {R.IN_REGION}: Karte, Wasserstand, Rappbodetalsperre | {R.MARKE}",
        beschreibung=(f"Alle Talsperren {R.IM_KREIS} auf der Karte, Links zu aktuellen Füllständen und Pegelständen "
                      f"und wie viel Niederschlag zuletzt auf dem {g_name} fiel."),
        pfad="/wasser/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Talsperren und Wasser", None)], jsonld=jsonld,
        karte=True,
        extra_head=('<link rel="stylesheet" href="/assets/duerre.css">\n  <link rel="stylesheet" href="/assets/wasser.css">\n'
                    '  <script defer src="/assets/wasser.js"></script>'),
        quelle=quelle)
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")
    daten = {"stand": rr["stand"], "station": {"id": R.KLIMA_GIPFEL[0], "name": g_name}, "normal_zeitraum": list(NORMAL),
             "monate": letzte, "normal": rr["normal"], "hydrologisches_jahr": {"beginn": rr["hj_start"], "rr": rr["hj_rr"],
                                                                                 "normal_bisher": rr["hj_normal"]},
             "quelle": "Deutscher Wetterdienst (DWD), opendata.dwd.de"}
    (OUT / "data.json").write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")


def main() -> None:
    rr = niederschlag(R.KLIMA_GIPFEL[0])
    erzeugen(rr)
    print(f"Stand {rr['stand']}, hydrologisches Jahr {rr['hj_rr']} mm (üblich bisher {rr['hj_normal']} mm)")
    print("geschrieben:", OUT / "index.html")


if __name__ == "__main__":
    main()
