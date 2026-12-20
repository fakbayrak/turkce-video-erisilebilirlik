# Plan: #47 Türkçe Sıkıştırma İşlemleri Analizi (M3) — 2026-12-20

Onay: Faruk, 2026-12-20.
İlgili Sprint Görevi: `#47` (önkoşul `#41` tamamlandı).

## Varsayımlar ve Kapsam
- Veri: `data/processed/as3_test_results.json` içindeki **49 taşan (`overflow`) test boşluğu** × 3 sıkıştıran yöntem (`llm_fit`, `llm_best_of_n`, `turna_m3`) = **147 sıkıştırılmış çıktı**.
- Dış API çağrısı: **0** (yerel kural/biçimbilim ölçümü + `dil-hakemi` Türkçe dilbilgisi subagent'ı ile 3 klip paralel etiketleme).
- Taksonomi (6 strateji + kalite bayrağı):
  1. `zarf_fiil`: yeni/eklenen Türkçe zarf-fiil ekleriyle (`-ıp/-arak/-ken/-ınca/-madan`) eylem birleştirme.
  2. `ozne_dusurme`: `tam` (açık öznenin tamamen düşmesi) ve `kisaltma` (özne niteleyicisi eksiltmesi) ayrı sayılır.
  3. `sifat_zarf_eksiltme`: sıfat, zarf, giysi/renk, ikincil yer/zaman ayrıntısı çıkarma.
  4. `cumle_olay_atma`: çok cümleli/eylemli kaynakta bir yan cümleyi veya ikincil olayı tamamen atma.
  5. `ekle_yogunlastirma`: çok sözcüklü öbeği Türkçe eklerle daha kısa yapıya indirme (`binadan içeri -> binaya`, `çorapla -> çoraplı`, `hareket ettirir -> iter`).
  6. `sozcuk_degistirme`: daha kısa eşanlamlı / yeniden yazma.
  7. `anlam_kaymasi`: `yok` / `hafif_eksik` / `agir_hata` + `novel_token_ratio` (ekstraktiflik).

## Adımlar
- [x] 1. **Kural/biçimbilim modülü ve testler:** `src/tvacc/compress_ops.py`, `scripts/analyze_compress_ops.py`, `tests/test_compress_ops.py` (7/7 test geçti).
- [x] 2. **Dilbilimsel etiketleme ve çapraz doğrulama:** 3 klip paralel `dil-hakemi` etiketlemesi -> `data/annotations/m3_strateji_etiketleri.json` (147/147 kayıt), çapraz kontrol (17 uyarı incelendi, 0 etiket hatası) + `data/annotations/m3_strateji_analizi.xlsx` ve `data/processed/m3_strateji_ozet.json`.
- [x] 3. **Karşılaştırmalı analiz, rapor ve kapanış:** `data/processed/m3_strateji_ozet.json`, `docs/rapor/m3_sikistirma_stratejileri.md` oluşturuldu; 44/44 test doğrulandı ve `Sprint Görevleri.xlsx` içinde `#47` kapatıldı.
