# Projektideen für den Harz

Eine Sammlung zum Start. **Bevor ein Projekt startet, müssen Datenquelle und Lizenz geprüft werden.** Die genannten Quellen sind Ausgangspunkte.

Status-Legende: 💡 Idee · 🔨 In Arbeit · ✅ Läuft

## Läuft ✅

| Projekt | Pfad | Daten | Aktualisierung |
| --- | --- | --- | --- |
| Orte im Harz (Ortssteckbriefe) | `orte/` | OpenStreetMap (ODbL), VG250 (dl-de/by-2-0) | wöchentlich |
| Betriebe im Harz mit Karten-Check | `betriebe/` | OpenStreetMap (ODbL) | wöchentlich |
| Leben im Harz | `leben/` | OpenStreetMap (ODbL) | wöchentlich |
| Wahlatlas Harz | `wahlen/` | Statistisches Landesamt Sachsen-Anhalt | nach jeder Wahl |
| Dürremonitor Harz | `duerre/` | DWD (GeoNutzV) | täglich |
| Klima am Brocken | `brocken/` | DWD (GeoNutzV) | täglich |
| Feuerwehren im Harz | `feuerwehr/` | OpenStreetMap (ODbL) | wöchentlich |
| Talsperren und Wasser | `wasser/` | DWD, Wikidata (CC0), OSM | täglich |
| Wald im Harz | `wald/` | Global Forest Watch (CC BY 4.0) | monatlich geprüft |
| Bus und Bahn | `bus-bahn/` | gtfs.de / DELFI (CC BY 4.0) | wöchentlich |
| Steinerne Zeugen im Harz | `steine/` | OpenStreetMap (ODbL), Wikidata (CC0) | wöchentlich |
| Burgen und Schlösser im Harz | `burgen/` | OpenStreetMap (ODbL), Wikidata (CC0), Wikimedia Commons (je Bild) | monatlich |
| Harz-Quiz | `quiz/` | VG250, OpenStreetMap | wöchentlich |
| Unfallatlas Harz | `unfallatlas/` | Unfallatlas der Statistischen Ämter (dl-de/by-2-0) | jährlich im August |
| Energiewende-Monitor Harz | `energiewende/` | Marktstammdatenregister (dl-de/by-2-0) | monatlich |

## Aus dem OK Lab Börde, später übernehmen 💡

Der Code dafür liegt im Repository des OK Lab Börde. Die Module sind in `scripts/region.py` unter `MODULE` abgeschaltet.

- **Veranstaltungen:** Quellen (Kalender von Landkreis, Städten und Gemeinden, Harzer Tourismusverband) müssen neu gesucht werden.
- **Regional einkaufen (Hofläden):** Code ist vorhanden (`scripts/orte/regional.py`), Saisonkalender für Harz und Harzvorland anpassen.
- **Zeitschichten:** Ereignisse müssen von Hand mit Quelle gesammelt werden (Welterbe Quedlinburg, Bergbau im Unterharz, Grenze am Brocken …).
- **Ratskarte:** Ratsinformationssysteme der Städte im Harz prüfen (OParl?).

## Harz-eigene Ideen 💡

- **Füllstände und Pegel live:** Talsperrenbetrieb Sachsen-Anhalt und LHW (Hochwasservorhersagezentrale) um offene Lizenz bzw. Schnittstelle bitten; bisher nur verlinkt auf `/wasser/`.
- **Tourismus in Zahlen:** Gäste und Übernachtungen je Gemeinde (Statistisches Landesamt). Neutral darstellen, ohne einzelne Betriebe hervorzuheben.
- **Welterbe und Harzer Schmalspurbahn:** Fahrplan-Erreichbarkeit (GTFS/DELFI) für Bus, Bahn und HSB.
- **Netzabdeckung, Ratsinfo, Sensor-Projekt:** wie im OK Lab Börde.
