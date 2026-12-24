# CarotOS Sürüm Geçmişi (Changelog)

CarotOS ISO sürümlerinin kaydı.
Her satır, bir `lb build` çıktısıyla üretilmiş ve sanal makinede kurularak
doğrulanmış bir alt sürümü temsil eder.

Not: Toplam 9 alt sürüm üretilmiştir. Bir ara sürüm (7) ayrıca UEFI/EFI
modunda yeniden kurulmuş, ancak bu yeni bir derleme olmadığından ayrı sürüm
sayılmamıştır.

---

## Sürüm 17 — 1.4 "Eggshell"
**Durum:** Derlendi (`carotos-1.4-amd64.iso`), donanımda denendi; yayın hazırlığında.
- **Poligon:** CTF yarışması (öğretmen paneli, canlı skor, CSV, öğrenciye özel
  bayraklar, dinamik puan) ve savunmacı görünümü (sahte servis olay günlüğü,
  bulgu analizi, ufw/fail2ban durumu).
- **Komut Açıklayıcı** (terminalde Alt+E, Güvenlik Paneli'nde "Açıkla") ve
  **etik koruma** (onaylı ağlar hatırlanır, Ayarlar'dan sıfırlanır).
- **Karşılama:** 29 sayfa; Ağ ve gizlilik, Güvenlik duvarı, Disk şifreleme,
  Terminal, Komut Açıklayıcı, Etik, Windows ile birlikte ve İndirdiğini doğrula;
  konular seçilebilir. Görseller 1.4 uygulamalarının gerçek ekran görüntüleridir.
- **ISO doğrulama:** SHA256SUMS ve ayrık imza (`tools/iso/imzala-iso.sh`).
- **Carot Sleek:** isteğe bağlı modern masaüstü teması ve CarotOS Yan Paneli.
- **Sistem Sağlığı:** ağ keşfi (mDNS) aç-kapat; beklenen masaüstü dinleyicileri
  puanı düşürmez; 24 denetim. Mağaza 220 uygulama, GSD 197 terim.
- **Pil göstergesi:** dizüstünde sağ üstte (sistem tepsisi), masaüstünde çıkmaz
  (`xfce4-power-manager`).
- **Çeviri:** dokuz dilde arayüz (de, fr, es, pt, ru, ja, zh; 24 Kasım güncellemesiyle
  ar ve hi, beta), %100 kapsam. Menü adları ve Calamares slaytları da on bir dilde.
- **24 Kasım 2026 güncellemesi:** Paket Kurucu (.deb; Mağaza "Dosyadan kur");
  Karşılama'da tema anında uygulanır, dil erken kapatınca da kaydedilir ve oturumu
  kapatmak önerilir; açık temada panel okunur; Carot Sleek alt kenar bulanıklığı
  giderildi; canlı oturumda ekran kilidi parola sormaz.
- **25 Kasım 2026 güncellemesi:** tema bütün masaüstüne uygulanır (paneller, panel
  menüleri, pencere çerçevesi); panel rengi Xfce ayarlarından değişir ve kalır;
  panel sağ tık menüsü okunur; panel adları ve masaüstü sağ tık menüsü seçilen dilde;
  Mağaza ve Paket Kurucu'da "Aç"; CarotOS Sleek Theme ayarları, eski donanımda hafif
  kip ve yan panelde tekerlek; pil simgesi yalnız pilli bilgisayarda; giriş ekranı
  arka planı yazısız. Boşta bellek yaklaşık 550 MB (apt 1.4.4).
- **24 Aralık 2026 güncellemesi (apt 1.4.5):** Poligon'un hydra, john ve ufw görevleri ipucu izlenerek çözülebilir.
  Parola listesi artık sistemde (`/usr/share/wordlists/rockyou-mini.txt`); hydra ipucu servisin protokolünü (FTP) yazar
  ve zorluk 1–3 haneye indi; `john` normal kullanıcıyla çalışır, hash dosyasının yolu senaryoda görünür ve "zor"
  parolalar john'un 15 karakter sınırını aşmaz; ufw ipucu güvenlik duvarını açtırır, denetim kapalı duvarı söyler. İpuçlarının kullandığı `curl`, `nc` ve `xxd` dağıtıma eklendi (web, afiş okuma, tuzak ve trafik görevleri).
- **24 Aralık 2026 güncellemesi (apt 1.4.5): Masaüstü widget'ları** (CarotOS AUL'dan ana dağıtıma, yeniden yazıldı):
  20 tür (sistem, ağ, güvenlik, günlük); Mağaza'da önizlemeli "Widget'lar" sayfası; XFCE'de programların altında duran
  kartlar; Carot Sleek açıkken gerçek saydamlık, kapalıyken duvar kâğıdıyla piksel uyumu; tek süreç (12 kartta ~45 MB),
  widget yoksa hiç süreç yok; ağ taraması etik onaylı; Karşılama sayfası (32 sayfa), Former konusu, 11 dil.
  Mağaza'nın Güncelle düğmesi yeni paket kurmadığı için, paket yoksa Widget'lar sayfasında "Kur" düğmesi çıkar.
- **24 Aralık 2026 güncellemesi (apt 1.4.5): güncelleme ve kurtarma** — Mağaza'nın Güncelle düğmesi yeni paket
  isteyen güncellemeleri de kurar (çekirdek güvenlik güncellemeleri artık tutulmaz). 1.4 ISO'suna derleme sırasında
  alınmış bir kurtarma noktası girmişti; geri yüklemek kullanıcı hesabını siliyordu. Kurtarma artık böyle bir noktayı
  geri yüklemez, derlemede nokta alınmaz. Yeni imajda uygulamalar paket olarak kurulu gelir ve apt ile güncellenir.
- **Sıradaki güncelleme:** Poligon tshark ipucu cevabı okunur gösterir (`| xxd -r -p`); eskiden ekrana yalnız onaltılık kod
  geliyordu.
- **Açılış:** Plymouth teması, GRUB 5/30 sn + os-prober, sessiz açılış,
  `i915.fastboot=1`.
- **Güvenlik denetimi:** 12 uygulama ve sistem betikleri tek tek gözden
  geçirildi (`docs/DENETIM.md`); Poligon, Mağaza, CarotPot, Güvenlik Paneli,
  Carotene, USB, Filenor, Sistem Sağlığı ve hook düzeltmeleri.
- **Düzeltmeler:** fastfetch uzun donanım adında satır sarması; Former sol menü
  kaydırma; Sistem Sağlığı "Dinlenen portlar" yanlış uyarısı.
- **Ayrıca eklendi:** şifresiz swap denetimi ve kapatma eylemi (Sistem Sağlığı),
  Karşılama'da `ufw` açma/kapatma anahtarı, ağ gizliliği varsayılanları (DHCP'de
  makine adı yok, IPv6 geçici adres, sysctl) ve zram takas, sistem dili hazırlığı
  (dil paketi ve yerel ayar Bitir adımında kurulur, yabancı diller "beta"),
  `/usr/lib/os-release` CarotOS, hafif `gtk.css` cilası, JetBrains Mono'lu CarotOS
  terminali.
- **Değişti/kaldırıldı:** sahte MAC artık varsayılan değil; `noresume` kaldırıldı;
  Karşılama Bitir'den sonra kendiliğinden açılmaz; Filenor'da
  `--break-system-packages` kaldırıldı ve PyPI kurulumu onay ister; Poligon'da
  şifresiz `/durum` kaldırıldı; Carot Sleek'te Bibata imleci ve markalı tarayıcı
  simgesi bırakıldı; Windows sayfasından saat kayması notu çıktı; hook'lar
  başarısızlıkta derlemeyi durdurur; `xfwm4` ve dil katmanı değişiklikleriyle
  boşta bellek düştü.
- **Düzeltildi (ek):** panel saatine sistem saat dilimi yazılır; CarotPot bağlantı
  ve yeniden başlatma sınırları; Mağaza yetkili işlemleri yalnız sistem
  dizinlerinden; Carotene/USB dosya kimliği ve "temiz" sonucu denetimi.

## Sürüm 16 — 1.3.2 (ara sürüm)
**Durum:** Derlendi ve sınanıyor. Ana sürüm 1.3 olarak kalır
(`carotos-1.3-amd64.iso`, 2.597.928.960 bayt).
- **Mağaza:** Sepet eklendi; birden fazla uygulama tek `apt-get` çağrısıyla,
  tek parola istemiyle kurulur. `apt` artık `LC_ALL=C` ile çalışır: Türkçe
  yerelde `rkhunter` gibi paketlerin kurulum betikleri düşüyordu.
- **Japonca:** `fonts-noto-cjk` ve `ja_JP.UTF-8` eklendi; karakterler kutu
  olarak görünmez.
- **Kurulum:** Bilgisayar adı sorulur (öneri `carotos`). `/etc/default/grub`
  artık ISO'ya konmaz (grub paketi kurulurken "yerel değişiklik" sorusu
  çıkıyordu); ayarlar `/etc/default/grub.d/carotos.cfg` içindedir. Menü
  girişleri `CarotOS GNU/Linux` olarak görünür. Açılış mesajları azaltıldı
  (`systemd.show_status=auto`: hata olursa görünür).
- **wireshark:** `wireshark-common` `install-setuid` ile kurulur ve
  `libcap2-bin` eklendi; grup ve `dumpcap` yetkileri hazır gelir.
- **ISO:** Etiket, yayıncı ve `.disk/info` Debian yerine CarotOS gösterir;
  yinelenen splash hook'u silindi. Canlı oturum saat dilimi `Europe/Istanbul`.
- **Karşılama:** Uygulama görselleri gerçek ekran görüntüleriyle değişti;
  Dosya sistemi ve Ev dizini görselleri iki dilli yeniden çizildi.
- **Poligon:** Adında boşluk ya da Türkçe karakter olan öğrencilerin durum ve
  sohbet sorgusu çöküyordu (URL kodlaması). Öğretmen sunucusu: `/mesaj` ve
  `/sohbet` oda şifresi ister, gönderen sunucuda sabitlenir; istek gövdesi,
  alan ve yanlış şifre denemesi sınırlandı.
- **Güvenlik Paneli:** Yönetici yetkisiyle çalıştırırken `-` ile başlayan
  kullanıcı değerleri reddedilir (`tcpdump -z` gibi).
- **CarotPot:** Engel listesi `/var/lib/carotos/carotpot` altına (root'a ait)
  taşındı; `json_yaz` `O_EXCL|O_NOFOLLOW` kullanır; `carotpot-engel-temizle`
  birimine kısıtlamalar eklendi.
- **Hook'lar:** firstboot, hostname, splash ve disk bilgisi adımları sessizce
  geçmez, hata olursa derlemeyi durdurur.

## Sürüm 15 — 1.3.1 (ara sürüm)
**Durum:** Yayınlandı (29 Ekim 2026 yeniden derlemesi). Ana sürüm 1.3 olarak
kalır (`carotos-1.3-amd64.iso`).
- **Karşılama:** Carotene, CarotPot ve Filenor sayfa başlıklarından "CarotOS"
  öneki kaldırıldı; Poligon sayfasının görseli gerçek arayüzle yenilendi.
- **Carotene:** ClamAV kurulu değilse "Mağaza'da ClamAV'ı kur" düğmesi
  gösterilir.
- **Mağaza:** `--paket <ad>` parametresiyle doğrudan bir uygulamanın
  ayrıntı sayfasını açar.
- **Bilgisayar adı:** Canlı oturumda ve kurulu sistemde bilgisayar adı
  `debian` yerine `carotos` olur (`user@carotos`).
- Sistemde görünen sürüm 1.3 olarak kalır; 1.3.1 yalnızca depo ve ISO dosya
  adında kullanılır.

## Sürüm 14 — 1.3 "Eggshell": Carotene, CarotPot, Filenor, Former ve GSD
**Durum:** Yayınlandı (`carotos-1.3-amd64.iso`, 2,53 GB, carotos.org).
- **Carotene** eklendi: ClamAV ile hızlı, ana klasör ve özel tarama; karantina
  ve geri alma, SHA-256 izin listesi, virüs tanımı güncelleme, tarama geçmişi,
  Thunar'da "Carotene ile tara" eylemi. Arka planda hizmet çalıştırmaz,
  `freshclam` hizmeti kapalıdır; ISO güncel tanımlarla gelir.
- **CarotPot** eklendi: yerel ağ için sahte SSH, Telnet, web paneli, FTP, VNC,
  RDP, MySQL ve Redis tuzakları; saatlik etkinlik panosu, saldırgan profili,
  kanarya dosyaları ve onaylı engelleme. Yalnızca özel ağ adreslerinden gelen
  bağlantılar kaydedilir, sistem açılışında kendiliğinden başlamaz.
- **Filenor** eklendi: görsel, ses, video, belge, tablo, sunum ve yazı tipi
  dönüştürme; PDF birleştirme, bölme, döndürme, küçültme, kilitleme ve OCR.
  Var olan dosyanın üzerine yazmaz.
- **CarotOS Former** eklendi: güvenlik araçlarını, CarotPot ve Carotene'i
  canlandırmalarla adım adım anlatan iki dilli rehber.
- **CarotOS GSD** eklendi: Linux, ağ, siber güvenlik, kriptografi, algoritma ve
  genel bilgisayar bilimi alanlarında 161 terimlik, aranabilir ve iki dilli
  sözlük.
- **Sistem Sağlığı:** Koruma katmanları kategorisi (AppArmor ve profilleri,
  virüs tanımlarının güncelliği), AppArmor ve `ufw` aç/kapat anahtarı,
  `debsums` ve `rkhunter` ile ayrıntılı taramalar, eşzamanlı işler. Denetim
  sayısı 20'den 23'e, kategori sayısı altıdan yediye çıktı. Türkçe yerelde
  `rkhunter` yapılandırma hatası düzeltildi (`USE_SYSLOG=none`, kurulum
  `LC_ALL=C` altında).
- **USB Denetimi:** yalnızca kullanıcı başlattığında çalışan ayrıntılı ClamAV
  taraması (aygıtın tamamı ya da bir klasörü); bulunan dosyalara dokunulmaz,
  yalnızca raporlanır. Hızlı denetim bulguları iki dilli oldu, gizlilik notu
  güncellendi.
- **Karşılama Sihirbazı** 21 sayfaya çıktı; yeni uygulamalar için sayfalar
  eklendi.
- **CarotOS Mağaza:** katalog 51 uygulamadan 153 uygulamaya, yedi kategoriden
  on kategoriye çıktı.
- **Sürüm kaynağı:** `surum.json` ve eşitleme betiği ile sürüm bilgisi tek
  yerden yönetiliyor.

## Sürüm 13 — 1.2.2 "Eggshell": ses denetimi, uygulama dili ve Poligon ölçekleme
**Durum:** Yayınlandı (ISO adı 1.2 olarak kaldı; `carotos-1.2-amd64.iso`
dosyası güncellendi, carotos.org ve GitHub Release metni yeni sha256 ile
düzeltildi).
- **Üst panel:** ses denetimi eklendi (`xfce4-pulseaudio-plugin`, sistem
  tepsisinin yanında). Simgeye tıklanınca ses çubuğu açılır, fare tekerleği
  sesi değiştirir.
- **Uygulama dili:** Güvenlik Paneli, Sistem Sağlığı, USB Denetimi ve
  Karşılama Sihirbazı ilk açılışta her zaman Türkçe başlıyordu. Artık sistem
  dili Türkçe değilse İngilizce açılıyor; kayıtlı bir tercih varsa o geçerli.
- **Karşılama Sihirbazı → Güvenlik Paneli dil aktarımı:** sihirbaz seçilen dili
  panele `lang` anahtarıyla yazıyordu, panel ise `language` okuyor; seçim
  panele hiç ulaşmıyordu. Düzeltildi.
- **Karşılama Sihirbazı menü simgesi:** Uygulamalar > Sistem'de yer tutucu
  simge görünüyordu; CarotOS logosu eklendi
  (`/usr/share/pixmaps/carotos-welcome.png`).
- **CarotOS Poligon, küçük ekran:** pencerenin alt kısmı ekran dışında
  kalıyordu. Pencere, yazı ve liste yükseklikleri artık ekrana orantılı
  küçülüyor (en fazla mevcut boyut, en az 0,85 kat); kalan fark dikey
  kaydırmayla karşılanıyor, yatay kırpılma oluşmuyor.
- **CarotOS Poligon Öğretmen, dil:** Sınıf sekmesindeki görev adları, savunma
  ayırıcısı, "sudo gerekir" notu ve Soru Oluştur araç listesi TR/EN
  düğmesiyle artık dil değiştiriyor (eskiden hep Türkçe kalıyordu).
- **Oturum açılış perdesi:** masaüstünün hazır olduğu artık süreçlerin
  başlamasından değil, masaüstü ve panel pencerelerinin gerçekten görünür
  olmasından anlaşılıyor; duvar kâğıdı için ek bekleme masaüstünün geliş
  süresiyle orantılı. LightDM giriş resmi, kök pencere anında beyaza
  boyanarak gizleniyor; perde masaüstünün üzerinden eriyerek kapanıyor.

## Sürüm 12 — 1.2.1 "Eggshell": bellek, açılış ve Poligon güncellemesi
**Durum:** Yayınlandı (ISO adı 1.2 olarak kaldı; `carotos-1.2-amd64.iso`
dosyası güncellendi, carotos.org ve GitHub Release metni yeni sha256 ile
düzeltildi).
- **Bellek kullanımı düşürüldü:** Papirus simge temalarının önbelleği
  (`icon-theme.cache`) ISO'da üretilmiyordu; her GTK süreci (panel, `nm-applet`,
  `xfdesktop`, `xfwm4`) simgeleri tek tek tarayıp yüzlerce MB fazla bellek
  tutuyordu. Önbellek artık derleme sırasında üretiliyor
  (`config/hooks/live/9998-carotos-ikon-onbellek.hook.chroot`). Boşta bellek
  kullanımı yaklaşık 980 MB'tan yaklaşık 600 MB'a indi.
- **Masaüstü arka planları** 2560 piksel genişliğe küçültüldü (`wallpaper1`
  46 MB'tan 5,7 MB'a). ISO yaklaşık 44 MB küçüldü ve masaüstü daha hızlı
  çiziliyor.
- **USB izleyici** iki kez başlıyordu (`/etc/xdg/autostart` ve `/etc/skel`
  girdileri); yinelenen başlangıç girdisi kaldırıldı.
- **Oturum açılış perdesi** yeniden yazıldı: yeni CarotOS logosu, pencere
  yöneticisinden bağımsız tam ekran, saniyede onlarca süreç başlatan hazırlık
  denetiminin yerine `/proc` okuması, zaman aşımı koruması
  (`05carotos-acilis` içinde `timeout`).
- **Üst panel:** CarotOS Mağaza başlatıcısı kendi logosuyla eklendi.
- **CarotOS Poligon:** ISO'ya yanlışlıkla Eylül başındaki eski sürüm
  girmişti. Güncel sürümle değiştirildi; misafir, kullanıcı oluşturma ve
  kullanıcı girişi seçenekleri ile yeni görev ve soru dosyaları artık gerçekten
  ISO'da.

## Sürüm 11 — 1.2 "Eggshell": CarotOS Mağaza ve yeni masaüstü
**Durum:** Yayınlandı (GitHub Release v1.2, carotos.org).
- **CarotOS Mağaza** eklendi: yedi kategoride 51 uygulama sunan grafik
  mağaza. Kurulum ve kaldırma `apt` üzerinden yürütülür, yetki `pkexec` ile
  istenir. Açık ve koyu tema, Türkçe ve İngilizce arayüz.
- **Karşılama Sihirbazı** 15 sayfaya çıkarıldı: üç seçenekli masaüstü arka
  planı sayfası, USB Denetimi ve CarotOS Mağaza tanıtım sayfaları eklendi.
  Seçilen arka plan sihirbazdan çıkışta masaüstüne uygulanır.
- **USB Denetimi** oturum açılışında arka planda başlar.
- **CarotOS Poligon:** misafir, kullanıcı oluşturma ve kullanıcı girişi
  seçenekleri eklendi.
- **Masaüstü teması** yenilendi: Arc GTK teması, Papirus simge teması ve
  Breeze imleç teması. Açık veya koyu seçimi karşılama sihirbazında yapılır;
  sihirbaz tema, simge ve imleci seçime göre birlikte değiştirir. Varsayılan
  koyudur.
- Yeni CarotOS arka planları: oturum açma ekranı (LightDM) için bir görsel,
  masaüstü için üç görsel. Yeni kurulumda varsayılan masaüstü arka planı
  `carotosbackgroundwallpaper1`'dir.
- **Oturum açılış perdesi:** LightDM girişinden sonra masaüstü hazır olana
  kadar siyah ekran yerine animasyonlu bir perde gösterilir
  (`/usr/local/bin/carotos-oturum-acilis`, `/etc/X11/Xsession.d/05carotos-acilis`).
- Terminal isteminde `kullanıcı@bilgisayar` kısmı yeşilden cyan renge
  çevrildi.
- Açılış (splash) görselinde sürüm 1.2 olarak güncellendi.
- Sürüm etiketi 1.1'den 1.2'ye yükseltildi (`/etc/os-release`, `/etc/issue`,
  karşılama sihirbazı, README, BUILD.md, `LB_IMAGE_NAME`).

## Sürüm 10 — 1.1 "Eggshell": CarotOS Poligon
**Durum:** Yayınlandı (GitHub Release v1.1, carotos.org).
- **CarotOS Poligon** eklendi: öğrenci ve öğretmen uygulamalarından oluşan,
  izole bir ortamda hydra, nmap, john, sqlmap ve tshark ile sızma testi
  pratiği yapılmasını sağlayan yeni bir modül. ufw ve fail2ban ile savunma
  görevleri de içeriyor. Masaüstü panelinde ayrı kısayollarla erişilebiliyor.
- tshark artık normal kullanıcı hesabında "Erişim engellendi" hatası
  vermeden çalışıyor (ilk açılışta wireshark grubuna otomatik ekleniyor).
- "Dene" (Try Live) modunda oturum açan kullanıcının adı artık
  "Debian Live User" yerine "CarotOS Live User" olarak görünüyor.
- Sürüm etiketi 1.0'dan 1.1'e yükseltildi (`/etc/os-release`, `/etc/issue`,
  README, BUILD.md).

**Yayın sonrası düzeltmeler (aynı "1.1" etiketi altında, ISO indirme
bağlantısındaki dosya üç kez güncellendi — sha256 her seferinde
değişti):**
- **Kritik:** İlk yayınlanan 1.1 ISO'su hiç açılmıyordu —
  `--bootappend-live` parametresi verilirken çekirdeğin kök dosya
  sistemini bulması için zorunlu olan `boot=live components` değeri
  yanlışlıkla silinmişti. Düzeltildi, gerçek donanımda yeniden
  doğrulandı.
- CarotOS Poligon, aynı fiziksel makine dışında (öğretmen ve öğrenci
  farklı bilgisayarlarda) çalışmıyordu — öğrenci uygulaması sabit
  olarak `127.0.0.1`'e bağlanıyordu. Öğrenci uygulamasına "Öğretmen
  Adresi" alanı eklendi, ağ üzerinden farklı makineler arası bağlantı
  doğrulandı.

---

## Sürüm 9 — Kozmetik olarak en sağlam, donanıma portlanmaya hazır
**Durum:** Referans sürüm. Gerçek UEFI veya BIOS donanımında kart hatası
vermeden kurulması hedeflenen aday. Sürüm etiketi 1.09V olarak güncellenecek.

- Kullanıcı avatarı (`.face`) Debian kırmızı logosundan CarotOS kaplumbağasına
  değiştirildi — giriş ekranı ve yetki (polkit) pencerelerinde marka tutarlılığı
- Firefox panel başlatıcısının adı "Web Browser" yerine "Firefox" yapıldı (TR/EN)
- Önceki tüm düzeltmeler doğrulandı: BIOS + UEFI kurulum, Türkçe dil, simgeler,
  nikto, panel araçları

## Sürüm 8 — Panel araç düzeltmeleri ve gerçek kullanım testi
- **nikto çalışır hale getirildi:** `/etc/nikto.conf` ile dizin yolları
  (EXECDIR, PLUGINDIR, DBDIR, TEMPLATEDIR) açıkça tanımlandı. GitHub'dan
  kurulan nikto artık ilk açılıştan itibaren çalışıyor
- **Panel "Durdur" düğmesi düzeltildi:** pkexec ile root olarak başlatılan
  araçlar (tcpdump gibi) artık durdurulabiliyor. Araçlar kendi süreç grubunda
  başlatılıyor, root araçlar için durdurma da root yetkisiyle yapılıyor
- **cdrom satırı temizliği:** kurulum sonrası ilk açılışta `/etc/apt/sources.list`
  içindeki eski CD kaynağı otomatik devre dışı bırakılıyor; `apt update` artık
  hata satırı üretmiyor
- Panel araçları gerçek kurulumda test edildi: nmap, nikto, john, ufw, tcpdump

## Sürüm 7 — Türkçe dil ve simge düzeltmeleri
- **Sistem dili düzeltildi:** kurulan sistem artık Türkçe açılıyor. `locales`
  paketi eklendi, tr_TR ve en_US yerel ayarları üretiliyor, varsayılan Türkçe
  (önceki sürümlerde sistem `C.UTF-8` ile dilsiz açılıyordu)
- **Güvenlik Paneli simgesi düzeltildi:** simge tema dizinine
  (`hicolor/256x256/apps`) taşındı, `.desktop` tema adıyla çağırıyor. Menüde ve
  panelde artık kaplumbağa simgesi görünüyor (önce genel simgeye düşüyordu)
- Panel başlatıcısının simgesi de aynı şekilde düzeltildi
- Not: Bu sürüm ayrıca UEFI/EFI modunda yeniden kurularak doğrulandı

## Sürüm 6 — Donanım desteği ve Secure Boot
- **Secure Boot desteği eklendi:** `--uefi-secure-boot enable` ile imzalı shim
  ve grub-efi ISO'ya dahil edildi (UEFI → shim → grub zinciri)
- **Firmware desteği:** `--firmware-chroot true` ile Wi-Fi, ses ve grafik
  firmware'leri canlı sisteme dahil edildi (AMD, NVIDIA, Intel, tüm kablosuz)
- **Ağ ve kullanılabilirlik paketleri eklendi:** network-manager (kablosuz ağ
  arayüzü), gvfs (USB otomatik bağlama), mokutil, efibootmgr, bash-completion,
  htop, alsa-utils
- **Kritik düzeltme:** imzalı önyükleyici paketleri kurulu sisteme dahil
  edilmedi — aksi halde BIOS modundaki kurulum GRUB aşamasında kırılıyordu

## Sürüm 5 — Karşılama sihirbazı ve sistem sağlığı uygulamaları
- **CarotOS Karşılama Sihirbazı eklendi:** ilk açılışta çıkan, 9 sayfalı,
  iki dilli (TR/EN) tanıtım. Linux temelleri, dosya sistemi, yazılım kurulumu,
  güvenlik araçları tanıtımı. "Bir daha gösterme" seçeneğiyle
- **CarotOS Sistem Sağlığı uygulaması eklendi:** 20 denetim, 6 kategori,
  puanlama, tek tıkla düzeltme düğmeleri, rapor kaydetme. Güvenlik duvarı,
  güncellemeler, depolar, açık portlar, hesap güvenliği denetimi
- Her iki uygulama panel başlatıcısı olarak üst panele eklendi
- Güvenlik Paneli açık tema hatası düzeltildi (düğme yazıları okunmuyordu)

## Sürüm 4 — APT depoları ve eksik paketler (kritik işlevsel düzeltme)
- **APT depo sorunu çözüldü:** kurulan sistemde ağ deposu tanımlı değildi,
  hiçbir paket kurulamıyordu. `debian.sources` eklendi (main + security +
  updates). Dış kullanıcı testinde bulunan en kritik hata
- Eksik paketler eklendi: net-tools, dnsutils, lsb-release
- ISO adındaki çift "amd64" düzeltildi

## Sürüm 3 — Kod adı ve installer markalaması
- **"Eggshell" kod adı** os-release'e işlendi (PRETTY_NAME ve VERSION)
- **Kurulum ekranı markalandı:** debian-installer üst bandı CarotOS banner'ı
  ile değiştirildi (800x75, kendi tasarım)
- **fastfetch başlık renkleri** cyan yapıldı (display.color.keys)
- **sudo düzeltmesi doğrulandı:** ilk kullanıcı otomatik yönetici yetkisi
  alıyor (firstboot servisi + preseed ikili katmanı)

## Sürüm 2 — Sudo düzeltmesi (ilk deneme)
- Kurulum sonrası ilk açılışta kullanıcıyı sudo grubuna ekleyen firstboot
  servisi eklendi (chroot hook'unun kurulum kullanıcısını görememesi sorunu)
- Root hesabı kilitli, yönetici işlemleri sudo üzerinden

## Sürüm 1 — İlk tam sürüm "Eggshell"
- Debian 13 (trixie) tabanlı, XFCE masaüstü
- Boot logosu (kaplumbağa), duvar kağıdı, ASCII logo, iki panelli masaüstü
- 10 güvenlik aracı: nmap, tcpdump, tshark, aircrack-ng, nikto, sqlmap, john,
  hydra, ufw, fail2ban
- CarotOS Güvenlik Paneli (araçlar için rehberli grafik arayüz)

---

## Sonraki adımlar (Sürüm 10+)
- Gerçek donanımda test (Secure Boot doğrulaması)
- İkinci kullanıcıya yönetici yetkisi verme akışının belgelenmesi
- README, LICENSE, sürüm etiketi güncellemesi (1.09V)
- Birkaç haftalık mükemmelleştirme sürecinde ek düzeltmeler
