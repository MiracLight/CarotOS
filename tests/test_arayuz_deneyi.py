"""Arayuz deneyinin analiz kodu, elle ya da bagimsiz yolla bulunan degerlerle karsilastirilir."""
import csv
import json
import os
import sys
import tempfile
import unittest

try:
    import numpy as np
    from scipy import stats
except ImportError:
    np = None
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "arastirma", "arayuz_deneyi"))


@unittest.skipIf(np is None, "numpy ve scipy yok")
class AnalizTesti(unittest.TestCase):
    def setUp(self):
        import analiz
        self.a = analiz
        analiz.YINELEME = 300

    def test_hedges_g_elle(self):
        # ortalamalar 3 ve 5, ortak ss = sqrt(2.5); duzeltme 1 - 3/31
        self.assertAlmostEqual(self.a.hedges_g([1, 2, 3, 4, 5], [3, 4, 5, 6, 7]), -2 / 2.5 ** .5 * (1 - 3 / 31), 10)

    def test_cliff_delta_ile_U_tutarli(self):
        x, y = [1, 2, 2, 5], [2, 3, 6, 7, 8]
        U = stats.mannwhitneyu(x, y).statistic
        self.assertAlmostEqual(self.a.cliff_delta(x, y), 2 * U / 20 - 1, 10)
        self.assertEqual(self.a.cliff_delta([1, 1], [2, 2]), -1)

    def test_ancova_t_testiyle_ayni(self):
        # On test herkeste ayni dagilimli ve son testle iliskisizse F, artiklar uzerinden kurulan t'nin karesidir
        r = np.random.default_rng(3)
        on, g = r.integers(0, 10, 40).astype(float), np.array([True] * 20 + [False] * 20)
        son = .6 * on + 1.5 * g + r.normal(0, 1, 40)
        s = self.a.ancova(on, son, g)
        X = np.column_stack([np.ones(40), on, g.astype(float)])
        b = np.linalg.inv(X.T @ X) @ X.T @ son
        e = son - X @ b
        t = b[2] / np.sqrt(e @ e / 37 * np.linalg.inv(X.T @ X)[2, 2])
        self.assertAlmostEqual(s["F"], t ** 2, 8)
        self.assertAlmostEqual(s["p"], 2 * stats.t.sf(abs(t), 37), 10)
        self.assertAlmostEqual(s["duz_ort"][0] - s["duz_ort"][1], b[2], 10)

    def test_kr20_alfa_ile_ayni(self):
        M = np.random.default_rng(5).integers(0, 2, (40, 10))
        k = 10
        alfa = k / (k - 1) * (1 - M.var(0).sum() / M.sum(1).var())
        self.assertAlmostEqual(self.a.kr20(M), alfa, 10)

    def _veri(self, d, bozuk=None):
        r = np.random.default_rng(9)
        s = []
        for i in range(40):
            p = i % 2 == 0
            t = {"kod": str(100 + i), "grup": "Panel" if p else "Terminal", "test_sirasi": "A→B" if i % 4 < 2 else "B→A", "sinif": "9" if i < 20 else "10",
                 "deneyim": "hic", "on": str(r.integers(1, 8)), "son": str(r.integers(3, 11)), "caba_test": "5", "yardim": "0"}
            for k in range(1, 5):
                t["caba%d" % k] = str(int(np.clip(r.normal(4 if p else 6, 1), 1, 9)))
                t["sure%d" % k], t["basari%d" % k] = str(r.integers(60, 470)), "1"
            s.append(t)
        if bozuk:
            bozuk(s)
        y = os.path.join(d, "veri.csv")
        with open(y, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, s[0].keys(), delimiter=";")
            w.writeheader(), w.writerows(s)
        return y

    def test_uctan_uca_ve_sekil(self):
        with tempfile.TemporaryDirectory() as d:
            S = self.a.coz(self._veri(d))
            self.assertEqual(S["n"], [20, 20])
            self.assertLess(S["caba"]["g"], 0)
            self.assertLess(S["caba"]["p"], .05)
            self.assertAlmostEqual(S["E"]["ort"][0], -S["E"]["ort"][1], 10)   # z puanlari: esit gruplarda toplam sifir

    def test_eksik_veri_kurali(self):
        def boz(s):
            s[0]["caba1"] = ""                       # tek eksik: kalan ucun ortalamasi
            s[2]["caba1"] = s[2]["caba2"] = ""       # iki eksik: ana analizden cikar
        with tempfile.TemporaryDirectory() as d:
            S = self.a.coz(self._veri(d, boz))
            self.assertEqual(S["cikan"], ["102"])
            self.assertEqual(S["caba"]["n"], [19, 20])

    def test_hatali_giris_reddedilir(self):
        for alan, deger in (("caba1", "10"), ("on", "11"), ("grup", "panel")):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(AssertionError):
                    self.a.coz(self._veri(d, lambda s: s[3].__setitem__(alan, deger)))

    def test_basarisiz_gorev_sinirda(self):
        def boz(s):
            for x in s:
                x["basari1"], x["sure1"] = "0", ""
        with tempfile.TemporaryDirectory() as d:
            S = self.a.coz(self._veri(d, boz))
            self.assertAlmostEqual(S["basari"]["oran"][0], .75)
            self.assertLess(S["sure"]["ortanca_basarili"][0], S["sure"]["ortanca"][0] + 1)

    def test_poligon_kaydi(self):
        o = []
        for a, son in (("nmap", "alistirma"), ("nmap", 100), ("john", None), ("nmap", 90), ("john", 700)):
            o.append({"arac": a, "durum": "basladi", "sure_sn": 0})
            o.append({"arac": a, "durum": "yanlis_denedi", "sure_sn": 5})
            if isinstance(son, int):
                o.append({"arac": a, "durum": "tamamlandi", "sure_sn": son})
        with tempfile.TemporaryDirectory() as d:
            y = os.path.join(d, "100.json")
            with open(y, "w") as f:
                json.dump(o, f)
            k = self.a.kayit_oku(y)[-4:]
        self.assertEqual([(x["basari"], x["sure"], x["yanlis"]) for x in k], [(1, 100, 1), (0, 480, 1), (1, 90, 1), (0, 480, 1)])


if __name__ == "__main__":
    unittest.main()
