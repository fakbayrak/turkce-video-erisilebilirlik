# #27 SRL doğrulama: iki LLM + insan hakemliği — 2026-12-17

Onay: Faruk, 2026-12-17. Faruk'un elle etiketleme denemesi geri alındı (yedek scratchpad'de).

Karar: 100 cümle (srl_etiket_sablonu No 1-36 + srl_etiket_ek No 37-100) DeepSeek (mevcut öneri) ve Claude (`claude -p`, ücretsiz, bağımsız, aynı istem ve bağlam) ile etiketlenir. Metrik alanlarında (yuklem, roller, olumsuz) birebir uyuşan çerçeveler kabul; ayrışanlar insan kararına; uyuşanlardan rastgele 20 çerçeve insan doğrulamasına (birlikte yanılma oranı).

## Adımlar
- [x] 1. `srl.extract` için `provider="claude"` (evaluate._claude).
- [x] 2. `scripts/srl_llm_uyusma.py`: Claude çıkarımı (ek için tam diziler, aynı bağlam), çerçeve eşleme, `data/annotations/srl_karar.json`.
- [x] 3. xlsx: "Karar" (ayrışan çerçeveler, A/B kör, seçim listesi) + "Kontrol" (20 uyuşan, evet/hayır).
- [ ] 4. Faruk doldurur → LLM–LLM uyuşması, LLM başına doğruluk, birlikte yanılma oranı (#27 sonucu, #31 girdisi).

Sonuç (2026-12-17): 100 cümle, 166 çerçeve çifti; DeepSeek–Claude birebir uyuşma 138 (%83), ayrışan 28 (9'u bir tarafın hiç çıkarmadığı yüklem, 8'i yer sınırı). Faruk'a: srl_karar.xlsx (28 Karar + 20 Kontrol).
