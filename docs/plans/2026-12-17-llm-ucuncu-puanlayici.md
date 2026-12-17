# LLM üçüncü puanlayıcı (Gemini, video) — 2026-12-17

Onay: Faruk, 2026-12-17 (plan + en fazla 20 Vertex çağrısı).

Karar: LLM insan–insan alfasına katılmaz; LLM–insan uyuşması ayrı raporlanır. Adil aday yalnız Gemini (video görüyor; kare gören hakemler S2'yi sistematik düşük puanlıyor). Not: Gemini S2'nin yazar modeli (kendini kayırma riski), raporda belirtilir.

## Adımlar
- [x] 1. `src/tvacc/panel.py` istemi güncel rubriğe: 3 boyut (Zamanlama çıkar), metin çapaları, "gereksiz betimlemede Önem ≤2" kuralı; testler güncellenir.
- [x] 2. `scripts/s3_llm_panel.py`: `--xlsx` ve `--tag` seçenekleri (eski panel çıktıları korunur).
- [x] 3. Gemini'yi ön deneme satırlarında koş (21 satır = 7 boşluk = 7 çağrı).
- [x] 4. Faruk–Gemini alfası (eski istemle karşılaştırmalı).
- [x] 5a. Kural: bir boyutta α ≥ 0,67 ise o boyutta 76 boşluğa tam koşu (+69 çağrı, ayrı onay); değilse "LLM hakem yetersiz" bulgusu.

## Sonuç (2026-12-17)
7 çağrı, 21 satır, hepsi ayrıştı (`data/processed/s3_panel_gemini_v2.json`). Faruk–Gemini sıralı α:

| İstem | Doğruluk | Önem | Anlaşılırlık | En iyi aynı |
|---|---|---|---|---|
| eski (4 boyut) | 0,58 | 0,32 | −0,02 | 4/7 |
| yeni (3 boyut, çapalı) | 0,62 | 0,43 | −0,03 | 5/7 |

Hiçbir boyut 0,67'yi geçmedi → tam koşu yapılmadı. Anlaşılırlık: Gemini 21 satırın 16'sına 5 veriyor (tavan etkisi). Önem: yanlış ama önemli olayı hedefleyen cümlede (ör. sivas #23 C) Faruk Önem 5, Gemini 2 — rubrik "yanlış cümlede Önem nasıl" demiyor; insan–insan ön denemesinde de bakılacak.
- [ ] 5. Karar insan–insan α geldikten sonra: Gemini–Faruk α, insan–insan α'ya yakınsa LLM "bir insan kadar" sayılır; değilse yetersiz bulgusu.

### Diğer hakemler, yeni istem (Faruk onayı: Qwen ücretli, 2026-12-17)
| Hakem | Doğruluk | Önem | Anlaşılırlık | En iyi aynı |
|---|---|---|---|---|
| Gemini (video) | 0,62 | 0,43 | −0,03 | 5/7 |
| Claude (kare) | 0,09 | 0,50 | 0,06 | 5/7 |
| Qwen-VL (kare) | −0,22 | 0,29 | 0,36 | 3/7 |
| GLM-4.6V | — (429, iki deneme) | | | |
| Panel ortalaması (4) | 0,18 | 0,49 | 0,09 | |

Sonuç: hiçbir hakem/ortalama 0,67'ye ulaşmadı. Doğrulukta video gören Gemini açık ara önde (kare ızgarası olay/eylem doğrulamaya yetmiyor); Önem'de Claude ve Gemini benzer. Ortalama almak Gemini'nin Doğruluk'unu bozuyor.
