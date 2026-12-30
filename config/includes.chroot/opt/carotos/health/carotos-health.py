#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarotOS Sistem Sağlığı
Sistemin güvenlik ve bakım durumunu denetler, bulguları açıklar ve
düzeltme önerir.

Kullanım:
    carotos-health                Arayüzü açar
    carotos-health --audit-json   Denetimi çalıştırır, JSON basar (pkexec için)
"""

import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import time

# H-01: ortak katman (dil, yetkili) GTK'den bagimsizdir ve --audit-json yolu
# (pkexec ile root olarak calisir) da buna ihtiyac duyar; bu yuzden en basta yuklenir.
sys.dont_write_bytecode = True      # root olarak calisinca /opt altina __pycache__ yazilmasin
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ORTAK = os.path.join(os.path.dirname(BASE_DIR), "ortak")
for _y in (ORTAK, BASE_DIR):
    if _y not in sys.path:
        sys.path.insert(0, _y)

import dil  # noqa: E402  (ortak dil katmani: ortak/dil.py)
from yetkili import sistem_yolu, temiz_ortam  # noqa: E402

APP_VERSION = "1.1"

# --- durum kodlari ---------------------------------------------------------
OK = "ok"          # sorun yok
WARN = "warn"      # iyilestirilebilir
FAIL = "fail"      # dikkat gerektiriyor
INFO = "info"      # bilgi, puana girmez
NEEDROOT = "root"  # root olmadan bakilamaz


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------

def run(cmd, timeout=12, env=None):
    """Komutu calistirir, (donus_kodu, cikti) dondurur. Ortam varsayilan olarak
    temiz_ortam(): sabit sistem PATH'i ve LC_ALL=C (cikti ayristirmasi Turkce
    yerelde bozulmasin)."""
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=timeout, text=True, errors="replace",
            env=env if env is not None else temiz_ortam())
        return proc.returncode, proc.stdout.strip()
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError:
        return 1, ""


def read_file(path, limit=200000):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return None


def is_root():
    return os.geteuid() == 0


def have(binary):
    """H-03: yalnizca sistem dizinlerine bakilir (kullanicinin PATH'ine degil)."""
    return sistem_yolu(binary) is not None


def bin_path(binary):
    """Aracin tam yolu; yalnizca sistem dizinleri (ortak/yetkili.py). Yoksa None."""
    return sistem_yolu(binary)


# ---------------------------------------------------------------------------
# Denetimler
#
# Her denetim bir sozluk dondurur:
#   status  : OK / WARN / FAIL / INFO / NEEDROOT
#   detail  : {tr, en} kullaniciya gosterilecek bulgu
#   extra   : (istege bagli) coklu satirli ek bilgi
# ---------------------------------------------------------------------------

def check_os_info():
    data = {}
    content = read_file("/etc/os-release") or ""
    for line in content.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            data[key] = value.strip().strip('"')
    name = data.get("PRETTY_NAME", "?")
    _, kernel = run(["uname", "-r"])
    return {
        "status": INFO,
        "detail": {"tr": f"{name} \u00b7 çekirdek {kernel}",
                   "en": f"{name} \u00b7 kernel {kernel}"},
    }


def check_uptime():
    content = read_file("/proc/uptime") or "0"
    try:
        seconds = float(content.split()[0])
    except (ValueError, IndexError):
        seconds = 0
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    return {
        "status": INFO,
        "detail": {"tr": f"{days} gün {hours} saattir açık",
                   "en": f"Up for {days} days, {hours} hours"},
    }


def check_reboot_required():
    if os.path.exists("/var/run/reboot-required") or \
       os.path.exists("/run/reboot-required"):
        return {
            "status": WARN,
            "detail": {"tr": "Yeniden başlatma bekleniyor. Kurulan güncellemeler "
                             "yeniden başlatılana kadar tam olarak etkin olmaz.",
                       "en": "A reboot is pending. Installed updates are not fully "
                             "active until you restart."},
        }
    return {
        "status": OK,
        "detail": {"tr": "Yeniden başlatma gerekmiyor.",
                   "en": "No reboot required."},
    }


def check_failed_units():
    code, out = run(["systemctl", "--failed", "--no-legend", "--plain"])
    if code != 0:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Servis durumu okunamadı.",
                           "en": "Could not read service status."}}
    lines = [l for l in out.splitlines() if l.strip()]
    if not lines:
        return {"status": OK,
                "detail": {"tr": "Başarısız olan servis yok.",
                           "en": "No failed services."}}
    names = ", ".join(l.split()[0] for l in lines[:6])
    return {
        "status": FAIL,
        "detail": {"tr": f"{len(lines)} servis başarısız: {names}",
                   "en": f"{len(lines)} failed service(s): {names}"},
    }


def kept_back_packages(out):
    """apt-get -s ciktisindaki 'kept back' paket adlari (LC_ALL=C ciktisi)."""
    adlar, icinde = [], False
    for satir in (out or "").splitlines():
        if satir.startswith("The following packages have been kept back"):
            icinde = True
        elif icinde and satir.startswith("  "):
            adlar.extend(satir.split())
        else:
            icinde = False
    return adlar


def check_pending_updates():
    if not have("apt-get"):
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "apt bulunamadı.",
                                           "en": "apt not found."}}
    code, out = run(["apt-get", "-s", "-o", "Debug::NoLocking=1", "upgrade"],
                    timeout=40)
    if code != 0:
        return {"status": WARN,
                "detail": {"tr": "Güncelleme listesi alınamadı. Depo "
                                 "yapılandırmasını kontrol edin.",
                           "en": "Could not read the update list. Check the "
                                 "repository configuration."}}
    inst = len(re.findall(r"^Inst ", out, re.M))
    security = len(re.findall(r"^Inst .*(?:security|Security)", out, re.M))
    kept = kept_back_packages(out)
    count = inst + len(kept)
    # H-02: "upgrade" yeni paket kurmayi gerektiren guncellemeleri (ornegin yeni cekirdek)
    # uygulamaz, "kept back" diye ayirir; bunlar da bekleyen guncellemedir.
    held_tr = (f" {len(kept)} tanesi yeni paket kurulumu gerektirdiği için ayrı "
               f"tutuluyor (ör. çekirdek)." if kept else "")
    held_en = (f" {len(kept)} of them are held back because they need new "
               f"packages installed (e.g. the kernel)." if kept else "")
    if security:
        return {"status": FAIL,
                "detail": {"tr": f"{count} güncelleme bekliyor, bunların "
                                 f"{security} tanesi güvenlik güncellemesi."
                                 + held_tr,
                           "en": f"{count} updates pending, {security} of them "
                                 f"security updates." + held_en}}
    if count:
        return {"status": WARN,
                "detail": {"tr": f"{count} güncelleme bekliyor." + held_tr,
                           "en": f"{count} updates pending." + held_en}}
    return {"status": OK,
            "detail": {"tr": "Sistem güncel.", "en": "System is up to date."}}


def check_last_apt_update():
    paths = ["/var/lib/apt/periodic/update-success-stamp",
             "/var/lib/apt/lists"]
    newest = 0
    for path in paths:
        try:
            newest = max(newest, os.path.getmtime(path))
        except OSError:
            continue
    if not newest:
        return {"status": WARN,
                "detail": {"tr": "Paket listesi hiç güncellenmemiş görünüyor.",
                           "en": "The package list appears to have never been "
                                 "updated."}}
    days = int((time.time() - newest) // 86400)
    if days > 14:
        status = FAIL
    elif days > 7:
        status = WARN
    else:
        status = OK
    return {"status": status,
            "detail": {"tr": f"Paket listesi {days} gün önce güncellendi.",
                       "en": f"Package list last refreshed {days} days ago."}}


def check_repositories():
    """Bugunku hatayi yakalayan denetim: ag deposu tanimli mi?"""
    sources = []
    main = read_file("/etc/apt/sources.list")
    if main:
        sources.append(("/etc/apt/sources.list", main))
    list_dir = "/etc/apt/sources.list.d"
    if os.path.isdir(list_dir):
        for name in sorted(os.listdir(list_dir)):
            if name.endswith((".list", ".sources")):
                body = read_file(os.path.join(list_dir, name))
                if body:
                    sources.append((os.path.join(list_dir, name), body))

    has_network = False
    has_cdrom = False
    has_security = False
    for _, body in sources:
        for line in body.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            lowered = stripped.lower()
            if lowered.startswith("deb cdrom:"):
                has_cdrom = True
            if "http://" in lowered or "https://" in lowered:
                has_network = True
                if "security" in lowered:
                    has_security = True

    if not has_network:
        return {"status": FAIL,
                "detail": {"tr": "Ağ deposu tanımlı değil. Bu sistemde yazılım "
                                 "kurulamaz ve güvenlik güncellemesi alınamaz.",
                           "en": "No network repository is configured. This system "
                                 "cannot install software or receive security "
                                 "updates."}}
    if not has_security:
        return {"status": WARN,
                "detail": {"tr": "Güvenlik deposu tanımlı görünmüyor.",
                           "en": "The security repository does not appear to be "
                                 "configured."}}
    if has_cdrom:
        return {"status": WARN,
                "detail": {"tr": "Ağ depoları tanımlı, ancak kurulum CD'si de "
                                 "kaynak listesinde duruyor ve her güncellemede "
                                 "hata satırı üretiyor.",
                           "en": "Network repositories are configured, but the "
                                 "installation CD is still listed and produces an "
                                 "error line on every update."}}
    return {"status": OK,
            "detail": {"tr": "Ağ ve güvenlik depoları tanımlı.",
                       "en": "Network and security repositories are configured."}}


def check_unattended():
    code, out = run(["dpkg-query", "-W", "-f=${Status}", "unattended-upgrades"])
    if code in (124, 127) or (code not in (0, 1)):
        # komut yok / zaman asimi / beklenmeyen hata: sonuc uretilemedi
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Otomatik güvenlik güncellemelerinin durumu "
                                 "okunamadı.",
                           "en": "Could not read the state of automatic "
                                 "security updates."}}
    # H-04: cikis kodu 0 yetmez; kaldirilmis ama ayari kalmis paket
    # ("deinstall ok config-files") da 0 doner.
    if code != 0 or out.strip() != "install ok installed":
        return {"status": WARN,
                "detail": {"tr": "Otomatik güvenlik güncellemeleri kurulu değil. "
                                 "Güncellemeler elle yapılmalıdır.",
                           "en": "Automatic security updates are not installed. "
                                 "Updates must be applied manually."}}
    return {"status": OK,
            "detail": {"tr": "Otomatik güvenlik güncellemeleri kurulu.",
                       "en": "Automatic security updates are installed."}}


def check_firewall_enabled():
    # systemctl root gerektirmez
    code, out = run(["systemctl", "is-enabled", "ufw"])
    active_code, active = run(["systemctl", "is-active", "ufw"])
    conf = read_file("/etc/ufw/ufw.conf") or ""
    conf_enabled = "ENABLED=yes" in conf

    if active.strip() == "active" and conf_enabled:
        return {"status": OK,
                "detail": {"tr": "Güvenlik duvarı etkin ve çalışıyor.",
                           "en": "The firewall is enabled and running."}}
    if active.strip() == "active" and not conf_enabled:
        return {"status": WARN,
                "detail": {"tr": "ufw servisi çalışıyor ancak kural uygulaması "
                                 "kapalı görünüyor.",
                           "en": "The ufw service is running but rule enforcement "
                                 "appears to be off."}}
    return {"status": FAIL,
            "detail": {"tr": "Güvenlik duvarı kapalı. Gelen bağlantılar "
                             "filtrelenmiyor.",
                       "en": "The firewall is off. Incoming connections are not "
                             "being filtered."}}


def check_firewall_policy():
    if not is_root():
        return {"status": NEEDROOT,
                "detail": {"tr": "Varsayılan kurallar root yetkisiyle okunabilir.",
                           "en": "Default policies can only be read as root."}}
    ufw = bin_path("ufw")
    if ufw is None:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "ufw kurulu değil; varsayılan kural "
                                 "okunamadı.",
                           "en": "ufw is not installed; the default policy "
                                 "could not be read."}}
    code, out = run([ufw, "status", "verbose"])
    if code != 0:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "ufw durumu okunamadı.",
                           "en": "Could not read ufw status."}}
    match = re.search(r"Default:\s*(.+)", out)
    if not match:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Varsayılan kural bulunamadı.",
                           "en": "Default policy not found."}}
    policy = match.group(1).strip()
    if "deny (incoming)" in policy or "reject (incoming)" in policy:
        return {"status": OK,
                "detail": {"tr": f"Gelen bağlantılar varsayılan olarak "
                                 f"engelleniyor. ({policy})",
                           "en": f"Incoming connections are denied by default. "
                                 f"({policy})"}}
    return {"status": WARN,
            "detail": {"tr": f"Gelen bağlantılar için varsayılan kural "
                             f"kısıtlayıcı değil. ({policy})",
                       "en": f"The default policy for incoming traffic is not "
                             f"restrictive. ({policy})"}}


def _loopback_mi(addr):
    if addr == "localhost":
        return True
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


# Dis tehdit olusturmayan, normal bir masaustunde hep dinleyen servisler.
# Surec adi biliniyorsa ona, bilinmiyorsa (root olmadan baskasinin sureci gorunmez) porta bakilir.
BEKLENEN_SURECLER = ("avahi-daemon", "NetworkManager", "dhclient", "dhcpcd", "systemd-network")
BEKLENEN_UDP_PORTLARI = {"68", "546", "5353"}       # DHCP istemcisi, DHCPv6 istemcisi, mDNS
_SUREC_RE = re.compile(r'\(\("([^"]+)"')


def _guvenlik_duvari_engelliyor():
    """Root gerektirmez: ufw calisiyor + ufw.conf ENABLED=yes + gelen varsayilan DROP/REJECT."""
    _, active = run(["systemctl", "is-active", "ufw"])
    if active.strip() != "active":
        return False
    if "ENABLED=yes" not in (read_file("/etc/ufw/ufw.conf") or ""):
        return False
    return re.search(r'^DEFAULT_INPUT_POLICY="(DROP|REJECT)"',
                     read_file("/etc/default/ufw") or "", re.M) is not None


def _beklenen_dinleyici(proto, port, surec, avahi_aktif):
    """Bu dinleyici normal bir masaustu servisi mi? (surec adi > bilinen port > avahi'nin gecici portu)"""
    if surec:
        return surec in BEKLENEN_SURECLER
    if proto.startswith("udp"):
        if port in BEKLENEN_UDP_PORTLARI:
            return True
        # avahi mDNS'in yaninda IPv4 ve IPv6 icin gecici UDP portlari da acar
        if avahi_aktif and port.isdigit() and int(port) >= 32768:
            return True
    return False


def _ufw_izinli_portlar():
    """Root ise ufw'de acikca izin verilmis port/protokoller kumesi; okunamazsa None."""
    if not is_root():
        return None
    ufw = bin_path("ufw")
    if ufw is None:
        return None
    code, out = run([ufw, "status"])
    if code != 0:
        return None
    izinli = set()
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)(?:/(tcp|udp))?\s.*ALLOW", line)
        if m:
            izinli.add((m.group(1), m.group(2)))
    return izinli


def check_listening_ports():
    """Dinlenen portlar + (avahi kuruluysa) ag kesfi durumu: karttaki ac/kapat dugmesi buna bakar."""
    sonuc = _dinleyen_portlar()
    if have("avahi-daemon"):
        _, avahi = run(["systemctl", "is-active", "avahi-daemon"])
        _, soket = run(["systemctl", "is-active", "avahi-daemon.socket"])
        sonuc["mdns"] = "active" if "active" in (avahi.strip(), soket.strip()) else "inactive"
    return sonuc


def _dinleyen_portlar():
    code, out = run(["ss", "-tulnpH"])
    if code != 0:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Dinlenen portlar okunamadı.",
                           "en": "Could not read listening ports."}}
    _, avahi = run(["systemctl", "is-active", "avahi-daemon"])
    avahi_aktif = avahi.strip() == "active"
    external = []          # beklenmeyen, dis arayuzde dinleyenler: "proto/port" ya da "proto/port (surec)"
    external_pp = []       # ayni liste (port, proto) ciftleriyle (ufw izin kurali eslestirmesi icin)
    expected = []
    local_only = 0
    parsed = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        proto = parts[0]
        local = parts[4]
        addr, _, port = local.rpartition(":")
        addr = addr.strip("[]").split("%")[0]
        if not port.isdigit() and port != "*":
            continue
        parsed += 1
        if _loopback_mi(addr):
            local_only += 1
            continue
        m = _SUREC_RE.search(" ".join(parts[6:]))
        surec = m.group(1) if m else None
        if _beklenen_dinleyici(proto, port, surec, avahi_aktif):
            expected.append(f"{proto}/{port}")
        else:
            external.append(f"{proto}/{port}" + (f" ({surec})" if surec else ""))
            external_pp.append((port, "udp" if proto.startswith("udp") else "tcp"))
    if out.strip() and not parsed:
        # H-10: cikti dolu ama hicbir satir ayristirilamadi: "sorun yok" denemez
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Dinlenen portların çıktısı yorumlanamadı.",
                           "en": "The listening-ports output could not be "
                                 "interpreted."}}
    if not external:
        if expected:
            n = len(set(expected))
            return {"status": OK,
                    "detail": {"tr": f"Dışarıya açık yalnızca beklenen masaüstü servisleri var "
                                     f"(DHCP/mDNS, {n} dinleyici). {local_only} servis yalnızca yerelde.",
                               "en": f"Only expected desktop services listen externally "
                                     f"(DHCP/mDNS, {n} listener(s)). {local_only} local-only."}}
        return {"status": OK,
                "detail": {"tr": f"Dışarıya açık dinleyen servis yok. "
                                 f"({local_only} servis yalnızca yerelde)",
                           "en": f"No services are listening externally. "
                                 f"({local_only} local-only)"}}
    listed = ", ".join(sorted(set(external))[:10])
    if _guvenlik_duvari_engelliyor():
        # Dinliyor olmak tek basina risk degil: gelen varsayilan kural engelse dis dunyadan ulasilamaz,
        # ta ki bu portlara acikca izin verilmemisse (kural listesi yalniz root ile okunur).
        izinli = _ufw_izinli_portlar()
        if izinli is None:
            return {"status": INFO, "unknown": True,
                    "detail": {"tr": f"{len(set(external))} servis dinliyor: {listed}. Güvenlik duvarı gelen "
                                     f"bağlantıları engelliyor; bu portlara izin kuralı olup olmadığı root "
                                     f"olmadan okunamadı.",
                               "en": f"{len(set(external))} service(s) listening: {listed}. The firewall "
                                     f"blocks incoming connections; whether these ports have allow rules "
                                     f"could not be read without root."}}
        acik = [x for x, pp in zip(external, external_pp) if (pp[0], pp[1]) in izinli or (pp[0], None) in izinli]
        if not acik:
            return {"status": OK,
                    "detail": {"tr": f"{len(set(external))} servis dinliyor ({listed}) ama güvenlik duvarı "
                                     f"gelen bağlantıları engelliyor; dışarıdan ulaşılamaz.",
                               "en": f"{len(set(external))} service(s) listening ({listed}) but the "
                                     f"firewall blocks incoming connections; not reachable from outside."}}
        listed = ", ".join(sorted(set(acik))[:10])
        return {"status": WARN,
                "detail": {"tr": f"Güvenlik duvarında izinli {len(set(acik))} servis dışarıya açık: {listed}",
                           "en": f"{len(set(acik))} service(s) explicitly allowed through the firewall "
                                 f"are exposed: {listed}"}}
    return {"status": WARN,
            "detail": {"tr": f"{len(set(external))} servis tüm arayüzlerde "
                             f"dinliyor: {listed}",
                       "en": f"{len(set(external))} service(s) listening on all "
                             f"interfaces: {listed}"}}


def check_fail2ban():
    _, active = run(["systemctl", "is-active", "fail2ban"])
    if active.strip() == "active":
        return {"status": OK,
                "detail": {"tr": "fail2ban çalışıyor, tekrarlayan başarısız "
                                 "girişler engelleniyor.",
                           "en": "fail2ban is running; repeated failed logins are "
                                 "being blocked."}}
    if not have("fail2ban-client"):
        return {"status": INFO,
                "detail": {"tr": "fail2ban kurulu değil.",
                           "en": "fail2ban is not installed."}}
    return {"status": WARN,
            "detail": {"tr": "fail2ban kurulu ama çalışmıyor.",
                       "en": "fail2ban is installed but not running."}}


# --- AppArmor ----------------------------------------------------------------

def _systemd_durum(birim):
    """(acilista_etkin, su_an_calisiyor) dondurur; root gerektirmez."""
    _, enabled = run(["systemctl", "is-enabled", birim])
    _, active = run(["systemctl", "is-active", birim])
    return (enabled.strip() in ("enabled", "enabled-runtime"),
            active.strip() == "active")


def check_apparmor_enabled():
    if not have("apparmor_parser"):
        return {"status": INFO,
                "detail": {"tr": "AppArmor kurulu değildir.",
                           "en": "AppArmor is not installed."}}
    kernel = (read_file("/sys/module/apparmor/parameters/enabled") or "").strip()
    if kernel != "Y":
        return {"status": WARN,
                "detail": {"tr": "AppArmor çekirdekte etkin değildir. Bu uygulama "
                                 "çekirdek açılış parametrelerini değiştirmez.",
                           "en": "AppArmor is not enabled in the kernel. This "
                                 "application does not change kernel boot "
                                 "parameters."}}
    enabled, running = _systemd_durum("apparmor")
    if enabled and running:
        return {"status": OK,
                "detail": {"tr": "AppArmor etkindir ve sistem açılışında "
                                 "başlatılmaktadır.",
                           "en": "AppArmor is enabled and is started at boot."}}
    if running and not enabled:
        return {"status": FAIL,
                "detail": {"tr": "AppArmor şu anda çalışmaktadır ancak sistem "
                                 "açılışında başlatılmayacaktır.",
                           "en": "AppArmor is currently running but will not be "
                                 "started at boot."}}
    if enabled and not running:
        return {"status": FAIL,
                "detail": {"tr": "AppArmor sistem açılışında başlatılacaktır "
                                 "ancak şu anda çalışmamaktadır.",
                           "en": "AppArmor will be started at boot but is not "
                                 "currently running."}}
    return {"status": FAIL,
            "detail": {"tr": "AppArmor devre dışıdır. Uygulamalar profillerle "
                             "kısıtlanmamaktadır.",
                       "en": "AppArmor is disabled. Applications are not "
                             "restricted by profiles."}}


_AA_SATIR = re.compile(r"^(.*) \((enforce|complain|kill|unconfined|prompt|mixed)\)$")


def parse_aa_profiles(metin):
    """/sys/kernel/security/apparmor/profiles icerigini sayar."""
    sayac = {"enforce": 0, "complain": 0, "diger": 0}
    for satir in (metin or "").splitlines():
        eslesme = _AA_SATIR.match(satir.strip())
        if not eslesme:
            continue
        mod = eslesme.group(2)
        sayac[mod if mod in ("enforce", "complain") else "diger"] += 1
    sayac["toplam"] = sayac["enforce"] + sayac["complain"] + sayac["diger"]
    return sayac


def check_apparmor_profiles():
    if not is_root():
        return {"status": NEEDROOT,
                "detail": {"tr": "Yüklü profillerin listesi yalnızca yönetici "
                                 "yetkisiyle okunabilir.",
                           "en": "The list of loaded profiles can only be read "
                                 "with administrator privileges."}}
    if not have("apparmor_parser"):
        return {"status": INFO,
                "detail": {"tr": "AppArmor kurulu değildir.",
                           "en": "AppArmor is not installed."}}
    metin = read_file("/sys/kernel/security/apparmor/profiles")
    if metin is None:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Profil listesi okunamadı (AppArmor devre dışı "
                                 "olabilir).",
                           "en": "The profile list could not be read (AppArmor "
                                 "may be disabled)."}}
    sayac = parse_aa_profiles(metin)
    _, running = _systemd_durum("apparmor")
    if sayac["toplam"] == 0:
        if running:
            return {"status": WARN,
                    "detail": {"tr": "AppArmor çalışmaktadır ancak yüklü profil "
                                     "bulunmamaktadır.",
                               "en": "AppArmor is running but no profiles are "
                                     "loaded."}}
        return {"status": INFO,
                "detail": {"tr": "Yüklü profil bulunmamaktadır (AppArmor devre "
                                 "dışı).",
                           "en": "No profiles are loaded (AppArmor is disabled)."}}
    ozet_tr = (f"{sayac['toplam']} profil yüklüdür: {sayac['enforce']} zorlayıcı, "
               f"{sayac['complain']} şikâyet (yalnızca kayıt) modundadır.")
    ozet_en = (f"{sayac['toplam']} profiles are loaded: {sayac['enforce']} "
               f"enforcing, {sayac['complain']} in complain (log-only) mode.")
    if not running:
        return {"status": WARN,
                "detail": {"tr": "AppArmor hizmeti devre dışı görünmektedir "
                                 "ancak profiller hâlâ yüklüdür. " + ozet_tr,
                           "en": "The AppArmor service appears disabled but "
                                 "profiles are still loaded. " + ozet_en}}
    if sayac["enforce"] == 0:
        return {"status": WARN,
                "detail": {"tr": ozet_tr + " Zorlayıcı modda profil "
                                 "bulunmamaktadır; profiller engelleme "
                                 "yapmamakta, yalnızca kayıt tutmaktadır.",
                           "en": ozet_en + " No profile is in enforce mode; "
                                 "profiles only log and do not block."}}
    return {"status": OK, "detail": {"tr": ozet_tr, "en": ozet_en}}


# --- Virus tanimlari (Carotene) ---------------------------------------------
# Tanim dosyalari ortak tarama motoruyla okunur (karar D2). Motor yoksa ya da
# ClamAV kurulu degilse kart bilgi olarak kalir, puani etkilemez.

def _tarama_motoru():
    ortak = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "ortak")
    if ortak not in sys.path:
        sys.path.insert(0, ortak)
    # Ortak klasore __pycache__ yazilmasin (depoda ISO'ya girer, pkexec ile
    # root olarak calisinca /opt altina yazar)
    sys.dont_write_bytecode = True
    try:
        import tarama_motoru
        return tarama_motoru
    except ImportError:
        return None


def check_av_definitions():
    motor = _tarama_motoru()
    if motor is None or not motor.clamscan_yolu():
        return {"status": INFO,
                "detail": {"tr": "Carotene (ClamAV) bu sistemde kurulu değildir.",
                           "en": "Carotene (ClamAV) is not installed on this "
                                 "system."}}
    bilgi = motor.tanim_bilgisi()
    if bilgi["durum"] == motor.TANIM_YOK:
        return {"status": FAIL,
                "detail": {"tr": "Virüs tanımları bulunamadı. Carotene tarama "
                                 "yapamaz.",
                           "en": "No virus definitions were found. Carotene "
                                 "cannot scan."}}
    tarih = time.strftime("%d.%m.%Y", time.localtime(bilgi["zaman"]))
    gun = bilgi["yas_gun"]
    if bilgi["durum"] == motor.TANIM_ESKI:
        return {"status": WARN,
                "detail": {"tr": f"Virüs tanımları {gun} günlüktür ({tarih}). "
                                 f"Eski tanımlarla yeni tehditler bulunamaz.",
                           "en": f"Virus definitions are {gun} days old "
                                 f"({tarih}). New threats cannot be found with "
                                 f"old definitions."}}
    return {"status": OK,
            "detail": {"tr": f"Virüs tanımları günceldir ({tarih}).",
                       "en": f"Virus definitions are up to date ({tarih})."}}


# --- Ayrintili taramalar (istege bagli, yonetici yetkisi ister) --------------

def is_live():
    """Canli oturumda mi calisiyoruz (kalici kayit tutulamaz)."""
    return "boot=live" in (read_file("/proc/cmdline") or "")


# CarotOS'un kendi ozellestirmeleri nedeniyle paket ozetinden farkli olmasi
# beklenen dosyalar.
DEBSUMS_BEKLENEN = ("/usr/lib/os-release",)

_DEBSUMS_YOL = re.compile(r"changed file (\S+)|^(\S+)\s+FAILED", re.I)


def parse_debsums(code, out):
    """debsums -s ciktisini yorumlar. Cikti bicimi tum surumlerde ayni
    olmayabilir; yorumlanamazsa ham satirlar gosterilir."""
    if code in (126, 127) and not out:
        return {"status": INFO,
                "detail": {"tr": "Tarama çalıştırılamadı.",
                           "en": "The scan could not be run."}, "extra": []}
    bulgular = []
    for satir in (out or "").splitlines():
        metin = satir.strip()
        dusuk = metin.lower()
        if metin and ("failed" in dusuk or "changed" in dusuk):
            eslesme = _DEBSUMS_YOL.search(metin)
            yol = (eslesme.group(1) or eslesme.group(2)) if eslesme else None
            bulgular.append((yol, metin))
    beklenen = [b for b in bulgular if b[0] in DEBSUMS_BEKLENEN]
    beklenmeyen = [b for b in bulgular if b[0] not in DEBSUMS_BEKLENEN]
    ekstra = ([{"text": m, "explain": {
                   "tr": "CarotOS özelleştirmesi nedeniyle beklenen farklılıktır.",
                   "en": "An expected difference caused by a CarotOS "
                         "customisation."}} for _, m in beklenen]
              + [{"text": m, "explain": None} for _, m in beklenmeyen])[:40]
    if beklenmeyen:
        n = len(beklenmeyen)
        return {"status": WARN,
                "detail": {"tr": f"{n} dosyanın sağlama toplamı paketle "
                                 f"uyuşmamaktadır. Dosya adları incelenmelidir.",
                           "en": f"The checksum of {n} files does not match the "
                                 f"package. The file names should be reviewed."},
                "extra": ekstra}
    if code == 0 or beklenen:
        k = len(beklenen)
        tr = "Paketlerle dağıtılan dosyalarda değişiklik tespit edilmemiştir."
        en = "No changes were detected in files distributed with packages."
        if k:
            tr = (f"Beklenmeyen değişiklik tespit edilmemiştir; yalnızca "
                  f"CarotOS özelleştirmesi olan {k} dosya farklıdır.")
            en = (f"No unexpected changes were detected; only {k} file(s) "
                  f"differ because of CarotOS customisation.")
        return {"status": OK, "detail": {"tr": tr, "en": en}, "extra": ekstra}
    ham = [s.strip() for s in (out or "").splitlines() if s.strip()][:20]
    return {"status": INFO,
            "detail": {"tr": f"Çıktı yorumlanamadı (çıkış kodu {code}).",
                       "en": f"The output could not be interpreted (exit code {code})."},
            "extra": [{"text": s, "explain": None} for s in ham]}


_RKH_UYARI = re.compile(r"^\s*Warning:\s*(.*)$")

# rkhunter'in kendi ön koşul denetimi: tehdit bulgusu degildir, yalnizca
# bazi alt denetimlerin atlandigini bildirir.
_RKH_ONKOSUL = re.compile(r"prerequisites", re.I)
_RKH_ONKOSUL_ACIKLAMA = {
    "tr": "rkhunter bir ön koşulu sağlayamamıştır ve bazı alt denetimleri "
          "(örneğin betikle değiştirilmiş komutların denetimi) atlamıştır. "
          "Bu bir tehdit bulgusu değildir. Ayrıntı /var/log/rkhunter.log "
          "dosyasındadır.",
    "en": "rkhunter could not satisfy a prerequisite and skipped some "
          "sub-checks (for example the check for commands replaced by "
          "scripts). This is not a threat finding. Details are in "
          "/var/log/rkhunter.log.",
}

_RKH_ACIKLAMALAR = [
    (re.compile(r"replaced by a script", re.I),
     {"tr": "Bir sistem komutu betikle değiştirilmiş görünmektedir. Debian'da "
            "bazı komutlar zaten betik olarak dağıtıldığından bu uyarı "
            "çoğunlukla yanlış pozitiftir.",
      "en": "A system command appears to have been replaced by a script. Some "
            "Debian commands are distributed as scripts, so this warning is "
            "usually a false positive."}),
    (re.compile(r"hidden (file|dir)", re.I),
     {"tr": "Gizli bir dosya veya dizin bulunmuştur. Sistem bileşenleri de "
            "gizli dosya kullanabilir; ad tanınıyorsa uyarı göz ardı "
            "edilebilir.",
      "en": "A hidden file or directory was found. System components may also "
            "use hidden files; the warning can be disregarded if the name is "
            "recognised."}),
    (re.compile(r"shared memory", re.I),
     {"tr": "Bazı masaüstü bileşenleri (ekran, oturum, terminal) büyük "
            "paylaşımlı bellek kullanır; bu normaldir. Listelenen süreçler "
            "tanınan uygulamalara aitse uyarı göz ardı edilebilir; "
            "tanınmayan bir süreç varsa incelenmelidir.",
      "en": "Some desktop components (display, session, terminal) use large "
            "shared memory segments; this is normal. If the listed processes "
            "belong to recognised applications the warning can be "
            "disregarded; an unrecognised process should be investigated."}),
    (re.compile(r"propert", re.I),
     {"tr": "Bir dosyanın özellikleri kayıtlı değerlerden farklıdır. Sistem "
            "güncellemesinden sonra beklenen bir durumdur; güncelleme "
            "yapılmadıysa incelenmelidir.",
      "en": "A file's properties differ from the recorded values. This is "
            "expected after a system update; if no update was made, it should "
            "be investigated."}),
    (re.compile(r"ssh|PermitRootLogin", re.I),
     {"tr": "SSH yapılandırması rkhunter'ın beklediği değerlerden farklıdır. "
            "Bu bir yapılandırma uyuşmazlığıdır ve tek başına tehdit "
            "göstergesi değildir.",
      "en": "The SSH configuration differs from the values rkhunter expects. "
            "This is a configuration mismatch and is not a threat indicator "
            "by itself."}),
    (re.compile(r"no copy of|\.dat|database|propupd", re.I),
     {"tr": "Karşılaştırma kaydı bulunamamış veya güncel değildir. İlk "
            "çalıştırmada beklenen bir durumdur. Sistemin güvenilir olduğu "
            "doğrulandıysa “Kaydı yenile” ile oluşturulabilir.",
      "en": "The comparison record is missing or out of date. If the system is "
            "known to be trustworthy, it can be created with “Refresh "
            "record”."}),
]

_RKH_VARSAYILAN = {
    "tr": "Bu uyarının ayrıntıları incelenmelidir. Sistem güncellemesinden sonra "
          "yanlış pozitif olabilir; emin olunamıyorsa uyarı metni araştırılmalı "
          "veya proje ekibine bildirilmelidir.",
    "en": "The details of this warning should be reviewed. It may be a false "
          "positive after a system update; if unsure, the warning text should "
          "be researched or reported to the project team.",
}


def rkhunter_aciklama(metin):
    for desen, aciklama in _RKH_ACIKLAMALAR:
        if desen.search(metin):
            return aciklama
    return _RKH_VARSAYILAN


_RKH_BELLEK = re.compile(r"shared memory", re.I)


def parse_rkhunter(code, out, own_pid=None):
    if code in (126, 127) and not out:
        return {"status": INFO,
                "detail": {"tr": "Tarama çalıştırılamadı.",
                           "en": "The scan could not be run."}, "extra": []}
    uyarilar, notlar = [], []
    # Bir uyarinin altindaki girintili satirlar (ornegin surec listesi) o
    # uyariya aittir ve birlikte gosterilir.
    gecerli, ilk = None, ""
    for satir in (out or "").splitlines():
        eslesme = _RKH_UYARI.match(satir)
        if eslesme and eslesme.group(1).strip():
            ilk = eslesme.group(1).strip()
            gecerli = [ilk]
            (notlar if _RKH_ONKOSUL.search(ilk) else uyarilar).append(gecerli)
        elif gecerli is not None and satir[:1] in (" ", "\t") and satir.strip():
            gecerli.append(satir.strip())
        else:
            gecerli = None
    # Taramayi baslatan bu uygulamanin kendi paylasimli bellegi (GTK ekran
    # cizimi) rkhunter tarafindan listelenir; yalnizca bu uygulamanin kendi
    # surec numarasi listeden cikarilir, baska hicbir surec cikarilmaz.
    pid = own_pid if own_pid is not None else os.getpid()
    kendi = re.compile(r"\bPID:\s*%d\b" % pid)
    suzulen, elendi = [], False
    for u in uyarilar:
        if _RKH_BELLEK.search(u[0]):
            ayrintilar = [x for x in u[1:] if not kendi.search(x)]
            if len(u) > 1 and not ayrintilar:
                elendi = True
                continue
            u = [u[0]] + ayrintilar
        suzulen.append(u)
    uyarilar = ["\n".join(u) for u in suzulen]
    notlar = ["\n".join(m) for m in notlar]
    not_ekstra = [{"text": m, "explain": _RKH_ONKOSUL_ACIKLAMA} for m in notlar]
    if uyarilar:
        n = len(uyarilar)
        return {"status": WARN,
                "detail": {"tr": f"{n} uyarı tespit edilmiştir. Her uyarının "
                                 f"altında olası anlamı belirtilmiştir.",
                           "en": f"{n} warnings were detected. The possible "
                                 f"meaning is given under each warning."},
                "extra": [{"text": u, "explain": rkhunter_aciklama(u)}
                          for u in uyarilar[:40]] + not_ekstra}
    if notlar:
        return {"status": INFO,
                "detail": {"tr": "Bilinen izlere rastlanmamıştır; ancak bir ön "
                                 "koşul uyarısı nedeniyle bazı alt denetimler "
                                 "atlanmıştır. Bu sonuç sistemin güvenli "
                                 "olduğunu garanti etmez.",
                           "en": "No known traces were found, but some "
                                 "sub-checks were skipped because of a "
                                 "prerequisite warning. This result does not "
                                 "guarantee that the system is secure."},
                "extra": not_ekstra}
    if code == 0 or elendi:
        return {"status": OK,
                "detail": {"tr": "Bilinen izlere rastlanmamıştır. Bu sonuç "
                                 "sistemin güvenli olduğunu garanti etmez.",
                           "en": "No known traces were found. This result does "
                                 "not guarantee that the system is secure."},
                "extra": []}
    ham = [s.strip() for s in (out or "").splitlines() if s.strip()][:20]
    return {"status": INFO,
            "detail": {"tr": f"Çıktı yorumlanamadı (çıkış kodu {code}).",
                       "en": f"The output could not be interpreted (exit code {code})."},
            "extra": [{"text": s, "explain": None} for s in ham]}


def deep_command(binary, args):
    """Ayrintili tarama komutu. Araclar Turkce dil ayariyla bazi desenleri
    yanlis yorumladigindan (ornegin [a-z] araligi) ve ciktilari Ingilizce
    metinlere gore yorumlandigindan LC_ALL=C ile calistirilir."""
    # H-03: root'a giden program yollari yalnizca sistem dizinlerinden cozulur;
    # bulunamazsa None doner (cagiran "kurulu degil" der).
    env_yolu, arac_yolu = sistem_yolu("env"), sistem_yolu(binary)
    if env_yolu is None or arac_yolu is None:
        return None
    return ["/usr/bin/pkexec", env_yolu, "LC_ALL=C", arac_yolu] + list(args)


# Sabit komutlar: kullanici metni argumana hic girmez. rkhunter'a
# "--syslog none" verilir: yapilandirmadaki syslog degeri dogrulanirken
# bazi sistemlerde tarama baslamadan hata veriyordu.
DEEP_SCANS = [
    {
        "id": "debsums", "binary": "debsums", "args": ["-s"], "timeout": 900,
        "parse": parse_debsums,
        "title": {"tr": "Paket bütünlüğü denetimi (debsums)",
                  "en": "Package integrity check (debsums)"},
        "why": {"tr": "Kurulu paketlerin dosyalarını, paketle birlikte "
                      "dağıtılan sağlama toplamlarıyla karşılaştırır. Sağlama "
                      "toplamı uyuşmayan dosya değiştirilmiş ya da bozulmuş "
                      "olabilir.",
                "en": "Compares the files of installed packages with the "
                      "checksums distributed with the package. A file whose "
                      "checksum does not match may have been modified or "
                      "corrupted."},
    },
    {
        "id": "rkhunter", "binary": "rkhunter",
        "args": ["--check", "--skip-keypress", "--report-warnings-only",
                 "--nocolors", "--syslog", "none"],
        "timeout": 1800, "parse": parse_rkhunter, "live_note": True,
        "propupd_args": ["--propupd", "--syslog", "none"],
        "propupd_warning": {
            "tr": "Sistemin mevcut durumu temiz kabul edilerek karşılaştırma "
                  "kaydı olarak saklanacaktır. İşleme yalnızca sistemin "
                  "güvenilir olduğundan emin olunduğunda devam edilmelidir; "
                  "ele geçirilmiş bir sistemde bu kayıt sorunu normal "
                  "gösterir.",
            "en": "The current state of the system will be stored as the "
                  "clean comparison record. Continue only if the system is "
                  "known to be trustworthy; on a compromised system this "
                  "record makes the problem appear normal."},
        "title": {"tr": "Rootkit denetimi (rkhunter)",
                  "en": "Rootkit check (rkhunter)"},
        "why": {"tr": "Bilinen rootkit izlerini, gizli dosyaları ve temel "
                      "sistem programlarındaki değişiklikleri denetler. Sistem "
                      "güncellemelerinden sonra yanlış pozitif uyarı "
                      "üretebilir; her uyarının altındaki açıklama dikkate "
                      "alınmalıdır.",
                "en": "Checks for known rootkit traces, hidden files and "
                      "changes in core system programs. It may produce false "
                      "positive warnings after system updates; the explanation "
                      "under each warning should be taken into account."},
    },
]


def check_root_locked():
    if not is_root():
        return {"status": NEEDROOT,
                "detail": {"tr": "Root hesabının durumu root yetkisiyle "
                                 "görülebilir.",
                           "en": "The root account state requires root to inspect."}}
    passwd = bin_path("passwd")
    code, out = run([passwd, "-S", "root"]) if passwd else (127, "")
    if code != 0 or not out:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Root hesabının durumu okunamadı.",
                           "en": "Could not read the root account state."}}
    parts = out.split()
    state = parts[1] if len(parts) > 1 else "?"
    if state not in ("L", "NP", "P"):
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Root hesabının durumu yorumlanamadı.",
                           "en": "Could not interpret the root account state."}}
    if state == "L":
        return {"status": OK,
                "detail": {"tr": "Root hesabı kilitli. Yönetici işlemleri sudo "
                                 "üzerinden yapılıyor ve günlüğe kaydediliyor.",
                           "en": "The root account is locked. Administrative work "
                                 "goes through sudo and is logged."}}
    if state == "NP":
        return {"status": FAIL,
                "detail": {"tr": "Root hesabının parolası yok. Bu ciddi bir "
                                 "güvenlik açığıdır.",
                           "en": "The root account has no password. This is a "
                                 "serious security hole."}}
    return {"status": WARN,
            "detail": {"tr": "Root hesabı parolalı ve açık. CarotOS'un "
                             "varsayılanı kilitli hesaptır.",
                       "en": "The root account is enabled with a password. The "
                             "CarotOS default is a locked account."}}


def check_empty_passwords():
    if not is_root():
        return {"status": NEEDROOT,
                "detail": {"tr": "Parola alanları root yetkisiyle okunabilir.",
                           "en": "Password fields can only be read as root."}}
    shadow = read_file("/etc/shadow")
    if shadow is None:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "/etc/shadow okunamadı.",
                           "en": "Could not read /etc/shadow."}}
    empty = []
    for line in shadow.splitlines():
        fields = line.split(":")
        if len(fields) > 1 and fields[1] == "":
            empty.append(fields[0])
    if empty:
        return {"status": FAIL,
                "detail": {"tr": f"Parolasız hesap var: {', '.join(empty)}",
                           "en": f"Account(s) without a password: "
                                 f"{', '.join(empty)}"}}
    return {"status": OK,
            "detail": {"tr": "Parolasız hesap yok.",
                       "en": "No accounts without a password."}}


def check_sudo_users():
    code, out = run(["getent", "group", "sudo"])
    members = ""
    if code == 0 and ":" in out:
        members = out.split(":")[-1]
    names = [n for n in members.split(",") if n]
    if not names:
        return {"status": WARN,
                "detail": {"tr": "sudo grubunda kullanıcı yok. Yönetici işlemi "
                                 "yapılamayabilir.",
                           "en": "No users are in the sudo group. Administrative "
                                 "work may be impossible."}}
    if len(names) > 3:
        return {"status": WARN,
                "detail": {"tr": f"{len(names)} kullanıcı yönetici yetkisine "
                                 f"sahip: {', '.join(names)}",
                           "en": f"{len(names)} users have administrator rights: "
                                 f"{', '.join(names)}"}}
    return {"status": OK,
            "detail": {"tr": f"Yönetici yetkisi olan kullanıcılar: "
                             f"{', '.join(names)}",
                       "en": f"Users with administrator rights: "
                             f"{', '.join(names)}"}}


def check_ssh_server():
    _, active = run(["systemctl", "is-active", "ssh"])
    if active.strip() != "active":
        return {"status": OK,
                "detail": {"tr": "SSH sunucusu çalışmıyor. Uzaktan oturum açma "
                                 "kapalı.",
                           "en": "The SSH server is not running. Remote login is "
                                 "closed."}}
    config = read_file("/etc/ssh/sshd_config") or ""
    permit = re.search(r"^\s*PermitRootLogin\s+(\S+)", config, re.M | re.I)
    if permit and permit.group(1).lower() in ("yes", "prohibit-password"):
        return {"status": FAIL,
                "detail": {"tr": f"SSH açık ve root ile oturum açmaya izin "
                                 f"veriyor (PermitRootLogin {permit.group(1)}).",
                           "en": f"SSH is open and permits root login "
                                 f"(PermitRootLogin {permit.group(1)})."}}
    return {"status": WARN,
            "detail": {"tr": "SSH sunucusu çalışıyor. İhtiyacınız yoksa kapatın.",
                       "en": "The SSH server is running. Disable it if you do not "
                             "need it."}}


def check_auth_failures():
    if not is_root():
        return {"status": NEEDROOT,
                "detail": {"tr": "Kimlik doğrulama günlüğü root yetkisiyle "
                                 "okunabilir.",
                           "en": "The authentication log requires root to read."}}
    code, out = run(["journalctl", "-b", "--no-pager", "-g",
                     "authentication failure|Failed password", "-q"], timeout=20)
    # H-12: systemd 257'de eslesme yoksa journalctl -g cikis kodu 1 verir; bos cikti
    # "0 deneme" demektir. Bos olmayan cikti ile kod 1 ya da diger kodlar hatadir.
    if code == 1 and not out.strip():
        code = 0
    if code != 0:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Günlük okunamadı.",
                           "en": "Could not read the log."}}
    count = len([l for l in out.splitlines() if l.strip()])
    if count > 20:
        return {"status": WARN,
                "detail": {"tr": f"Bu açılışta {count} başarısız kimlik doğrulama "
                                 f"denemesi kaydedilmiş.",
                           "en": f"{count} failed authentication attempts recorded "
                                 f"this boot."}}
    return {"status": OK,
            "detail": {"tr": f"Bu açılışta {count} başarısız giriş denemesi var.",
                       "en": f"{count} failed login attempts this boot."}}


def check_disk_usage():
    code, out = run(["df", "-P", "/"])
    if code != 0:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Disk kullanımı okunamadı.",
                           "en": "Could not read disk usage."}}
    lines = out.splitlines()
    if len(lines) < 2:
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Disk kullanımı okunamadı.",
                           "en": "Could not read disk usage."}}
    parts = lines[1].split()
    try:
        percent = int(parts[4].rstrip("%"))
    except (IndexError, ValueError):
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Disk kullanımı çözümlenemedi.",
                           "en": "Could not parse disk usage."}}
    free_kb = int(parts[3]) if parts[3].isdigit() else 0
    free_gb = free_kb / 1048576
    if percent >= 95:
        status = FAIL
    elif percent >= 85:
        status = WARN
    else:
        status = OK
    return {"status": status,
            "detail": {"tr": f"Kök bölüm %{percent} dolu, {free_gb:.1f} GB boş.",
                       "en": f"Root partition is {percent}% full, {free_gb:.1f} GB "
                             f"free."}}


def check_memory():
    content = read_file("/proc/meminfo") or ""
    values = {}
    for line in content.splitlines():
        key, _, rest = line.partition(":")
        digits = re.search(r"(\d+)", rest)
        if digits:
            values[key] = int(digits.group(1))
    total = values.get("MemTotal", 0) / 1048576
    available = values.get("MemAvailable", 0) / 1048576
    used = total - available
    sonuc = {"status": INFO,
             "detail": {"tr": f"{used:.2f} GB / {total:.2f} GB kullanımda",
                        "en": f"{used:.2f} GB / {total:.2f} GB in use"}}
    # Mobil modem (ModemManager) anahtari: CarotOS'ta varsayilan KAPALI (bellek). Karttaki
    # dugme bu duruma gore "ac" ya da "kapat" olur (bkz. KONTROLLER "memory" -> "modem").
    if have("ModemManager"):
        _, durum = run(["systemctl", "is-active", "ModemManager"])
        sonuc["modem"] = "active" if durum.strip() == "active" else "inactive"
        ek = ({"tr": " Mobil modem desteği açık.", "en": " Mobile modem support is on."}
              if sonuc["modem"] == "active" else
              {"tr": " Mobil modem desteği kapalı (bellek için).",
               "en": " Mobile modem support is off (to save memory)."})
        sonuc["detail"] = {k: v + ek[k] for k, v in sonuc["detail"].items()}
    return sonuc


def swap_cihazlari(swaps_metni):
    """/proc/swaps metninden [(yol, tur)] dondurur (zram dahil; baslik satiri atlanir)."""
    sonuc = []
    for satir in (swaps_metni or "").splitlines()[1:]:
        parca = satir.split()
        if len(parca) >= 2:
            yol = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), parca[0])
            sonuc.append((yol, parca[1]))
    return sonuc


def _swap_sifreli_mi(yol, tur):
    """True/False; belirlenemezse None. LUKS (dm-crypt) zincirde varsa sifreli sayilir:
    bolum -> crypt -> lvm -> swap gibi zincirler `lsblk -s` ile ust ust listelenir."""
    cihaz = yol
    if tur == "file":
        code, out = run(["findmnt", "-n", "-o", "SOURCE", "-T", yol])
        if code != 0 or not out:
            return None
        cihaz = out.splitlines()[0].split("[")[0]
    code, out = run(["lsblk", "-s", "-n", "-o", "TYPE", cihaz])
    if code != 0 or not out:
        return None
    return "crypt" in out.split()


def check_swap_encryption(swaps_metni=None, sifreli_mi=None):
    """Diskteki swap sifreli mi? zram (RAM ici) disk sayilmaz. Bellek icerigi (parola, anahtar)
    sifresiz swap yoluyla diske yazilabilir. Parametreler test icindir."""
    if swaps_metni is None:
        swaps_metni = read_file("/proc/swaps") or ""
    sifreli_mi = sifreli_mi or _swap_sifreli_mi
    cihazlar = swap_cihazlari(swaps_metni)
    # H-11: yalnizca /dev/zram* RAM ici sayilir (yolun herhangi bir yerinde "zram" gecen
    # diskteki swap dosyasi degil)
    diskte = [(y, t) for y, t in cihazlar if not y.startswith("/dev/zram")]
    if not cihazlar:
        return {"status": OK, "detail": {"tr": "Swap kullanılmıyor.", "en": "No swap is in use."}}
    if not diskte:
        return {"status": OK,
                "detail": {"tr": "Diskte swap yok; yalnızca RAM içinde sıkıştırılmış zram kullanılıyor.",
                           "en": "There is no swap on disk; only RAM-compressed zram is used."}}
    sifresiz, belirsiz = [], []
    for yol, tur in diskte:
        durum = sifreli_mi(yol, tur)
        if durum is False:
            sifresiz.append(yol)
        elif durum is None:
            belirsiz.append(yol)
    if sifresiz:
        liste = ", ".join(sifresiz)
        return {"status": WARN,
                "detail": {"tr": f"Diskte şifresiz swap var ({liste}): bellek içeriği (parolalar, anahtarlar) diske yazılmış olabilir.",
                           "en": f"Unencrypted swap on disk ({liste}): memory contents (passwords, keys) may be written to disk."}}
    if belirsiz:
        liste = ", ".join(belirsiz)
        return {"status": INFO,
                "detail": {"tr": f"Diskteki swap'ın şifreli olup olmadığı belirlenemedi ({liste}).",
                           "en": f"Could not tell whether swap on disk is encrypted ({liste})."}}
    liste = ", ".join(y for y, _ in diskte)
    return {"status": OK,
            "detail": {"tr": f"Diskteki swap şifreli ({liste}).",
                       "en": f"Swap on disk is encrypted ({liste})."}}


def check_world_writable():
    """/etc altinda herkesin yazabildigi dosya guvenlik riskidir."""
    code, out = run(["find", "/etc", "-xdev", "-type", "f", "-perm", "-0002",
                     "-not", "-path", "*/shadow*"], timeout=25)
    if code not in (0, 1):
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "Dosya izinleri taranamadı.",
                           "en": "Could not scan file permissions."}}
    files = [l for l in out.splitlines() if l.strip() and l.startswith("/etc")]
    hata = [l for l in out.splitlines() if l.strip() and not l.startswith("/etc")]
    if not files and (hata or code == 1):
        # H-08: find okunamayan dizinlerde hata verdi; tam taranmadi, "yok" denemez
        return {"status": INFO, "unknown": True,
                "detail": {"tr": "/etc altı yalnızca kısmen taranabildi (bazı "
                                 "dizinler okunamadı); herkesin yazabildiği "
                                 "dosya bulunamadı. Root ile tam denetimi "
                                 "deneyin.",
                           "en": "/etc could only be scanned partially (some "
                                 "directories were unreadable); no world-"
                                 "writable file was found. Try the full audit "
                                 "as root."}}
    if files:
        return {"status": FAIL,
                "detail": {"tr": f"/etc altında herkesin yazabildiği "
                                 f"{len(files)} dosya var: "
                                 f"{', '.join(files[:4])}",
                           "en": f"{len(files)} world-writable file(s) under /etc: "
                                 f"{', '.join(files[:4])}"}}
    return {"status": OK,
            "detail": {"tr": "/etc altında herkesin yazabildiği dosya yok.",
                       "en": "No world-writable files under /etc."}}


# ---------------------------------------------------------------------------
# Denetim kaydi
# ---------------------------------------------------------------------------

CATEGORIES = [
    ("system",   {"tr": "Sistem",              "en": "System"}),
    ("updates",  {"tr": "Güncellemeler",       "en": "Updates"}),
    ("repos",    {"tr": "Depolar",             "en": "Repositories"}),
    ("network",  {"tr": "Ağ ve güvenlik duvarı", "en": "Network & firewall"}),
    ("protect",  {"tr": "Koruma katmanları",   "en": "Protection layers"}),
    ("accounts", {"tr": "Hesaplar ve erişim",  "en": "Accounts & access"}),
    ("storage",  {"tr": "Disk ve bellek",      "en": "Storage & memory"}),
    ("deep",     {"tr": "Ayrıntılı taramalar", "en": "Detailed scans"}),
]

# Karttaki ac/kapat servis anahtarlari: denetim sonucunda bu adla "active"/"inactive"
# durumu, CHECKS kaydinda ayni adla iki eylem bulunur (ports -> mdns, memory -> modem).
ANAHTAR_ALANLARI = ("mdns", "modem")

CHECKS = [
    {
        "id": "os_info", "category": "system", "func": check_os_info,
        "title": {"tr": "Sistem bilgisi", "en": "System information"},
        "why": {"tr": "Hangi sürümü ve çekirdeği kullandığınız, destek alırken "
                      "ilk sorulan bilgidir.",
                "en": "The version and kernel you run is the first thing asked "
                      "when you seek support."},
    },
    {
        "id": "uptime", "category": "system", "func": check_uptime,
        "title": {"tr": "Çalışma süresi", "en": "Uptime"},
        "why": {"tr": "Uzun süre yeniden başlatılmayan sistemler, kurulmuş "
                      "çekirdek güncellemelerinden yararlanamaz.",
                "en": "Systems that go a long time without a restart do not "
                      "benefit from installed kernel updates."},
    },
    {
        "id": "reboot", "category": "system", "func": check_reboot_required,
        "title": {"tr": "Yeniden başlatma durumu", "en": "Reboot status"},
        "why": {"tr": "Çekirdek ve kütüphane güncellemeleri ancak yeniden "
                      "başlatmadan sonra tam olarak devreye girer.",
                "en": "Kernel and library updates only take full effect after a "
                      "restart."},
        "fix": "sudo reboot",
        "action": {"cmd": 'systemctl reboot',
                   "label": {'tr': 'Yeniden başlat', 'en': 'Restart'},
                   "confirm": True},
    },
    {
        "id": "failed_units", "category": "system", "func": check_failed_units,
        "title": {"tr": "Başarısız servisler", "en": "Failed services"},
        "why": {"tr": "Başarısız bir servis, sessizce devre dışı kalmış bir "
                      "koruma katmanı anlamına gelebilir.",
                "en": "A failed service can mean a protective layer has quietly "
                      "stopped working."},
        "fix": "systemctl --failed",
    },
    {
        "id": "updates", "category": "updates", "func": check_pending_updates,
        "title": {"tr": "Bekleyen güncellemeler", "en": "Pending updates"},
        "why": {"tr": "Yayımlanmış bir güvenlik yaması kurulmadığı sürece "
                      "sistemi korumaz. Saldırganlar bilinen açıkları hedefler.",
                "en": "A published security patch protects nothing until it is "
                      "installed. Attackers target known holes."},
        "fix": "sudo apt update && sudo apt upgrade && sudo apt-get --no-remove dist-upgrade",
        "action": {"cmd": 'apt-get update && DEBIAN_FRONTEND=noninteractive apt-get -y upgrade && '
                          'DEBIAN_FRONTEND=noninteractive apt-get -y --no-remove dist-upgrade',
                   "label": {'tr': 'Güncelle', 'en': 'Update'},
                   "confirm": True,
                   # H-02/H-07: onay iletisi eylemin gercek kapsamini soyler
                   "note": {"tr": "Paket listesi yenilenecek, ardından bekleyen tüm "
                                  "güncellemeler kurulacaktır. Yeni paket kurulumu "
                                  "gerektiren güncellemeler (ör. yeni çekirdek) de "
                                  "kurulur; hiçbir paket kaldırılmaz.",
                            "en": "The package list will be refreshed, then all "
                                  "pending updates will be installed. Updates that "
                                  "need new packages (e.g. a new kernel) are "
                                  "installed too; no package is removed."}},
    },
    {
        "id": "apt_age", "category": "updates", "func": check_last_apt_update,
        "title": {"tr": "Paket listesinin tazeliği", "en": "Package list freshness"},
        "why": {"tr": "Paket listesi eskiyse sistem yeni yamalardan haberdar "
                      "olmaz; güncelleme yok sanır.",
                "en": "If the package list is stale the system does not learn "
                      "about new patches and believes it is up to date."},
        "fix": "sudo apt update",
        "action": {"cmd": 'apt-get update',
                   "label": {'tr': 'Listeyi yenile', 'en': 'Refresh list'},
                   "confirm": False},
    },
    {
        "id": "unattended", "category": "updates", "func": check_unattended,
        "title": {"tr": "Otomatik güvenlik güncellemeleri",
                  "en": "Automatic security updates"},
        "why": {"tr": "Elle güncelleme unutulur. Otomatik güncelleme, kritik "
                      "yamaların gecikmeden uygulanmasını sağlar.",
                "en": "Manual updates get forgotten. Automatic updates ensure "
                      "critical patches are applied without delay."},
        "fix": "sudo apt install unattended-upgrades",
        "action": {"cmd": 'DEBIAN_FRONTEND=noninteractive apt-get install -y unattended-upgrades',
                   "label": {'tr': 'Kur', 'en': 'Install'},
                   "confirm": False},
    },
    {
        "id": "repos", "category": "repos", "func": check_repositories,
        "title": {"tr": "Yazılım depoları", "en": "Software repositories"},
        "why": {"tr": "Depo tanımlı değilse sistem ne yazılım kurabilir ne de "
                      "güvenlik güncellemesi alabilir. Sessizce kapalı kalır.",
                "en": "Without a repository the system can neither install "
                      "software nor receive security updates. It fails silently."},
        "fix": "cat /etc/apt/sources.list.d/debian.sources",
        "action": {"cmd": "F=/etc/apt/sources.list.d/debian.sources; "
                          "{ [ ! -f \"$F\" ] || cp -a \"$F\" \"$F.carotos-yedek-$(date +%Y%m%d-%H%M%S)\"; } && "
                          "printf '%s\\n' 'Types: deb' 'URIs: http://deb.debian.org/debian' 'Suites: trixie trixie-updates' 'Components: main contrib non-free non-free-firmware' 'Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg' '' 'Types: deb' 'URIs: http://security.debian.org/debian-security' 'Suites: trixie-security' 'Components: main contrib non-free non-free-firmware' 'Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg' > \"$F\" && sed -i 's|^deb cdrom:|#deb cdrom:|' /etc/apt/sources.list; apt-get update",
                   "label": {'tr': 'Depoları yapılandır', 'en': 'Configure repositories'},
                   "confirm": True,
                   "note": {"tr": "/etc/apt/sources.list.d/debian.sources dosyası "
                                  "Debian trixie için standart depolarla "
                                  "değiştirilecek (özel yansı, backports ve üçüncü "
                                  "taraf satırları dahil önceki içerik, aynı "
                                  "klasörde zaman damgalı bir yedeğe kopyalanır), "
                                  "/etc/apt/sources.list içindeki kurulum CD'si "
                                  "satırları yoruma alınacak ve paket listesi "
                                  "güncellenecektir.",
                            "en": "/etc/apt/sources.list.d/debian.sources will be "
                                  "replaced with the standard Debian trixie "
                                  "repositories (the previous content, including "
                                  "any custom mirror, backports and third-party "
                                  "lines, is copied to a timestamped backup in the "
                                  "same folder), the installation CD lines in "
                                  "/etc/apt/sources.list will be commented out and "
                                  "the package list will be refreshed."}},
    },
    {
        "id": "fw_enabled", "category": "network", "func": check_firewall_enabled,
        "title": {"tr": "Güvenlik duvarı", "en": "Firewall"},
        "why": {"tr": "Güvenlik duvarı, dışarıdan gelen istenmeyen bağlantıları "
                      "servise ulaşmadan durdurur.",
                "en": "The firewall stops unwanted inbound connections before "
                      "they reach a service."},
        "fix": "sudo ufw enable",
        "action": {"cmd": 'ufw --force enable',
                   "label": {'tr': 'Duvarı aç', 'en': 'Enable firewall'},
                   "confirm": False},
        "off": {"cmd": 'ufw disable',
                "label": {'tr': 'Devre dışı bırak', 'en': 'Disable'},
                "confirm": True,
                "warning": {"tr": "Güvenlik duvarı devre dışı bırakılacaktır ve "
                                  "yeniden başlatmadan sonra da devre dışı "
                                  "kalacaktır. Gelen bağlantılar "
                                  "filtrelenmeyecektir. Bu karttaki düğme ile "
                                  "yeniden etkinleştirilebilir.",
                            "en": "The firewall will be disabled and will "
                                  "remain disabled after a restart. Incoming "
                                  "connections will not be filtered. It can be "
                                  "re-enabled with the button on this card."}},
    },
    {
        "id": "fw_policy", "category": "network", "func": check_firewall_policy,
        "title": {"tr": "Varsayılan kural", "en": "Default policy"},
        "why": {"tr": "Doğru varsayılan, izin verilmeyen her şeyi engellemektir. "
                      "Tersi durumda unutulan her port açık kalır.",
                "en": "The correct default is to block anything not explicitly "
                      "allowed. Otherwise every forgotten port stays open."},
        "fix": "sudo ufw default deny incoming",
        "action": {"cmd": 'ufw default deny incoming',
                   "label": {'tr': 'Varsayılanı düzelt', 'en': 'Fix default'},
                   "confirm": False},
    },
    {
        "id": "ports", "category": "network", "func": check_listening_ports,
        "title": {"tr": "Dinlenen portlar", "en": "Listening ports"},
        "why": {"tr": "Dışarıya açık her port bir giriş noktasıdır. Yalnızca "
                      "ihtiyaç duyulanlar açık olmalıdır.",
                "en": "Every externally exposed port is an entry point. Only the "
                      "ones you need should be open."},
        "fix": "sudo ss -tulnp",       # hangi programin dinledigini gosterir; gereksizse o servisi kapatin
        # Ag kesfi (mDNS/avahi) anahtari: varsayilan ACIK kalir (yazici/cihaz kesfi calissin); kapatmak
        # gizlilik icindir. Dugme sonucun "mdns" durumuna gore secilir (ac / kapat), geri alinabilir.
        "mdns": {
            "active": {"cmd": "systemctl disable --now avahi-daemon.socket avahi-daemon.service",
                       "label": {"tr": "Ağ keşfini kapat", "en": "Turn off network discovery"},
                       "confirm": True,
                       "note": {"tr": "Ağdaki yazıcılar ve cihazlar kendiliğinden bulunmaz, ad.local adresleri "
                                      "çalışmaz. Bilgisayarının adı ağda duyurulmaz. İstediğin an bu karttan "
                                      "tekrar açabilirsin.",
                                "en": "Printers and devices on the network will no longer be found automatically, "
                                      "and name.local addresses stop working. Your computer's name is no longer "
                                      "announced on the network. You can turn it back on from this card at any time."}},
            "inactive": {"cmd": "systemctl enable --now avahi-daemon.socket avahi-daemon.service",
                         "label": {"tr": "Ağ keşfini aç", "en": "Turn on network discovery"},
                         "confirm": False},
        },
    },
    {
        "id": "fail2ban", "category": "network", "func": check_fail2ban,
        "title": {"tr": "Kaba kuvvet koruması", "en": "Brute-force protection"},
        "why": {"tr": "fail2ban, art arda başarısız giriş deneyen adresleri "
                      "geçici olarak engeller.",
                "en": "fail2ban temporarily blocks addresses that repeatedly fail "
                      "to log in."},
        "fix": "sudo systemctl enable --now fail2ban",
        "action": {"cmd": 'systemctl enable --now fail2ban',
                   "label": {'tr': 'Başlat', 'en': 'Start'},
                   "confirm": False},
    },
    {
        "id": "apparmor", "category": "protect", "func": check_apparmor_enabled,
        "title": {"tr": "AppArmor (uygulama kısıtlama)",
                  "en": "AppArmor (application confinement)"},
        "why": {"tr": "AppArmor, programların yalnızca izin verilen dosya ve "
                      "kaynaklara erişmesini sağlar. Ele geçirilen bir "
                      "programın verebileceği zarar bu sayede sınırlandırılır.",
                "en": "AppArmor restricts programs to the files and resources "
                      "they are permitted to access. This limits the damage "
                      "that a compromised program can cause."},
        "fix": "sudo systemctl enable --now apparmor",
        "action": {"cmd": 'systemctl enable --now apparmor',
                   "label": {'tr': 'Etkinleştir', 'en': 'Enable'},
                   "confirm": False},
        # Hizmeti durdurmak yuklu profilleri bellekten kaldirmaz; bu nedenle
        # aa-teardown da calistirilir. Profil listesi zaten bossa basarili sayilir.
        "off": {"cmd": 'systemctl disable --now apparmor && '
                       '{ aa-teardown || [ -z "$(cat /sys/kernel/security/apparmor/profiles)" ]; }',
                "label": {'tr': 'Devre dışı bırak', 'en': 'Disable'},
                "confirm": True,
                "warning": {"tr": "AppArmor devre dışı bırakılacak, yüklü profiller "
                                  "bellekten kaldırılacak ve yeniden başlatmadan "
                                  "sonra da devre dışı kalacaktır. Programlar "
                                  "profillerle kısıtlanmayacaktır. Bu karttaki "
                                  "düğme ile yeniden etkinleştirilebilir; "
                                  "etkinleştirildiğinde çalışmakta olan "
                                  "programlar, kapatılıp yeniden açılana kadar "
                                  "kısıtlanmaz.",
                            "en": "AppArmor will be disabled, the loaded profiles "
                                  "will be removed from memory and it will remain "
                                  "disabled after a restart. Programs will not be "
                                  "restricted by profiles. It can be re-enabled "
                                  "with the button on this card; once enabled, "
                                  "programs that are already running are not "
                                  "restricted until they are closed and opened "
                                  "again."}},
    },
    {
        "id": "apparmor_profiles", "category": "protect",
        "func": check_apparmor_profiles,
        "title": {"tr": "AppArmor profilleri", "en": "AppArmor profiles"},
        "why": {"tr": "Zorlayıcı moddaki profiller ihlalleri engeller; şikâyet "
                      "modundakiler yalnızca kayıt tutar. Debian bazı "
                      "profilleri bilerek şikâyet modunda dağıtır; bu bir hata "
                      "değildir.",
                "en": "Profiles in enforce mode block violations; those in "
                      "complain mode only keep a record. Debian distributes "
                      "some profiles in complain mode on purpose; this is not "
                      "an error."},
        "fix": "sudo aa-status",
    },
    {
        "id": "av_definitions", "category": "protect",
        "func": check_av_definitions,
        "title": {"tr": "Virüs tanımları (Carotene)",
                  "en": "Virus definitions (Carotene)"},
        "why": {"tr": "Carotene, dosyaları bilinen zararlı yazılım imzalarıyla "
                      "karşılaştırır. Her gün yeni imzalar yayımlanır; "
                      "tanımlar güncellenmedikçe yeni tehditler bulunamaz. "
                      "Arka planda otomatik güncelleme yapılmaz.",
                "en": "Carotene compares files with known malware signatures. "
                      "New signatures are published every day; new threats "
                      "cannot be found unless the definitions are updated. No "
                      "automatic update runs in the background."},
        "fix": "sudo freshclam",
        "action": {"cmd": 'systemctl stop clamav-freshclam 2>/dev/null; '
                          'LC_ALL=C freshclam',
                   "label": {'tr': 'Tanımları güncelle', 'en': 'Update definitions'},
                   "confirm": False},
    },
    {
        "id": "root_locked", "category": "accounts", "func": check_root_locked,
        "title": {"tr": "Root hesabı", "en": "Root account"},
        "why": {"tr": "Root kilitliyken tüm yönetici işlemleri sudo üzerinden "
                      "geçer ve kim ne yaptı günlüğe yazılır.",
                "en": "With root locked, all administrative work goes through "
                      "sudo and who did what is written to the log."},
        "fix": "sudo passwd -l root",
        "action": {"cmd": 'passwd -l root',
                   "label": {'tr': "Root'u kilitle", 'en': 'Lock root'},
                   "confirm": True},
    },
    {
        "id": "empty_pw", "category": "accounts", "func": check_empty_passwords,
        "title": {"tr": "Parolasız hesaplar", "en": "Accounts without a password"},
        "why": {"tr": "Parolasız bir hesap, makineye fiziksel erişimi olan "
                      "herkese kapıyı açar.",
                "en": "An account with no password opens the door to anyone with "
                      "physical access to the machine."},
        "fix": "sudo passwd KULLANICI",
    },
    {
        "id": "sudo_users", "category": "accounts", "func": check_sudo_users,
        "title": {"tr": "Yönetici yetkisi olanlar", "en": "Users with admin rights"},
        "why": {"tr": "Yönetici yetkisi ne kadar az kişide olursa, hatalı veya "
                      "kötü niyetli değişiklik riski o kadar azalır.",
                "en": "The fewer people hold administrator rights, the lower the "
                      "risk of mistaken or malicious changes."},
        "fix": "getent group sudo",
    },
    {
        "id": "ssh", "category": "accounts", "func": check_ssh_server,
        "title": {"tr": "Uzaktan erişim (SSH)", "en": "Remote access (SSH)"},
        "why": {"tr": "Çalışan bir SSH sunucusu, ağdaki herkesin oturum açmayı "
                      "denemesine izin verir.",
                "en": "A running SSH server lets anyone on the network attempt "
                      "to log in."},
        "fix": "sudo systemctl disable --now ssh",
        "action": {"cmd": 'systemctl disable --now ssh',
                   "label": {'tr': "SSH'ı kapat", 'en': 'Disable SSH'},
                   "confirm": True},
    },
    {
        "id": "auth_fail", "category": "accounts", "func": check_auth_failures,
        "title": {"tr": "Başarısız giriş denemeleri", "en": "Failed login attempts"},
        "why": {"tr": "Olağandışı sayıda başarısız deneme, parola tahmin "
                      "saldırısının işareti olabilir.",
                "en": "An unusual number of failed attempts can signal a password "
                      "guessing attack."},
        "fix": "journalctl -b -g 'Failed password'",
    },
    {
        "id": "world_writable", "category": "accounts", "func": check_world_writable,
        "title": {"tr": "Dosya izinleri", "en": "File permissions"},
        "why": {"tr": "/etc altında herkesin yazabildiği bir ayar dosyası, "
                      "yetkisiz kullanıcının sistemi değiştirmesine izin verir.",
                "en": "A world-writable configuration file under /etc lets an "
                      "unprivileged user change the system."},
        "fix": "find /etc -type f -perm -0002",
        "action": {"cmd": "find /etc -xdev -type f -perm -0002 -not -path '*/shadow*' -exec chmod o-w {} +",
                   "label": {'tr': 'İzinleri düzelt', 'en': 'Fix permissions'},
                   "confirm": False},
    },
    {
        "id": "disk", "category": "storage", "func": check_disk_usage,
        "title": {"tr": "Disk kullanımı", "en": "Disk usage"},
        "why": {"tr": "Disk dolduğunda günlük kaydı durur, güncelleme yapılamaz "
                      "ve bazı servisler açılmaz.",
                "en": "When the disk fills up, logging stops, updates fail and "
                      "some services will not start."},
        "fix": "sudo apt clean && du -sh /var/log/*",
        # H-07: eylem onay iletisinde soylenenle sinirlandi: kimlik dogrulama gunlukleri
        # kisaltilmaz, ayar dosyalari silinmez (--purge yok).
        "action": {"cmd": 'apt-get clean; '
                          'DEBIAN_FRONTEND=noninteractive apt-get -y autoremove',
                   "label": {'tr': 'Yer aç', 'en': 'Free up space'},
                   "confirm": True,
                   "note": {"tr": "Paket önbelleği temizlenecek ve artık hiçbir "
                                  "paketin gerek duymadığı otomatik kurulmuş "
                                  "paketler kaldırılacaktır (ayar dosyaları "
                                  "silinmez). Sistem günlüklerine dokunulmaz.",
                            "en": "The package cache will be cleaned and "
                                  "automatically installed packages that no "
                                  "other package needs any more will be removed "
                                  "(configuration files are kept). System logs "
                                  "are not touched."}},
    },
    {
        "id": "memory", "category": "storage", "func": check_memory,
        "title": {"tr": "Bellek kullanımı", "en": "Memory usage"},
        "why": {"tr": "Boştaki bellek kullanımı, sistemin ne kadar hafif "
                      "çalıştığını gösterir.",
                "en": "Idle memory usage shows how lightweight the system is."},
        "fix": "free -h",
        # Mobil modem (ModemManager) anahtari: varsayilan KAPALI; USB/dahili 4G modem kullanan acar.
        "modem": {
            "inactive": {"cmd": "systemctl enable --now ModemManager.service",
                         "label": {"tr": "Mobil modem desteğini aç", "en": "Turn on mobile modem support"},
                         "confirm": True,
                         "note": {"tr": "USB ya da dahili 4G/LTE modemin kendiliğinden tanınması için "
                                        "ModemManager servisi başlatılır ve açılışta da çalışır. Arka planda "
                                        "biraz bellek kullanır. İstediğin an bu karttan kapatabilirsin.",
                                  "en": "The ModemManager service is started, and runs at boot, so that a USB "
                                        "or built-in 4G/LTE modem is recognised automatically. It uses a little "
                                        "memory in the background. You can turn it off from this card at any time."}},
            "active": {"cmd": "systemctl disable --now ModemManager.service",
                       "label": {"tr": "Mobil modem desteğini kapat", "en": "Turn off mobile modem support"},
                       "confirm": True,
                       "note": {"tr": "USB ya da dahili 4G/LTE modemler artık kendiliğinden tanınmaz ve "
                                      "ModemManager servisinin kullandığı bellek boşalır. İstediğin an bu "
                                      "karttan tekrar açabilirsin.",
                                "en": "USB or built-in 4G/LTE modems will no longer be recognised "
                                      "automatically, and the memory used by the ModemManager service is freed. "
                                      "You can turn it back on from this card at any time."}},
        },
    },
    {
        "id": "swap_crypt", "category": "storage", "func": check_swap_encryption,
        "title": {"tr": "Swap şifreleme", "en": "Swap encryption"},
        "why": {"tr": "Bellek dolunca sistem içeriğini diske yazar; şifresiz swap, parolaların ve "
                      "anahtarların diskte kalmasına yol açabilir.",
                "en": "When memory fills up the system writes its contents to disk; unencrypted swap "
                      "can leave passwords and keys on disk."},
        "fix": "swapon --show; lsblk -s -o NAME,TYPE",
        # H-07: fstab her seferinde zaman damgali yeni bir yedege alinir (ilk yedek ezilmez).
        "action": {"cmd": "awk 'NR>1 && $1 !~ /^\\/dev\\/zram/ {print $1}' /proc/swaps | xargs -r -d '\\n' swapoff; "
                          "cp -a /etc/fstab /etc/fstab.carotos-yedek-$(date +%Y%m%d-%H%M%S) && "
                          "sed -i -E '/^[^#].*[[:space:]]swap[[:space:]]/ s/^/#/' /etc/fstab",
                   "label": {'tr': 'Disk swap\'ını kapat', 'en': 'Disable disk swap'},
                   "confirm": True,
                   "note": {"tr": "Diskteki tüm swap alanları (şifreli olanlar dahil) "
                                  "hemen kapatılacak ve /etc/fstab içindeki swap "
                                  "satırları yoruma alınacaktır; fstab'ın zaman "
                                  "damgalı bir yedeği alınır. RAM içindeki zram "
                                  "etkilenmez.",
                            "en": "All swap areas on disk (including encrypted "
                                  "ones) will be turned off immediately and the "
                                  "swap lines in /etc/fstab will be commented out; "
                                  "a timestamped backup of fstab is made. zram in "
                                  "RAM is not affected."}},
    },
]


def run_all_checks():
    """Tum denetimleri calistirir, sonuc listesi dondurur."""
    results = []
    for check in CHECKS:
        try:
            outcome = check["func"]()
        except Exception as exc:  # denetim cokerse uygulama durmasin
            outcome = {"status": INFO, "unknown": True,
                       "detail": {"tr": f"Denetim çalıştırılamadı: {exc}",
                                  "en": f"Check could not run: {exc}"}}
        sonuc = {
            "id": check["id"],
            "category": check["category"],
            "status": outcome["status"],
            "detail": outcome["detail"],
        }
        if outcome.get("unknown"):
            sonuc["unknown"] = True
        results.append(sonuc)
    return dil.zenginlestir(results)    # calisma aninda uretilen tr/en sozlukleri de yedekli


def not_run(results):
    """H-06: sonuc uretemeyen denetimler (root gerektirenler dahil). Dogasi geregi bilgi
    veren denetimler (sistem bilgisi, calisma suresi...) ve "kurulu degil" gibi gecerli
    bilgiler sayilmaz."""
    return sum(1 for r in results
               if r["status"] == NEEDROOT or (r["status"] == INFO and r.get("unknown")))


def score(results):
    """Puana yalnizca OK/WARN/FAIL girer; INFO ve NEEDROOT sayilmaz."""
    weights = {OK: 1.0, WARN: 0.5, FAIL: 0.0}
    counted = [r for r in results if r["status"] in weights]
    if not counted:
        return 0, 0, 0, 0
    total = sum(weights[r["status"]] for r in counted)
    percent = int(round(100 * total / len(counted)))
    ok = sum(1 for r in counted if r["status"] == OK)
    warn = sum(1 for r in counted if r["status"] == WARN)
    fail = sum(1 for r in counted if r["status"] == FAIL)
    return percent, ok, warn, fail


def audit_json_coz(code, out):
    """pkexec --audit-json ciktisini sonuc listesine cevirir; gecersizse None.
    stderr de ciktiya karistigindan JSON yoksa son satira bakilir."""
    if code != 0:
        return None
    adaylar = [out or ""]
    satirlar = [s for s in (out or "").splitlines() if s.strip()]
    if satirlar:
        adaylar.append(satirlar[-1])
    for aday in adaylar:
        try:
            veri = json.loads(aday)
        except ValueError:
            continue
        if isinstance(veri, list) and veri and all(
                isinstance(r, dict) and "id" in r and "status" in r
                and "detail" in r for r in veri):
            return dil.zenginlestir(veri)
    return None


if __name__ == "__main__" and "--audit-json" in sys.argv:
    print(json.dumps(run_all_checks(), ensure_ascii=False))
    sys.exit(0)



# ===========================================================================
# Arayüz (CarotOS ortak grafit teması)
# ===========================================================================

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib  # noqa: E402

import threading  # noqa: E402

import tema  # noqa: E402
from bekleme_cubugu import SweepBar  # noqa: E402

VURGU = "health"          # ortak/tema.py: nane yeşili

CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "carotos-health")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

# Depodan calistirilinca (kurulu degilken) simge depo icindeki yoldan bulunur.
_KOK = os.path.abspath(os.path.join(BASE_DIR, "..", "..", ".."))
LOGO_CANDIDATES = [
    os.path.join(_KOK, "usr/share/icons/hicolor/256x256/apps/carotos-health.png"),
    "/usr/share/icons/hicolor/256x256/apps/carotos-health.png",
    "/usr/share/carotos/welcome/logo.png",
]

UI = {
    "app_title": {"tr": "CarotOS Sistem Sağlığı", "en": "CarotOS System Health"},
    "header_sub": {"tr": "Güvenlik ve bakım denetimi",
                   "en": "Security and maintenance audit"},
    "summary": {"tr": "Özet", "en": "Summary"},
    "summary_sub": {"tr": "Sağlık puanı ve dikkat gerektiren bulgular",
                    "en": "Health score and findings that need attention"},
    "refresh": {"tr": "Yeniden denetle", "en": "Re-scan"},
    "full_audit": {"tr": "Root ile tam denetim", "en": "Full audit as root"},
    "export": {"tr": "Raporu kaydet", "en": "Save report"},
    "scanning": {"tr": "Denetleniyor…", "en": "Scanning…"},
    "ready": {"tr": "Hazır", "en": "Ready"},
    "score": {"tr": "Sağlık puanı", "en": "Health score"},
    "why": {"tr": "Neden önemli", "en": "Why it matters"},
    "suggested": {"tr": "Önerilen komut", "en": "Suggested command"},
    "count_ok": {"tr": "sorunsuz", "en": "passed"},
    "count_warn": {"tr": "iyileştirilebilir", "en": "could improve"},
    "count_fail": {"tr": "dikkat", "en": "needs attention"},
    "root_hint": {
        "tr": "Bazı denetimler root yetkisi ister. Tam sonuç için üstteki "
              "“Root ile tam denetim” düğmesini kullanın.",
        "en": "Some checks require root. Use “Full audit as root” above for full "
              "results.",
    },
    "saved": {"tr": "Rapor kaydedildi: {path}", "en": "Report saved: {path}"},
    "save_failed": {"tr": "Rapor kaydedilemedi.", "en": "Could not save report."},
    "audit_failed": {
        "tr": "Tam denetim çalıştırılamadı (iptal edildi veya yetki verilmedi).",
        "en": "The full audit could not run (cancelled or not authorised).",
    },
    "audit_error": {
        "tr": "Tam denetim çalışırken hata verdi (çıkış kodu {code}).",
        "en": "The full audit failed while running (exit code {code}).",
    },
    "not_run": {
        "tr": "{ran}/{total} denetim sonuç üretti. {n} denetim çalıştırılamadı "
              "ya da root yetkisi gerektiriyor; sonuç eksiktir.",
        "en": "{ran}/{total} checks produced a result. {n} check(s) could not "
              "run or need root; the result is incomplete.",
    },
    "stale": {
        "tr": "Bu sonuç saat {time} root denetiminden kalmadır ve güncel "
              "olmayabilir. Güncel sonuç için “Root ile tam denetim” düğmesini "
              "kullanın.",
        "en": "This result is from the root audit at {time} and may be out of "
              "date. Use “Full audit as root” for a current result.",
    },
    "as_root": {"tr": "root ile denetlendi", "en": "audited as root"},
    "confirm_body": {
        "tr": "“{action}” işlemi uygulanacak. Devam edilsin mi?",
        "en": "The action “{action}” will be applied. Continue?",
    },
    "applying": {"tr": "{action} uygulanıyor…", "en": "Applying {action}…"},
    "fix_ok": {"tr": "{title}: düzeltme uygulandı, yeniden denetleniyor.",
               "en": "{title}: fix applied, re-scanning."},
    "fix_failed": {"tr": "{title}: düzeltme başarısız oldu.",
                   "en": "{title}: the fix failed."},
    "fix_cancelled": {"tr": "İşlem iptal edildi veya yetki verilmedi.",
                      "en": "The action was cancelled or not authorised."},
    "all_clear_baslik": {"tr": "Her şey yolunda", "en": "All good"},
    "all_clear": {"tr": "Dikkat gerektiren bulgu yok.",
                  "en": "Nothing needs attention."},
    "deep_intro": {
        "tr": "Ayrıntılı taramalar yönetici yetkisi gerektirir ve uzun "
              "sürebilir. Yalnızca kullanıcı başlattığında çalıştırılır. "
              "Sonuçlar yalnızca tespit edilen bulguları listeler; sistemin "
              "güvenli olduğunu garanti etmez.",
        "en": "Detailed scans require administrator privileges and may take a "
              "long time. They are run only when started by the user. Results "
              "list only the findings detected and do not guarantee that the "
              "system is secure.",
    },
    "deep_none": {"tr": "Henüz çalıştırılmamıştır.", "en": "Not run yet."},
    "deep_missing": {"tr": "Bu araç kurulu değildir.",
                     "en": "This tool is not installed."},
    "deep_working": {"tr": "Tarama sürmektedir.", "en": "Scan in progress."},
    "deep_badge_none": {"tr": "ÇALIŞTIRILMADI", "en": "NOT RUN"},
    "deep_badge_run": {"tr": "ÇALIŞIYOR", "en": "RUNNING"},
    "deep_scan": {"tr": "Tara", "en": "Scan"},
    "deep_rescan": {"tr": "Yeniden tara", "en": "Scan again"},
    "deep_propupd": {"tr": "Kaydı yenile", "en": "Refresh record"},
    "deep_running": {"tr": "{title} çalışmaktadır. İşlem birkaç dakika "
                           "sürebilir.",
                     "en": "{title} is running. This may take a few minutes."},
    "deep_finished": {"tr": "{title}: tarama tamamlandı.",
                      "en": "{title}: scan completed."},
    "deep_propupd_ok": {"tr": "{title}: karşılaştırma kaydı yenilendi.",
                        "en": "{title}: comparison record refreshed."},
    "deep_propupd_failed": {"tr": "{title}: karşılaştırma kaydı yenilenemedi.",
                            "en": "{title}: the comparison record could not be "
                                  "refreshed."},
    "deep_live_note": {
        "tr": "Canlı oturumda çalışılmaktadır. Sistem her açılışta "
              "sıfırlandığından karşılaştırma kaydı kalıcı değildir; sonuçlar "
              "yalnızca o anki durumu yansıtır.",
        "en": "A live session is in use. Because the system is reset at every "
              "boot, the comparison record is not permanent; results reflect "
              "only the current state.",
    },
    "kapat": {"tr": "Kapat", "en": "Close"},
    "iptal": {"tr": "İptal", "en": "Cancel"},
    "uygula": {"tr": "Uygula", "en": "Apply"},
    "gorunum_koyu": {"tr": "Koyu", "en": "Dark"},
    "gorunum_acik": {"tr": "Açık", "en": "Light"},
}

STATUS_LABEL = {
    OK: {"tr": "SORUNSUZ", "en": "PASS"},
    WARN: {"tr": "UYARI", "en": "WARNING"},
    FAIL: {"tr": "DİKKAT", "en": "ATTENTION"},
    INFO: {"tr": "BİLGİ", "en": "INFO"},
    NEEDROOT: {"tr": "ROOT GEREKLİ", "en": "ROOT REQUIRED"},
}

# Durum -> ortak temadaki rozet rengi
STATUS_RENK = {OK: "yesil", WARN: "sari", FAIL: "kirmizi", INFO: "gri", NEEDROOT: "gri"}

# Kenar menüsü simgeleri
KATEGORI_IKON = {
    "summary": "kalp", "system": "ayar", "updates": "indir", "repos": "dosya",
    "network": "ag", "protect": "kalkan", "accounts": "kisi", "storage": "pano",
    "deep": "hedef",
}


# tr/en sozlukleri her dil icin yedekli olur (eksik ceviri Ingilizceye duser)
UI = dil.zenginlestir(UI)
STATUS_LABEL = dil.zenginlestir(STATUS_LABEL)
CHECKS = dil.zenginlestir(CHECKS)
DEEP_SCANS = dil.zenginlestir(DEEP_SCANS)
CATEGORIES = dil.zenginlestir(CATEGORIES)


def _varsayilan_dil():
    """Ilk acilis dili: sistem dili etkin bir dilse o, degilse 'en' (ortak/dil.py)."""
    return dil.varsayilan_dil()


DEFAULTS = {"lang": _varsayilan_dil(), "theme": "dark"}


def load_settings():
    data = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            stored = json.load(fh)
        if isinstance(stored, dict):
            for key in DEFAULTS:
                if key in stored:
                    data[key] = stored[key]
    except (OSError, ValueError):
        pass
    return data


def save_settings(data):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    except OSError:
        pass


def find_logo():
    for path in LOGO_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


def check_meta(check_id):
    for check in CHECKS:
        if check["id"] == check_id:
            return check
    return None


def pkexec_iptal_mi(code, out):
    """H-07: 126 pkexec'in iptal/yetkisiz cikisidir. 127 yalnizca cikti bossa iptal
    sayilir; sh -c icindeki bir komutun bulunamamasi (cikti dolu) gercek hatadir ve
    kullanici hata ciktisini gormelidir."""
    if code == 126:
        return True
    return code == 127 and not (out or "").strip()


def kod_kutusu(komut):
    """Monospace komutu çerçeveli, seçilebilir bir kutuda gösterir."""
    dis, ic = tema.kart(12, 0, "serit")
    etk = tema.etiket(komut, "mono", sar=True, sec=True, genislik=96)
    ic.pack_start(etk, True, True, 0)
    return dis


class HealthWindow(Gtk.Window):

    def __init__(self, settings):
        super().__init__(title=UI["app_title"]["tr"])
        self.settings = settings
        self.lang = settings["lang"] = dil.gecerli(settings["lang"])
        self.ui_theme = settings["theme"] if settings["theme"] in ("dark", "light") else "dark"
        self.results = []
        self.audited_as_root = False
        self.jobs = set()
        self.job_ui = {}
        self.sweep_id = 0
        self.sweep_step = 0
        self.rescan_pending = False
        self.current_category = "summary"
        self.deep = {}
        self.fixed_ids = set()      # H-05: duzeltilen denetimler (eski root sonucu tasinmaz)
        self.root_stamp = None      # H-05: son root denetiminin saati

        tema.uygula(self.ui_theme, VURGU)
        self.set_default_size(1120, 740)
        self.set_size_request(900, 600)
        self.set_position(Gtk.WindowPosition.CENTER)
        logo = find_logo()
        if logo:
            try:
                self.set_icon_from_file(logo)
            except GLib.Error:
                pass
        self.connect("destroy", self.on_destroy)

        bolumler = [
            ("ozet", [("summary", "kalp")]),
            ("denetimler", [(k, KATEGORI_IKON.get(k, "liste"))
                            for k, _ in CATEGORIES if k != "deep"]),
            ("ayrintili", [("deep", "hedef")]),
        ]
        self.kabuk = tema.Kabuk(logo, bolumler, self.on_category_selected)
        self.add(self.kabuk)

        self.bar = SweepBar(tema.AKTIF["vurgu"])
        self.hap = tema.DurumHapi()
        self.refresh_btn = tema.dugme("", "ana", lambda: self.start_scan(False))
        self.root_btn = tema.dugme("", None, self.on_full_audit)
        self.export_btn = tema.dugme("", None, self.on_export)
        self.kabuk.ust_sag.pack_start(self.bar, False, False, 0)
        self.kabuk.ust_sag.pack_start(self.hap, False, False, 0)
        self.kabuk.ust_sag.pack_start(self.export_btn, False, False, 0)
        self.kabuk.ust_sag.pack_start(self.root_btn, False, False, 0)
        self.kabuk.ust_sag.pack_start(self.refresh_btn, False, False, 0)

        alt = Gtk.Box(spacing=8)
        self.lang_combo = tema.AcilirSecim()
        for kod, ad, taslak in dil.etkin_diller():       # yalniz cevirisi hazir diller
            self.lang_combo.append(kod, dil.secici_adi(kod, ad, taslak))
        self.lang_combo.set_active_id(self.lang)
        self.lang_combo.connect("changed", self.on_lang_changed)
        alt.pack_start(self.lang_combo, True, True, 0)
        self.theme_btn = tema.dugme("", None, self.on_theme_toggled)
        alt.pack_start(self.theme_btn, False, False, 0)
        self.kabuk.yan_alt.pack_start(alt, False, False, 0)

        self.retranslate_static()
        self.show_all()
        self.bar.hide()
        self.kabuk.sec("summary")

    # -- metin / dil / tema -------------------------------------------------
    def retranslate_static(self):
        self.set_title(UI["app_title"][self.lang])
        self.kabuk.marka_ayarla(UI["app_title"][self.lang], UI["header_sub"][self.lang])
        self.kabuk.bolum_metni("ozet", UI["summary"][self.lang])
        self.kabuk.bolum_metni("denetimler",
                               dil.metin({"tr": "Denetimler", "en": "Checks"}, self.lang))
        self.kabuk.bolum_metni("ayrintili",
                               dil.metin({"tr": "Ayrıntılı", "en": "Detailed"}, self.lang))
        self.kabuk.menu_metni("summary", UI["summary"][self.lang])
        for key, label in CATEGORIES:
            self.kabuk.menu_metni(key, label[self.lang])
        self.refresh_btn.set_label(UI["refresh"][self.lang])
        self.root_btn.set_label(UI["full_audit"][self.lang])
        self.export_btn.set_label(UI["export"][self.lang])
        koyu = self.ui_theme == "dark"
        self.theme_btn.set_label("☀" if koyu else "☾")
        self.hap.ayarla(UI["ready"][self.lang], "kapali")
        self.update_tallies()

    def on_lang_changed(self, combo):
        chosen = combo.get_active_id()
        if chosen and chosen != self.lang:
            self.lang = self.settings["lang"] = chosen
            save_settings(self.settings)
            self.retranslate_static()
            self.show_category(self.current_category)

    def on_theme_toggled(self):
        self.ui_theme = "light" if self.ui_theme == "dark" else "dark"
        self.settings["theme"] = self.ui_theme
        save_settings(self.settings)
        tema.uygula(self.ui_theme, VURGU)
        self.retranslate_static()
        self.kabuk.sec(self.current_category)
        self.queue_draw()

    # -- gezinme ------------------------------------------------------------
    def on_category_selected(self, key):
        self.show_category(key)

    def show_category(self, key):
        self.current_category = key
        self.job_ui = {k: v for k, v in self.job_ui.items() if k in self.jobs}
        if key == "summary":
            self.kabuk.baslik_ayarla(UI["summary"][self.lang], UI["summary_sub"][self.lang])
            self.kabuk.icerik(self.build_summary())
            return
        etiket = next((lbl for k, lbl in CATEGORIES if k == key), dil.Metin({"tr": "", "en": ""}))
        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        if key == "deep":
            self.kabuk.baslik_ayarla(etiket[self.lang],
                                     dil.metin({"tr": "Yönetici yetkili, kullanıcı başlatır",
                                                "en": "Administrator-level, user-initiated"}, self.lang))
            kutu, _ = tema.not_kutusu(UI["deep_intro"][self.lang], "bilgi")
            holder.pack_start(kutu, False, False, 0)
            for scan in DEEP_SCANS:
                holder.pack_start(self.build_deep_card(scan), False, False, 0)
        else:
            self.kabuk.baslik_ayarla(etiket[self.lang], "")
            order = {FAIL: 0, WARN: 1, NEEDROOT: 2, OK: 3, INFO: 4}
            rows = sorted((r for r in self.results if r["category"] == key),
                          key=lambda r: order.get(r["status"], 9))
            if not rows:
                holder.pack_start(tema.bos_durum("yenile", UI["scanning"][self.lang]),
                                  True, True, 0)
            for result in rows:
                holder.pack_start(self.build_card(result), False, False, 0)
        self.kabuk.icerik(holder)

    # -- özet ---------------------------------------------------------------
    def build_summary(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        percent, ok, warn, fail = score(self.results)
        renk = "yesil" if percent >= 85 else ("sari" if percent >= 60 else "kirmizi")

        dis, ic = tema.kart(22, 10)
        ust = Gtk.Box(spacing=24)
        ust.set_halign(Gtk.Align.CENTER)
        halka = tema.CizimAlani(
            lambda cr, w, h, v: tema.halka(cr, w, h, v, renk, UI["score"][self.lang]),
            150, 150, percent if self.results else 0)
        ust.pack_start(halka, False, False, 0)
        sayac = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sayac.set_valign(Gtk.Align.CENTER)
        for n, anahtar, r in ((ok, "count_ok", "yesil"), (warn, "count_warn", "sari"),
                              (fail, "count_fail", "kirmizi")):
            satir = Gtk.Box(spacing=10)
            rozet = tema.rozet(str(n), r)
            rozet.set_size_request(40, -1)
            satir.pack_start(rozet, False, False, 0)
            satir.pack_start(tema.etiket(UI[anahtar][self.lang], "kart-alt"), False, False, 0)
            sayac.pack_start(satir, False, False, 0)
        ust.pack_start(sayac, False, False, 0)
        ic.pack_start(ust, False, False, 0)
        box.pack_start(dis, False, False, 0)

        if not is_root() and not self.audited_as_root:
            kutu, _ = tema.not_kutusu(UI["root_hint"][self.lang], "uyari")
            box.pack_start(kutu, False, False, 0)

        problems = [r for r in self.results if r["status"] in (FAIL, WARN)]
        problems.sort(key=lambda r: 0 if r["status"] == FAIL else 1)
        eksik = not_run(self.results)
        if eksik:
            # H-06: calisamayan denetim varken "her sey yolunda" denmez
            kutu, _ = tema.not_kutusu(
                UI["not_run"][self.lang].format(ran=len(self.results) - eksik,
                                                total=len(self.results), n=eksik),
                "uyari")
            box.pack_start(kutu, False, False, 0)
        if self.results and not problems and not eksik:
            box.pack_start(tema.bos_durum("onay", UI["all_clear_baslik"][self.lang],
                                          UI["all_clear"][self.lang]), False, False, 10)
        for result in problems:
            box.pack_start(self.build_card(result), False, False, 0)
        return box

    # -- denetim kartı ------------------------------------------------------
    def build_card(self, result):
        meta = check_meta(result["id"])
        status = result["status"]
        dis, ic = tema.kart()
        top = Gtk.Box(spacing=11)
        rozet = tema.rozet(STATUS_LABEL[status][self.lang], STATUS_RENK[status])
        rozet.set_valign(Gtk.Align.CENTER)
        top.pack_start(rozet, False, False, 0)
        baslik = tema.etiket(meta["title"][self.lang] if meta else result["id"],
                             "kart-baslik", sar=True, genislik=70)
        baslik.set_valign(Gtk.Align.CENTER)
        top.pack_start(baslik, True, True, 0)

        action = meta.get("action") if meta else None
        if action and status in (WARN, FAIL):
            fix_btn = tema.dugme(action["label"][self.lang], "ana", self.on_fix, meta, None)
            bar = self.new_bar()
            top.pack_end(fix_btn, False, False, 0)
            top.pack_end(bar, False, False, 0)
            self.job_attach(("fix", meta["id"]), fix_btn, bar)
        off = meta.get("off") if meta else None
        if off and status == OK:
            off_btn = tema.dugme(off["label"][self.lang], "tehlike", self.on_fix, meta, off)
            off_bar = self.new_bar()
            top.pack_end(off_btn, False, False, 0)
            top.pack_end(off_bar, False, False, 0)
            self.job_attach(("fix", meta["id"]), off_btn, off_bar)
        # Servis anahtarlari (ag kesfi mDNS, mobil modem): sonuctaki duruma gore kapaliysa "ac"
        # (ana dugme), aciksa "kapat" (tehlike dugmesi). Durum alani = KONTROLLER'deki anahtar adi.
        for alan in ANAHTAR_ALANLARI:
            anahtar = (meta.get(alan) or {}).get(result.get(alan)) if meta else None
            if not anahtar:
                continue
            a_btn = tema.dugme(anahtar["label"][self.lang], "tehlike" if result[alan] == "active" else "ana",
                               self.on_fix, meta, anahtar)
            a_bar = self.new_bar()
            top.pack_end(a_btn, False, False, 0)
            top.pack_end(a_bar, False, False, 0)
            self.job_attach(("fix", meta["id"]), a_btn, a_bar)
        ic.pack_start(top, False, False, 0)

        ic.pack_start(tema.etiket(result["detail"][self.lang], None, sar=True, genislik=96),
                      False, False, 0)
        if result.get("stale"):
            ic.pack_start(tema.etiket(UI["stale"][self.lang].format(time=result["stale"]),
                                      "silik", sar=True, genislik=96), False, False, 0)
        if meta and status in (WARN, FAIL, NEEDROOT):
            ic.pack_start(tema.etiket(f"{UI['why'][self.lang]}: {meta['why'][self.lang]}",
                                      "kart-alt", sar=True, genislik=96), False, False, 0)
        if meta and meta.get("fix") and status in (WARN, FAIL):
            ic.pack_start(tema.etiket(UI["suggested"][self.lang], "silik"), False, False, 0)
            ic.pack_start(kod_kutusu(meta["fix"]), False, False, 0)
        return dis

    # -- düzeltme -----------------------------------------------------------
    def on_fix(self, meta, action=None):
        action = action or meta["action"]
        key = ("fix", meta["id"])
        if key in self.jobs:
            return
        if action.get("confirm"):
            metin = UI["confirm_body"][self.lang].format(action=action["label"][self.lang])
            if action.get("warning"):
                metin += "\n\n" + action["warning"][self.lang]
            elif action.get("note"):
                metin += "\n\n" + action["note"][self.lang]
            if not tema.onay_sor(self, meta["title"][self.lang], metin,
                                 UI["uygula"][self.lang], UI["iptal"][self.lang],
                                 tehlike=bool(action.get("warning"))):
                return
        self.job_begin(key)
        self.kabuk.bildir(UI["applying"][self.lang].format(action=action["label"][self.lang]))

        def worker():
            code, out = run(["/usr/bin/pkexec", "/bin/sh", "-c", action["cmd"]], timeout=900)
            GLib.idle_add(self.fix_done, code, out, meta)
        threading.Thread(target=worker, daemon=True).start()

    def fix_done(self, code, out, meta):
        self.job_end(("fix", meta["id"]))
        if code == 0:
            self.kabuk.bildir(UI["fix_ok"][self.lang].format(title=meta["title"][self.lang]),
                              "basari")
            self.fixed_ids.add(meta["id"])      # H-05: eski root sonucu tasinmasin
            self.start_scan(False)
        elif pkexec_iptal_mi(code, out):
            self.kabuk.bildir(UI["fix_cancelled"][self.lang])
        else:
            self.kabuk.bildir(UI["fix_failed"][self.lang].format(
                title=meta["title"][self.lang]), "hata")
            self.show_output(meta["title"][self.lang], out or "")
        return False

    # -- ayrıntılı taramalar ------------------------------------------------
    def build_deep_card(self, scan):
        key = ("deep", scan["id"])
        state = self.deep.get(scan["id"])
        installed = have(scan["binary"])
        dis, ic = tema.kart()
        top = Gtk.Box(spacing=11)
        if key in self.jobs:
            rozet = tema.rozet(UI["deep_badge_run"][self.lang], "vurgu")
        elif state and "status" in state:
            rozet = tema.rozet(STATUS_LABEL[state["status"]][self.lang],
                               STATUS_RENK.get(state["status"], "gri"))
        else:
            rozet = tema.rozet(UI["deep_badge_none"][self.lang], "gri")
        rozet.set_valign(Gtk.Align.CENTER)
        top.pack_start(rozet, False, False, 0)
        baslik = tema.etiket(scan["title"][self.lang], "kart-baslik", sar=True, genislik=70)
        baslik.set_valign(Gtk.Align.CENTER)
        top.pack_start(baslik, True, True, 0)
        if installed:
            scan_btn = tema.dugme(UI["deep_rescan" if state and "status" in state
                                     else "deep_scan"][self.lang], "ana",
                                  self.start_deep, scan, "scan")
            if scan.get("propupd_args"):
                prop_btn = tema.dugme(UI["deep_propupd"][self.lang], None,
                                      self.start_deep, scan, "propupd")
                top.pack_end(prop_btn, False, False, 0)
                self.job_attach(key, prop_btn)
            bar = self.new_bar()
            top.pack_end(scan_btn, False, False, 0)
            top.pack_end(bar, False, False, 0)
            self.job_attach(key, scan_btn, bar)
        ic.pack_start(top, False, False, 0)

        if not installed:
            detay = UI["deep_missing"][self.lang]
        elif key in self.jobs:
            detay = UI["deep_working"][self.lang]
        elif state and "detail" in state:
            detay = state["detail"][self.lang]
        else:
            detay = UI["deep_none"][self.lang]
        ic.pack_start(tema.etiket(detay, None, sar=True, genislik=96), False, False, 0)
        ic.pack_start(tema.etiket(f"{UI['why'][self.lang]}: {scan['why'][self.lang]}",
                                  "kart-alt", sar=True, genislik=96), False, False, 0)
        if scan.get("live_note") and is_live():
            ic.pack_start(tema.etiket(UI["deep_live_note"][self.lang], "silik",
                                      sar=True, genislik=96), False, False, 0)
        for item in (state or {}).get("extra", []):
            ic.pack_start(tema.etiket(item["text"], "mono", sar=True, sec=True, genislik=96),
                          False, False, 0)
            if item.get("explain"):
                ic.pack_start(tema.etiket(item["explain"][self.lang], "kart-alt",
                                          sar=True, genislik=96), False, False, 0)
        return dis

    def start_deep(self, scan, mode):
        key = ("deep", scan["id"])
        if key in self.jobs:
            return
        if mode == "propupd":
            if not tema.onay_sor(self, scan["title"][self.lang],
                                 scan["propupd_warning"][self.lang],
                                 UI["uygula"][self.lang], UI["iptal"][self.lang]):
                return
            args = scan["propupd_args"]
        else:
            args = scan["args"]
        komut = deep_command(scan["binary"], args)
        if komut is None:       # H-03: arac sistem dizinlerinde yok
            self.kabuk.bildir(UI["deep_missing"][self.lang], "hata")
            return
        self.job_begin(key)
        if self.current_category == "deep":
            self.show_category("deep")
        self.kabuk.bildir(UI["deep_running"][self.lang].format(title=scan["title"][self.lang]))

        def worker():
            code, out = run(komut, timeout=scan["timeout"])
            GLib.idle_add(self.deep_done, scan, mode, code, out)
        threading.Thread(target=worker, daemon=True).start()

    def deep_done(self, scan, mode, code, out):
        self.job_end(("deep", scan["id"]))
        title = scan["title"][self.lang]
        if pkexec_iptal_mi(code, out):
            self.kabuk.bildir(UI["fix_cancelled"][self.lang])
        elif mode == "propupd":
            anahtar = "deep_propupd_ok" if code == 0 else "deep_propupd_failed"
            self.kabuk.bildir(UI[anahtar][self.lang].format(title=title),
                              "basari" if code == 0 else "hata")
            if code != 0:
                self.show_output(title, out or "")
        else:
            result = scan["parse"](code, out)
            result["stamp"] = time.strftime("%H:%M")
            self.deep[scan["id"]] = dil.zenginlestir(result)
            self.kabuk.bildir(UI["deep_finished"][self.lang].format(title=title), "basari")
        if self.current_category == "deep":
            self.show_category("deep")
        return False

    # -- eşzamanlı işler ----------------------------------------------------
    def new_bar(self):
        return SweepBar(tema.AKTIF["vurgu"])

    def job_attach(self, key, button, bar=None):
        self.job_ui.setdefault(key, []).append((button, bar))
        running = key in self.jobs
        button.set_sensitive(not running)
        if bar is not None and running:
            bar.show()

    def apply_jobs(self):
        scanning = ("scan",) in self.jobs
        self.refresh_btn.set_sensitive(not scanning)
        self.root_btn.set_sensitive(not scanning)
        if scanning:
            self.bar.show()
            self.hap.ayarla(UI["scanning"][self.lang], "uyari")
        else:
            self.bar.hide()
        for key, items in self.job_ui.items():
            running = key in self.jobs
            for button, bar in items:
                try:
                    button.set_sensitive(not running)
                    if bar is not None:
                        bar.show() if running else bar.hide()
                except Exception:  # noqa: BLE001
                    pass

    def job_begin(self, key):
        self.jobs.add(key)
        self.apply_jobs()
        if not self.sweep_id:
            self.sweep_step = 0
            self.sweep_id = GLib.timeout_add(45, self._sweep)

    def job_end(self, key):
        self.jobs.discard(key)
        self.apply_jobs()
        if not self.jobs and self.sweep_id:
            GLib.source_remove(self.sweep_id)
            self.sweep_id = 0

    def _sweep(self):
        if not self.jobs:
            self.sweep_id = 0
            return False
        self.sweep_step += 1
        self.bar.adim(self.sweep_step)
        for key in self.jobs:
            for _button, bar in self.job_ui.get(key, []):
                if bar is not None:
                    bar.adim(self.sweep_step)
        return True

    def flush_rescan(self):
        if self.rescan_pending:
            self.rescan_pending = False
            self.start_scan(False)

    def show_output(self, title, text):
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dialog.add_button(UI["kapat"][self.lang], Gtk.ResponseType.CLOSE)
        dialog.set_default_size(700, 400)
        tema.sinif(dialog.get_content_area(), "arka")
        view = Gtk.TextView(editable=False, monospace=True)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_left_margin(10)
        view.set_right_margin(10)
        view.get_buffer().set_text(text[-8000:] if text else "")
        scroller = Gtk.ScrolledWindow()
        scroller.add(view)
        for k in ("top", "bottom", "start", "end"):
            getattr(scroller, f"set_margin_{k}")(10)
        dialog.get_content_area().pack_start(scroller, True, True, 0)
        dialog.show_all()
        dialog.run()
        dialog.destroy()

    # -- tarama -------------------------------------------------------------
    def start_scan(self, as_root):
        if ("scan",) in self.jobs:
            if not as_root:
                self.rescan_pending = True
            return
        self.job_begin(("scan",))
        self.hap.ayarla(UI["scanning"][self.lang], "uyari")

        def worker():
            if as_root:
                script = os.path.abspath(__file__)
                code, out = run(["/usr/bin/pkexec", "/usr/bin/python3", script, "--audit-json"],
                                timeout=180)
                GLib.idle_add(self.scan_done, audit_json_coz(code, out), True, code)
            else:
                GLib.idle_add(self.scan_done, run_all_checks(), False, 0)
        threading.Thread(target=worker, daemon=True).start()

    def scan_done(self, data, was_root, code=0):
        self.job_end(("scan",))
        if data is None:
            self.hap.ayarla(UI["ready"][self.lang], "kapali")
            if code in (126, 127):      # H-01: iptal/yetki ile gercek cokme ayri iletilir
                self.kabuk.bildir(UI["audit_failed"][self.lang], "hata")
            else:
                self.kabuk.bildir(UI["audit_error"][self.lang].format(code=code), "hata")
            self.flush_rescan()
            return False
        if was_root:
            self.results = data
            self.audited_as_root = True
            self.root_stamp = time.strftime("%H:%M")
            self.fixed_ids.clear()
        else:
            self.results = self.merge_results(data)
        stamp = time.strftime("%H:%M")
        suffix = f" · {UI['as_root'][self.lang]}" if self.audited_as_root else ""
        self.hap.ayarla(f"{UI['ready'][self.lang]} · {stamp}{suffix}", "acik")
        self.update_tallies()
        self.show_category(self.current_category)
        self.flush_rescan()
        return False

    def merge_results(self, fresh):
        if not self.audited_as_root or not self.results:
            return fresh
        previous = {r["id"]: r for r in self.results}
        merged = []
        for result in fresh:
            old = previous.get(result["id"])
            if result["status"] == NEEDROOT and old and old["status"] != NEEDROOT:
                if result["id"] in self.fixed_ids:
                    merged.append(result)       # duzeltildi: eski sonuc artik gecersiz
                else:
                    # H-05: eski root sonucu tasinir ama yasi gosterilir
                    kopya = dict(old)
                    kopya.setdefault("stale", self.root_stamp or "?")
                    merged.append(kopya)
            else:
                merged.append(result)
        return merged

    def update_tallies(self):
        percent, _, _, fail = score(self.results)
        self.kabuk.rozet("summary", (f"{percent}%" if self.results else None), sakin=True)
        for key, _label in CATEGORIES:
            if key == "deep":
                continue
            rows = [r for r in self.results if r["category"] == key]
            bad = sum(1 for r in rows if r["status"] in (WARN, FAIL))
            self.kabuk.rozet(key, (bad or None), sakin=False)

    # -- rapor --------------------------------------------------------------
    def build_report(self):
        percent, ok, warn, fail = score(self.results)
        lines = [
            "CarotOS " + UI["app_title"][self.lang],
            "=" * 58,
            time.strftime("%Y-%m-%d %H:%M:%S"),
            f"{UI['score'][self.lang]}: {percent}%   "
            f"({ok} {UI['count_ok'][self.lang]}, "
            f"{warn} {UI['count_warn'][self.lang]}, "
            f"{fail} {UI['count_fail'][self.lang]})",
        ]
        eksik = not_run(self.results)
        if eksik:
            lines.append(UI["not_run"][self.lang].format(
                ran=len(self.results) - eksik, total=len(self.results), n=eksik))
        lines.append("")
        for cat_key, cat_label in CATEGORIES:
            rows = [r for r in self.results if r["category"] == cat_key]
            if not rows:
                continue
            lines.append(f"[{cat_label[self.lang]}]")
            for result in rows:
                meta = check_meta(result["id"])
                title = meta["title"][self.lang] if meta else result["id"]
                tag = STATUS_LABEL[result["status"]][self.lang]
                lines.append(f"  {tag:<14} {title}")
                lines.append(f"                 {result['detail'][self.lang]}")
            lines.append("")
        for scan in DEEP_SCANS:
            state = self.deep.get(scan["id"])
            if not state or "status" not in state:
                continue
            lines.append(f"[{scan['title'][self.lang]}]")
            tag = STATUS_LABEL[state["status"]][self.lang]
            lines.append(f"  {tag:<14} {state['detail'][self.lang]}")
            for item in state.get("extra", [])[:20]:
                lines.append(f"                 {item['text']}")
            lines.append("")
        return "\n".join(lines)

    def on_export(self):
        path = os.path.join(GLib.get_home_dir(),
                            time.strftime("carotos-health-%Y%m%d-%H%M.txt"))
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.build_report())
            self.kabuk.bildir(UI["saved"][self.lang].format(path=path), "basari")
        except OSError:
            self.kabuk.bildir(UI["save_failed"][self.lang], "hata")

    def on_full_audit(self):
        self.start_scan(True)

    def on_destroy(self, _widget):
        if self.sweep_id:
            GLib.source_remove(self.sweep_id)
            self.sweep_id = 0
        Gtk.main_quit()


def main():
    settings = load_settings()
    window = HealthWindow(settings)
    window.start_scan(False)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
