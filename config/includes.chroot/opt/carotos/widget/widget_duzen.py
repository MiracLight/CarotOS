# -*- coding: utf-8 -*-
"""Masaustu widget'lari: yerlesim izgarasi ve ayar dosyasi (GTK'siz, yalniz standart kutuphane).

Izgara: calisma alani sabit hucrelere bolunur; widget konum ve boyutlari hucre cinsindendir.

Ayar dosyasi: ~/.config/carotos/widgetlar.json
    {"surum": 2, "widgetlar": [{"id","tur","hucre":[sutun,satir,gen,yuk],"sabit","ayar":{...}}], "onayli_aglar": [...]}

Kurallar (veri kaybini onlemek icin):
  - Okunamayan (bozuk) dosya silinmez: "widgetlar.json.bozuk-<zaman>" olarak saklanir, bos duzenle devam edilir.
  - Bu surumun tanimadigi turler oldugu gibi korunur ve geri yazilir.
  - Yazma atomiktir (gecici dosya + os.replace).
  - "hucre" kullanicinin SECTIGI yerdir. Ekran kuculdugunde widget baska yerde GOSTERILIR ama secim degismez;
    ekran eski haline donunce widget yerine doner.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time

SURUM = 2

HUCRE_HEDEF = (96, 100)     # hedef hucre boyutu (px); gercek boyut alani tam dolduracak sekilde ayarlanir
HUCRE_ARALIK = 12           # hucreler (ve widget'lar) arasi bosluk
IZGARA_KENAR = 16           # calisma alani kenarindan bosluk
REF_HUCRE = (100, 102)      # onizleme icin temsili hucre
HUCRE_SINIRI = 200          # ayar dosyasindaki sayilar icin akil siniri
DOCK_PAYI = 56              # yer ayirmayan alt dock'un (plank, 44 px simge) gorunen yuksekligi

KIMLIK = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
ARAYUZ = re.compile(r"^[A-Za-z0-9._@:-]{1,16}$")
ONAYLI_AG = re.compile(r"^[0-9a-fA-F.:]{2,45}/\d{1,3}$")


def hucre_piksel(cw, ch, hucre=REF_HUCRE, aralik=HUCRE_ARALIK):
    """Hucre sayisindan piksel boyutu (onizleme icin)."""
    return (int(round(cw * hucre[0] + (cw - 1) * aralik)), int(round(ch * hucre[1] + (ch - 1) * aralik)))


def kesisir(p, q):
    """(sutun, satir, gen, yuk) dikdortgenleri ortak hucre paylasiyor mu?"""
    return not (p[0] + p[2] <= q[0] or q[0] + q[2] <= p[0] or p[1] + p[3] <= q[1] or q[1] + q[3] <= p[1])


def dock_payi(ekran, alan, docklar):
    """Alt kenarda yer ayirmayan genis bir dock varsa kartlarin altta birakacagi pay (px), yoksa 0.
    ekran ve alan monitorun (x, y, gen, yuk) dikdortgeni ve calisma alani; docklar DOCK turu pencereler.
    Kartlar ekranin alt kenarina hic degmedigi icin bu olcuye takilmaz."""
    x, y, w, h = ekran
    alt = y + h
    if alan[1] + alan[3] < alt:        # bir panel ya da dock alttan zaten yer ayirmis
        return 0
    for dx, dy, dw, dh in docklar:
        if dy + dh >= alt and dw >= w // 2 and dh <= h // 4 and dx < x + w and dx + dw > x:
            return min(dh, DOCK_PAYI)
    return 0


class Izgara:
    """Calisma alanini (panel haric) sabit hucrelere boler. alt_pay (plank) satir sayisini degistirmez,
    yalniz hucreleri kisaltir: dock acilip kapaninca kartlar yer degistirmez."""

    def __init__(self, x, y, w, h, alt_pay=0):
        k, a = IZGARA_KENAR, HUCRE_ARALIK
        self.alan = (int(x), int(y), int(w), int(h))
        iw, ih = max(1, w - 2 * k), max(1, h - 2 * k)
        self.sutun = max(1, int((iw + a) // (HUCRE_HEDEF[0] + a)))
        self.satir = max(1, int((ih + a) // (HUCRE_HEDEF[1] + a)))
        self.alt_pay = int(alt_pay)
        ih = max(1, ih - self.alt_pay)
        self.hw = max(1.0, (iw - (self.sutun - 1) * a) / float(self.sutun))
        self.hh = max(1.0, (ih - (self.satir - 1) * a) / float(self.satir))
        self.x0, self.y0, self.a = x + k, y + k, a

    def dikdortgen(self, c, r, cw, ch):
        """Hucre dikdortgeni -> ekran pikseli (x, y, w, h)."""
        x = int(round(self.x0 + c * (self.hw + self.a)))
        y = int(round(self.y0 + r * (self.hh + self.a)))
        x1 = int(round(self.x0 + (c + cw) * (self.hw + self.a) - self.a))
        y1 = int(round(self.y0 + (r + ch) * (self.hh + self.a) - self.a))
        return (x, y, max(1, x1 - x), max(1, y1 - y))

    def sinirla(self, c, r, cw, ch):
        cw = max(1, min(int(cw), self.sutun))
        ch = max(1, min(int(ch), self.satir))
        c = max(0, min(int(c), self.sutun - cw))
        r = max(0, min(int(r), self.satir - ch))
        return (c, r, cw, ch)

    def hucreye(self, x, y):
        """Ekran pikseli -> en yakin hucre (sutun, satir)."""
        return (int(round((x - self.x0) / (self.hw + self.a))), int(round((y - self.y0) / (self.hh + self.a))))

    def boyuta(self, w, h):
        """Piksel boyutu -> en yakin hucre sayisi."""
        return (max(1, int(round((w + self.a) / (self.hw + self.a)))),
                max(1, int(round((h + self.a) / (self.hh + self.a)))))

    def bos_mu(self, h, dolu):
        c, r, cw, ch = h
        if c < 0 or r < 0 or c + cw > self.sutun or r + ch > self.satir:
            return False
        return not any(kesisir(h, d) for d in dolu)

    def en_yakin_bos(self, h, dolu):
        """h boyutunda, dolu hucrelerle kesismeyen ve h'nin konumuna en yakin yer (yoksa None)."""
        c0, r0, cw, ch = self.sinirla(*h)
        en, en_d = None, None
        for c in range(0, self.sutun - cw + 1):
            for r in range(0, self.satir - ch + 1):
                a = (c, r, cw, ch)
                if any(kesisir(a, d) for d in dolu):
                    continue
                d = (c - c0) ** 2 + (r - r0) ** 2
                if en_d is None or d < en_d:
                    en, en_d = a, d
        return en

    def bos_yer(self, cw, ch, dolu):
        """Sag ustten baslayarak (masaustu simgeleri solda durur) ilk bos yer; yoksa None."""
        cw, ch = min(cw, self.sutun), min(ch, self.satir)
        for c in range(self.sutun - cw, -1, -1):
            for r in range(0, self.satir - ch + 1):
                if self.bos_mu((c, r, cw, ch), dolu):
                    return (c, r, cw, ch)
        return None

    def yerlesim(self, istenen):
        """[(hucre, en_kucuk), ...] -> gosterilecek hucreler. Secilen yer bos ise aynen kalir; degilse en yakin
        bos yer, o da yoksa en kucuk boyutla, o da yoksa (ekran cok kucuk) sinirlanmis yerinde."""
        dolu, sonuc = [], []
        for h, (mw, mh) in istenen:
            aday = self.sinirla(h[0], h[1], max(mw, h[2]), max(mh, h[3]))
            if not self.bos_mu(aday, dolu):
                aday = (self.en_yakin_bos(aday, dolu)
                        or self.en_yakin_bos(self.sinirla(h[0], h[1], mw, mh), dolu) or aday)
            dolu.append(aday)
            sonuc.append(aday)
        return sonuc


# ---------------------------------------------------------------------------
# Ayar dosyasi
# ---------------------------------------------------------------------------

def ayar_yolu():
    kok = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(kok, "carotos", "widgetlar.json")


def _tam(v):
    return isinstance(v, int) and not isinstance(v, bool)


def deger_temizle(alan, deger):
    """Tek bir ayar degerini semaya gore dogrular; gecersizse varsayilan. alan: (anahtar, tur, etiket, secenek, vars)"""
    _anahtar, tur, _etiket, secenek, varsayilan = alan
    if tur == "acik":
        return deger if isinstance(deger, bool) else varsayilan
    if tur == "kaydir":
        if isinstance(deger, (int, float)) and not isinstance(deger, bool) and secenek[0] <= deger <= secenek[1]:
            return float(deger)
        return varsayilan
    if tur == "arayuz":
        return deger if isinstance(deger, str) and ARAYUZ.match(deger) else varsayilan
    for k, _ad in secenek:
        if type(deger) is type(k) and deger == k:
            return deger
    return varsayilan


def kayit_temizle(kayit, semalar):
    """Bir widget kaydini dogrular. Bilinmeyen tur ise kayit AYNEN doner (korunur). Gecersizse None.
    semalar: {tur: {"alanlar": [...], "min_hucre": (w,h), "hucre": (w,h)}}"""
    if not isinstance(kayit, dict) or not isinstance(kayit.get("tur"), str):
        return None
    sema = semalar.get(kayit["tur"])
    if sema is None:
        return kayit
    temiz = {"tur": kayit["tur"]}
    kimlik = kayit.get("id")
    if isinstance(kimlik, str) and KIMLIK.match(kimlik):
        temiz["id"] = kimlik
    h = kayit.get("hucre")
    mw, mh = sema["min_hucre"]
    if isinstance(h, list) and len(h) == 4 and all(_tam(v) and 0 <= v <= HUCRE_SINIRI for v in h):
        temiz["hucre"] = [h[0], h[1], max(mw, h[2]), max(mh, h[3])]
    else:
        temiz["hucre"] = [0, 0] + list(sema["hucre"])
    temiz["sabit"] = kayit.get("sabit") if isinstance(kayit.get("sabit"), bool) else True
    ayar = kayit.get("ayar") if isinstance(kayit.get("ayar"), dict) else {}
    temiz["ayar"] = {a[0]: deger_temizle(a, ayar.get(a[0], a[4])) for a in sema["alanlar"]}
    return temiz


def bos_kimlik(mevcut):
    i = 1
    while "w%d" % i in mevcut:
        i += 1
    return "w%d" % i


def oku(semalar, yol=None):
    """(kayitlar, onayli_aglar, bozuk_yedek_yolu|None). Kayitlarin kimlikleri benzersizdir."""
    yol = yol or ayar_yolu()
    try:
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
        if not isinstance(veri, dict) or not isinstance(veri.get("widgetlar", []), list):
            raise ValueError("beklenmeyen yapi")
    except FileNotFoundError:
        return [], [], None
    except (OSError, ValueError, UnicodeError):
        yedek = "%s.bozuk-%d" % (yol, int(time.time()))
        try:
            os.replace(yol, yedek)
        except OSError:
            yedek = None
        return [], [], yedek
    kayitlar, kimlikler = [], set()
    for ham in veri.get("widgetlar", []):
        k = kayit_temizle(ham, semalar)
        if k is None:
            continue
        if k["tur"] in semalar:
            if k.get("id") is None or k["id"] in kimlikler:
                k["id"] = bos_kimlik(kimlikler)
            kimlikler.add(k["id"])
        kayitlar.append(k)
    aglar = veri.get("onayli_aglar")
    aglar = [a for a in aglar if isinstance(a, str) and ONAYLI_AG.match(a)] if isinstance(aglar, list) else []
    return kayitlar, aglar[:64], None


def yaz(kayitlar, onayli_aglar, yol=None):
    yol = yol or ayar_yolu()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    fd, gecici = tempfile.mkstemp(prefix=".widgetlar-", suffix=".tmp", dir=os.path.dirname(yol))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"surum": SURUM, "widgetlar": kayitlar, "onayli_aglar": list(onayli_aglar)}, f,
                      ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
    finally:
        if os.path.exists(gecici):
            os.remove(gecici)


def tur_sayilari(semalar, yol=None):
    """{tur: kac tane} (Magaza icin; dosyayi degistirmez)."""
    yol = yol or ayar_yolu()
    try:
        with open(yol, encoding="utf-8") as f:
            liste = json.load(f).get("widgetlar", [])
        sonuc = {}
        for k in liste:
            if isinstance(k, dict) and k.get("tur") in semalar:
                sonuc[k["tur"]] = sonuc.get(k["tur"], 0) + 1
        return sonuc
    except (OSError, ValueError, AttributeError, TypeError):
        return {}
