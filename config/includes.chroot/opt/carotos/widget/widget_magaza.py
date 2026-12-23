# -*- coding: utf-8 -*-
"""Magaza'nin "Widget'lar" sayfasi: turler, canli ornek onizleme, ekle / kaldir.

Degisiklikler /usr/bin/carotos-widget'e gonderilir (tek ornek); sayfa ayar dosyasini izleyip sayilari yeniler.
"""
from __future__ import annotations

import os
import subprocess
import sys

_DIZIN = os.path.dirname(os.path.abspath(__file__))
if _DIZIN not in sys.path:
    sys.path.insert(1, _DIZIN)

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

import tema  # noqa: E402
import widget_ciz as ciz  # noqa: E402
import widget_duzen as duzen  # noqa: E402
import widget_turleri as wt  # noqa: E402
from widget_ciz import T  # noqa: E402

KOMUT = "/usr/bin/carotos-widget"
ONIZLEME_OLCEK = 0.66

METIN = {
    "not": {"tr": "Widget'lar masaüstünde programların altında durur. Sağ üstteki ⋯ menüsünden taşıyabilir, "
                  "boyutlandırabilir ve özelleştirebilirsin. Hepsi tek süreçte çalışır; hiç widget yoksa hiçbir şey çalışmaz.",
            "en": "Widgets sit on the desktop beneath your windows. Use the ⋯ menu at the top right to move, resize "
                  "and customize them. They all run in one process; with no widgets, nothing runs."},
    "ekle": {"tr": "Masaüstüne ekle", "en": "Add to desktop"},
    "kaldir": {"tr": "Kaldır", "en": "Remove"},
    "masaustunde": {"tr": "Masaüstünde", "en": "On desktop"},
    "ekleniyor": {"tr": "Taslak masaüstünde: yerini seçip ✓ ile onayla.",
                  "en": "A draft is on the desktop: place it and confirm with ✓."},
}


def komut(*arg):
    argv = [KOMUT] if os.path.isfile(KOMUT) else [sys.executable, os.path.join(_DIZIN, "carotos-widget.py")]
    subprocess.Popen(argv + list(arg), start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Onizleme(Gtk.DrawingArea):
    """Turun ornek veriyle kucultulmus cizimi (sisteme dokunmaz)."""

    def __init__(self, tur, veri):
        super().__init__()
        self.tur, self.veri = tur, veri
        self.w, self.h = duzen.hucre_piksel(*wt.TURLER[tur]["hucre"])
        self.set_size_request(int(self.w * ONIZLEME_OLCEK), int(self.h * ONIZLEME_OLCEK))
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._ciz)

    def _ciz(self, _w, cr):
        cr.scale(ONIZLEME_OLCEK, ONIZLEME_OLCEK)
        ayar = wt.varsayilan_ayar(self.tur)
        ayar["saydamlik"] = 1.0
        try:
            wt.ciz_kart(cr, self.w, self.h, self.tur, ayar, self.veri)
        except Exception as e:  # noqa: BLE001
            wt.hata_karti(cr, self.w, self.h, self.tur, ayar, e)
        return True


class WidgetSayfasi(Gtk.Box):
    def __init__(self, dil_kodu):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        ciz.DIL = dil_kodu                     # onizlemeler Magaza'nin diliyle cizilir
        self.veri = wt.ornek_toplayici()
        self._dugmeler = {}
        self.durum = tema.etiket(T(METIN["not"]), "soluk", sar=True, genislik=110)
        self.pack_start(self.durum, False, False, 0)
        for grup, ad in wt.GRUPLAR.items():
            self.pack_start(tema.etiket(T(ad), "buyuk-baslik"), False, False, 4)
            izgara = Gtk.FlowBox()
            izgara.set_selection_mode(Gtk.SelectionMode.NONE)
            izgara.set_min_children_per_line(1)
            izgara.set_max_children_per_line(3)
            izgara.set_column_spacing(14)
            izgara.set_row_spacing(14)
            izgara.set_homogeneous(True)
            for tur, info in wt.TURLER.items():
                if info["grup"] == grup:
                    izgara.add(self._kart(tur, info))
            self.pack_start(izgara, False, False, 0)
        self.guncelle()
        self._izleyici = Gio.File.new_for_path(duzen.ayar_yolu()).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._izleyici.connect("changed", lambda *_: GLib.timeout_add(300, self.guncelle))
        self.connect("destroy", lambda *_: self._izleyici.cancel())

    def _kart(self, tur, info):
        dis, ic = tema.kart(14, 8)
        ic.pack_start(Onizleme(tur, self.veri), False, False, 0)
        ic.pack_start(tema.etiket(T(info["ad"]), "kart-baslik"), False, False, 0)
        aciklama = tema.etiket(T(info["aciklama"]), "kart-alt", sar=True, genislik=36)
        aciklama.set_yalign(0)
        ic.pack_start(aciklama, True, True, 0)
        satir = Gtk.Box(spacing=8)
        rozet = tema.rozet(T(METIN["masaustunde"]), "yesil")
        rozet.set_no_show_all(True)
        satir.pack_start(rozet, False, False, 0)
        kaldir = tema.dugme(T(METIN["kaldir"]), "duz", lambda t=tur: self._kaldir(t))
        kaldir.set_no_show_all(True)
        satir.pack_end(tema.dugme(T(METIN["ekle"]), "ana", lambda t=tur: self._ekle(t)), False, False, 0)
        satir.pack_end(kaldir, False, False, 0)
        ic.pack_start(satir, False, False, 0)
        self._dugmeler[tur] = (rozet, kaldir)
        return dis

    def _ekle(self, tur):
        komut("--ekle", tur)
        self.durum.set_text(T(METIN["ekleniyor"]))

    def _kaldir(self, tur):
        komut("--kaldir-tur", tur)

    def guncelle(self):
        sayilar = wt.tur_sayilari()
        for tur, (rozet, kaldir) in self._dugmeler.items():
            n = sayilar.get(tur, 0)
            rozet.set_visible(bool(n))
            tema.rozet_ayarla(rozet, T(METIN["masaustunde"]) + (" (%d)" % n if n > 1 else ""), "yesil")
            kaldir.set_visible(bool(n))
        return False
