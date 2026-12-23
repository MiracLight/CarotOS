<div align="center">

# CarotOS

**Siber güvenlik eğitimi için hazırlanmış Linux dağıtımı**

Debian 13 "trixie" tabanlı · XFCE · Türkçe, İngilizce ve dokuz dil (beta)

</div>

---

## CarotOS nedir?

CarotOS, siber güvenliğe yeni başlayanlar için sıfırdan hazırlanmış bir Linux
dağıtımıdır. Amacı, güvenlik araçlarını öğrenmenin önündeki engelleri
kaldırmaktır: komut ezberlemeden kullanılabilen bir arayüz, sistemi tanıtan
bir karşılama sihirbazı ve Türkçe bir masaüstü.

Mevcut güvenlik dağıtımları uzmanlar için tasarlanmıştır — yüzlerce araç,
az rehberlik. CarotOS bunun tersini yapar: **on seçilmiş araç, her biri iyi
anlatılmış.**

> Kali Linux profesyonelin 600+ araç içeren deposuysa, CarotOS öğrencinin
> öğrenmeye başladığı yerdir.

## Öne çıkanlar

- **On üç özgün uygulama** — Python ve GTK3 ile sıfırdan yazıldı
- **Türkçe arayüz** (İngilizce seçeneğiyle), kurulumdan masaüstüne kadar
- **On güvenlik aracı**, rehberli bir panelden kullanılabilir
- **BIOS ve UEFI** desteği, imzalı önyükleyici (Secure Boot)
- Wi-Fi, ses ve grafik firmware'leri dahil — gerçek dizüstülerde çalışır
- Boşta yaklaşık **550 MB** bellek kullanımı

## Ekran görüntüleri

<div align="center">

<img src="docs/screenshots/masaustu.webp" alt="CarotOS masaüstü" width="760">

*CarotOS masaüstü — XFCE 4 ile iki panelli masaüstü düzeni ve CarotOS duvar kâğıdı.*

<br><br>

<img src="docs/screenshots/karsilama-1.webp" alt="CarotOS Karşılama Sihirbazı" width="760">

*CarotOS Karşılama Sihirbazı — İlk oturumda açılan, Linux'u ilk kez kullananlar için kısa tanıtım.*

<br><br>

<img src="docs/screenshots/guvenlik-paneli.webp" alt="CarotOS Güvenlik Paneli" width="760">

*CarotOS Güvenlik Paneli — Güvenlik araçlarını komut yazmadan kullanabilirsiniz.*

<br><br>

<img src="docs/screenshots/sistem-sagligi.webp" alt="CarotOS Sistem Sağlığı" width="760">

*CarotOS Sistem Sağlığı — Sistem durumu 24 denetimle kontrol edilir ve bir sağlık puanı olarak gösterilir.*

<br><br>

<img src="docs/screenshots/kurtarma.webp" alt="CarotOS Kurtarma" width="760">

*CarotOS Kurtarma — Kurtarma noktaları listelenir; bir güncelleme ya da yanlış ayar sistemi bozarsa seçilen noktaya geri dönülür.*

<br><br>

<img src="docs/screenshots/usb-denetimi.webp" alt="CarotOS USB Denetimi" width="760">

*CarotOS USB Denetimi — Bulgular önem derecesine göre sıralanır. Her bulgunun gerekçesi ve dosya yolu görünür.*

<br><br>

<img src="docs/screenshots/magaza.webp" alt="CarotOS Mağaza" width="760">

*CarotOS Mağaza — On kategorideki 220 uygulama tek tıkla kurulur ve kaldırılır.*

<br><br>

<img src="docs/screenshots/carotene.webp" alt="Carotene" width="760">

*Carotene — ClamAV ile hızlı, ana klasör ve özel klasör taraması. Bulunan dosyalar karantinaya alınabilir.*

<br><br>

<img src="docs/screenshots/carotpot.webp" alt="CarotPot" width="760">

*CarotPot — Tuzak sisteminin panosu: saatlik etkinlik, tuzak başına olaylar ve en etkin saldırganlar.*

<br><br>

<img src="docs/screenshots/filenor.webp" alt="Filenor" width="760">

*Filenor — Eklenen dosyalar için hedef biçim seçilir ve dönüştürme ayarları yapılır.*

<br><br>

<img src="docs/screenshots/former.webp" alt="CarotOS Former" width="760">

*CarotOS Former — Güvenlik araçlarını animasyonlarla ve adım adım anlatan rehber.*

<br><br>

<img src="docs/screenshots/gsd.webp" alt="CarotOS GSD" width="760">

*CarotOS GSD — 197 terimlik, aranabilir, Türkçe ve İngilizce sözlük.*

<br><br>

<img src="docs/screenshots/poligon-ogrenci.webp" alt="CarotOS Poligon öğrenci uygulaması" width="330">
<img src="docs/screenshots/poligon-ogretmen.webp" alt="CarotOS Poligon öğretmen uygulaması" width="330">

*CarotOS Poligon — solda öğrenci, sağda öğretmen uygulaması*

</div>

## Uygulamalar

### CarotOS Güvenlik Paneli
nmap, tcpdump ve hydra gibi on güvenlik aracını komut yazmadan kullanabileceğiniz grafik arayüz. Her aracın ne işe yaradığı ekranda anlatılır, sonuçlar canlı olarak izlenir. Her aracın yanındaki “Açıkla” düğmesi komutun parçalarını sade Türkçeyle anlatır; terminalde Alt+E ile aynı Komut Açıklayıcı açılır. Etik koruma, taramadan önce hedef için onay ister ve onayladığınız ağları hatırlar; hatırladıklarını Ayarlar'dan sıfırlayabilirsiniz.

### CarotOS Karşılama Sihirbazı
CarotOS'u ilk açtığınızda karşınıza gelen tanıtım rehberi. Linux'un temel kavramlarını, masaüstünü ve CarotOS ile gelen uygulamaları 32 sayfada anlatır; arayüz on bir dilde açılabilir. Tema, dil ve masaüstü arka planını da buradan seçebilirsiniz. Konuları siz seçersiniz: ağ ve gizlilik, güvenlik duvarı, disk şifreleme, Windows ile birlikte kurulum, terminal, Komut Açıklayıcı, etik ve indirdiğiniz ISO'nun doğrulanması ayrı kartlardır. İsterseniz Görünüm sayfasından modern masaüstü teması (Carot Sleek) açılır ve kapatınca geri alınır.

### CarotOS Sistem Sağlığı
Bilgisayarınızın genel durumunu kontrol eden araç. Sistem, güncellemeler, ağ ve güvenlik duvarı, koruma katmanları, hesaplar ve disk gibi alanlarda 24 denetim yapar, sonucu bir sağlık puanı olarak gösterir. DHCP ve mDNS gibi beklenen masaüstü dinleyicileri puanı düşürmez; ağ keşfini (mDNS) buradan açıp kapatabilirsiniz. Sorunların çoğu tek tıkla düzeltilebilir, ayrıntılı tarama yapılabilir ve sonuçlar rapor olarak kaydedilir.

### CarotOS Kurtarma
Bir güncelleme ya da yanlış ayar sistemi bozduğunda önceki bir ana dönmenizi sağlayan araç; Windows'un Sistem Geri Yükleme'sine benzer. Kurtarma noktasını elle alabilirsiniz, apt ile paket kurup güncellerken de kendiliğinden alınır. Her nokta /etc, /root ve kurulu paket listesini içerir, yalnızca değişen dosyalar yer kaplar. Kişisel dosyalarınıza dokunmaz; bu yüzden yedeğin yerini tutmaz.

### CarotOS USB Denetimi
USB belleklerde zararlı yazılım belirtilerini arayan araç. Oturum açıldığında arka planda başlar, bir bellek takıldığında autorun.inf dosyalarını, çift uzantılı dosyaları ve klasör gibi görünen kısayolları kontrol eder. Bu kontrol dosyaların içini okumaz. İsterseniz ClamAV ile ayrıntılı bir tarama da başlatabilirsiniz. Bulunan dosyalara dokunulmaz, yalnızca raporlanır.

### CarotOS Poligon
Öğrencilerin sızma testini güvenli bir ortamda öğrendiği uygulama. Görevler hydra, nmap, john, sqlmap ve tshark ile çözülür, ufw ve fail2ban ile savunma da denenir. Sınıfta CTF yarışması da yapılabilir: herkese kendi bayrağı üretilir, puanlar canlı skor tablosunda görünür. Savunmacı görünümü ise sahte servislere gelen saldırıları ve ufw ile fail2ban durumunu gösterir. Tüm çalışma kendi bilgisayarınızda kalır. Kaynak kodu ayrı bir depoda tutulur: [CarotOS-Poligon](https://github.com/MiracLight/CarotOS-Poligon).

### CarotOS Poligon Öğretmen
Öğretmenlerin sınıfı yönettiği uygulama. Tek tıkla sınıf odası açar, öğrencilerin ilerlemesini izler, görev yönlendirir ve istenen öğrenciye ipucu gönderir. CTF yarışmasını başlatır ve bitirir, canlı skoru izler, sonuçları CSV olarak kaydeder.

### CarotOS Mağaza
Debian depolarındaki 220 uygulamayı on kategoride listeleyen yazılım mağazası. Uygulamaları tek tıkla kurup kaldırabilirsiniz. İnternetten indirdiğiniz .deb dosyaları için **Paket Kurucu** da vardır: paket bilgilerini ve ek kurulacakları gösterir, kaynak için uyarır, onayınızdan sonra kurar. Açık ve koyu tema ile on bir dilde arayüz seçeneği vardır.

### CarotOS Widget'ları
Masaüstüne canlı bilgi kartları ekler: sistem, bellek, sıcaklık, disk, ağ trafiği, güvenlik durumu, açık portlar, saat, takvim, günün terimi ve dahası (20 tür). Mağaza'nın "Widget'lar" sayfasından eklenir, ızgaraya oturur, istenen yere taşınıp özelleştirilir. Hepsi tek süreçte çalışır; hiç widget yoksa hiçbir şey çalışmaz. Ağ taraması ancak ağın size ait olduğunu onaylamanızdan sonra yapılır.

### Carotene
ClamAV tabanlı antivirüs uygulaması. Hızlı tarama, ana klasör taraması ve seçtiğiniz klasörün taranması mümkündür. Bulunan dosyalar karantinaya alınır, virüs tanımları uygulamadan güncellenir ve tarama geçmişi saklanır. Arka planda çalışan bir hizmet kurmaz, yalnızca siz başlattığınızda tarar. Temiz sonuç yalnızca tarama sorunsuz bittiyse gösterilir.

### CarotPot
Yerel ağınızdaki şüpheli hareketleri yakalayan tuzak sistemi. SSH, Telnet, FTP ve MySQL gibi sahte hizmetler açar, bunlara bağlanan cihazları kaydeder ve sizi uyarır. Gerçek bir giriş yapılamaz. Tuzak dosyalar açıldığında ya da değiştirildiğinde de uyarır. Her saldırgan için risk puanı ve zaman çizelgesi çıkarılır; saldırganı engelleyebilir, süreli engelleyebilir ya da not ekleyebilirsiniz. Sistem açılışında kendiliğinden başlamaz.

### Filenor
Görsel, ses, video, belge, tablo, sunum ve yazı tipi dosyalarını tek arayüzden dönüştüren uygulama. PDF dosyalarını birleştirebilir, bölebilir, döndürebilir, küçültebilir ve kilitleyebilir, taranmış belgelerde metin tanıma (OCR) yapabilirsiniz. Var olan bir dosyanın üzerine hiçbir zaman yazmaz. Komut satırı sürümü de vardır.

### CarotOS Former
Güvenlik araçlarını animasyonlarla öğreten rehber uygulama. Güvenlik Paneli'ndeki araçların ve CarotPot ile Carotene'in her biri için konu anlatımı, oynatılabilir bir animasyon ve “kendin dene” bölümü bulunur. CTF yarışması, Komut Açıklayıcı, etik, disk şifreleme, ISO doğrulama ve savunmacı görünümü konuları da vardır. Türkçe ve İngilizce çalışır.

### CarotOS GSD
Genel Sistem Sözlüğü. Linux, ağ, siber güvenlik, kriptografi ve bilgisayar bilimi alanlarında 197 terim içerir. Terimleri arayabilir, örnek komutları görebilir ve ilgili terimlere geçebilirsiniz. On bir dilde kullanılabilir.

## Güvenlik araçları

| Araç | Ne yapar |
|------|----------|
| nmap | Ağ ve port keşfi |
| tcpdump | Ağ paketi yakalama |
| tshark | Trafik çözümleme (terminal) |
| aircrack-ng | Kablosuz ağ güvenlik testi |
| nikto | Web sunucu zafiyet taraması |
| sqlmap | SQL injection testi |
| john | Parola gücü testi |
| hydra | Oturum açma kaba kuvvet testi |
| ufw | Güvenlik duvarı |
| fail2ban | Kaba kuvvet koruması |

> **Yasal uyarı:** Bu araçlar yalnızca kendi sistemlerinizde veya açık izin
> aldığınız sistemlerde kullanılmalıdır. İzinsiz tarama ve erişim denemesi
> Türkiye'de ve pek çok ülkede suçtur.

## Kurulum

1. ISO dosyasını indirin ve sağlamasını doğrulayın:
   ```
   sha256sum -c carotos-1.4-amd64.iso.sha256
   ```
2. USB belleğe yazın (Linux'ta):
   ```
   sudo dd if=carotos-1.4-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
   Windows'ta [Rufus](https://rufus.ie) veya
   [balenaEtcher](https://etcher.balena.io) kullanabilirsiniz.
3. Bilgisayarı USB'den başlatın.

**Önce canlı modda deneyin.** Kurulum yapmadan sistemi çalıştırabilir,
donanımınızla uyumlu olduğunu görebilirsiniz.

> **Uyarı:** Kurulum, seçtiğiniz diskteki verileri siler. Kurulumdan önce
> yedek alın.

## İmza anahtarı

CarotOS 1.4'ten itibaren ISO özetleri (`SHA256SUMS`) ve paket deposu
(`apt.carotos.org`) aynı OpenPGP anahtarıyla imzalanır:

```
CarotOS Archive <archive@carotos.org>
30E6 D4B0 C05E F002 1309  A1A0 9F93 5CD4 D5D0 A1F5
```

ISO, `SHA256SUMS` ve `SHA256SUMS.sign` aynı klasördeyken:

```
gpgv --keyring ./carotos-archive-keyring.gpg SHA256SUMS.sign SHA256SUMS
sha256sum -c SHA256SUMS --ignore-missing
```

Anahtar dosyası bu depoda:
`tools/apt/keyring-paketi/usr/share/keyrings/carotos-archive-keyring.gpg`
(CarotOS'ta `/usr/share/keyrings/` altında kurulu gelir). Anahtarı nereden
alırsanız alın, parmak izini yukarıdaki satırla karşılaştırın. Parmak izi
site, GitHub ve README gibi birbirinden bağımsız yerlerde yayınlanır.

## Kullanıcılar ve yönetici yetkisi

Root hesabı kilitlidir; yönetici işlemleri `sudo` üzerinden yapılır ve
günlüğe kaydedilir.

Kurulumu yapan ilk kullanıcı yönetici yetkisine sahiptir. Sonradan eklenen
kullanıcılar standart kullanıcıdır — çok kullanıcılı bir eğitim ortamında
kimin yönetici olacağına kurulumu yapan kişi karar verir.

Bir kullanıcıya yönetici yetkisi vermek için:

```
sudo usermod -aG sudo KULLANICIADI
```

Değişikliğin geçerli olması için kullanıcının oturumu kapatıp açması gerekir.

## Sanal makinede çalıştırma

VirtualBox kullanıyorsanız, kopyala-yapıştır ve tam ekran desteği için
Guest Additions kurmanız gerekir:

```
sudo apt update
sudo apt install -y build-essential dkms linux-headers-$(uname -r)
sudo mount -t iso9660 /dev/sr0 /media/cdrom
cp /media/cdrom/VBoxLinuxAdditions.run /tmp/
chmod +x /tmp/VBoxLinuxAdditions.run
sudo /tmp/VBoxLinuxAdditions.run
sudo reboot
```

## Açılış ekranı sorun giderme

CarotOS, açılış animasyonunun (Plymouth) titremeden ve kararlı açılması için çekirdek parametrelerinde
`i915.fastboot=1` kullanır. Bu ayar yalnızca **Intel ekran kartlı** bilgisayarlarda etkilidir: Intel
sürücüsü GRUB'un açtığı ekran modunu yeniden kullanır, böylece açılışta ikinci bir ekran modu değişimi
(beliren ve kaybolan görüntü) olmaz. Yeni Intel kartlarda çekirdek bunu zaten kendiliğinden açar; Intel
olmayan kartlarda ve sanal makinede hiçbir etkisi yoktur. Gerçek donanımda Toshiba Satellite C660
(Intel Ironlake, eski BIOS) üzerinde sınanmıştır; çok eski bazı Intel kartlarda sınanmamıştır.

**Belirti:** Açılışta ekran siyah kalıyor, bozuk ya da kaymış görünüyor ve giriş ekranına geçmiyor.

**1) O açılış için geçici çözüm** (parola ya da başka bir şey gerekmez):

1. Bilgisayarı yeniden başlatın. GRUB menüsü açılınca **CarotOS** satırı seçiliyken klavyeden `e` tuşuna basın.
2. `linux` ile başlayan satırı bulun. Satırın sonundaki `i915.fastboot=1` ifadesini silin
   (`Backspace` ile yalnızca o ifadeyi ve önündeki boşluğu).
3. `Ctrl+X` (ya da `F10`) ile bu ayarsız açın. Değişiklik yalnızca bu açılış için geçerlidir.

**2) Kalıcı olarak kaldırma** (sistem açıldıktan sonra terminalde, sırayla):

```
sudo sed -i 's/ i915.fastboot=1//' /etc/default/grub.d/carotos.cfg
sudo update-grub
```

Kontrol: aşağıdaki satırda `i915.fastboot=1` görünmemelidir.

```
grep GRUB_CMDLINE_LINUX_DEFAULT /etc/default/grub.d/carotos.cfg
```

Not: CarotOS'u yeniden kurarsanız (yeni ISO) ayar geri gelir; adımları yeniden uygulayın.
Sorunu, bilgisayarınızın modeliyle birlikte [GitHub'da](https://github.com/MiracLight/CarotOS/issues)
bildirirseniz ayarı o kartlar için kapatabiliriz.

## Kendiniz derlemek

CarotOS, Debian'ın `live-build` aracıyla üretilir. Derleme adımları,
karşılaşılan sorunlar ve çözümleri [BUILD.md](BUILD.md) dosyasındadır.

Kısaca:

```
git clone https://github.com/MiracLight/CarotOS.git
cd CarotOS
sudo lb clean --purge
lb config --distribution trixie --architectures amd64 --debian-installer live \
  --archive-areas "main contrib non-free non-free-firmware" \
  --image-name "carotos-1.4" --uefi-secure-boot enable --firmware-chroot true
sudo lb build 2>&1 | tee build.log
```

Derleme için en az 4 GB bellek ve 10 GB boş disk alanı gerekir.

## Yol haritası

- **CarotDeck (v2.0)** — ARM64 tabanlı taşınabilir cyberdeck sürümü. Daha
  hafif bir arayüz (i3wm) ve düşük bellek kullanımı hedefleniyor.
- Sistem Sağlığı'na gizlilik sekmesi (IP, VPN/Tor durumu, DNS sızıntısı)
- Rehberli öğrenme modülleri

## İletişim

- **E-posta:** carotosproject@gmail.com
- **Hata bildirimi ve öneriler:**
  [Issues](https://github.com/MiracLight/CarotOS/issues)

Hata bildirirken sürüm numarasını, kullandığınız donanımı ve sorunu yeniden
üretme adımlarını yazmanız çözümü hızlandırır.

## Lisans

CarotOS'un kendi bileşenleri (uygulamalar, yapılandırma dosyaları,
belgeler) [GNU GPL v3](LICENSE) altında dağıtılır.

CarotOS bir Debian türevidir. İçerdiği paketler kendi lisansları altındadır;
bunların büyük bölümü GPL, LGPL, BSD ve MIT lisanslıdır. Debian'ın özgür
olmayan (`non-free`, `non-free-firmware`) bileşenleri donanım desteği için
dahil edilmiştir ve kendi lisans koşullarına tabidir.

---

<div align="center">

**CarotOS 1.4 "Eggshell"**

</div>
