# #21 İkinci İnsan Referansı, İnsan–İnsan Tavanı ve Çoklu-Referans Değerlendirmesi — 2026-12-20

Onay: Faruk, 2026-12-20 (~2–3 DeepSeek çağrısı dahil; güncel DeepSeek bakiyesi \$1,02 USD).

## Kararlar
- Girdi: Puanlayıcı 2'nin doldurduğu 19 boşlukluk referans tablosu (`data/annotations/s3_referans_puanlayici2.xlsx` olarak kaydedilir).
- `teamul_3HFwnZfNlSs_300 #15`: P2'nin *"1 snlik sahne betimliycek bişi bulamadım"* ifadesi betimleme değil not olduğu için `Referans betimleme` = `(boş)`, ham ifade `Not` sütununda korunur; diğer 18 satır özgün metniyle saklanır.
- Kapsam:
  1. **#21 İnsan–İnsan Tavanı (Faruk ↔ P2):** SRL V0 F1, BLEU-4, chrF3 (çift yönlü ortalama) ve BERTScore F1 (`dbmdz/bert-base-turkish-cased`, katman 9, `HF_HUB_OFFLINE=1`) — 12 ana boşluk, 7 ön deneme boşluğu ve 19 birleşik boşluk üzerinden.
  2. **Çoklu-Referans Değerlendirme (`max(aday vs Faruk, aday vs P2)`):** S0/S1/S2 sistem skorları ve tek referans (Faruk / P2) vs. çoklu referans AS4 Spearman korelasyonları (`n=36`, `n=21`, birleşik keşifsel `n=57`; `chrF3` sabit kısmi Spearman ve boşluk kümelemeli bootstrap $\Delta\rho$ dahil).
- Kota: Yalnız P2'nin 18 yeni referans cümlesi için DeepSeek SRL çıkarımı (~2–3 çağrı, `data/interim/srl_cache.json`'a önbelleklenir); Qwen kullanılmaz, BERTurk çevrimdışı önbellekten yüklenir.

## Adımlar
- [x] 1. Onaylanan planı kaydet.
- [x] 2. `data/annotations/s3_referans_puanlayici2.xlsx` dosyasını oluştur; `scripts/s3_coklu_referans.py` ve `tests/test_coklu_referans.py` yaz, çalıştır (`data/processed/s3_coklu_referans.json`).
- [x] 3. Çıkarılan P2 SRL çerçevelerini (noktasız 4 satırın 4'ünde de iki cümle yakalandı), istatistikleri (`tek_faruk` eski JSON'larla birebir eşleşti) ve `pytest` sonuçlarını (`149 passed`) doğrula.
- [x] 4. Sonuçları `docs/rapor/s3_insan_degerlendirme.md`, `docs/plans/2026-12-08-s3.md` ve `Sprint Görevleri.xlsx` (#21) içine işle.

## Özet Sonuçlar
- **#21 İnsan–insan tavanı (Faruk ↔ P2):** SRL V0 F1 ana `0,353` / ön deneme `0,580` (`0,603` haric15) / birleşik `0,437` (`0,443`); chrF3 `0,404 / 0,471 / 0,428`; BERTScore F1 `0,675 / 0,670 / 0,673`; BLEU-4 `0,056 / 0,132 / 0,080`.
- **Öz-referans yanlılığı testi (`tek_p2`, bağımsız 2. referans vs. Faruk puanları):** chrF3 düşerken (birleşik Önem `0,559→0,452`), SRL V0 ana kümede `0,332→0,495`'e yükseldi ve `tek_p2` + `coklu_max` altında tüm metrikleri geçti (`coklu_max` birleşik D+Ö `+0,494`, `chrF3` sabit kısmi `+0,395`, $p=0,0026$; BLEU/BERTScore tüm modlarda anlamsız).
