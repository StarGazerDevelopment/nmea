import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from nmea import NmeaError, parse_sentence, parse_stream
from nmea.nmea import main


GGA = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
RMC = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A"


class TestParse(unittest.TestCase):
    def test_gga(self):
        r = parse_sentence(GGA, validate=True)
        self.assertAlmostEqual(r["latitude"], 48.1173, places=4)
        self.assertAlmostEqual(r["longitude"], 11.5166667, places=4)
        self.assertEqual(r["fix_quality"], 1)
        self.assertEqual(r["satellites"], 8)
        self.assertAlmostEqual(r["hdop"], 0.9)
        self.assertAlmostEqual(r["altitude_m"], 545.4)
        self.assertTrue(r["checksum_ok"])

    def test_rmc(self):
        r = parse_sentence(RMC, validate=True)
        self.assertAlmostEqual(r["latitude"], 48.1173, places=4)
        self.assertAlmostEqual(r["longitude"], 11.5166667, places=4)
        self.assertEqual(r["status"], "A")
        self.assertAlmostEqual(r["speed_knots"], 22.4)
        self.assertAlmostEqual(r["course"], 84.4)
        self.assertEqual(r["date"], "230394")

    def test_gll_vtg_gsa_gsv_zda(self):
        gll = parse_sentence("$GPGLL,4916.45,N,12311.12,W,225444,A*31", validate=False)
        self.assertAlmostEqual(gll["latitude"], 49.2741667, places=4)
        self.assertEqual(gll["status"], "A")
        vtg = parse_sentence("$GPVTG,054.7,T,034.4,M,005.5,N,010.2,K*48")
        self.assertAlmostEqual(vtg["course_true"], 54.7)
        self.assertAlmostEqual(vtg["speed_kmh"], 10.2)
        gsa = parse_sentence("$GPGSA,A,3,04,05,,09,12,,,24,,,,,2.5,1.3,2.1*39")
        self.assertEqual(gsa["fix_type"], 3)
        self.assertIn(4, gsa["satellites"])
        self.assertAlmostEqual(gsa["hdop"], 1.3)
        gsv = parse_sentence("$GPGSV,2,1,08,01,40,083,46,02,17,305,41,12,07,344,39,14,22,228,45*75")
        self.assertEqual(gsv["total_satellites"], 8)
        self.assertEqual(len(gsv["satellites"]), 4)
        self.assertEqual(gsv["satellites"][0]["id"], 1)
        zda = parse_sentence("$GPZDA,201530.00,04,07,2002,00,00*60")
        self.assertEqual(zda["year"], 2002)
        self.assertEqual(zda["month"], 7)

    def test_unknown_type(self):
        r = parse_sentence("$GPFOO,1,2,3*00", validate=False)
        self.assertEqual(r["type"], "FOO")
        self.assertEqual(r["fields"], ["1", "2", "3"])

    def test_checksum_validation(self):
        bad = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*00"
        with self.assertRaises(NmeaError):
            parse_sentence(bad, validate=True)
        r = parse_sentence(bad, validate=False)
        self.assertFalse(r["checksum_ok"])

    def test_no_checksum(self):
        r = parse_sentence("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")
        self.assertTrue(r["checksum_ok"])

    def test_errors(self):
        with self.assertRaises(NmeaError):
            parse_sentence("")
        with self.assertRaises(NmeaError):
            parse_sentence("$GPGGA,123519,bad,N,01131.000,E")
        with self.assertRaises(NmeaError):
            parse_sentence("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*ZZ")

    def test_parse_stream(self):
        text = GGA + "\n" + RMC + "\n"
        res = parse_stream(text)
        self.assertEqual(len(res), 2)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        import sys
        old = None
        if stdin is not None:
            old = sys.stdin
            from io import StringIO
            sys.stdin = StringIO(stdin)
        try:
            with redirect_stdout(out), redirect_stderr(err):
                rc = main(argv)
        finally:
            if old is not None:
                sys.stdin = old
        return rc, out.getvalue(), err.getvalue()

    def test_parse(self):
        rc, out, _ = self.run_cli(["parse", GGA, "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertAlmostEqual(data["latitude"], 48.1173, places=4)
        rc, out, _ = self.run_cli(["parse", GGA])
        self.assertEqual(rc, 0)
        self.assertIn("48.1", out)

    def test_parse_file_stdin(self):
        path = os.path.join(self.dir, "n.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(GGA + "\n" + RMC + "\n")
        rc, out, _ = self.run_cli(["parse-file", path, "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(json.loads(out)), 2)
        rc, out, _ = self.run_cli(["parse-stdin", "--json"], stdin=GGA + "\n")
        self.assertEqual(rc, 0)
        self.assertEqual(len(json.loads(out)), 1)

    def test_errors(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.run_cli(["parse", ""])[0], 2)
            self.assertEqual(self.run_cli(["parse-file", os.path.join(self.dir, "missing.txt")])[0], 2)


if __name__ == "__main__":
    unittest.main()
