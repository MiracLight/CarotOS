# -*- coding: utf-8 -*-
"""Masaustu widget'lari: cairo + Pango cizimi (GTK penceresi acmaz; Magaza onizlemesi de kullanir).

Her tur icin ciz_<tur>(t: Tuval, veri: Toplayici.son/gecmis) vardir. Renkler CarotOS grafit temasindan
(ortak/tema.py) gelir; kart "koyu" ya da "acik" cizilir. Metinler {"tr","en"} sozlukleridir, diger diller
ortak/diller'den okunur.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import sys
import time

import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

_UST = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ORTAK = os.path.join(_UST, "ortak")
if _ORTAK not in sys.path:
    sys.path.insert(1, _ORTAK)
try:
    import dil as _dil
except ImportError:          # ortak modul yoksa yalniz tr/en
    _dil = None
try:
    from tema import ZEMINLER, DURUM
except (ImportError, ValueError):
    ZEMINLER = {"dark": {"zemin": "#14161d", "kart": "#1f2330", "kart2": "#262b3a", "cizgi": "#2e3446",
                         "yazi": "#e8e9f0", "soluk": "#8d93a8", "silik": "#5b6278"},
                "light": {"zemin": "#f2f3f7", "kart": "#ffffff", "kart2": "#eef0f6", "cizgi": "#d8dbe5",
                          "yazi": "#1b1e29", "soluk": "#5b6177", "silik": "#9298ad"}}
    DURUM = {"dark": {"kirmizi": "#e5534b", "sari": "#e3b341", "yesil": "#3fb950", "turuncu": "#ff8a3d"},
             "light": {"kirmizi": "#d1453e", "sari": "#b8862b", "yesil": "#2f8a3e", "turuncu": "#e8711f"}}


# ---------------------------------------------------------------------------
# Dil
# ---------------------------------------------------------------------------

def sistem_dili_sec():
    """Karsilama Sihirbazi'nda secilen dil; yoksa sistem dili."""
    kod = None
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    try:
        with open(os.path.join(cfg, "carotos-welcome", "settings.json"), encoding="utf-8") as f:
            kod = json.load(f).get("lang")
    except (OSError, ValueError, AttributeError):
        pass
    if _dil is not None:
        return _dil.gecerli(kod) if isinstance(kod, str) and kod else _dil.varsayilan_dil()
    if kod in ("tr", "en"):
        return kod
    return "tr" if (os.environ.get("LC_ALL") or os.environ.get("LANG") or "").lower().startswith("tr") else "en"


DIL = sistem_dili_sec()


def T(s):
    """{'tr':..,'en':..} ya da duz metin -> etkin dil."""
    if isinstance(s, dict):
        if _dil is not None:
            return _dil.metin(s, DIL)
        return s.get(DIL) or s.get("en") or next(iter(s.values()), "")
    return s


# ---------------------------------------------------------------------------
# Bicimleme
# ---------------------------------------------------------------------------

VIRGULLU = ("tr", "de", "ru", "es", "pt", "fr")
SURE_BIRIM = {"tr": (" g", " sa", " dk"), "en": ("d", "h", "m"), "de": (" T", " Std", " Min"),
              "ru": (" д", " ч", " мин"), "es": (" d", " h", " min"), "pt": (" d", " h", " min"),
              "fr": (" j", " h", " min"), "ar": (" ي", " س", " د"), "ja": ("日", "時間", "分"),
              "zh": ("天", "小时", "分"), "hi": (" दिन", " घं", " मि")}


def buyuk(m):
    return (m.replace("i", "İ") if DIL == "tr" else m).upper()


def sayi(x, basamak=1):
    s = ("%." + str(basamak) + "f") % x
    return s.replace(".", ",") if DIL in VIRGULLU else s


def yuzde(oran):
    v = str(int(round(oran * 100)))
    return "%" + v if DIL == "tr" else v + "%"


def adet(n, tekil, cogul):
    """'1 device' / '3 devices' (Turkce ve coguluyla ayni dillerde fark gorunmez)."""
    return "%d %s" % (n, T(tekil if n == 1 else cogul))


def bayt(n, hiz=False):
    birimler = ("B", "KB", "MB", "GB", "TB")
    i, n = 0, float(n or 0)
    while n >= 1024 and i < len(birimler) - 1:
        n /= 1024.0
        i += 1
    return sayi(n, 0 if (i == 0 or n >= 100) else 1) + " " + birimler[i] + ("/s" if hiz else "")


def sure(sn):
    sn = int(sn or 0)
    g, sn = divmod(sn, 86400)
    s, sn = divmod(sn, 3600)
    d = sn // 60
    bg, bs, bd = SURE_BIRIM.get(DIL, SURE_BIRIM["en"])
    return ("%d%s " % (g, bg) if g else "") + ("%d%s " % (s, bs) if s or g else "") + "%d%s" % (d, bd)


def _b(metin):
    return metin.split()


AYLAR = {
    "tr": _b("Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık"),
    "en": _b("January February March April May June July August September October November December"),
    "de": _b("Januar Februar März April Mai Juni Juli August September Oktober November Dezember"),
    "ru": _b("Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь"),
    "es": _b("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"),
    "pt": _b("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro"),
    "fr": _b("janvier février mars avril mai juin juillet août septembre octobre novembre décembre"),
    "ar": _b("يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر"),
    "ja": ["%d月" % i for i in range(1, 13)],
    "zh": ["%d月" % i for i in range(1, 13)],
    "hi": _b("जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर"),
}
AYLAR_RU_TARIH = _b("января февраля марта апреля мая июня июля августа сентября октября ноября декабря")
GUNLER_UZUN = {
    "tr": _b("Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar"),
    "en": _b("Monday Tuesday Wednesday Thursday Friday Saturday Sunday"),
    "de": _b("Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag"),
    "ru": _b("понедельник вторник среда четверг пятница суббота воскресенье"),
    "es": _b("lunes martes miércoles jueves viernes sábado domingo"),
    "pt": _b("segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo"),
    "fr": _b("lundi mardi mercredi jeudi vendredi samedi dimanche"),
    "ar": _b("الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد"),
    "ja": _b("月曜日 火曜日 水曜日 木曜日 金曜日 土曜日 日曜日"),
    "zh": _b("星期一 星期二 星期三 星期四 星期五 星期六 星期日"),
    "hi": _b("सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार"),
}
GUNLER_KISA = {
    "tr": _b("Pt Sa Ça Pe Cu Ct Pz"), "en": _b("Mo Tu We Th Fr Sa Su"), "de": _b("Mo Di Mi Do Fr Sa So"),
    "ru": _b("Пн Вт Ср Чт Пт Сб Вс"), "es": _b("L M X J V S D"), "pt": _b("S T Q Q S S D"),
    "fr": _b("L M M J V S D"), "ar": _b("ن ث ر خ ج س ح"), "ja": _b("月 火 水 木 金 土 日"),
    "zh": _b("一 二 三 四 五 六 日"), "hi": _b("सो मं बु गु शु श र"),
}


def _tablo(tablo):
    return tablo.get(DIL) or tablo["en"]


def tarih_metni(yil, ay, gun, hg):
    """Uzun tarih, dilin kendi sirasiyla. hg: 0 = Pazartesi."""
    g, a = _tablo(GUNLER_UZUN)[hg], _tablo(AYLAR)[ay - 1]
    if DIL == "de":
        return "%s, %d. %s %d" % (g, gun, a, yil)
    if DIL == "ru":
        return "%s, %d %s %d" % (g[0].upper() + g[1:], gun, AYLAR_RU_TARIH[ay - 1], yil)
    if DIL in ("es", "pt"):
        return "%s, %d de %s de %d" % (g[0].upper() + g[1:], gun, a, yil)
    if DIL == "fr":
        return "%s %s %s %d" % (g[0].upper() + g[1:], "1er" if gun == 1 else gun, a, yil)
    if DIL == "ar":
        return "%s، %d %s %d" % (g, gun, a, yil)
    if DIL in ("ja", "zh"):
        return "%d年%s%d日 %s" % (yil, a, gun, g)
    if DIL in ("tr", "hi"):
        return "%d %s %d, %s" % (gun, a, yil, g) if DIL == "tr" else "%s, %d %s %d" % (g, gun, a, yil)
    return "%s, %s %d %d" % (g, a, gun, yil)


def ay_basligi(yil, ay):
    a = _tablo(AYLAR)[ay - 1]
    if DIL in ("ja", "zh"):
        return "%d年%s" % (yil, a)
    return "%s %d" % (a[0].upper() + a[1:], yil)


# ---------------------------------------------------------------------------
# Tuval: renkler ve cizim yardimcilari
# ---------------------------------------------------------------------------

VURGULAR = {
    "turuncu": "#ff8a3d", "mavi": "#5aa9e6", "yesil": "#3fb950", "camgobegi": "#3ec7c0", "mor": "#8b7fd6",
    "pembe": "#d16ba5",
}
VURGU_ADLARI = {"turuncu": {"tr": "Turuncu", "en": "Orange"}, "mavi": {"tr": "Mavi", "en": "Blue"},
                "yesil": {"tr": "Yeşil", "en": "Green"}, "camgobegi": {"tr": "Camgöbeği", "en": "Cyan"},
                "mor": {"tr": "Mor", "en": "Purple"}, "pembe": {"tr": "Pembe", "en": "Pink"}}
UST = 40                 # baslik seridi yuksekligi
KOSE = 14
YAZI_AILESI = "Sans"
MONO_AILESI = "Monospace"


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def yuvarlak(cr, x, y, w, h, r):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


class Tuval:
    """Bir kartin cizim baglami: cairo, boyut, ayar ve palet."""

    def __init__(self, cr, w, h, ayar):
        self.cr, self.w, self.h, self.ayar = cr, w, h, ayar or {}
        acik = self.ayar.get("gorunum") == "acik"
        z, d = ZEMINLER["light" if acik else "dark"], DURUM["light" if acik else "dark"]
        self.zemin = rgb(z["kart"])
        self.cizgi = rgb(z["cizgi"])
        self.yazi_r = rgb(z["yazi"])
        self.soluk = rgb(z["soluk"])
        self.silik = rgb(z["silik"]) if acik else (0.45, 0.48, 0.60)     # koyu kartta okunur ton
        self.yesil, self.sari, self.kirmizi = rgb(d["yesil"]), rgb(d["sari"]), rgb(d["kirmizi"])
        self.turuncu = rgb(d["turuncu"])
        self.vurgu = rgb(VURGULAR.get(self.ayar.get("vurgu"), VURGULAR["turuncu"]))
        self.ters = (0.0, 0.0, 0.0) if acik else (1.0, 1.0, 1.0)       # cubuk zemini icin

    # -- temel -----------------------------------------------------------------
    def renk(self, r, alfa=1.0):
        self.cr.set_source_rgba(r[0], r[1], r[2], alfa)

    def yaz(self, metin, x, y, boyut=11, renk=None, kalin=False, hiza="sol", genislik=None, mono=False,
            alfa=1.0, satir=1, ciz=True):
        """Pango yazisi; y = ust kenar. (genislik, yukseklik) dondurur. satir > 1: sarilir."""
        lay = PangoCairo.create_layout(self.cr)
        fd = Pango.FontDescription()
        fd.set_family(MONO_AILESI if mono else YAZI_AILESI)
        fd.set_absolute_size(boyut * Pango.SCALE)
        if kalin:
            fd.set_weight(Pango.Weight.BOLD if kalin is True else kalin)
        lay.set_font_description(fd)
        lay.set_text(str(metin), -1)
        if genislik is not None:
            lay.set_width(int(max(1, genislik) * Pango.SCALE))
            lay.set_ellipsize(Pango.EllipsizeMode.END)
            if satir > 1:
                lay.set_wrap(Pango.WrapMode.WORD_CHAR)
                lay.set_height(-satir)
        gw, gh = lay.get_pixel_size()
        if hiza == "sag":
            if genislik is None:
                x -= gw
            else:
                lay.set_alignment(Pango.Alignment.RIGHT)
                x -= genislik
        elif hiza == "orta":
            if genislik is None:
                x -= gw / 2.0
            else:
                lay.set_alignment(Pango.Alignment.CENTER)
                x -= genislik / 2.0
        if ciz:
            self.renk(renk or self.yazi_r, alfa)
            self.cr.move_to(x, y)
            PangoCairo.show_layout(self.cr, lay)
        return gw, gh

    def nokta(self, x, y, r, renk):
        self.cr.new_path()
        self.cr.arc(x, y, r, 0, 2 * math.pi)
        self.renk(renk)
        self.cr.fill()

    def hap(self, x, y, w, h, renk, alfa=1.0):
        yuvarlak(self.cr, x, y, w, h, h / 2.0)
        self.renk(renk, alfa)
        self.cr.fill()

    def cubuk(self, x, y, w, h, oran, renk, zemin_alfa=0.12):
        oran = max(0.0, min(1.0, oran or 0.0))
        self.hap(x, y, w, h, self.ters, zemin_alfa)
        if oran > 0:
            self.hap(x, y, max(h, w * oran), h, renk)

    def grafik(self, x, y, w, h, degerler, renk, maks=None, dolgu=True, kalinlik=1.6, gecmis=60):
        d = list(degerler)
        if len(d) < 2 or h <= 0 or w <= 0:
            return
        m = maks if maks else max(max(d), 1e-9)
        adim = w / float(gecmis - 1)
        bas = x + w - adim * (len(d) - 1)
        cr = self.cr
        cr.save()
        cr.rectangle(x, y - 1, w, h + 2)
        cr.clip()
        cr.new_path()
        for i, v in enumerate(d):
            py = y + h - (max(0.0, min(v, m)) / m) * h
            (cr.move_to if i == 0 else cr.line_to)(bas + i * adim, py)
        if dolgu:
            yol = cr.copy_path()
            cr.line_to(bas + (len(d) - 1) * adim, y + h)
            cr.line_to(bas, y + h)
            cr.close_path()
            self.renk(renk, 0.16)
            cr.fill()
            cr.append_path(yol)
        self.renk(renk)
        cr.set_line_width(kalinlik)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
        cr.restore()

    def halka(self, cx, cy, r, oran, renk, kalinlik=9):
        oran = max(0.0, min(1.0, oran or 0.0))
        cr = self.cr
        cr.set_line_width(kalinlik)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.new_path()
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        self.renk(self.ters, 0.10)
        cr.stroke()
        if oran > 0.002:
            cr.new_path()
            cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * oran)
            self.renk(renk)
            cr.stroke()

    def kart(self, baslik=None, alt=None):
        """Kart zemini + baslik. Icerigin basladigi y'yi dondurur."""
        alfa = float(self.ayar.get("saydamlik", 0.86))
        cr = self.cr
        cr.new_path()
        yuvarlak(cr, 0.5, 0.5, self.w - 1, self.h - 1, KOSE)
        self.renk(self.zemin, alfa)
        cr.fill_preserve()
        self.renk(self.cizgi, 0.9)
        cr.set_line_width(1)
        cr.stroke()
        if baslik is None or not self.ayar.get("baslik", True):
            return 14
        self.nokta(18, 20, 3.4, self.vurgu)
        sag = 0
        if alt:
            sag, _ = self.yaz(alt, self.w - 42, 13, 10, self.silik, hiza="sag")
        self.yaz(buyuk(baslik), 28, 13, 10.5, self.soluk, kalin=Pango.Weight.SEMIBOLD,
                 genislik=self.w - 28 - 46 - sag)
        return UST

    def mesaj(self, ust, metin, renk=None):
        _g, gh = self.yaz(metin, self.w / 2.0, 0, 11, genislik=self.w - 32, hiza="orta", satir=4, ciz=False)
        self.yaz(metin, self.w / 2.0, ust + max(4, (self.h - ust - gh) / 2.0 - 4), 11, renk or self.soluk,
                 genislik=self.w - 32, hiza="orta", satir=4)

    def fazlasi(self, n):
        if n > 0:
            self.yaz("+%d" % n, self.w - 16, self.h - 19, 9.5, self.silik, hiza="sag")


def sicaklik_rengi(t, c):
    return t.yesil if c < 60 else (t.sari if c < 80 else t.kirmizi)


def oran_rengi(t, o):
    return t.vurgu if o < 0.70 else (t.sari if o < 0.88 else t.kirmizi)


# ---------------------------------------------------------------------------
# Widget cizimleri: ciz(t: Tuval, v: Toplayici)
# ---------------------------------------------------------------------------

def ciz_sistem(t, v):
    c = v.son.get("cpu") or {"toplam": 0, "cekirdekler": []}
    b = v.son.get("bellek")
    y = v.son.get("yuk") or {"yuk": [0, 0, 0], "acik": 0}
    ust = t.kart(T({"tr": "Sistem", "en": "System"}), sure(y.get("acik", 0)))
    gw = t.w - 32
    t.yaz(T({"tr": "İşlemci", "en": "CPU"}), 16, ust, 11, t.soluk)
    t.yaz(yuzde(c["toplam"]), t.w - 16, ust - 4, 17, kalin=True, hiza="sag")
    gh = max(20, int((t.h - ust - 110) * 0.55))
    t.grafik(16, ust + 22, gw, gh, v.gecmis["cpu"], t.vurgu, maks=1.0)
    yy = ust + 30 + gh
    ck = c["cekirdekler"] or [0] * 4
    aralik = 3 if len(ck) > 16 else 4
    cw = max(2.0, (gw - aralik * (len(ck) - 1)) / float(len(ck)))
    for i, o in enumerate(ck[:int((gw + aralik) // (cw + aralik))]):
        x = 16 + i * (cw + aralik)
        yuvarlak(t.cr, x, yy, cw, 18, 3)
        t.renk(t.ters, 0.10)
        t.cr.fill()
        if o > 0.01:
            yuvarlak(t.cr, x, yy + 18 * (1 - o), cw, 18 * o, 3)
            t.renk(oran_rengi(t, o))
            t.cr.fill()
    yy += 30
    if b and yy + 26 < t.h:
        t.yaz(T({"tr": "Bellek", "en": "Memory"}), 16, yy, 11, t.soluk)
        t.yaz("%s / %s" % (bayt(b["kullanilan"]), bayt(b["toplam"])), t.w - 16, yy, 11,
              kalin=Pango.Weight.SEMIBOLD, hiza="sag")
        t.cubuk(16, yy + 19, gw, 6, b["oran"], oran_rengi(t, b["oran"]))
        yy += 34
    if yy + 14 < t.h:
        t.yaz(T({"tr": "Yük", "en": "Load"}) + "  " + "  ".join(sayi(x, 2) for x in y["yuk"]), 16, yy, 10.5,
              t.silik)


def ciz_bellek(t, v):
    b = v.son.get("bellek") or {"toplam": 1, "kullanilan": 0, "gercek": 0, "onbellek": 0,
                                "swap_toplam": 0, "swap_kul": 0, "oran": 0}
    ust = t.kart(T({"tr": "Bellek", "en": "Memory"}))
    r = max(20, min((t.h - ust - 18) / 2.0, t.w * 0.19))
    cx, cy = 16 + r + 4, ust + (t.h - ust - 10) / 2.0
    t.halka(cx, cy, r - 6, b["oran"], oran_rengi(t, b["oran"]), kalinlik=max(7, r * 0.17))
    t.yaz(yuzde(b["oran"]), cx, cy - r * 0.34, max(13, r * 0.40), kalin=True, hiza="orta")
    t.yaz(T({"tr": "kullanımda", "en": "in use"}), cx, cy + r * 0.16, 10, t.soluk, hiza="orta")
    x = cx + r + 16
    gw = t.w - x - 16
    satirlar = [(T({"tr": "Kullanılan", "en": "Used"}), bayt(b["kullanilan"]), t.yazi_r),
                (T({"tr": "Uygulamalar", "en": "Apps"}), bayt(b["gercek"]), t.vurgu),
                (T({"tr": "Önbellek", "en": "Cache"}), bayt(b["onbellek"]), t.soluk),
                (T({"tr": "Toplam", "en": "Total"}), bayt(b["toplam"]), t.soluk)]
    if b["swap_toplam"]:
        satirlar.append(("zram", bayt(b["swap_kul"]), t.soluk))
    adim = max(15, min(23, (t.h - ust - 48) / float(len(satirlar))))
    yy = ust + 2
    for ad, deger, renk in satirlar:
        t.yaz(ad, x, yy, 11, t.silik, genislik=gw * 0.62)
        t.yaz(deger, x + gw, yy, 11, renk, hiza="sag", kalin=Pango.Weight.SEMIBOLD)
        yy += adim
    if t.h - yy > 20:
        t.grafik(x, yy + 4, gw, t.h - yy - 16, v.gecmis["bellek"], t.vurgu, maks=1.0)


def ciz_sicaklik(t, v):
    from widget_veri import SICAKLIK_ADLARI
    s = v.son.get("sicaklik") or []
    f = t.ayar.get("birim") == "F"

    def d(c):
        return "%d°F" % round(c * 9 / 5 + 32) if f else "%d°C" % round(c)
    maks = max((x["c"] for x in s), default=0)
    ust = t.kart(T({"tr": "Sıcaklık", "en": "Temperature"}), d(maks) if s else None)
    if not s:
        t.mesaj(ust, T({"tr": "Sıcaklık algılayıcısı bulunamadı (sanal makinelerde olmaz).",
                        "en": "No temperature sensors found (virtual machines have none)."}))
        return
    gw = t.w - 32
    kalan = t.h - ust - 14
    if kalan - len(s) * 26 > 50:
        gh = min(54, kalan - len(s) * 26 - 12)
        t.grafik(16, ust, gw, gh, v.gecmis["isi_maks"], sicaklik_rengi(t, maks), maks=100.0)
        ust += gh + 12
    satir_h = min(28, max(18, (t.h - ust - 10) / float(len(s))))
    for i, x in enumerate(s):
        yy = ust + i * satir_h
        if yy + 14 > t.h - 6:
            t.fazlasi(len(s) - i)
            break
        ad = SICAKLIK_ADLARI.get(x["anahtar"])
        t.yaz(T(ad) if ad else x["anahtar"], 16, yy, 11, t.soluk, genislik=gw * 0.46)
        t.cubuk(16 + gw * 0.48, yy + 6, gw * 0.33, 5, x["c"] / 100.0, sicaklik_rengi(t, x["c"]))
        t.yaz(d(x["c"]), 16 + gw, yy, 11.5, hiza="sag", kalin=Pango.Weight.SEMIBOLD)


def _cift_deger(t, ust, sol_ad, sol_deger, sag_ad, sag_deger, sol_renk=None, sag_renk=None):
    yari = (t.w - 32) / 2.0
    t.yaz(sol_ad, 16, ust, 10.5, t.soluk, genislik=yari - 4)
    t.yaz(sol_deger, 16, ust + 16, 16, sol_renk or t.yazi_r, kalin=True, genislik=yari - 4)
    t.yaz(sag_ad, 16 + yari, ust, 10.5, t.soluk, genislik=yari)
    t.yaz(sag_deger, 16 + yari, ust + 16, 16, sag_renk or t.turuncu, kalin=True, genislik=yari)


def ciz_ag_hiz(t, v):
    secim = t.ayar.get("arayuz", "otomatik")
    a = (v.son.get("ag:" + secim) if secim != "otomatik" else None) or v.son.get("ag") or \
        {"arayuz": "-", "rx": 0, "tx": 0, "rx_top": 0, "tx_top": 0, "ip": None}
    ust = t.kart(T({"tr": "Ağ trafiği", "en": "Network traffic"}), a["arayuz"])
    _cift_deger(t, ust, "↓ " + T({"tr": "İndirme", "en": "Down"}), bayt(a["rx"], True),
                "↑ " + T({"tr": "Yükleme", "en": "Up"}), bayt(a["tx"], True), t.vurgu)
    gy = ust + 46
    gh = t.h - gy - 30
    if gh > 16:
        rx, tx = v.gecmis["rx:" + a["arayuz"]], v.gecmis["tx:" + a["arayuz"]]
        m = max(max(rx, default=0), max(tx, default=0), 1024)
        t.grafik(16, gy, t.w - 32, gh, rx, t.vurgu, maks=m)
        t.grafik(16, gy, t.w - 32, gh, tx, t.turuncu, maks=m, dolgu=False, kalinlik=1.3)
        t.yaz(bayt(m, True), t.w - 16, gy - 2, 9, t.silik, hiza="sag")
    durum = a["ip"] or T({"tr": "bağlı değil", "en": "not connected"})
    t.yaz("%s   ·   ↓ %s  ↑ %s" % (durum, bayt(a["rx_top"]), bayt(a["tx_top"])), 16, t.h - 23, 10, t.silik,
          genislik=t.w - 32)


def ciz_disk(t, v):
    d = v.son.get("disk") or {"oku": 0, "yaz": 0, "baglar": [], "diskler": []}
    ust = t.kart(T({"tr": "Disk", "en": "Disk"}), ", ".join(d["diskler"][:2]) or None)
    _cift_deger(t, ust, T({"tr": "Okuma", "en": "Read"}), bayt(d["oku"], True),
                T({"tr": "Yazma", "en": "Write"}), bayt(d["yaz"], True))
    gy = ust + 44
    gh = t.h - gy - 30 * len(d["baglar"]) - 16
    gw = t.w - 32
    if gh > 14:
        m = max(max(v.gecmis["d_oku"], default=0), max(v.gecmis["d_yaz"], default=0), 64 * 1024)
        t.grafik(16, gy, gw, gh, v.gecmis["d_oku"], t.vurgu, maks=m)
        t.grafik(16, gy, gw, gh, v.gecmis["d_yaz"], t.turuncu, maks=m, dolgu=False, kalinlik=1.3)
        gy += gh + 10
    for b in d["baglar"]:
        if gy + 22 > t.h:
            break
        t.yaz(b["ad"], 16, gy, 10.5, t.soluk, genislik=gw * 0.45)
        t.yaz("%s / %s" % (bayt(b["kullanilan"]), bayt(b["toplam"])), 16 + gw, gy, 10.5, hiza="sag")
        t.cubuk(16, gy + 17, gw, 5, b["oran"], oran_rengi(t, b["oran"]))
        gy += 30


def tara_dugmesi(w, h):
    dw, dh = 116, 26
    return w - 16 - dw, h - 12 - dh, dw, dh


def ciz_ag_cihaz(t, v):
    liste = v.son.get("cihaz") or []
    alt = T({"tr": "taranıyor…", "en": "scanning…"}) if v.tarama_suruyor else \
        adet(len(liste), {"tr": "cihaz", "en": "device"}, {"tr": "cihaz", "en": "devices"})
    ust = t.kart(T({"tr": "Ağdaki cihazlar", "en": "Devices on network"}), alt)
    gw = t.w - 32
    dx, dy, dw, dh = tara_dugmesi(t.w, t.h)
    t.hap(dx, dy, dw, dh, t.vurgu, 0.10 if v.tarama_suruyor else 0.24)
    t.yaz(T({"tr": "Taranıyor…", "en": "Scanning…"}) if v.tarama_suruyor else
          T({"tr": "Ağı tara", "en": "Scan network"}), dx + dw / 2.0, dy + 5, 10.5, hiza="orta",
          kalin=Pango.Weight.SEMIBOLD, genislik=dw - 8)
    kendi = (v.son.get("ag") or {}).get("ip")
    if kendi:
        t.yaz(T({"tr": "Bu cihaz:", "en": "This device:"}) + " " + kendi, 16, dy + 6, 10, t.silik,
              genislik=gw - dw - 8)
    if not liste:
        t.mesaj(ust, T({"tr": "Henüz cihaz görülmedi. “Ağı tara” ile arayın.",
                        "en": "No devices seen yet. Use “Scan network”."}))
        return
    satir_h = 34
    sig = max(0, int((dy - ust - 4) // satir_h))
    for i, g in enumerate(liste[:sig]):
        yy = ust + i * satir_h
        t.nokta(20, yy + 9, 3.5, t.sari if g.get("gecit") else
                (t.yesil if g.get("durum") == "REACHABLE" else t.soluk))
        rastgele = T({"tr": "Rastgele MAC", "en": "Random MAC"}) if g.get("rastgele") else ""
        ad = g.get("ad") or g.get("uretici") or rastgele or T({"tr": "Bilinmeyen cihaz", "en": "Unknown device"})
        if g.get("gecit"):
            ad = T({"tr": "Ağ geçidi", "en": "Gateway"}) + " · " + ad
        t.yaz(ad, 30, yy, 11, genislik=gw * 0.6 - 14, kalin=Pango.Weight.MEDIUM)
        t.yaz(g["ip"], 16 + gw, yy, 11, t.vurgu, hiza="sag", mono=True)
        t.yaz(g.get("mac", ""), 30, yy + 16, 9.5, t.silik, mono=True)
        if g.get("ad") and (g.get("uretici") or rastgele):
            t.yaz(g.get("uretici") or rastgele, 16 + gw, yy + 16, 9.5, t.silik, hiza="sag", genislik=gw * 0.42)
    if len(liste) > sig:
        t.yaz("+%d" % (len(liste) - sig), 16 + gw, dy - 15, 9.5, t.silik, hiza="sag")


def ciz_saat(t, v, simdi=None):
    t.kart()
    simdi = simdi or time.localtime()
    saniye, tarih = t.ayar.get("saniye"), t.ayar.get("tarih", True)
    bicim = "%H:%M:%S" if saniye else "%H:%M"
    boyut = max(14, min((t.h - 22) / (1.75 if tarih else 1.25), t.w * (0.19 if saniye else 0.27)))
    tb = max(10, min(15, boyut * 0.26))
    toplam = boyut * 1.22 + (tb * 1.5 if tarih else 0)
    y0 = max(4, (t.h - 10 - toplam) / 2.0)
    t.yaz(time.strftime(bicim, simdi), t.w / 2.0, y0, boyut, kalin=Pango.Weight.SEMIBOLD, hiza="orta")
    if tarih:
        t.yaz(tarih_metni(simdi.tm_year, simdi.tm_mon, simdi.tm_mday, simdi.tm_wday), t.w / 2.0,
              y0 + boyut * 1.28, tb, t.soluk, hiza="orta", genislik=t.w - 24)
    t.hap(t.w / 2.0 - 18, t.h - 9, 36, 3, t.vurgu)


def _sinyal(t, x, y, oran, renk):
    dolu = 0 if oran <= 0 else min(4, int(math.ceil(oran * 4)))
    for i in range(4):
        bh = 4 + i * 3
        t.cr.rectangle(x + i * 4, y - bh, 3, bh)
        t.renk(renk if i < dolu else t.ters, 1.0 if i < dolu else 0.16)
        t.cr.fill()


def sifreleme_etiketi(t, g):
    """(etiket, renk) -- sifresiz ve WEP aglar kirmizi."""
    if not g:
        return T({"tr": "AÇIK", "en": "OPEN"}), t.kirmizi
    if "WPA3" in g:
        return "WPA3", t.yesil
    if "WPA2" in g:
        return "WPA2", t.soluk
    if "WEP" in g:
        return "WEP", t.kirmizi
    return g.split()[0], t.sari


def ciz_wifi(t, v):
    d = v.son.get("wifi") or {"bekle": True}
    liste = d.get("aglar") or []
    ust = t.kart(T({"tr": "Yakındaki Wi-Fi", "en": "Nearby Wi-Fi"}),
                 adet(len(liste), {"tr": "ağ", "en": "network"}, {"tr": "ağ", "en": "networks"}) if liste else None)
    if d.get("hata"):
        t.mesaj(ust, {"nmcli": T({"tr": "NetworkManager (nmcli) bulunamadı.", "en": "NetworkManager (nmcli) not found."}),
                      "zaman": T({"tr": "Tarama zaman aşımına uğradı.", "en": "Scan timed out."})}.get(
            d["hata"], T({"tr": "Wi-Fi aygıtı yok ya da kapalı.", "en": "No Wi-Fi device, or it is off."})))
        return
    if not liste:
        t.mesaj(ust, T({"tr": "Taranıyor…", "en": "Scanning…"}) if d.get("bekle") else
                T({"tr": "Ağ bulunamadı.", "en": "No networks found."}))
        return
    gw = t.w - 32
    for i, a in enumerate(liste):
        yy = ust + i * 25
        if yy + 18 > t.h - 8:
            t.fazlasi(len(liste) - i)
            break
        _sinyal(t, 16, yy + 15, a["sinyal"] / 100.0, t.sari if a["sinyal"] < 35 else (t.vurgu if a["bagli"] else t.soluk))
        t.yaz(a["ssid"] or T({"tr": "(gizli ağ)", "en": "(hidden)"}), 40, yy, 11, t.yazi_r if a["bagli"] else t.soluk,
              genislik=gw * 0.55 - 24, kalin=Pango.Weight.SEMIBOLD if a["bagli"] else False)
        et, er = sifreleme_etiketi(t, a["guvenlik"])
        t.yaz(et, 16 + gw * 0.80, yy + 1, 9.5, er, hiza="sag", kalin=True)
        t.yaz(yuzde(a["sinyal"] / 100.0), 16 + gw, yy, 10.5, t.silik, hiza="sag", mono=True)


def ciz_ping(t, v):
    p = v.son.get("ping") or {}
    hedef = t.ayar.get("hedef", "gecit")
    dis = hedef if hedef != "gecit" else None
    tur = ((p.get(dis) if dis else None) or p.get("gecit") or {}).get("yontem")
    ust = t.kart(T({"tr": "Gecikme", "en": "Latency"}), tur.upper() if tur else None)

    def deger(k):
        ms = (p.get(k) or {}).get("ms")
        return "%s ms" % sayi(ms, 1 if ms < 10 else 0) if ms is not None else "—"

    def renk(k, normal):
        if not p.get(k):
            return t.silik
        ms = p[k]["ms"]
        return t.kirmizi if ms is None else (normal if ms < 80 else (t.sari if ms < 200 else t.kirmizi))
    gecit_adi = T({"tr": "Ağ geçidi", "en": "Gateway"})
    if dis:
        _cift_deger(t, ust, gecit_adi, deger("gecit"), dis, deger(dis), renk("gecit", t.yazi_r), renk(dis, t.turuncu))
    else:
        t.yaz(gecit_adi, 16, ust, 10.5, t.soluk)
        t.yaz(deger("gecit"), 16, ust + 16, 18, renk("gecit", t.yazi_r), kalin=True)
    gy = ust + 48
    gh = t.h - gy - 28
    seri = [(v.gecmis["ping:gecit"], t.vurgu)] + ([(v.gecmis["ping:" + dis], t.turuncu)] if dis else [])
    if gh > 16:
        m = max([20.0] + [max(0, x) for s, _ in seri for x in s])
        for i, (s, r) in enumerate(seri):
            t.grafik(16, gy, t.w - 32, gh, [max(0, x) for x in s], r, maks=m, dolgu=not i, kalinlik=1.6 - 0.3 * i)
        t.yaz("%d ms" % m, t.w - 16, gy - 2, 9, t.silik, hiza="sag")
    olc = list(v.gecmis["ping:" + (dis or "gecit")])
    kayip = sum(1 for x in olc if x < 0) / float(len(olc)) if olc else 0.0
    adres = (p.get("gecit") or {}).get("adres") or T({"tr": "ağ geçidi yok", "en": "no gateway"})
    t.yaz("%s   ·   %s %s" % (adres, T({"tr": "kayıp", "en": "loss"}), yuzde(kayip)), 16, t.h - 22, 10,
          t.kirmizi if kayip >= 0.2 else t.silik, genislik=t.w - 32)


USB_SINIF_ADLARI = {"01": {"tr": "Ses", "en": "Audio"}, "02": {"tr": "Modem", "en": "Comms"},
                    "03": {"tr": "Klavye/Fare", "en": "HID"}, "06": {"tr": "Görüntü", "en": "Imaging"},
                    "07": {"tr": "Yazıcı", "en": "Printer"}, "08": {"tr": "Depolama", "en": "Storage"},
                    "09": {"tr": "Hub", "en": "Hub"}, "0a": {"tr": "Veri", "en": "Data"},
                    "0e": {"tr": "Kamera", "en": "Video"}, "e0": {"tr": "Kablosuz", "en": "Wireless"},
                    "ef": {"tr": "Çok işlevli", "en": "Misc"}, "ff": {"tr": "Üreticiye özel", "en": "Vendor"}}


def ciz_usb(t, v):
    liste = v.son.get("usb")
    if liste is not None and not t.ayar.get("hub", False):
        liste = [u for u in liste if not u["hub"]]
    ust = t.kart(T({"tr": "USB aygıtları", "en": "USB devices"}),
                 adet(len(liste), {"tr": "aygıt", "en": "device"}, {"tr": "aygıt", "en": "devices"}) if liste else None)
    if liste is None:
        t.mesaj(ust, T({"tr": "USB bilgisi okunamadı.", "en": "Cannot read USB information."}))
        return
    if not liste:
        t.mesaj(ust, T({"tr": "Takılı USB aygıtı yok.", "en": "No USB devices attached."}))
        return
    gw = t.w - 32
    for i, u in enumerate(liste):
        yy = ust + i * 34
        if yy + 28 > t.h - 6:
            t.fazlasi(len(liste) - i)
            break
        t.nokta(20, yy + 9, 3.5, t.sari if u["yeni"] else t.vurgu)
        t.yaz(u["urun"] or "%s:%s" % (u["vid"], u["pid"]), 30, yy, 11, genislik=gw * 0.68 - 14,
              kalin=Pango.Weight.MEDIUM)
        hiz = u["hiz"]
        surum = T({"tr": "YENİ", "en": "NEW"}) if u["yeni"] else \
            ("USB 3" if hiz >= 5000 else ("USB 2" if hiz >= 480 else ("USB 1.1" if hiz > 0 else "")))
        t.yaz(surum, 16 + gw, yy + 1, 9.5, t.sari if u["yeni"] else (t.vurgu if hiz >= 5000 else t.soluk),
              hiza="sag", kalin=True)
        sinif = USB_SINIF_ADLARI.get(u["sinif"])
        alt = "  ·  ".join(x for x in ("%s:%s" % (u["vid"], u["pid"]), u["uretici"], T(sinif) if sinif else "") if x)
        t.yaz(alt, 30, yy + 16, 9.5, t.silik, genislik=gw - 14)


def guvenlik_satirlari(t, s):
    """[(ad, deger, renk)] ve sorun puani."""
    sv = s.get("servis") or {}
    acik = {"tr": "Açık", "en": "On"}
    kapali = {"tr": "Kapalı", "en": "Off"}
    calisiyor = {"tr": "çalışıyor", "en": "running"}
    durdu = {"tr": "kapalı", "en": "stopped"}
    satirlar, sorun = [], 0
    if not s.get("bekle"):
        if s.get("ufw_kurulu"):
            ok = s.get("ufw_acik")
            satirlar.append((T({"tr": "Güvenlik duvarı (ufw)", "en": "Firewall (ufw)"}), T(acik if ok else kapali),
                             t.yesil if ok else t.kirmizi))
            sorun += 0 if ok else 2
        else:
            satirlar.append((T({"tr": "Güvenlik duvarı", "en": "Firewall"}), T({"tr": "kurulu değil", "en": "missing"}),
                             t.sari))
            sorun += 1
        if sv.get("ssh"):
            a = sv["ssh"] == "active"
            satirlar.append((T({"tr": "SSH sunucusu", "en": "SSH server"}), T(calisiyor if a else durdu),
                             t.sari if a else t.yesil))
        if sv.get("fail2ban"):
            a = sv["fail2ban"] == "active"
            satirlar.append(("Fail2ban", T(calisiyor if a else durdu), t.yesil if a else t.silik))
        if sv.get("carotpot"):
            a = sv["carotpot"] == "active"
            satirlar.append((T({"tr": "CarotPot (tuzak)", "en": "CarotPot (honeypot)"}),
                             T({"tr": "dinliyor", "en": "listening"} if a else durdu), t.sari if a else t.silik))
    ap = s.get("acik_port", 0)
    satirlar.append((T({"tr": "Ağa açık port", "en": "Ports open to network"}), str(ap),
                     t.yesil if ap == 0 else (t.sari if ap <= 2 else t.kirmizi)))
    sorun += 1 if ap > 2 else 0
    if not s.get("bekle"):
        b = s.get("basarisiz")
        satirlar.append((T({"tr": "Başarısız giriş (24 sa)", "en": "Failed logins (24 h)"}),
                         "—" if b is None else str(b),
                         t.silik if b is None else (t.yesil if b == 0 else (t.sari if b < 10 else t.kirmizi))))
        sorun += 1 if (b or 0) >= 10 else 0
    return satirlar, sorun


def ciz_guvenlik(t, v):
    s = v.son.get("guvenlik") or {"bekle": True}
    satirlar, sorun = guvenlik_satirlari(t, s)
    durum = None if s.get("bekle") else (T({"tr": "iyi", "en": "good"}) if sorun == 0 else
                                         (T({"tr": "dikkat", "en": "attention"}) if sorun < 3 else
                                          T({"tr": "riskli", "en": "at risk"})))
    ust = t.kart(T({"tr": "Güvenlik durumu", "en": "Security status"}), durum)
    gw = t.w - 32
    adim = max(16, min(26, (t.h - ust - 6) / float(max(1, len(satirlar)))))
    for i, (ad, deger, renk) in enumerate(satirlar):
        yy = ust + i * adim
        if yy + 14 > t.h - 4:
            break
        t.nokta(20, yy + 8, 3.2, renk)
        t.yaz(ad, 30, yy, 11, t.soluk, genislik=gw * 0.68 - 14)
        t.yaz(deger, 16 + gw, yy, 11, renk, hiza="sag", kalin=Pango.Weight.SEMIBOLD)
    if s.get("bekle"):
        t.yaz(T({"tr": "Denetleniyor…", "en": "Checking…"}), 16, t.h - 22, 10, t.silik)


def ciz_gpu(t, v):
    liste = v.son.get("gpu") or []
    ust = t.kart(T({"tr": "Ekran kartı", "en": "Graphics"}),
                 liste[0]["satici"] if liste and liste[0]["satici"] else None)
    if not liste:
        t.mesaj(ust, T({"tr": "Ekran kartı bilgisi bulunamadı.", "en": "No graphics information found."}))
        return
    gw = t.w - 32
    yy = ust
    for x in liste:
        if yy + 40 > t.h:
            break
        ad = x["tur"].upper() + (" · " + x["surucu"] if x["surucu"] else "")
        t.yaz(ad, 16, yy, 11, t.soluk, genislik=gw * 0.55)
        sag = []
        if x["yuk"] is not None:
            sag.append(yuzde(x["yuk"]))
        if x["cur_mhz"]:
            sag.append("%d MHz" % x["cur_mhz"])
        if x["isi"] is not None:
            sag.append("%d°C" % round(x["isi"]))
        t.yaz("  ·  ".join(sag) or "—", 16 + gw, yy, 11, hiza="sag", kalin=Pango.Weight.SEMIBOLD)
        if x["oran"] is None:
            t.yaz(T({"tr": "Bu sürücü yük bilgisi vermiyor.", "en": "This driver reports no load."}), 16, yy + 18,
                  10, t.silik, genislik=gw)
            yy += 38
            continue
        t.cubuk(16, yy + 19, gw, 6, x["oran"], oran_rengi(t, x["oran"]))
        yy += 32
        vk, vt = x.get("vram") or (None, None)
        if vk is not None and vt and yy + 16 < t.h:
            t.yaz("VRAM %s / %s" % (bayt(vk), bayt(vt)), 16, yy, 10, t.silik)
            yy += 16
    if len(liste) == 1 and t.h - yy > 30 and liste[0]["oran"] is not None:
        t.grafik(16, yy + 4, gw, t.h - yy - 16, v.gecmis["gpu:" + liste[0]["ad"]], t.vurgu, maks=1.0)


def ciz_bluetooth(t, v):
    d = v.son.get("bluetooth") or {"durum": "bekle"}
    ust = t.kart(T({"tr": "Bluetooth", "en": "Bluetooth"}),
                 T({"tr": "açık", "en": "on"}) if d.get("acik") else None)
    mesajlar = {"bekle": {"tr": "Denetleniyor…", "en": "Checking…"},
                "yok": {"tr": "Bluetooth bağdaştırıcısı yok.", "en": "No Bluetooth adapter."},
                "arac_yok": {"tr": "bluetoothctl bulunamadı (BlueZ kurulu değil).",
                             "en": "bluetoothctl not found (BlueZ is not installed)."}}
    if d["durum"] != "tamam":
        t.mesaj(ust, T(mesajlar.get(d["durum"], mesajlar["yok"])))
        return
    if d.get("engelli"):
        t.mesaj(ust, T({"tr": "Bluetooth kapatılmış (rfkill).", "en": "Bluetooth is blocked (rfkill)."}))
        return
    if not d.get("servis"):
        t.mesaj(ust, T({"tr": "Bluetooth servisi çalışmıyor.", "en": "The Bluetooth service is not running."}))
        return
    liste = [(a, True) for a in d["bagli"]] + [(a, False) for a in d["eslesmis"]]
    if not liste:
        t.mesaj(ust, T({"tr": "Eşleşmiş aygıt yok.", "en": "No paired devices."}) if d.get("acik") else
                T({"tr": "Bluetooth kapalı.", "en": "Bluetooth is off."}))
        return
    gw = t.w - 32
    for i, (a, bagli) in enumerate(liste):
        yy = ust + i * 34
        if yy + 28 > t.h - 6:
            t.fazlasi(len(liste) - i)
            break
        t.nokta(20, yy + 9, 3.5, t.vurgu if bagli else t.silik)
        t.yaz(a["ad"], 30, yy, 11, t.yazi_r if bagli else t.soluk, genislik=gw * 0.66 - 14,
              kalin=Pango.Weight.MEDIUM if bagli else False)
        t.yaz(T({"tr": "bağlı", "en": "connected"}) if bagli else T({"tr": "eşleşmiş", "en": "paired"}), 16 + gw,
              yy + 1, 10, t.vurgu if bagli else t.silik, hiza="sag")
        t.yaz(a["mac"], 30, yy + 16, 9.5, t.silik, mono=True)


def ciz_takvim(t, v, bugun=None):
    bugun = bugun or datetime.date.today()
    ilk_gun = 6 if t.ayar.get("hafta_basi") == "pazar" else 0
    ust = t.kart(ay_basligi(bugun.year, bugun.month))
    hn = bool(t.ayar.get("hafta_no"))
    sol = 14 + (22 if hn else 0)
    hw = (t.w - sol - 14) / 7.0
    kisa = _tablo(GUNLER_KISA)
    for i, g in enumerate(kisa[ilk_gun:] + kisa[:ilk_gun]):
        t.yaz(g, sol + hw * i + hw / 2.0, ust - 4, 9.5, t.sari if (i + ilk_gun) % 7 >= 5 else t.silik,
              hiza="orta", kalin=Pango.Weight.SEMIBOLD)
    bas = bugun.replace(day=1)
    gun0 = bas - datetime.timedelta(days=(bas.weekday() - ilk_gun) % 7)
    sh = (t.h - ust - 22) / 6.0
    boyut = max(8, min(13, sh * 0.55, hw * 0.42))
    for r in range(6):
        yy = ust + 14 + r * sh
        if hn:
            t.yaz(str((gun0 + datetime.timedelta(days=r * 7 + 3)).isocalendar()[1]), 24,
                  yy + sh / 2.0 - boyut * 0.62, max(8, boyut - 2), t.silik, hiza="orta")
        for c in range(7):
            gun = gun0 + datetime.timedelta(days=r * 7 + c)
            cx, cy = sol + hw * c + hw / 2.0, yy + sh / 2.0
            if gun == bugun:
                t.nokta(cx, cy, min(hw, sh) * 0.46, t.vurgu)
            if gun.month != bugun.month:
                renk, alfa = t.silik, 0.6
            else:
                renk, alfa = (t.zemin if gun == bugun else (t.sari if gun.weekday() >= 5 else t.yazi_r)), 1.0
            t.yaz(str(gun.day), cx, cy - boyut * 0.66, boyut, renk, hiza="orta", alfa=alfa, kalin=gun == bugun)


def ciz_sistem_bilgi(t, v):
    s = v.son.get("sistem_bilgi") or {}
    ust = t.kart(T({"tr": "Sistem bilgisi", "en": "System info"}), s.get("mimari"))
    gw = t.w - 32
    t.yaz(s.get("ana", ""), 16, ust - 4, 18, kalin=True, genislik=gw)
    satirlar = [(T({"tr": "Sistem", "en": "OS"}), s.get("os", "")),
                (T({"tr": "Çekirdek", "en": "Kernel"}), s.get("cekirdek", "")),
                (T({"tr": "Açık kalma", "en": "Uptime"}), sure(s.get("acik", 0))),
                ("IP", "%s  (%s)" % (s["ip"], s.get("arayuz", "")) if s.get("ip") else
                 T({"tr": "bağlı değil", "en": "offline"})),
                (T({"tr": "Donanım", "en": "Hardware"}), s.get("model", "")),
                (T({"tr": "İşlemci", "en": "CPU"}), s.get("islemci", "")),
                (T({"tr": "Bellek", "en": "Memory"}), "%s · %d %s" % (bayt(s.get("ram", 0)), s.get("cekirdek_sayisi", 1),
                                                                    T({"tr": "çekirdek", "en": "cores"}))),
                (T({"tr": "Kullanıcı", "en": "User"}), s.get("kullanici", ""))]
    yy = ust + 26
    for ad, deger in satirlar:
        if not deger:
            continue
        if yy + 15 > t.h - 4:
            break
        t.yaz(ad, 16, yy, 10.5, t.silik, genislik=gw * 0.3)
        t.yaz(deger, 16 + gw, yy, 10.5, hiza="sag", genislik=gw * 0.68)
        yy += 20


PORT_ADLARI = {22: "SSH", 53: "DNS", 67: "DHCP", 68: "DHCP", 80: "HTTP", 123: "NTP", 139: "SMB",
               443: "HTTPS", 445: "SMB", 631: "CUPS", 3389: "RDP", 5353: "mDNS", 5355: "LLMNR",
               8080: "HTTP-alt", 2222: "CarotPot", 2121: "CarotPot", 323: "chrony"}


def ciz_baglanti(t, v):
    b = v.son.get("baglanti") or {"dinleyen": [], "kurulu": 0}
    acik = sum(1 for d in b["dinleyen"] if d["herkese"] and not d.get("beklenen"))
    yerel = sum(1 for d in b["dinleyen"] if not d["herkese"])
    ust = t.kart(T({"tr": "Açık portlar", "en": "Open ports"}), "%d %s" % (b["kurulu"], T({"tr": "bağlantı", "en": "conn."})))
    gw = t.w - 32
    gs, _ = t.yaz(str(acik), 16, ust - 6, 26, t.yesil if acik == 0 else (t.sari if acik <= 2 else t.kirmizi), kalin=True)
    t.yaz(T({"tr": "dışarıya açık port", "en": "ports open to the network"}), 26 + gs, ust, 11, t.soluk,
          genislik=gw - gs - 10)
    t.yaz("%s %d" % (T({"tr": "yalnız bu cihaz:", "en": "local only:"}), yerel), 26 + gs, ust + 15,
          9.5, t.silik, genislik=gw - gs - 10)
    yy = ust + 40
    for i, d in enumerate(b["dinleyen"]):
        if yy + 16 > t.h - 8:
            t.fazlasi(len(b["dinleyen"]) - i)
            break
        t.hap(16, yy + 1, 40, 16, t.ters, 0.08)
        t.yaz(d["proto"].upper(), 36, yy + 2, 9, t.soluk, hiza="orta", kalin=True)
        t.yaz(str(d["port"]), 66, yy, 11.5, mono=True)
        t.yaz(PORT_ADLARI.get(d["port"], ""), 126, yy + 1, 10.5, t.silik, genislik=max(1, gw - 186))
        if d.get("beklenen"):
            etiket, renk = T({"tr": "beklenen", "en": "expected"}), t.silik
        elif d["herkese"]:
            etiket, renk = T({"tr": "ağa açık", "en": "network"}), t.kirmizi
        else:
            etiket, renk = T({"tr": "yerel", "en": "local"}), t.vurgu
        t.yaz(etiket, 16 + gw, yy + 1, 10, renk, hiza="sag")
        yy += 21


def ciz_surec(t, v):
    sirala = t.ayar.get("sirala", "cpu")
    liste = (v.son.get("surec") or {}).get(sirala) or []
    ust = t.kart(T({"tr": "İşlemler", "en": "Processes"}),
                 T({"tr": "İşlemci", "en": "CPU"}) if sirala == "cpu" else T({"tr": "Bellek", "en": "Memory"}))
    gw = t.w - 32
    for i, s in enumerate(liste):
        yy = ust + i * 26
        if yy + 20 > t.h - 4:
            break
        t.yaz(s["ad"], 16, yy, 11, genislik=gw * 0.46)
        t.yaz(yuzde(s["cpu"]), 16 + gw * 0.70, yy, 11, t.vurgu if sirala == "cpu" else t.soluk, hiza="sag", mono=True)
        t.yaz(bayt(s["rss"]), 16 + gw, yy, 11, t.vurgu if sirala == "bellek" else t.soluk, hiza="sag", mono=True)
        o = s["cpu"] if sirala == "cpu" else s["rss"] / float(max(1, liste[0]["rss"]))
        t.cubuk(16, yy + 17, gw, 3, o, t.vurgu, zemin_alfa=0.06)


def ciz_ag_bilgi(t, v):
    a = v.son.get("ag_bilgi") or {}
    ust = t.kart(T({"tr": "Ağ kimliği", "en": "Network identity"}), a.get("arayuz"))
    gw = t.w - 32
    t.yaz(a.get("ip") or T({"tr": "Bağlı değil", "en": "Offline"}), 16, ust - 5, 19,
          t.yazi_r if a.get("ip") else t.kirmizi, kalin=True, mono=True)
    if a.get("onek"):
        t.yaz("/%d" % a["onek"], 16 + gw, ust + 1, 11, t.silik, hiza="sag", mono=True)
    satirlar = [(T({"tr": "Cihaz adı", "en": "Hostname"}), a.get("ana_bilgisayar", ""), False),
                (T({"tr": "Ağ geçidi", "en": "Gateway"}), a.get("gecit") or "—", False),
                ("DNS", ", ".join(a.get("dns") or []) or "—", True),
                ("MAC", a.get("mac") or "—", True)]
    if a.get("ssid"):
        satirlar.insert(0, ("Wi-Fi", "%s  (%s)" % (a["ssid"], yuzde((a.get("sinyal") or 0) / 100.0)), False))
    yy = ust + 28
    for ad, deger, mono in satirlar:
        if yy + 15 > t.h - 4:
            break
        t.yaz(ad, 16, yy, 10.5, t.silik, genislik=gw * 0.34)
        t.yaz(deger, 16 + gw, yy, 11, hiza="sag", genislik=gw * 0.66, mono=mono)
        yy += 21


def ciz_pil(t, v):
    liste = v.son.get("pil")
    ust = t.kart(T({"tr": "Pil", "en": "Battery"}))
    if not liste:
        t.mesaj(ust, T({"tr": "Pil bulunamadı (masaüstü bilgisayar).", "en": "No battery found (desktop computer)."}))
        return
    p = liste[0]
    renk = t.kirmizi if p["oran"] < 0.15 else (t.sari if p["oran"] < 0.30 else t.yesil)
    gw = t.w - 32
    t.yaz(yuzde(p["oran"]), 16, ust - 6, 30, kalin=True)
    durum = {"Charging": {"tr": "Şarj oluyor", "en": "Charging"},
             "Discharging": {"tr": "Pilde çalışıyor", "en": "On battery"},
             "Full": {"tr": "Dolu", "en": "Full"},
             "Not charging": {"tr": "Şarj durdu", "en": "Not charging"}}.get(p["durum"])
    if durum:
        t.yaz(T(durum), 16 + gw, ust + 2, 11, t.soluk, hiza="sag")
    if p["kalan"]:
        metin = T({"tr": "Dolmasına:", "en": "Until full:"} if p["durum"] == "Charging" else
                  {"tr": "Kalan:", "en": "Remaining:"})
        t.yaz("%s %s" % (metin, sure(p["kalan"])), 16 + gw, ust + 19, 10, t.silik, hiza="sag")
    t.cubuk(16, ust + 40, gw, 10, p["oran"], renk)
    yy = ust + 58
    if p["saglik"] is not None and yy + 14 < t.h:
        t.yaz("%s %s" % (T({"tr": "Pil sağlığı:", "en": "Battery health:"}), yuzde(p["saglik"])), 16, yy, 10.5,
              t.silik, genislik=gw)


def ciz_terim(t, v):
    """Gunun terimi (CarotOS GSD sozlugunden)."""
    terim = v.son.get("terim")
    ust = t.kart(T({"tr": "Günün terimi", "en": "Term of the day"}), T(terim["kategori"]) if terim else None)
    if not terim:
        t.mesaj(ust, T({"tr": "Sözlük (CarotOS GSD) bulunamadı.", "en": "The glossary (CarotOS GSD) was not found."}))
        return
    gw = t.w - 32
    _g, gh = t.yaz(T(terim["baslik"]), 16, ust - 4, 15, kalin=True, genislik=gw, satir=2)
    yy = ust - 4 + gh + 6
    ornek = terim.get("ornek")
    alt = 20 if ornek else 8
    satir = max(1, int((t.h - yy - alt) // 15))
    _g, gh = t.yaz(T(terim["kisa"]), 16, yy, 11, t.soluk, genislik=gw, satir=satir)
    yy += gh + 8
    kalan = int((t.h - yy - alt) // 14)
    if terim.get("aciklama") and kalan >= 2:
        _g, gh = t.yaz(T(terim["aciklama"]).split("\n\n")[0], 16, yy, 10, t.silik, genislik=gw, satir=kalan)
        yy += gh
    if ornek and yy + 18 < t.h:
        t.yaz("$ " + ornek.splitlines()[0], 16, t.h - 22, 10, t.vurgu, genislik=gw, mono=True)
