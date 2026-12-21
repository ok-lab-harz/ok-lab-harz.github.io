"""Tests für die reinen Funktionen in build.py (Zusammenführen, Gruppen)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402


def osm(o, name, lat, lon, **tags):
    d = {"o": o, "lat": lat, "lon": lon, "tags": tags}
    if name:
        d["name"] = name
    return d


def wd(qid, name, lat, lon, klassen, **extra):
    d = {"qid": qid, "name": name, "lat": lat, "lon": lon, "klassen": klassen,
         "bild": None, "jahr": None, "jahr_genau": 9, "wikipedia": None}
    d.update(extra)
    return d


class Gruppen(unittest.TestCase):
    def test_gruppe_osm(self):
        g = B.gruppe_osm
        self.assertEqual(g({"historic": "castle", "castle_type": "defensive"}), "burg")
        self.assertEqual(g({"historic": "castle", "castle_type": "defensive", "ruins": "yes"}), "ruine")
        self.assertEqual(g({"historic": "ruins", "ruins": "castle"}), "ruine")
        self.assertEqual(g({"historic": "ruins"}), "ruine")
        self.assertEqual(g({"historic": "castle", "castle_type": "stately"}), "schloss")
        self.assertEqual(g({"historic": "palace"}), "schloss")
        self.assertEqual(g({"historic": "manor"}), "gut")
        self.assertIsNone(g({"historic": "citywalls"}))
        self.assertIsNone(g({"historic": "tower"}))

    def test_gruppe_wd_rangfolge(self):
        self.assertEqual(B.gruppe_wd(["Q23413", "Q1015644"]), "burgstall")
        self.assertEqual(B.gruppe_wd(["Q23413", "Q17715832"]), "ruine")
        self.assertIsNone(B.gruppe_wd(["Q1440300"]))

    def test_manor_mit_schlossname_ist_schloss(self):
        self.assertEqual(B.gruppe("Schloss Langenstein", "gut", None), "schloss")
        self.assertEqual(B.gruppe("Burg Beispiel", "gut", None), "burg")
        self.assertEqual(B.gruppe("Gutshaus Berssel", "gut", None), "gut")

    def test_wd_vor_osm(self):
        self.assertEqual(B.gruppe("X", "burg", "ruine"), "ruine")


class Zusammenfuehren(unittest.TestCase):
    CASTLE = {"historic": "castle", "castle_type": "defensive"}

    def test_zusammen_ueber_qid(self):
        o = [osm("n1", "Burg A", 51.80, 10.80, wikidata="Q1", **self.CASTLE)]
        w = [wd("Q1", "Burg A", 51.80, 10.80, ["Q23413"])]
        r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["o"], "n1")
        self.assertEqual(r[0]["q"], "Q1")

    def test_gleicher_name_nah_wird_zusammengelegt(self):
        o = [osm("w9", "Lauenburg", 51.8000, 10.8000, wikidata="Q601954", **self.CASTLE)]
        w = [wd("Q999", "Burg Lauenburg", 51.8000, 10.8021, ["Q23413"])]  # ca. 150 m
        r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["name"], "Lauenburg")
        self.assertEqual(r[0]["o"], "w9")
        self.assertIn("q", r[0])

    def test_gleicher_name_weit_weg_bleibt_getrennt(self):
        o = [osm("n1", "Gutshaus", 51.80, 10.80, historic="manor"),
             osm("n2", "Gutshaus", 51.85, 10.85, historic="manor")]
        self.assertEqual(len(B.zusammenfuehren(o, [])), 2)

    def test_doppelt_in_osm(self):
        o = [osm("n1", "Rittergut Berssel", 51.8000, 10.8000, historic="manor"),
             osm("w2", "Rittergut Berssel", 51.8003, 10.8002, historic="manor")]
        self.assertEqual(len(B.zusammenfuehren(o, [])), 1)

    def test_ohne_namen_entfaellt(self):
        o = [osm("n1", None, 51.8, 10.8, **self.CASTLE)]
        self.assertEqual(B.zusammenfuehren(o, []), [])

    def test_ohne_gruppe_entfaellt(self):
        w = [wd("Q5", "Aussichtsturm", 51.8, 10.8, ["Q1440300"])]
        self.assertEqual(B.zusammenfuehren([], w), [])

    def test_wd_felder_und_gruppe(self):
        w = [wd("Q7", "Burg Z", 51.8, 10.8, ["Q17715832"], jahr=1200, wikipedia="Burg Z",
                bild={"thumb": "t"})]
        r = B.zusammenfuehren([], w)
        self.assertEqual(r[0]["g"], "ruine")
        self.assertEqual(r[0]["jahr"], 1200)
        self.assertEqual(r[0]["wp"], "Burg Z")
        self.assertEqual(r[0]["bild"], {"thumb": "t"})
        self.assertNotIn("o", r[0])


class Nachbesserung(unittest.TestCase):
    CASTLE = {"historic": "castle", "castle_type": "defensive"}

    def test_osm_qid_bleibt(self):
        o = [osm("n1", "Burg A", 51.8, 10.8, wikidata="Q1", **self.CASTLE)]
        w = [wd("Q2", "Burg A", 51.8, 10.8, ["Q23413"]), wd("Q1", "Burg A", 51.8, 10.8, ["Q23413"],
                                                           jahr=1100)]
        r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["q"], "Q1")
        self.assertEqual(r[0]["jahr"], 1100)

    def test_weitere_wd_zeile_ueber_wd_qid(self):
        o = [osm("n1", "Burg A", 51.8, 10.8, wikidata="Q1", **self.CASTLE)]
        w = [wd("Q2", "Burg A", 51.8, 10.8, ["Q23413"]), wd("Q2", "Anders", 52.5, 11.5, ["Q23413"])]
        self.assertEqual(len(B.zusammenfuehren(o, w)), 1)

    def test_ganze_woerter(self):
        self.assertEqual(B.gruppe("Gut Burgdorf", "gut", None), "gut")
        self.assertEqual(B.gruppe("Schlossberg", "gut", None), "gut")
        self.assertEqual(B.gruppe("schloss Foo", "gut", None), "schloss")

    def test_name_entscheidet_burg_schloss_gut(self):
        g = B.gruppe
        self.assertEqual(g("Jagdschloß Spiegelsberge", "gut", None), "schloss")
        self.assertEqual(g("Großes Schloß", "schloss", "burg"), "schloss")
        self.assertEqual(g("Burg Schierke", "schloss", None), "burg")
        self.assertEqual(g("Wasserburg Zilly", None, "schloss"), "burg")
        self.assertEqual(g("Gut Burgdorf", "gut", None), "gut")
        self.assertEqual(g("Schlossberg", "gut", None), "gut")
        self.assertEqual(g("Schlosshotel Zum Markgrafen", "gut", None), "gut")
        # Ruine und Burgstall bleiben
        self.assertEqual(g("Schlossruine", "ruine", None), "ruine")
        self.assertEqual(g("Schloss Elbingerode", None, "ruine"), "ruine")
        self.assertEqual(g("Harburg", None, "burgstall"), "burgstall")
        # Gutsnamen mit Ortsnamen auf -burg bleiben Gut
        self.assertEqual(g("Domäne Blankenburg", None, "gut"), "gut")
        self.assertEqual(g("Haus Nienburg", "gut", None), "gut")
        self.assertEqual(g("Rittergut Wasserburg", "gut", None), "gut")

    def test_name_enthalten_und_nah(self):
        o = [osm("n1", "Schlossmuseum auf dem Stiftsberg", 51.78632, 11.13651, historic="castle",
                 castle_type="fortress"),
             osm("n2", "Altenburg Langenstein", 51.85166, 10.98608, historic="castle", castle_type="fortress")]
        w = [wd("Q1", "Schlossmuseum", 51.786301, 11.136609, ["Q751876"]),
             wd("Q2", "Altenburg", 51.851666, 10.985833, ["Q17715832"])]
        r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 2)
        self.assertEqual({x["g"] for x in r}, {"schloss", "ruine"})

    def test_jahr_nur_bei_jahresgenauigkeit(self):
        w = [wd("Q1", "Burg A", 51.8, 10.8, ["Q23413"], jahr="1100", jahr_genau=7),   # Jahrhundert
             wd("Q2", "Burg B", 51.9, 10.9, ["Q23413"], jahr="1150", jahr_genau=8),   # Jahrzehnt
             wd("Q3", "Burg C", 52.0, 11.0, ["Q23413"], jahr="1164", jahr_genau=9),
             wd("Q4", "Burg D", 52.1, 11.1, ["Q23413"], jahr="1200", jahr_genau=11),  # Tag
             wd("Q5", "Burg E", 52.2, 11.2, ["Q23413"], jahr="1300", jahr_genau=None)]
        r = {x["q"]: x.get("jahr") for x in B.zusammenfuehren([], w)}
        self.assertEqual(r, {"Q1": None, "Q2": None, "Q3": "1164", "Q4": "1200", "Q5": None})

    def test_handliste_elbingerode_und_hasselfelde(self):
        o = [osm("w201379567", "Schlossruine", 51.7685209, 10.803925, historic="castle", ruins="yes"),
             osm("n375526119", "Königsburg", 51.6920341, 10.8602532, historic="castle", castle_type="defensive",
                 wikidata="Q1588655")]
        w = [wd("Q126721668", "Schloss Elbingerode", 51.768333, 10.803888, ["Q17715832"]),
             wd("Q126710353", "Burg Hasselfelde", 51.691944, 10.860277, ["Q17715832"])]
        r = sorted((x["name"], x["g"], x.get("q")) for x in B.zusammenfuehren(o, w))
        self.assertEqual(r, [("Königsburg", "ruine", "Q1588655"), ("Schloss Elbingerode", "ruine", "Q126721668")])

    def test_handliste_meisdorf(self):
        o = [osm("w38692473", "Altes Schloss", 51.6935, 11.2827, historic="castle", castle_type="stately"),
             osm("w38692472", "Neues Schloss", 51.6937, 11.2832, historic="castle", castle_type="stately"),
             osm("n6418595613", "Schloss Meisdorf", 51.6937, 11.2828, historic="castle", wikidata="Q1647249")]
        r = B.zusammenfuehren(o, [])
        self.assertEqual([(x["name"], x["g"], x["q"]) for x in r], [("Schloss Meisdorf", "schloss", "Q1647249")])

    def test_nahe_paare(self):
        obj = [{"n": "A", "y": 51.8, "x": 10.8}, {"n": "B", "y": 51.8002, "x": 10.8},  # ca. 22 m
               {"n": "C", "y": 51.9, "x": 10.8}]
        self.assertEqual([(a["n"], b["n"], round(m)) for a, b, m in B.nahe_paare(obj, 50)], [("A", "B", 22)])

    def test_allgemeine_namen_muster(self):
        a = B.anzeigename
        self.assertEqual(a("Altes Schloss", "Falkenstein"), "Altes Schloss (Falkenstein)")
        self.assertEqual(a("Großes Schloß", "Blankenburg"), "Großes Schloß (Blankenburg)")
        self.assertEqual(a("Schlossruine", "Elbingerode"), "Schlossruine (Elbingerode)")
        self.assertEqual(a("Neues Schloss Meisdorf", "X"), "Neues Schloss Meisdorf")

    def test_links_nur_http(self):
        v = {"name": "Burg", "g": "burg", "lat": 51.8, "lon": 10.8, "bild": "a.jpg"}
        commons = {"a.jpg": {"thumb": "https://x/330px-a.jpg", "urheber": "U", "lizenz": "L",
                             "lizenz_url": "javascript:alert(1)", "seite": "//commons/x"}}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / B.bild_datei("a.jpg", "https://x/330px-a.jpg")).write_bytes(b"x")
            r = B.eintrag(v, "Ort", 0, commons, Path(tmp))
        self.assertEqual(set(r["b"]), {"t", "u", "l"})

    def test_enthalten_nicht_bei_verschiedenen_qids(self):
        # Jagdschloss Spiegelsberge und Spiegelsberge 4: eigene Wikidata-Objekte, 200 m auseinander
        o = [osm("w1", "Jagdschloß Spiegelsberge", 51.87441, 11.04256, wikidata="Q1678379", historic="castle",
                 castle_type="manor")]
        w = [wd("Q22693971", "Spiegelsberge 4", 51.873497, 11.045222, ["Q12292478"])]
        self.assertEqual(len(B.zusammenfuehren(o, w)), 2)

    def test_enthalten_nur_ganze_woerter_und_nah(self):
        o = [osm("n1", "Burg", 51.8, 10.8, historic="castle"),
             osm("n2", "Lauenburg", 51.8, 10.8001, historic="castle"),
             osm("n3", "Königsburg", 51.69203, 10.86025, historic="castle"),
             osm("n4", "Ruine Königsburg", 51.73841, 10.76728, historic="castle", ruins="yes")]
        self.assertEqual(len(B.zusammenfuehren(o, [])), 4)

    def test_handliste(self):
        o = [osm("w1", "Fürstliches Schloss zu Hessen - Oberburg", 52.01902, 10.78127, historic="castle",
                 castle_type="stately"),
             osm("w2", "Fürstliches Schloss zu Hessen - Unterburg", 52.01885, 10.78027, historic="castle",
                 castle_type="stately")]
        w = [wd("Q9", "Schloss Hessen", 52.0189, 10.7806, ["Q751876"], wikipedia="https://de.wikipedia.org/wiki/S")]
        with mock.patch.object(B, "ZUSAMMEN", [("Q9", "w1"), ("Q9", "w2")]):
            r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["name"], "Schloss Hessen")
        self.assertEqual((r[0]["lat"], r[0]["q"], r[0]["wp"]), (52.0189, "Q9", "https://de.wikipedia.org/wiki/S"))
        self.assertIn(r[0]["o"], ("w1", "w2"))

    def test_handliste_ids_gibt_es(self):
        for a, b in B.ZUSAMMEN:
            for i in (a, b):
                self.assertRegex(i, r"^(Q\d+|[nwr]\d+)$")

    def test_osm_dublette_bessere_gruppe(self):
        o = [osm("n1", "Burg B", 51.8, 10.8, **self.CASTLE),
             osm("n2", "Burg B", 51.8, 10.8, historic="castle", ruins="yes")]
        r = B.zusammenfuehren(o, [])
        self.assertEqual([x["g"] for x in r], ["ruine"])

    def test_wd_ohne_koordinaten(self):
        o = [osm("n1", "Burg A", 51.8, 10.8, wikidata="Q1", **self.CASTLE)]
        w = [wd("Q1", "Burg A", None, None, ["Q23413"], jahr=1100), wd("Q9", "Burg C", None, None, ["Q23413"])]
        r = B.zusammenfuehren(o, w)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["jahr"], 1100)


class Hilfen(unittest.TestCase):
    def test_bild_ohne_lizenz_entfaellt(self):
        self.assertIsNone(B.bild_info("a.jpg", {"a.jpg": {"urheber": "X", "lizenz": ""}}))
        self.assertIsNone(B.bild_info("a.jpg", {"a.jpg": {"urheber": "", "lizenz": "CC0"}}))
        self.assertIsNone(B.bild_info("b.jpg", {}))
        r = B.bild_info("a.jpg", {"a.jpg": {"thumb": "t", "urheber": "X", "lizenz": "CC BY 4.0",
                                            "lizenz_url": "u", "seite": "s"}})
        self.assertEqual(r["urheber"], "X")
        self.assertEqual(r["lizenz"], "CC BY 4.0")

    def test_anzeigename(self):
        self.assertEqual(B.anzeigename("Gutshaus", "Berßel"), "Gutshaus (Berßel)")
        self.assertEqual(B.anzeigename("Schloss Ilsenburg", "Ilsenburg"), "Schloss Ilsenburg")

    def test_konstanten(self):
        self.assertEqual(B.ABSTAND_M, 300)
        self.assertEqual(len(B.GRUPPEN), 5)
        self.assertEqual(B.WD_KLASSEN["Q17715832"], "ruine")


class Seite(unittest.TestCase):
    OBJ = [{"n": "Burg A", "g": "burg", "y": 51.8, "x": 10.8, "k": 0}]

    def test_daten_stand_bleibt(self):
        alt = {"stand": "2026-11-01", "objekte": [dict(o) for o in self.OBJ]}
        self.assertEqual(B.stand_fuer(self.OBJ, alt, "2026-12-21"), "2026-11-01")
        neu = [dict(self.OBJ[0], n="Burg B")]
        self.assertEqual(B.stand_fuer(neu, alt, "2026-12-21"), "2026-12-21")
        self.assertEqual(B.stand_fuer(self.OBJ, None, "2026-12-21"), "2026-12-21")

    def test_pruefen_ohne_commons_und_unter_80_prozent(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "wikidata.json").write_text('[{"qid": "Q1", "bild": "A.jpg"}]', encoding="utf-8")
            d = {"objekte": [{"n": str(i)} for i in range(10)]}
            self.assertIn("commons.json", B.pruefen(d, None, cache))
            (cache / "commons.json").write_text("{}", encoding="utf-8")
            self.assertIsNone(B.pruefen(d, None, cache))
            mit_bild = lambda n, b: {"objekte": [{"n": str(i), **({"b": {}} if i < b else {})} for i in range(n)]}
            self.assertIsNone(B.pruefen(mit_bild(10, 8), mit_bild(10, 10), cache))
            self.assertIn("Objekte", B.pruefen(mit_bild(7, 7), mit_bild(10, 7), cache))
            self.assertIn("Bilder", B.pruefen(mit_bild(10, 7), mit_bild(10, 10), cache))

    def test_main_baut_nicht_bei_ausfall(self):
        with tempfile.TemporaryDirectory() as tmp:
            hier = Path(tmp)
            (hier / ".cache").mkdir()
            (hier / ".cache" / "osm.json").write_text("[]", encoding="utf-8")
            (hier / ".cache" / "wikidata.json").write_text('[{"qid": "Q1", "bild": "A.jpg"}]', encoding="utf-8")
            with mock.patch.object(B, "HIER", hier), mock.patch.object(B, "schreibe") as w, \
                    mock.patch.object(B, "lade_flaechen", return_value=[]):
                B.main()
            w.assert_not_called()

    def test_gemeinde_per_punkt(self):
        flaechen = B.lade_flaechen(B.ROOT / "assets" / "gemeinden.geojson")
        self.assertEqual(B.gemeinde_fuer(51.789, 11.141, flaechen), "Quedlinburg")
        self.assertIsNone(B.gemeinde_fuer(52.5, 13.4, flaechen))  # Berlin

    def test_gemeinde_loch_zaehlt_nicht(self):
        aussen = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
        loch = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
        flaechen = [("Ring", [[aussen, loch]]), ("Kern", [[loch]])]
        self.assertEqual(B.gemeinde_fuer(2, 2, flaechen), "Ring")  # lat=2, lon=2
        self.assertEqual(B.gemeinde_fuer(5, 5, flaechen), "Kern")

    def test_eintrag_nur_erlaubte_felder(self):
        v = {"name": "Gutshaus", "g": "gut", "lat": 51.81234567, "lon": 10.9, "o": "n1", "q": "Q1",
             "wp": "https://de.wikipedia.org/wiki/X", "jahr": "1120", "bild": "a.jpg"}
        commons = {"a.jpg": {"thumb": "t", "urheber": "U", "lizenz": "CC BY 4.0", "lizenz_url": "https://lu",
                             "seite": "https://s"}}
        commons["a.jpg"]["thumb"] = "https://x/a.jpg/330px-a.jpg?utm_source=y"
        with tempfile.TemporaryDirectory() as tmp:
            bilder = Path(tmp)
            name = B.bild_datei("a.jpg", commons["a.jpg"]["thumb"])
            (bilder / name).write_bytes(b"x")
            r = B.eintrag(v, "Berßel", 3, commons, bilder)
            ohne_datei = B.eintrag(v, "Berßel", 3, commons, bilder / "leer")
        self.assertEqual(r, {"n": "Gutshaus (Berßel)", "g": "gut", "y": 51.812346, "x": 10.9, "k": 3,
                             "o": "n1", "q": "Q1", "wp": "https://de.wikipedia.org/wiki/X", "j": "1120",
                             "b": {"t": f"/burgen/bilder/{name}", "u": "U", "l": "CC BY 4.0", "lu": "https://lu",
                                   "s": "https://s"}})
        self.assertNotIn("b", ohne_datei)  # nur vorhandene Dateien
        ohne = B.eintrag({"name": "Burg X", "g": "burg", "lat": 51.8, "lon": 10.8}, "Ort", 0, {}, Path("x"))
        self.assertEqual(set(ohne), {"n", "g", "y", "x", "k"})

    def test_bild_datei_stabil(self):
        a = B.bild_datei("Schloss Ilsenburg Außenansicht.JPG",
                         "https://t/thumb/a/ab/X.JPG/330px-X.JPG?utm_source=c")
        self.assertEqual(a, B.bild_datei("Schloss Ilsenburg Außenansicht.JPG", "https://anders/330px-X.JPG"))
        self.assertRegex(a, r"^[0-9a-f]{16}\.jpg$")
        self.assertTrue(B.bild_datei("Plan.tif", "https://t/lossy-page1-330px-Plan.tif.jpg").endswith(".jpg"))
        self.assertTrue(B.bild_datei("Wappen.svg", "https://t/330px-Wappen.svg.png").endswith(".png"))
        self.assertNotEqual(a, B.bild_datei("Anders.JPG", "https://t/330px-X.JPG"))

    def test_ort_aus_osm_tags(self):
        self.assertEqual(B.ort({"addr:suburb": "S", "addr:hamlet": "H"}, "Gemeinde"), "S")
        self.assertEqual(B.ort({"addr:village": "V", "addr:suburb": "S"}, "Gemeinde"), "V")
        self.assertEqual(B.ort({}, "Gemeinde"), "Gemeinde")
        self.assertEqual(B.ort({}, "Blankenburg (Harz)"), "Blankenburg")

    def test_ruine_vor_burg_auch_aus_osm(self):
        # Lauenburg: OSM historic=ruins, Wikidata nur Klasse Burg
        self.assertEqual(B.gruppe("Lauenburg", "ruine", "burg"), "ruine")
        self.assertEqual(B.gruppe("X", "ruine", "schloss"), "schloss")

    def test_osm_ruinen_ohne_burgbezug_entfallen(self):
        ok = B.osm_behalten
        self.assertTrue(ok({"tags": {"historic": "ruins", "name": "Lauenburg"}}))
        self.assertTrue(ok({"tags": {"historic": "ruins", "name": "Burgruine Susenburg", "ruins": "yes"}}))
        self.assertTrue(ok({"tags": {"historic": "ruins", "name": "Ehemalige Isenburg", "ruins": "castle"}}))
        self.assertFalse(ok({"tags": {"historic": "ruins", "name": "(Ehemaliger) Ostbahnhof", "ruins": "yes",
                                      "building": "train_station"}}))
        self.assertFalse(ok({"tags": {"historic": "ruins", "name": "Paulskopfwarte", "ruins": "yes",
                                      "building": "yes"}}))
        self.assertFalse(ok({"tags": {"historic": "ruins", "name": "Höhlenwohnung auf der Altenburg",
                                      "building": "yes"}}))
        self.assertFalse(ok({"tags": {"historic": "ruins", "name": "Vorburg", "ruins": "tower"}}))
        self.assertTrue(ok({"tags": {"historic": "castle", "name": "Burg A"}}))
        self.assertFalse(ok({"tags": {"historic": "castle", "castle_type": "defensive", "man_made": "tower",
                                      "name": "Seweckenwarte"}}))
        self.assertFalse(ok({"tags": {"historic": "castle", "name": "Bicklingswarte"}}))


if __name__ == "__main__":
    unittest.main()
