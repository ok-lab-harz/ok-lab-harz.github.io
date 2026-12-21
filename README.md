# OK Lab Harz

Ein offenes Lab für **Offene Daten, Freie Software und Open Government** im Landkreis Harz
(Halberstadt, Wernigerode, Quedlinburg, Blankenburg, Thale, Harzgerode, Oberharz am Brocken und Umgebung).

Vorbild sind die OK Labs im Netzwerk [Code for Germany](https://codefor.de/). Der Code stammt aus dem
[OK Lab Börde](https://github.com/ok-lab-boerde/ok-lab-boerde.github.io) und wurde auf eine zentrale Konfiguration umgestellt.

## Ein Landkreis, eine Konfiguration

Alles, was die Seite an den Landkreis bindet, steht in [`scripts/region.py`](scripts/region.py):
Kreisschlüssel (AGS 15085), OSM-Relation, Namen und Textbausteine, Kreisstadt, Basis-URL, Markenname,
UKREIS für den Unfallatlas, Landkreisname im Marktstammdatenregister, DWD-Stationen für den Dürremonitor,
Pendelziele und welche Module eingeschaltet sind. Alle Skripte lesen von dort.
Die von Hand gepflegten Seiten (`index.html`, `impressum.html`, `datenschutz.html`, `404.html`, `feedback/`,
`betriebe/index.html`, `energiewende/index.html`, `unfallatlas/index.html`) enthalten Name und Adresse direkt.

## Inhalt dieses Repositorys

| Pfad | Inhalt |
| --- | --- |
| `index.html`, `css/`, `assets/` | Statische Website des Labs |
| `impressum.html`, `datenschutz.html` | Pflichtseiten |
| `docs/projektideen.md` | Projektideen für den Harz |
| `orte/`, `betriebe/`, `leben/` | Ortssteckbriefe, Betriebe-Karte mit Karten-Check, „Leben im Harz“ (erzeugt von `scripts/orte/`, siehe [orte/README.md](orte/README.md)) |
| `feuerwehr/` | Feuerwehren: alle Feuerwehrhäuser aus OpenStreetMap je Gemeinde, mit Karten-Check (erzeugt von `scripts/orte/build.py`) |
| `wahlen/` | Wahlatlas: alle Landtags-, Bundestags- und Europawahlen seit 1990 je Gemeinde, über die Nachfolge-AGS des Statistischen Landesamts auf die heutigen 20 Gemeinden umgerechnet (erzeugt von `scripts/wahlen/build.py`, nur nach neuen Wahlen) |
| `duerre/` | Dürremonitor: tägliche Bodenfeuchte des DWD für Quedlinburg, Huy-Pabstorf, Wernigerode und Harzgerode (erzeugt von `scripts/duerre/build.py`) |
| `brocken/` | Klima am Brocken: DWD-Reihe seit 1896 im Vergleich mit Quedlinburg (erzeugt von `scripts/brocken/build.py`) |
| `wasser/` | Talsperren und Wasser: Steckbriefe (Wikidata), Niederschlag Brocken (DWD), Bergbauteiche (erzeugt von `scripts/wasser/build.py`) |
| `wald/` | Wald im Harz: Baumverlust je Jahr seit 2001 aus Global Forest Watch, Karte und Gemeinden aus Satellitendaten (erzeugt von `scripts/satellit/build.py` und `scripts/wald/build.py`, monatlich geprüft) |
| `bus-bahn/` | Bus und Bahn: Abfahrten je Haltestelle werktags, samstags, sonntags aus dem GTFS-Fahrplan (erzeugt von `scripts/bahn/extrakt.py` und `scripts/bahn/build.py`, wöchentlich) |
| `steine/` | Steinerne Zeugen im Harz: Denkmale, Kreuze, Meilen- und Grenzsteine aus OSM mit Material, Inschrift und Entstehungszeit (erzeugt wöchentlich von `scripts/steine/`, Entstehungszeit teils aus Wikidata; übernommen aus dem OK Lab Börde) |
| `burgen/` | Burgen und Schlösser im Harz: Burgen, Burgruinen, Burgställe, Schlösser, Gutshäuser und Rittergüter aus OSM und Wikidata mit Bild, Entstehungsjahr und Wikipedia-Link (erzeugt monatlich von `scripts/burgen/`, Entstehungsjahr aus Wikidata, Bilder von Wikimedia Commons) |
| `quiz/` | Harz-Quiz: Gemeinden, Ortsteile und Orte auf der Karte finden (erzeugt von `scripts/quiz/build.py`) |
| `unfallatlas/` | Unfallatlas (Karte, Daten, eigene [README](unfallatlas/README.md)), aufbereitet von `scripts/unfallatlas/build.py` |
| `energiewende/` | Energiewende-Monitor, Daten von `scripts/fetch_mastr.py` |
| `assets/gemeinden.geojson` | Vereinfachte Gemeindegrenzen (VG250) für Wahlatlas und Quiz, erzeugt von `scripts/orte/build.py` |
| `sitemap.xml`, `robots.txt` | Für Suchmaschinen (Sitemap wird von `scripts/orte/build.py` erzeugt) |
| `.github/workflows/` | Automatische Aktualisierung: Dürre, Brocken und Wasser täglich, Orte, Quiz und Bus und Bahn wöchentlich, Energiewende, Wald und Burgen monatlich, Unfallatlas jährlich |
| `logo/` | Logo als SVG |

Noch nicht eingeschaltet (`MODULE` in `scripts/region.py`): Veranstaltungen, Hofläden, Zeitschichten, Ratskarte.

## Daten neu erzeugen

Nur Python mit Standardbibliothek. Reihenfolge beim ersten Mal:

```bash
python scripts/orte/fetch.py        # OSM (Overpass) und VG250, höchstens einmal pro Woche
python scripts/fetch_mastr.py       # Energiewende
python scripts/unfallatlas/build.py # Unfallatlas
python scripts/duerre/build.py      # Dürremonitor
python scripts/brocken/build.py     # Klima am Brocken
python scripts/wasser/build.py      # Talsperren und Wasser
python scripts/bahn/extrakt.py      # Bus und Bahn: Fahrpläne laden (Nahverkehr 335 MB, Regionalverkehr 15 MB) und Kreis herausziehen
python scripts/bahn/build.py        # Bus und Bahn: Seite
python scripts/wald/build.py        # Wald im Harz (Karte und Gemeinden vorher mit scripts/satellit/, siehe Sonderregel)
python scripts/wahlen/build.py      # Wahlatlas (braucht assets/gemeinden.geojson)
python scripts/orte/build.py        # Seiten, Gemeindegrenzen und Sitemap (nach dem Wahlatlas noch einmal)
python scripts/quiz/build.py        # Quiz
```

### Sonderregel: Satellitendaten

Alle Skripte kommen mit der Python-Standardbibliothek aus, mit einer Ausnahme: `scripts/satellit/` wertet
Satellitenbilder (GeoTIFF-Raster) aus und braucht dafür `rasterio` und `numpy`. Diese Pakete muss man einmalig
nachinstallieren, am besten in einer eigenen Umgebung:

```bash
python -m venv .venv-satellit
.venv-satellit/bin/pip install -r scripts/satellit/requirements.txt      # Windows: .venv-satellit\Scripts\pip
.venv-satellit/bin/python scripts/satellit/build.py                      # Windows: .venv-satellit\Scripts\python
```

Der zugehörige Workflow installiert die Pakete selbst. Neue Skripte sollen weiter ohne Zusatzpakete auskommen;
die Ausnahme gilt nur, wenn Rasterdaten anders nicht auszuwerten sind.

## Website lokal ansehen

```bash
python -m http.server 8000
```

Dann http://localhost:8000 aufrufen.

## Veröffentlichen (GitHub Pages)

1. Organisation `ok-lab-harz` und Repository `ok-lab-harz.github.io` sind angelegt, Pages läuft von `main`.
2. Heißen Organisation oder Repository anders, `REPO` in `scripts/region.py` sowie die GitHub-Links in den statischen Seiten anpassen.
3. Die Domain `oklab-harz.de` ist über die Datei `CNAME` und *Settings → Pages* eingerichtet, die Basis-URL steht in `scripts/region.py`.

Die Seite lädt bewusst keine externen Schriften oder Skripte, nur auf Kartenseiten die Kacheln von OpenStreetMap.

## Datenquellen und Lizenzen

- OpenStreetMap: © OpenStreetMap-Mitwirkende, [ODbL](https://opendatacommons.org/licenses/odbl/)
- Gemeindegrenzen: Verwaltungsgebiete 1:250 000 (VG250), © GeoBasis-DE / BKG, [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0)
- Wahlergebnisse: © Statistisches Landesamt Sachsen-Anhalt, Halle (Saale)
- Bodenfeuchte und Klima: Deutscher Wetterdienst, Nutzung nach GeoNutzV
- Unfallatlas: Statistische Ämter des Bundes und der Länder, dl-de/by-2-0
- Marktstammdatenregister: Bundesnetzagentur, dl-de/by-2-0
- Fahrpläne: gtfs.de, Grundlage DELFI e.V., [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Baumverlust: Hansen/UMD/Google/USGS/NASA über Global Forest Watch, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Talsperren-Zahlen: Wikidata, CC0. Füllstände und Pegel (Talsperrenbetrieb, LHW) sind nicht offen lizenziert und werden nur verlinkt.
- Schriften Fraunces und Inter: selbst gehostet unter `assets/fonts/`, [SIL Open Font License 1.1](assets/fonts/)

## Mitmachen

Alle sind willkommen: Entwickler:innen, Designer:innen, Daten-Interessierte, Verwaltung, Journalist:innen und neugierige Bürger:innen.
Ideen und Fragen bitte als Issue eintragen. Wir orientieren uns am [Code of Conduct von Code for Germany](https://codefor.de/grundsaetze/).

## Lizenz

Inhalte: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de) · Code: MIT (siehe `LICENSE`)
