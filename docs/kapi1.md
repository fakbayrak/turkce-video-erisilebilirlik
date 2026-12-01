# KAPI 1 (#22): Tüm sistem basit haliyle uçtan uca çalışıyor

Tarih: 2026-11-27 · Plan: `docs/plans/2026-11-27-kapi1.md`

## Deneme

`python scripts/run_pipeline.py data/raw/yerdekiler_huqBz7K8REQ_180.mp4 --force`
Hiç işlenmemiş gibi sıfırdan çalıştırıldı (3 dk klip, neredeyse konuşmasız). Ayar: Qwen `qwen3-vl-plus` iki aşamalı betimleme, DeepSeek ile yazım ve sığdırma, ElevenLabs ses.

Çıktı: `data/processed/yerdekiler_huqBz7K8REQ_180.final.mp4`
- Video (h264)
- Ses 1: sesli betimlemeli (tur)
- Ses 2: orijinal (tur)
- Altyazı: Türkçe, kapatılabilir (mov_text)

| Adım | Süre (sn) | Sonuç |
|---|---:|---|
| transcribe (WhisperX + pyannote) | 274,8 | 6 segment, 20 konuşma bölgesi |
| detect_sounds (AST) | 23,0 | 5 ses olayı |
| find_gaps | 6,1 | 34 boşluk (≥1,5 sn); boşluk oranı %86 |
| describe (2 aşama) | 270,2 | 77 olay, 3 kişi; 32 betimleme, 2 boşluk boş bırakıldı |
| fit (sığdırma) | 6,6 | 31/32 sığıyor (29'u tek denemede); #15 bir hece taşıyor |
| render (ElevenLabs + karışım) | 35,9 | 32/32 yerleşti, konuşmayla çakışma yok |
| srt | 0,1 | 10 kart, 0 kural ihlali |
| mux | 0,1 | altyazı izi eklendi |
| **Toplam** | **616,9** | 3 dk video ≈ 10 dk işlem (gerçek zamanın ~3,4 katı) |

## Kontrol listesi

| Ölçüt | Sonuç |
|---|---|
| Elle müdahale olmadan uçtan uca | ✅ tek komut, çıkış kodu 0 |
| Betimleme konuşmayla çakışıyor mu | ✅ yok (pyannote bölgelerine göre) |
| Betimleme boşluğa sığıyor mu | ✅ 32/32 yerleşti; 3'ü hafif hızlandırıldı (1,05–1,15×) |
| SRT kuralları (≤42 kr, ≤2 satır, 1–7 sn, ≤17,5 kr/sn, çakışma) | ✅ 0 ihlal |
| Maliyet | ElevenLabs 783 karakter (15 644/40 000 kullanıldı); Qwen ücretsiz kotadan; DeepSeek birkaç kuruş |

## Bulgular (kapıyı engellemez, sonraki işlere girdi)

1. **Whisper sessizliğe metin uyduruyor.** Altyazıya "abone ol", "Altyazı M.K." gibi gerçekte söylenmemiş satırlar giriyor. Bunlar YouTube altyazılarından öğrenilmiş kalıplar.
   - Altyazı kartları 5, 6, 9 ve 10 bu uydurmalardan oluşuyor.
   - Aynı satırlar betimleme yazarına da bağlam olarak gidiyor.
   - Öneri: bilinen uydurma ifadeler listesi + konuşmacısız ve düşük güvenli (<0,5) segmenti atan süzgeç (#10 kapsamı).
2. **"Baba!" kartında `[müzik]` etiketi var.** Ses olayı etiketi konuşmayla aynı karta konmuş. Müzik o anda gerçekten çalıyorsa bu doğru, ama doğrulanmadı. Ses olayı eşikleri #17 etiketleriyle kontrol edilmeli.
3. **Betimleme dili tekrarlı.** Cümleler sürekli "Adam … Adam …" diye başlıyor ve kimi yerde anlamsız ("lavabo aynı", "arkada kız cebinde"). Bunlar M1 (karakter adları, #3'e bağlı) ve M2 (#42) ile ele alınacak.
4. **İki boşluk boş kaldı** (#10 ve #24, 7 ve 4,7 sn). Yazar model önemli an görmediğinde boş bırakıyor. Bilinçli mi yoksa kaçırma mı, referans etiketlerle (#19) ölçülmeli.
5. **Süre:** transkript ve betimleme toplam sürenin %88'ini alıyor. Model yükleme süresi baskın olduğundan uzun kliplerde oran düşer.

## Karar

Teknik ölçütlerin hepsi karşılandı. Videoyu izleyip kapıyı geçirme kararını kullanıcı verir.
