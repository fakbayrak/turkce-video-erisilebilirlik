# Gümüş VLM Etiketleme Planı (`#18`, `#20` Kalan 4 Klip)

**Tarih:** 2026-12-22  
**Kapsam:** Kalan 4 klip (`test`: `sivas_bzOjtoGhtqM_3000`, `teamul_3HFwnZfNlSs_300`; `dev`: `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180`)  
**Sağlayıcı / Model:** Vertex AI `google/gemini-3.1-pro-preview` (GCP Free Credit; kullanıcı onaylı)

## 1. İlke ve Veri Bütünlüğü Kuralları
- **İnsan altını %100 korunur:** Faruk'un doldurduğu tüm hücreler (`sivas_bzOjtoGhtqM_900` tam, `bavul_hYKtmYgIqZo_30` tam, `sivas_bzOjtoGhtqM_3000` ilk 7 segment + 6 S3 AD boşluğu, `teamul_3HFwnZfNlSs_300` 3 S3 AD boşluğu) `source: "human"` olarak asla ezilmez.
- **Şeffaf kaynak ayrımı (`source`):** VLM ile doldurulan her yeni hücre/satır `source: "silver_vlm"` (ve `model: "gemini-3.1-pro-preview"`) ile işaretlenir. Excel çalışma kitabında bu hücreler açık mavi (`E3F2FD`) dolguyla görsel olarak ayrılır.
- **DataValidation korunumu:** `openpyxl` kaydederken cross-sheet `DataValidation` düşmesini önlemek için kaydetme öncesinde `Transkript & Konuşmacı` ve `Ses Olayları` açılır listeleri yeniden güvenceye alınır.
- **Öz-referans önlemi:** İlerideki AS2/S5 raporlarında 56 insan referanslı boşluk (`human`) ile `silver_vlm` sonuçları ayrı sütunlarda raporlanır.

## 2. Teknik Tasarım
- `src/tvacc/silver_annotate.py`:
  - `video_events.py` Vertex yerel `generateContent` + `ffmpeg` 480p video parçalama ve SHA-256 önbellek kalıbını kullanır (`data/interim/llm_cache/silver_vlm/`).
  - Her yapım için `data/cast/<yapim>/cast.json` karakter listesi (ad, hitap, görünüm) ve karakter başına en fazla 2 referans fotoğrafı (`image/jpeg`, `inlineData`) prompt'a eklenir.
  - Her klip 2 parçada (0–95 sn ve 90–180 sn; 5 sn örtüşmeli) veya 480p tam/2-parça video+ses ile Vertex'e gönderilir:
    1. **Transkript & Konuşmacı:** Yalnız boş kalan segmentler için `gold_text`, `halusinasyon`, `konusmaci`, `muhatap`, `gorunuyor`, `not`.
    2. **AD & Boşluk Karakterleri:** Yalnız boş kalan boşluklar (veya mevcut S3 AD'de boş olan `Görünen/Odak karakterler`) için kılavuz kurallarına uygun (`<= max_syl`, şimdiki zaman, 3. tekil şahıs, kanonik adlar, gereksiz durağan boşlukta `(boş)`) `text`, `gorunen_karakterler`, `odak_karakterler`, `not`.
    3. **Ses Olayları:** Boş olan `Ses Olayları` sekmesi için kapalı 16 `WHITELIST` + `diger:<kısa_ad>` şemasında belirgin ses olayları (`end - start >= 0.5`).
  - **Doğrulama ve Onarım:** `gold_io.validate_gold` ile kontrol edilir; hece aşımı veya geçersiz ad/etiket varsa en fazla 1 hedefli VLM onarım çağrısı (veya kural tabanlı temizleme) uygulanır.
  - `fill_workbook_silver(xlsx_path, ...)` mevcut Excel'de yalnız boş hücreleri doldurur, `silver_sources` bilgisini JSON yan dosyası / Excel dolgu rengiyle izler ve `gold_io.import_workbook` ile `source: "human" | "silver_vlm"` alanlı 4 JSON dosyasını üretir.
- `src/tvacc/gold_io.py`:
  - `import_workbook` içine opsiyonel `source_map` (veya açık mavi `E3F2FD` dolgu algılama) desteği eklenerek `transcript_gold.json`, `ref_ad.json`, `characters.json`, `sounds_gold.json` kayıtlarına geriye uyumlu `source` alanı (`"human"` / `"silver_vlm"`) yazılır.
  - Excel'de düzeltilmiş zaman damgaları (`sivas_3000` seg 0–6 gibi) `import_workbook` sırasında `item["start"]`/`item["end"]` geçerliyse korunur (aksi halde `ref_seg` kullanılır).
- `scripts/fill_silver_gold.py`:
  - `--clip <klip>` veya `--clips ...` ile seçilen çalışma kitaplarını doldurur, doğrular ve `--import` bayrağıyla `data/annotations/` altına aktarır.
- `tests/test_silver_annotate.py`:
  - İnsan hücrelerinin korunması, `source` ayrımı (`human` vs `silver_vlm`), hece/ad onarımı ve sahte (mock) VLM yanıtıyla uçtan uca akış testleri.

## 3. Adımlar ve Durum
- [x] Planın onaylanması ve kaydedilmesi (`docs/plans/2026-12-22-silver-vlm-etiketleme.md`)
- [x] `src/tvacc/silver_annotate.py`, `scripts/fill_silver_gold.py`, `gold_io.py` güncellemesi ve testler (`gelistirici`)
- [x] Kalan 4 klibin (`sivas_3000`, `teamul`, `cd`, `yerdekiler`) Vertex `gemini-3.1-pro-preview` ile doldurulması, `0 hata` doğrulaması ve `import` edilmesi
- [x] Tüm 6 klibin envanter ve kalite özetinin çıkarılması + `Sprint Görevleri.xlsx` güncellemesi
