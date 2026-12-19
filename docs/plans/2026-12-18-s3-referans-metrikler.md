# S3 Referans Metrikleri ve Korelasyon Analizi (#28, #29, #30)

Onay: Faruk, 2026-12-18.

## Kararlar
- Referans veri: `data/annotations/s3_referans_faruk.xlsx` (12 boşluk: Bavul 8, Sivas 4). `bavul #10` Faruk tarafından kısaltıldı; diğer küçük hece aşımları ve diyalogda geçen `"Ayşe"` adı olduğu gibi korunur (raporda yöntem notu olarak belirtilir).
- Kapsam: SRL F1 (insan referansına karşı) + #29 karşılaştırma metrikleri (BLEU, chrF, BERTScore) + #30 AS4 (36 satırda otomatik metrikler ile uzman Doğruluk/Önem/Anlaşılırlık puanları arasındaki Spearman korelasyonları).
- Ek paket kurulmaz: `.xlsx` okuma stdlib (`zipfile` + `xml.etree.ElementTree`) ile; BLEU/chrF `nltk`, BERTScore `transformers` (BERTurk), Spearman `scipy.stats.spearmanr` ile hesaplanır.

## Adımlar
- [x] 1. Güncellenen `s3_referans_faruk.xlsx` içeriğini ve mevcut kod/test yapısını doğrula.
- [x] 2. `scripts/srl_score.py` içine `.xlsx` insan referansı okuma ve boşluk bazlı SRL F1 çıktısı ekle; S0/S1/S2 için çalıştır (`data/processed/srl_score_human.json`).
- [x] 3. #29 (BLEU, chrF, BERTScore) ve #30 (Spearman korelasyonları: SRL F1, BLEU, chrF, BERTScore, LLM-hakem, görsel kesinlik vs. insan puanları) modül/betiğini (`src/tvacc/ref_metrics.py`, `scripts/s3_ref_ve_korelasyon.py`) ve birim testlerini (`tests/test_ref_metrics.py`) yaz, çalıştır (`data/processed/s3_ref_ve_korelasyon.json`).
- [x] 4. Testleri (`pytest`, 74/74) çalıştır ve `inceleme` alt-ajanıyla doğrulama yap (5 kenar durumu sertleştirildi).
- [x] 5. Sonuçları `docs/rapor/s3_insan_degerlendirme.md` ve `docs/plans/2026-12-08-s3.md` dosyalarına işle.
