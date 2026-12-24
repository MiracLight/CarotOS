# Öğretmen için: 10 "kör" hata (yaklaşık 20 dakika)

Araştırmada üç sınama yönteminin bozuk görevleri yakalayıp yakalamadığı ölçülüyor. Öğrencinin kendine göre hata
seçmediğini göstermek için 10 hatayı **yöntemleri görmemiş biri** hazırlar. Öğrenci bu sırada ekrana bakmaz.

1. Öğrencinin açtığı canlı oturumda terminale yazın: `sudo mount -L DENEYKITI /mnt` sonra
   `bash /mnt/baslat.sh ogretmen`
2. Program her turda görevi ve ekrandaki senaryo/ipucunu gösterir. Neyi bozacağınızı siz seçersiniz:
   - **ipucu:** örneğin bir sayıyı, bir seçeneği ya da bir sözcüğü yanlış yazın.
   - **senaryo:** görevin anlatımını gerçeğe aykırı yapın.
   - **sistem komutu** (Linux biliyorsanız): bir dosyayı taşıyın; geri alan komutu da yazın.
3. 10 hata ekleyince görev sorusunu boş bırakıp çıkın. Hataları öğrenciye söylemeyin.
4. Makineyi menüden kapatın; hatalar disk dosyasında (`deney_kiti.vdi`) kalır.

Raporda "destek alınan kişi" olarak adınız belirtilecek (kılavuz bunu istiyor).
