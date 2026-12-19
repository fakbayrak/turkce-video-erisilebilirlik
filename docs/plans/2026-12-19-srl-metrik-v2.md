# SRL Metriği V2 Deneyi (Ön Kayıtlı) — 2026-12-19

Onay: Faruk, 2026-12-19 (7 ön deneme referansı dahil).

## Ön Kayıt (Test Sonuçlarına Bakmadan Sabitlenen Tasarım)
- **Model:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (yerel önbellekte mevcut; anizotropi yaşayan ham BERTurk yerine).
- **Taban yeniden ölçekleme:** `sim_scaled(a, b) = max(0.0, (cos(a, b) - b_base) / (1.0 - b_base))` (özdeş metin = `1.0`, eşik kesmesi yok, sürekli puan).
  - `b_base`, **yalnız dev kliplerindeki** (`sivas_bzOjtoGhtqM_900`, `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180`) rastgele (farklı) yüklem çiftlerinin ortalama kozinüs benzerliğidir. Test verisinden hiçbir parametre öğrenilmez.
- **Varyantlar:**
  - **V0 (taban):** Mevcut `srl_metric.py` (karakter 3-gram, `YUKLEM_ESIK = 0.5`).
  - **V1 (ablasyon):** Yalnız yüklem benzerliği yeniden ölçeklenmiş gömmeyle; roller karakter 3-gram.
  - **V2 (ana aday):** Hem yüklem hem roller yeniden ölçeklenmiş gömmeyle. Olumsuzluk kuralı (`olumsuz` farkı → 0) ve çerçeve formülü `ps * (0.5 + 0.5 * ort)` değişmez.
- **Başarı Ölçütleri:**
  - **Ana ölçüt:** Önem ve Doğruluk+Önem ortalaması ile Spearman $\rho$.
  - **Kabul:** V2, BERTScore F1'i ($\rho = 0,37$) yakalar **ve** V2 − V0 farkının boşluk düzeyinde (kümelemeli) %95 bootstrap güven aralığının alt sınırı `> 0` olur.
  - **Güçlü başarı:** V2, chrF3'ü ($\rho = 0,54$) geçer.
  - **Katkı testi:** chrF3 sabit tutulduğunda V2'nin kısmi Spearman korelasyonu anlamlı mı?
  - **Sistem sıralaması:** V2'nin S0/S1/S2 sıralaması insan sıralamasıyla (Ara önde) uyuşuyor mu?
  - **Bağımsız teyit kümesi:** Ön denemedeki 7 ayrı boşluk (21 satır, `data/annotations/s3_referans_ondeneme_faruk.xlsx`). (Not: ön deneme eski rubrikle puanlandı; "yanlış cümlede Önem 1" kuralı yoktu, raporda belirtilir.)

## Adımlar
- [x] 1. Dev klipleri SRL verisi ve ön deneme 7 boşluğunun zaman/hece bilgilerini doğrula.
- [x] 2. `data/annotations/s3_referans_ondeneme_faruk.xlsx` şablonunu hazırla (`scripts/s3_referans_sablon.py`, aktif sekme `Referans`).
- [x] 3. `src/tvacc/srl_metric.py` içine takılabilir benzerlik fonksiyonu ekle, dev tabanı `b_base` (`0,573527`, 32 dev cümlesi / 22 fiil / 231 çift) ve `scripts/s3_srl_v2_deney.py` + `tests/test_srl_v2.py` yaz.
- [x] 4. Testleri (`pytest`, 84/84) ve `inceleme` denetimini çalıştır (küçük harf tutarsızlığı ve `(boş)` koruması giderildi); 12 boşlukluk ana kümede (36 satır, 0 API çağrısı) V0/V1/V2 ölç (`data/processed/s3_srl_v2_deney.json`).
  - Ana küme sonucu: V2 ön kayıtlı tüm ölçütlerde başarısız (Önem $\rho$: V0 `+0,332` → V1 `+0,179` → V2 `+0,186`, BERTScore `+0,366`, chrF3 `+0,540`; bootstrap $\Delta\rho$ %95 GA `[-0,483, +0,178]`; kısmi Spearman `chrF3` sabit `-0,032`, $p=0,86$; sistem sıralaması `S2>S1>S0` vs insan `S1>S0>S2`).
- [x] 5. Faruk 7 ön deneme referansını doldurdu (`data/annotations/s3_referans_ondeneme_faruk.xlsx`); 21 satırlık bağımsız kümede teyit koşusu yapıldı (`data/processed/s3_srl_v2_ondeneme.json`) ve sonuçlar `docs/rapor/s3_insan_degerlendirme.md` ile `docs/plans/2026-12-08-s3.md` dosyalarına işlendi.
  - Bağımsız teyit sonucu ($n=21$, 7 boşluk): V0 Önem `+0,705` / D+Ö `+0,804` (`chrF3` sabit kısmi $+0,499$ / $+0,708$, $p \le 0,025$); V2 Önem `+0,709` / D+Ö `+0,808` (bootstrap $\Delta\rho = +0,004$, GA `[-0,181, +0,148]`). Karşılaştırma: `chrF3` `+0,622 / +0,542`, `BERTScore F1` `+0,211 / +0,366`, `BLEU-4` `-0,084 / +0,013`.
  - Keşifsel birleşik ($n=57$, 19 boşluk; 21'i eski rubrik): V0 D+Ö `+0,513` (`chrF3` sabit kısmi `+0,379`, $p=0,004$; BERTScore kısmi `+0,073`, $p=0,60$).
  - **Nihai karar:** V2 gömme eklentisi reddedilir (iki kümede de V0'ı geçemedi), **V0 (karakter 3-gram SRL)** korunur ve chrF3/görsel kesinlik yanında tamamlayıcı yapısal metrik olarak kullanılır.
