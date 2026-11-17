# TTS seçimi ve betimleme sesini videoya yerleştirme (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Sprint görevi: #14 (önkoşul #13).

## TTS seçimi
- Ana: edge-tts `tr-TR-EmelNeural` (en doğal, hız ölçümü buna göre). Yedek: Piper. `--engine/--voice` ile seçilebilir.

## 1. `src/tvacc/mix.py`
- `voice_gaps(fit_results, out_dir, engine, voice)`: önce 1,0× seslendir; boşluktan uzunsa gereken hıza (en çok 1,25×) çıkar; yine sığmazsa "taşıyor", yerleştirilmez. Ölçüm gerçek ses süresiyle.
- Zamanlama: boşluk başı + 0,1 sn.
- `render(video, clips, out_mp4)`: ffmpeg `adelay` + `amix`; betimleme süresince orijinal ses ~-10 dB (ducking); görüntü kopyalanır.
- Çıktıda iki ses kanalı: 1) betimlemeli karışım (varsayılan), 2) orijinal.

## 2. `scripts/render_ad.py`
- fit JSON + video -> `data/processed/<klip>.ad.<vlm>.mp4`; konsola ses/boşluk süresi, hız, yerleşti mi.

## 3. Doğrulama
- Qwen ile sığdırılmış 3 betimlemeli video; kullanıcı dinleyip değerlendirir. Geçerse #14 Tamamlandı.
