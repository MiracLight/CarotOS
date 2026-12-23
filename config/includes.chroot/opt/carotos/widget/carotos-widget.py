#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CarotOS masaustu widget'lari (tek surec, tek ornek).

Kullanim (/usr/bin/carotos-widget uzerinden):
  carotos-widget                     kayitli widget'lari masaustune koyar (yoksa hemen cikar)
  carotos-widget --ekle <tur>        yeni widget: yari saydam taslak cikar, yeri secilip onaylanir
  carotos-widget --kaldir-tur <tur>  o turdeki tum widget'lari kaldirir
  carotos-widget --kaldir <kimlik>

Tasarim:
  - Tum widget'lar tek surecte; hic widget yoksa surec calismaz (0 MB).
  - Pencereler "dock + altta": duvar kagidinin ustunde, programlarin altinda, "masaustunu goster" de kaybolmaz
    ve xfdesktop yeniden baslasa da ustte kalir (xfwm4 ile denendi).
  - Bilesik yonetici aciksa gercek saydamlik; kapaliysa (varsayilan) kartin altindaki duvar kagidi cizilir.
  - Her kartin son cizimi bellekte durur; pencere acilip kapaninca yalniz kopyalanir. Tamamen ortulu kart icin
    veri okunmaz.
  - Ag taramasi yalnizca kullanicinin onayladigi yerel agda yapilir (ortak/etik_koruma.py).
"""
from __future__ import annotations

import os
import sys
import time
import warnings

sys.dont_write_bytecode = True
os.environ.setdefault("NO_AT_BRIDGE", "1")
_DIZIN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _DIZIN)
sys.path.insert(1, os.path.join(os.path.dirname(_DIZIN), "ortak"))

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
import cairo  # noqa: E402

GLib.set_prgname("carotos-widget")
# etkin pencereyi ogrenmenin GTK3'te baska yolu yok; uyari gunluge dusmesin
warnings.filterwarnings("ignore", message=r".*get_active_window is deprecated", category=DeprecationWarning)

import etik_koruma  # noqa: E402
import tema  # noqa: E402
import widget_ciz as ciz  # noqa: E402
import widget_duzen as duzen  # noqa: E402
import widget_turleri as wt  # noqa: E402
import widget_veri as veri  # noqa: E402
import widget_zemin as zemin  # noqa: E402
from widget_ciz import T  # noqa: E402

UYGULAMA_KIMLIGI = "org.carotos.Widget"
TUTAMAK = 18         # sag alt boyutlandirma tutamagi
DUGME = 24           # sag ust yuvarlak dugmeler (cap)
DUGME_KENAR = 8
MAGAZA = os.path.join(os.path.dirname(_DIZIN), "magaza", "carotos-magaza.py")
ARKA_KAYNAKLAR = {"cihaz", "ag_bilgi", "wifi", "ping", "bluetooth", "guvenlik"}
ETIK_GUNLUGU = os.path.join(os.path.dirname(duzen.ayar_yolu()), "etik-gunlugu.log")

METIN = {
    "tasi": {"tr": "Taşı ve boyutlandır…", "en": "Move and resize…"},
    "boyut": {"tr": "Boyut", "en": "Size"},
    "serbest": {"tr": "Izgarada boyutlandır…", "en": "Resize on grid…"},
    "sabitle": {"tr": "Yerinde kilitle", "en": "Lock in place"},
    "ozellestir": {"tr": "Özelleştir…", "en": "Customize…"},
    "yenile": {"tr": "Şimdi yenile", "en": "Refresh now"},
    "tara": {"tr": "Ağı şimdi tara", "en": "Scan network now"},
    "wifi_tara": {"tr": "Wi-Fi ağlarını şimdi tara", "en": "Scan Wi-Fi now"},
    "sonraki_terim": {"tr": "Sonraki terim", "en": "Next term"},
    "sozluk": {"tr": "Sözlüğü aç", "en": "Open the glossary"},
    "yeni": {"tr": "Yeni widget ekle…", "en": "Add a widget…"},
    "kaldir": {"tr": "Widget'ı kaldır", "en": "Remove widget"},
    "kaldir_soru": {"tr": "Bu widget masaüstünden kaldırılsın mı?", "en": "Remove this widget from the desktop?"},
    "kaldir_alt": {"tr": "Mağaza › Widget'lar bölümünden istediğin zaman yeniden ekleyebilirsin.",
                   "en": "You can add it again any time from Store › Widgets."},
    "vazgec": {"tr": "Vazgeç", "en": "Cancel"},
    "kapat": {"tr": "Kapat", "en": "Close"},
    "tamam": {"tr": "Tamam", "en": "OK"},
    "varsayilan": {"tr": "Varsayılana dön", "en": "Reset"},
    "ipucu_yeni": {"tr": "Sürükle · köşeden boyutlandır · ✓ onayla", "en": "Drag · resize from the corner · ✓ to confirm"},
    "ipucu_cakisma": {"tr": "Başka bir widget ile çakışıyor", "en": "Overlaps another widget"},
    "otomatik": {"tr": "Otomatik", "en": "Automatic"},
    "hucre": {"tr": "hücre", "en": "cells"},
    "bozuk": {"tr": "Widget ayarları okunamadı", "en": "Widget settings could not be read"},
    "bozuk_alt": {"tr": "Bozuk dosya silinmedi, şu adla saklandı:", "en": "The damaged file was kept as:"},
    "tarama_soru": {"tr": "Bu ağ sana mı ait?", "en": "Is this your network?"},
    "tarama_alt": {"tr": "Bu ağdaki cihazları görmek için ping taraması yapılacak. Yalnızca kendi ağını ya da "
                         "tarama iznin olan ağı tara. Karar günlüğe yazılır.",
                   "en": "A ping scan will look for devices on this network. Only scan your own network or one you "
                         "are allowed to scan. Your choice is logged."},
    "tarama_evet": {"tr": "Evet, benim ağım — tara", "en": "Yes, it is mine — scan"},
    "tarama_yok": {"tr": "Taranacak yerel ağ yok.", "en": "There is no local network to scan."},
    "tarama_disari": {"tr": "Bu ağ yerel bir ağ değil, widget tarama yapmaz.",
                      "en": "This is not a local network; the widget will not scan it."},
}


def M(k):
    return T(METIN[k])


def bildir(baslik, alt=""):
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE, text=baslik)
    if alt:
        d.format_secondary_text(alt)
    d.add_button(M("tamam"), Gtk.ResponseType.OK)
    d.set_keep_above(True)
    d.run()
    d.destroy()


# ---------------------------------------------------------------------------
# Widget penceresi
# ---------------------------------------------------------------------------

class WidgetPencere(Gtk.Window):
    def __init__(self, app, kayit, gosterilen, yeni=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.app = app
        self.k = kayit                    # kalici kayit ("hucre" = kullanicinin sectigi yer)
        self.gosterilen = tuple(gosterilen)
        self.tur = wt.TURLER[kayit["tur"]]
        self.duzen = yeni
        self.yeni = yeni
        self.yedek = None
        self.ustte = False
        self.dugme_ustte = None
        self.dugme_basili = None
        self.menu_acik = False
        self.surukle = None
        self.gecerli = True
        self.ortulu = False
        self.kaydirma = 0                 # terim widget'i: "sonraki"
        self._icerik = None
        self._gecersiz = True
        self._zemin = None
        self.son_zaman = None             # saat gibi turlerde son cizilen an
        self.set_title("CarotOS widget: " + T(self.tur["ad"]))
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.one_al(yeni)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.stick()
        self.set_app_paintable(True)
        ekran = self.get_screen()
        gorsel = ekran.get_rgba_visual() if ekran.is_composited() else None
        self.saydam = gorsel is not None
        if gorsel is not None:
            self.set_visual(gorsel)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.VISIBILITY_NOTIFY_MASK)
        self.connect("draw", self._ciz)
        self.connect("button-press-event", self._bas)
        self.connect("button-release-event", self._birak)
        self.connect("motion-notify-event", self._hareket)
        self.connect("enter-notify-event", self._gir)
        self.connect("leave-notify-event", self._cik)
        self.connect("visibility-notify-event", self._gorunurluk)
        x, y, w, h = self.dikdortgen()
        self.kon = (x, y, w, h)
        self.set_default_size(w, h)
        self.set_size_request(w, h)
        self.move(x, y)

    def one_al(self, ustte):
        """Taslak ve tasima sirasinda kart programlarin ustunde (Magaza arkasinda kalmasin), sonra altta."""
        self.set_keep_below(not ustte)
        self.set_keep_above(ustte)

    # -- geometri -------------------------------------------------------------
    def dikdortgen(self):
        return self.app.izgara().dikdortgen(*self.gosterilen)

    def yerlestir(self, hucre):
        self.gosterilen = tuple(int(v) for v in hucre)
        x, y, w, h = self.dikdortgen()
        eski = self.kon
        self.kon = (x, y, w, h)
        if (w, h) != eski[2:]:
            self.set_size_request(w, h)
            self.resize(w, h)
        self.move(x, y)
        if self.kon != eski:
            self._zemin = None
        self.gecersiz()

    def gecersiz(self):
        self._gecersiz = True
        self.queue_draw()

    def zemini_at(self):
        self._zemin = None
        self.queue_draw()

    def _gorunurluk(self, _w, olay):
        ortulu = olay.state == Gdk.VisibilityState.FULLY_OBSCURED
        if ortulu != self.ortulu:
            self.ortulu = ortulu
            if not ortulu:                 # yeniden gorundu: veriyi hemen tazele
                self.app.tazele([self])
        return False

    # -- cizim ----------------------------------------------------------------
    def _icerik_uret(self, w, h, olcek):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * olcek, h * olcek)
        s.set_device_scale(olcek, olcek)
        cr = cairo.Context(s)
        tur = self.k["tur"]
        ayar = self.k["ayar"]
        if tur == "terim":
            self.app.toplayici.son["terim"] = self.app.terim(self.kaydirma)
        try:
            wt.ciz_kart(cr, w, h, tur, ayar, self.app.toplayici)
        except Exception as e:  # noqa: BLE001 - bir widget hatasi digerlerini durdurmasin
            veri.hata_bildir("cizim:" + tur, e)
            cr = cairo.Context(s)
            wt.hata_karti(cr, w, h, tur, ayar, e)
        s.flush()
        self._icerik = s
        self._gecersiz = False

    def _ciz(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        olcek = self.get_scale_factor()
        if self._gecersiz or self._icerik is None or self._icerik.get_width() != w * olcek or \
                self._icerik.get_height() != h * olcek:
            self._icerik_uret(w, h, olcek)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        if self.saydam:
            cr.set_source_rgba(0, 0, 0, 0)
        else:
            z = self._zemin
            if z is None or z.get_width() != w * olcek or z.get_height() != h * olcek:
                x, y = self.kon[:2]
                z = self._zemin = self.app.duvar.bolge(x, y, w, h, olcek)
            cr.set_source_surface(z, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_surface(self._icerik, 0, 0)
        cr.paint_with_alpha(0.7 if self.duzen else 1.0)
        renk = ciz.rgb(ciz.VURGULAR.get(self.k["ayar"].get("vurgu"), ciz.VURGULAR["turuncu"]))
        if self.duzen:
            self._duzen_ciz(cr, w, h, renk)
            return True
        if not self.k.get("sabit", True):
            self._kesikli(cr, w, h, renk, 0.65)
            self._tutamak(cr, w, h, renk)
        if self.ustte or self.surukle or self.menu_acik:
            vurgulu = self.dugme_basili == "menu" or self.menu_acik or self.dugme_ustte == "menu"
            self._dugme_ciz(cr, *self._dugme_yeri("menu", w), "menu", vurgulu, renk)
        return True

    @staticmethod
    def _kesikli(cr, w, h, renk, alfa=1.0, kalinlik=1.6):
        cr.save()
        ciz.yuvarlak(cr, 1.5, 1.5, w - 3, h - 3, ciz.KOSE)
        cr.set_dash([7, 5])
        cr.set_line_width(kalinlik)
        cr.set_source_rgba(renk[0], renk[1], renk[2], alfa)
        cr.stroke()
        cr.restore()

    @staticmethod
    def _tutamak(cr, w, h, renk):
        cr.save()
        cr.set_source_rgba(renk[0], renk[1], renk[2], 0.95)
        cr.set_line_width(1.8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in (5, 10):
            cr.move_to(w - 6 - i, h - 6)
            cr.line_to(w - 6, h - 6 - i)
        cr.stroke()
        cr.restore()

    @staticmethod
    def _dugme_yeri(ad, w):
        x = w - DUGME_KENAR - DUGME
        if ad == "onay":
            x -= DUGME + 8
        return x, DUGME_KENAR

    @staticmethod
    def _dugme_ciz(cr, x, y, ad, vurgulu, renk, etkin=True):
        r = DUGME / 2.0
        cx, cy = x + r, y + r
        cr.save()
        cr.new_path()
        cr.arc(cx, cy, r - 0.5, 0, 6.2832)
        if ad == "onay" and etkin:
            cr.set_source_rgba(0.25, 0.73, 0.31, 1.0 if vurgulu else 0.95)
        elif ad == "iptal" and vurgulu:
            cr.set_source_rgba(0.90, 0.33, 0.29, 0.95)
        elif vurgulu:
            cr.set_source_rgba(renk[0] * 0.6, renk[1] * 0.6, renk[2] * 0.6, 0.95)
        else:
            cr.set_source_rgba(0.08, 0.09, 0.12, 0.86)
        cr.fill_preserve()
        cr.set_line_width(1.0)
        cr.set_source_rgba(1, 1, 1, 0.35 if vurgulu else 0.16)
        cr.stroke()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_source_rgb(0.93, 0.94, 0.97)
        if ad == "menu":
            for dx in (-5.5, 0.0, 5.5):
                cr.new_sub_path()
                cr.arc(cx + dx, cy, 1.9, 0, 6.2832)
            cr.fill()
        elif ad == "onay":
            cr.move_to(cx - 5.2, cy + 0.4)
            cr.line_to(cx - 1.6, cy + 4.0)
            cr.line_to(cx + 5.4, cy - 3.8)
            cr.set_line_width(2.3)
            if not etkin:
                cr.set_source_rgb(0.45, 0.48, 0.55)
            cr.stroke()
        else:
            for a, b in ((-4.3, 4.3), (4.3, -4.3)):
                cr.move_to(cx - 4.3, cy + a)
                cr.line_to(cx + 4.3, cy + b)
            cr.set_line_width(2.0)
            cr.stroke()
        cr.restore()

    def _duzen_ciz(self, cr, w, h, renk):
        if not self.gecerli:
            renk = (0.90, 0.33, 0.29)
        iz = self.app.izgara()
        c, r, cw, ch = self.gosterilen
        x0, y0 = self.kon[:2]
        cr.save()
        cr.set_line_width(1.0)
        cr.set_dash([4, 4])
        for i in range(cw):
            for j in range(ch):
                hx, hy, hw_, hh_ = iz.dikdortgen(c + i, r + j, 1, 1)
                ciz.yuvarlak(cr, hx - x0 + 4.5, hy - y0 + 4.5, hw_ - 9, hh_ - 9, 8)
        cr.set_source_rgba(renk[0], renk[1], renk[2], 0.10)
        cr.fill_preserve()
        cr.set_source_rgba(renk[0], renk[1], renk[2], 0.55)
        cr.stroke()
        cr.restore()
        self._kesikli(cr, w, h, renk, 1.0, 2.0)
        self._tutamak(cr, w, h, renk)
        d = self.dugme_basili or self.dugme_ustte
        self._dugme_ciz(cr, *self._dugme_yeri("iptal", w), "iptal", d == "iptal", renk)
        self._dugme_ciz(cr, *self._dugme_yeri("onay", w), "onay", d == "onay", renk, etkin=self.gecerli)
        t = ciz.Tuval(cr, w, h, {})
        t.hap(10, h - 34, w - 20, 24, (0.08, 0.09, 0.12), 0.9)
        t.yaz(M("ipucu_yeni") if self.gecerli else M("ipucu_cakisma"), w / 2.0, h - 30, 10,
              (0.93, 0.94, 0.97) if self.gecerli else renk, hiza="orta", genislik=w - 36)
        etiket = "%d × %d %s" % (cw, ch, M("hucre"))
        gw, _gh = t.yaz(etiket, 0, 0, 10, kalin=True, ciz=False)
        t.hap(10, 9, gw + 18, 22, (0.08, 0.09, 0.12), 0.85)
        t.yaz(etiket, 19, 13, 10, (0.93, 0.94, 0.97), kalin=True)

    # -- isabet ve fare ---------------------------------------------------------
    def _dugme_bul(self, x, y):
        w = self.get_allocated_width()
        adlar = ("iptal", "onay") if self.duzen else (("menu",) if (self.ustte or self.menu_acik) else ())
        for ad in adlar:
            dx, dy = self._dugme_yeri(ad, w)
            if dx - 3 <= x <= dx + DUGME + 3 and dy - 3 <= y <= dy + DUGME + 3:
                return ad
        return None

    def _tutamakta(self, x, y):
        return x >= self.get_allocated_width() - TUTAMAK - 4 and y >= self.get_allocated_height() - TUTAMAK - 4

    def _gir(self, _w, olay):
        self.ustte = True
        self.dugme_ustte = self._dugme_bul(olay.x, olay.y)
        self.queue_draw()

    def _cik(self, _w, olay):
        if olay.detail == Gdk.NotifyType.INFERIOR:
            return
        self.ustte = False
        self.dugme_ustte = None
        self.queue_draw()

    def _bas(self, _w, olay):
        if olay.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if olay.button == 3 and not self.duzen:
            self.menu_ac(olay)
            return True
        if olay.button != 1:
            return True
        dugme = self._dugme_bul(olay.x, olay.y)
        if self.duzen:
            if dugme:
                self.dugme_basili = dugme
                self.queue_draw()
            else:
                self._surukle_basla("boyut" if self._tutamakta(olay.x, olay.y) else "tasi", olay)
            return True
        if dugme == "menu":
            self.menu_ac(olay)
            return True
        if self.k["tur"] == "ag_cihaz":
            dx, dy, dw, dh = ciz.tara_dugmesi(self.get_allocated_width(), self.get_allocated_height())
            if dx <= olay.x <= dx + dw and dy <= olay.y <= dy + dh:
                GLib.idle_add(self.app.tarama_iste)
                return True
        if not self.k.get("sabit", True):
            self._surukle_basla("boyut" if self._tutamakta(olay.x, olay.y) else "tasi", olay)
        return True

    def _surukle_basla(self, tur, olay):
        self.surukle = (tur, olay.x_root, olay.y_root, self.gosterilen, self.kon)

    def _hareket(self, _w, olay):
        if not self.surukle:
            d = self._dugme_bul(olay.x, olay.y)
            if d != self.dugme_ustte:
                self.dugme_ustte = d
                self.queue_draw()
            return True
        tur, bx, by, (c0, r0, cw0, ch0), (x0, y0, w0, h0) = self.surukle
        dx, dy = olay.x_root - bx, olay.y_root - by
        iz = self.app.izgara()
        mw, mh = self.tur["min_hucre"]
        if tur == "tasi":
            c, r = iz.hucreye(x0 + dx, y0 + dy)
            aday = iz.sinirla(c, r, cw0, ch0)
        else:
            cw, ch = iz.boyuta(w0 + dx, h0 + dy)
            aday = (c0, r0, max(mw, min(cw, iz.sutun - c0)), max(mh, min(ch, iz.satir - r0)))
        su = self.gosterilen
        if aday == su:
            return True
        if self.duzen:
            self.gecerli = self.app.bos_mu(aday, self)
            self.yerlestir(aday)
        else:                              # kilitsiz surukleme: cakisan yere gidilmez, engel boyunca kayilir
            for a in (aday, (aday[0], su[1]) + aday[2:], (su[0], aday[1]) + aday[2:]):
                if a != su and self.app.bos_mu(a, self):
                    self.yerlestir(a)
                    break
        return True

    def _birak(self, _w, olay):
        if olay.button != 1:
            return True
        if self.dugme_basili:
            ad, self.dugme_basili = self.dugme_basili, None
            if self._dugme_bul(olay.x, olay.y) == ad:
                if ad == "iptal":
                    self.iptal()
                    return True
                if ad == "onay" and self.gecerli:
                    self.onayla()
                    return True
            self.queue_draw()
            return True
        if self.surukle:
            tasindi = self.gosterilen != self.surukle[3]
            self.surukle = None
            if tasindi and not self.duzen:
                self.k["hucre"] = list(self.gosterilen)
                self.app.kaydet()
            self.queue_draw()
        return True

    # -- duzenleme kipi -------------------------------------------------------
    def duzenle(self):
        if self.duzen:
            return
        self.yedek = self.gosterilen
        self.duzen = True
        self.one_al(True)
        self.gecerli = self.app.bos_mu(self.gosterilen, self)
        self.gecersiz()

    def onayla(self):
        self.duzen = self.yeni = False
        self.yedek = None
        self.one_al(False)
        self.k["hucre"] = list(self.gosterilen)
        self.k["sabit"] = True
        self.app.kaydet()
        self.gecersiz()

    def iptal(self):
        if self.yeni:
            self.app.kaldir(self, sor=False)
            return
        self.duzen = False
        self.one_al(False)
        if self.yedek:
            self.yerlestir(self.yedek)
        self.gecerli = True
        self.gecersiz()

    # -- menu -----------------------------------------------------------------
    def menu_ac(self, olay):
        menu = Gtk.Menu()

        def oge(metin, islev, etkin=True):
            m = Gtk.MenuItem(label=metin)
            m.set_sensitive(etkin)
            m.connect("activate", lambda *_: islev())
            menu.append(m)
        oge(T(self.tur["ad"]), lambda: None, etkin=False)
        menu.append(Gtk.SeparatorMenuItem())
        oge(M("tasi"), self.duzenle)
        bm = Gtk.MenuItem(label=M("boyut"))
        alt = Gtk.Menu()
        gosterildi = set()
        for anahtar, ad in wt.BOYUT_ONAYARLARI:
            hw, hh = wt.onayar_hucre(self.k["tur"], anahtar)
            if (hw, hh) in gosterildi:
                continue
            gosterildi.add((hw, hh))
            m = Gtk.CheckMenuItem(label="%s  (%d × %d)" % (T(ad), hw, hh))
            m.set_draw_as_radio(True)
            m.set_active((hw, hh) == self.gosterilen[2:])
            m.connect("activate", lambda _m, c=(hw, hh): self.app.boyut_ver(self, c))
            alt.append(m)
        alt.append(Gtk.SeparatorMenuItem())
        m = Gtk.MenuItem(label=M("serbest"))
        m.connect("activate", lambda *_: self.duzenle())
        alt.append(m)
        bm.set_submenu(alt)
        menu.append(bm)
        sb = Gtk.CheckMenuItem(label=M("sabitle"))
        sb.set_active(self.k.get("sabit", True))
        sb.connect("toggled", lambda m: self.sabit_ayarla(m.get_active()))
        menu.append(sb)
        oge(M("ozellestir"), lambda: OzellestirPenceresi(self).show_all())
        tur = self.k["tur"]
        if tur == "ag_cihaz":
            oge(M("tara"), self.app.tarama_iste, not self.app.toplayici.tarama_suruyor)
        elif tur == "wifi":
            oge(M("wifi_tara"), lambda: self.app.toplayici.wifi(zorla=True))
        elif tur == "terim":
            oge(M("sonraki_terim"), self.sonraki_terim)
            oge(M("sozluk"), self.app.sozlugu_ac, os.path.isfile(self.app.SOZLUK))
        elif tur != "saat" and tur != "takvim":
            oge(M("yenile"), lambda: self.app.tazele([self]))
        menu.append(Gtk.SeparatorMenuItem())
        oge(M("yeni"), self.app.magazayi_ac, os.path.isfile(MAGAZA))
        oge(M("kaldir"), lambda: self.app.kaldir(self))
        menu.show_all()
        menu.attach_to_widget(self, None)
        self.menu_acik = True
        menu.connect("deactivate", self._menu_kapandi)
        menu.popup_at_pointer(olay)
        self.queue_draw()

    def _menu_kapandi(self, menu):
        self.menu_acik = False
        self.queue_draw()
        GLib.idle_add(menu.destroy)

    def sonraki_terim(self):
        self.kaydirma += 1
        self.gecersiz()

    def sabit_ayarla(self, sabit):
        self.k["sabit"] = bool(sabit)
        self.app.kaydet()
        self.queue_draw()


# ---------------------------------------------------------------------------
# Ozellestirme penceresi
# ---------------------------------------------------------------------------

class OzellestirPenceresi(Gtk.Window):
    def __init__(self, wp):
        super().__init__(title="%s — %s" % (T(wp.tur["ad"]), M("ozellestir").rstrip("…")))
        self.wp = wp
        self.set_default_size(400, -1)
        self.set_position(Gtk.WindowPosition.MOUSE)
        self.set_resizable(False)
        self.set_keep_above(True)
        kok = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        kok.set_border_width(18)
        self.add(kok)
        kok.pack_start(tema.etiket(T(wp.tur["ad"]), "buyuk-baslik"), False, False, 0)
        izgara = Gtk.Grid(column_spacing=16, row_spacing=12)
        kok.pack_start(izgara, False, False, 0)
        ayar = wp.k["ayar"]
        for satir, (anahtar, tur, etiket, secenek, vars_) in enumerate(wp.tur["alanlar"]):
            izgara.attach(tema.etiket(T(etiket), "soluk"), 0, satir, 1, 1)
            deger = ayar.get(anahtar, vars_)
            if tur == "acik":
                d = Gtk.Switch(active=bool(deger), halign=Gtk.Align.END)
                d.connect("notify::active", lambda s, _p, a=anahtar: self._ayar(a, s.get_active()))
            elif tur == "kaydir":
                d = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, secenek[0], secenek[1], 0.01)
                d.set_value(float(deger))
                d.set_draw_value(False)
                d.connect("value-changed", lambda s, a=anahtar: self._ayar(a, round(s.get_value(), 2)))
            else:
                d = Gtk.ComboBoxText()
                if tur == "arayuz":
                    secenek = [("otomatik", METIN["otomatik"])] + [(a, a) for a in wp.app.toplayici.arayuzler()]
                tipler = {}
                for k, ad in secenek:
                    d.append(str(k), T(ad))
                    tipler[str(k)] = k
                d.set_active_id(str(deger))
                if d.get_active() < 0:
                    d.set_active(0)
                d.connect("changed", lambda c, a=anahtar, tp=tipler: self._ayar(a, tp.get(c.get_active_id())))
            d.set_hexpand(True)
            izgara.attach(d, 1, satir, 1, 1)
        alt = Gtk.Box(spacing=8)
        alt.pack_start(tema.dugme(M("varsayilan"), None, self._sifirla), False, False, 0)
        alt.pack_end(tema.dugme(M("kapat"), "ana", self.destroy), False, False, 0)
        kok.pack_start(alt, False, False, 4)

    def _ayar(self, anahtar, deger):
        if deger is None:
            return
        self.wp.k["ayar"][anahtar] = deger
        self.wp.app.kaydet()
        self.wp.app.tazele([self.wp])

    def _sifirla(self):
        wp = self.wp
        wp.k["ayar"] = wt.varsayilan_ayar(wp.k["tur"])
        wp.app.kaydet()
        wp.app.tazele([wp])
        self.destroy()
        OzellestirPenceresi(wp).show_all()


# ---------------------------------------------------------------------------
# Uygulama
# ---------------------------------------------------------------------------

class Uygulama(Gtk.Application):
    SOZLUK = os.path.join(os.path.dirname(_DIZIN), "gsd", "carotos-gsd.py")

    def __init__(self):
        super().__init__(application_id=UYGULAMA_KIMLIGI, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.pencereler = []
        self.diger_kayitlar = []          # bu surumun tanimadigi turler (korunur)
        self.onayli_aglar = []
        self.toplayici = None
        self.duvar = None
        self._tik = 0
        self._kaydet_id = 0
        self._veri_id = 0
        self._izgara = None
        self._dock_payi = None
        self._relayout_id = 0
        self._terim = {}
        self._son_oto_tara = {}
        self._calisma_alani_anahtari = None

    # -- yasam dongusu --------------------------------------------------------
    def do_startup(self):
        Gtk.Application.do_startup(self)
        tema.uygula("dark", "#ff8a3d")
        Gtk.Window.set_default_icon_name("carotos-widget")
        ekran = Gdk.Screen.get_default()
        self.toplayici = veri.Toplayici()
        self.toplayici.degisti = lambda: GLib.idle_add(self._veri_geldi)
        self.duvar = zemin.Duvar(degisti=self._duvar_degisti)
        ekran.connect("size-changed", self._ekran_degisti)
        ekran.connect("monitors-changed", self._ekran_degisti)
        ekran.connect("composited-changed", self._kompozit_degisti)
        self.hold()
        kayitlar, self.onayli_aglar, yedek = wt.oku()
        bizim = [k for k in kayitlar if k["tur"] in wt.TURLER]
        self.diger_kayitlar = [k for k in kayitlar if k["tur"] not in wt.TURLER]
        hucreler = self.izgara().yerlesim([(k["hucre"], wt.TURLER[k["tur"]]["min_hucre"]) for k in bizim])
        for kayit, h in zip(bizim, hucreler):
            self.pencereler.append(WidgetPencere(self, kayit, h))
        self.tazele(self.pencereler)
        for p in self.pencereler:
            p.show_all()
        self._calisma_alani_anahtari = self.duvar.calisma_alani_anahtari()
        GLib.timeout_add(1000, self._saniye)
        if yedek:
            bildir(M("bozuk"), "%s %s" % (M("bozuk_alt"), yedek))

    def do_command_line(self, komut):
        argv = komut.get_arguments()[1:]
        for i, a in enumerate(argv):
            deger = argv[i + 1] if i + 1 < len(argv) else None
            if a == "--ekle" and deger in wt.TURLER:
                self.yeni_ekle(deger)
            elif a == "--kaldir-tur" and deger in wt.TURLER:
                for p in [p for p in self.pencereler if p.k["tur"] == deger]:
                    self.kaldir(p, sor=False)
            elif a == "--kaldir" and deger:
                for p in [p for p in self.pencereler if p.k.get("id") == deger]:
                    self.kaldir(p, sor=False)
        self._bos_ise_cik()
        return 0

    def _bos_ise_cik(self):
        if not self.pencereler:
            if self._kaydet_id:               # bekleyen degisiklik yaz; degisiklik yoksa dosyaya dokunma
                self._kaydet_simdi()
            self.quit()

    # -- yerlesim -------------------------------------------------------------
    @staticmethod
    def calisma_alani():
        d = Gdk.Display.get_default()
        mon = d.get_primary_monitor() or d.get_monitor(0)
        return mon.get_workarea()

    @staticmethod
    def dock_payi():
        d = Gdk.Display.get_default()
        mon = d.get_primary_monitor() or d.get_monitor(0)
        g, wa = mon.get_geometry(), mon.get_workarea()
        docklar = []
        Gdk.error_trap_push()                 # pencere sorgu sirasinda kapanirsa surec cokmesin
        try:
            for w in Gdk.Screen.get_default().get_window_stack() or []:
                if w.get_type_hint() == Gdk.WindowTypeHint.DOCK:
                    r = w.get_frame_extents()
                    docklar.append((r.x, r.y, r.width, r.height))
        finally:
            Gdk.error_trap_pop_ignored()
        return duzen.dock_payi((g.x, g.y, g.width, g.height), (wa.x, wa.y, wa.width, wa.height), docklar)

    def izgara(self):
        wa = self.calisma_alani()
        alan = (wa.x, wa.y, wa.width, wa.height)
        if self._dock_payi is None:           # surukleme sirasinda her seferinde sorulmaz; _izgara_denetle tazeler
            self._dock_payi = self.dock_payi()
        if self._izgara is None or self._izgara.alan != alan or self._izgara.alt_pay != self._dock_payi:
            self._izgara = duzen.Izgara(*alan, alt_pay=self._dock_payi)
        return self._izgara

    def bos_mu(self, h, haric=None):
        return self.izgara().bos_mu(h, [p.gosterilen for p in self.pencereler if p is not haric])

    def _ekran_degisti(self, *_):
        if not self._relayout_id:
            self._relayout_id = GLib.timeout_add(700, self._yeniden_yerlestir)

    def _yeniden_yerlestir(self):
        self._relayout_id = 0
        kalici = [p for p in self.pencereler if not p.yeni]
        hucreler = self.izgara().yerlesim([(p.k["hucre"], p.tur["min_hucre"]) for p in kalici])
        for p, h in zip(kalici, hucreler):
            p.yerlestir(h)
        return False

    def _izgara_denetle(self):
        """Calisma alani (panel, cozunurluk) ya da alt dock degistiyse yeniden yerlestir."""
        wa = self.calisma_alani()
        self._dock_payi = self.dock_payi()
        if self._izgara is not None and (self._izgara.alan != (wa.x, wa.y, wa.width, wa.height)
                                         or self._izgara.alt_pay != self._dock_payi):
            self._ekran_degisti()

    # -- islemler -------------------------------------------------------------
    def yeni_ekle(self, tur):
        for p in self.pencereler:
            if p.yeni:                     # ayni anda tek taslak
                p.present()
                return
        sema = wt.TURLER[tur]
        iz = self.izgara()
        dolu = [p.gosterilen for p in self.pencereler]
        cw, ch = sema["hucre"]
        h = iz.bos_yer(cw, ch, dolu) or iz.bos_yer(*sema["min_hucre"], dolu) or \
            iz.sinirla((iz.sutun - cw) // 2, (iz.satir - ch) // 2, cw, ch)
        mevcut = {p.k["id"] for p in self.pencereler} | {k.get("id") for k in self.diger_kayitlar}
        kayit = {"id": duzen.bos_kimlik(mevcut), "tur": tur, "hucre": list(h), "sabit": True,
                 "ayar": wt.varsayilan_ayar(tur)}
        p = WidgetPencere(self, kayit, h, yeni=True)
        p.gecerli = self.bos_mu(h, p)
        self.pencereler.append(p)
        self.tazele([p])
        p.show_all()

    def boyut_ver(self, p, boyut):
        iz = self.izgara()
        c, r = p.gosterilen[:2]
        h = iz.sinirla(c, r, boyut[0], boyut[1])
        if not self.bos_mu(h, p):
            h2 = iz.en_yakin_bos(h, [q.gosterilen for q in self.pencereler if q is not p])
            if h2 is None:                # sigmiyor: kullanici taslakla yer bulsun
                p.duzenle()
                p.yerlestir(h)
                p.gecerli = False
                p.queue_draw()
                return
            h = h2
        p.yerlestir(h)
        p.k["hucre"] = list(h)
        self.kaydet()
        self.tazele([p])

    def kaldir(self, p, sor=True):
        if sor:
            d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                  text=M("kaldir_soru"))
            d.format_secondary_text(M("kaldir_alt"))
            d.add_button(M("vazgec"), Gtk.ResponseType.CANCEL)
            d.add_button(M("kaldir"), Gtk.ResponseType.OK)
            d.set_keep_above(True)
            cevap = d.run()
            d.destroy()
            if cevap != Gtk.ResponseType.OK:
                return
        if p in self.pencereler:
            self.pencereler.remove(p)
        p.destroy()
        self.kaydet()
        self._bos_ise_cik()

    def magazayi_ac(self):
        self._calistir([sys.executable, "-I", MAGAZA, "--widget"])

    def sozlugu_ac(self):
        self._calistir([sys.executable, "-I", self.SOZLUK])

    @staticmethod
    def _calistir(argv):
        try:
            Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE)
        except GLib.Error as e:
            veri.hata_bildir("baslat", e)

    def terim(self, kaydirma):
        anahtar = (time.strftime("%Y%m%d"), kaydirma)
        if anahtar not in self._terim:
            if len(self._terim) > 32:
                self._terim.clear()
            self._terim[anahtar] = wt.gunun_terimi(kaydirma=kaydirma)
        return self._terim[anahtar]

    # -- ag taramasi (etik onayli) --------------------------------------------
    def tarama_iste(self, sessiz=False):
        """Onayli yerel agi tarar; onaysizsa sorar. sessiz=True (otomatik tarama): sormaz."""
        t = self.toplayici
        hedef = t.tarama_hedefi()
        if not hedef:
            if not sessiz:
                bildir(M("tarama_yok"))
            return False
        karar = etik_koruma.degerlendir(hedef, self.onayli_aglar)
        if karar["sinif"] == etik_koruma.DISARI:
            if not sessiz:
                bildir(M("tarama_disari"), hedef)
            return False
        if karar["gerek"]:
            if sessiz:
                return False
            d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                  text=M("tarama_soru"))
            d.format_secondary_text("%s\n\n%s" % (hedef, M("tarama_alt")))
            d.add_button(M("vazgec"), Gtk.ResponseType.CANCEL)
            d.add_button(M("tarama_evet"), Gtk.ResponseType.OK)
            d.set_keep_above(True)
            cevap = d.run()
            d.destroy()
            onay = cevap == Gtk.ResponseType.OK
            etik_koruma.gunluge_yaz(ETIK_GUNLUGU, "widget-tarama", hedef, karar["sinif"],
                                    "onayladi" if onay else "vazgecti")
            if not onay:
                return False
            self.onayli_aglar += [a for a in karar["hatirla"] if a not in self.onayli_aglar]
            self.kaydet()
        if t.tara(hedef, lambda: GLib.idle_add(self._tarama_bitti)):
            for p in self.pencereler:
                if p.k["tur"] == "ag_cihaz":
                    p.gecersiz()
        return False

    def _tarama_bitti(self):
        self.tazele([p for p in self.pencereler if p.k["tur"] == "ag_cihaz"])
        return False

    # -- kayit ----------------------------------------------------------------
    def kaydet(self):
        if not self._kaydet_id:
            self._kaydet_id = GLib.timeout_add(400, self._kaydet_simdi)

    def _kaydet_simdi(self):
        if self._kaydet_id:
            GLib.source_remove(self._kaydet_id)
            self._kaydet_id = 0
        try:
            duzen.yaz([p.k for p in self.pencereler if not p.yeni] + self.diger_kayitlar, self.onayli_aglar)
        except OSError as e:
            veri.hata_bildir("kayit", e)
        return False

    # -- duvar kagidi ve bilesik yonetici -------------------------------------
    def _duvar_degisti(self):
        for p in self.pencereler:
            p.zemini_at()

    def _kompozit_degisti(self, *_):
        """Carot Sleek picom'u acip kapatinca pencere gorseli degismeli: pencereler yeniden kurulur."""
        eskiler, self.pencereler = self.pencereler, []
        for p in eskiler:
            yeni = WidgetPencere(self, p.k, p.gosterilen, yeni=p.yeni)
            yeni.duzen, yeni.kaydirma = p.duzen, p.kaydirma
            self.pencereler.append(yeni)
            p.destroy()
            yeni.show_all()

    # -- veri dongusu ---------------------------------------------------------
    def tazele(self, pencereler, yalniz=None):
        """Verilen pencerelerin kaynaklarini okur ve yeniden cizdirir."""
        gorunen = [p for p in pencereler if not p.ortulu]
        if not gorunen:
            return
        kaynaklar = set()
        for p in gorunen:
            kaynaklar.update(p.tur["kaynak"])
        if yalniz is not None:
            kaynaklar &= yalniz
        # arayuz/sirala/hedef secimleri icin ayni turdeki tum gorunen kartlara bakilir
        self.toplayici.guncelle(kaynaklar, [p.k["ayar"] for p in gorunen])
        for p in gorunen:
            p.gecersiz()

    def _veri_geldi(self):
        if not self._veri_id:              # ust uste gelen sonuclari birlestir
            self._veri_id = GLib.timeout_add(150, self._veri_uygula)
        return False

    def _veri_uygula(self):
        self._veri_id = 0
        ilgili = [p for p in self.pencereler if ARKA_KAYNAKLAR & set(p.tur["kaynak"])]
        if ilgili:
            self.tazele(ilgili, ARKA_KAYNAKLAR)
        return False

    def _ortulme_denetle(self):
        """Bilesik yonetici (picom) acikken X "ortuldun" bildirmez: ETKIN pencere karti tamamen kapliyorsa o kart
        icin veri okunmaz. Yalniz etkin pencereye bakilir: kucultulmus pencereler GDK'ye gorunur gibi gelir, ama
        etkin olamaz; boylece gorunen bir kart asla donmaz. Bilesik yonetici kapaliyken gorunurluk olayi yeter."""
        saydamlar = [p for p in self.pencereler if p.saydam]
        if not saydamlar:
            return
        etkin, cerceve = Gdk.Screen.get_default().get_active_window(), None
        Gdk.error_trap_push()
        try:
            if etkin is not None and etkin.get_type_hint() not in (Gdk.WindowTypeHint.DOCK, Gdk.WindowTypeHint.DESKTOP):
                r = etkin.get_frame_extents()
                cerceve = (r.x, r.y, r.width, r.height)
        finally:
            Gdk.error_trap_pop_ignored()
        acilan = []
        for p in saydamlar:
            x, y, w, h = p.kon
            ortulu = bool(cerceve) and not p.duzen and cerceve[0] <= x and cerceve[1] <= y and \
                cerceve[0] + cerceve[2] >= x + w and cerceve[1] + cerceve[3] >= y + h
            if ortulu != p.ortulu:
                p.ortulu = ortulu
                if not ortulu:
                    acilan.append(p)
        if acilan:
            self.tazele(acilan)

    def _zaman_vadesi(self, p, simdi):
        """Saat/takvim/terim: gosterilecek an degistiyse True."""
        tur = p.k["tur"]
        if tur == "saat":
            an = time.strftime("%H%M%S" if p.k["ayar"].get("saniye") else "%H%M%d", simdi)
        elif tur == "takvim":
            an = time.strftime("%Y%m%d", simdi)
        else:
            an = time.strftime("%Y%m%d", simdi)
        if an == p.son_zaman:
            return False
        p.son_zaman = an
        return True

    def _saniye(self):
        self._tik += 1
        simdi = time.localtime()
        vadesi = []
        for p in self.pencereler:
            if p.ortulu:
                continue
            if p.k["tur"] in wt.ZAMANLI:
                if self._zaman_vadesi(p, simdi):
                    p.gecersiz()
            elif self._tik % max(1, int(p.k["ayar"].get("aralik", 2))) == 0:
                vadesi.append(p)
        if vadesi:
            self.tazele(vadesi)
        if self._tik % 3 == 0:
            self._ortulme_denetle()
            self._izgara_denetle()
            anahtar = self.duvar.calisma_alani_anahtari()
            if anahtar != self._calisma_alani_anahtari:
                self._calisma_alani_anahtari = anahtar
                self._duvar_degisti()
        an = time.monotonic()
        for p in self.pencereler:
            dk = int(p.k["ayar"].get("oto_tara") or 0)
            if p.k["tur"] == "ag_cihaz" and dk and an - self._son_oto_tara.get(p.k["id"], -1e9) > dk * 60:
                self._son_oto_tara[p.k["id"]] = an
                self.tarama_iste(sessiz=True)
        return True


def main():
    GLib.set_application_name("CarotOS Widget")
    return Uygulama().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
