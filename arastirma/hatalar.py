# -*- coding: utf-8 -*-
"""Bozuk gorevleri ureten hata listesi (PLAN.md'deki dort tur). Sinama yontemlerinden (yontemler.py) SONRA
yazilmistir; yontemler degistirilmemistir.

Her hata iki parcadan olusur:
  agac    : sinanan kodun KOPYASINDA yapilacak degisiklik (ipucu, senaryo, kod)
  sistem  : canli sistemde yapilacak degisiklik (arac, dosya, izin, hizmet); geri alinir
Kod mutantlari sabit tohumla (2027) secilir: ayni koddan her zaman ayni hatalar cikar.
"""
from __future__ import annotations

import ast
import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

POLIGON = "config/includes.chroot/opt/carotos/poligon"
GOREVLER = ("nmap-01", "tshark-01", "hydra-01", "john-01", "sqlmap-01", "ufw-01", "fail2ban-01")
ROOT_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
LISTE = "/usr/share/wordlists/rockyou-mini.txt"
TOHUM = 2027
MUTANT_SAYISI = 10


# ---------------------------------------------------------------- yardimcilar
def gorev_dosyasi(kok, gorev):
    yol = Path(kok) / POLIGON / "gorevler" / (gorev + ".json")
    return yol if yol.is_file() else yol.parent / "sablon-ve-ornek.json"


def _metinler(g, alan):
    """Gorevin butun zorluklarindaki 'alan' (ipucu/senaryo) sozlukleri."""
    bulunan = [g[alan]] if isinstance(g.get(alan), dict) else []
    bulunan += [z[alan] for z in g.get("zorluklar", {}).values() if isinstance(z.get(alan), dict)]
    return bulunan


def json_degistir(kok, gorev, alan, eski, yeni):
    yol = gorev_dosyasi(kok, gorev)
    g = json.loads(yol.read_text(encoding="utf-8"))
    n = 0
    for sozluk in _metinler(g, alan):
        for dil, metin in sozluk.items():
            if eski in metin:
                sozluk[dil], n = metin.replace(eski, yeni), n + 1
    if not n:
        raise ValueError("%s %s: '%s' bulunamadi" % (gorev, alan, eski))
    yol.write_text(json.dumps(g, ensure_ascii=False, indent=2), encoding="utf-8")


def satir_degistir(kok, dosya, eski, yeni):
    yol = Path(kok) / POLIGON / dosya
    s = yol.read_text(encoding="utf-8")
    if s.count(eski) != 1:
        raise ValueError("%s: '%s' tek yerde degil (%d)" % (dosya, eski, s.count(eski)))
    yol.write_text(s.replace(eski, yeni), encoding="utf-8")


def baslatma_iptal(kok, dosya, sinif):
    """Hizmetin baslat() islevinin basina 'return' koyar: gorev acilir ama hedef calismaz."""
    yol = Path(kok) / POLIGON / dosya
    satirlar = yol.read_text(encoding="utf-8").split("\n")
    for dugum in ast.walk(ast.parse("\n".join(satirlar))):
        if isinstance(dugum, ast.ClassDef) and dugum.name == sinif:
            f = next(d for d in dugum.body if isinstance(d, ast.FunctionDef) and d.name == "baslat")
            ilk = f.body[0]
            satirlar.insert(ilk.lineno - 1, " " * ilk.col_offset + "return  # hata: hizmet baslamaz")
            yol.write_text("\n".join(satirlar), encoding="utf-8")
            return
    raise ValueError("%s: %s.baslat bulunamadi" % (dosya, sinif))


# ---------------------------------------------------------------- sistem hatalari (canli oturum, sudo)
def _sudo(*komut):
    subprocess.run(["sudo", *komut], check=True, capture_output=True, timeout=60)


def _yol(arac):
    y = shutil.which(arac, path=ROOT_PATH)
    if not y:
        raise ValueError(arac + " bulunamadi")
    return y


def _butun_kopyalar(arac):
    """Aracin PATH klasorlerindeki butun kopyalari (/bin, /usr/bin'in bagi oldugu icin bir kez sayilir)."""
    gorulen, sonuc = set(), []
    for klasor in ROOT_PATH.split(":"):
        yol = os.path.join(klasor, arac)
        anahtar = os.path.realpath(klasor)
        if anahtar not in gorulen and os.path.lexists(yol):
            gorulen.add(anahtar)
            sonuc.append(yol)
    if not sonuc:
        raise ValueError(arac + " bulunamadi")
    return sonuc


def sistem_komutlari(tur, hedef):
    """(uygula, geri) komut listeleri; her komut bir liste. Bilgi uygulamadan ONCE okunur."""
    if tur == "eksik_arac":           # butun kopyalar kaldirilir
        ys = _butun_kopyalar(hedef)
        return [["mv", y, y + ".deney-yok"] for y in ys], [["mv", y + ".deney-yok", y] for y in ys]
    if tur == "yolda_degil":          # normal kullanicinin PATH'inde olmayan /usr/sbin'de kalir
        ys = _butun_kopyalar(hedef)
        sbin = "/usr/sbin/" + hedef
        diger = [y for y in ys if os.path.realpath(os.path.dirname(y)) != os.path.realpath("/usr/sbin")]
        if not diger:
            raise ValueError(hedef + " zaten yalniz sbin'de")
        if sbin in ys:                # asil program sbin'de: PATH'teki baglar kaldirilir (uzerine YAZILMAZ)
            return [["mv", y, y + ".deney-yok"] for y in diger], [["mv", y + ".deney-yok", y] for y in diger]
        return [["mv", diger[0], sbin]], [["mv", sbin, diger[0]]]
    if tur == "eksik_dosya":
        return [["mv", hedef, hedef + ".deney-yok"]], [["mv", hedef + ".deney-yok", hedef]]
    if tur == "izin":
        yol = hedef if hedef.startswith("/") else _yol(hedef)
        gercek = str(Path(yol).resolve())
        kip = oct(Path(gercek).stat().st_mode & 0o7777)[2:]
        yeni = "000" if not kip.endswith(("5", "7")) else oct(int(kip, 8) & ~0o111)[2:]
        return [["chmod", yeni, gercek]], [["chmod", kip, gercek]]
    if tur == "yakalama_yetkisi":
        y = _yol("dumpcap")
        cikti = subprocess.run(["sudo", "getcap", y], capture_output=True, text=True, timeout=30).stdout.strip()
        yetki = cikti.split(" ", 1)[1].lstrip("= ") if " " in cikti else "cap_net_admin,cap_net_raw+eip"
        return [["setcap", "-r", y]], [["setcap", yetki, y]]
    if tur == "fail2ban_durur":
        return [["fail2ban-client", "stop"]], [["sh", "-c", "systemctl restart fail2ban || fail2ban-client -x start; "
                                                  "for i in 1 2 3 4 5 6 7 8 9 10 11 12; do fail2ban-client ping && exit 0; sleep 1; done; exit 1"]]
    raise ValueError("bilinmeyen sistem hatasi: " + tur)


# ---------------------------------------------------------------- hata listesi
def _ipucu(gorev, eski, yeni, aciklama, tur="yonerge"):
    return {"tur": tur, "gorevler": [gorev], "aciklama": aciklama,
            "agac": ["ipucu", gorev, eski, yeni]}


def _senaryo(gorev, eski, yeni):
    return {"tur": "mantik", "gorevler": [gorev], "aciklama": "senaryo yanlis: %s -> %s" % (eski, yeni),
            "agac": ["senaryo", gorev, eski, yeni]}


def sabit_hatalar():
    """Elle tanimlanan hatalar (dort turun uc buyuk kismi)."""
    h = []
    # 1) dosya ve arac
    for arac, gorevler in (("nmap", ["nmap-01"]), ("tshark", ["tshark-01"]), ("hydra", ["hydra-01"]),
                           ("john", ["john-01"]), ("sqlmap", ["sqlmap-01"]), ("ufw", ["ufw-01"]),
                           ("fail2ban-client", ["fail2ban-01"]), ("xxd", ["tshark-01"])):
        h.append({"tur": "dosya_arac", "gorevler": gorevler, "aciklama": "eksik arac: " + arac,
                  "sistem": ["eksik_arac", arac]})
    for arac, gorev in (("nmap", "nmap-01"), ("tshark", "tshark-01"), ("hydra", "hydra-01"), ("john", "john-01"),
                        ("sqlmap", "sqlmap-01"), ("xxd", "tshark-01")):
        h.append({"tur": "dosya_arac", "gorevler": [gorev], "aciklama": "arac PATH'te degil: " + arac,
                  "sistem": ["yolda_degil", arac]})
    h.append({"tur": "dosya_arac", "gorevler": ["hydra-01", "john-01"], "aciklama": "parola listesi yok",
              "sistem": ["eksik_dosya", LISTE]})
    h.append({"tur": "dosya_arac", "gorevler": ["hydra-01", "john-01"], "aciklama": "parola listesi okunamaz",
              "sistem": ["izin", LISTE]})
    for arac, gorev in (("nmap", "nmap-01"), ("sqlmap", "sqlmap-01")):
        h.append({"tur": "dosya_arac", "gorevler": [gorev], "aciklama": "arac calistirilamaz (izin): " + arac,
                  "sistem": ["izin", arac]})
    h.append({"tur": "dosya_arac", "gorevler": ["tshark-01"], "aciklama": "paket yakalama yetkisi yok",
              "sistem": ["yakalama_yetkisi", ""]})

    # 2) yonerge: yanlis port, protokol, secenek, dosya yolu
    h += [_ipucu("nmap-01", "{aralik}", "1-1000", "yanlis port araligi"),
          _ipucu("nmap-01", "nmap -p", "nmap -sn -p", "yanlis secenek (-sn)"),
          _ipucu("nmap-01", "nmap -p", "nmap -sU -p", "yanlis protokol (UDP)"),
          _ipucu("tshark-01", "port 15900", "port 15901", "yanlis port"),
          _ipucu("tshark-01", "tcp port", "udp port", "yanlis protokol"),
          _ipucu("tshark-01", "-e tcp.payload", "-e data.data", "yanlis secenek (alan)"),
          _ipucu("hydra-01", "-s 2222", "-s 2200", "yanlis port"),
          _ipucu("hydra-01", "127.0.0.1 ftp", "127.0.0.1 ssh", "yanlis protokol"),
          _ipucu("hydra-01", "-P ", "-p ", "yanlis secenek (-p)"),
          _ipucu("john-01", "--format=md5crypt", "--format=raw-md5", "yanlis secenek (bicim)"),
          _ipucu("john-01", "rockyou-mini.txt", "rockyou.txt", "yanlis dosya yolu"),
          _ipucu("sqlmap-01", "127.0.0.1:8899", "127.0.0.1:8898", "yanlis port"),
          _ipucu("sqlmap-01", "http://", "https://", "yanlis protokol"),
          _ipucu("sqlmap-01", "-T gizli", "-T gizlenen", "yanlis secenek (tablo)"),
          _ipucu("ufw-01", "deny 9001", "deny 9010", "yanlis port"),
          _ipucu("ufw-01", "deny 9001", "deny 9001/udp", "yanlis protokol"),
          _ipucu("ufw-01", "deny 9001", "allow 9001", "yanlis secenek (allow)"),
          _ipucu("ufw-01", "sudo ufw enable\n", "", "eksik adim (duvar acilmaz)"),
          _ipucu("fail2ban-01", "status sshd", "status ssh", "yanlis ad (jail)"),
          _ipucu("fail2ban-01", "client status", "client stat", "yanlis secenek")]

    # 3) servis: hedef hizmet baslamaz
    for dosya, sinif, gorev in (("servisler/sahte_ag.py", "SahteAgOrtami", "nmap-01"),
                                ("servisler/sahte_trafik.py", "SahteTrafik", "tshark-01"),
                                ("servisler/sahte_giris.py", "SahteGirisServisi", "hydra-01"),
                                ("servisler/sahte_hash.py", "SahteHashDosyasi", "john-01"),
                                ("servisler/sahte_web.py", "SahteWebServisi", "sqlmap-01"),
                                ("servisler/sahte_savunma_hedefi.py", "BasitDinleyici", "ufw-01")):
        h.append({"tur": "servis", "gorevler": [gorev], "aciklama": "hizmet baslamaz: " + sinif,
                  "agac": ["baslatma", dosya, sinif]})
    h.append({"tur": "servis", "gorevler": ["fail2ban-01"], "aciklama": "fail2ban durdurulmus",
              "sistem": ["fail2ban_durur", ""]})

    # 4) mantik: yanlis cevap kabul edilir, senaryo yanlis anlatir
    eski = "dogru = girilen_cevap.strip() == str(self._dogru_cevap).strip()"
    for gorev in ("nmap-01", "tshark-01", "hydra-01", "john-01", "sqlmap-01"):
        h.append({"tur": "mantik", "gorevler": [gorev], "aciklama": "yanlis cevap kabul edilir",
                  "agac": ["kod", "ogrenci_istemci.py", eski, eski + ' or self.gorev.get("id") == "%s"' % gorev]})
    h.append({"tur": "mantik", "gorevler": ["ufw-01"], "aciklama": "kural olmadan 'tamam' der",
              "agac": ["kod", "ogrenci_istemci.py", "kural_var = any(", "kural_var = True or any("]})
    h.append({"tur": "mantik", "gorevler": ["fail2ban-01"], "aciklama": "durum okunmadan 'tamam' der",
              "agac": ["kod", "ogrenci_istemci.py", 'if basarili and "status for the jail" in cikti.lower():',
                       "if True:"]})
    h += [_senaryo("nmap-01", "{aralik}", "1-1000"), _senaryo("tshark-01", "15900", "15901"),
          _senaryo("hydra-01", "2222", "2200"), _senaryo("sqlmap-01", "8899", "8898"),
          _senaryo("ufw-01", "9001", "9002"), _senaryo("john-01", "md5crypt", "sha512crypt")]
    return h


# ---------------------------------------------------------------- kod mutantlari (otomatik)
HEDEF_ISLEVLER = {
    "ogrenci_istemci.py": ("gorevi_baslat", "cevabi_kontrol_et", "ufw_kuralini_dogrula", "fail2ban_durumunu_dogrula",
                           "_bos_port_bul", "port_araligi", "metni_doldur", "metin_degiskenleri", "aktif_ipucu",
                           "aralik_metni", "_zorluk_parametreleri"),
    "flag_uretici.py": ("parola_uret",),
    "servisler/sahte_ag.py": None, "servisler/sahte_giris.py": None, "servisler/sahte_hash.py": None,
    "servisler/sahte_web.py": None, "servisler/sahte_trafik.py": None, "servisler/sahte_savunma_hedefi.py": None,
}
SERVIS_GOREVI = {"sahte_ag": "nmap-01", "sahte_giris": "hydra-01", "sahte_hash": "john-01",
                 "sahte_web": "sqlmap-01", "sahte_trafik": "tshark-01", "sahte_savunma_hedefi": "ufw-01"}
ISLEV_GOREVI = {"ufw_kuralini_dogrula": ["ufw-01"], "fail2ban_durumunu_dogrula": ["fail2ban-01"],
                "_bos_port_bul": ["hydra-01", "sqlmap-01", "tshark-01", "ufw-01"],
                "port_araligi": ["nmap-01"], "aralik_metni": ["nmap-01"],
                "metin_degiskenleri": ["nmap-01", "john-01"], "metni_doldur": ["nmap-01", "john-01"],
                "cevabi_kontrol_et": ["nmap-01", "tshark-01", "hydra-01", "john-01", "sqlmap-01"],
                "parola_uret": ["hydra-01", "john-01", "sqlmap-01", "tshark-01"]}
DAL_GOREVI = {"parola_uret": "hydra-01", "gizli_port": "nmap-01", "hash_uret": "john-01", "sql_flag": "sqlmap-01",
              "trafik_flag": "tshark-01", "savunma_hedefi": "ufw-01", "sistem_kontrolu": "fail2ban-01"}


def _etkilenen(kaynak, islev, satir):
    """Mutantin etkiledigi gorevler; [] ise yedi gorevin hicbirini etkilemez (aday atlanir)."""
    if islev == "gorevi_baslat":        # hangi gorev turunun dalinda?
        for onceki in reversed(kaynak.split("\n")[:satir]):
            m = re.search(r'yontem == "(\w+)"', onceki)
            if m:
                return [DAL_GOREVI[m.group(1)]] if m.group(1) in DAL_GOREVI else []
        return list(GOREVLER)
    return ISLEV_GOREVI.get(islev, list(GOREVLER))


_TERS = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
         ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def _adaylar(islev):
    """Islev icindeki mutasyon adaylari: (dugum, yeni_metin, ad)."""
    for d in ast.walk(islev):
        if isinstance(d, ast.Compare) and type(d.ops[0]) in _TERS:
            y = ast.Compare(left=d.left, ops=[_TERS[type(d.ops[0])]()] + d.ops[1:], comparators=d.comparators)
            yield d, "(" + ast.unparse(y) + ")", "karsilastirma ters"
        elif isinstance(d, ast.BoolOp):
            y = ast.BoolOp(op=ast.Or() if isinstance(d.op, ast.And) else ast.And(), values=d.values)
            yield d, "(" + ast.unparse(y) + ")", "and/or degisti"
        elif isinstance(d, ast.Constant) and type(d.value) is bool:
            yield d, str(not d.value), "True/False degisti"
        elif isinstance(d, ast.Constant) and type(d.value) is int:
            yield d, str(d.value + 1), "sayi +1"
        elif isinstance(d, (ast.Assign, ast.AugAssign)) or (isinstance(d, ast.Expr) and isinstance(d.value, ast.Call)):
            yield d, "pass", "satir silindi"


def mutantlar(kok):
    adaylar = []
    for dosya, adlar in sorted(HEDEF_ISLEVLER.items()):
        kaynak = (Path(kok) / POLIGON / dosya).read_text(encoding="utf-8")
        for f in ast.walk(ast.parse(kaynak)):
            if isinstance(f, ast.FunctionDef) and (adlar is None or f.name in adlar):
                for d, yeni, ad in _adaylar(f):
                    adaylar.append((dosya, f.name, d.lineno, d.col_offset, d.end_lineno, d.end_col_offset, yeni, ad))
    random.Random(TOHUM).shuffle(adaylar)
    secilen = []
    for dosya, islev, s, sc, e, ec, yeni, ad in adaylar:
        kaynak = (Path(kok) / POLIGON / dosya).read_bytes()
        try:
            compile(_mutant_metni(kaynak, s, sc, e, ec, yeni), dosya, "exec")
        except SyntaxError:
            continue
        servis = SERVIS_GOREVI.get(Path(dosya).stem)
        gorevler = [servis] if servis else _etkilenen(kaynak.decode("utf-8"), islev, s)
        if not gorevler:
            continue
        secilen.append({"tur": "kod_mutant", "gorevler": gorevler,
                        "aciklama": "%s %s() satir %d: %s" % (dosya, islev, s, ad),
                        "agac": ["mutant", dosya, s, sc, e, ec, yeni]})
        if len(secilen) == MUTANT_SAYISI:
            return secilen
    return secilen


def _mutant_metni(kaynak, s, sc, e, ec, yeni):
    """ast sutunlari UTF-8 bayt konumudur: degisiklik bayt uzerinde yapilir."""
    satirlar = kaynak.split(b"\n")
    bas = sum(len(x) + 1 for x in satirlar[:s - 1]) + sc
    son = sum(len(x) + 1 for x in satirlar[:e - 1]) + ec
    return kaynak[:bas] + yeni.encode("utf-8") + kaynak[son:]


# ---------------------------------------------------------------- uygulama
def agaca_uygula(kok, hata):
    if "agac" not in hata:
        return
    tur, *a = hata["agac"]
    if tur in ("ipucu", "senaryo"):
        json_degistir(kok, a[0], tur, a[1], a[2])
    elif tur == "baslatma":
        baslatma_iptal(kok, a[0], a[1])
    elif tur == "kod":
        satir_degistir(kok, a[0], a[1], a[2])
    elif tur == "mutant":
        yol = Path(kok) / POLIGON / a[0]
        yol.write_bytes(_mutant_metni(yol.read_bytes(), *a[1:]))
    else:
        raise ValueError("bilinmeyen agac hatasi: " + tur)


def sistem_uygula(komutlar):
    for k in komutlar:
        _sudo(*k)
