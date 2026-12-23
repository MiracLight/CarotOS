# -*- coding: utf-8 -*-
"""Masaustu widget turleri: adlar, boyutlar, ayarlar, cizim ve ornek veri.

widget surecinin ve Magaza'nin "Widget'lar" sayfasinin ortak kaydi. Yeni tur eklemek: cizim fonksiyonu
(widget_ciz.py), gerekiyorsa toplayici (widget_veri.py) ve buraya bir satir.
"""
from __future__ import annotations

import collections
import datetime
import math
import os
import sys

import widget_ciz as ciz
import widget_duzen as duzen
import widget_veri as veri
from widget_ciz import T

VARSAYILAN_DILLI_GORUNUM = [("koyu", {"tr": "Koyu", "en": "Dark"}), ("acik", {"tr": "Açık", "en": "Light"})]

# (anahtar, tur, etiket, secenekler, varsayilan)
ORTAK_ALANLAR = [
    ("gorunum", "secim", {"tr": "Görünüm", "en": "Appearance"}, VARSAYILAN_DILLI_GORUNUM, "koyu"),
    ("vurgu", "secim", {"tr": "Vurgu rengi", "en": "Accent colour"},
     [(k, ciz.VURGU_ADLARI[k]) for k in ciz.VURGULAR], "turuncu"),
    ("saydamlik", "kaydir", {"tr": "Kart koyuluğu", "en": "Card opacity"}, (0.45, 1.0), 0.86),
    ("baslik", "acik", {"tr": "Başlığı göster", "en": "Show title"}, None, True),
]

ARALIK_SECENEKLERI = [(1, {"tr": "1 saniye", "en": "1 second"}), (2, {"tr": "2 saniye", "en": "2 seconds"}),
                      (5, {"tr": "5 saniye", "en": "5 seconds"}), (10, {"tr": "10 saniye", "en": "10 seconds"}),
                      (30, {"tr": "30 saniye", "en": "30 seconds"})]


def _tur(ad, aciklama, grup, hucre, min_hucre, kaynak, cizici, alanlar=(), aralik=2):
    alanlar = list(alanlar) + ORTAK_ALANLAR
    if aralik:
        alanlar.append(("aralik", "secim", {"tr": "Yenileme", "en": "Refresh"}, ARALIK_SECENEKLERI, aralik))
    return {"ad": ad, "aciklama": aciklama, "grup": grup, "hucre": hucre, "min_hucre": min_hucre,
            "kaynak": kaynak, "ciz": cizici, "alanlar": alanlar}


GRUPLAR = collections.OrderedDict([
    ("sistem", {"tr": "Sistem", "en": "System"}),
    ("ag", {"tr": "Ağ", "en": "Network"}),
    ("guvenlik", {"tr": "Güvenlik ve aygıtlar", "en": "Security and devices"}),
    ("gunluk", {"tr": "Günlük", "en": "Everyday"}),
])

PING_SECENEKLERI = [("gecit", {"tr": "Yalnız ağ geçidi (internete çıkmaz)", "en": "Gateway only (stays offline)"}),
                    ("1.1.1.1", "1.1.1.1 (Cloudflare)"), ("9.9.9.9", "9.9.9.9 (Quad9)"), ("8.8.8.8", "8.8.8.8 (Google)")]

TURLER = collections.OrderedDict([
    ("sistem", _tur({"tr": "Sistem Monitörü", "en": "System Monitor"},
                    {"tr": "İşlemci grafiği, çekirdek başına yük, bellek ve sistem yükü.",
                     "en": "CPU graph, per-core load, memory and load average."},
                    "sistem", (3, 2), (3, 2), ("cpu", "bellek", "yuk"), ciz.ciz_sistem)),
    ("bellek", _tur({"tr": "Bellek", "en": "Memory"},
                    {"tr": "RAM kullanımı; uygulama, önbellek ve zram ayrımı.",
                     "en": "RAM usage with apps, cache and zram breakdown."},
                    "sistem", (3, 2), (3, 2), ("bellek",), ciz.ciz_bellek)),
    ("surec", _tur({"tr": "İşlemler", "en": "Processes"},
                   {"tr": "En çok işlemci ya da bellek kullanan programlar.", "en": "Programs using the most CPU or memory."},
                   "sistem", (3, 2), (3, 2), ("surec",), ciz.ciz_surec,
                   [("sirala", "secim", {"tr": "Sıralama", "en": "Sort by"},
                     [("cpu", {"tr": "İşlemci", "en": "CPU"}), ("bellek", {"tr": "Bellek", "en": "Memory"})], "cpu")],
                   aralik=5)),
    ("sicaklik", _tur({"tr": "Sıcaklıklar", "en": "Temperatures"},
                      {"tr": "İşlemci, ekran kartı ve disk sıcaklıkları; en sıcak değerin grafiği.",
                       "en": "CPU, graphics and drive temperatures with a graph of the hottest."},
                      "sistem", (3, 3), (3, 2), ("sicaklik",), ciz.ciz_sicaklik,
                      [("birim", "secim", {"tr": "Birim", "en": "Unit"}, [("C", "°C"), ("F", "°F")], "C")], aralik=5)),
    ("disk", _tur({"tr": "Disk", "en": "Disk"},
                  {"tr": "Okuma/yazma hızı ve disklerin doluluğu (USB dahil).",
                   "en": "Read/write speed and usage of drives (including USB)."},
                  "sistem", (3, 2), (3, 2), ("disk",), ciz.ciz_disk)),
    ("gpu", _tur({"tr": "Ekran Kartı", "en": "Graphics Card"},
                 {"tr": "Grafik işlemcisinin yükü, frekansı ve sıcaklığı (Intel, AMD).",
                  "en": "Graphics load, clock and temperature (Intel, AMD)."},
                 "sistem", (3, 2), (3, 2), ("gpu",), ciz.ciz_gpu)),
    ("sistem_bilgi", _tur({"tr": "Sistem Bilgisi", "en": "System Info"},
                          {"tr": "Cihaz adı, sistem, çekirdek, açık kalma süresi, IP ve donanım.",
                           "en": "Hostname, OS, kernel, uptime, IP and hardware."},
                          "sistem", (3, 2), (3, 2), ("sistem_bilgi",), ciz.ciz_sistem_bilgi, aralik=10)),
    ("pil", _tur({"tr": "Pil", "en": "Battery"},
                 {"tr": "Dizüstü pilinin doluluğu, kalan süre ve pil sağlığı.",
                  "en": "Laptop battery level, time left and battery health."},
                 "sistem", (3, 1), (3, 1), ("pil",), ciz.ciz_pil, aralik=30)),
    ("ag_hiz", _tur({"tr": "Ağ Trafiği", "en": "Network Traffic"},
                    {"tr": "Anlık indirme/yükleme hızı ve grafiği.", "en": "Live download/upload speed with a graph."},
                    "ag", (3, 2), (3, 2), ("ag",), ciz.ciz_ag_hiz,
                    [("arayuz", "arayuz", {"tr": "Ağ arayüzü", "en": "Interface"}, None, "otomatik")])),
    ("ag_bilgi", _tur({"tr": "Ağ Kimliği", "en": "Network Identity"},
                      {"tr": "IP adresi, ağ geçidi, DNS, MAC ve Wi-Fi sinyali.",
                       "en": "IP address, gateway, DNS, MAC and Wi-Fi signal."},
                      "ag", (3, 2), (3, 2), ("ag_bilgi",), ciz.ciz_ag_bilgi, aralik=5)),
    ("ping", _tur({"tr": "Gecikme (Ping)", "en": "Latency (Ping)"},
                  {"tr": "Ağ geçidine gecikme ve paket kaybı; istersen bir internet adresi.",
                   "en": "Latency and packet loss to the gateway, optionally to an internet address."},
                  "ag", (3, 2), (3, 2), ("ping",), ciz.ciz_ping,
                  [("hedef", "secim", {"tr": "İnternet hedefi", "en": "Internet target"}, PING_SECENEKLERI, "gecit")])),
    ("wifi", _tur({"tr": "Yakındaki Wi-Fi Ağları", "en": "Nearby Wi-Fi"},
                  {"tr": "Çevredeki kablosuz ağların sinyali ve şifrelemesi. Şifresiz ve WEP ağlar kırmızı.",
                   "en": "Signal and encryption of nearby networks. Open and WEP networks in red."},
                  "ag", (3, 3), (3, 2), ("wifi",), ciz.ciz_wifi, aralik=10)),
    ("ag_cihaz", _tur({"tr": "Ağdaki Cihazlar", "en": "Network Devices"},
                      {"tr": "Kendi yerel ağındaki cihazlar: IP, MAC, ad, üretici. Tarama senin onayınla.",
                       "en": "Devices on your own network: IP, MAC, name, vendor. Scans only with your consent."},
                      "ag", (3, 3), (3, 2), ("ag", "cihaz"), ciz.ciz_ag_cihaz,
                      [("oto_tara", "secim", {"tr": "Otomatik tarama", "en": "Auto scan"},
                        [(0, {"tr": "Kapalı", "en": "Off"}), (5, {"tr": "5 dakikada bir", "en": "Every 5 minutes"}),
                         (15, {"tr": "15 dakikada bir", "en": "Every 15 minutes"})], 0)], aralik=5)),
    ("guvenlik", _tur({"tr": "Güvenlik Durumu", "en": "Security Status"},
                      {"tr": "Güvenlik duvarı, SSH, Fail2ban, CarotPot, açık portlar ve başarısız girişler.",
                       "en": "Firewall, SSH, Fail2ban, CarotPot, open ports and failed logins."},
                      "guvenlik", (3, 2), (3, 2), ("guvenlik",), ciz.ciz_guvenlik, aralik=10)),
    ("baglanti", _tur({"tr": "Açık Portlar", "en": "Open Ports"},
                      {"tr": "Dinleyen TCP/UDP portları; ağa açık olanlar kırmızı.",
                       "en": "Listening TCP/UDP ports; ones open to the network in red."},
                      "guvenlik", (3, 3), (3, 2), ("baglanti",), ciz.ciz_baglanti, aralik=5)),
    ("usb", _tur({"tr": "USB Aygıtları", "en": "USB Devices"},
                 {"tr": "Takılı USB aygıtları. Yeni takılanlar sarı işaretlenir.",
                  "en": "Attached USB devices. New ones are marked yellow."},
                 "guvenlik", (3, 3), (3, 2), ("usb",), ciz.ciz_usb,
                 [("hub", "acik", {"tr": "Hub'ları göster", "en": "Show hubs"}, None, False)])),
    ("bluetooth", _tur({"tr": "Bluetooth", "en": "Bluetooth"},
                       {"tr": "Bağdaştırıcı durumu, bağlı ve eşleşmiş aygıtlar.",
                        "en": "Adapter state, connected and paired devices."},
                       "guvenlik", (3, 2), (3, 2), ("bluetooth",), ciz.ciz_bluetooth, aralik=5)),
    ("saat", _tur({"tr": "Saat", "en": "Clock"},
                  {"tr": "Büyük, okunaklı saat ve tarih.", "en": "Large, readable time and date."},
                  "gunluk", (3, 1), (2, 1), (), ciz.ciz_saat,
                  [("saniye", "acik", {"tr": "Saniyeyi göster", "en": "Show seconds"}, None, False),
                   ("tarih", "acik", {"tr": "Tarihi göster", "en": "Show date"}, None, True)], aralik=None)),
    ("takvim", _tur({"tr": "Takvim", "en": "Calendar"},
                    {"tr": "Ay görünümü; bugün vurgulu.", "en": "Month view with today highlighted."},
                    "gunluk", (3, 3), (2, 2), (), ciz.ciz_takvim,
                    [("hafta_basi", "secim", {"tr": "Hafta başlangıcı", "en": "Week starts on"},
                      [("pazartesi", {"tr": "Pazartesi", "en": "Monday"}), ("pazar", {"tr": "Pazar", "en": "Sunday"})],
                      "pazartesi"),
                     ("hafta_no", "acik", {"tr": "Hafta numaraları", "en": "Week numbers"}, None, False)], aralik=None)),
    ("terim", _tur({"tr": "Günün Terimi", "en": "Term of the Day"},
                   {"tr": "CarotOS sözlüğünden her gün bir siber güvenlik ya da Linux terimi.",
                    "en": "A security or Linux term from the CarotOS glossary every day."},
                   "gunluk", (3, 2), (3, 2), ("terim",), ciz.ciz_terim, aralik=None)),
])

# zaman ilerledikce (veri olmadan) yeniden cizilecek turler ve periyotlari (saniye)
ZAMANLI = {"saat": 1, "takvim": 60, "terim": 600}

BOYUT_ONAYARLARI = [("kucuk", {"tr": "Küçük", "en": "Small"}), ("orta", {"tr": "Orta", "en": "Medium"}),
                    ("buyuk", {"tr": "Büyük", "en": "Large"})]


def onayar_hucre(tur, onayar):
    b = TURLER[tur]
    if onayar == "kucuk":
        return b["min_hucre"]
    if onayar == "buyuk":
        return (b["hucre"][0] + 1, b["hucre"][1] + 1)
    return b["hucre"]


def varsayilan_ayar(tur):
    return {a[0]: a[4] for a in TURLER[tur]["alanlar"]}


def semalar():
    return TURLER


def oku(yol=None):
    return duzen.oku(TURLER, yol)


def tur_sayilari(yol=None):
    return duzen.tur_sayilari(TURLER, yol)


# ---------------------------------------------------------------------------
# Gunun terimi (CarotOS GSD)
# ---------------------------------------------------------------------------

_GSD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gsd")
ONCELIKLI = ("guvenlik", "ag", "linux", "kriptografi")


def gunun_terimi(gun=None, kaydirma=0):
    """Tarihe gore sabit, her gun degisen bir terim; sozluk yoksa None. kaydirma: 'sonraki' dugmesi."""
    try:
        if _GSD not in sys.path:
            sys.path.append(_GSD)
        import terimler
    except ImportError:
        return None
    liste = [t for t in terimler.tumu() if t["kategori"] in ONCELIKLI]
    if not liste:
        return None
    gun = gun or datetime.date.today()
    # 7 ile carpim: ardisik gunlerde ayni kategoriden art arda terim gelmesin
    t = liste[(gun.toordinal() * 7 + kaydirma) % len(liste)]
    return {"baslik": t["baslik"], "kisa": t["kisa"], "aciklama": t.get("aciklama"), "ornek": t.get("ornek"),
            "kategori": terimler.KATEGORILER[t["kategori"]]["ad"]}


# ---------------------------------------------------------------------------
# Onizleme verisi (Magaza ve testler): uydurma ama gercekci ornek; sisteme dokunmaz
# ---------------------------------------------------------------------------

def ornek_toplayici():
    v = veri.Toplayici(kok=os.path.join(os.path.dirname(__file__), "yok"))
    s = v.son
    s["cpu"] = {"toplam": 0.23, "cekirdekler": [0.3, 0.12, 0.45, 0.2]}
    s["bellek"] = {"toplam": 4 << 30, "kullanilan": 1 << 30, "gercek": 700 << 20, "onbellek": 900 << 20,
                   "swap_toplam": 2 << 30, "swap_kul": 60 << 20, "oran": 0.25}
    s["yuk"] = {"yuk": [0.42, 0.38, 0.30], "acik": 8100, "cekirdek": 4}
    s["sicaklik"] = [{"anahtar": "islemci", "c": 52.0}, {"anahtar": "cekirdek", "c": 50.0},
                     {"anahtar": "nvme", "c": 38.0}]
    s["ag"] = {"arayuz": "wlan0", "rx": 384000, "tx": 52000, "rx_top": 215 << 20, "tx_top": 18 << 20,
               "ip": "192.168.1.112", "onek": 24, "durum": "up"}
    s["disk"] = {"oku": 1.2e6, "yaz": 3.4e5, "diskler": ["sda"],
                 "baglar": [{"ad": "/", "toplam": 64 << 30, "kullanilan": 14 << 30, "oran": 0.22}]}
    surecler = [{"ad": "firefox-esr", "cpu": 0.11, "rss": 420 << 20}, {"ad": "xfwm4", "cpu": 0.02, "rss": 48 << 20},
                {"ad": "thunar", "cpu": 0.01, "rss": 40 << 20}, {"ad": "xfce4-panel", "cpu": 0.0, "rss": 36 << 20}]
    s["surec"] = {"cpu": surecler, "bellek": surecler}
    s["cihaz"] = [
        {"ip": "192.168.1.1", "mac": "a4:2b:b0:11:22:33", "ad": "", "uretici": "TP-Link", "gecit": True,
         "durum": "REACHABLE"},
        {"ip": "192.168.1.24", "mac": "3c:22:fb:aa:bb:cc", "ad": "ogretmen-pc", "uretici": "Apple",
         "durum": "REACHABLE"},
        {"ip": "192.168.1.52", "mac": "8e:1f:64:9a:bc:de", "ad": "", "uretici": "", "rastgele": True, "durum": "STALE"}]
    s["ag_bilgi"] = dict(s["ag"], ana_bilgisayar="carotos", gecit="192.168.1.1", dns=["192.168.1.1"],
                         mac="c0:74:2b:00:00:01", ssid="Okul-Lab", sinyal=82)
    s["wifi"] = {"aglar": [
        {"bagli": True, "ssid": "Okul-Lab", "sinyal": 82, "guvenlik": "WPA2", "kanal": "6", "bssid": ""},
        {"bagli": False, "ssid": "Kutuphane", "sinyal": 64, "guvenlik": "WPA2 WPA3", "kanal": "11", "bssid": ""},
        {"bagli": False, "ssid": "Misafir", "sinyal": 51, "guvenlik": "", "kanal": "1", "bssid": ""},
        {"bagli": False, "ssid": "EskiModem", "sinyal": 30, "guvenlik": "WEP", "kanal": "3", "bssid": ""}]}
    s["ping"] = {"gecit": {"ms": 2.4, "yontem": "icmp", "adres": "192.168.1.1"}}
    s["usb"] = [{"vid": "30de", "pid": "6545", "urun": "TransMemory", "uretici": "KIOXIA", "sinif": "08",
                 "hiz": 5000, "hub": False, "yeni": True},
                {"vid": "046d", "pid": "c534", "urun": "USB Receiver", "uretici": "Logitech", "sinif": "03",
                 "hiz": 12, "hub": False, "yeni": False}]
    s["guvenlik"] = {"ufw_kurulu": True, "ufw_acik": True, "acik_port": 0, "basarisiz": 0,
                     "servis": {"ufw": "active", "ssh": "inactive", "fail2ban": "active", "carotpot": "inactive"}}
    s["gpu"] = [{"ad": "card0", "tur": "gpu", "surucu": "i915", "satici": "Intel", "cur_mhz": 450, "max_mhz": 1100,
                 "yuk": None, "vram": (None, None), "isi": None, "oran": 0.41}]
    s["bluetooth"] = {"durum": "tamam", "engelli": False, "acik": True, "servis": True,
                      "bagli": [{"mac": "AC:12:2F:4B:9E:01", "ad": "Kulaklik"}],
                      "eslesmis": [{"mac": "F4:7B:09:22:10:3C", "ad": "Klavye K380"}]}
    s["baglanti"] = {"dinleyen": [{"proto": "tcp", "port": 22, "herkese": True},
                                  {"proto": "tcp", "port": 631, "herkese": False},
                                  {"proto": "udp", "port": 5353, "herkese": True}], "kurulu": 7}
    s["pil"] = [{"ad": "BAT0", "oran": 0.68, "durum": "Discharging", "kalan": 9800, "saglik": 0.91}]
    s["sistem_bilgi"] = {"os": "CarotOS 1.4", "cekirdek": "6.12.48", "mimari": "x86_64", "model": "ThinkPad",
                         "islemci": "Intel Core i5", "kullanici": "ogrenci", "ana": "carotos", "acik": 8100,
                         "ip": "192.168.1.112", "arayuz": "wlan0", "ram": 4 << 30, "cekirdek_sayisi": 4}
    s["terim"] = gunun_terimi(datetime.date(2026, 1, 3))
    for i in range(veri.GECMIS):
        f = i / float(veri.GECMIS)
        v.gecmis["cpu"].append(0.18 + 0.12 * math.sin(f * 9) + 0.08 * math.sin(f * 23))
        v.gecmis["bellek"].append(0.25 + 0.02 * math.sin(f * 4))
        v.gecmis["rx:wlan0"].append(max(0.0, 380e3 * (0.5 + 0.5 * math.sin(f * 7))))
        v.gecmis["tx:wlan0"].append(max(0.0, 60e3 * (0.5 + 0.5 * math.sin(f * 5 + 1))))
        v.gecmis["d_oku"].append(max(0.0, 2e6 * (0.5 + 0.5 * math.sin(f * 6))))
        v.gecmis["d_yaz"].append(max(0.0, 0.8e6 * (0.5 + 0.5 * math.sin(f * 4 + 2))))
        v.gecmis["isi_maks"].append(48 + 5 * math.sin(f * 5))
        v.gecmis["ping:gecit"].append(2 + 1.2 * abs(math.sin(f * 13)))
        v.gecmis["gpu:card0"].append(0.3 + 0.2 * math.sin(f * 6))
    return v


def ciz_kart(cr, w, h, tur, ayar, v):
    """Tek karti cizer (surec, onizleme ve testler icin ortak)."""
    t = ciz.Tuval(cr, w, h, ayar)
    TURLER[tur]["ciz"](t, v)
    return t


def hata_karti(cr, w, h, tur, ayar, hata):
    t = ciz.Tuval(cr, w, h, ayar)
    ust = t.kart(T(TURLER[tur]["ad"]))
    t.yaz("⚠ %s: %s" % (type(hata).__name__, str(hata)[:80]), 16, ust + 6, 10, t.kirmizi, genislik=w - 32, satir=3)
