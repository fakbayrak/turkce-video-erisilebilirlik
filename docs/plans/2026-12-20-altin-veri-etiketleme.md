# Altın Veri Etiketleme Planı (`#18`, `#19`, `#20`)

**Tarih:** 2026-12-20  
**Kapsam:** `dev` + `test` kümelerindeki 6 klip (`data/annotations/splits.json`)  
**Referans Kılavuz:** `docs/etiketleme_kilavuzu.md` (v1.0)

## 1. Kapsam ve Alınan Kararlar
- **Klipler (6 adet):**
  - `dev`: `sivas_bzOjtoGhtqM_900`, `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180`
  - `test`: `sivas_bzOjtoGhtqM_3000`, `bavul_hYKtmYgIqZo_30`, `teamul_3HFwnZfNlSs_300`
  - `reserve` kümesi kapsam dışıdır.
- **Toplam iş yükü:** 164 konuşma segmenti (`#18`, `#20` Katman A), 137 AD boşluğu (`#19/#20`, `#20` Katman B; 19'u S3'ten mevcut, 118 yeni).
- **Ses olayları sekmesi:** `#16` AST eşik doğrulamasında yanlılığı önlemek için **tamamen boş** başlar (AST ön-tespitleri şablona doldurulmaz).
- **S3 referans devri:** `data/annotations/s3_referans_faruk.xlsx` (12 boşluk) ve `data/annotations/s3_referans_ondeneme_faruk.xlsx` (7 boşluk) içindeki mevcut 19 referans AD, ilgili test kliplerinin çalışma kitabına ön-doldurulur ve görsel olarak vurgulanır (kanonik `cast.json` karakter adı kontrolü için).

## 2. Mimari ve Dosya Planı
- `src/tvacc/gold_io.py`:
  - Klip verilerini (`data/interim/<klip>.json`, `.gaps.json`, `data/cast/<yapim>/cast.json`, S3 referans xlsx'leri) yükleme.
  - Film saati biçimleme ve ayrıştırma (`DD:ss.o`, `SS:DD:ss.o` ↔ klip içi saniye; `ofset_sn` dönüşümü).
  - 4 sekmeli Excel çalışma kitabı üretimi (`export_workbook`):
    1. `Yönerge & Kadro`: Kılavuz özeti, klip film saat aralığı ve YouTube bağlantısı, kanonik `cast.json` karakter tablosu ve özel kodlar (`KadroDisi_N`, `DisSes`, `Kalabalik`, `Belirsiz`), `KadroDisi` notları tablosu.
    2. `Transkript & Konuşmacı` (`#18` + `#20` Katman A): `Segment`, `Başlangıç (filmde)`, `Bitiş (filmde)`, `Video (YouTube)`, `Whisper metni`, `Altın metin` (Whisper kopyalı), `Halüsinasyon` (`evet`/`hayir`), `Konuşmacı`, `Muhatap`, `Görünüyor` (`evet`/`hayir`/`kismi`), `Not`.
    3. `AD & Boşluk Karakterleri` (`#19/#20` + `#20` Katman B): `Boşluk`, `Başlangıç (filmde)`, `Bitiş (filmde)`, `Süre (sn)`, `Hece sınırı`, `Hece (canlı)` (Excel formülü), `Video (YouTube)`, `Referans betimleme` (19 S3 metni ön-doldurulmuş ve sarı vurgulu), `Görünen karakterler`, `Odak karakterler`, `Not`.
    4. `Ses Olayları` (`#16/#20`): Boş tablo (`Başlangıç (filmde)`, `Bitiş (filmde)`, `Etiket`, `Konuşma ile çakışıyor`, `Önem`, `Not`), üstte klibin film aralığı ve YouTube linki, `WHITELIST` + `onem` + `evet/hayir` açılır listeleri.
  - Çalışma kitabı okuma, kılavuz §4.1'deki 6 maddelik otomatik kalite kontrolü (`validate_gold`) ve 4 altın JSON çıktısına aktarım (`import_workbook`):
    - `data/annotations/<klip>.transcript_gold.json`
    - `data/annotations/<klip>.ref_ad.json`
    - `data/annotations/<klip>.characters.json`
    - `data/annotations/<klip>.sounds_gold.json`
  - `openpyxl` yalnızca Excel okuma/yazma sırasında (lazy import) yüklenir; doğrulama ve JSON yardımcıları `.venv` dahil tüm ortamlarda çalışır.
- `scripts/gold_workbook.py`:
  - `export --split dev,test` (veya `--clip <klip>`): `data/annotations/workbooks/<klip>.gold.xlsx` dosyalarını üretir.
  - `validate <xlsx>`: Hata ve uyarıları satır/sekme bazında raporlar (hata varsa çıkış kodu 1).
  - `import <xlsx> [--annotator faruk] [--allow-partial]`: Doğrular ve 4 altın JSON dosyasını `data/annotations/` altına yazar.
- `tests/test_gold_io.py`:
  - Zaman dönüşümü, S3 ön-doldurma eşlemesi, tüm 6 doğrulama kuralı (hece aşımı, kanonik ad, `odak ⊆ gorunen`, `WHITELIST`/`diger:*`, `end - start >= 0.5`, konuşma çakışması uyarısı, `(boş)` ve eksik satır tespiti) ve Excel export → doldurma → validate → import gidiş-dönüş (round-trip) testleri.

## 3. Adımlar ve Durum
- [x] Planın onaylanması ve kaydedilmesi (`docs/plans/2026-12-20-altin-veri-etiketleme.md`)
- [x] `src/tvacc/gold_io.py`, `scripts/gold_workbook.py` ve `tests/test_gold_io.py` geliştirilmesi (`gelistirici`)
- [x] 6 klip (`dev` + `test`) için çalışma kitaplarının `data/annotations/workbooks/` altına üretilmesi ve testlerin doğrulanması
- [x] Pilot etiketleme (`#19`): `sivas_bzOjtoGhtqM_900.gold.xlsx` (Faruk doldurur → `validate` & `import`)
- [x] Kalan 5 klibin etiketlenmesi (`#18`, `#20`) ve altın JSON paketinin tamamlanması (`bavul` %100 insan; kalan 4 klip `source: human | silver_vlm` hibrit, `Sprint Görevleri.xlsx` güncellendi)
