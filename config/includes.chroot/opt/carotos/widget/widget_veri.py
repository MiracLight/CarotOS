# -*- coding: utf-8 -*-
"""Masaustu widget'lari: veri toplayicilar (GTK'siz, yalniz standart kutuphane).

Kurallar:
  - Cogu veri /proc ve /sys'ten okunur. Alt surec ya da ag gerektirenler (ip neigh, nmcli, ping, bluetoothctl,
    systemctl, journalctl, nmap, ters DNS) ANA DONGUDE CALISMAZ: ArkaIs ile zaman asimli olarak is parcaciginda yurur.
  - Kabuk (shell) kullanilmaz, root gerekmez, komutlar sabit dizinlerden tam yoluyla calistirilir.
  - Hicbir kaynak internete kendiliginden cikmaz; internet ping hedefi ve ag taramasi kullanicinin secimidir.
  - "kok" ile /proc ve /sys baska bir dizinden okunabilir (testler icin).
"""
from __future__ import annotations

import collections
import json
import os
import queue
import socket
import struct
import subprocess
import sys
import threading
import time

GECMIS = 60                         # grafiklerde tutulan ornek sayisi
ORTAM = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
ARAC_DIZINLERI = ("/usr/bin", "/usr/sbin", "/bin", "/sbin")
TARAMA_EN_BUYUK_ONEK = 24           # yalniz kendi /24 ag: etik kurali /24ten genisini disarisi sayar
_HATA_SOYLENDI = set()
# DHCP istemcisi (68, 546) ve mDNS (5353): Sistem Sagligi ile ayni olcu, "aga acik hizmet" sayilmaz
BEKLENEN_UDP = (68, 546, 5353)


def arac(ad):
    """Sistem aracinin tam yolu ya da None (PATH'e bakilmaz)."""
    for d in ARAC_DIZINLERI:
        p = os.path.join(d, ad)
        if os.access(p, os.X_OK):
            return p
    return None


def komut(argv, zaman=4):
    """Zaman asimli alt surec. YALNIZCA is parcaciginda cagrilmali."""
    return subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=zaman, env=dict(ORTAM),
                          stdin=subprocess.DEVNULL)


def hata_bildir(ad, e):
    """Ayni kaynagin hatasi bir kez stderr'e (oturum gunlugune) yazilir."""
    if ad not in _HATA_SOYLENDI:
        _HATA_SOYLENDI.add(ad)
        print("carotos-widget: %s: %s: %s" % (ad, type(e).__name__, e), file=sys.stderr)


def nm_bol(s):
    """nmcli -t satirini ':' ile boler; '\\:' ve '\\\\' kacislarini cozer."""
    alan, cur, i = [], [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            cur.append(s[i + 1])
            i += 2
            continue
        if c == ":":
            alan.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    alan.append("".join(cur))
    return alan


class ArkaIs:
    """Ana donguyu bloklamadan, en fazla `aralik` saniyede bir arka planda calisan is."""

    def __init__(self, ad, islev, aralik, bildir=None):
        self.ad, self.islev, self.aralik, self.bildir = ad, islev, aralik, bildir
        self.sonuc = None
        self.surum = 0                 # her yeni sonucta artar
        self.zaman = -1e9
        self.calisiyor = False

    def tetikle(self, zorla=False):
        simdi = time.monotonic()
        if self.calisiyor or (not zorla and simdi - self.zaman < self.aralik):
            return False
        self.calisiyor = True
        self.zaman = simdi
        threading.Thread(target=self._calis, name="widget-" + self.ad, daemon=True).start()
        return True

    def _calis(self):
        try:
            s = self.islev()
            self.sonuc = s
            self.surum += 1
        except Exception as e:  # noqa: BLE001 - arka plan isi sureci dusurmesin
            hata_bildir(self.ad, e)
        finally:
            self.calisiyor = False
            self.zaman = time.monotonic()
            if self.bildir:
                self.bildir()


SICAKLIK_ADLARI = {
    "islemci": {"tr": "İşlemci", "en": "CPU"},
    "cekirdek": {"tr": "En sıcak çekirdek", "en": "Hottest core"},
    "nvme": {"tr": "NVMe disk", "en": "NVMe drive"},
    "disk": {"tr": "Disk", "en": "Drive"},
    "ekran": {"tr": "Ekran kartı", "en": "Graphics"},
    "anakart": {"tr": "Anakart", "en": "Board"},
    "wifi": {"tr": "Wi-Fi", "en": "Wi-Fi"},
    "yonga": {"tr": "Yonga seti", "en": "Chipset"},
    "bigcore": {"tr": "Büyük çekirdekler", "en": "Big cores"},
    "littlecore": {"tr": "Küçük çekirdekler", "en": "Little cores"},
    "soc": {"tr": "SoC", "en": "SoC"}, "gpu": {"tr": "GPU", "en": "GPU"}, "npu": {"tr": "NPU", "en": "NPU"},
    "center": {"tr": "Merkez", "en": "Center"},
}

_CIP_ADLARI = (("coretemp", "islemci"), ("k10temp", "islemci"), ("zenpower", "islemci"), ("cpu", "islemci"),
               ("nvme", "nvme"), ("drivetemp", "disk"), ("amdgpu", "ekran"), ("nouveau", "ekran"),
               ("radeon", "ekran"), ("acpitz", "anakart"), ("iwlwifi", "wifi"), ("ath", "wifi"),
               ("pch_", "yonga"))


class Toplayici:
    """Tum veri kaynaklari. Her yontem en son degeri dondurur ve self.son'a yazar; gecmis self.gecmis'te."""

    def __init__(self, kok="/"):
        self.kok = kok
        self.gecmis = collections.defaultdict(lambda: collections.deque(maxlen=GECMIS))
        self.son = {}
        self.degisti = None             # arka plan isi bitince cagrilir (baska is parcacigindan)
        self._cpu_onceki = None
        self._ag_onceki = {}
        self._disk_onceki = None
        self._surec_onceki = {}
        self._surec_zaman = None
        self._cihazlar = {}             # ip -> {ip, mac, ad, uretici, durum, gorulme, gecit}
        self._uretici_cache = {}
        self._ad_cache = {}
        self._ad_kuyrugu = queue.Queue(maxsize=256)
        self._ad_isci = None
        self._kilit = threading.Lock()
        self.tarama_suruyor = False
        self._usb_ilk = {}
        self._usb_tarandi = False
        self._sabit = {}
        self._ping_hedefler = ()
        self._ping_islenen = 0
        self._neigh_islenen = 0
        b = self._bildir
        self._neigh = ArkaIs("komsu", self._neigh_oku, 15, b)
        self._nm_is = ArkaIs("nmcli", self._nm_oku, 30, b)
        self._wifi_is = ArkaIs("wifi", self._wifi_oku, 20, b)
        self._ping_is = ArkaIs("ping", self._ping_tur, 2, b)
        self._bt_is = ArkaIs("bluetooth", self._bt_oku, 15, b)
        self._guv_is = ArkaIs("guvenlik", self._guvenlik_oku, 60, b)

    def _bildir(self):
        if self.degisti:
            self.degisti()

    def yol(self, mutlak):
        return os.path.join(self.kok, mutlak.lstrip("/"))

    def oku(self, mutlak, varsayilan=""):
        try:
            with open(self.yol(mutlak), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return varsayilan

    def listele(self, mutlak):
        try:
            return sorted(os.listdir(self.yol(mutlak)))
        except OSError:
            return []

    def oku_int(self, mutlak):
        v = self.oku(mutlak).strip()
        return int(v) if v.lstrip("-").isdigit() else None

    # -- islemci, bellek, yuk ------------------------------------------------
    def cpu(self):
        satirlar = [s.split() for s in self.oku("/proc/stat").splitlines() if s.startswith("cpu")]
        simdi = {s[0]: [int(v) for v in s[1:9]] for s in satirlar if len(s) >= 5}
        sonuc = {"toplam": 0.0, "cekirdekler": []}
        onceki = self._cpu_onceki
        for ad in sorted(simdi, key=lambda a: (a != "cpu", len(a), a)):
            a, b = (onceki or {}).get(ad), simdi[ad]
            o = 0.0
            if a:
                bos = (b[3] + (b[4] if len(b) > 4 else 0)) - (a[3] + (a[4] if len(a) > 4 else 0))
                top = sum(b) - sum(a)
                o = 0.0 if top <= 0 else max(0.0, min(1.0, 1.0 - bos / float(top)))
            if ad == "cpu":
                sonuc["toplam"] = o
            else:
                sonuc["cekirdekler"].append(o)
        self._cpu_onceki = simdi
        self.gecmis["cpu"].append(sonuc["toplam"])
        self.son["cpu"] = sonuc
        return sonuc

    def bellek(self):
        m = {}
        for s in self.oku("/proc/meminfo").splitlines():
            k, _, v = s.partition(":")
            p = v.split()
            if p and p[0].isdigit():
                m[k] = int(p[0]) * 1024
        top = m.get("MemTotal") or 1
        kul = max(0, top - m.get("MemAvailable", top))
        onbellek = m.get("Cached", 0) + m.get("Buffers", 0) + m.get("SReclaimable", 0)
        swt, swb = m.get("SwapTotal", 0), m.get("SwapFree", 0)
        sonuc = {"toplam": top, "kullanilan": kul, "gercek": max(0, top - m.get("MemFree", 0) - onbellek),
                 "onbellek": onbellek, "swap_toplam": swt, "swap_kul": max(0, swt - swb), "oran": kul / float(top)}
        self.gecmis["bellek"].append(sonuc["oran"])
        self.son["bellek"] = sonuc
        return sonuc

    def yuk(self):
        p = self.oku("/proc/loadavg").split()
        u = self.oku("/proc/uptime").split()
        try:
            yuk = [float(x) for x in p[:3]] if len(p) >= 3 else [0.0, 0.0, 0.0]
            acik = float(u[0]) if u else 0.0
        except ValueError:
            yuk, acik = [0.0, 0.0, 0.0], 0.0
        sonuc = {"yuk": yuk, "acik": acik, "cekirdek": os.cpu_count() or 1}
        self.son["yuk"] = sonuc
        return sonuc

    # -- sicaklik ------------------------------------------------------------
    def sicaklik(self):
        sonuc = self._hwmon_sicaklik() or self._bolge_sicaklik()
        for s in sonuc:
            self.gecmis["isi:" + s["anahtar"]].append(s["c"])
        if sonuc:
            self.gecmis["isi_maks"].append(max(s["c"] for s in sonuc))
        self.son["sicaklik"] = sonuc
        return sonuc

    @staticmethod
    def _gecerli_isi(mc):
        return mc is not None and mc != 0 and -20000 < mc < 150000

    def _hwmon_sicaklik(self):
        sonuc = []
        for h in self.listele("/sys/class/hwmon"):
            d = "/sys/class/hwmon/" + h
            cip = self.oku(d + "/name").strip()
            tur = next((t for on, t in _CIP_ADLARI if cip.startswith(on)), None)
            okumalar = []
            for f in self.listele(d):
                if f.startswith("temp") and f.endswith("_input"):
                    mc = self.oku_int(d + "/" + f)
                    if self._gecerli_isi(mc):
                        okumalar.append((self.oku(d + "/" + f[:-6] + "_label").strip(), mc / 1000.0))
            if not okumalar:
                continue
            if tur == "islemci":
                paket = [c for et, c in okumalar if et.lower().startswith(("package", "tctl", "tdie"))]
                cekirdek = [c for et, c in okumalar if et.lower().startswith("core")]
                sonuc.append({"anahtar": "islemci", "c": max(paket or [c for _e, c in okumalar])})
                if cekirdek:
                    sonuc.append({"anahtar": "cekirdek", "c": max(cekirdek)})
                continue
            if tur is None:
                tur = cip.replace("-thermal", "").replace("_thermal", "") or h
                tur = tur.rstrip("0123456789") if tur.startswith(("bigcore", "gpu", "npu")) else tur
            sonuc.append({"anahtar": tur, "c": max(c for _e, c in okumalar)})
        return self._birlestir(sonuc)

    def _bolge_sicaklik(self):
        sonuc = []
        for a in self.listele("/sys/class/thermal"):
            if not a.startswith("thermal_zone"):
                continue
            d = "/sys/class/thermal/" + a
            mc = self.oku_int(d + "/temp")
            tur = self.oku(d + "/type").strip().replace("-thermal", "")
            if not self._gecerli_isi(mc) or not tur:
                continue
            anahtar = {"x86_pkg_temp": "islemci", "acpitz": "anakart"}.get(tur)
            if anahtar is None:
                anahtar = "bigcore" if tur.startswith("bigcore") else tur
            sonuc.append({"anahtar": anahtar, "c": mc / 1000.0})
        return self._birlestir(sonuc)

    @staticmethod
    def _birlestir(liste):
        """Ayni turden birden cok okuma varsa en sicagi kalir."""
        en = collections.OrderedDict()
        for s in liste:
            if s["anahtar"] not in en or s["c"] > en[s["anahtar"]]["c"]:
                en[s["anahtar"]] = s
        return sorted(en.values(), key=lambda s: -s["c"])

    # -- ag ------------------------------------------------------------------
    def varsayilan_arayuz(self):
        for s in self.oku("/proc/net/route").splitlines()[1:]:
            p = s.split()
            if len(p) > 2 and p[1] == "00000000" and p[0] != "lo":
                return p[0]
        liste = self.arayuzler()
        return liste[0] if liste else "lo"

    def arayuzler(self):
        return [a for a in (s.split(":")[0].strip() for s in self.oku("/proc/net/dev").splitlines()[2:])
                if a and a != "lo"]

    @staticmethod
    def ipv4(arayuz):
        """(ip, onek) ya da (None, None)."""
        try:
            import fcntl
            sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                istek = struct.pack("256s", arayuz[:15].encode())
                ip = socket.inet_ntoa(fcntl.ioctl(sk.fileno(), 0x8915, istek)[20:24])
                maske = socket.inet_ntoa(fcntl.ioctl(sk.fileno(), 0x891b, istek)[20:24])
            finally:
                sk.close()
            return ip, sum(bin(int(x)).count("1") for x in maske.split("."))
        except (OSError, ImportError, UnicodeError):
            return None, None

    def ag(self, arayuz=None):
        arayuz = arayuz if arayuz and arayuz != "otomatik" else self.varsayilan_arayuz()
        rx = tx = 0
        for s in self.oku("/proc/net/dev").splitlines()[2:]:
            ad, _, v = s.partition(":")
            p = v.split()
            if ad.strip() == arayuz and len(p) > 8:
                rx, tx = int(p[0]), int(p[8])
        simdi = time.monotonic()
        onceki = self._ag_onceki.get(arayuz)
        hrx = htx = 0.0
        if onceki:
            dt = max(0.001, simdi - onceki[0])
            hrx, htx = max(0, rx - onceki[1]) / dt, max(0, tx - onceki[2]) / dt
        self._ag_onceki[arayuz] = (simdi, rx, tx)
        self.gecmis["rx:" + arayuz].append(hrx)
        self.gecmis["tx:" + arayuz].append(htx)
        ip, onek = self.ipv4(arayuz)
        sonuc = {"arayuz": arayuz, "rx": hrx, "tx": htx, "rx_top": rx, "tx_top": tx, "ip": ip, "onek": onek,
                 "durum": self.oku("/sys/class/net/%s/operstate" % arayuz).strip()}
        self.son["ag:" + arayuz] = sonuc
        return sonuc

    def gecit(self):
        for s in self.oku("/proc/net/route").splitlines()[1:]:
            p = s.split()
            if len(p) > 2 and p[1] == "00000000" and p[0] != "lo":
                try:
                    return socket.inet_ntoa(struct.pack("<L", int(p[2], 16)))
                except (ValueError, struct.error):
                    return None
        return None

    # -- disk ----------------------------------------------------------------
    def disk(self):
        okunan = yazilan = 0
        diskler = []
        for s in self.oku("/proc/diskstats").splitlines():
            p = s.split()
            if len(p) < 10:
                continue
            ad = p[2]
            if ad.startswith(("loop", "ram", "zram", "sr", "dm-")) or not os.path.isdir(self.yol("/sys/block/" + ad)):
                continue
            diskler.append(ad)
            okunan += int(p[5]) * 512
            yazilan += int(p[9]) * 512
        simdi = time.monotonic()
        ho = hy = 0.0
        if self._disk_onceki:
            dt = max(0.001, simdi - self._disk_onceki[0])
            ho = max(0, okunan - self._disk_onceki[1]) / dt
            hy = max(0, yazilan - self._disk_onceki[2]) / dt
        self._disk_onceki = (simdi, okunan, yazilan)
        self.gecmis["d_oku"].append(ho)
        self.gecmis["d_yaz"].append(hy)
        sonuc = {"oku": ho, "yaz": hy, "diskler": diskler, "baglar": self._baglar()}
        self.son["disk"] = sonuc
        return sonuc

    def _baglar(self):
        """Yalniz yerel aygit baglari (/dev/...): ag paylasimlari ana donguyu kilitleyebilirdi."""
        baglar, gorulen = [], set()
        for s in self.oku("/proc/mounts").splitlines():
            p = s.split()
            if len(p) < 3 or not p[0].startswith("/dev/") or p[0].startswith("/dev/loop") or p[0] in gorulen:
                continue
            nokta = p[1].replace("\\040", " ")
            if nokta != "/" and not nokta.startswith(("/media/", "/run/media/", "/mnt/", "/home")):
                continue
            try:
                st = os.statvfs(self.yol(nokta) if self.kok != "/" else nokta)
            except (OSError, AttributeError):
                continue
            top = st.f_blocks * st.f_frsize
            if top <= 0:
                continue
            gorulen.add(p[0])
            bos = st.f_bavail * st.f_frsize
            baglar.append({"ad": "/" if nokta == "/" else os.path.basename(nokta), "toplam": top,
                           "kullanilan": top - bos, "oran": (top - bos) / float(top)})
        return baglar[:4]

    # -- surecler ------------------------------------------------------------
    def surecler(self, adet=8):
        simdi = time.monotonic()
        tik = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        sayfa = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
        ncpu = os.cpu_count() or 1
        dt = (simdi - self._surec_zaman) if self._surec_zaman else None
        yeni, liste = {}, []
        for p in self.listele("/proc"):
            if not p.isdigit():
                continue
            try:
                with open(self.yol("/proc/%s/stat" % p), "rb") as f:
                    st = f.read().decode("utf-8", "replace")
                with open(self.yol("/proc/%s/statm" % p), "rb") as f:
                    rss = int(f.read().split()[1]) * sayfa
                alan = st[st.rfind(")") + 2:].split()
                zaman = int(alan[11]) + int(alan[12])
            except (OSError, ValueError, IndexError):
                continue
            yeni[p] = zaman
            cpu = 0.0
            if dt and p in self._surec_onceki:
                cpu = max(0.0, (zaman - self._surec_onceki[p]) / float(tik) / dt / ncpu)
            if rss:                                   # cekirdek is parcaciklari atlanir
                liste.append({"ad": st[st.find("(") + 1:st.rfind(")")], "cpu": cpu, "rss": rss})
        self._surec_onceki, self._surec_zaman = yeni, simdi
        sonuc = {"cpu": sorted(liste, key=lambda s: (s["cpu"], s["rss"]), reverse=True)[:adet],
                 "bellek": sorted(liste, key=lambda s: s["rss"], reverse=True)[:adet]}
        self.son["surec"] = sonuc
        return sonuc

    # -- dinleyen portlar ----------------------------------------------------
    def _soketler(self, yol, v6):
        for s in self.oku(yol).splitlines()[1:]:
            p = s.split()
            if len(p) < 4:
                continue
            adr, _, port = p[1].partition(":")
            try:
                port = int(port, 16)
            except ValueError:
                continue
            if v6:
                herkese = adr == "0" * 32
                # ::1 ya da IPv4 eslemeli 127.x (::ffff:127.0.0.1)
                yerel = adr == "0" * 24 + "01000000" or (adr[:24] == "0000000000000000FFFF0000" and adr.endswith("7F"))
            else:
                herkese = adr == "00000000"
                yerel = adr.endswith("7F")
            yield port, p[3], herkese, yerel, p[2]

    def baglantilar(self):
        dinleyen, kurulu = {}, 0
        for yol, v6, proto in (("/proc/net/tcp", False, "tcp"), ("/proc/net/tcp6", True, "tcp"),
                               ("/proc/net/udp", False, "udp"), ("/proc/net/udp6", True, "udp")):
            for port, durum, herkese, yerel, uzak in self._soketler(yol, v6):
                if proto == "tcp":
                    if durum == "01":
                        kurulu += 1
                    if durum != "0A":
                        continue
                elif not (durum == "07" and set(uzak.partition(":")[0]) <= {"0"} and port < 32768):
                    continue
                k = (proto, port)
                # yalniz geri donguye baglananlar disindaki her dinleyici aga aciktir (belirli arayuz adresi dahil)
                dinleyen[k] = dinleyen.get(k, False) or not yerel
        liste = sorted(({"proto": k[0], "port": k[1], "herkese": v,
                         "beklenen": k[0] == "udp" and k[1] in BEKLENEN_UDP} for k, v in dinleyen.items()),
                       key=lambda d: (d["beklenen"], not d["herkese"], d["port"], d["proto"]))
        sonuc = {"dinleyen": liste, "kurulu": kurulu}
        self.son["baglanti"] = sonuc
        return sonuc

    # -- agdaki cihazlar -----------------------------------------------------
    def uretici(self, mac):
        on = mac.replace(":", "").replace("-", "").upper()[:6]
        if len(on) != 6 or any(c not in "0123456789ABCDEF" for c in on):
            return ""
        if on not in self._uretici_cache:
            ad = ""
            if int(on[1], 16) & 2:                      # yerel yonetilen (rastgele) MAC
                ad = None                               # arayuz "Rastgele MAC" yazar
            else:
                try:
                    with open(self.yol("/usr/share/nmap/nmap-mac-prefixes"), encoding="utf-8", errors="replace") as f:
                        for s in f:
                            if s.startswith(on):
                                ad = s[7:].strip()
                                break
                except OSError:
                    pass
            self._uretici_cache[on] = ad
        return self._uretici_cache[on]

    def _neigh_oku(self):
        ip_ = arac("ip")
        if not ip_:
            return []
        try:
            veri = json.loads(komut([ip_, "-j", "neigh", "show"]).stdout or "[]")
        except (OSError, subprocess.SubprocessError, ValueError):
            return []
        return self.komsulari_coz(veri)

    def komsulari_coz(self, veri):
        sonuc = []
        for d in veri if isinstance(veri, list) else []:
            if not isinstance(d, dict):
                continue
            ip, mac, durum = d.get("dst"), d.get("lladdr"), d.get("state") or []
            if not ip or not mac or ":" in ip or "FAILED" in durum or "INCOMPLETE" in durum:
                continue
            u = self.uretici(mac)
            sonuc.append({"ip": ip, "mac": mac.lower(), "durum": durum[0] if durum else "",
                          "uretici": u or "", "rastgele": u is None})
        return sonuc

    def _ad_coz_iscisi(self):
        while True:
            ip = self._ad_kuyrugu.get()
            try:
                ad = socket.gethostbyaddr(ip)[0].split(".")[0]
            except (OSError, UnicodeError):
                ad = ""
            with self._kilit:
                self._ad_cache[ip] = ad if ad and not ad.isdigit() else ""
            self._bildir()

    def _ad_iste(self, ip):
        """Ters ad cozumu tek isci parcaciginda yapilir (yuzlerce cihazda yuzlerce parcacik acilmaz)."""
        with self._kilit:
            if ip in self._ad_cache:
                return
            self._ad_cache[ip] = ""
        if self._ad_isci is None:
            self._ad_isci = threading.Thread(target=self._ad_coz_iscisi, name="widget-dns", daemon=True)
            self._ad_isci.start()
        try:
            self._ad_kuyrugu.put_nowait(ip)
        except queue.Full:
            pass

    def cihazlar(self, zorla=False):
        self._neigh.tetikle(zorla)
        if self._neigh.sonuc is not None and self._neigh.surum != self._neigh_islenen:
            self._neigh_islenen = self._neigh.surum
            gecit = self.gecit()
            for d in self._neigh.sonuc:
                g = self._cihazlar.setdefault(d["ip"], {})
                g.update(d, gorulme=time.time(), gecit=d["ip"] == gecit)
                self._ad_iste(d["ip"])
            for ip in [i for i, g in self._cihazlar.items() if time.time() - g.get("gorulme", 0) > 600]:
                del self._cihazlar[ip]
        with self._kilit:
            for ip, g in self._cihazlar.items():
                g["ad"] = self._ad_cache.get(ip, "")

        def anahtar(g):
            try:
                return (not g.get("gecit"), socket.inet_aton(g["ip"]))
            except OSError:
                return (True, b"")
        liste = sorted(self._cihazlar.values(), key=anahtar)
        self.son["cihaz"] = liste
        return liste

    def tarama_hedefi(self):
        """Taranacak yerel ag ('192.168.1.0/24') ya da None."""
        ag = self.ag()
        if not ag.get("ip") or not ag.get("onek") or ag["ip"].startswith("127."):
            return None
        onek = max(ag["onek"], TARAMA_EN_BUYUK_ONEK)
        ip = struct.unpack("!L", socket.inet_aton(ag["ip"]))[0]
        maske = (0xFFFFFFFF << (32 - onek)) & 0xFFFFFFFF
        return "%s/%d" % (socket.inet_ntoa(struct.pack("!L", ip & maske)), onek)

    def tara(self, hedef, bitince=None):
        """nmap -sn ile yerel agda ping taramasi (root gerekmez). Etik onay cagirandan beklenir."""
        nmap = arac("nmap")
        with self._kilit:
            if self.tarama_suruyor or not nmap or not hedef:
                return False
            self.tarama_suruyor = True

        def is_():
            try:
                subprocess.run([nmap, "-sn", "-n", "-T4", "--max-retries", "1", hedef], env=dict(ORTAM),
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=120)
            except (OSError, subprocess.SubprocessError) as e:
                hata_bildir("tarama", e)
            finally:
                self.tarama_suruyor = False
                self._neigh.zaman = -1e9          # komsu tablosunu hemen yeniden oku
                if bitince:
                    bitince()
        threading.Thread(target=is_, name="widget-tarama", daemon=True).start()
        return True

    # -- ag kimligi ----------------------------------------------------------
    def _nm_oku(self):
        nm = arac("nmcli")
        if not nm:
            return {}
        try:
            r = komut([nm, "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"])
        except (OSError, subprocess.SubprocessError):
            return {}
        for s in r.stdout.splitlines():
            p = nm_bol(s)
            if len(p) >= 3 and p[0] == "yes":
                return {"ssid": p[1], "sinyal": int(p[2]) if p[2].isdigit() else 0}
        return {}

    def ag_bilgi(self):
        a = self.son.get("ag") or self.ag()
        self._nm_is.tetikle()
        nm = self._nm_is.sonuc or {}
        dns = []
        metin = self.oku("/run/systemd/resolve/resolv.conf") or self.oku("/etc/resolv.conf")
        for s in metin.splitlines():
            p = s.split()
            if len(p) > 1 and p[0] == "nameserver":
                dns.append(p[1])
        sonuc = dict(a, ana_bilgisayar=socket.gethostname(), gecit=self.gecit() or "", dns=dns[:2],
                     mac=self.oku("/sys/class/net/%s/address" % a["arayuz"]).strip(),
                     ssid=nm.get("ssid", ""), sinyal=nm.get("sinyal"))
        self.son["ag_bilgi"] = sonuc
        return sonuc

    # -- yakindaki Wi-Fi -----------------------------------------------------
    def _wifi_oku(self):
        nm = arac("nmcli")
        if not nm:
            return {"hata": "nmcli"}
        try:
            r = komut([nm, "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,CHAN,BSSID", "dev", "wifi", "list",
                       "--rescan", "auto"], 8)
        except subprocess.TimeoutExpired:
            return {"hata": "zaman"}
        except (OSError, subprocess.SubprocessError):
            return {"hata": "nmcli"}
        return self.wifi_coz(r.stdout, r.returncode)

    @staticmethod
    def wifi_coz(cikti, donus=0):
        aglar = {}
        for s in cikti.splitlines():
            p = nm_bol(s)
            if len(p) < 6:
                continue
            ssid = p[1] or ""
            a = {"bagli": p[0].strip() == "*", "ssid": ssid, "sinyal": int(p[2]) if p[2].isdigit() else 0,
                 "guvenlik": "" if p[3].strip() in ("", "--") else p[3].strip(), "kanal": p[4], "bssid": p[5]}
            anahtar = ssid or p[5]
            onceki = aglar.get(anahtar)
            if onceki is None or a["bagli"] or (not onceki["bagli"] and a["sinyal"] > onceki["sinyal"]):
                aglar[anahtar] = a
        if not aglar and donus != 0:
            return {"hata": "aygit"}
        return {"aglar": sorted(aglar.values(), key=lambda a: (not a["bagli"], -a["sinyal"]))}

    def wifi(self, zorla=False):
        self._wifi_is.tetikle(zorla)
        self.son["wifi"] = self._wifi_is.sonuc or {"bekle": True}
        return self.son["wifi"]

    # -- gecikme -------------------------------------------------------------
    @staticmethod
    def ping_bir(hedef):
        """Milisaniye ya da None (yanit yok). ping yoksa TCP baglanti suresi (root gerekmez)."""
        ping = arac("ping")
        if ping:
            try:
                r = komut([ping, "-n", "-c1", "-W1", hedef], 3)
                for ayrac in ("time=", "time<"):
                    i = r.stdout.find(ayrac)
                    if i >= 0:
                        return float(r.stdout[i + 5:].split()[0].replace("ms", "")), "icmp"
                return None, "icmp"
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                pass
        for port in (53, 443, 80):
            t0 = time.monotonic()
            try:
                socket.create_connection((hedef, port), timeout=1.2).close()
                return (time.monotonic() - t0) * 1000.0, "tcp"
            except ConnectionRefusedError:            # RST de bir cevaptir: yol acik
                return (time.monotonic() - t0) * 1000.0, "tcp"
            except OSError:
                continue
        return None, "tcp"

    def _ping_tur(self):
        sonuc = {}
        g = self.gecit()
        if g:
            sonuc["gecit"] = self.ping_bir(g) + (g,)
        for h in self._ping_hedefler:
            sonuc[h] = self.ping_bir(h) + (h,)
        return sonuc

    def ping(self, hedefler=(), aralik=2):
        """hedefler bos ise YALNIZ ag gecidine bakilir (internete istek gitmez)."""
        hedefler = tuple(sorted(set(hedefler)))
        if hedefler != self._ping_hedefler:
            self._ping_hedefler = hedefler
            self._ping_is.zaman = -1e9
        self._ping_is.aralik = max(1, int(aralik))
        self._ping_is.tetikle()
        if self._ping_is.sonuc is not None and self._ping_is.surum != self._ping_islenen:
            self._ping_islenen = self._ping_is.surum
            for anahtar, (ms, _y, _a) in self._ping_is.sonuc.items():
                self.gecmis["ping:" + anahtar].append(ms if ms is not None else -1.0)
        s = self._ping_is.sonuc or {}
        self.son["ping"] = {k: {"ms": v[0], "yontem": v[1], "adres": v[2]} for k, v in s.items()}
        return self.son["ping"]

    # -- USB -----------------------------------------------------------------
    def usb(self):
        kok = "/sys/bus/usb/devices"
        if not os.path.isdir(self.yol(kok)):
            self.son["usb"] = None
            return None
        liste, gorulen = [], set()
        simdi = time.time()
        for a in self.listele(kok):
            if ":" in a or a.startswith("usb"):
                continue
            d = kok + "/" + a
            vid, pid = self.oku(d + "/idVendor").strip(), self.oku(d + "/idProduct").strip()
            if not vid:
                continue
            anahtar = "%s/%s:%s" % (a, vid, pid)
            gorulen.add(anahtar)
            ilk = self._usb_ilk.setdefault(anahtar, simdi if self._usb_tarandi else 0)
            sinif = self.oku(d + "/bDeviceClass").strip().lower()
            if sinif in ("00", ""):                  # sinif arayuzde
                sinif = self.oku("%s/%s:1.0/bInterfaceClass" % (d, a)).strip().lower()
            try:
                hiz = float(self.oku(d + "/speed").strip() or 0)
            except ValueError:
                hiz = 0.0
            liste.append({"yol": a, "vid": vid, "pid": pid, "urun": self.oku(d + "/product").strip(),
                          "uretici": self.oku(d + "/manufacturer").strip(), "sinif": sinif, "hiz": hiz,
                          "hub": sinif == "09", "yeni": bool(ilk) and simdi - ilk < 120})
        self._usb_tarandi = True
        for k in [k for k in self._usb_ilk if k not in gorulen]:
            del self._usb_ilk[k]
        liste.sort(key=lambda u: [int(x) if x.isdigit() else 0 for x in u["yol"].replace("-", ".").split(".")])
        self.son["usb"] = liste
        return liste

    # -- guvenlik durumu -----------------------------------------------------
    def _guvenlik_oku(self):
        s = {}
        conf = self.oku("/etc/ufw/ufw.conf")
        s["ufw_kurulu"] = bool(conf) or bool(arac("ufw"))
        s["ufw_acik"] = any(x.replace(" ", "") == "ENABLED=yes" for x in conf.splitlines())
        birimler = ("ufw", "ssh", "fail2ban", "carotpot")
        s["servis"] = {}
        sc = arac("systemctl")
        if sc:
            try:
                r = komut([sc, "is-active"] + list(birimler))
                s["servis"] = dict(zip(birimler, r.stdout.split()))
            except (OSError, subprocess.SubprocessError):
                pass
        if s["servis"].get("ufw") == "inactive":
            s["ufw_acik"] = False
        s["basarisiz"] = None
        jc = arac("journalctl")
        if jc:
            try:
                r = komut([jc, "--no-pager", "-o", "cat", "--since", "-24h", "-g",
                           "Failed password|authentication failure|FAILED LOGIN|Invalid user"], 8)
                s["basarisiz"] = self.basarisiz_say(r.stdout, r.stderr)
            except (OSError, subprocess.SubprocessError):
                pass
        return s

    @staticmethod
    def basarisiz_say(cikti, hata):
        """journalctl ciktisindaki basarisiz giris sayisi; gunlugu goremiyorsak None."""
        hata = (hata or "").lower()
        if any(x in hata for x in ("not seeing messages", "insufficient permissions", "no journal files",
                                   "pattern")):
            return None
        return sum(1 for x in cikti.splitlines() if x.strip() and not x.startswith("-- "))

    def guvenlik(self):
        self._guv_is.tetikle()
        b = self.baglantilar()
        s = dict(self._guv_is.sonuc or {"bekle": True})
        s["acik_port"] = sum(1 for d in b["dinleyen"] if d["herkese"] and not d["beklenen"])
        self.son["guvenlik"] = s
        return s

    # -- ekran karti (ve ARM'da NPU) -----------------------------------------
    SATICI = {"0x8086": "Intel", "0x1002": "AMD", "0x10de": "NVIDIA", "0x80ee": "VirtualBox",
              "0x15ad": "VMware", "0x1af4": "virtio", "0x1234": "QEMU"}

    def gpu(self):
        liste = []
        for c in self.listele("/sys/class/drm"):
            if not (c.startswith("card") and c[4:].isdigit()):
                continue
            d = "/sys/class/drm/" + c
            surucu = ""
            for s in self.oku(d + "/device/uevent").splitlines():
                if s.startswith("DRIVER="):
                    surucu = s[7:]
            satici = self.SATICI.get(self.oku(d + "/device/vendor").strip(), "")
            yuk = self.oku_int(d + "/device/gpu_busy_percent")
            cur, mx = self.oku_int(d + "/gt_cur_freq_mhz"), self.oku_int(d + "/gt_max_freq_mhz")
            vk, vt = self.oku_int(d + "/device/mem_info_vram_used"), self.oku_int(d + "/device/mem_info_vram_total")
            isi = None
            for h in self.listele(d + "/device/hwmon"):
                mc = self.oku_int(d + "/device/hwmon/%s/temp1_input" % h)
                if self._gecerli_isi(mc):
                    isi = mc / 1000.0
            oran = yuk / 100.0 if yuk is not None else (cur / float(mx) if cur is not None and mx else None)
            liste.append({"ad": c, "tur": "gpu", "surucu": surucu, "satici": satici, "cur_mhz": cur,
                          "max_mhz": mx, "yuk": yuk / 100.0 if yuk is not None else None, "vram": (vk, vt), "isi": isi,
                          "oran": oran})
        for a in self.listele("/sys/class/devfreq"):
            d = "/sys/class/devfreq/" + a
            cur, mx = self.oku_int(d + "/cur_freq"), self.oku_int(d + "/max_freq")
            if cur is None or not mx:
                continue
            al = a.lower()
            tur = "gpu" if "gpu" in al else ("npu" if "npu" in al else None)
            if tur is None:
                continue
            ys = self.oku(d + "/load").strip().split("@")[0]
            yuk = int(ys) / 100.0 if ys.isdigit() else None
            liste.append({"ad": a, "tur": tur, "surucu": "", "satici": "", "cur_mhz": cur // 1000000,
                          "max_mhz": mx // 1000000, "yuk": yuk, "vram": (None, None), "isi": None,
                          "oran": yuk if yuk is not None else cur / float(mx)})
        for x in liste:
            if x["oran"] is not None:
                self.gecmis["gpu:" + x["ad"]].append(x["oran"])
        self.son["gpu"] = liste
        return liste

    # -- Bluetooth -----------------------------------------------------------
    def _bt_oku(self):
        adaptorler = [a for a in self.listele("/sys/class/bluetooth") if a.startswith("hci") and ":" not in a]
        engelli = False
        for r in self.listele("/sys/class/rfkill"):
            d = "/sys/class/rfkill/" + r
            if self.oku(d + "/type").strip() == "bluetooth" and \
                    "1" in (self.oku(d + "/soft").strip(), self.oku(d + "/hard").strip()):
                engelli = True
        if not adaptorler:
            return {"durum": "yok"}
        bc = arac("bluetoothctl")
        if not bc:
            return {"durum": "arac_yok", "engelli": engelli}

        def aygitlar(*arg):
            try:
                r = komut([bc] + list(arg), 3)
            except (OSError, subprocess.SubprocessError):
                return None
            if r.returncode != 0 or "Invalid" in r.stdout:
                return None
            return [{"mac": p[1], "ad": p[2] if len(p) > 2 else p[1]}
                    for p in (s.split(" ", 2) for s in r.stdout.splitlines()) if len(p) >= 2 and p[0] == "Device"]
        try:
            show = komut([bc, "show"], 3).stdout
        except (OSError, subprocess.SubprocessError):
            show = ""
        bagli = aygitlar("devices", "Connected") or []
        eslesmis = aygitlar("devices", "Paired")
        if eslesmis is None:
            eslesmis = aygitlar("paired-devices") or []
        bmac = {d["mac"] for d in bagli}
        return {"durum": "tamam", "engelli": engelli, "acik": "Powered: yes" in show, "servis": bool(show.strip()),
                "bagli": bagli, "eslesmis": [d for d in eslesmis if d["mac"] not in bmac]}

    def bluetooth(self):
        self._bt_is.tetikle()
        self.son["bluetooth"] = self._bt_is.sonuc or {"durum": "bekle"}
        return self.son["bluetooth"]

    # -- pil -----------------------------------------------------------------
    def pil(self):
        """Dizustu pilleri (fare/klavye pilleri 'scope=Device' atlanir)."""
        liste = []
        for a in self.listele("/sys/class/power_supply"):
            d = "/sys/class/power_supply/" + a
            if self.oku(d + "/type").strip() != "Battery" or self.oku(d + "/scope").strip() == "Device":
                continue
            oran = self.oku_int(d + "/capacity")
            if oran is None:
                continue
            simdi = self.oku_int(d + "/energy_now") or self.oku_int(d + "/charge_now")
            tam = self.oku_int(d + "/energy_full") or self.oku_int(d + "/charge_full")
            tasarim = self.oku_int(d + "/energy_full_design") or self.oku_int(d + "/charge_full_design")
            guc = self.oku_int(d + "/power_now") or self.oku_int(d + "/current_now")
            durum = self.oku(d + "/status").strip()
            kalan = None
            if guc and simdi is not None and tam:
                if durum == "Discharging":
                    kalan = simdi / float(guc) * 3600
                elif durum == "Charging" and tam > simdi:
                    kalan = (tam - simdi) / float(guc) * 3600
            if kalan is not None and not 0 < kalan < 48 * 3600:
                kalan = None
            saglik = min(1.0, tam / float(tasarim)) if tam and tasarim else None
            liste.append({"ad": a, "oran": max(0, min(100, oran)) / 100.0, "durum": durum, "kalan": kalan,
                          "saglik": saglik})
        self.son["pil"] = liste
        return liste

    # -- sistem bilgisi ------------------------------------------------------
    def sistem_bilgi(self):
        if not self._sabit:
            os_ad = ""
            for s in self.oku("/etc/os-release").splitlines():
                if s.startswith("PRETTY_NAME="):
                    os_ad = s.split("=", 1)[1].strip().strip('"')
            model = (self.oku("/sys/devices/virtual/dmi/id/product_name").strip()
                     or self.oku("/proc/device-tree/model").strip("\x00\n "))
            islemci = ""
            for s in self.oku("/proc/cpuinfo").splitlines():
                if s.lower().startswith("model name"):
                    islemci = s.split(":", 1)[1].strip()
                    break
            u = os.uname() if hasattr(os, "uname") else None
            try:
                import pwd
                kul = pwd.getpwuid(os.getuid()).pw_name
            except (ImportError, KeyError, AttributeError):
                kul = os.environ.get("USER", "")
            self._sabit = {"os": os_ad or (u.sysname if u else ""), "cekirdek": u.release if u else "",
                           "mimari": u.machine if u else "", "model": model, "islemci": islemci, "kullanici": kul}
        acik = self.oku("/proc/uptime").split()
        arayuz = self.varsayilan_arayuz()
        ip, _o = self.ipv4(arayuz)
        b = self.son.get("bellek") or self.bellek()
        s = dict(self._sabit, ana=socket.gethostname(), acik=float(acik[0]) if acik else 0.0, ip=ip,
                 arayuz=arayuz, ram=b["toplam"], cekirdek_sayisi=os.cpu_count() or 1)
        self.son["sistem_bilgi"] = s
        return s

    # -- tek giris noktasi ---------------------------------------------------
    def guncelle(self, kaynaklar, ayarlar=()):
        """Istenen kaynaklari bir kez okur. ayarlar: kaynaga ozel secimler (arayuz, sirala, hedef)."""
        arayuzler = {a["arayuz"] for a in ayarlar if a.get("arayuz") and a["arayuz"] != "otomatik"}
        hedefler = {a["hedef"] for a in ayarlar if a.get("hedef") and a["hedef"] != "gecit"}

        def ag():
            self.son["ag"] = self.ag()
            for a in arayuzler:
                self.ag(a)
        isler = {"cpu": self.cpu, "bellek": self.bellek, "yuk": self.yuk, "sicaklik": self.sicaklik,
                 "ag": ag, "disk": self.disk, "surec": self.surecler, "baglanti": self.baglantilar,
                 "cihaz": self.cihazlar, "ag_bilgi": self.ag_bilgi, "wifi": self.wifi,
                 "ping": lambda: self.ping(hedefler), "usb": self.usb, "guvenlik": self.guvenlik, "gpu": self.gpu,
                 "bluetooth": self.bluetooth, "pil": self.pil, "sistem_bilgi": self.sistem_bilgi}
        for k in kaynaklar:
            islev = isler.get(k)
            if islev:
                try:
                    islev()
                except Exception as e:  # noqa: BLE001 - bir kaynak digerlerini durdurmasin
                    hata_bildir(k, e)
