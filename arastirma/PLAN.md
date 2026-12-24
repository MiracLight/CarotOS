# Araştırma planı (hatalar üretilmeden önce kaydedilir)

**Başlık:** Siber Güvenlik Eğitiminde Bozuk Görevleri Yakalayan Sınama Yöntemlerinin Karşılaştırılması
**Araştırma sorusu:** Siber güvenlik eğitimindeki bozuk görevleri, öğrenciden önce en çok hangi sınama yöntemi yakalar?

## Alt sorular
1. Ortam ve yönerge hatalarını her yöntem ne oranda yakalar?
2. Kod hatalarını her yöntem ne oranda yakalar?
3. Sağlam görevlerde hangi yöntem yanlış alarm verir?
4. En az sürede en çok hatayı hangi yöntem birleşimi yakalar? (betimsel)

## Hipotezler
- H1: Dosya ve araç denetimi, görev çözen sınamanın yakaladığı ortam hatalarının en az %60'ını yakalar.
- H2: Kod hatalarında birim testleri, görev çözen sınamadan fazla yakalar.
- H3: Üç yöntemin de yanlış alarm oranı en fazla %5'tir.

## Yöntemler (`arastirma/yontemler.py`; bu dosya deneyden sonra değiştirilmez)
- **D1 birim testleri:** `1f9e979` kaydındaki (düzeltmelerden önceki) `test_poligon*` ve `test_ctf*` dosyaları.
  Temiz tabanda hepsi geçmiştir; hariç tutulan yoktur.
- **D2 dosya ve araç denetimi:** ipucundaki komutlar kurulu mu, anılan dosyalar okunuyor mu, görevin portu ipucunda mı.
- **D3 görev çözen sınama:** ipucunu öğrencinin ekranında gördüğü gibi çalıştırır; cevap çıktıda aynen görünmeli
  ve görev onu kabul etmeli (ufw ve fail2ban için görevin kendi denetimi). Çıktıyı çözmez, ortamı düzeltmez.

Görevler: nmap-01, tshark-01, hydra-01, john-01, sqlmap-01, ufw-01, fail2ban-01 (zorluk: orta).
Ortam: yayımlanan CarotOS 1.4 ISO'sunun (SHA-256 `4252c369cda100531a8b4c0e229e95d41521e7f281ceb227074b99df87dfa640`)
canlı oturumu. Her hata temiz kopyada denenir ve sonra geri alınır.

## Temiz taban (hatalardan önce ölçüldü, 24 Aralık 2026)
Sınanan kod, bu planı içeren kayıttır (yayımlanan ISO'nun araçlarıyla, ISO'daki kod değil). Bu ölçümden önce
tshark ipucu düzeltilmiştir (cevap onaltılık görünüyordu). Temiz tabanda D1 geçmiş, D2 7/7, D3 7/7 görevde
geçmiştir (yayımlanan kalıptan alınan araçlarla, yalıtılmış bir ad alanında iki tur).

## Hata türleri (araştırmacı öğrencinin seçimi: dördü de)
1. Dosya ve araç: eksik dosya, eksik araç, araç arama yolunda değil, yanlış dosya izni.
2. Yönerge: ipucunda yanlış port, protokol ya da seçenek.
3. Servis: sahte hizmet başlamaz, güvenlik duvarı ya da koruma kapalı.
4. Kod ve mantık: görev yanlış cevabı kabul eder, senaryo yanlış anlatır, otomatik (tohumlu) kod mutantları.

Her tür, uygulanabildiği her göreve uygulanır (yaklaşık 65 hata). Bunlardan 10'unu yöntemleri görmemiş bir öğretmen
hazırlar; sonuçları ayrıca verilir.

## Bir hata ne zaman gerçek sayılır (görev sözleşmesi; yöntem sonuçlarına bakılmadan)
Aşağıdakilerden biri bozulmuşsa: (a) ipucu yazıldığı gibi uygulanınca görev bitmez, (b) doğru cevap reddedilir
ya da yanlış cevap kabul edilir, (c) senaryo metni gerçekle uyuşmaz. Bozmayanlar eşdeğer sayılıp çıkarılır.
Ortam ve yönerge hatalarının tamamını araştırmacı öğrenci, yalnız ekrandaki yönergeyle ve hata başına en fazla
10 dakikada elle dener. Hatalar kodlu kimlikle verilir.

## Ölçümler ve analiz
- Her yöntemin yakalama oranı ve %95 Wilson güven aralığı.
- Aynı hatalar üç yönteme verildiği için eşli kesin McNemar testi (Holm düzeltmesi).
- Yanlış alarm: görev çözen sınama sağlam görevlerde 11 kez çalıştırılır.
- Süre; hata türü × yöntem tablosu.

## Sınırlılıklar
Yedi görev, tek ekosistem; hatalar yapaydır (daha önce bulunan gerçek kusurlar ayrı tabloda); aynı görevden
çıkan hatalar birbirinden bağımsız değildir.

## Etik
Bütün sınamalar yerel döngü adreslerinde, canlı oturumda yapılır; insan verisi toplanmaz.
