# Puanlama öncesi işler (#26 hazırlığı + #10, #38)

Onay: 2026-12-14.

## A. #26 hazırlığı
1. **Ön deneme + 2. puanlayıcı sayfaları** (degerlendirme): ön deneme 20 satır (~7 boşluk, 3 klip dengeli); 2. kişi için ön denemeyle çakışmayan rastgele 25 boşluk (sabit tohum); ayrı xlsx'ler, aynı sütunlar.
2. **Uyuşma betiği** (degerlendirme): iki puan dosyası → boyut başına Krippendorff alfa (sıralı), 0,67 altı işaretli.
3. **LLM paneli** (degerlendirme, ayrı örnek): aynı rubrikle 228 satır. Gemini (Vertex, video, ≤80 çağrı), Qwen-VL + GLM-4.6V (kare ızgarası, ücretsiz kota), Claude (`claude -p`, kare ızgarası). Hakem sistem kimliğini görmez. Önce bavul klibinde deneme.

## B. Bağımsız
4. **#10 kapanış kontrolü** (ses): test kliplerinde transkript/konuşmacı ayrımı durumu, kapatma önerisi. Ücretli çağrı yok.
5. **#38 sentetik sıkıştırma verisi pilotu** (sikistirma): yalnız dev/reserve kliplerinden kaynak; DeepSeek ≤100 çağrı.
   - Sonuç: DeepSeek ile 586 kaynaktan 1347 çift (1174 geçerli), data/processed/compress_synth.jsonl; etiket = gerçek cikti_hece, ±1 tutma %42.

## Durum
- [x] 1
- [x] 2
- [x] 3 (gemini/qwen/claude 228 satır, glm 63 — 429; Vertex 76 çağrı)
- [x] 4
- [x] 5 (pilot; hece tutma %33)
