#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deneyi yoneten arac. Yalniz CANLI oturumda calisir (sistemi degistirir, her seyi geri alir).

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
    if GERI.exists():
        for komut in json.loads(GERI.read_text()):
            subprocess.run(["sudo", *komut], capture_output=True, timeout=120)
        GERI.unlink()
        print("Sistem eski haline getirildi.")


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


def hata_listesi():
    if not LISTE_DOSYASI.exists():
        sys.exit("Once: python3 deney.py hazirla")
    return json.loads(LISTE_DOSYASI.read_text(encoding="utf-8"))


def hazirla():
    import random
    liste = H.sabit_hatalar() + H.mutantlar(TABAN)
    ogretmen = BURASI / "ogretmen_hatalari.json"
    if ogretmen.exists():
        for h in json.loads(ogretmen.read_text(encoding="utf-8")):
            h.setdefault("aciklama", "ogretmen hatasi")
            h["tur"] = "ogretmen"
            liste.append(h)
    for h in liste:                       # agac degisikligi gercekten uygulanabiliyor mu
        if "agac" in h:
            shutil.rmtree(CALISMA, ignore_errors=True)
            shutil.copytree(TABAN, CALISMA, symlinks=True)
            H.agaca_uygula(CALISMA, h)
    random.Random(H.TOHUM).shuffle(liste)
    sozluk = {"H%02d" % (i + 1): h for i, h in enumerate(liste)}
    SONUC.mkdir(parents=True, exist_ok=True)
    LISTE_DOSYASI.write_text(json.dumps(sozluk, ensure_ascii=False, indent=1), encoding="utf-8")
    print("%d hata hazir (H01-H%02d). Ogretmen hatasi: %d" % (len(liste), len(liste), sum(h["tur"] == "ogretmen" for h in liste)))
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
    gorevler = h["gorevler"] if len(h["gorevler"]) == 1 else [None]
    with Hata(h) as kok:
        gorev = gorevler[0]
        if gorev is None:
            print("Bu hata birden cok gorevi etkiliyor:", ", ".join(h["gorevler"]))
            gorev = input("Hangisini deneyeceksin? ").strip() or h["gorevler"][0]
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
        if gorev == "ufw-01":
            for geri in (["sudo", "ufw", "delete", "deny", "9001"], ["sudo", "ufw", "--force", "disable"]):
                subprocess.run(geri, capture_output=True)
    bozuk = ""
    while bozuk not in ("e", "h"):
        bozuk = input("Bu gorev BOZUK mu? (e/h) ").strip().lower()
    neden = input("Hangi kural? a=ipucu calismiyor b=cevap denetimi c=senaryo yanlis : ").strip() if bozuk == "e" else ""
    notu = input("Kisa not: ").strip()
    _yaz("elle.csv", {"kimlik": kimlik, "gorev": gorev, "bozuk": bozuk, "kural": neden, "sure": sure, "not": notu})
    print("Kaydedildi (%d sn). Sistem eski halinde." % sure)


def _yontem(kok, yontem, gorev=None, sure=900):
    ortam = dict(os.environ, KOK=str(kok), TESTLER=str(kok / "tests_eski"), PYTHONDONTWRITEBYTECODE="1")
    komut = [sys.executable, str(kok / "arastirma" / "yontemler.py"), yontem] + ([gorev] if gorev else [])
    t = time.time()
    try:
        r = subprocess.run(komut, capture_output=True, text=True, errors="replace", timeout=sure, env=ortam, cwd=str(kok))
        for satir in reversed(r.stdout.splitlines()):
            if satir.startswith("{"):
                return json.loads(satir)
        return {"gecti": False, "sure": time.time() - t, "ayrinti": "cikti yok: " + r.stderr[-300:]}
    except subprocess.TimeoutExpired:
        return {"gecti": False, "sure": sure, "ayrinti": "sure doldu"}


def _olc(dosya, kimlik, kok, gorevler, yontemler=("d1", "d2", "d3")):
    for y in yontemler:
        for g in ([None] if y == "d1" else gorevler):
            s = _yontem(kok, y, g)
            _yaz(dosya, {"kimlik": kimlik, "yontem": y, "gorev": g or "", "gecti": int(bool(s["gecti"])),
                         "sure": round(float(s["sure"]), 1), "ayrinti": str(s.get("ayrinti", ""))[:200]})
            print("  %s %s %s: %s" % (kimlik, y, g or "", "gecti" if s["gecti"] else "YAKALADI"), flush=True)


def otomatik():
    liste, bitti = hata_listesi(), {r["kimlik"] for r in _oku("otomatik_bitti.csv")}
    for i, (kimlik, h) in enumerate(sorted(liste.items()), 1):
        if kimlik in bitti:
            continue
        print("[%d/%d] %s" % (i, len(liste), kimlik), flush=True)
        try:
            with Hata(h) as kok:
                _olc("otomatik.csv", kimlik, kok, h["gorevler"])
            _yaz("otomatik_bitti.csv", {"kimlik": kimlik, "durum": "tamam"})
        except (OSError, ValueError, subprocess.SubprocessError) as hata:
            _yaz("otomatik_bitti.csv", {"kimlik": kimlik, "durum": "uygulanamadi: %s" % hata})
            print("  uygulanamadi:", hata)
    print("Otomatik kosu bitti:", SONUC)


def temiz(tekrar=11):
    geri_al()
    shutil.rmtree(CALISMA, ignore_errors=True)
    shutil.copytree(TABAN, CALISMA, symlinks=True)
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


def analiz():
    liste = hata_listesi()
    elle = {r["kimlik"]: r for r in _oku("elle.csv")}
    yakalama = {}
    for r in _oku("otomatik.csv"):
        yakalama.setdefault((r["kimlik"], r["yontem"]), []).append(r["gecti"] == "0")
    gecerli = [k for k in liste if elle.get(k, {}).get("bozuk") == "e" and (k, "d3") in yakalama]
    print("Hata: %d, elle denenen: %d, gercek bozukluk (gecerli): %d" % (len(liste), len(elle), len(gecerli)))
    bulundu = {y: {k: any(yakalama.get((k, y), [])) for k in gecerli} for y in ("d1", "d2", "d3")}
    turler = sorted({liste[k]["tur"] for k in gecerli})
    print("\n%-12s %4s %s" % ("tur", "n", "  ".join("%-22s" % y for y in ("d1", "d2", "d3"))))
    for tur in turler + ["HEPSI"]:
        ks = [k for k in gecerli if tur in ("HEPSI", liste[k]["tur"])]
        hucre = []
        for y in ("d1", "d2", "d3"):
            x = sum(bulundu[y][k] for k in ks)
            a, u = wilson(x, len(ks))
            hucre.append("%3d/%-3d %%%3.0f [%2.0f-%3.0f]" % (x, len(ks), 100 * x / len(ks) if ks else 0, 100 * a, 100 * u))
        print("%-12s %4d %s" % (tur, len(ks), "  ".join("%-22s" % h for h in hucre)))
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
    yanlis = {}
    for r in _oku("temiz.csv"):
        t = yanlis.setdefault(r["yontem"], [0, 0])
        t[1] += 1
        t[0] += r["gecti"] == "0"
    esdeger = [k for k in liste if elle.get(k, {}).get("bozuk") == "h" and (k, "d3") in yakalama]
    print("\nTemiz gorevlerde yanlis alarm:", {y: "%d/%d" % tuple(v) for y, v in yanlis.items()})
    print("Elle 'saglam' denilen hatalarda alarm:", {y: "%d/%d" % (sum(any(yakalama.get((k, y), [])) for k in esdeger), len(esdeger)) for y in ("d1", "d2", "d3")})
    ortam = [k for k in gecerli if liste[k]["tur"] in ("dosya_arac", "yonerge", "servis")]
    d3 = [k for k in ortam if bulundu["d3"][k]]
    if d3:
        print("\nH1: D3'un yakaladigi ortam hatalarinda D2: %d/%d (%%%.0f; esik %%60)" % (sum(bulundu["d2"][k] for k in d3), len(d3), 100 * sum(bulundu["d2"][k] for k in d3) / len(d3)))
    kod = [k for k in gecerli if liste[k]["tur"] in ("mantik", "kod_mutant")]
    print("H2: kod hatalarinda D1 %d/%d, D3 %d/%d" % (sum(bulundu["d1"][k] for k in kod), len(kod), sum(bulundu["d3"][k] for k in kod), len(kod)))


def main(argv):
    komut = argv[0] if argv else ""
    if komut == "analiz":
        analiz()
        return 0
    if komut in ("dene", "otomatik", "temiz", "hazirla") and not (canli_mi() or os.environ.get("CANLI_DEGIL") == "evet"):
        print("Bu komut yalniz canli (USB/ISO) oturumda calisir.")
        return 2
    if komut == "hazirla":
        hazirla()
    elif komut == "dene" and len(argv) == 2:
        dene(argv[1])
    elif komut == "otomatik":
        otomatik()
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
