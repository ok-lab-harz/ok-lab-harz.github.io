"""Zentrale Konfiguration: alles, was dieses Lab an seinen Landkreis bindet.

Alle Skripte unter scripts/ lesen Kreis, Namen, Adressen und Texte von hier. Für einen anderen Landkreis
(z. B. die Börde: AGS 15083, Relation 62359, UKREIS 83) genügt es, diese Datei anzupassen.
Nur Standardbibliothek, keine Abhängigkeiten.
"""
from __future__ import annotations

# ---------------------------------------------------------------- Kreis
AGS = "15085"                      # Amtlicher Gemeindeschlüssel des Landkreises (Land 15 = Sachsen-Anhalt)
KREIS_RELATION = 62429             # OSM-Relation, geprüft über de:amtlicher_gemeindeschluessel=15085
KREIS = "Landkreis Harz"
IM_KREIS = "im Landkreis Harz"
DES_KREISES = "des Landkreises Harz"
KREISSTADT = "Halberstadt"
BUNDESLAND = "Sachsen-Anhalt"
GEMEINDEN_ANZAHL = 20              # Wahlatlas prüft, dass jede Wahl genau so viele heutige Gemeinden ergibt

# Kurzname der Region in Fließtexten: „Leben im Harz“, „Kennst du den Harz?“
REGION = "Harz"
IN_REGION = "im Harz"
REGION_NOM = "der Harz"
REGION_AKK = "den Harz"

KREIS_ENTSTEHUNG = ("Der Landkreis Harz entstand am 1. Juli 2007 aus den Landkreisen Halberstadt, Wernigerode und "
                    "Quedlinburg sowie der Stadt Falkenstein/Harz aus dem Landkreis Aschersleben-Staßfurt.")
GEMEINDEREFORM = ("Seit den Gemeindegebietsreformen von 2009 bis 2014 gibt es {n} Gemeinden: 13 Einheitsgemeinden "
                  "und 7 Mitgliedsgemeinden der Verbandsgemeinde Vorharz.")
# Wahlatlas, „So sind die Zahlen zu lesen“: Gebietsstand früher und heute
WAHL_GEBIET = ("1990 bestand das Gebiet des heutigen Landkreises aus vielen kleinen Gemeinden in vier Kreisen. Seitdem "
               "wurden Kreise und Gemeinden mehrfach zusammengelegt, 2007 zum Landkreis Harz und zwischen 2009 und 2014 "
               "zu den heutigen {n} Gemeinden.")
QUIZ_BEISPIEL = "Wo liegt Hedersleben, wo Stiege, und zu welcher Gemeinde gehört Gernrode?"
SUCH_BEISPIEL = "z. B. Eier, Halberstadt"

# ---------------------------------------------------------------- Lab
MARKE = "OK Lab Harz"
MARKE_HTML = "OK Lab <b>Harz</b>"
BASIS_URL = "https://oklab-harz.de"                   # Domain, eingerichtet über CNAME und GitHub Pages
REPO = "ok-lab-harz/ok-lab-harz.github.io"            # GitHub-Organisation und Repository
UA = "ok-lab-harz"                                    # Präfix für den User-Agent bei Datenabrufen

# Einzelne Betriebsseiten und Branchenlisten nicht an Suchmaschinen geben. Rund 1.400 ähnliche Seiten aus OSM-Daten
# haben Google ab dem 27.11.2026 dazu gebracht, fast das ganze OK Lab Börde aus dem Index zu nehmen; der Harz hat
# denselben Aufbau. Die Seiten bleiben für Besucher erreichbar; im Index und in der Sitemap stehen nur Seiten mit
# eigenständigem Inhalt (Betriebe-Übersicht je Gemeinde, Orte, Projektseiten).
BETRIEBE_IN_SUCHMASCHINEN = False

# Module, die es in diesem Lab (noch) nicht gibt: keine Links, keine Sitemap-Einträge, keine Seiten
MODULE = {
    "veranstaltungen": False,
    "feuerwehr": True,
    "regional": False,
    "zeitschichten": False,
    "ratskarte": False,
    "steine": True,
    "burgen": True,
}

# ---------------------------------------------------------------- Datenquellen
UNFALL_ULAND, UNFALL_UREGBEZ, UNFALL_UKREIS = 15, 0, 85   # Unfallatlas (Destatis)
MASTR_LANDKREIS = "Harz"                                   # Marktstammdatenregister, Filter „Landkreis“

# Pendelziele für „Leben im …“ (Luftlinie zum Hauptbahnhof): id, Name, Länge, Breite
ZIELE = [("magdeburg", "Magdeburg", 11.6271, 52.1306), ("braunschweig", "Braunschweig", 10.5401, 52.2524)]

# Klima am Brocken: lange Klimareihen (DWD-Klima-Tageswerte): id, Name, Höhe in m
KLIMA_GIPFEL = (722, "Brocken", 1135)
KLIMA_VORLAND = (4032, "Quedlinburg", 142)

# Wald: Global Forest Watch (GADM 3.6) – Land und Kreis; Namen der Kreise im Land in GADM-Reihenfolge
GFW_ISO, GFW_ADM1, GFW_ADM2 = "DEU", 13, 7
GFW_KREISE = ["Altmarkkreis Salzwedel", "Anhalt-Bitterfeld", "Börde", "Burgenlandkreis", "Dessau-Roßlau",
              "Halle (Saale)", "Harz", "Jerichower Land", "Magdeburg", "Mansfeld-Südharz", "Saalekreis",
              "Salzlandkreis", "Stendal", "Wittenberg"]

# Dürremonitor: DWD-Stationen mit Bodenfeuchte (derived_germany/soil): id, Name, Lage, Breite, Länge.
# Die erste ist die Hauptstation für die Texte (Quedlinburg: Harzvorland, Reihe seit 1945).
# Der Brocken (722) hat keine Bodenfeuchte-Reihe; er misst nur Klima.
DWD_STATIONEN = [
    (4032, "Quedlinburg", "im Harzvorland an der Bode, im Regenschatten des Harzes", 51.80, 11.13),
    (6266, "Huy-Pabstorf", "im Norden des Landkreises, im nördlichen Harzvorland", 52.03, 10.96),
    (5490, "Wernigerode", "am Nordrand des Harzes", 51.85, 10.77),
    (2044, "Harzgerode", "im Unterharz auf rund 400 m Höhe, an der Selke", 51.65, 11.14),
]
