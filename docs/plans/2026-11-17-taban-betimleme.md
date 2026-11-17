# Taban sahne betimleme (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Sprint görevi: #12 (önkoşul #9, #11). #46 karşılaştırmasına hazırlık.

## 1. `src/tvacc/describe.py`
- `sample_frames(video, gap, n=3)`: boşluk içinden eşit aralıklı kareler (ffmpeg, göreli yol). Boşlukta sahne kesimi varsa kareler son kesimden sonraki parçadan alınır. Kareler diske kaydedilir; her model aynı kareleri görür.
- `describe_gap(frames, gap, provider, model, context=True)`: Türkçe sesli betimleme istemi (şimdiki zaman, nesnel, yorum/duygu tahmini yok, diyaloğu tekrarlama yok, karakter adı yok — M1 ileride). Önceki/sonraki replik bağlam olarak verilir. Çıktı JSON: `{"betimleme": ..., "ogeler": [...]}`. Uzunluk yalnız "kısa, 1-2 cümle" yönergesi; hece sığdırma #13.

## 2. `scripts/describe_gaps.py`
- `--provider`, `--model` parametreli. Çıktı `<klip>.desc.<model>.json`: boşluk kimliği, zaman, betimleme, hece sayısı, kapasite. Konsola sığıyor/taşıyor özeti.

## 3. İkinci VLM denemesi
- GLM `glm-4v-flash` (ücretsiz) tek kareyle denenir. Çalışırsa #12 iki modelle koşulur; çalışmazsa yalnız Qwen, #46 için yerel Qwen2.5-VL-3B yedek.

## 4. Doğrulama ve kapanış
- 90 sn Çocuklar Duymasın klibinin boşluklarında çalıştır, çıktıları birlikte değerlendir.
- Geçerse #9 ve #12 Tamamlandı. Commit yalnız kullanıcı isteyince.
