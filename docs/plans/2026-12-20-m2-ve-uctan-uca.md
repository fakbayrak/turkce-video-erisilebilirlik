# M2 Diyalog Bağlamı (`#42`) ve Uçtan Uca Çok Kipli LLM Karşılaştırması (`#46`)

**Tarih:** 2026-12-20
**Paralel iş:** Faruk `#18`/`#20` altın etiketleme yapıyor; `data/interim/<klip>.json`, `.gaps.json`, gold araçları ve `workbooks/` dokunulmaz.

## #42 (onaylandı) — `betimleme`
1. `two_stage.py`'ye diyalog bağlamı seçeneği: `yok / yakın / geniş` (varsayılan bugünkü davranış = yakın; AS2 #43 için).
2. Diyalog satırlarında `SPEAKER_xx` yerine `<klip>.speakers_named.json` (#36) adları; adlar bilindiğinde "Karakter adı yazma" kuralı gevşer (adı bilinen kişi adıyla anılır).
3. `#35` işaretli kareleri (`describe.py` `mark_frames`/`faces_near`) iki aşamalı hattın olay günlüğü aşamasına bağlanır.
- Kıyas: dev kliplerinde Qwen, en fazla 60 çağrı. AS2 asıl ölçümü #20 sonrası.

## #46 (onaylandı, model/maliyet netleşiyor) — `arastirma` → `api` + `degerlendirme`
- Modeller: Gemini 3.1 Pro (Vertex, GCP kredisi), Qwen3-Omni (DashScope) + araştırmanın önereceği bir aday.
- Koşullar: (a) yalnız video+ses, (b) video+ses + bizim boşluk listesi ve hece sınırları.
- Kapsam: maliyet düşükse 6 klip (dev+test), değilse 3 test klibi.
- Ölçüm: sığma oranı, diyalogla çakışma, SRL F1, chrF/BERTScore, halüsinasyon; tam referans kıyası #20 sonrası.

## Adımlar ve Durum
- [x] #42 uygulama + dev kıyası (cd, 3 boşluk; genis yalnız testle; K-kodu sızıntısı açık)
- [x] #46 model/fiyat araştırması → maliyet onayı (4 model: Gemini 3.1 Pro, Gemini 3.x Flash, qwen3.5-omni-plus, qwen3-omni-flash; 6 klip; ≤15 $: Vertex ≤5 $, Qwen ≤10 $; önce model başına deneme çağrısı)
- [x] #46 sağlayıcı istemcisi ve koşu (48 çıktı, 2,51 $; Gemini 1,20 $, Qwen 1,31 $)
- [ ] #46 değerlendirme (#20 bitince: modüler hat kıyası + referans metrikleri; `degerlendirme`, ücretli çağrı yok)
- [ ] Doğrulama, tablo, commit (istenirse)
