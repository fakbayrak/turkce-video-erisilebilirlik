# Betimleme yöntemi düzeltmesi (KAPI 1 geri bildirimi)

Onay: 2026-12-01. Sorun: yerdekiler_180 ilk 21 sn'de olaylar geç ve sırasız anlatılıyor, gereksiz ayrıntı var.

Kök nedenler (`src/tvacc/two_stage.py`): seçim önem sınıfına göre sıralı ve 45 sn devrediyor; saniyelik olay günlüğü + boşluk başına 3 olay/3 cümle; olay başına bölünen hece bütçesi anlamı bozan kısaltmaya yol açıyor.

1. Boşluk başına tek özet: önceki boşluk sonundan bu boşluk sonuna kadarki olaylar zaman sırasıyla → 1, en çok 2 cümle; yeni bir şey yoksa boş.
2. Devretme ≤10 sn, sıra hep zamana göre.
3. Hece hedefi kapasitenin %70'i.
4. Aşama 1 istemi: anlamlı eylem, aynı eylem süren kareleri birleştir.
5. Ölçüm: Sivas dev kesitinde evaluate_ad.py ile eski/yeni; yerdekiler ilk 60 sn karelerle elle kontrol, önce/sonra tablosu. ElevenLabs yalnız onaydan sonra.

## Ek (2026-12-01, onaylı): model varsayılanları
- Aşama 1 (olay günlüğü) varsayılanı `gemini-3.1-pro-preview` (`models.toml` gemini.vision_model; `--vlm gemini`).
- Hakem varsayılanı Qwen (`--judge qwen`: olay yakalama `qwen-plus`, halüsinasyon `qwen3-vl-plus`); üretici model hakem olamaz.
- Aşama 1 `max_tokens=16384` + bozuk yanıtta bir yeniden deneme (düşünme token'ları sınıra sayılıyor).

## Ek 2 (2026-12-01, onaylı): hakem ve Vertex
- Halüsinasyon hakemi Claude Code: betimleme başına kare ızgarası (boşluk sonuna kadar), puanlar JSON'a kaydedilir. Qwen iddiaların %85'ine "belirsiz" dedi; OpenAI'da kredi yok; Gemini üretici olduğundan hakem olamaz.
- Hakem penceresi boşluğun sonunda kapanır (betimleme boşluk başında okunur ama boşluk sonuna kadar olanı anlatır).
- Aşama 1, GCP kredisi için Vertex AI üzerinden (`--vlm vertex`, gcloud ADC belirteci).
