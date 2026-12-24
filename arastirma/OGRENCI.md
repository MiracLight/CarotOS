# Deney yönergesi (26–27 Aralık)

**25 Aralık Cuma:** öğretmeninden 10 hatayı iste (aşağıda 1–4. adımlar; 20 dakika). Sonrası hafta sonu.

## Hazırlık (bir kez)
1. VirtualBox'ta yeni bir sanal makine aç: **4 GB bellek, 4 işlemci**, CD sürücüsünde `carotos-1.4-amd64.iso`.
2. **Ayarlar → Depolama → Sabit disk ekle → var olanı seç:** `deney_kiti.vdi`.
3. Makineyi başlat, **Live system** ile aç. Terminal aç:
   `sudo mount -L DENEYKITI /mnt`
4. Öğretmenin 10 hatasını ekler: `bash /mnt/baslat.sh ogretmen` (bkz. OGRETMEN.md). **Bakma.**
5. `bash /mnt/baslat.sh hazirla`  (hataları karıştırıp H01, H02 … diye adlandırır). Öğretmen geç kalırsa yine
   çalıştır; onun hataları sonra eklenince `hazirla`'yı bir kez daha yaz, yalnız yenileri sona eklenir.
6. `bash /mnt/baslat.sh temiz`  (hatasız görevler; yanlış alarm ölçümü. Bitene kadar dokunma.)

## Elle denemeler (önce bunlar, otomatik koşudan ÖNCE)
`bash /mnt/baslat.sh dene H01` — program hatayı uygular ve görev ekranını gösterir.
- Komutları **başka bir terminalde** çalıştır, yalnız ekrandaki yönergeyle.
- Cevabı programa `cevap ...` diye yaz. Bir de bilerek **yanlış** bir cevap dene.
- ufw ve fail2ban görevlerinde `kontrol` yaz. Bitince `bitti`.
- Listede **hatasız görevler de var.** "Kesin hata vardır" diye düşünme.
- İlk 5 denemenin süresine bak; toplamda yaklaşık 85 deneme var, buna göre gününü planla.
- Verdiğin kararı sonradan değiştirme. Önceki denemelerden hatırladığına değil, o anda gördüğüne ve nota yaz.
- "BOZUK mu?" sorusunu **yalnız gördüğüne göre** cevapla: ipucu çalışmıyorsa (a), doğru cevap reddedildiyse
  ya da yanlış cevap kabul edildiyse (b), senaryo gerçekle uyuşmuyorsa (c).
- Hata başına en fazla 10 dakika. H01'den sona kadar hepsini yap. İstediğin an kapatıp sonra devam edebilirsin.

## Otomatik koşu (elle denemeler bittikten sonra)
`bash /mnt/baslat.sh otomatik`
Elle denemeler bitmeden başlamaz (süre gerçekten yetmezse `otomatik --yine-de`). Sonuçları ekrana yazmaz.
**Gece boyunca sürer** (birim testleri hata başına 3–9 dakika; toplam 4–11 saat). Windows'ta uyku kipini kapat,
bilgisayarı şarja tak ve kendi haline bırak; pencereler açılıp kapanır.
Yarıda kalırsa aynı komutu yaz, kaldığı yerden devam eder.

## Sonuç
`bash /mnt/baslat.sh analiz` — tabloları yazar. Sonuçlar diskte `sonuclar/` klasöründedir.
Makineyi menüden kapat. `deney_kiti.vdi` dosyasını sakla: sonuçların içinde.

## Kurallar
- `sonuclar/hata_listesi.json` ve `kod/arastirma/ogretmen_hatalari.json` dosyalarını **açma**: hangi kimliğin hangi hata olduğunu bilmeden dene.
- Her gün kısaca günlük tut: ne yaptın, ne gördün, kaç dakika sürdü. Jüri "sen mi yaptın?" diye sorarsa kanıtın bu.
- Bir şey ters giderse: `bash /mnt/baslat.sh geri-al`, olmazsa makineyi kapatıp aç (canlı oturum sıfırlanır).
