# Boşluk tespiti (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Sprint görevi: #11.

## Amaç
Konuşmanın olmadığı aralıkları bulup her birine sesli betimleme kapasitesi (hece sayısı) vermek.

## `src/tvacc/gaps.py`
- WhisperX JSON kelime zamanlarından konuşma blokları (0,3 sn'den kısa duraklamalar birleşir).
- Blokların tümleyeni = boşluk adayları; süre ffprobe ile.
- Kapasite = süre × 5 hece/sn (edge Emel ölçümü: 31 hece / 6,2 sn); 1,25× hızda ~6,2. Hece = sesli harf sayısı.
- PySceneDetect ContentDetector kesimleri; her boşluğa kesimler + önceki/sonraki konuşma eklenir.
- Çıktı: `data/interim/<ad>.gaps.json`.

## `scripts/find_gaps.py VİDEO TRANSKRİPT [--min-gap 1.5]`
- 1,0 / 1,5 / 2,0 / 3,0 sn eşiklerinde boşluk sayısı özeti.

## Doğrulama
90 sn'lik klipte çalıştır, boşlukları transkriptle elle karşılaştır.

## Kapanış
#11 Tamamlandı; commit yalnız kullanıcı isteyince.
