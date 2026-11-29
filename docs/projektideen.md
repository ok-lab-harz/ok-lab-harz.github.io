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
| Harz-Quiz | `quiz/` | VG250, OpenStreetMap | wöchentlich |
| Unfallatlas Harz | `unfallatlas/` | Unfallatlas der Statistischen Ämter (dl-de/by-2-0) | jährlich im August |
| Energiewende-Monitor Harz | `energiewende/` | Marktstammdatenregister (dl-de/by-2-0) | monatlich |

## Aus dem OK Lab Börde, später übernehmen 💡

Der Code dafür liegt im Repository des OK Lab Börde. Die Module sind in `scripts/region.py` unter `MODULE` abgeschaltet.

- **Veranstaltungen:** Quellen (Kalender von Landkreis, Städten und Gemeinden, Harzer Tourismusverband) müssen neu gesucht werden.
- **Feuerwehren:** Code ist vorhanden (`scripts/orte/feuerwehr.py`), Texte und Karten-Check prüfen, dann `MODULE["feuerwehr"]` einschalten.
- **Regional einkaufen (Hofläden):** Code ist vorhanden (`scripts/orte/regional.py`), Saisonkalender für Harz und Harzvorland anpassen.
- **Zeitschichten:** Ereignisse müssen von Hand mit Quelle gesammelt werden (Welterbe Quedlinburg, Bergbau im Unterharz, Grenze am Brocken …).
- **Ratskarte:** Ratsinformationssysteme der Städte im Harz prüfen (OParl?).

## Harz-eigene Ideen 💡

- **Waldzustand und Borkenkäfer im Oberharz:** Waldzustandsbericht Sachsen-Anhalt, Copernicus/Sentinel-2. Datenquelle und Lizenz prüfen.
- **Klima am Brocken:** DWD-Station 722 mit Reihe seit 1896 (Temperatur, Schnee, Nebel), im Vergleich zu Quedlinburg im Regenschatten.
- **Talsperren und Pegel:** Füllstände von Rappbode und anderen Talsperren, Pegel an Bode, Selke und Holtemme (Talsperrenbetrieb, LHW, PEGELONLINE).
- **Tourismus in Zahlen:** Gäste und Übernachtungen je Gemeinde (Statistisches Landesamt). Neutral darstellen, ohne einzelne Betriebe hervorzuheben.
- **Welterbe und Harzer Schmalspurbahn:** Fahrplan-Erreichbarkeit (GTFS/DELFI) für Bus, Bahn und HSB.
- **Netzabdeckung, Ratsinfo, Sensor-Projekt:** wie im OK Lab Börde.
