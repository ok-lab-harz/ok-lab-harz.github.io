"""Wald im Harz: Baumverlust je Jahr seit 2001 aus Global Forest Watch (Hansen/UMD, CC BY 4.0).

Lädt die Jahreswerte des Baumverlusts für alle Kreise des Landes über die offene CSV-Schnittstelle der
Global-Forest-Watch-Daten-API (ohne Konto) und erzeugt `wald/index.html` und `wald/data.json`.
Nur Standardbibliothek. Aufruf: python scripts/wald/build.py
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import sys
import unicodedata
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "orte"))
from seiten import BASIS_URL, R, e, seite  # noqa: E402

OUT = ROOT / "wald"
API = "https://data-api.globalforestwatch.org/dataset"
SCHWELLE = 30   # Baumkronendichte ab 30 % gilt als Wald (Standard bei Global Forest Watch)
UA = {"User-Agent": f"{R.UA}-wald"}


def holen(url: str) -> bytes:
    for versuch in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as err:  # noqa: BLE001
            if versuch == 3:
                raise
            print(f"  {err} – neuer Versuch in {20 * (versuch + 1)} s", file=sys.stderr)
            time.sleep(20 * (versuch + 1))
    raise RuntimeError("unerreichbar")


def version(dataset: str) -> str:
    return json.loads(holen(f"{API}/{dataset}"))["data"]["versions"][-1]


def abfrage(dataset: str, ver: str, sql: str) -> list[dict]:
    url = f"{API}/{dataset}/{ver}/download/csv?" + urllib.parse.urlencode({"sql": sql})
    return list(csv.DictReader(io.StringIO(holen(url).decode("utf-8"))))


def laden() -> dict:
    v_jahr = version("gadm__tcl__adm2_change")
    v_sum = version("gadm__tcl__adm2_summary")
    w = f"iso='{R.GFW_ISO}' AND adm1={R.GFW_ADM1} AND umd_tree_cover_density_2000__threshold={SCHWELLE}"
    jahre = abfrage("gadm__tcl__adm2_change", v_jahr,
                    f"SELECT adm2, umd_tree_cover_loss__year AS jahr, SUM(umd_tree_cover_loss__ha) AS ha, "
                    f"SUM(umd_tree_cover_loss_from_fires__ha) AS feuer FROM data WHERE {w} "
                    f"GROUP BY adm2, umd_tree_cover_loss__year ORDER BY adm2, umd_tree_cover_loss__year")
    flaeche = abfrage("gadm__tcl__adm2_summary", v_sum,
                      f"SELECT adm2, SUM(umd_tree_cover_extent_2000__ha) AS wald2000, SUM(area__ha) AS flaeche "
                      f"FROM data WHERE {w} GROUP BY adm2 ORDER BY adm2")
    ursachen = abfrage("gadm__tcl__adm2_change", v_jahr,
                       f"SELECT wri_google_tree_cover_loss_drivers__driver AS ursache, SUM(umd_tree_cover_loss__ha) AS ha "
                       f"FROM data WHERE {w} AND adm2={R.GFW_ADM2} GROUP BY wri_google_tree_cover_loss_drivers__driver")
    kreise = {}
    for z in flaeche:
        i = int(z["adm2"])
        kreise[i] = {"name": R.GFW_KREISE[i - 1], "wald2000": round(float(z["wald2000"])),
                     "flaeche": round(float(z["flaeche"])), "jahre": {}}
    for z in jahre:
        k = kreise.get(int(z["adm2"]))
        if k:
            k["jahre"][int(z["jahr"])] = (round(float(z["ha"]), 1), round(float(z["feuer"] or 0), 1))
    if R.GFW_ADM2 not in kreise or not kreise[R.GFW_ADM2]["jahre"]:
        raise SystemExit("Keine Daten für den Kreis – Kennungen in scripts/region.py prüfen.")
    return {"version": v_jahr, "kreise": kreise,
            "ursachen": {z["ursache"]: round(float(z["ha"])) for z in ursachen}}


def slug(text: str) -> str:
    """Wie in scripts/orte/build.py: URL-Name einer Gemeinde."""
    t = text.lower()
    for x, y in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(x, y)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60].strip("-") or "eintrag"


def de_zahl(x: float | None, n: int = 0) -> str:
    if x is None:
        return "–"
    return f"{x:,.{n}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def erzeugen(d: dict) -> None:
    k = d["kreise"][R.GFW_ADM2]
    jahre = sorted(k["jahre"])
    von, bis = jahre[0], jahre[-1]
    reihe = [{"jahr": j, "ha": k["jahre"][j][0], "feuer": k["jahre"][j][1]} for j in range(von, bis + 1) if j in k["jahre"]]
    gesamt = sum(x["ha"] for x in reihe)
    anteil = 100 * gesamt / k["wald2000"]
    spitze = max(reihe, key=lambda x: x["ha"])
    kaefer = [x for x in reihe if 2018 <= x["jahr"] <= 2023]
    kaefer_sum = sum(x["ha"] for x in kaefer)
    vor = [x["ha"] for x in reihe if 2009 <= x["jahr"] <= 2017]
    vor_mittel = sum(vor) / len(vor) if vor else None
    j2007 = next((x for x in reihe if x["jahr"] == 2007), None)
    feuer = sum(x["feuer"] for x in reihe)
    urs = d["ursachen"]
    urs_ges = sum(urs.values()) or 1
    einschlag = 100 * urs.get("Logging", 0) / urs_ges
    natur = 100 * (urs.get("Other natural disturbances", 0) + urs.get("Wildfire", 0)) / urs_ges

    vergleich = sorted(({"name": v["name"], "anteil": 100 * sum(a for a, _ in v["jahre"].values()) / v["wald2000"],
                         "ha": sum(a for a, _ in v["jahre"].values()), "wald2000": v["wald2000"], "hier": i == R.GFW_ADM2}
                        for i, v in d["kreise"].items() if v["wald2000"] >= 5000), key=lambda x: -x["anteil"])
    zweiter = next((x for x in vergleich if not x["hier"]), None)
    vmax = max(x["anteil"] for x in vergleich)
    vergleich_html = "".join(
        f'<li class="{"hier" if x["hier"] else ""}"><span class="n">{e(x["name"])}</span>'
        f'<span class="b"><span style="width:{100 * x["anteil"] / vmax:.1f}%"></span></span>'
        f'<span class="w">{de_zahl(x["anteil"])} %</span></li>' for x in vergleich)
    tab = "".join(f'<tr><th scope="row">{x["jahr"]}</th><td>{de_zahl(x["ha"])} ha</td></tr>' for x in reihe)

    # Satellitenauswertung je Gemeinde (scripts/satellit/build.py, Sonderregel mit rasterio) – optional
    sat_html, sat_karte = "", False
    sat_pfad = OUT / "satellit.json"
    if sat_pfad.exists():
        sat = json.loads(sat_pfad.read_text("utf-8"))
        gem = [g | {"verlust": sum(g["jahre"].values())} for g in sat["gemeinden"]]
        gem = [g | {"anteil": 100 * g["verlust"] / g["wald2000_ha"] if g["wald2000_ha"] else 0} for g in gem]
        gross = sorted((g for g in gem if g["wald2000_ha"] >= 500), key=lambda g: -g["anteil"])
        klein = sorted(g["name"] for g in gem if g["wald2000_ha"] < 500)
        gmax = max(g["anteil"] for g in gross)
        zeilen = "".join(
            f'<li><span class="n"><a href="/orte/{e(slug(g["name"]))}/">{e(g["name"])}</a></span>'
            f'<span class="b"><span style="width:{100 * g["anteil"] / gmax:.1f}%"></span></span>'
            f'<span class="w">{de_zahl(g["anteil"])} %</span></li>' for g in gross)
        gtab = "".join(f'<tr><th scope="row">{e(g["name"])}</th><td>{de_zahl(g["wald2000_ha"])} ha</td>'
                       f'<td>{de_zahl(g["verlust"])} ha</td><td>{de_zahl(g["anteil"])} %</td></tr>'
                       for g in sorted(gem, key=lambda g: -g["verlust"]))
        erst, zweit = gross[0], gross[1]
        wenig = [g for g in gross if g["anteil"] < 5]
        legende = "".join(f'<li><i style="background:{k["farbe"]}"></i>{e(k["name"])}</li>' for k in sat["karte"]["klassen"])
        sat_karte = True
        sat_html = f"""
<section aria-labelledby="wa-karte">
  <h2 id="wa-karte">Wo der Wald verschwand</h2>
  <p>Jeder farbige Fleck ist eine Fläche, auf der laut Satellit seit 2001 die Baumkronen verschwunden sind, je dunkler, desto später. Am stärksten getroffen ist der Hochharz rund um den Brocken: In {e(erst['name'])} gingen {de_zahl(erst['anteil'])} % des Baumbestands von 2000 verloren, in {e(zweit['name'])} {de_zahl(zweit['anteil'])} %.{(' In ' + ', '.join(g['name'] for g in wenig) + ' blieb der Wald dagegen weitgehend erhalten. Dort im Vorland stehen vor allem Laubwälder, etwa die Buchenwälder am Huy.') if wenig else ''}</p>
  <div class="wa-karte" id="wa-karte-box" role="region" aria-label="Karte der Flächen mit Baumverlust seit 2001"></div>
  <ul class="dm-legende wa-legende" aria-label="Legende: Jahr des Verlusts">{legende}</ul>
  <script type="application/json" id="wa-karte-daten">{json.dumps(sat['karte'], ensure_ascii=False)}</script>
  <p class="klein">Satellitenbild ausgewertet in 30-m-Rastern, Kartengrundlage © OpenStreetMap-Mitwirkende.</p>
</section>

<section aria-labelledby="wa-gemeinden">
  <h2 id="wa-gemeinden">Die Gemeinden im Vergleich</h2>
  <figure class="dm-figur">
    <ol class="wa-vergleich alle">{zeilen}</ol>
    <figcaption>Verlust 2001–{sat['bis']} in Prozent des Baumbestands im Jahr 2000, Gemeinden mit mindestens 500 ha Baumbestand.{(' Mit weniger Wald: ' + ', '.join(klein) + '.') if klein else ''}</figcaption>
  </figure>
  <details class="ws-tabelle"><summary>Werte als Tabelle</summary>
  <div class="dm-tabelle-wrap"><table class="dm-tabelle ws-tab"><thead><tr><th scope="col">Gemeinde</th><th scope="col">Baumbestand 2000</th><th scope="col">Verlust</th><th scope="col">Anteil</th></tr></thead><tbody>{gtab}</tbody></table></div>
  </details>
</section>
"""

    faq = [
        ("Wie viel Wald hat der Harz verloren?",
         f"Laut den Satellitendaten von Global Forest Watch sind im {R.KREIS} von {von} bis {bis} auf rund "
         f"{de_zahl(gesamt, 0)} ha die Baumkronen verschwunden. Das entspricht {de_zahl(anteil)} % der Fläche, die im Jahr "
         f"2000 mit Bäumen bedeckt war. Der größte Teil fällt in die Jahre 2018 bis 2023."),
        ("Ist der Wald damit weg?",
         "Nein. Auf den meisten Flächen wächst bereits neuer Wald, oft von selbst: Birken, Ebereschen, Buchen und junge "
         "Fichten. Die Satellitendaten zählen nur, wo Baumkronen verschwunden sind. Wo neue Bäume nachwachsen, dauert es "
         "Jahre, bis sie vom Satelliten wieder als Wald erkannt werden."),
        ("Warum hat es gerade die Fichte getroffen?",
         "Fichten wurden im Harz über Jahrhunderte großflächig gepflanzt, weil Bergbau und Hütten viel Holz brauchten. Die "
         "Fichte wurzelt flach und braucht viel Wasser. In den Dürrejahren ab 2018 fehlte ihr das Wasser, um sich mit Harz "
         "gegen den Borkenkäfer (Buchdrucker) zu wehren. Der Käfer vermehrte sich in der Wärme explosionsartig."),
        ("Warum steht in den Daten so oft „Holzeinschlag“ als Ursache?",
         f"Ein Modell von WRI und Google ordnet jedem Gebiet die wahrscheinlichste Ursache zu. Für den Harz nennt es bei "
         f"rund {de_zahl(einschlag)} % der Fläche Holzeinschlag. Das liegt daran, dass abgestorbene Fichten meist gefällt "
         f"und abtransportiert wurden, um den Käfer aufzuhalten. Für den Satelliten sieht das aus wie Holzeinschlag. Der "
         f"eigentliche Grund war in den meisten Fällen Dürre und Borkenkäfer."),
        ("Was passiert im Nationalpark Harz?",
         "Im Nationalpark gilt in großen Teilen „Natur Natur sein lassen“. Abgestorbene Fichten bleiben dort oft stehen oder "
         "liegen, und der Wald erneuert sich ohne Pflanzung. Am Rand zu Wirtschaftswäldern wird der Käfer weiterhin bekämpft."),
    ]
    jsonld = [
        {"@context": "https://schema.org", "@type": "Dataset",
         "name": f"Baumverlust {R.IM_KREIS} {von}–{bis}",
         "description": f"Jährlicher Verlust an Baumkronenfläche im {R.KREIS} und in den anderen Kreisen Sachsen-Anhalts, "
                        f"aus Landsat-Satellitendaten (Hansen/UMD, Global Forest Watch).",
         "url": f"{BASIS_URL}/wald/", "inLanguage": "de", "isAccessibleForFree": True,
         "temporalCoverage": f"{von}/{bis}", "license": "https://creativecommons.org/licenses/by/4.0/",
         "creator": {"@type": "Organization", "name": R.MARKE, "url": f"{BASIS_URL}/"},
         "isBasedOn": "https://www.globalforestwatch.org/",
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASIS_URL}/wald/data.json"}]},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)

    inhalt = f"""<header class="dm-kopf">
  <h1>Wald {R.IN_REGION}: {de_zahl(anteil)} % des Baumbestands verloren</h1>
  <p class="lead">Dürre, Hitze und Borkenkäfer haben den Fichtenwald im Harz seit 2018 in wenigen Jahren großflächig zerstört. Satellitendaten zeigen, wie viel Baumbestand im {R.KREIS} seit {von} verloren ging, wann es passierte und wie der Harz im Vergleich zum übrigen Sachsen-Anhalt dasteht.</p>
</header>

<aside class="ws-hinweis" aria-label="Hinweis zu den Daten">
  <p><strong>Diese Seite ist lückenhaft, und das mit Absicht.</strong> Den amtlichen Waldzustandsbericht und die Daten des Nationalparks dürfen wir nicht übernehmen, sie stehen nicht unter einer offenen Lizenz und gelten oft nur für ganz Sachsen-Anhalt. Gezeigt werden freie Satellitendaten von Global Forest Watch. Sie messen, wo Baumkronen verschwunden sind, nicht, wie gesund der übrige Wald ist.</p>
</aside>

<section aria-labelledby="wa-kurz">
  <h2 id="wa-kurz">Das Wichtigste in Zahlen</h2>
  <div class="kacheln">
    <div class="kachel"><span class="zahl">{de_zahl(k['wald2000'])} ha</span><span>Baumbestand im Jahr 2000</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(gesamt)} ha</span><span>Verlust {von} bis {bis}, {de_zahl(anteil)} % des Bestands</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(spitze['ha'])} ha</span><span>Verlust im schlimmsten Jahr {spitze['jahr']}</span></div>
    <div class="kachel"><span class="zahl">{de_zahl(kaefer_sum)} ha</span><span>Verlust 2018 bis 2023</span></div>
  </div>
</section>

<section aria-labelledby="wa-jahre">
  <h2 id="wa-jahre">Verlust je Jahr</h2>
  <p>Vor 2018 verlor der Landkreis meist nur wenige hundert Hektar Baumbestand im Jahr, von 2009 bis 2017 im Mittel rund {de_zahl(vor_mittel)} ha.{f' Eine Ausnahme war 2007 mit {de_zahl(j2007["ha"])} ha, vermutlich vor allem durch den Orkan Kyrill im Januar 2007.' if j2007 and j2007['ha'] > 1000 else ''} Ab 2018 explodierten die Zahlen. Allein {spitze['jahr']} verschwanden auf {de_zahl(spitze['ha'])} ha die Baumkronen. Seit 2024 sind die Werte wieder niedrig, vor allem, weil kaum noch alte Fichtenbestände übrig sind.</p>
  <figure class="dm-figur">
    <div class="dm-chart" id="wa-chart"></div>
    <figcaption>Verlust an Baumkronenfläche (Bäume ab 5 m Höhe, Kronendichte ab {SCHWELLE} %) im {R.KREIS} je Jahr, in Hektar. Daten: Hansen/UMD/Google/USGS/NASA über Global Forest Watch, Lizenz CC BY 4.0.</figcaption>
  </figure>
  <details class="ws-tabelle"><summary>Werte als Tabelle</summary>
  <div class="dm-tabelle-wrap"><table class="dm-tabelle ws-tab"><thead><tr><th scope="col">Jahr</th><th scope="col">Verlust</th></tr></thead><tbody>{tab}</tbody></table></div>
  </details>
</section>

<section aria-labelledby="wa-vergleich">
  <h2 id="wa-vergleich">Der Harz im Vergleich</h2>
  <p>Kein anderer Kreis in Sachsen-Anhalt hat so viel Wald verloren. Im {R.KREIS} sind es {de_zahl(anteil)} % des Baumbestands von 2000{f', dahinter folgt {zweiter["name"]} mit {de_zahl(zweiter["anteil"])} %' if zweiter else ''}. Der Grund: Die großen Fichtenforste Sachsen-Anhalts stehen im Harz.</p>
  <figure class="dm-figur">
    <ol class="wa-vergleich">{vergleich_html}</ol>
    <figcaption>Verlust {von}–{bis} in Prozent des Baumbestands im Jahr 2000, Kreise mit mindestens 5.000 ha Baumbestand. Daten: Global Forest Watch, CC BY 4.0.</figcaption>
  </figure>
</section>

{sat_html}
<section class="dm-text" aria-labelledby="wa-warum">
  <h2 id="wa-warum">Wie es dazu kam</h2>
  <h3>Ein Wald aus Fichten</h3>
  <p>Ursprünglich wuchsen im Harz vor allem Buchen, nur in den Hochlagen am Brocken war die Fichte von Natur aus zu Hause. Bergbau und Hütten verbrauchten über Jahrhunderte riesige Mengen Holz. Aufgeforstet wurde vor allem mit Fichten, weil sie schnell wachsen. So entstanden große, gleichaltrige Fichtenforste.</p>
  <h3>Dürre und Hitze</h3>
  <p>Die Fichte wurzelt flach und braucht viel Wasser. In den Dürrejahren 2018 bis 2020 und 2022 war der Boden monatelang ausgetrocknet, wie der <a href="/duerre/">Dürremonitor</a> zeigt. Gleichzeitig wird es im Harz wärmer, auf dem Brocken im Mittel schon fast zwei Grad gegenüber 1961 bis 1990 (<a href="/brocken/">Klima am Brocken</a>).</p>
  <h3>Der Borkenkäfer</h3>
  <p>Gesunde Fichten wehren den Buchdrucker mit Harz ab. Geschwächte Bäume können das nicht. In warmen Jahren schafft der Käfer mehrere Generationen, und jede befällt neue Bäume. So starben ab 2018 ganze Hänge innerhalb weniger Monate ab. Um die Ausbreitung zu bremsen, wurden befallene Bäume in Wirtschaftswäldern gefällt und abtransportiert.</p>
  <h3>Was jetzt wächst</h3>
  <p>Auf den Kahlflächen kommt neuer Wald, teils von selbst, teils gepflanzt: Birke, Eberesche, Buche, Bergahorn und wieder Fichte. Förster setzen auf Mischwald, der Trockenheit und Schädlingen besser standhält. Bis daraus wieder hoher Wald wird, vergehen Jahrzehnte. Für Wasserhaushalt und Talsperren ist das wichtig, denn Wald hält Regen zurück und gibt ihn langsam ab (<a href="/wasser/">Talsperren und Wasser</a>).</p>
</section>

<section class="dm-text" aria-labelledby="wa-faq">
  <h2 id="wa-faq">Häufige Fragen</h2>
  <div class="dm-faq">{faq_html}</div>
</section>

<section class="dm-text" aria-labelledby="wa-daten">
  <h2 id="wa-daten">Über die Daten</h2>
  <p>Grundlage ist der Datensatz „Tree Cover Loss“ der University of Maryland (Hansen u. a. 2013, jährlich fortgeschrieben), ausgewertet aus Landsat-Satellitenbildern mit 30 m Auflösung und bereitgestellt über Global Forest Watch unter der Lizenz CC BY 4.0. Als Wald gelten Flächen, auf denen im Jahr 2000 mindestens {SCHWELLE} % des Bodens von Baumkronen über 5 m Höhe bedeckt waren. Verlust heißt: Die Krone ist verschwunden, egal ob durch Absterben, Sturm, Feuer oder Fällung. Neu nachwachsender Wald wird nicht gegengerechnet.</p>
  <p>Die Kreisgrenzen stammen aus der Datenbank GADM, die Zahlen können deshalb leicht von amtlichen Flächenangaben abweichen. Durch Feuer gingen laut Global Forest Watch nur rund {de_zahl(feuer)} ha verloren. Die Methode wird gelegentlich verbessert, ältere und neuere Jahre sind deshalb nicht in jedem Detail vergleichbar.</p>
  <p>Mehr zum Zustand des Waldes: <a href="https://www.nw-fva.de/veroeffentlichen/waldzustandsberichte">Waldzustandsberichte der Nordwestdeutschen Forstlichen Versuchsanstalt</a> (auch für Sachsen-Anhalt) und der <a href="https://www.nationalpark-harz.de/">Nationalpark Harz</a>.</p>
  <p>Alle Werte gibt es als <a href="/wald/data.json">JSON-Datei</a>. Datenstand: Global-Forest-Watch-Version {e(d['version'])}.</p>
</section>"""

    quelle = ('Daten: Hansen/UMD/Google/USGS/NASA, <a href="https://www.globalforestwatch.org/">Global Forest Watch</a>, '
              '<a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, ausgewertet. Ohne Gewähr.')
    html = seite(
        titel=f"Wald {R.IN_REGION}: Baumverlust seit {von} durch Dürre und Borkenkäfer | {R.MARKE}",
        beschreibung=(f"Wie viel Wald hat der Harz verloren? {de_zahl(gesamt)} ha Baumbestand seit {von}, {de_zahl(anteil)} % des "
                      f"Bestands von 2000. Satellitendaten je Jahr, Vergleich mit Sachsen-Anhalt, Ursachen und Neuwald."),
        pfad="/wald/", inhalt=inhalt, brotkrumen=[("Start", "/"), ("Wald", None)], jsonld=jsonld,
        karte=sat_karte,
        extra_head=('<link rel="stylesheet" href="/assets/duerre.css">\n  <link rel="stylesheet" href="/assets/wasser.css">\n'
                    '  <link rel="stylesheet" href="/assets/wald.css">\n  <script defer src="/assets/wald.js"></script>'),
        quelle=quelle)
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(html, "utf-8", newline="\n")
    daten = {"quelle": "Hansen/UMD/Google/USGS/NASA via Global Forest Watch, CC BY 4.0", "version": d["version"],
             "schwelle_kronendichte": SCHWELLE, "kreis": R.KREIS, "wald2000_ha": k["wald2000"], "jahre": reihe,
             "vergleich": [{"name": x["name"], "verlust_ha": round(x["ha"]), "wald2000_ha": x["wald2000"],
                            "anteil": round(x["anteil"], 1)} for x in vergleich],
             "ursachen_ha": urs}
    (OUT / "data.json").write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")


def main() -> None:
    d = laden()
    erzeugen(d)
    k = d["kreise"][R.GFW_ADM2]
    print(f"{k['name']}: Wald 2000 {k['wald2000']} ha, Verlust {round(sum(a for a, _ in k['jahre'].values()))} ha, "
          f"Version {d['version']}")
    print("geschrieben:", OUT / "index.html")


if __name__ == "__main__":
    main()
