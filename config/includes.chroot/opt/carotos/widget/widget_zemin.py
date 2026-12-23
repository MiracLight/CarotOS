# -*- coding: utf-8 -*-
"""Masaustu widget'lari: kart altindaki duvar kagidi.

CarotOS'ta bilesik yonetici (compositor) varsayilan olarak KAPALIDIR (bellek icin). Kapaliyken saydamlik,
duvar kagidinin kartin altina dusen parcasi cizilerek saglanir. Ayarlar xfdesktop'un xfconf kanalindan D-Bus
ile okunur; duvar kagidi degisince kartlar kendiliginden yenilenir. Bellek: resim yalniz parcalar kesilirken
yuklenir, sonra birakilir. Bilesik yonetici aciksa (Carot Sleek) bu modul kullanilmaz (gercek saydamlik).
"""
from __future__ import annotations

import os

import cairo
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib  # noqa: E402

KANAL = "xfce4-desktop"
VARSAYILAN_RENK = (0.0, 0.0, 0.0)              # rgba1 yoksa xfdesktop siyah boyar

# xfdesktop image-style degerleri
YOK, ORTALI, DOSEME, GERILI, SIGDIR, DOLDUR, YAYILI = range(7)


def yerlesim(stil, iw, ih, mw, mh):
    """Resmin monitor uzerindeki (olcek_x, olcek_y, sol, ust) yerlesimi (xfdesktop ile ayni kurallar)."""
    if stil == ORTALI:
        return 1.0, 1.0, (mw - iw) / 2.0, (mh - ih) / 2.0
    if stil == GERILI:
        return mw / float(iw), mh / float(ih), 0.0, 0.0
    if stil == SIGDIR:
        s = min(mw / float(iw), mh / float(ih))
    else:                                   # DOLDUR, YAYILI ve bilinmeyen: kirparak doldur
        s = max(mw / float(iw), mh / float(ih))
    return s, s, (mw - iw * s) / 2.0, (mh - ih * s) / 2.0


def _renk(v):
    """xfconf rgba dizisi -> (r, g, b)."""
    try:
        r, g, b = float(v[0]), float(v[1]), float(v[2])
        return (max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
    except (TypeError, ValueError, IndexError):
        return None


def _dogrusal(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def gecis_rengi(r1, r2, t):
    """xfdesktop renk gecisini dogrusal isikta karistirir (olculdu); cairo'nun duz karisimi soluk kalir."""
    return tuple(_srgb(_dogrusal(a) * (1 - t) + _dogrusal(b) * t) for a, b in zip(r1, r2))


def anahtar_adaylari(model, indeks):
    """xfdesktop'un monitor adi makineye ve surume gore degisir (Virtual-1, Virtual1, 0...)."""
    adlar = []
    for a in (model, (model or "").replace("-", ""), str(indeks), "screen", "default"):
        if a and a not in adlar:
            adlar.append(a)
    return ["monitor" + a for a in adlar]


def ayar_sec(ozellikler, monitorler, calisma_alani):
    """xfconf ozelliklerinden (image-style, color-style, rgba1, rgba2, last-image) secer.
    ozellikler: {"/backdrop/...": deger}; monitorler: aday "monitorX" adlari."""
    tek = ozellikler.get("/backdrop/single-workspace-mode")
    alan = ozellikler.get("/backdrop/single-workspace-number", 0) if tek else calisma_alani
    for ekran in ("screen0",):
        for m in monitorler:
            for a in (alan, 0):
                taban = "/backdrop/%s/%s/workspace%d/" % (ekran, m, a)
                if any(taban + k in ozellikler for k in ("last-image", "rgba1", "image-style")):
                    return {k: ozellikler.get(taban + k) for k in
                            ("image-style", "color-style", "rgba1", "rgba2", "last-image")}
    return {}


class Duvar:
    """Duvar kagidi ayarini izler; bolge(x, y, w, h) kartin altindaki parcayi verir."""

    def __init__(self, degisti=None):
        self.degisti = degisti
        self._ozellikler = {}
        self._vekil = None
        self._bekleyen = 0
        self._resim = None          # (yol, pixbuf) yalniz parcalar kesilirken
        self._birak_id = 0
        try:
            self._vekil = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES, None, "org.xfce.Xfconf",
                "/org/xfce/Xfconf", "org.xfce.Xfconf", None)
            self._vekil.connect("g-signal", self._sinyal)
        except GLib.Error:
            self._vekil = None
        self.oku()

    def oku(self):
        if self._vekil is None:
            return
        try:
            v = self._vekil.call_sync("GetAllProperties", GLib.Variant("(ss)", (KANAL, "/backdrop")),
                                      Gio.DBusCallFlags.NONE, 2000, None)
            self._ozellikler = v.unpack()[0]
        except GLib.Error:
            self._ozellikler = {}

    def _sinyal(self, _vekil, _gonderen, ad, deger):
        if ad not in ("PropertyChanged", "PropertyRemoved"):
            return
        arg = deger.unpack()
        if not arg or arg[0] != KANAL or not str(arg[1]).startswith("/backdrop"):
            return
        if not self._bekleyen:                  # art arda gelen degisiklikleri birlestir
            self._bekleyen = GLib.timeout_add(500, self._uygula)

    def _uygula(self):
        self._bekleyen = 0
        self._resim = None
        self.oku()
        if self.degisti:
            self.degisti()
        return False

    def _monitor(self, x, y):
        """(monitor dikdortgeni, aday adlari) -- kartin ustunde oldugu monitor."""
        d = Gdk.Display.get_default()
        hedef = d.get_monitor_at_point(int(x), int(y))
        indeks = next((i for i in range(d.get_n_monitors()) if d.get_monitor(i) == hedef), 0)
        g = hedef.get_geometry()
        return (g.x, g.y, g.width, g.height), anahtar_adaylari(hedef.get_model(), indeks)

    @staticmethod
    def _calisma_alani():
        ekran = Gdk.Screen.get_default()
        try:
            return ekran.get_current_desktop()      # GdkX11.X11Screen
        except AttributeError:
            return 0

    def calisma_alani_anahtari(self):
        """Calisma alanina gore ayri duvar kagidi kullaniliyorsa degisimi izlemek icin."""
        return 0 if self._ozellikler.get("/backdrop/single-workspace-mode") else self._calisma_alani()

    def _resim_yukle(self, yol):
        if self._resim is None or self._resim[0] != yol:
            try:
                if not os.path.isfile(yol):
                    return None
                self._resim = (yol, GdkPixbuf.Pixbuf.new_from_file(yol))
            except GLib.Error:
                return None
        if not self._birak_id:                  # butun kartlar kesildikten sonra bellek birakilir
            self._birak_id = GLib.idle_add(self._birak, priority=GLib.PRIORITY_LOW)
        return self._resim[1]

    def _birak(self):
        self._birak_id = 0
        self._resim = None
        return False

    def bolge(self, x, y, w, h, olcek=1):
        """Ekranin (x, y, w, h) bolgesinin duvar kagidi (cairo.ImageSurface, RGB24, device scale = olcek)."""
        w, h = max(1, int(w)), max(1, int(h))
        yuzey = cairo.ImageSurface(cairo.FORMAT_RGB24, w * olcek, h * olcek)
        yuzey.set_device_scale(olcek, olcek)
        cr = cairo.Context(yuzey)
        (mx, my, mw, mh), adlar = self._monitor(x + w / 2, y + h / 2)
        a = ayar_sec(self._ozellikler, adlar, self._calisma_alani())
        r1 = _renk(a.get("rgba1")) or VARSAYILAN_RENK
        r2 = _renk(a.get("rgba2")) or r1
        renk_stili = a.get("color-style") or 0
        lx, ly = x - mx, y - my                 # monitore gore konum
        if renk_stili in (1, 2):
            gecis = cairo.LinearGradient(-lx, -ly, (mw - lx) if renk_stili == 1 else -lx,
                                         (mh - ly) if renk_stili == 2 else -ly)
            for i in range(33):
                gecis.add_color_stop_rgb(i / 32.0, *gecis_rengi(r1, r2, i / 32.0))
            cr.set_source(gecis)
        elif renk_stili == 3:
            cr.set_source_rgb(0, 0, 0)
        else:
            cr.set_source_rgb(*r1)
        cr.paint()
        stil = a.get("image-style")
        stil = DOLDUR if stil is None else stil
        yol = a.get("last-image")
        resim = self._resim_yukle(yol) if stil != YOK and yol else None
        if resim is None:
            return yuzey
        iw, ih = resim.get_width(), resim.get_height()
        if stil == YAYILI:                      # butun monitorlerin birlesimine yayilir
            ekran = Gdk.Screen.get_default()
            mx, my, mw, mh = 0, 0, ekran.get_width(), ekran.get_height()
            lx, ly = x, y
        cr.rectangle(-lx, -ly, mw, mh)          # baska monitore tasma
        cr.clip()
        if stil == DOSEME:
            Gdk.cairo_set_source_pixbuf(cr, resim, -lx, -ly)
            cr.get_source().set_extend(cairo.EXTEND_REPEAT)
            cr.paint()
            return yuzey
        sx, sy, sol, ust = yerlesim(stil, iw, ih, mw, mh)
        # yalniz gereken bolge olceklenir (tam ekran boyutunda ara resim olusturulmaz)
        hedef = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, w * olcek, h * olcek)
        hedef.fill(0x00000000)
        dx0 = max(0, int((sol - lx) * olcek))
        dy0 = max(0, int((ust - ly) * olcek))
        dx1 = min(w * olcek, int(round((sol - lx + iw * sx) * olcek)))
        dy1 = min(h * olcek, int(round((ust - ly + ih * sy) * olcek)))
        if dx1 > dx0 and dy1 > dy0:
            resim.composite(hedef, dx0, dy0, dx1 - dx0, dy1 - dy0, (sol - lx) * olcek, (ust - ly) * olcek,
                            sx * olcek, sy * olcek, GdkPixbuf.InterpType.BILINEAR, 255)
        cr.save()
        cr.scale(1.0 / olcek, 1.0 / olcek)
        Gdk.cairo_set_source_pixbuf(cr, hedef, 0, 0)
        cr.paint()
        cr.restore()
        yuzey.flush()
        return yuzey
