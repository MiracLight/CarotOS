#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apt deposu yapilandirmasi: imza yok, dogru kanal, anahtarlik paketi yalniz Signed-By kullanir."""
import os
import re
import stat
import sys
import unittest

sys.dont_write_bytecode = True
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APT = os.path.join(KOK, "tools", "apt")


def oku(*p):
    with open(os.path.join(APT, *p), "rb") as f:
        return f.read().replace(b"\r\n", b"\n").decode("utf-8")


class DepoYapilandirmasi(unittest.TestCase):
    def test_distributions_alanlari(self):
        d = oku("conf", "distributions")
        self.assertIn("Codename: stable", d)
        self.assertIn("Components: main", d)
        self.assertIn("Architectures: amd64 source", d)
        self.assertRegex(d, r"(?m)^ValidFor: \d+d$")

    def test_valid_until_suresi_sinirli(self):
        # dondurma saldirisina karsi sure olmali; elle imzalama yuku icin 180 gune kadar (yilda iki imza)
        gun = int(re.search(r"(?m)^ValidFor: (\d+)d$", oku("conf", "distributions")).group(1))
        self.assertGreaterEqual(gun, 30)
        self.assertLessEqual(gun, 180)

    def test_distributions_imza_icermez(self):
        # imza canli oturumda elle atilir; yapilandirmada SignWith olursa otomatik/yanlis anahtarla imzalanir
        self.assertNotRegex(oku("conf", "distributions"), r"(?m)^SignWith")

    def test_sources_dosyasi_signed_by_kullanir(self):
        s = oku("keyring-paketi", "etc", "apt", "sources.list.d", "carotos.sources")
        self.assertIn("URIs: https://apt.carotos.org", s)
        self.assertIn("Suites: stable", s)
        self.assertIn("Signed-By: /usr/share/keyrings/carotos-archive-keyring.gpg", s)
        self.assertNotIn("trusted=yes", s)
        self.assertNotIn("http://", s)

    def test_keyring_trusted_gpg_d_ye_konmaz(self):
        for kok, _, dosyalar in os.walk(os.path.join(APT, "keyring-paketi")):
            self.assertNotIn("trusted.gpg.d", kok)
        self.assertTrue(os.path.exists(os.path.join(APT, "keyring-paketi", "usr", "share", "keyrings",
                                                    "carotos-archive-keyring.gpg")))

    def test_keyring_genel_anahtar_gizli_degil(self):
        with open(os.path.join(APT, "keyring-paketi", "usr", "share", "keyrings", "carotos-archive-keyring.gpg"),
                  "rb") as f:
            ham = f.read()
        self.assertEqual(ham[0] & 0xFC, 0x98)          # OpenPGP paket etiketi 6: genel anahtar (gizli = 5, 0x94)
        self.assertLess(len(ham), 2000)

    def test_control_dosyasi(self):
        c = oku("keyring-paketi", "DEBIAN", "control")
        self.assertIn("Package: carotos-archive-keyring", c)
        self.assertIn("Architecture: all", c)
        self.assertRegex(c, r"(?m)^Version: \d{4}\.\d{2}\.\d{2}$")

    def test_by_hash_betigi_imzadan_once_ve_dogru_calisir(self):
        import importlib.util
        import shutil
        import tempfile
        import hashlib
        bh = importlib.util.spec_from_file_location("by_hash", os.path.join(APT, "by_hash.py"))
        m = importlib.util.module_from_spec(bh)
        bh.loader.exec_module(m)
        depo = tempfile.mkdtemp(prefix="bh-")
        self.addCleanup(shutil.rmtree, depo, True)
        d = os.path.join(depo, "dists", "stable", "main", "binary-amd64")
        os.makedirs(d)
        icerik = b"Package: x\n"
        with open(os.path.join(d, "Packages"), "wb") as f:
            f.write(icerik)
        ozet = hashlib.sha256(icerik).hexdigest()
        with open(os.path.join(depo, "dists", "stable", "Release"), "w", newline="") as f:
            f.write("Origin: CarotOS\nCodename: stable\nSHA256:\n %s %d main/binary-amd64/Packages\n"
                    % (ozet, len(icerik)))
        self.assertEqual(m.calistir(depo), 1)
        with open(os.path.join(d, "by-hash", "SHA256", ozet), "rb") as f:
            self.assertEqual(f.read(), icerik)
        with open(os.path.join(depo, "dists", "stable", "Release"), encoding="utf-8") as f:
            r = f.read()
        self.assertEqual(r.count("Acquire-By-Hash: yes"), 1)
        self.assertLess(r.index("Acquire-By-Hash"), r.index("SHA256:"))
        m.calistir(depo)                                                       # ikinci calistirma alan eklemez
        with open(os.path.join(depo, "dists", "stable", "Release"), encoding="utf-8") as f:
            self.assertEqual(f.read().count("Acquire-By-Hash"), 1)
        self.assertIn("by_hash.py", oku("depo-uret.sh"))

    def test_paket_betigi_kurallari(self):
        p = oku("paket-yap.sh")
        self.assertIn("--root-owner-group", p)
        for ad, deger in re.findall(r'(EK|EXEC_ABS)="([^"]*)"', p):   # paket /usr/local'e yazmaz (Debian politikasi)
            self.assertNotIn("usr/local", deger, ad)
        self.assertIn('ESKI="usr/local/', p)                  # ISO 1.4'ten gelen sahipsiz eski yollar yalniz silinir
        self.assertIn('rm -f "$S/opt/carotos/$OPT/ikonlar.b64"', p)
        self.assertIn("keyring)", p)
        for ad in ("ortak", "keyring", "gsd", "former", "health", "usb", "security-panel", "magaza", "paket", "kurtarma", "carotene",
                   "filenor", "carotpot", "poligon", "welcome", "acikla", "sleek", "yardimci"):
            self.assertRegex(p, r'(?m)^%s\)' % ad, ad)          # her paket tabloda tanimli
        self.assertIn("SOURCE_DATE_EPOCH", p)                  # tekrarlanabilir derleme: ayni surum, ayni ozet
        self.assertIn("carotos-ortak (>=", p)                  # gsd, ortak katmana bagli
        self.assertIn("DEBIAN/preinst", p)                     # ISO 1.4'ten gecis: sahipsiz eski kopyalar silinir
        self.assertIn("SAHIPSIZ", p)
        self.assertIn("DEBIAN/conffiles", p)                   # /etc dosyalari conffile
        self.assertIn("DEBIAN/postrm", p)                      # root'un biraktigi __pycache__ kaldirmada temizlenir
        self.assertIn("${DPKG_ROOT:-}/opt/carotos/", p)        # test ortaminda gercek /opt'a dokunmaz
        self.assertIn("remove|purge)", p)                      # yukseltmede (upgrade) silmez
        self.assertNotRegex(p, r"(?m)^\s*ONERILEN=.*rkhunter")  # rkhunter Recommends exim4/ruby ceker: Suggests
        self.assertIn("$AD/surumler", p)                       # surum paket basina tablodan gelir
        # sonradan eklenen ek paketler Recommends olursa Magaza'nin Guncelle dugmesi paketi tutar
        self.assertIn('ONERI="carotos-widget"', p)
        self.assertIn('ONERI="curl, netcat-openbsd, xxd"', p)
        self.assertIn("carotos-ortak (>= $ORTAK_MIN)", p)
        t = oku("test-paket.sh")
        for parca in ("yukseltmede eski dosya kaldi", "kalintisi", "kalinti dosya var", "tekrarlanabilir degil",
                      "dosya cakismasi", "gecersiz hedefe"):
            self.assertIn(parca, t)

    def test_surum_tablosu_ve_yayin_kaydi(self):
        tablo = {}
        for s in oku("surumler").splitlines():
            if s.strip() and not s.lstrip().startswith("#"):
                ad, sur, ortak_min = s.split()
                self.assertRegex(sur, r"^\d+\.\d+\.\d+(\.\d+)?$", ad)
                tablo[ad] = (sur, ortak_min)
        self.assertEqual(set(tablo), {"ortak", "gsd", "former", "health", "usb", "security-panel", "magaza", "paket", "kurtarma",
                                      "carotene", "filenor", "carotpot", "poligon", "welcome", "acikla",
                                      "sleek", "yardimci", "widget"})
        for ad, (sur, ortak_min) in tablo.items():
            if ad != "ortak":
                self.assertRegex(ortak_min, r"^\d+\.\d+\.\d+$", ad)
                # uygulamanin istedigi en dusuk ortak, tablodaki ortak surumunu asamaz
                self.assertLessEqual([int(x) for x in ortak_min.split(".")],
                                     [int(x) for x in tablo["ortak"][0].split(".")], ad)
        # yayin kaydi: her satir "paket surum sha256", ayni (paket, surum) tekrarlanmaz
        gorulen = set()
        for s in oku("yayin-ozetleri").splitlines():
            if s.strip() and not s.lstrip().startswith("#"):
                ad, sur, oz = s.split()
                self.assertRegex(oz, r"^[0-9a-f]{64}$", s)
                self.assertNotIn((ad, sur), gorulen, "ayni surum iki kez kayitli")
                gorulen.add((ad, sur))
        for ad, (sur, _) in tablo.items():
            self.assertIn(("carotos-" + ad, sur), gorulen, "%s %s yayin kaydinda yok" % (ad, sur))
        self.assertIn("icerik degisti ama surum ayni", oku("surum-denetle.sh"))

    def test_iso_keyring_paketi_yayindakiyle_ayni(self):
        # ISO, depo tanimini dpkg sahipli paketle getirir (elle kopyalanan dosya sonra paketle cakisir)
        import glob
        import hashlib
        debler = glob.glob(os.path.join(KOK, "config", "packages.chroot", "carotos-archive-keyring_*_all.deb"))
        self.assertEqual(len(debler), 1, debler)
        with open(debler[0], "rb") as f:
            oz = hashlib.sha256(f.read()).hexdigest()
        surum = os.path.basename(debler[0]).split("_")[1]
        kayit = [s.split() for s in oku("yayin-ozetleri").splitlines() if s.startswith("carotos-archive-keyring ")]
        self.assertIn(["carotos-archive-keyring", surum, oz], kayit, "ISO'daki keyring yayindakiyle ayni olmali")
        # elle kopyalanmis kopya olmamali
        inc = os.path.join(KOK, "config", "includes.chroot")
        self.assertFalse(os.path.exists(os.path.join(inc, "usr", "share", "keyrings", "carotos-archive-keyring.gpg")))
        self.assertFalse(os.path.exists(os.path.join(inc, "etc", "apt", "sources.list.d", "carotos.sources")))
        hook = open(os.path.join(KOK, "config", "hooks", "live", "9999-carotos-setup.hook.chroot"),
                    encoding="utf-8").read()
        self.assertIn("dpkg -s carotos-archive-keyring", hook)
        ga = open(os.path.join(KOK, ".gitattributes"), encoding="utf-8").read()
        self.assertIn("*.deb binary", ga)
        self.assertIn("*.gpg binary", ga)

    def test_betikler(self):
        for ad in ("depo-uret.sh", "imzala-yukle.sh", "test-bos-depo.sh", "paket-yap.sh", "test-paket.sh", "surum-denetle.sh"):
            k = oku(ad)
            self.assertTrue(k.startswith("#!/bin/bash"), ad)
            self.assertIn("set -euo pipefail", k, ad)
        y = oku("imzala-yukle.sh")
        self.assertLess(y.index("carotos-apt/pool"), y.index("carotos-apt/dists"))     # pool once, dists en son
        self.assertIn("GNUPGHOME", y)


if __name__ == "__main__":
    unittest.main()
