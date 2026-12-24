#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Poligon'un hydra, john ve ufw gorevleri ipucu izlenerek cozulebilir mi?

Uc kusurun tekrar etmemesi icin: ipucundaki parola listesi sistemde bulunur ve parolayi icerir, ipucu sahte
servisin konustugu protokolu (FTP) yazar, john normal kullanicinin PATH'ine baglanir ve dosya yolu ipucu
acilmadan gorunur, ufw ipucu guvenlik duvarini acar ve denetim kapali duvari soyler. GTK'siz.

Kullanim (depo kokunden):  python3 tests/test_poligon_cozulebilirlik.py
"""
import ftplib
import glob
import json
import os
import re
import sys
import unittest

sys.dont_write_bytecode = True

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROOT = os.path.join(KOK, "config/includes.chroot")
INC = os.path.join(CHROOT, "opt/carotos")
for _y in (os.path.join(INC, "poligon"), os.path.join(INC, "ortak"), os.path.join(KOK, "tools")):
    if _y not in sys.path:
        sys.path.insert(0, _y)

import dil_koprusu as DK  # noqa: E402
import flag_uretici  # noqa: E402
import kelime_listesi  # noqa: E402
import ogrenci_istemci as OI  # noqa: E402

LISTE_SISTEM_YOLU = "/usr/share/wordlists/rockyou-mini.txt"
LISTE = os.path.join(CHROOT, LISTE_SISTEM_YOLU.lstrip("/"))


def oku(*parca):
    with open(os.path.join(KOK, *parca), encoding="utf-8") as f:
        return f.read()


with open(LISTE, encoding="utf-8") as _f:
    SATIRLAR = _f.read().split("\n")[:-1]
SIRA = {s: i for i, s in enumerate(SATIRLAR)}


def istemci(gorev_id, zorluk="orta"):
    ist = OI.PoligonIstemci("", "", "", "test")
    ist.zorluk = zorluk
    ist.gorevi_yukle(gorev_id)
    ist.gorevi_baslat(dil="tr")
    return ist


class ListeTesti(unittest.TestCase):
    def test_dosya_uretecle_ayni(self):
        self.assertEqual(oku("config/includes.chroot", LISTE_SISTEM_YOLU.lstrip("/")), kelime_listesi.metin(),
                         "python3 tools/kelime_listesi.py calistirilmali")

    def test_uretilebilen_her_parola_listede(self):
        for hane in range(0, 5):
            for _ in range(200):
                self.assertIn(flag_uretici.parola_uret(basamak=hane), SIRA)


class HydraTesti(unittest.TestCase):
    def test_parola_listenin_basinda(self):
        # hydra saniyede ~150 dener: kolay < 1 sn, orta ~10 sn, zor < 2 dk
        for zorluk, hane, sinir in (("kolay", 1, 150), ("orta", 2, 1500), ("zor", 3, 15015)):
            for _ in range(10):
                ist = istemci("hydra-01", zorluk)
                try:
                    p = ist.hedef_parola
                    self.assertEqual(len(p) - len(p.rstrip("0123456789")), hane, p)
                    self.assertLess(SIRA[p], sinir)
                finally:
                    ist.gorevi_durdur()

    def test_ipucu_ftp_ve_mevcut_liste(self):
        ist = istemci("hydra-01")
        try:
            for kod in DK._dil.KODLAR:
                ipucu = ist.gorev["ipucu"][kod]
                self.assertTrue(ipucu.endswith("127.0.0.1 ftp"), (kod, ipucu))
                self.assertIn(LISTE_SISTEM_YOLU, ipucu)
                self.assertIn("FTP", ist.gorev["senaryo"][kod], kod)
                self.assertNotIn("SSH", ist.gorev["senaryo"][kod], kod)
        finally:
            ist.gorevi_durdur()

    def test_sahte_servis_ftp_ile_cozulur(self):
        ist = istemci("hydra-01")
        try:
            ftp = ftplib.FTP()
            ftp.connect("127.0.0.1", ist.gercek_port, timeout=5)
            with self.assertRaises(ftplib.error_perm):
                ftp.login("ogrenci", ist.hedef_parola + "x")
            self.assertTrue(ftp.login("ogrenci", ist.hedef_parola).startswith("230"))
            ftp.close()
            self.assertTrue(ist.cevabi_kontrol_et(ist.hedef_parola))
        finally:
            ist.gorevi_durdur()


class JohnTesti(unittest.TestCase):
    def test_dosya_yolu_ipucu_acilmadan_gorunur(self):
        ist = istemci("john-01", "zor")
        try:
            self.assertIn(ist.hedef_parola, SIRA)
            for kod in DK._dil.KODLAR:
                for alan in ("senaryo", "ipucu"):
                    metin = ist.metni_doldur(ist.gorev[alan][kod])
                    self.assertIn(ist.dosya_yolu, metin, (kod, alan))
                    self.assertNotRegex(metin, r"<\w+>", (kod, alan))
        finally:
            ist.gorevi_durdur()

    def test_parola_john_un_sinirini_asmaz(self):
        # "yonlendirici" + 4 hane = 16 karakter: core john (md5crypt, en fazla 15) bunu hic bulamiyordu
        for _ in range(150):
            ist = istemci("john-01", "zor")
            try:
                self.assertLessEqual(len(ist.hedef_parola), 15, ist.hedef_parola)
            finally:
                ist.gorevi_durdur()

    def test_ogretmenin_buyuk_hane_secimi_listede_kalir(self):
        ist = OI.PoligonIstemci("", "", "", "test")
        ist.ozel_parametreler = {"basamak": 8}
        ist.gorevi_yukle("john-01")
        ist.gorevi_baslat()
        try:
            self.assertIn(ist.hedef_parola, SIRA)
        finally:
            ist.gorevi_durdur()

    def test_john_komutu_yola_baglanir(self):
        hook = oku("config/hooks/live/9999-carotos-setup.hook.chroot")
        self.assertIn("ln -sf /usr/sbin/john /usr/local/bin/john", hook)
        paket = oku("tools/apt/paket-yap.sh")
        self.assertIn('ln -s /usr/sbin/john "$J"', paket)
        self.assertIn('J="${DPKG_ROOT:-}/usr/bin/john"', paket)            # paket /usr/local'e yazmaz
        self.assertNotIn("usr/local/bin/john", paket)
        self.assertIn(LISTE_SISTEM_YOLU.lstrip("/"), paket)


class IpucuKomutlariTesti(unittest.TestCase):
    """Ipucunda adi gecen her komutun paketi dagitimda kurulu olmali (curl, nc ve xxd eksikti)."""

    PAKET = {"curl": "curl", "nc": "netcat-openbsd", "xxd": "xxd", "nmap": "nmap", "tshark": "tshark",
             "hydra": "hydra", "john": "john", "sqlmap": "sqlmap", "ufw": "ufw", "fail2ban-client": "fail2ban"}

    def test_paketler_listede_ve_onerilenlerde(self):
        liste = {s.strip() for s in oku("config/package-lists/carotos.list.chroot").splitlines()}
        blok = re.search(r"(?ms)^poligon\)$.*?;;$", oku("tools/apt/paket-yap.sh")).group(0)
        # Recommends ya da Suggests: sonradan eklenenler Suggests'te durur (Recommends yukseltmeyi tutar)
        onerilen = {s.strip() for d in re.findall(r'ONER(?:I|ILEN)="([^"]+)"', blok) for s in d.split(",")}
        gecen = set()
        for yol in glob.glob(os.path.join(INC, "poligon", "gorevler", "*.json")):
            with open(yol, encoding="utf-8") as f:
                g = json.load(f)
            metinler = [g.get("ipucu") or {}] + [z.get("ipucu") or {} for z in (g.get("zorluklar") or {}).values()]
            metin = " ".join(str(m.get("tr", "")) for m in metinler)
            gecen |= {k for k in self.PAKET if re.search(r"(?<![\w/-])%s(?![\w-])" % re.escape(k), metin)}
        self.assertTrue({"curl", "nc", "xxd"} <= gecen, gecen)
        for komut in sorted(gecen):
            self.assertIn(self.PAKET[komut], liste, komut)
            self.assertIn(self.PAKET[komut], onerilen, komut)


class TsharkTesti(unittest.TestCase):
    def test_ipucu_cevabi_okunur_gosterir(self):
        """-T fields -e tcp.payload onaltilik yazar: ipucu cozmeden 'flag=' satiri gorunmuyordu."""
        g = json.loads(oku(os.path.join("config/includes.chroot/opt/carotos/poligon", "gorevler", "tshark-01.json")))
        ipuclari = [g["ipucu"]] + [z["ipucu"] for z in g["zorluklar"].values()]
        for ip in ipuclari:
            for dil in ("tr", "en"):
                self.assertIn("-e tcp.payload | xxd -r -p", ip[dil])


class UfwTesti(unittest.TestCase):
    def setUp(self):
        self.ist = istemci("ufw-01")
        self.addCleanup(self.ist.gorevi_durdur)
        self.komutlar = []
        self.asil = OI.sudo_ile_calistir
        self.addCleanup(setattr, OI, "sudo_ile_calistir", self.asil)

    def _durum(self, cikti, basarili=True):
        def sahte(komut, parola, *a, **k):
            self.komutlar.append(komut)
            return basarili, cikti, ""
        OI.sudo_ile_calistir = sahte
        return self.ist.ufw_kuralini_dogrula("x")

    def test_ipucu_once_duvari_acar(self):
        for kod in DK._dil.KODLAR:
            ipucu = self.ist.gorev["ipucu"][kod]
            self.assertIn("sudo ufw enable\nsudo ufw deny 9001", ipucu, kod)

    def test_kapali_duvar_soylenir(self):
        tamam, mesaj = self._durum("Status: inactive\n")
        self.assertFalse(tamam)
        self.assertIn("sudo ufw enable", mesaj)
        self.assertEqual(self.komutlar[0], ["env", "LC_ALL=C", "ufw", "status"])

    def test_acik_duvarda_kural(self):
        port = self.ist.gercek_port
        tamam, mesaj = self._durum("Status: active\n\nTo  Action  From\n%d  DENY  Anywhere\n" % port)
        self.assertTrue(tamam, mesaj)

    def test_acik_duvarda_kural_yok(self):
        tamam, mesaj = self._durum("Status: active\n")
        self.assertFalse(tamam)
        self.assertIn("sudo ufw deny %d" % self.ist.gercek_port, mesaj)

    def test_mesajlar_her_dilde(self):
        for kod in DK._dil.KODLAR:
            for anahtar in OI._UFW_MESAJ:
                metin = DK.T(OI._UFW_MESAJ[anahtar], kod, port=9001)
                self.assertTrue(metin)
                if kod not in ("tr", "en"):
                    self.assertNotEqual(metin, DK.T(OI._UFW_MESAJ[anahtar], "en", port=9001), (kod, anahtar))


if __name__ == "__main__":
    unittest.main()
