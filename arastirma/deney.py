#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deneyi yoneten arac. Yalniz CANLI oturumda calisir (sistemi degistirir, her seyi geri alir).

  python3 deney.py ogretmen         ogretmen 10 hata ekler (hazirla'dan once; sonraysa hazirla yeniden)
  python3 deney.py hazirla          hata listesini kur, karisik kimlik ver (H01, H02, ...)
  python3 deney.py dene H07         ELLE deneme: hata uygulanir, gorev ekrani gosterilir
  python3 deney.py otomatik         butun hatalarda D1, D2, D3 (yarida kalirsa kaldigi yerden)
  python3 deney.py temiz            hatasiz gorevlerde D1, D2 ve D3 (11 kez): yanlis alarm
  python3 deney.py analiz           sonuclari hesapla
  python3 deney.py geri-al          yarida kalan sistem degisikligini geri al

Sonuclar kitin yanindaki sonuclar/ klasorune yazilir.
"""
from __future__ import annotations

import csv
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI))
import hatalar as H  # noqa: E402

TABAN = Path(os.environ.get("TABAN") or BURASI.parent)          # temiz kod agaci (config/, arastirma/)
TESTLER = Path(os.environ.get("TESTLER") or TABAN / "tests_eski")
CALISMA = Path(os.environ.get("CALISMA") or "/tmp/deney-calisma")
SONUC = Path(os.environ.get("SONUC") or BURASI.parent.parent / "sonuclar")
LISTE_DOSYASI = SONUC / "hata_listesi.json"     # deneme sirasinda ACILMAZ (kimlik -> hata)
GERI = Path("/tmp/deney-geri.json")
ALANLAR = ["kimlik", "yontem", "gorev", "gecti", "sure", "ayrinti"]


def canli_mi():
    try:
        return "boot=live" in open("/proc/cmdline").read()
    except OSError:
        return False


def geri_al():
    """Gunlukteki geri alma komutlarini calistirir. Biri basarisizsa gunluk SILINMEZ ve kosu durur."""
    if not GERI.exists():
        return
    hatali = []
    for komut in json.loads(GERI.read_text()):
        s = subprocess.run(["sudo", *komut], capture_output=True, text=True, errors="replace", timeout=120)
        if s.returncode:
            hatali.append("%s -> %s" % (" ".join(komut), s.stderr.strip()[-200:]))
    if hatali:
        sys.exit("SISTEM GERI ALINAMADI, deneme durduruldu:\n  " + "\n  ".join(hatali)
                 + "\nMakineyi kapatip acin (canli oturum sifirlanir), sonra devam edin.")
    GERI.unlink()
    print("Sistem eski haline getirildi.")


def duvari_sifirla():
    """ufw artiklari (9001/udp, 9010, allow ...) sonraki denemeleri etkilemesin."""
    if shutil.which("ufw", path=H.ROOT_PATH):
        subprocess.run(["sudo", "ufw", "--force", "reset"], capture_output=True, timeout=120)


class Hata:
    """with Hata(h) as kok: hatali kod agaci ve sistem; cikista her sey geri alinir."""

    def __init__(self, hata):
        self.h = hata

    def __enter__(self):
        geri_al()
        shutil.rmtree(CALISMA, ignore_errors=True)
        shutil.copytree(TABAN, CALISMA, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        H.agaca_uygula(CALISMA, self.h)
        sistem = self.h.get("sistem")
        if sistem:
            if sistem[0] == "ozel":                 # ogretmen hatasi: ["ozel", uygula, geri]
                uygula, geri = sistem[1], sistem[2]
            else:
                uygula, geri = H.sistem_komutlari(*sistem)
            GERI.write_text(json.dumps(geri))       # once geri alma yazilir, sonra uygulanir
            try:
                H.sistem_uygula(uygula)
            except BaseException:
                geri_al()
                raise
        return CALISMA

    def __exit__(self, *_):
        geri_al()
        duvari_sifirla()


def hata_listesi():
    if not LISTE_DOSYASI.exists():
        sys.exit("Once: python3 deney.py hazirla")
    return json.loads(LISTE_DOSYASI.read_text(encoding="utf-8"))


def _ogretmen_hatalari():
    dosya = BURASI / "ogretmen_hatalari.json"
    liste = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else []
    for h in liste:
        h.setdefault("aciklama", "ogretmen hatasi")
        h["tur"] = "ogretmen"
    return liste


def _agaci_sina(liste):
    for h in liste:                       # agac degisikligi gercekten uygulanabiliyor mu
        if "agac" in h:
            shutil.rmtree(CALISMA, ignore_errors=True)
            shutil.copytree(TABAN, CALISMA, symlinks=True)
            H.agaca_uygula(CALISMA, h)


def hazirla():
    """Listeyi bir kez kurar. Yeniden calistirilirsa yalniz YENI ogretmen hatalarini sona ekler."""
    SONUC.mkdir(parents=True, exist_ok=True)
    if LISTE_DOSYASI.exists():
        sozluk = hata_listesi()
        var = {(h.get("aciklama"), str(h.get("agac")), str(h.get("sistem"))) for h in sozluk.values()}
        yeni = [h for h in _ogretmen_hatalari()
                if (h.get("aciklama"), str(h.get("agac")), str(h.get("sistem"))) not in var]
        _agaci_sina(yeni)
        for h in yeni:
            sozluk["H%02d" % (len(sozluk) + 1)] = h
        LISTE_DOSYASI.write_text(json.dumps(sozluk, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Liste zaten kurulu (%d kayit). Eklenen yeni ogretmen hatasi: %d" % (len(sozluk), len(yeni)))
        return
    liste = H.sabit_hatalar() + H.mutantlar(TABAN) + _ogretmen_hatalari()
    _agaci_sina(liste)
    tohum = random.SystemRandom().randrange(10 ** 9)     # sirayi kimse onceden bilemez; kayda gecer
    rng = random.Random(tohum)
    for h in liste:                       # birden cok gorevi etkileyen hata TEK gorevde olculur
        h["etkiledigi"], h["gorevler"] = h["gorevler"], [rng.choice(h["gorevler"])]
    liste += [{"tur": "saglam", "gorevler": [g], "etkiledigi": [g], "aciklama": "hatasiz gorev"} for g in H.GOREVLER]
    rng.shuffle(liste)
    sozluk = {"H%02d" % (i + 1): h for i, h in enumerate(liste)}
    (SONUC / "karistirma_tohumu.txt").write_text(str(tohum))
    LISTE_DOSYASI.write_text(json.dumps(sozluk, ensure_ascii=False, indent=1), encoding="utf-8")
    print("%d kayit hazir (H01-H%02d)." % (len(liste), len(liste)))
    print("Elle deneme: python3 deney.py dene H01")


def _yaz(dosya, satir):
    yol = SONUC / dosya
    yeni = not yol.exists()
    with open(yol, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satir))
        if yeni:
            w.writeheader()
        w.writerow(satir)


def _oku(dosya):
    yol = SONUC / dosya
    if not yol.exists():
        return []
    with open(yol, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def dene(kimlik):
    h = hata_listesi()[kimlik]
    if any(r["kimlik"] == kimlik for r in _oku("elle.csv")):
        sys.exit(kimlik + " zaten denendi; ilk karar degistirilmez.")
    gorev = h["gorevler"][0]
    with Hata(h) as kok:
        kod = ("import sys; sys.path.insert(0, %r); import yontemler as y\n"
               "c = y.istemci(%r)\n"
               "def ekran():\n"
               "    print('\\n--- GOREV EKRANI ---'); print(c.metni_doldur(c.gorev['senaryo']['tr']))\n"
               "    print('\\nIpucu:'); print(y.ekrandaki_ipucu(c))\n"
               "ekran()\n"
               "while True:\n"
               "    k = input('\\n[cevap X | kontrol | ekran | bitti] > ').split(' ', 1)\n"
               "    if k[0] == 'bitti': break\n"
               "    if k[0] == 'ekran': ekran()\n"
               "    elif k[0] == 'cevap' and len(k) == 2: print('KABUL' if c.cevabi_kontrol_et(k[1]) else 'RED')\n"
               "    elif k[0] == 'kontrol':\n"
               "        yontem = c.gorev['flag_uretimi']['yontem']\n"
               "        f = c.ufw_kuralini_dogrula if yontem == 'savunma_hedefi' else c.fail2ban_durumunu_dogrula\n"
               "        ok, m = f(''); print('TAMAM' if ok else 'OLMADI', m[-300:])\n"
               "c.gorevi_durdur()\n") % (str(kok / "arastirma"), gorev)
        print("Komutlari BASKA bir terminalde calistir. 10 dakikayi gecme.")
        print("Unutma: bir de bilerek YANLIS bir cevap gonder (kabul etmemeli).")
        t = time.time()
        ortam = dict(os.environ, KOK=str(kok), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-c", kod], env=ortam)
        sure = int(time.time() - t)
    bozuk = ""
    while bozuk not in ("e", "h"):
        bozuk = input("Bu gorev BOZUK mu? (e/h) ").strip().lower()
    neden = input("Hangi kural? a=ipucu calismiyor b=cevap denetimi c=senaryo yanlis : ").strip() if bozuk == "e" else ""
    notu = input("Kisa not: ").strip()
    _yaz("elle.csv", {"kimlik": kimlik, "gorev": gorev, "bozuk": bozuk, "kural": neden, "sure": sure, "not": notu})
    print("Kaydedildi (%d sn). Sistem eski halinde." % sure)


SINIR = {"d1": 1800, "d2": 900, "d3": 900}


def _yontem(kok, yontem, gorev=None):
    """durum: gecti | yakaladi | sure_doldu | coktu (son ikisi ayri sayilabilsin diye ayri yazilir)."""
    ortam = dict(os.environ, KOK=str(kok), TESTLER=str(kok / "tests_eski"), PYTHONDONTWRITEBYTECODE="1")
    komut = [sys.executable, str(kok / "arastirma" / "yontemler.py"), yontem] + ([gorev] if gorev else [])
    t = time.time()
    try:
        r = subprocess.run(komut, capture_output=True, text=True, errors="replace",
                           timeout=SINIR[yontem], env=ortam, cwd=str(kok))
    except subprocess.TimeoutExpired:
        return {"durum": "sure_doldu", "gecti": False, "sure": SINIR[yontem], "ayrinti": "sure doldu"}
    for satir in reversed(r.stdout.splitlines()):
        if satir.startswith("{"):
            s = json.loads(satir)
            s["durum"] = "gecti" if s["gecti"] else "yakaladi"
            return s
    return {"durum": "coktu", "gecti": False, "sure": time.time() - t, "ayrinti": "cikti yok: " + r.stderr[-300:]}


def _olc(dosya, kimlik, kok, gorevler, yontemler=("d1", "d2", "d3"), goster=True):
    for y in yontemler:
        for g in ([None] if y == "d1" else gorevler):
            s = _yontem(kok, y, g)
            _yaz(dosya, {"kimlik": kimlik, "yontem": y, "gorev": g or "", "gecti": int(bool(s["gecti"])),
                         "durum": s["durum"], "sure": round(float(s["sure"]), 1),
                         "ayrinti": str(s.get("ayrinti", ""))[:200]})
            if goster:
                print("  %s %s %s: %s" % (kimlik, y, g or "", s["durum"]), flush=True)


def otomatik(yine_de=False):
    liste, bitti = hata_listesi(), {r["kimlik"] for r in _oku("otomatik_bitti.csv")}
    denenen = {r["kimlik"] for r in _oku("elle.csv")}
    eksik = [k for k in liste if k not in denenen]
    if eksik and not yine_de:
        sys.exit("Once elle denemeler bitmeli (%d kaldi: %s ...). Sure yetmiyorsa: otomatik --yine-de"
                 % (len(eksik), ", ".join(sorted(eksik)[:5])))
    kalan = [k for k in sorted(liste) if k not in bitti and liste[k]["tur"] != "saglam"]
    for i, kimlik in enumerate(kalan, 1):
        print("[%d/%d] %s calisiyor (sonuclar ekrana yazilmaz)" % (i, len(kalan), kimlik), flush=True)
        try:
            with Hata(liste[kimlik]) as kok:
                _olc("otomatik.csv", kimlik, kok, liste[kimlik]["gorevler"], goster=False)
            _yaz("otomatik_bitti.csv", {"kimlik": kimlik, "durum": "tamam"})
        except (OSError, ValueError, subprocess.SubprocessError) as hata:
            _yaz("otomatik_bitti.csv", {"kimlik": kimlik, "durum": "uygulanamadi: %s" % hata})
            print("  uygulanamadi:", hata)
    print("Son kontrol: hatasiz gorevler bir kez daha (sistem temiz kaldi mi)")
    temiz_agac()
    _olc("temiz.csv", "temiz-son", CALISMA, H.GOREVLER, ("d2", "d3"))
    print("Otomatik kosu bitti:", SONUC)


def temiz_agac():
    geri_al()
    duvari_sifirla()
    shutil.rmtree(CALISMA, ignore_errors=True)
    shutil.copytree(TABAN, CALISMA, symlinks=True)


def temiz(tekrar=11):
    temiz_agac()
    _olc("temiz.csv", "temiz", CALISMA, H.GOREVLER, ("d1", "d2"))
    for i in range(tekrar):
        print("tekrar %d/%d" % (i + 1, tekrar))
        _olc("temiz.csv", "temiz-%02d" % (i + 1), CALISMA, H.GOREVLER, ("d3",))


# ---------------------------------------------------------------- analiz
def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    y = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, m - y), min(1.0, m + y))


def mcnemar(b, c):
    """Eslesmis iki yontem: yalniz biri yakaladigi hata sayilari b ve c -> kesin (binom) p degeri."""
    n = b + c
    return 1.0 if not n else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def holm(p):
    """{ad: p} -> Holm duzeltmeli p degerleri."""
    sirali, sonuc, onceki = sorted(p.items(), key=lambda x: x[1]), {}, 0.0
    for i, (ad, v) in enumerate(sirali):
        onceki = max(onceki, min(1.0, v * (len(sirali) - i)))
        sonuc[ad] = onceki
    return sonuc


YONTEMLER = ("d1", "d2", "d3")


def _tablo(liste, kimlikler, bulundu):
    """Tur bazinda yakalama orani (Wilson %95) + turlerin esit agirlikli ortalamasi."""
    turler = sorted({liste[k]["tur"] for k in kimlikler})
    print("%-12s %4s %s" % ("tur", "n", "  ".join("%-22s" % y for y in YONTEMLER)))
    oranlar = {y: [] for y in YONTEMLER}
    for tur in turler + ["HEPSI"]:
        ks = [k for k in kimlikler if tur in ("HEPSI", liste[k]["tur"])]
        hucre = []
        for y in YONTEMLER:
            x = sum(bulundu[y][k] for k in ks)
            a, u = wilson(x, len(ks))
            oran = x / len(ks) if ks else 0
            if tur != "HEPSI":
                oranlar[y].append(oran)
            hucre.append("%3d/%-3d %%%3.0f [%2.0f-%3.0f]" % (x, len(ks), 100 * oran, 100 * a, 100 * u))
        print("%-12s %4d %s" % (tur, len(ks), "  ".join("%-22s" % h for h in hucre)))
    if turler:
        print("Tur ortalamasi (esit agirlik):", {y: "%%%.0f" % (100 * sum(v) / len(v)) for y, v in oranlar.items()})


def analiz():
    liste = hata_listesi()
    elle = {r["kimlik"]: r for r in _oku("elle.csv")}
    satirlar = _oku("otomatik.csv")
    yakalama, kesin = {}, {}
    for r in satirlar:
        anahtar = (r["kimlik"], r["yontem"])
        yakalama[anahtar] = yakalama.get(anahtar, False) or r["gecti"] == "0"
        kesin[anahtar] = kesin.get(anahtar, False) or r.get("durum") == "yakaladi"
    bozuk = [k for k in liste if liste[k]["tur"] != "saglam" and elle.get(k, {}).get("bozuk") == "e" and (k, "d3") in yakalama]
    gecerli = [k for k in bozuk if liste[k]["tur"] != "ogretmen"]
    bulundu = {y: {k: yakalama.get((k, y), False) for k in bozuk} for y in YONTEMLER}
    print("Kayit: %d, elle denenen: %d, gecerli hata: %d (ogretmenin: %d ayri)" % (len(liste), len(elle), len(gecerli), len(bozuk) - len(gecerli)))
    print("\n== Ana sonuc (ogretmen hatalari haric)")
    _tablo(liste, gecerli, bulundu)
    ogr = [k for k in bozuk if liste[k]["tur"] == "ogretmen"]
    if ogr:
        print("\n== Ogretmenin hatalari (ayri; kucuk ornek, yalniz yonu gosterir)")
        _tablo(liste, ogr, bulundu)
    p = {}
    for a, b in (("d1", "d2"), ("d1", "d3"), ("d2", "d3")):
        yalniz_a = sum(bulundu[a][k] and not bulundu[b][k] for k in gecerli)
        yalniz_b = sum(bulundu[b][k] and not bulundu[a][k] for k in gecerli)
        p["%s-%s" % (a, b)] = mcnemar(yalniz_a, yalniz_b)
        print("\n%s yalniz: %d, %s yalniz: %d" % (a, yalniz_a, b, yalniz_b), end="")
    print("\nMcNemar (Holm):", {k: round(v, 4) for k, v in holm(p).items()})
    for y1, y2 in (("d1", "d3"), ("d2", "d3"), ("d1", "d2")):
        x = sum(bulundu[y1][k] or bulundu[y2][k] for k in gecerli)
        print("%s+%s birlikte: %d/%d" % (y1, y2, x, len(gecerli)))

    ortam = [k for k in gecerli if liste[k]["tur"] in ("dosya_arac", "yonerge", "servis")]
    d3 = [k for k in ortam if bulundu["d3"][k]]
    if d3:
        print("\nH1: D3'un yakaladigi ortam hatalarinda D2: %d/%d (%%%.0f; esik %%60)" % (sum(bulundu["d2"][k] for k in d3), len(d3), 100 * sum(bulundu["d2"][k] for k in d3) / len(d3)))
    kod = [k for k in gecerli if liste[k]["tur"] in ("mantik", "kod_mutant")]
    mut = [k for k in gecerli if liste[k]["tur"] == "kod_mutant"]
    print("H2: kod hatalarinda D1 %d/%d, D3 %d/%d" % (sum(bulundu["d1"][k] for k in kod), len(kod), sum(bulundu["d3"][k] for k in kod), len(kod)))
    print("    plan sonrasi ek cozumleme, yalniz mutantlar: D1 %d/%d, D3 %d/%d" % (sum(bulundu["d1"][k] for k in mut), len(mut), sum(bulundu["d3"][k] for k in mut), len(mut)))

    y1 = sum(bulundu["d1"][k] and not bulundu["d3"][k] for k in kod)
    y3 = sum(bulundu["d3"][k] and not bulundu["d1"][k] for k in kod)
    print("    kod hatalarinda McNemar D1-D3: yalniz D1 %d, yalniz D3 %d, p=%.4f" % (y1, y3, mcnemar(y1, y3)))

    yanlis = {}
    for r in _oku("temiz.csv"):
        t = yanlis.setdefault(r["yontem"], [0, 0])
        t[1] += 1
        t[0] += r["gecti"] == "0"
    print("\nH3, temiz gorevlerde yanlis alarm:", {y: "%d/%d (ust sinir %%%.0f)" % (v[0], v[1], 100 * wilson(*v)[1]) for y, v in yanlis.items()})
    saglam = [k for k in liste if liste[k]["tur"] == "saglam" and k in elle]
    print("Elle deneme denetimi: hatasiz gorevlerden %d/%d'ine 'bozuk' denmis" % (sum(elle[k]["bozuk"] == "e" for k in saglam), len(saglam)))
    esdeger = [k for k in liste if liste[k]["tur"] != "saglam" and elle.get(k, {}).get("bozuk") == "h" and (k, "d3") in yakalama]
    print("Elle 'saglam' denilen hatalarda alarm:", {y: "%d/%d" % (sum(yakalama.get((k, y), False) for k in esdeger), len(esdeger)) for y in YONTEMLER})
    ariza = [r for r in satirlar if r.get("durum") in ("sure_doldu", "coktu")]
    if ariza:
        print("\nSure dolan/coken kosu: %d (yukarida yakalama sayildi). Sayilmazsa:" % len(ariza),
              {y: "%d/%d" % (sum(kesin.get((k, y), False) for k in gecerli), len(gecerli)) for y in YONTEMLER})


def ogretmen():
    """Ogretmen, yontemleri gormeden hata ekler (hazirla'dan ONCE). Ogrenci bu sirada ekrana bakmaz."""
    dosya = BURASI / "ogretmen_hatalari.json"
    liste = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else []
    print("Kayitli hata: %d. Gorevler: %s" % (len(liste), ", ".join(H.GOREVLER)))
    while True:
        gorev = input("\nGorev (bitirmek icin bos birak): ").strip()
        if not gorev:
            break
        if gorev not in H.GOREVLER:
            print("Listeden yaz.")
            continue
        g = json.loads(H.gorev_dosyasi(TABAN, gorev).read_text(encoding="utf-8"))
        print("Senaryo:", g["senaryo"]["tr"])
        ipucu = (g.get("zorluklar", {}).get("orta", {}).get("ipucu") or g["ipucu"])["tr"]
        print("Ipucu  :", ipucu)
        tur = input("Neyi bozacaksin? 1=ipucu 2=senaryo 3=sistem komutu : ").strip()
        try:
            if tur in ("1", "2"):
                alan = "ipucu" if tur == "1" else "senaryo"
                eski = input("Degisecek parca (aynen kopyala): ")
                yeni = input("Yerine ne yazilsin: ")
                h = {"gorevler": [gorev], "agac": [alan, gorev, eski, yeni]}
                shutil.rmtree(CALISMA, ignore_errors=True)
                shutil.copytree(TABAN, CALISMA, symlinks=True)
                H.agaca_uygula(CALISMA, h)                       # parca metinde yoksa burada durur
            elif tur == "3":
                uygula = input("Bozan komut (sudo yazmadan), orn: mv /usr/share/nmap/nmap-services /tmp/x : ").split()
                geri = input("Geri alan komut: ").split()
                if not uygula or not geri:
                    raise ValueError("iki komut da gerekli")
                h = {"gorevler": [gorev], "sistem": ["ozel", [uygula], [geri]]}
            else:
                continue
        except (ValueError, KeyError) as e:
            print("Eklenemedi:", e)
            continue
        h["aciklama"] = "ogretmen: " + input("Kisa aciklama (ogrenci gormeyecek): ")
        liste.append(h)
        dosya.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Eklendi. Toplam %d." % len(liste))


def main(argv):
    komut = argv[0] if argv else ""
    if komut == "analiz":
        analiz()
        return 0
    if komut == "ogretmen":
        ogretmen()
        if LISTE_DOSYASI.exists():
            print("Simdi 'hazirla' calistirin: yalniz yeni hatalar listenin sonuna eklenir.")
        return 0
    if komut in ("dene", "otomatik", "temiz", "hazirla") and not (canli_mi() or os.environ.get("CANLI_DEGIL") == "evet"):
        print("Bu komut yalniz canli (USB/ISO) oturumda calisir.")
        return 2
    if komut == "hazirla":
        hazirla()
    elif komut == "dene" and len(argv) == 2:
        dene(argv[1])
    elif komut == "otomatik":
        otomatik(yine_de="--yine-de" in argv)
    elif komut == "temiz":
        temiz()
    elif komut == "geri-al":
        geri_al()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
