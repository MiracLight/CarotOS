#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Masaustu widget'lari: yerlesim, ayar dosyasi, veri toplayicilar (sahte /proc ve /sys), cizim ve baslatici.

GTK penceresi acmaz. Cizim testleri cairo + Pango ister (yoksa atlanir).
Kullanim (depo kokunden):  python3 tests/test_widget.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROOT = os.path.join(KOK, "config", "includes.chroot")
WIDGET = os.path.join(CHROOT, "opt", "carotos", "widget")
sys.path.insert(0, WIDGET)
sys.path.insert(1, os.path.join(CHROOT, "opt", "carotos", "ortak"))

import widget_duzen as duzen  # noqa: E402
import widget_veri as veri  # noqa: E402

try:
    import cairo
    import widget_turleri as wt
    CIZIM = True
except (ImportError, ValueError):
    CIZIM = False


def oku(*p):
    with open(os.path.join(KOK, *p), encoding="utf-8") as f:
        return f.read()


class Agac:
    """Gecici sahte kok: Toplayici(kok=...) bunu /proc, /sys ve /etc olarak okur."""

    def __init__(self, test):
        self.kok = tempfile.mkdtemp(prefix="widget-kok-")
        test.addCleanup(shutil.rmtree, self.kok, True)

    def yaz(self, yol, icerik):
        tam = os.path.join(self.kok, yol.lstrip("/"))
        os.makedirs(os.path.dirname(tam), exist_ok=True)
        with open(tam, "w", encoding="utf-8", newline="\n") as f:
            f.write(icerik)


# ---------------------------------------------------------------------------
class IzgaraTesti(unittest.TestCase):
    def test_dikdortgenler_calisma_alani_icinde(self):
        for w, h in ((800, 600), (1366, 768), (1920, 1040), (3840, 2100)):
            iz = duzen.Izgara(0, 30, w, h)
            x, y, gw, gh = iz.dikdortgen(iz.sutun - 1, iz.satir - 1, 1, 1)
            self.assertLessEqual(x + gw, w)
            self.assertLessEqual(y + gh, 30 + h)

    def test_bos_yer_sag_ustten_baslar(self):
        iz = duzen.Izgara(0, 0, 1366, 768)
        self.assertEqual(iz.bos_yer(3, 2, []), (iz.sutun - 3, 0, 3, 2))
        self.assertEqual(iz.bos_yer(3, 2, [(iz.sutun - 3, 0, 3, 2)]), (iz.sutun - 3, 2, 3, 2))

    def test_yerlesim_cakismayi_cozer_secimi_degistirmez(self):
        iz = duzen.Izgara(0, 0, 1366, 768)
        istenen = [([0, 0, 3, 2], (3, 2)), ([1, 0, 3, 2], (3, 2))]
        sonuc = iz.yerlesim(istenen)
        self.assertEqual(sonuc[0], (0, 0, 3, 2))
        self.assertFalse(duzen.kesisir(sonuc[0], sonuc[1]))
        self.assertEqual(istenen[1][0], [1, 0, 3, 2])            # secim aynen kalir

    def test_kucuk_ekran_sonra_eski_yerine(self):
        secim = [([9, 4, 3, 2], (3, 2))]
        kucuk = duzen.Izgara(0, 0, 800, 600).yerlesim(secim)[0]
        self.assertLess(kucuk[0], 9)
        self.assertEqual(duzen.Izgara(0, 0, 1366, 768).yerlesim(secim)[0], (9, 4, 3, 2))

    def test_alt_dock_altinda_kart_kalmaz_ve_yer_degistirmez(self):
        ekran, alan, plank = (0, 0, 958, 994), (0, 33, 958, 961), (0, 866, 958, 128)
        self.assertEqual(duzen.dock_payi(ekran, alan, [(0, 0, 958, 33), plank]), duzen.DOCK_PAYI)
        self.assertEqual(duzen.dock_payi(ekran, alan, [(0, 0, 958, 33)]), 0)            # yalniz ust panel
        self.assertEqual(duzen.dock_payi(ekran, (0, 33, 958, 913), [plank]), 0)         # yer zaten ayrilmis
        self.assertEqual(duzen.dock_payi(ekran, alan, [(16, 872, 340, 106)]), 0)        # kendi kartimiz
        once, sonra = duzen.Izgara(*alan), duzen.Izgara(*alan, alt_pay=duzen.DOCK_PAYI)
        self.assertEqual((once.sutun, once.satir), (sonra.sutun, sonra.satir))
        _x, y, _w, h = sonra.dikdortgen(0, sonra.satir - 1, 1, 1)
        self.assertLessEqual(y + h, 33 + 961 - duzen.DOCK_PAYI)


SEMA = {"saat": {"alanlar": [("saniye", "acik", {}, None, False), ("saydamlik", "kaydir", {}, (0.4, 1.0), 0.8),
                             ("vurgu", "secim", {}, [("turuncu", ""), ("mavi", "")], "turuncu"),
                             ("arayuz", "arayuz", {}, None, "otomatik"),
                             ("aralik", "secim", {}, [(1, ""), (5, "")], 5)],
                 "min_hucre": (2, 1), "hucre": (3, 1)}}


class AyarDosyasiTesti(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.yol = os.path.join(self.d, "carotos", "widgetlar.json")

    def yaz_ham(self, metin):
        os.makedirs(os.path.dirname(self.yol), exist_ok=True)
        with open(self.yol, "w", encoding="utf-8") as f:
            f.write(metin)

    def test_yoksa_bos(self):
        self.assertEqual(duzen.oku(SEMA, self.yol), ([], [], None))

    def test_bozuk_dosya_saklanir(self):
        for bozuk in ("{yarim", "[1,2]", '{"widgetlar": 5}'):
            self.yaz_ham(bozuk)
            kayitlar, aglar, yedek = duzen.oku(SEMA, self.yol)
            self.assertEqual((kayitlar, aglar), ([], []))
            with open(yedek, encoding="utf-8") as f:
                self.assertEqual(f.read(), bozuk)
            self.assertFalse(os.path.exists(self.yol))
            os.remove(yedek)

    def test_bilinmeyen_tur_aynen_korunur(self):
        yeni = {"tur": "gelecek", "veri": [1, 2], "hucre": "x"}
        self.yaz_ham(json.dumps({"widgetlar": [yeni]}))
        kayitlar, _a, _y = duzen.oku(SEMA, self.yol)
        duzen.yaz(kayitlar, [], self.yol)
        with open(self.yol, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["widgetlar"], [yeni])

    def test_kotu_degerler_temizlenir(self):
        kotu = {"tur": "saat", "id": "../../x", "hucre": [0, -1, 10 ** 9, True], "sabit": "evet",
                "ayar": {"saniye": 1, "saydamlik": 99, "vurgu": "<b>", "arayuz": "eth0; rm -rf /", "aralik": "1",
                         "fazla": 1}}
        self.yaz_ham(json.dumps({"widgetlar": [kotu, 7, None, {"tur": 3}], "onayli_aglar": ["192.168.1.0/24", "x", 5]}))
        kayitlar, aglar, _y = duzen.oku(SEMA, self.yol)
        self.assertEqual(len(kayitlar), 1)
        k = kayitlar[0]
        self.assertEqual(k["id"], "w1")
        self.assertEqual(k["hucre"], [0, 0, 3, 1])
        self.assertIs(k["sabit"], True)
        self.assertEqual(k["ayar"], {"saniye": False, "saydamlik": 0.8, "vurgu": "turuncu", "arayuz": "otomatik",
                                     "aralik": 5})
        self.assertEqual(aglar, ["192.168.1.0/24"])

    def test_ayni_kimlik_tekillesir_ve_yazma_atomik(self):
        self.yaz_ham(json.dumps({"widgetlar": [{"tur": "saat", "id": "w1"}, {"tur": "saat", "id": "w1"}]}))
        kayitlar, _a, _y = duzen.oku(SEMA, self.yol)
        self.assertEqual(sorted(k["id"] for k in kayitlar), ["w1", "w2"])
        duzen.yaz(kayitlar, ["10.0.0.0/24"], self.yol)
        self.assertEqual(os.listdir(os.path.dirname(self.yol)), ["widgetlar.json"])


# ---------------------------------------------------------------------------
class ToplayiciTesti(unittest.TestCase):
    def test_cpu_farki_ve_bellek(self):
        a = Agac(self)
        a.yaz("proc/stat", "cpu 100 0 100 800 0 0 0 0\ncpu0 100 0 100 800 0 0 0 0\n")
        a.yaz("proc/meminfo", "MemTotal: 4000 kB\nMemAvailable: 3000 kB\nMemFree: 1000 kB\nSwapTotal: 100 kB\n"
                              "SwapFree: 60 kB\n")
        t = veri.Toplayici(kok=a.kok)
        t.cpu()
        a.yaz("proc/stat", "cpu 200 0 200 900 0 0 0 0\ncpu0 200 0 200 900 0 0 0 0\n")
        c = t.cpu()
        self.assertAlmostEqual(c["toplam"], 2 / 3.0, places=3)
        self.assertEqual(len(c["cekirdekler"]), 1)
        b = t.bellek()
        self.assertEqual((b["kullanilan"], b["swap_kul"]), (1000 * 1024, 40 * 1024))

    def test_dinleyen_portlar_yerel_ve_aga_acik(self):
        a = Agac(self)
        baslik = "  sl  local_address rem_address   st\n"

        def satir(adr, port, durum="0A", uzak="00000000:0000"):
            return "   0: %s:%04X %s %s 00000000:00000000\n" % (adr, port, uzak, durum)
        a.yaz("proc/net/tcp", baslik + satir("00000000", 22) + satir("0100007F", 631) + satir("0501A8C0", 8080)
              + satir("00000000", 50000, "01"))
        a.yaz("proc/net/tcp6", baslik + satir("0" * 24 + "01000000", 25, uzak="0" * 32 + ":0000")
              + satir("0000000000000000FFFF00000100007F", 26, uzak="0" * 32 + ":0000"))
        a.yaz("proc/net/udp", baslik + satir("00000000", 5353, "07") + satir("6C01A8C0", 68, "07"))
        b = veri.Toplayici(kok=a.kok).baglantilar()
        acik = {(d["proto"], d["port"]): d["herkese"] and not d["beklenen"] for d in b["dinleyen"]}
        self.assertEqual(acik, {("tcp", 22): True, ("tcp", 631): False, ("tcp", 8080): True, ("tcp", 25): False,
                                ("tcp", 26): False, ("udp", 68): False, ("udp", 5353): False})
        self.assertEqual(b["kurulu"], 1)

    def test_sicaklik_hwmon_ve_bolge(self):
        a = Agac(self)
        a.yaz("sys/class/hwmon/hwmon0/name", "coretemp\n")
        for i, (et, c) in enumerate((("Package id 0", 55000), ("Core 0", 50000), ("Core 1", 52000)), 1):
            a.yaz("sys/class/hwmon/hwmon0/temp%d_label" % i, et + "\n")
            a.yaz("sys/class/hwmon/hwmon0/temp%d_input" % i, "%d\n" % c)
        a.yaz("sys/class/hwmon/hwmon1/name", "nvme\n")
        a.yaz("sys/class/hwmon/hwmon1/temp1_input", "0\n")             # gecersiz okuma atlanir
        s = {x["anahtar"]: x["c"] for x in veri.Toplayici(kok=a.kok).sicaklik()}
        self.assertEqual(s, {"islemci": 55.0, "cekirdek": 52.0})
        b = Agac(self)
        b.yaz("sys/class/thermal/thermal_zone0/type", "x86_pkg_temp\n")
        b.yaz("sys/class/thermal/thermal_zone0/temp", "41000\n")
        self.assertEqual(veri.Toplayici(kok=b.kok).sicaklik(), [{"anahtar": "islemci", "c": 41.0}])

    def test_wifi_ve_komsu_ayristirma(self):
        r = veri.Toplayici.wifi_coz("*:Ev\\:5G:80:WPA2:36:AA\\:BB\n:Ev\\:5G:90:WPA2:1:CC\n::40::6:DD\n")
        self.assertEqual([(x["ssid"], x["bagli"], x["sinyal"]) for x in r["aglar"]],
                         [("Ev:5G", True, 80), ("", False, 40)])
        self.assertEqual(veri.Toplayici.wifi_coz("", 8), {"hata": "aygit"})
        a = Agac(self)
        a.yaz("usr/share/nmap/nmap-mac-prefixes", "A42BB0 TP-Link\n")
        t = veri.Toplayici(kok=a.kok)
        veriler = [{"dst": "192.168.1.1", "lladdr": "a4:2b:b0:00:00:01", "state": ["REACHABLE"]},
                   {"dst": "fe80::1", "lladdr": "a4:2b:b0:00:00:02"},
                   {"dst": "192.168.1.9", "lladdr": "8e:00:00:00:00:01", "state": ["STALE"]},
                   {"dst": "192.168.1.8", "state": ["FAILED"]}, "bozuk"]
        s = t.komsulari_coz(veriler)
        self.assertEqual([(x["ip"], x["uretici"], x["rastgele"]) for x in s],
                         [("192.168.1.1", "TP-Link", False), ("192.168.1.9", "", True)])
        self.assertEqual(t.uretici("zz:zz:zz"), "")

    def test_pil(self):
        a = Agac(self)
        d = "sys/class/power_supply/"
        for ad, deger in (("type", "Battery"), ("capacity", "60"), ("status", "Discharging"), ("energy_now", "30000000"),
                          ("energy_full", "45000000"), ("energy_full_design", "50000000"), ("power_now", "10000000")):
            a.yaz(d + "BAT0/" + ad, deger + "\n")
        a.yaz(d + "hid/type", "Battery\n")
        a.yaz(d + "hid/scope", "Device\n")                              # fare pili atlanir
        a.yaz(d + "hid/capacity", "50\n")
        p = veri.Toplayici(kok=a.kok).pil()
        self.assertEqual(len(p), 1)
        self.assertEqual((round(p[0]["kalan"]), p[0]["oran"], round(p[0]["saglik"], 2)), (10800, 0.6, 0.9))

    def test_usb_yeni_isareti(self):
        a = Agac(self)
        d = "sys/bus/usb/devices/"
        a.yaz(d + "1-1/idVendor", "0bda\n")
        a.yaz(d + "1-1/idProduct", "8179\n")
        a.yaz(d + "usb1/idVendor", "1d6b\n")                             # kok hub listelenmez
        t = veri.Toplayici(kok=a.kok)
        self.assertEqual([u["yeni"] for u in t.usb()], [False])
        a.yaz(d + "2-1/idVendor", "30de\n")
        a.yaz(d + "2-1/idProduct", "6545\n")
        self.assertEqual([u["yeni"] for u in t.usb()], [False, True])

    def test_basarisiz_giris_sayimi(self):
        say = veri.Toplayici.basarisiz_say
        self.assertEqual(say("-- Boot --\nFailed password for x\nInvalid user y\n", ""), 2)
        self.assertIsNone(say("", "Hint: You are currently not seeing messages from other users"))

    def test_gpu_x86(self):
        a = Agac(self)
        a.yaz("sys/class/drm/card0/device/uevent", "DRIVER=amdgpu\n")
        a.yaz("sys/class/drm/card0/device/vendor", "0x1002\n")
        a.yaz("sys/class/drm/card0/device/gpu_busy_percent", "37\n")
        a.yaz("sys/class/drm/card0-HDMI-A-1/status", "connected\n")
        g = veri.Toplayici(kok=a.kok).gpu()
        self.assertEqual([(x["surucu"], x["satici"], x["yuk"]) for x in g], [("amdgpu", "AMD", 0.37)])

    def test_ag_taramasi_en_cok_24(self):
        t = veri.Toplayici()
        t.ag = lambda arayuz=None: {"ip": "172.25.116.7", "onek": 20}
        self.assertEqual(t.tarama_hedefi(), "172.25.116.0/24")
        t.ag = lambda arayuz=None: {"ip": "127.0.0.1", "onek": 8}
        self.assertIsNone(t.tarama_hedefi())

    def test_ping_varsayilan_internete_cikmaz(self):
        cagrilan = []
        t = veri.Toplayici()
        t.gecit = lambda: "192.168.1.1"
        t.ping_bir = lambda h: cagrilan.append(h) or (1.0, "icmp")
        t._ping_hedefler = ()
        t._ping_tur()
        self.assertEqual(cagrilan, ["192.168.1.1"])

    def test_tarama_ayni_anda_bir_kez(self):
        t = veri.Toplayici()
        t.tarama_suruyor = True
        self.assertFalse(t.tara("192.168.1.0/24"))


# ---------------------------------------------------------------------------
@unittest.skipUnless(CIZIM, "cairo/Pango yok")
class TurVeCizimTesti(unittest.TestCase):
    def test_sema_tutarli(self):
        self.assertGreaterEqual(len(wt.TURLER), 20)
        for tur, info in wt.TURLER.items():
            self.assertIn(info["grup"], wt.GRUPLAR, tur)
            self.assertGreaterEqual(info["hucre"][0], info["min_hucre"][0], tur)
            for alan in ("ad", "aciklama"):
                self.assertEqual(set(info[alan]), {"tr", "en"}, tur)
            for a in info["alanlar"]:
                self.assertEqual(duzen.deger_temizle(a, a[4]), a[4], (tur, a[0]))

    def _ciz(self, tur, hucre, v, acik):
        w, h = duzen.hucre_piksel(*hucre)
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        ayar = wt.varsayilan_ayar(tur)
        ayar["gorunum"] = "acik" if acik else "koyu"
        wt.ciz_kart(cairo.Context(s), w, h, tur, ayar, v)

    def test_her_tur_her_boyutta_cizilir(self):
        ornek = wt.ornek_toplayici()
        bos = veri.Toplayici(kok=os.path.join(WIDGET, "yok"))            # hicbir veri yokken de cokme yok
        for tur, info in wt.TURLER.items():
            buyuk = (info["hucre"][0] + 2, info["hucre"][1] + 2)
            for hucre in (info["min_hucre"], info["hucre"], buyuk):
                for v in (ornek, bos):
                    for acik in (False, True):
                        with self.subTest(tur=tur, hucre=hucre, bos=v is bos, acik=acik):
                            self._ciz(tur, hucre, v, acik)

    def test_gunun_terimi_gune_gore_sabit(self):
        import datetime
        a = wt.gunun_terimi(datetime.date(2026, 1, 1))
        self.assertEqual(a, wt.gunun_terimi(datetime.date(2026, 1, 1)))
        self.assertNotEqual(a["baslik"], wt.gunun_terimi(datetime.date(2026, 1, 2))["baslik"])


# ---------------------------------------------------------------------------
class BaslaticiVePaketTesti(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "kabuk betigi")
    def test_widget_yoksa_python_baslamaz(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        betik = oku("config", "includes.chroot", "usr", "bin", "carotos-widget").replace(
            "exec /usr/bin/python3", "exec /bin/echo CALISTI")
        calistir = lambda: subprocess.run(["sh", "-c", betik, "carotos-widget", "--oturum"], capture_output=True,
                                          text=True, env={"XDG_CONFIG_HOME": d, "HOME": d, "PATH": "/usr/bin:/bin"})
        self.assertEqual((calistir().returncode, calistir().stdout), (0, ""))
        os.makedirs(os.path.join(d, "carotos"))
        with open(os.path.join(d, "carotos", "widgetlar.json"), "w") as f:
            json.dump({"widgetlar": []}, f)
        self.assertEqual(calistir().stdout, "")
        with open(os.path.join(d, "carotos", "widgetlar.json"), "w") as f:
            json.dump({"widgetlar": [{"tur": "saat"}]}, f)
        self.assertIn("CALISTI", calistir().stdout)

    def test_girdiler_ve_paket(self):
        oto = oku("config", "includes.chroot", "etc", "xdg", "autostart", "carotos-widget.desktop")
        self.assertIn("Exec=carotos-widget --oturum", oto)
        menu = oku("config", "includes.chroot", "usr", "share", "applications", "carotos-widget.desktop")
        self.assertIn("carotos-magaza.py --widget", menu)
        paket = oku("tools", "apt", "paket-yap.sh")
        self.assertIn("\nwidget)\n", paket)
        self.assertIn("usr/bin/carotos-widget", paket)

    def test_kabuk_kullanilmaz(self):
        for ad in os.listdir(WIDGET):
            if ad.endswith(".py"):
                with open(os.path.join(WIDGET, ad), encoding="utf-8") as f:
                    s = f.read()
                self.assertNotIn("shell=True", s, ad)
                self.assertNotIn("os.system(", s, ad)


if __name__ == "__main__":
    unittest.main()
