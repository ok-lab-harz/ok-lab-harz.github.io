"""Tests für den Abruf (ohne Netz)."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch  # noqa: E402


class OverpassTest(unittest.TestCase):
    def test_overpass_html_fehler_wird_wiederholt(self):
        antworten = [b"<html>504</html>", b'{"elements":[]}']
        with mock.patch.object(fetch, "http", side_effect=antworten), mock.patch("time.sleep"):
            self.assertEqual(fetch.overpass("x"), {"elements": []})

    def test_overpass_gibt_nach_versuchen_auf(self):
        with mock.patch.object(fetch, "http", return_value=b"<html>"), mock.patch("time.sleep"):
            with self.assertRaises(RuntimeError):
                fetch.overpass("x", versuche=2)

    def test_runtime_error_remark_ist_fehler(self):
        schlecht = b'{"elements":[],"remark":"runtime error: Query timed out"}'
        gut = b'{"elements":[1]}'
        with mock.patch.object(fetch, "http", side_effect=[schlecht, gut]), mock.patch("time.sleep"):
            self.assertEqual(fetch.overpass("x"), {"elements": [1]})

    def test_veralteter_server_ist_fehler(self):
        jetzt = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        alt = b'{"osm3s":{"timestamp_osm_base":"2026-08-01T00:00:00Z"},"elements":[1]}'
        frisch = b'{"osm3s":{"timestamp_osm_base":"2026-12-21T11:58:00Z"},"elements":[2]}'
        with mock.patch.object(fetch, "http", side_effect=[alt, frisch]), mock.patch("time.sleep"), \
                mock.patch.object(fetch, "_jetzt", return_value=jetzt):
            self.assertEqual(fetch.overpass("x")["elements"], [2])

    def test_datenstand_innerhalb_der_grenze_gilt(self):
        jetzt = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        antwort = {"osm3s": {"timestamp_osm_base": "2026-12-19T13:00:00Z"}, "elements": []}
        with mock.patch.object(fetch, "_jetzt", return_value=jetzt):
            self.assertIs(fetch._overpass_pruefen(antwort), antwort)


class OsmFilterTest(unittest.TestCase):
    def el(self, i, tags, typ="node"):
        return {"type": typ, "id": i, "lat": 51.0, "lon": 11.0, "tags": tags}

    def test_filter(self):
        roh = {"elements": [
            self.el(1, {"historic": "castle", "name": "A"}),
            self.el(2, {"historic": "ruins", "ruins": "castle"}),
            self.el(3, {"historic": "ruins", "ruins": "house"}),
            self.el(4, {"historic": "ruins", "name": "Alte Burgruine"}),
            self.el(5, {"historic": "ruins", "name": "Mühle"}),
            {"type": "way", "id": 6, "center": {"lat": 51.5, "lon": 10.5}, "tags": {"castle_type": "manor"}},
        ]}
        res = fetch.osm_zeilen(roh)
        self.assertEqual([r["o"] for r in res], ["n1", "n2", "n4", "w6"])
        self.assertEqual(res[3]["lat"], 51.5)


class WikidataTest(unittest.TestCase):
    def test_zeilen_werden_je_item_gebuendelt(self):
        b = lambda v: {"value": v}
        roh = {"results": {"bindings": [
            {"item": b("http://www.wikidata.org/entity/Q1"), "itemLabel": b("Burg X"),
             "typ": b("http://www.wikidata.org/entity/Q23413"), "coord": b("Point(11.5 51.7)"),
             "bild": b("http://commons.wikimedia.org/wiki/Special:FilePath/Burg%20X.jpg"),
             "jahr": b("1100-01-01T00:00:00Z"), "genau": b("7"), "artikel": b("https://de.wikipedia.org/wiki/Burg_X")},
            {"item": b("http://www.wikidata.org/entity/Q1"), "itemLabel": b("Burg X"),
             "jahr": b("1150-01-01T00:00:00Z"), "genau": b("9")},
            {"item": b("http://www.wikidata.org/entity/Q1"), "itemLabel": b("Burg X"),
             "typ": b("http://www.wikidata.org/entity/Q17715832")},
        ]}}
        res = fetch.wd_zeilen(roh)
        self.assertEqual(len(res), 1)
        r = res[0]
        self.assertEqual(r["qid"], "Q1")
        self.assertEqual(sorted(r["klassen"]), ["Q17715832", "Q23413"])
        self.assertEqual((r["lat"], r["lon"]), (51.7, 11.5))
        self.assertEqual(r["bild"], "Burg X.jpg")
        self.assertEqual((r["jahr"], r["jahr_genau"]), ("1150", 9))  # genauerer Wert gewinnt
        self.assertIn("timePrecision", fetch.sparql_abfrage())
        self.assertTrue(r["wikipedia"].startswith("https://de.wikipedia.org"))

    def test_bild_unabhaengig_von_der_reihenfolge(self):
        b = lambda v: {"value": v}
        z = lambda d: {"item": b("http://www.wikidata.org/entity/Q1"), "itemLabel": b("X"),
                       "bild": b("http://commons.wikimedia.org/wiki/Special:FilePath/" + d)}
        for reihe in (["B.jpg", "A.jpg"], ["A.jpg", "B.jpg"]):
            roh = {"results": {"bindings": [z(d) for d in reihe]}}
            self.assertEqual(fetch.wd_zeilen(roh)[0]["bild"], "A.jpg")


    def test_koordinate_und_jahr_unabhaengig_von_der_reihenfolge(self):
        import itertools
        b = lambda v: {"value": v}
        q = b("http://www.wikidata.org/entity/Q1")
        zeilen = [{"item": q, "coord": b("Point(11.6 51.7)"), "jahr": b("1200-01-01T00:00:00Z"), "genau": b("9")},
                  {"item": q, "coord": b("Point(11.5 51.7)"), "jahr": b("1150-01-01T00:00:00Z"), "genau": b("9")},
                  {"item": q, "coord": b("Point(11.4 51.8)"), "jahr": b("1100-01-01T00:00:00Z"), "genau": b("7")}]
        for reihe in itertools.permutations(zeilen):
            r = fetch.wd_zeilen({"results": {"bindings": list(reihe)}})[0]
            self.assertEqual((r["lat"], r["lon"]), (51.7, 11.5))
            self.assertEqual((r["jahr"], r["jahr_genau"]), ("1150", 9))


class MainTest(unittest.TestCase):
    def lauf(self, osm_fehler=False, wd_fehler=False, voll=True, bild_fehler=0):
        import tempfile
        wd = [{"qid": "Q1", "bild": "A.jpg"}]
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(fetch, "CACHE", Path(d)), mock.patch("time.sleep"), \
                mock.patch.object(fetch, "overpass", side_effect=RuntimeError("x") if osm_fehler else None,
                                  return_value={"elements": []}), \
                mock.patch.object(fetch, "osm_zeilen", return_value=[{"o": "n1"}]), \
                mock.patch.object(fetch, "wikidata", side_effect=RuntimeError("x") if wd_fehler else None,
                                  return_value={}), \
                mock.patch.object(fetch, "wd_zeilen", return_value=wd), \
                mock.patch.object(fetch, "commons", return_value=({"A.jpg": {"thumb": "t"}}, voll)), \
                mock.patch.object(fetch, "bilder_laden", return_value=(0, bild_fehler)):
            return fetch.main()

    def test_exit_code(self):
        self.assertEqual(self.lauf(), 0)
        self.assertEqual(self.lauf(osm_fehler=True), 1)
        self.assertEqual(self.lauf(wd_fehler=True), 1)
        self.assertEqual(self.lauf(voll=False), 1)
        self.assertEqual(self.lauf(bild_fehler=2), 1)


class CommonsTest(unittest.TestCase):
    def test_metadaten(self):
        roh = {"query": {"pages": {"1": {"title": "File:A b.jpg", "imageinfo": [{
            "thumburl": "t", "descriptionurl": "s",
            "extmetadata": {"Artist": {"value": '<a href="x">Max</a>'},
                            "LicenseShortName": {"value": "CC BY 4.0"},
                            "LicenseUrl": {"value": "http://l"}}}]}}}}
        res = fetch.commons_meta(roh)
        self.assertEqual(res["A b.jpg"], {"thumb": "t", "urheber": "Max", "lizenz": "CC BY 4.0",
                                          "lizenz_url": "http://l", "seite": "s"})

    def test_normalisierte_und_weitergeleitete_namen(self):
        info = [{"thumburl": "t", "descriptionurl": "s", "extmetadata": {}}]
        roh = {"query": {"normalized": [{"from": "File:A_b.jpg", "to": "File:A b.jpg"}],
                         "redirects": [{"from": "File:A b.jpg", "to": "File:Neu.jpg"}],
                         "pages": {"1": {"title": "File:Neu.jpg", "imageinfo": info}}}}
        self.assertIn("A_b.jpg", fetch.commons_meta(roh))

    def test_teilfehler_wird_gemeldet_und_alt_bleibt(self):
        gut = (b'{"query":{"pages":{"1":{"title":"File:X.jpg","imageinfo":[{"thumburl":"t",'
               b'"descriptionurl":"s","extmetadata":{}}]}}}}')
        antworten = [gut] + [b"<html>"] * 3
        dateien = [f"d{i}.jpg" for i in range(60)]  # zwei Blöcke
        with mock.patch.object(fetch, "http", side_effect=antworten), mock.patch("time.sleep"):
            neu, voll = fetch.commons(dateien)
        self.assertFalse(voll)
        alt = {"Y.jpg": {"urheber": "a"}, "X.jpg": {"urheber": "alt"}}
        ges = fetch.commons_zusammenfuehren(alt, neu)
        self.assertEqual(ges["Y.jpg"], {"urheber": "a"})
        self.assertEqual(ges["X.jpg"]["thumb"], "t")


class SchreibeTest(unittest.TestCase):
    def test_atomar(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(fetch, "CACHE", Path(d)):
                fetch.schreibe("a.json", {"k": 1})
                self.assertEqual(sorted(x.name for x in Path(d).iterdir()), ["a.json"])



class BilderTest(unittest.TestCase):
    META = {"a.jpg": {"thumb": "https://t/330px-a.jpg", "urheber": "U", "lizenz": "CC0"},
            "b.jpg": {"thumb": "https://t/330px-b.jpg", "urheber": "U", "lizenz": "CC0"},
            "ohne.jpg": {"thumb": "https://t/330px-ohne.jpg", "urheber": "", "lizenz": "CC0"}}

    def test_laedt_fehlende_ueberspringt_vorhandene_und_ohne_lizenz(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ordner = Path(d)
            (ordner / fetch.bild_datei("a.jpg", self.META["a.jpg"]["thumb"])).write_bytes(b"alt")
            with mock.patch.object(fetch, "http", return_value=b"\xff\xd8neu") as h, \
                    mock.patch.object(fetch.time, "sleep") as schlaf:
                neu, fehler = fetch.bilder_laden(self.META, ordner)
            self.assertEqual((neu, fehler), (1, 0))
            h.assert_called_once()
            self.assertEqual(h.call_args[0][0], "https://t/330px-b.jpg")
            schlaf.assert_called_with(2)
            b = ordner / fetch.bild_datei("b.jpg", self.META["b.jpg"]["thumb"])
            self.assertEqual(b.read_bytes(), b"\xff\xd8neu")
            self.assertEqual(len(list(ordner.iterdir())), 2)

    def test_html_antwort_wird_nicht_gespeichert(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(fetch, "http", return_value=b"<html>Fehler"), \
                    mock.patch.object(fetch.time, "sleep"):
                neu, fehler = fetch.bilder_laden({"b.jpg": self.META["b.jpg"]}, Path(d))
            self.assertEqual((neu, fehler), (0, 1))
            self.assertEqual(list(Path(d).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
