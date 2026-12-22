# AS1: Karakter adlandırma deneyi (#37)

Betik: `scripts/as1_naming.py`; sayılar: `data/processed/as1_results.json` (klip başına, dev/test/toplam, insan/gümüş ayrı). Yardımcılar: `src/tvacc/naming_eval.py`.

## Yöntem
- Koşullar: (a) yalnız diyalog (#34), (b) yalnız kadro fotoğrafı (yüz kümesi + tek-yüz aktif konuşmacı), (c) birleşim (#36).
- Konuşmacı adı: her altın segment, en çok zaman örtüşen sistem segmentiyle eşlenir (örtüşme, kısa segmentin en az %50'si); sistemin SPEAKER adı o segmentin adıdır. Halüsinasyon ve altın "Belirsiz" segmentler dışarıda; altın DisSes/Kadro dışı segmentte verilen her ad yanlış sayılır. Kapsam = ad verilen/tüm; kesinlik = doğru/verilen; duyarlılık = doğru/tüm; F1 bunların harmoniği.
- Boşluk görünen karakter: boşluk aralığında en az 2 tespitle görülen adlar (faces.json) ile altın `gorunen_karakterler` (yalnız kadro adları; KadroDisi/DisSes kodları hariç), mikro P/R/F1. (c): (b)'ye ek olarak diyalogdan kümeye aktarılan adlar. "Fotoğraflı" satırı yalnız kadro fotoğrafı olan karakterleri sayar.
- Altın girdili koşu: sistem transkripti/diarizasyonu yerine altın metin ve altın segment sınırları; konuşmacı kimliği gizli, her altın konuşmacıya anonim etiket (S0, S1...) verilir (yani kusursuz diarizasyon, ad yok).
- Eşik ayarı (#33): yalnız dev kliplerinde MATCH_SIM 0,30–0,55 x MATCH_MARGIN 0,02/0,05/0,10; amaç = (b) konuşmacı F1 ile (b) yüz F1 ortalaması. `faces.py` sabitleri aynı; `match_clusters`/`assign_all`'a varsayılanı değişmeyen iki isteğe bağlı parametre eklendi.

## Eşik sonucu
Amaç 0,30–0,35'te 0,423; 0,40–0,55'te 0,431 (marjdan bağımsız) ile düz. Eşitlikte yüksek değer seçildi: **MATCH_SIM=0,55, MATCH_MARGIN=0,10**. Bu klip kümesinde varsayılan (0,40/0,05) ile test sonuçları birebir aynı; yani ayar bir kazanım getirmiyor, yalnız 0,40 altının zararlı olduğunu gösteriyor. Alt eşiklerin ayrımı dev'in tek insan klibi (sivas_900) ve gümüş klip cd'ye dayanıyor.

## Ana tablo (insan; sivas_900 dev + sivas_3000 test + bavul test, 67 segment, 64 boşluk-karakter)
| Koşul | Kapsam | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|
| (a) diyalog | 0,43 | 0,24 | 0,10 | 0,15 |
| (b) kadro fotoğrafı | 0,48 | 0,31 | 0,15 | 0,20 |
| (c) birleşim | 0,79 | 0,19 | 0,15 | 0,17 |
| altın girdi (a) | 0,24 | 0,69 | 0,16 | 0,27 |
| altın girdi (c) | 0,57 | 0,29 | 0,16 | 0,21 |

Yalnız test insan (sivas_3000 4 + bavul 10 = 14 segment): (a)(b)(c) hiç doğru ad yok (kapsam 0); altın girdi (a)/(c) 1/14 doğru. Bu kadar küçük n ile test insan sonucu istatistik değil, yalnız betimleyicidir.

Boşluktaki görünen karakter (insan, 64 altın ad):
| Koşul | TP | FP | FN | Kesinlik | Duyarlılık | F1 | F1 (yalnız fotoğraflı karakterler) |
|---|---|---|---|---|---|---|---|
| (b) | 11 | 0 | 53 | 1,00 | 0,17 | 0,29 | 0,51 |
| (c) | 12 | 0 | 52 | 1,00 | 0,19 | 0,32 | 0,55 |

Test insan alt kümesinde (bavul) 26 altın ad var ve hiçbiri bulunamadı (fotoğraf yok). Sivas_3000'in boşluk karakterleri gümüş.

## Gümüş fark (gümüş VLM etiketi; 90 segment, 4 klip)
| Koşul | Kapsam | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|
| (a) | 0,43 | 0,74 | 0,32 | 0,45 |
| (b) | 0,63 | 0,84 | 0,53 | 0,65 |
| (c) | 0,64 | 0,84 | 0,54 | 0,66 |
| altın girdi (a) | 0,40 | 1,00 | 0,40 | 0,57 |
| altın girdi (c) | 0,70 | 1,00 | 0,70 | 0,82 |

Yüz (gümüş): (b) ve (c) 19 TP / 3 FP / 100 FN, kesinlik 0,86, duyarlılık 0,16, F1 0,27 (fotoğraflı karakterlerde 0,53). Test gümüş (45 segment): (c) F1 0,55; yüz F1 0,25. Gümüş, insana göre belirgin iyimser görünür; ancak bu fark ağırlıkla klip bileşimindendir (insan = sivas_900, gümüş = cd/teamul/yerdekiler/sivas_3000), etiket kalitesinden ayrıştırılamaz.

## Bulgular
1. Birleşim kapsamı artırır (0,48 -> 0,79) ama insan alt kümesinde kesinlik düşer (0,31 -> 0,19): yanlış kimlik fazladan kimlikten kötü olduğundan insan kümesinde (c) varsayılan olarak savunulamaz; gümüşte (c) ≈ (b).
2. Altın transkript/diarizasyon (a)'da kesinliği 0,24'ten 0,69'a (insan), 0,74'ten 1,00'a (gümüş) çıkarır; kapsam düşer. Yani ASR/diarizasyon hatası diyalog adlandırmasında yanlış ad üretiyor; altın girdide ad verilince hemen hep doğru.
3. Yüz kesinliği yüksek (insan 1,00, gümüş 0,86), duyarlılık düşük: karakterlerin çoğunun fotoğrafı yok veya küme adlanmıyor.

## Hata örnekleri ((c), seçilen eşik)
1. sivas_900, 10,0 sn "Ne oldu lan?": altın Öğretmen, sistem Aslan. Ekrandaki tek yüz dinleyen Aslan olduğundan aktif konuşmacı sezgisi öğretmenin SPEAKER_02'sini Aslan kümesine bağlıyor; birleşimde fotoğraf adı diyaloğa baskın. Aynı klipte öğretmenin 22 segmenti Aslan diye adlandırıldı.
2. sivas_3000, 131,9 sn "Bu ne lan, bu duman ne lan?": altın Baba, sistem Şahin. Baba'nın fotoğrafı yok; ad büyük olasılıkla yüz kümesi veya diyalog kanıtıyla fotoğraflı/adı geçen Şahin'e çekildi (neden kontrol edilmedi; fotoğrafsız karakter adlı karaktere kayıyor).
3. cd_1416, 26,7 sn "Baba ben Buraklara ders çalışmaya...": altın Duygu, sistem Emre. Olası neden: çok kişili sahnede kısa/çakışan repliklerde diarizasyon etiketi karışıyor (neden ayrıca doğrulanmadı).

## Sınırlılıklar
- İnsan alt kümesi çok küçük (67 segment) ve ağırlıkla tek klip (sivas_900, 53); klip bazında çıkarım yapılamaz, güven aralığı verilmedi.
- Yerdekiler ve bavul'da yüz adı yok: bu yapımlarda kadro fotoğrafı olmayan karakterler (Baba/Oğlu; Fatma/Anne/Baba) nedeniyle faces.json hiç ad üretmiyor. Bu klipler (b)'de ve yüz ölçümünde doğal olarak sıfır; (c)'de yalnız diyalog kalır.
- Yüz ölçümünün altın kümesi kadro adlarıyla sınırlı; DisSes/KadroDisi hariç. Boşluktaki ad için en az 2 tespit eşiği (MIN_DET) bu çalışmada seçildi, ayarlanmadı.
- Eşik taraması dev'de düz çıktı (0,40–0,55 aynı); seçilen eşik gerçek bir ayar kazancı değil.
- Gümüş etiketler Gemini 3.1 Pro çıktısıdır, insan doğrulamasından geçmedi; gümüş ve insan klip bileşimi farklı olduğundan fark doğrudan karşılaştırılamaz.
- Altın girdili koşuda "kusursuz diarizasyon" anonim etiketlerle verilir; konuşmacı sayısı bilgisi sızar (gerçek sistemde yok).
