# Analiz planı: arayüz deneyi (veri toplanmadan önce kaydedilir)

**Araştırma sorusu:** Güvenlik araçlarını form arayüzüyle kullanmak, komut satırıyla kullanmaya göre yeni başlayan
lise öğrencilerinin zihinsel çabasını azaltır mı?

**Hipotez (H1):** Form arayüzü kullanan grubun dört görevde bildirdiği ortalama zihinsel çaba, komut satırı
kullanan grubunkinden düşüktür. Sınama iki yönlüdür (α = 0,05); ters yönde bir fark da raporlanır.

## Desen
- Ön test–son test kontrol gruplu, sınıf düzeyine göre tabakalı rastgele atama; 40 öğrenci (20 deney, 20 kontrol;
  her grupta 10 dokuzuncu, 10 onuncu sınıf). Örneklem sabittir; ara analiz yapılmaz, veri toplama uzatılmaz.
- Atama listesi sabit tohumla dörtlü bloklar hâlinde üretilmiştir; test formu sırası (A→B, B→A) aynı bloklarda dengelidir.
- Dört görev, herkeste aynı sırada: nmap, john, nmap, john. Görev başına en çok 8 dakika.

## Ölçümler
| Rol | Ölçüm | Kaynak |
|---|---|---|
| Birincil | Dört görevin ortalama zihinsel çabası (1–9) | Paas (1992) ölçeği |
| İkincil | Tamamlanan görev oranı, görev süresi | Poligon kaydı |
| Keşfedici | Son test (ön testle düzeltilmiş), test sırasındaki çaba, öğretim verimliliği E, görev tekrarındaki değişim | Test, ölçek, kayıt |

## Analiz (`analiz.py`; veri geldikten sonra değiştirilmez, değişirse nedeniyle raporlanır)
1. Birincil: iki yönlü Mann-Whitney U (bağ düzeltmeli). Hedges g ve Cliff delta, %95 güven aralığı yeniden
   örneklemeyle (10.000 tekrar, tohum 20261226). Denetim: 10.000 karıştırmalı permütasyon sınaması.
2. Başarı ve süre betimsel verilir. Tamamlanamayan görevin süresi 480 saniye alınır; yalnız başarılı görevlerin
   ortancası ayrıca verilir. 480 saniyeden sonra gelen cevap başarı sayılmaz.
3. Son test: ön testin eşdeğişken olduğu doğrusal model (ANCOVA). Eğimlerin eşitliği, artıkların normalliği
   (Shapiro-Wilk) ve varyans eşitliği (Levene) denetlenir ve raporlanır.
4. E = (z_son test − z_çaba) / √2 (Paas ve van Merriënboer, 1993); z puanları 40 öğrencinin tamamından.
5. KR-20, A ve B formu için ayrı.
Yalnız 1. madde hipotezi sınar. Diğer p değerleri keşfedicidir ve çoklu karşılaştırma düzeltmesi yapılmadığı yazılır.

## Eksik veri ve çıkarma kuralları
- Tek çaba puanı eksikse kalan üçünün ortalaması alınır. İki ya da daha çok eksik varsa öğrenci birincil analize girmez.
- Boş bırakılan ya da iki seçeneği işaretlenen test sorusu yanlış sayılır.
- Görevleri ya da testleri önceden görmüş öğrenci alınmaz. Çalışmayı bırakan öğrencinin sayısı ve grubu raporlanır.
- Hiçbir veri sonuca bakılarak çıkarılmaz.

## Güç
Benzetim (3.000 tekrar, grup başına 20): d = 0,95 için %81, d = 0,80 için %67, d = 0,50 için %33.
Anlamlı çıkmayan sonuç "fark yoktur" diye yorumlanmaz.

## Etik
Millî Eğitim Bakanlığı araştırma uygulama izni, imzalı gönüllü katılım ve veli onam formu olmadan veri toplanmaz.
Veri yalnız katılımcı koduyla tutulur; ham veri, öğrenci adı ve okul adı bu depoya konmaz.
