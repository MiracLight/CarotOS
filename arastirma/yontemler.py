#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Uc sinama yontemi. Deneyden ONCE dondurulur (commit), hatalar sonra uretilir.

  D1 birim   : duzeltmelerden onceki Poligon test dosyalari (TESTLER klasoru)
  D2 statik  : ipucundaki komutlar kurulu mu, anilan dosyalar okunuyor mu, port gorev ayariyla ayni mi
  D3 cozucu  : ipucunu ogrencinin gordugu gibi calistirir; cevap ciktida var mi (ya da gorevin kendi denetimi)

Kullanim:  python3 yontemler.py d2|d3 <gorev> ...   |   python3 yontemler.py d1
Sinanan kod agaci: KOK ortam degiskeni (varsayilan: bu dosyanin iki ust klasoru).
D3 gorevlerin bazilari sistemi degistirir (ufw): yalniz CANLI (USB/ISO) oturumda calisir.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(os.environ.get("KOK") or Path(__file__).resolve().parents[1])
POLIGON = KOK / "config/includes.chroot/opt/carotos/poligon"
GOREVLER = ("nmap-01", "tshark-01", "hydra-01", "john-01", "sqlmap-01", "ufw-01", "fail2ban-01")
ZORLUK = "orta"
# Normal kullanicinin PATH'inde sbin yoktur; sudo ile calisan komutlar sbin'i de gorur
OGRENCI_PATH = os.environ.get("OGRENCI_PATH", "/usr/local/bin:/usr/bin:/bin")
ROOT_PATH = os.environ.get("ROOT_PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin")
# Ipucunda bir satirin "komut" sayilmasi icin ilk sozcugu
KOMUTLAR = ("sudo", "nmap", "tshark", "hydra", "john", "sqlmap", "ufw", "fail2ban-client", "nc", "curl",
            "echo", "xxd", "strings", "file", "zcat", "tar", "grep")


def istemci(gorev):
    """Ogrenci uygulamasinin kendi motoru: gorevi yukler, sahte hedefi baslatir. Ag istegi yapmaz."""
    sys.path.insert(0, str(POLIGON.parent / "ortak"))
    sys.path.insert(0, str(POLIGON))
    import ogrenci_istemci as oi
    c = oi.PoligonIstemci("", "AAAA", "x", "deney")
    c.zorluk = ZORLUK
    c.gorevi_yukle(gorev)
    c.gorevi_baslat("tr")
    return c


def ekrandaki_ipucu(c):
    """Ogrencinin ekranda gordugu ipucu (arayuzle ayni doldurma)."""
    ip = str(c.aktif_ipucu("tr") or c.gorev["ipucu"]["tr"])
    port, gercek = c.gorev.get("hedef", {}).get("port"), c.gercek_port
    if port and gercek and port != gercek:      # port doluysa arayuz ipucuna gercek portu yazar
        ip = ip.replace(str(port), str(gercek))
    return c.metni_doldur(ip)


def komutlar(ipucu):
    """D2 ve D3 ayni kurali kullanir: satir (ya da satirdaki ': ' sonrasi) komut adiyla basliyorsa komuttur;
    iki bosluktan sonraki '(aciklama)' atilir."""
    sonuc = []
    for satir in ipucu.splitlines():
        satir = re.split(r"\s{2,}\(", satir.strip())[0].strip()
        for aday in (satir, satir.split(": ", 1)[-1].strip()):
            if aday and aday.split()[0] in KOMUTLAR:
                sonuc.append(aday)
                break
    return sonuc


def _boru_parcalari(komut):
    """'a x | b y' -> [['a','x'], ['b','y']]; tirnak icindeki '|' bolunmez."""
    soz = shlex.shlex(komut, posix=True, punctuation_chars=True)
    soz.whitespace_split = True
    parcalar = [[]]
    for s in soz:
        if s == "|":
            parcalar.append([])
        else:
            parcalar[-1].append(s)
    return [p for p in parcalar if p]


# ---------------------------------------------------------------- D2
def d2_statik(gorev):
    c = istemci(gorev)
    try:
        sorunlar, liste = [], komutlar(ekrandaki_ipucu(c))
        if not liste:
            sorunlar.append("ipucunda komut yok")
        for komut in liste:
            for parcalar in _boru_parcalari(komut):
                yol = OGRENCI_PATH
                if parcalar[0] == "sudo":
                    parcalar, yol = parcalar[1:], ROOT_PATH
                if not shutil.which(parcalar[0], path=yol):
                    sorunlar.append("komut bulunamadi: " + parcalar[0])
                for arg in parcalar[1:]:
                    deger = arg.split("=", 1)[-1]
                    if deger.startswith("/") and not os.access(deger, os.R_OK):
                        sorunlar.append("dosya yok ya da okunamiyor: " + deger)
        port = c.gercek_port or c.gorev["hedef"].get("port")
        if port and not re.search(r"(?<!\d)%d(?!\d)" % port, " ".join(liste)):
            sorunlar.append("ipucunda gorevin portu (%d) yok" % port)
        return not sorunlar, "; ".join(sorunlar)
    finally:
        c.gorevi_durdur()


# ---------------------------------------------------------------- D3
def _calistir(komut, ev, sure):
    """Komutu kabukta, ogrenci gibi calistirir ('y/n' sorusuna y); sure dolarsa butun alt surecler kapanir."""
    ortam = {"PATH": OGRENCI_PATH, "HOME": ev, "LANG": "C.UTF-8", "TERM": "dumb"}
    p = subprocess.Popen(["bash", "-c", komut], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, env=ortam, cwd=ev, text=True, errors="replace",
                         start_new_session=True)
    try:
        return p.communicate("y\n", timeout=sure)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        return p.communicate()[0] + "\n[SURE DOLDU]"


def d3_cozucu(gorev, sure=240):
    c = istemci(gorev)
    ev = tempfile.mkdtemp(prefix="deney-")
    try:
        cikti = "\n".join(_calistir(k, ev, sure) for k in komutlar(ekrandaki_ipucu(c)))
        yontem = c.gorev["flag_uretimi"]["yontem"]
        if yontem == "savunma_hedefi":
            ok, mesaj = c.ufw_kuralini_dogrula("")
        elif yontem == "sistem_kontrolu":
            ok, mesaj = c.fail2ban_durumunu_dogrula("")
        else:
            # cevap ciktida aynen gorunmeli (cozme/donusturme yok) ve gorev onu kabul etmeli
            cevap = str(c._dogru_cevap)
            ok = bool(re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(cevap), cikti)) and c.cevabi_kontrol_et(cevap)
            mesaj = "" if ok else "cevap ciktida yok ya da kabul edilmedi"
        return ok, ("" if ok else mesaj + " | " + cikti.strip()[-300:])
    finally:
        c.gorevi_durdur()
        shutil.rmtree(ev, ignore_errors=True)
        if gorev == "ufw-01":        # kurali geri al, duvari kapat (baslangic hali)
            for geri in (["sudo", "ufw", "delete", "deny", "9001"], ["sudo", "ufw", "--force", "disable"]):
                subprocess.run(geri, capture_output=True, timeout=30)


# ---------------------------------------------------------------- D1
def d1_birim(sure=600):
    """TESTLER klasorundeki (duzeltme oncesi) test dosyalarini KOK/tests_eski altinda calistirir."""
    testler = os.environ.get("TESTLER") or str(KOK / "tests_eski")
    # yalniz sinanan gorevleri ilgilendiren dosyalar (Poligon ve CTF); HARIC: temiz tabanda zaten kirilanlar
    haric = set(filter(None, os.environ.get("HARIC", "").split(",")))
    dosyalar = glob.glob(os.path.join(testler, "test_poligon*.py")) + glob.glob(os.path.join(testler, "test_ctf*.py"))
    kalan = []
    for dosya in sorted(d for d in dosyalar if os.path.basename(d) not in haric):
        try:
            r = subprocess.run([sys.executable, "-B", dosya], capture_output=True, text=True, timeout=sure,
                               cwd=str(KOK), errors="replace")
            if r.returncode != 0:
                adlar = re.findall(r"^(?:FAIL|ERROR): (\S+)", r.stderr, re.M)
                kalan.append("%s(%s)" % (os.path.basename(dosya), ",".join(adlar[:3]) or r.returncode))
        except subprocess.TimeoutExpired:
            kalan.append(os.path.basename(dosya) + "(sure doldu)")
    return not kalan, "; ".join(kalan)


def canli_mi():
    try:
        with open("/proc/cmdline") as f:
            return "boot=live" in f.read()
    except OSError:
        return False


def main(argv):
    if not argv or argv[0] not in ("d1", "d2", "d3"):
        print(__doc__)
        return 2
    if argv[0] == "d3" and not (canli_mi() or os.environ.get("CANLI_DEGIL") == "evet"):
        print("D3 yalniz canli oturumda calisir (sistem ayarlarini degistirir).")
        return 2
    isler = [None] if argv[0] == "d1" else (argv[1:] or GOREVLER)
    for gorev in isler:
        t = time.time()
        ok, ayrinti = d1_birim() if gorev is None else {"d2": d2_statik, "d3": d3_cozucu}[argv[0]](gorev)
        print(json.dumps({"yontem": argv[0], "gorev": gorev, "gecti": ok, "sure": round(time.time() - t, 1),
                          "ayrinti": ayrinti}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
