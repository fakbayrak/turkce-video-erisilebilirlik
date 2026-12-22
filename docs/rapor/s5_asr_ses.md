# S5: ASR, konuşmacı ayrımı ve ses olayı ölçümü (#18, #16)

Betik: `scripts/eval_asr_sounds.py`; ham sonuç: `data/processed/asr_sounds_eval.json`. API çağrısı yok, tek koşu (deterministik).

**Uyarı:** 6 kliplik altın verinin büyük kısmı gümüş (Gemini 3.1 Pro). İnsan alt kümesi küçük: 66 segment / 192 kelime (çoğu Sivas 900; Bavul ve Sivas 3000'den birkaç segment). Güven aralığı verilmedi; sayılar yön göstericidir.

## 1. ASR (WhisperX, segment düzeyinde, altın segment_id ile eşleme)
Normalizasyon: `tr_lower` ile küçük harf, `[etiket]` ve noktalama silinir. WER kelime, CER karakter Levenshtein'i (jiwer kurulu değil, kendi uygulama). Halüsinasyon segmentleri WER dışı.

| Altın kaynağı | Segment | Kelime | WER | CER |
|---|---|---|---|---|
| İnsan (ana sonuç) | 66 | 192 | 0,141 | 0,075 |
| Gümüş (VLM) | 90 | 368 | 0,185 | 0,076 |
| Tümü | 156 | 560 | 0,170 | 0,076 |

Klip başına: Sivas 900 (insan) 0,137; Çocuklar Duymasın (gümüş) 0,143; Sivas 3000 insan 0,143 / gümüş 0,109; Bavul (insan) 0,177; Teamül (gümüş) 0,323; Yerdekiler 2 gümüş segmentte 0,0. Tüm klip tablosu JSON'da.

Halüsinasyon: yalnız Yerdekiler'de 4/6 segment (%66,7); diğer 5 klipte 0.

## 2. Konuşmacı ayrımı
Tanım: klip başına altın konuşmacı adı ile SPEAKER_xx arasında süre ağırlıklı çakışma matrisi üzerinde Macar eşlemesi (bire bir); segment doğruluğu = eşlenen etiketi altın adla aynı olan segment oranı. Süre ağırlıklı doğruluk da verilir. Tam DER değil (örtüşen konuşma, sınır hatası, kaçırılan konuşma yok sayılır).

| Klip | Kaynak | Seg. doğr. | Süre doğr. | Altın / sistem konuşmacı |
|---|---|---|---|---|
| Sivas 900 | insan | 0,906 | 0,972 | 5 / 4 |
| Çocuklar Duymasın | gümüş | 0,791 | 0,823 | 5 / 4 |
| Yerdekiler | gümüş (2 seg.) | 1,0 | 1,0 | 2 / 2 |
| Sivas 3000 | insan 0,0 (7), gümüş 0,438 (16) | 0,304 | 0,467 | 7 / 1 |
| Bavul | insan | 0,900 | 0,934 | 2 / 3 |
| Teamül | gümüş | 0,483 | 0,712 | 2 / 3 |

Sivas 3000'de sistem tek konuşmacı bulmuş (kümeleme çökmesi); Teamül'de fazla bölme/birleştirme var.

## 3. Ses olayları (AST; IoU >= 0,3 veya merkez içeride, etikete göre eşleme)
Önemli sınırlama: `data/interim/*.sounds.json` yalnız varsayılan eşiği geçen olayları tutar. Bu yüzden "eşik taraması", olay skoruna **taban** koymakla (yalnızca yükseltme yönünde) yapıldı; `audio_events.py` eşikleri düşürülüp AST yeniden koşulmadı. `diger:*` altın etiketleri (AST beyaz listesi dışı) puanlamadan çıkarıldı ve sayıldı.

Dev taraması (3 klip, 12 altın olay): taban 0 -> F1 0,095; **0,35 -> 0,100**; 0,40 ve üstü -> 0 (tp 0). Seçilen taban: 0,35 (fark bir olay; yani eşik ayırt edici değil, kanıt zayıf). Mevcut `WHITELIST` eşikleri korunmalı; değişiklik önerilmiyor.

Test (3 klip, 11 puanlanan altın olay; 5 `diger:*` hariç):

| | TP | FP | FN | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|---|---|
| Taban 0,35 (= varsayılan, test olayları aynı) | 3 | 14 | 8 | 0,176 | 0,273 | 0,214 |
| Yalnız insan etiketli altın (3 olay) | 2 | 15 | 1 | 0,118 | 0,667 | 0,200 |

Etiket başına (test): kapı F1 0,67 (tp 2, fp 2); köpek havlıyor 1,0 (tp 1); müzik 0 (12 FP, altın müzik yok); bağırma 0 (4 FN), ayak sesleri 0 (2 FN), rüzgâr 0 (1 FN), telefon çalıyor 0 (1 FN).

## 4. Hata örnekleri
1. ASR, Teamül seg. 2: altın "Eskiler alıyorum, hurdalar alıyorum!" / sistem "Emin oluyor, eski alıyor, onur alıyor!" (6 hata; sokak satıcısı bağırması, gürültü).
2. ASR, Sivas 900 seg. 52: altın "Hindistan cevizleri nerede kardeş?" / sistem "İnsan gözlerini arttır." (tamamen farklı duyma).
3. Ses, test: 12 yanlış "müzik" tespiti, altın müzik yok (altın "müzik" etiketi hiç kullanılmamış ya da fon müziği eşiği düşük); konuşma-içi bağırma ise 4 kez kaçırıldı.

## 5. Sınırlılıklar
- İnsan altın kısmı küçük, çoğu tek klip; gümüş altın VLM düzeltmesi olduğundan WER'i Whisper'ın VLM'e benzemesiyle şişirebilir/azaltabilir.
- WER segment eşlemeli (altın segmentler Whisper segmentinden türediği için zaman kaymasız); kaçırılan konuşma ölçülmez.
- Ses kümesi çok küçük (dev 12, test 11 olay); F1 aralığı çok geniş, eşik seçimi anlamlı değil.
- Eşik taraması aşağı yönde yapılamadı (AST skorları kaydedilmemiş).
