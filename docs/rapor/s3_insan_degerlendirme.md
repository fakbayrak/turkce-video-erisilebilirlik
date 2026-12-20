# İnsan değerlendirmesi ve sistem karşılaştırması (S3)

## Yöntem

Kalitesi farklı üç sesli betimleme sistemi, üç test klibinde (Bavul, Sivas, Teamül) karşılaştırıldı. Sistemler şunlardır: **Taban** (tek aşamalı betimleme, Qwen), **Ara** (kare günlüğü ve DeepSeek yazar) ve **Güncel** (sık video günlüğü, önem sıralaması ve Gemini yazar). Üç klipte toplam 76 konuşma boşluğu vardır; her boşluk üç sistemden betimlendiği için 76 × 3 = 228 satır elde edildi. Satırlar sistem adı gizlenip karıştırılarak puanlayıcıya sunuldu. Test kliplerinde puanlamaya bakılarak sistem ayarı yapılmadı.

Her satır üç boyutta 1–5 ölçeğinde puanlandı: **Doğruluk**, **Önem** (boşlukta söylenmesi gereken şeyin seçilmesi) ve **Anlaşılırlık** (yalnız dil ve açıklık). Bunlara boşluk başına bir **En iyi** seçimi (A/B/C) eklendi. Zamanlama başlangıçta dördüncü boyuttu; ön denemede her satırda 5 verildiği, yani sistemleri ayırt etmediği görüldü ve boyut insan rubriğinden çıkarıldı. Zamanlama otomatik olarak ölçülmektedir.

Puanlayıcılar arası uyuşma Krippendorff α (sıralı) ile ölçüldü; kabul eşiği 0,67 alındı. 21 satırlık ön denemeden sonra iki kural netleştirildi: tamamen yanlış cümlede Önem 1 verilir, Anlaşılırlık yalnız dil ve açıklığı değerlendirir. Rubrik ve puanlama kılavuzu bu doğrultuda güncellendi. İkinci bir ön deneme yapılmadı.

## İnsan puanlaması ve uyuşma

Planda tüm satırların uzman puanlayıcı (Faruk) tarafından puanlanması öngörülmüştü. Zaman kısıtı nedeniyle puanlama 36 satırda (12 boşluk: Bavul 8, Sivas 4) durdu; Teamül klibi insan puanı almadı. İkinci puanlayıcı Bavul klibinden 24 satırı (8 boşluk) puanladı. Çelişkide uzmanın puanı esas alındı; ikinci puanlayıcı yalnız α için kullanıldı.

| Boyut | Ön deneme α (21 satır) | Asıl α (24 satır) |
|---|---|---|
| Doğruluk | 0,67 | 0,53 |
| Önem | 0,31 | 0,52 |
| Anlaşılırlık | −0,01 | 0,30 |
| En iyi | 0,76 | 0,43 (8 boşluk) |

Asıl puanlamada hiçbir boyut 0,67 eşiğine ulaşmadı; insanlar arası uyuşma orta ila düşüktür. Ön denemedeki En iyi ve Doğruluk değerleri eşikte veya üzerindeydi, ancak ön deneme ile asıl puanlama farklı satırlara ve rubrik sürümüne dayandığından değerler doğrudan karşılaştırılmamalıdır. Bu nedenle aşağıdaki sistem karşılaştırması kesin bir sıralama değil, yönlendirici bir bulgu olarak okunmalıdır.

## Sistem karşılaştırması

Ana kanıt, uzman puanlayıcının 36 satırıdır (her sistem için 12 satır).

| Sistem | Doğruluk | Önem | Anlaşılırlık | En iyi seçilme (12 boşluk) |
|---|---|---|---|---|
| Taban | 3,83 | 3,25 | 3,67 | 3 |
| Ara | 4,33 | 3,58 | 3,33 | 5 |
| Güncel | 3,75 | 3,25 | 2,67 | 4 |

Klip bazında (Bavul, 8 satır / Sivas, 4 satır):

| Sistem | Doğruluk (B / S) | Önem (B / S) | Anlaşılırlık (B / S) |
|---|---|---|---|
| Taban | 3,50 / 4,50 | 2,88 / 4,00 | 3,38 / 4,25 |
| Ara | 4,25 / 4,50 | 3,50 / 3,75 | 3,25 / 3,50 |
| Güncel | 3,88 / 3,50 | 3,38 / 3,00 | 2,88 / 2,25 |

Beklenenin aksine en gelişmiş sistem (Güncel) bu örneklemde üstünlük göstermedi: Ara sistem Doğruluk, Önem ve En iyi seçiminde önde, Güncel sistem ise Anlaşılırlıkta en düşüktür. Örneklem 12 boşlukla sınırlı ve uyuşma düşük olduğundan, sistemler arasındaki farkların (çoğu 0,5 puan civarı) anlamlı olduğu söylenemez. Nedenlerin (ör. Güncel sistemin daha uzun veya yoğun cümleler üretmesi) araştırılması gerekir.

### Otomatik metrikler

| Ölçüt | Taban | Ara | Güncel |
|---|---|---|---|
| Zamanlama: yerleşen betimleme / 76 boşluk | 76 | 66 | 73 |
| Zamanlama: konuşmayla çakışma | 0 | 0 | 0 |
| Olay yakalama (3 klip ort.)† | 0,64 | 0,60 | 0,60 |
| Önemli olay yakalama (3 klip ort.)† | 0,70 | 0,68 | 0,71 |
| Görsel kesinlik (destek / (destek + çelişen))‡ | 0,79 | 0,81 | 0,71 |
| SRL F1 (12 boşluk, insan referansına karşı)§ | 0,08 | 0,14 | 0,17 |
| BLEU-4 (12 boşluk, insan referansına karşı)§ | 0,01 | 0,01 | 0,01 |
| chrF3 (12 boşluk, insan referansına karşı)§ | 0,23 | 0,21 | 0,19 |
| BERTScore F1 (BERTurk, 12 boşluk)§ | 0,59 | 0,61 | 0,60 |

† Referans olay listeleri (71 olay) henüz insan onayından geçmemiş taslaklardır; hakem DeepSeek, tek koşu. Yerleşme, ücretsiz Edge TTS sesiyle hesaplanmıştır; boşluğa sığmayan betimleme yerleşmez ve olay yakalamaya katkı vermez. Sistemler arası farklar (≤0,04) gürültü düzeyindedir.

‡ Her betimleme iddialara ayrılıp boşluğun karelerine karşı Claude (Sonnet) hakemiyle denetlendi; Claude hiçbir sistemin üreticisi değildir. 3 klip toplamı: Taban 199 destek / 53 çelişen / 72 belirsiz, Ara 149 / 36 / 45, Güncel 130 / 52 / 61. Tek koşu; Taban–Ara farkı gürültü içinde, Güncel'in düşüklüğü daha belirgindir. Çelişen iddialar videoyla elle doğrulanmamıştır.

§ İnsan referansları uzman puanlayıcının puanladığı 12 boşluk (Bavul 8, Sivas 4) için yazılmıştır; bilgi kaybını önlemek amacıyla bazı kısa boşluklarda hece sınırı esnetilmiş ve bir boşlukta (`sivas_3000 #1`) sahne diyaloğunda geçen karakter adı (*"Ayşe"*) kullanılmıştır. SRL P/R ayrıntısı: Taban 0,07 / 0,10, Ara 0,14 / 0,14, Güncel 0,19 / 0,15. Bavul klibinde (8 boşluk) SRL F1 sırasıyla 0,11 / 0,18 / 0,21 iken Sivas klibinde (4 boşluk) üç sistem de 0,00 almıştır; mevcut SRL metriğinin karakter 3-gram yüklem eşlemesi (`≥ 0,50`) eşanlamlı fiilleri (*uzanmak*–*yatmak*, *kaymak*–*kayıp gitmek*, *yerleştirmek*–*koymak*) ve henüz karakter adlandırma (M1) uygulanmadığından özel ad ile görünüş ifadesini (*Ayşe*–*çocuk*) eşleyememektedir. Kelime düzeyindeki BLEU-4 (derlem: 0,007 / 0,007 / 0,009; tümce ort.: 0,025 / 0,029 / 0,033) sondan eklemeli kısa Türkçe cümlelerde çökerken, BERTScore F1 (`dbmdz/bert-base-turkish-cased`, 9. katman) insan puanlarıyla paralel biçimde Ara sistemi (0,61) önde göstermekte, geri çağırma ağırlıklı chrF3 ($\beta=3$, tümce makro-ortalaması) ise daha uzun betimleme üreten Taban sistemi (0,23) ödüllendirmektedir.

## LLM-hakem bulgusu

Gemini (video gören), Qwen-VL (kare gören) ve Claude 228 satırın tamamını aynı rubrikle puanladı; dördüncü hakem GLM-4.6V servis yoğunluğu nedeniyle (HTTP 429) hiç yanıt vermedi. Gemini, Güncel sistemin yazar modeli olduğundan öz-tercih yanlılığı riski taşır.

| Boyut | Gemini | Qwen | Claude | Ortalama |
|---|---|---|---|---|
| Doğruluk | 0,42 | 0,10 | 0,33 | 0,35 |
| Önem | 0,38 | 0,27 | 0,42 | 0,46 |
| Anlaşılırlık | −0,50 | −0,31 | 0,15 | −0,15 |
| En iyi | −0,06 | −0,29 | −0,12 | — |

Değerler uzman puanlayıcı ile hakem arasındaki α'dır (36 satır; En iyi için 12 boşluk). Ortalama sütunu, üç hakemin satır başına ortalama puanı ile uzman arasındaki α'dır (α'ların ortalaması değil). Hakemler arası α 0,12–0,23 aralığındadır. Hakemler Anlaşılırlığa yaklaşık 4–4,9 arası puan vererek sistemleri ayırt etmemiştir; uzman ise ölçeğin tamamını kullanmıştır. Hiçbir boyut 0,67 eşiğine yaklaşmadığı için **LLM paneli sistem karşılaştırmasında kullanılmadı**; bu, LLM-hakem yaklaşımının bu görevde güvenilir olmadığına dair olumsuz bir bulgu olarak raporlanır.

## Otomatik metriklerin insan puanlarıyla korelasyonu (AS4)

Uzmanın puanladığı 36 satırda (12 boşluk × 3 sistem) satır düzeyindeki otomatik metrikler ile insan puanları arasındaki Spearman sıra korelasyonları ($\rho$) aşağıdadır:

| Otomatik metrik | Doğruluk ($\rho$) | Önem ($\rho$) | Anlaşılırlık ($\rho$) | Doğruluk+Önem ort. ($\rho$) |
|---|---|---|---|---|
| SRL F1 | +0,19 ($p=0,28$) | +0,33 ($p=0,05$) | +0,26 ($p=0,12$) | +0,31 ($p=0,06$) |
| SRL R | +0,19 ($p=0,27$) | +0,34 ($p=0,04$) | +0,29 ($p=0,09$) | +0,32 ($p=0,06$) |
| BLEU-4 (tümce) | +0,01 ($p=0,98$) | +0,23 ($p=0,17$) | +0,12 ($p=0,47$) | +0,12 ($p=0,47$) |
| chrF3 (tümce) | +0,21 ($p=0,23$) | **+0,54** ($p<0,01$) | **+0,60** ($p<0,01$) | **+0,41** ($p=0,01$) |
| BERTScore F1 | +0,08 ($p=0,63$) | +0,37 ($p=0,03$) | +0,33 ($p=0,05$) | +0,26 ($p=0,12$) |
| BERTScore R | +0,17 ($p=0,32$) | **+0,42** ($p=0,01$) | **+0,56** ($p<0,01$) | +0,34 ($p=0,04$) |
| Görsel kesinlik (Claude, $n=35$) | +0,04 ($p=0,84$) | +0,21 ($p=0,22$) | +0,19 ($p=0,29$) | +0,13 ($p=0,47$) |
| LLM-hakem Gemini (ilgili boyut) | **+0,42** ($p=0,01$) | +0,39 ($p=0,02$) | +0,03 ($p=0,88$) | +0,41 ($p=0,01$) |
| LLM-hakem Claude (ilgili boyut) | **+0,43** ($p=0,01$) | +0,40 ($p=0,02$) | **+0,45** ($p=0,01$) | **+0,43** ($p=0,01$) |
| LLM-hakem 3'lü ort. (ilgili boyut) | **+0,47** ($p<0,01$) | **+0,42** ($p=0,01$) | — | **+0,44** ($p=0,01$) |

Tablodan üç temel bulgu çıkmaktadır:
1. **Referans metrikleri Önem'i yakalarken Doğruluk'u yakalayamamaktadır:** chrF3 ($\rho = +0,54$), BERTScore R/F1 ($+0,42 / +0,37$) ve SRL R/F1 ($+0,34 / +0,33$) boşlukta anlatılması gereken içeriğin seçimiyle (Önem) anlamlı pozitif ilişki gösterirken, hiçbir referans tabanlı metin metriği Doğruluk ile anlamlı korelasyona ulaşmamıştır ($\rho \le 0,21$). Tek bir insan referansı sahnedeki doğru görsel ayrıntılardan yalnızca birini seçtiğinden, referansta yazmayan ancak videoda doğru olan betimlemeler referans metriklerinde düşük puan almaktadır.
2. **SRL metriğinin sözcüksel darboğazı:** SRL F1 sistem düzeyinde anlamlı bir ayrım üretse de (0,08 / 0,14 / 0,17), karakter n-gram tabanlı yüklem eşiği eşanlamlı fiilleri kaçırdığı için satır düzeyinde chrF3 ve BERTScore'un gerisinde kalmıştır. Yüklem ve rol eşlemesinin sözcük/bağlam gömmeleriyle yumuşatılması doğrudan iyileştirme alanıdır.
3. **Doğruluk sıralamasında görsel hakem üstünlüğü:** LLM hakemleri mutlak ölçek kalibrasyonunda (Krippendorff α) yetersiz kalsa da, görseli inceleyen hakemlerin Doğruluk sıralaması insan Doğruluk puanıyla en yüksek korelasyonu vermiştir (3'lü ortalama $\rho = +0,47$). İddia bazlı görsel kesinlik ise satır başına 1–4 iddia düştüğünden tekil satır düzeyinde kesikli kalmakta ($\rho = +0,04$) ve yalnızca sistem/klip toplamında anlamlı olmaktadır.

### Ön kayıtlı SRL V2 gömme deneyi ve bağımsız teyit kümesi (21 satır)

Karakter 3-gram yüklem eşlemesindeki eşanlamlı fiil kaybını gidermek amacıyla ön kayıtlı bir V2 deneyi yürütüldü (`docs/plans/2026-12-19-srl-metrik-v2.md`): `paraphrase-multilingual-MiniLM-L12-v2` gömmeleri, test sızıntısını önlemek için **yalnız dev kliplerinden** (32 cümle, 22 benzersiz fiil, 231 çift) hesaplanan taban benzerliğine ($b_{\text{base}} = 0,5735$) göre `max(0, (cos − b) / (1 − b))` biçiminde yeniden ölçeklendi ve eşiksiz sürekli puan olarak uygulandı (V1: yalnız yüklem gömmeli; V2: yüklem + roller gömmeli; V0: mevcut karakter 3-gram). Deney önce 12 boşlukluk ana kümede (36 satır), ardından ön denemedeki 7 ayrı boşluktan (Bavul #17–18, Sivas #23–24, Teamül #11, #15, #24) oluşan bağımsız 21 satırlık kümede koşuldu.

| Küme / Metrik | Doğruluk ($\rho$) | Önem ($\rho$) | Doğ.+Önem ($\rho$) | Kısmi $\rho$ (`chrF3` sabit, Önem / D+Ö) | Sistem sırası (insan D+Ö) |
|---|---|---|---|---|---|
| **Ana küme ($n=36$, 12 boşluk)** | | | | | İnsan: `S1 > S0 > S2` |
| V0 (karakter 3-gram) | +0,19 ($p=0,28$) | +0,33 ($p=0,05$) | +0,31 ($p=0,06$) | +0,18 ($p=0,29$) / +0,20 ($p=0,25$) | `S2 > S1 > S0` |
| V2 (paraphrase gömme) | +0,10 ($p=0,55$) | +0,19 ($p=0,28$) | +0,15 ($p=0,38$) | −0,03 ($p=0,86$) / −0,01 ($p=0,96$) | `S2 > S1 > S0` |
| chrF3 / BERTScore F1 | +0,21 / +0,08 | +0,54 / +0,37 | +0,41 / +0,26 | — / — | `S0>S1>S2` / `S1>S2>S0` |
| **Bağımsız teyit ($n=21$, 7 boşluk)†** | | | | | İnsan: `S2 > S1 > S0` |
| V0 (karakter 3-gram) | **+0,59** ($p<0,01$) | **+0,71** ($p<0,01$) | **+0,80** ($p<0,01$) | **+0,50** ($p=0,03$) / **+0,71** ($p<0,01$) | **`S2 > S1 > S0`** |
| V2 (paraphrase gömme) | **+0,60** ($p<0,01$) | **+0,71** ($p<0,01$) | **+0,81** ($p<0,01$) | **+0,53** ($p=0,02$) / **+0,72** ($p<0,01$) | **`S2 > S1 > S0`** |
| chrF3 / BERTScore F1 | +0,26 / +0,37 | +0,62 / +0,21 | +0,54 / +0,37 | — / — | `S0>S1>S2` / `S2>S1>S0` |
| **Birleşik keşifsel ($n=57$, 19 boşluk)†** | | | | | İnsan: `S1 > S2 > S0` |
| V0 (karakter 3-gram) | **+0,33** ($p=0,01$) | **+0,53** ($p<0,01$) | **+0,51** ($p<0,01$) | **+0,33** ($p=0,01$) / **+0,38** ($p<0,01$) | `S2 > S1 > S0` |
| V2 (paraphrase gömme) | +0,31 ($p=0,02$) | +0,47 ($p<0,01$) | +0,47 ($p<0,01$) | +0,29 ($p=0,03$) / +0,34 ($p=0,01$) | `S2 > S1 > S0` |
| chrF3 / BERTScore F1 | +0,19 / +0,18 | +0,56 / +0,32 | +0,42 / +0,30 | — / −0,01 ($p=0,93$) & +0,07 ($p=0,60$) | `S0>S1>S2` / `S2>S1>S0` |

† Bağımsız teyit kümesindeki 21 insan puanı ön deneme sürümündeki eski rubrikle verilmiştir ("tamamen yanlış cümlede Önem 1" kuralı henüz yoktu; 21 satırın 3'ünde Doğruluk=1 iken Önem>1'dir). Bu nedenle ana ve ön deneme kümeleri ayrı raporlanır; 57 satırlık birleşik tablo yalnızca keşifseldir. Ön denemedeki `teamul #15` ve `#24` boşluklarının görsel olarak gereksiz olduğu uzman tarafından not edilmiş olup bu iki boşluk çıkarıldığında da ($n=15$) V0'ın Doğruluk+Önem korelasyonu yüksek kalmaktadır ($\rho = +0,77$, $p=0,001$; chrF3 $+0,36$, BERTScore $+0,57$).

Bu deneyden iki net karar çıkmıştır:
1. **V2 reddedilir, V0 (karakter 3-gram) korunur:** Boşluk düzeyinde kümelemeli %95 bootstrap güven aralıkları ($B=10\,000$), V2'nin V0'a üstünlük sağlamadığını göstermiştir — ana kümede $\Delta\rho_{\text{Önem}} = -0,145$ (`[-0,483, +0,178]`), ön denemede $\Delta\rho_{\text{Önem}} = +0,004$ (`[-0,181, +0,148]`). Çok dilli paraphrase modeli bağlamdan koparılmış tekil Türkçe mastar fiillerde sahte yüksek benzerlikler üretmektedir (ör. `yatmak`–`kaymak` kozinüs $0,915 >$ `yatmak`–`uzanmak` $0,893$).
2. **SRL V0 yüzeysel metriklerin ötesinde anlamlı bilgi taşımaktadır:** Bağımsız 21 satırda V0, hem Önem ($\rho = +0,71$) hem Doğruluk+Önem ($\rho = +0,80$) boyutlarında chrF3 ($+0,62 / +0,54$), BERTScore ($+0,21 / +0,37$) ve BLEU-4'ü ($-0,08 / +0,01$) açık farkla geçmiş ve `chrF3` sabit tutulduğunda istatistiksel olarak anlamlı kısmi korelasyon vermiştir ($+0,50$, $p=0,025$ / $+0,71$, $p<0,001$). 57 satırlık birleşik keşifsel analizde de `chrF3` kontrol edildiğinde BERTScore F1 sıfır ek bilgi taşırken ($+0,07$, $p=0,60$), V0 SRL anlamlı ek sinyal üretmeye devam etmektedir ($+0,38$, $p=0,004$). Bununla birlikte iki küme arasındaki yüksek varyans (ana kümede $+0,33$, ön denemede $+0,71$) ve küçük örneklem nedeniyle SRL F1 tek başına değil, görsel kesinlik (halüsinasyon) ve chrF3/BERTScore ile birlikte tamamlayıcı bir yapısal kapsam metriği olarak kullanılmalıdır.

### İkinci insan referansı, insan–insan tavanı (#21) ve çoklu-referans değerlendirmesi

Aynı 19 boşluk için ikinci puanlayıcıdan bağımsız referans sesli betimlemeler toplandı (`data/annotations/s3_referans_puanlayici2.xlsx`; `teamul #15` için 2. puanlayıcı da bağımsız olarak *"1 snlik sahne betimliycek bişi bulamadım"* notunu düşmüş ve bu satır `(boş)` kabul edilmiştir).

**İnsan–insan tavanı (Faruk ↔ P2):**

| Dilim | Boşluk | SRL V0 F1 | BLEU-4 (derlem ort.) | chrF3 (iki yön ort.) | BERTScore F1 |
|---|---:|---:|---:|---:|---:|
| Ana küme | 12 | **0,353** | 0,056 | 0,404 | 0,675 |
| Ön deneme (tümü / `#15` hariç) | 7 / 6 | **0,580** / 0,603 | 0,132 / 0,145 | 0,471 / 0,549 | 0,670 / 0,782 |
| Birleşik (tümü / `#15` hariç) | 19 / 18 | **0,437** / 0,443 | 0,080 / 0,083 | 0,428 / 0,452 | 0,673 / 0,711 |

İki insan arasındaki SRL F1 tavanı `0,35–0,60` (genel `0,44`), BLEU-4 tavanı ise yalnızca `0,08`'dir. Bu tavan, tek doğru yanıt bulunmayan Türkçe sesli betimlemede Güncel sistemin aldığı `0,17–0,35` (çoklu-referansta `0,19–0,37`) SRL F1 puanlarının düşük değil, **insan tavanının yaklaşık %50–65'i** bandında olduğunu göstermektedir.

**Bağımsız referans (`tek_p2`) ve çoklu-referans (`coklu_max`) Spearman korelasyonları (uzman puanlarıyla):**

| Dilim / Referans modu | SRL V0 F1 (Önem / D+Ö) | chrF3 (Önem / D+Ö) | BERTScore F1 (Önem / D+Ö) | BLEU-4 (Önem / D+Ö) | SRL V0 kısmi $\rho$ (`chrF3` sabit, Önem / D+Ö) |
|---|---|---|---|---|---|
| **Ana ($n=36$)** — `tek_faruk` | +0,33 / +0,31 | +0,54 / +0,41 | +0,37 / +0,26 | +0,23 / +0,12 | +0,18 ($p=0,29$) / +0,20 ($p=0,25$) |
| **Ana ($n=36$)** — `tek_p2` (bağımsız) | **+0,50** / **+0,44** | +0,41 / +0,32 | +0,37 / +0,30 | +0,24 / +0,22 | **+0,34** ($p=0,04$) / +0,33 ($p=0,06$) |
| **Ana ($n=36$)** — `coklu_max` | **+0,42** / **+0,39** | +0,41 / +0,29 | +0,34 / +0,27 | +0,09 / +0,06 | +0,25 ($p=0,14$) / +0,29 ($p=0,10$) |
| **Ön deneme ($n=21$)** — `tek_p2` | +0,38 / +0,53 | +0,46 / +0,56 | +0,30 / +0,54 | +0,31 / +0,37 | +0,17 ($p=0,46$) / +0,33 ($p=0,16$) |
| **Ön deneme ($n=21$)** — `coklu_max` | **+0,55** / **+0,74** | +0,44 / +0,49 | +0,05 / +0,31 | −0,05 / −0,06 | +0,42 ($p=0,06$) / **+0,66** ($p<0,01$) |
| **Birleşik ($n=57$)** — `tek_p2` | **+0,46** / **+0,44** | +0,45 / +0,39 | +0,37 / +0,39 | +0,28 / +0,25 | +0,25 ($p=0,07$) / **+0,27** ($p=0,04$) |
| **Birleşik ($n=57$)** — `coklu_max` | **+0,49** / **+0,49** | +0,44 / +0,33 | +0,25 / +0,28 | +0,07 / +0,03 | **+0,31** ($p=0,02$) / **+0,40** ($p<0,01$) |

Bu karşılaştırma kritik bir yöntem sorusunu yanıtlamaktadır: **öz-referans yanlılığı**. Puanları veren uzmandan tamamen farklı bir kişinin yazdığı referansa (`tek_p2`) geçildiğinde yüzeysel **chrF3** her dilimde düşerken (birleşik Önem $+0,56 \to +0,45$, D+Ö $+0,42 \to +0,39$), **SRL V0 F1** ana kümede sıçramış ($+0,33 \to +0,50$) ve hem bağımsız `tek_p2` hem de `coklu_max` altında tüm karşılaştırma metriklerini (`chrF3`, `BERTScore`, `BLEU-4`) geride bırakmıştır. Buna karşılık `coklu_max − tek_faruk` farkı boşluk kümelemeli %95 bootstrap güven aralıklarında sıfırı kesmektedir (ana Önem $\Delta\rho = +0,088$ `[0,000, +0,256]`, birleşik D+Ö $\Delta\rho = -0,018$ `[-0,163, +0,104]`). Tüm dilim ve modlarda `chrF3` sabit tutulduğunda **BLEU-4 ve BERTScore F1 anlamsız** kalırken, **SRL V0 F1** birleşik dilimde hem `tek_faruk` (`+0,38`, $p=0,004$), hem `tek_p2` (`+0,27`, $p=0,042$), hem `coklu_max` (`+0,40`, $p=0,003$) altında anlamlı ek yapısal sinyal üretmektedir.

## Sınırlılıklar

- Uzman puanı ve insan referansları ana kümede 12 boşluğa (36 satır), bağımsız ön denemede 7 boşluğa (21 satır, eski rubrik) dayanır; satırlar boşluk içinde kümelendiğinden korelasyon $p$-değerleri (bootstrap dışındakiler) yönlendiricidir.
- Boşluk tespitçisi $\ge 1$ sn tüm sessizliklere aday açtığından `teamul #15` ve `#24` gibi kayda değer görsel eylem içermeyen aralıklarda da gereksiz betimleme üretilmiştir; betimleme atlama (salience) kapısı M2/sonraki aşamada ele alınmalıdır.
- Esas puanlayıcı tektir; ikinci puanlayıcı yalnızca Bavul'un 8 boşluğunu puanlamıştır ve uyuşma eşiğin altındadır.
- Ön deneme sonrası rubrik değiştiği için ön deneme ve asıl α değerleri aynı ölçüme dayanmaz.
- Gemini paneli tek koşuyla elde edilmiştir; GLM çalışmamıştır.
- Sistem adları puanlama sırasında gizliydi, ancak puanlayıcı betimleme üslubundan sistemi tahmin etmiş olabilir.
