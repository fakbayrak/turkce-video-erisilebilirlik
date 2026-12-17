# #27 SRL: iki agent hakem (Claude Code + Antigravity), uzlaşana kadar tartışma — 2026-12-17

Onay: Faruk, 2026-12-17. Faruk'un srl_karar.xlsx kararları iptal edildi (yedek scratchpad'de); Kontrol sayfası da agent'lara.
Sınırlılık (rapora): #27'de insan doğrulaması yok; sonuç "iki bağımsız LLM hakemin (farklı aile) uzlaşısı".

## Tasarım
- Hakemler: `.claude/agents/dil-hakemi.md` (Claude Sonnet, web) ve `.agents/agents/dil-hakemi.md` (Antigravity, Gemini). Aynı görev metni; A/B kör.
- Maddeler: Karar 28 (iki LLM ayrışan çerçeve: A/B/ikisi de/hiçbiri) + Kontrol 20 (uyuşan çerçeve: evet/hayır) → `data/annotations/srl_hakem/gorev_tur1.json`.
- Tur: her hakem `turN_<hakem>.json` yazar; 1. turda diğerinin dosyasını okumaz. `scripts/srl_hakem.py tur N` uzlaşanları `uzlasi.json`'a alır, ayrışanları gerekçeleriyle `gorev_tur{N+1}.json`'a yazar. En fazla 3 tur; sonra "uzlaşmadı" (analiz dışı).
- Öncelik: proje SRL şeması (srl.py kuralları) > TDK/dilbilgisi kaynağı.
- `sonuc`: xlsx'e işler, DeepSeek/Claude çerçeve doğruluğu ve birlikte yanılma oranı.

## Adımlar
- [x] 1. srl_hakem.py (hazirla / tur / sonuc) + test
- [x] 2. iki agent tanımı
- [ ] 3. Tur 1: Claude tarafı (ben), Antigravity tarafı (Faruk tetikler)
- [ ] 4. Turlar uzlaşana kadar (≤3), sonuç
- Tur 1 (2026-12-17): 48 madde, uzlaşan 37, ayrışan 11 -> gorev_tur2.json
- Tur 2: 11 madde, uzlaşan 9 (Claude 9'unda ikna oldu), ayrışan 2 (K18, K27 'ardından') -> gorev_tur3.json
- Tur 3: K18 uzlaştı (A); K27'de hakemler yer değiştirdi (Claude A'ya ikna oldu, Antigravity "ikisi de"ye) -> uzlaşmadı, analiz dışı.
- [x] 3. ve 4. tamam.

## Sonuç (srl_hakem/sonuc.json)
48 maddenin 47'si uzlaşı (37 tur 1, 9 tur 2, 1 tur 3), 1 uzlaşmadı. 166 çerçeve çifti; LLM–LLM birebir uyuşma %83.
Kontrol: uyuşan 20 çerçevenin 2'si yanlış -> birlikte yanılma ~%10. Kestirilen çerçeve doğruluğu: DeepSeek %79, Claude %85.
Not: düşük örneklem (20 kontrol); insan doğrulaması yok (sınırlılık).
