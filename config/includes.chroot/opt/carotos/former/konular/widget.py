# -*- coding: utf-8 -*-
"""Masaustu widget'lari: ekleme, tasima, menu ve onayli ag taramasi."""
from former_sahneler import PH, PW
from former_zaman import T, balon, git, tikla

KOMUT = ["python3", "/opt/carotos/magaza/carotos-magaza.py", "--widget"]


def _sahne():
    o = [{"id": "masa", "tur": "kart", "x": 8, "y": 34, "w": PW - 16, "h": PH - 42},
         # sistem karti (bastan masaustunde)
         {"id": "w_sistem", "tur": "kart", "x": 24, "y": 50, "w": 216, "h": 124, "baslik": T("SİSTEM", "SYSTEM")},
         {"id": "s_cpu", "tur": "metin", "x": 36, "y": 78, "w": 120, "h": 14, "boyut": 9, "renk": "soluk",
          "metin": T("İşlemci  %23", "CPU  23%")},
         {"id": "s_bar", "tur": "ilerleme", "x": 36, "y": 98, "w": 190, "h": 7, "ilerleme": 0.23},
         {"id": "s_ram", "tur": "metin", "x": 36, "y": 116, "w": 190, "h": 14, "boyut": 9, "renk": "soluk",
          "metin": T("Bellek  1,0 / 4,0 GB", "Memory  1.0 / 4.0 GB")},
         {"id": "s_bar2", "tur": "ilerleme", "x": 36, "y": 136, "w": 190, "h": 7, "ilerleme": 0.25},
         {"id": "menu_btn", "tur": "dugme", "x": 204, "y": 54, "w": 30, "h": 18, "metin": "⋯"},
         # saat
         {"id": "w_saat", "tur": "kart", "x": 520, "y": 50, "w": 216, "h": 70},
         {"id": "saat_m", "tur": "metin", "x": 520, "y": 62, "w": 216, "h": 30, "boyut": 24, "kalin": True,
          "hiza": "orta", "metin": "20:21", "sar": True},
         {"id": "saat_t", "tur": "metin", "x": 520, "y": 96, "w": 216, "h": 14, "boyut": 8.4, "renk": "soluk",
          "hiza": "orta", "metin": T("Masaüstünde saat", "Clock on the desktop"), "sar": True},
         # ag cihazlari
         {"id": "w_ag", "tur": "kart", "x": 520, "y": 130, "w": 216, "h": 150, "baslik": T("AĞDAKİ CİHAZLAR", "DEVICES ON NETWORK")},
         {"id": "ag_bos", "tur": "metin", "x": 532, "y": 170, "w": 192, "h": 30, "boyut": 8.4, "renk": "silik",
          "bayrak": "!tarandi", "sar": True, "metin": T("Henüz cihaz görülmedi", "No devices seen yet")},
         {"id": "ag_1", "tur": "satir", "x": 528, "y": 158, "w": 200, "h": 22, "bayrak": "tarandi",
          "renk": "sari", "metin": "192.168.1.1  ·  " + "gateway"},
         {"id": "ag_2", "tur": "satir", "x": 528, "y": 184, "w": 200, "h": 22, "bayrak": "tarandi",
          "renk": "yesil", "metin": "192.168.1.24"},
         {"id": "tara", "tur": "dugme", "x": 640, "y": 244, "w": 86, "h": 24, "metin": T("Ağı tara", "Scan")},
         # Magaza'dan ekleme
         {"id": "magaza", "tur": "dugme", "x": 24, "y": 372, "w": 190, "h": 28, "birincil": True,
          "metin": T("Mağaza › Widget'lar", "Store › Widgets")},
         {"id": "w_taslak", "tur": "kart", "x": 262, "y": 208, "w": 216, "h": 110, "bayrak": "taslak",
          "baslik": T("BELLEK  ·  taslak", "MEMORY  ·  draft")},
         {"id": "taslak_alt", "tur": "metin", "x": 274, "y": 250, "w": 192, "h": 30, "bayrak": "taslak", "boyut": 8.4,
          "renk": "soluk", "sar": True, "metin": T("Sürükle, hücreye otursun", "Drag, it snaps to the grid")},
         {"id": "taslak_onay", "tur": "dugme", "x": 442, "y": 214, "w": 28, "h": 20, "bayrak": "taslak",
          "birincil": True, "metin": "✓"},
         {"id": "w_bellek", "tur": "kart", "x": 254, "y": 50, "w": 216, "h": 124, "bayrak": "eklendi",
          "baslik": T("BELLEK", "MEMORY")},
         {"id": "b_oran", "tur": "metin", "x": 266, "y": 88, "w": 192, "h": 30, "bayrak": "eklendi", "boyut": 20,
          "kalin": True, "metin": T("%25", "25%")},
         {"id": "b_bar", "tur": "ilerleme", "x": 266, "y": 130, "w": 190, "h": 7, "bayrak": "eklendi",
          "ilerleme": 0.25},
         # menu
         {"id": "m_kart", "tur": "diyalog", "x": 206, "y": 76, "w": 170, "h": 132, "bayrak": "menu",
          "baslik": T("Sistem Monitörü", "System Monitor")},
         {"id": "m_tasi", "tur": "satir", "x": 214, "y": 108, "w": 154, "h": 20, "bayrak": "menu",
          "metin": T("Taşı ve boyutlandır", "Move and resize")},
         {"id": "m_ozellestir", "tur": "satir", "x": 214, "y": 130, "w": 154, "h": 20, "bayrak": "menu",
          "metin": T("Özelleştir", "Customize")},
         {"id": "m_kilit", "tur": "satir", "x": 214, "y": 152, "w": 154, "h": 20, "bayrak": "menu",
          "metin": T("Yerinde kilitle", "Lock in place")},
         {"id": "m_kaldir", "tur": "satir", "x": 214, "y": 176, "w": 154, "h": 20, "bayrak": "menu",
          "metin": T("Widget'ı kaldır", "Remove widget")},
         # onay penceresi
         {"id": "perde", "tur": "perde", "x": 8, "y": 34, "w": PW - 16, "h": PH - 42, "bayrak": "onay"},
         {"id": "onay_d", "tur": "diyalog", "x": 190, "y": 140, "w": 380, "h": 132, "bayrak": "onay",
          "baslik": T("Bu ağ sana mı ait?", "Is this your network?")},
         {"id": "onay_m", "tur": "metin", "x": 206, "y": 174, "w": 348, "h": 44, "bayrak": "onay", "boyut": 8.6,
          "renk": "soluk", "sar": True,
          "metin": T("192.168.1.0/24 — yalnızca kendi ağını ya da iznin olan ağı tara.",
                     "192.168.1.0/24 — only scan your own network or one you are allowed to scan.")},
         {"id": "onay_vazgec", "tur": "dugme", "x": 330, "y": 232, "w": 90, "h": 26, "bayrak": "onay",
          "metin": T("Vazgeç", "Cancel")},
         {"id": "onay_evet", "tur": "dugme", "x": 430, "y": 232, "w": 126, "h": 26, "bayrak": "onay",
          "birincil": True, "metin": T("Evet, tara", "Yes, scan")},
         ]
    return {"genislik": PW, "yukseklik": PH, "vurgu": "carotene", "sayfa": "masa",
            "baslik": T("Masaüstü Widget'ları", "Desktop Widgets"), "ogeler": o}


def konu():
    adimlar = [
        balon("w_sistem", T("Widget nedir", "What a widget is"),
              T("Masaüstünde duran, kendiliğinden güncellenen küçük bir bilgi kartı: işlemci, bellek, ağ, "
                "güvenlik durumu, saat ve daha fazlası. Programların altında kalır, işine engel olmaz.",
                "A small card on the desktop that updates itself: CPU, memory, network, security status, a "
                "clock and more. It stays beneath your windows and never gets in the way."), "alt"),
        git("magaza"),
        balon("magaza", T("Mağazadan ekle", "Add from the Store"),
              T("Mağaza'nın “Widget'lar” sayfasında her kartın önizlemesi var; “Masaüstüne ekle”ye basman "
                "yeterli.", "The Store's “Widgets” page previews every card; just press “Add to desktop”."), "ust"),
        tikla("magaza", bayrak={"taslak": True}),
        balon("w_taslak", T("Önce yerini seç", "Choose its place first"),
              T("Yeni kart yarı saydam bir taslak olarak gelir. Sürükle, köşesinden boyutlandır. Kartlar "
                "görünmez bir ızgaraya oturur ve üst üste binmez; çakışırsa çerçeve kırmızı olur.",
                "A new card arrives as a translucent draft. Drag it, resize it from the corner. Cards snap "
                "to an invisible grid and never overlap; if they would, the frame turns red."), "ust"),
        git("taslak_onay"),
        tikla("taslak_onay", bayrak={"taslak": False, "eklendi": True}),
        balon("w_bellek", T("Artık masaüstünde", "Now on the desktop"),
              T("Onayladığın kart yerinde kilitli kalır ve programların altına iner.",
                "A confirmed card stays locked in place and drops beneath your windows."), "alt"),
        git("menu_btn"),
        tikla("menu_btn", bayrak={"menu": True}),
        balon("m_ozellestir", T("⋯ menüsü", "The ⋯ menu"),
              T("Kartın üzerine gelince sağ üstte ⋯ çıkar. Taşı, boyutlandır, renk ve yenileme süresini "
                "değiştir ya da kaldır.", "Hover a card and ⋯ appears at the top right. Move, resize, change "
                "its colour and refresh rate, or remove it."), "sag"),
        tikla("menu_btn", bayrak={"menu": False}),
        git("tara"),
        tikla("tara", bayrak={"onay": True}),
        balon("onay_m", T("Tarama izin ister", "Scanning needs consent"),
              T("Ağdaki cihazları aramak bir taramadır. CarotOS önce ağın sana ait olup olmadığını sorar, "
                "kararını günlüğe yazar ve yalnız kendi /24 ağını tarar.",
                "Looking for devices is a scan. CarotOS first asks whether the network is yours, logs your "
                "answer and only scans your own /24 network."), "alt"),
        git("onay_evet"),
        tikla("onay_evet", bayrak={"onay": False, "tarandi": True}),
        balon("w_ag", T("Sonuçlar kartta", "Results on the card"),
              T("Onayladığın ağ hatırlanır; bir daha sorulmaz.",
                "A network you approved is remembered and not asked about again."), "sol"),
    ]
    bolumler = [
        (T("Widget nedir", "What widgets are"), [
            ("p", T("Widget'lar masaüstündeki küçük canlı kartlardır. Yirmi tür vardır: sistem, bellek, "
                    "işlemler, sıcaklık, disk, ekran kartı, pil, ağ trafiği, ağ kimliği, gecikme, Wi-Fi, "
                    "ağdaki cihazlar, güvenlik durumu, açık portlar, USB, Bluetooth, saat, takvim, sistem "
                    "bilgisi ve günün terimi.",
                    "Widgets are small live cards on the desktop. There are twenty kinds: system, memory, "
                    "processes, temperatures, disk, graphics, battery, network traffic, network identity, "
                    "latency, Wi-Fi, network devices, security status, open ports, USB, Bluetooth, clock, "
                    "calendar, system info and term of the day.")),
        ]),
        (T("Nasıl kullanılır", "How to use them"), [
            ("liste", [
                T("Mağaza › Widget'lar sayfasından ekle.", "Add them from Store › Widgets."),
                T("Taslağı yerine sürükle ve ✓ ile onayla.", "Drag the draft into place and confirm with ✓."),
                T("Kartın ⋯ menüsünden taşı, boyutlandır, özelleştir ya da kaldır.",
                  "Use a card's ⋯ menu to move, resize, customize or remove it."),
                T("Güvenlik Durumu kartı bir şeyin kapalı olduğunu söylüyorsa Sistem Sağlığı'na bak.",
                  "If the Security Status card says something is off, open System Health."),
            ]),
        ]),
        (T("Bellek ve gizlilik", "Memory and privacy"), [
            ("p", T("Bütün kartlar tek bir süreçte çalışır ve hiç kart yoksa o süreç hiç başlamaz. Tamamen "
                    "örtülen bir kart veri okumaz.",
                    "All cards run in a single process, and with no cards it never starts. A card that is "
                    "completely covered stops reading data.")),
            ("p", T("Hiçbir kart kendiliğinden internete çıkmaz. Gecikme kartı varsayılan olarak yalnız ağ "
                    "geçidine bakar; internet hedefi senin seçimin.",
                    "No card reaches the internet on its own. The latency card only checks your gateway by "
                    "default; an internet target is your choice.")),
        ]),
    ]
    return {
        "id": "widget", "grup": "uygulamalar", "ikon": "pano", "ad": T("Widget'lar", "Widgets"),
        "alt": T("Masaüstünde canlı bilgi", "Live information on the desktop"),
        "ozet": T("Masaüstüne eklenen canlı bilgi kartları.", "Live information cards on your desktop."),
        "vurgu": "carotene", "sahne": _sahne(), "adimlar": adimlar, "bolumler": bolumler,
        "uygulama": {"ad": T("Widget'lar", "Widgets"), "komut": KOMUT}, "root": False,
    }
