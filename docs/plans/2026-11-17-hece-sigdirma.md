# Hece sayacı + LLM ile boşluğa sığdırma tabanı (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Sprint görevi: #13 (önkoşul #12). M3'ün en basit tabanı; N aday (#40), TTS süresiyle ölçüm (#41), TURNA (#38-39) kapsam dışı.

## 1. Hece sayacı (`gaps.py`)
- Rakamlar Türkçe okunuşa çevrilip sayılır (kendi fonksiyonu, bağımlılık yok); "3,5" -> "üç virgül beş".
- Ünlüsüz büyük harf kısaltmalar harf harf okunur ("TV" -> 2 hece).
- `tests/test_syllables.py` (pytest).

## 2. `src/tvacc/fit.py`
- `fit(desc, max_syl, provider="deepseek")`: LLM'e hedef hece ile kısaltma; en önemli eylem korunur, yeni bilgi yok, özne düşürme / zarf-fiil serbest.
- Sayaçla ölç; aşarsa ölçülen heceyi geri bildirerek en fazla 2 yeniden deneme. Deneme sayısı kaydedilir (tek seferde sığma oranı).
- Kapasite < 4 hece: boşluk atlanır.

## 3. `scripts/fit_descriptions.py`
- `<klip>.desc.<vlm>.json` -> `<klip>.fit.<vlm>.<llm>.json`; konsola önce/sonra, hece, deneme.
- Hedef: `capacity_syl_fast` (varsayılan), `--rate normal` ile `capacity_syl`.

## 4. Doğrulama
- Qwen ve GLM betimlemelerinin 3'er boşluğunda sığma oranı ve anlam kaybı birlikte değerlendirilir. Geçerse #13 Tamamlandı.
