# Plan: #39 TURNA İnce Ayarı + #40 M3 Tabanları (2026-12-19)

Onay: Faruk, 2026-12-19.
İlgili Sprint Görevleri: `#39` (M3 TURNA ince ayarı, önkoşul `#38`), `#40` (M3 tabanları, önkoşul `#13, #14`).

## Varsayımlar ve Kısıtlar
- `#40` ve `dev` doğrulamasında ücretsiz `edge` TTS kullanılır (ElevenLabs kotası harcanmaz).
- Tüm geliştirme, süzme ve doğrulama yalnız `dev` / `val` üzerinde yapılır; `test` kliplerine (`sivas_3000`, `bavul`, `teamul`) `#41` AS3'e kadar dokunulmaz.
- `#3` paralel yürüdüğünden `data/cast/`, `.gitignore` ve `Sprint Görevleri.xlsx` dosyalarına dokunulmaz (`models/` ve `data/processed/` zaten `.gitignore` içinde).
- Dış kaynak / kota izni (onaylı): Hugging Face'ten `boun-tabi-LMG/TURNA` indirilmesi (~2.2 GB), ~50–60 DeepSeek API çağrısı ve ücretsiz `edge-tts`.

## Adımlar
- [x] 1. **Ortam hazırlığı (`#39` önkoşul):** `.venv` içine `peft`, `sentencepiece`, `accelerate` kurulumu (`RTX 5070 8.5 GB` üzerinde `bf16 + LoRA + gradient checkpointing`).
- [x] 2. **`#40` M3 tabanları:** `src/tvacc/m3_baselines.py`, `scripts/run_m3_baselines.py`, `tests/test_m3_baselines.py`. (14/14 test geçti; 25 DeepSeek çağrısıyla `data/processed/m3_baselines_dev.json` üretildi — taşan boşluklarda 1.0x TTS sığma: `tts_only` %14.3, `llm_fit` %42.9, `llm_best_of_n` %71.4.)
- [x] 3. **`#39a` Sentetik veri süzme:** `src/tvacc/compress_data.py`, `scripts/filter_compress_synth.py`, `tests/test_compress_filter.py`. (1347 -> 891 temiz çift; 797 train / 94 val, 0 kaynak çakışması, 10/10 test geçti.)
  - `data/processed/compress_synth.jsonl` (1347 satır, 1174 geçerli, tamamı `dev`) üzerinden: `gecerli=True`, tekilleştirme `(kaynak, etiket_hece)`, az kısalmış çift elemesi (`kaynak_hece - etiket_hece < 2` veya oran `> 0.90`), `-yor -> -ar/-er` kip kayması ve kesik/bozuk son elemesi.
  - Kaynak cümleye göre gruplu `%90 train / %10 val` → `data/processed/compress_train.jsonl`, `data/processed/compress_val.jsonl`.
- [x] 4. **`#39b` TURNA ince ayarı:** `src/tvacc/turna_compress.py`, `scripts/train_turna_m3.py`, `scripts/eval_turna_val.py`, `tests/test_turna_compress.py`. (EOS token düzeltmesi sonrası `best_epoch=5`, `best_val_loss=0.6081`, `peak_vram=2.71 GB`; `models/turna-m3-lora/` kaydedildi.)
- [x] 5. **Doğrulama (`dev` / `val`):**
  - `compress_val.jsonl` (`n=94`, `data/processed/turna_val_eval.json`): `fits=0.851` (1. deneme `0.840`), `tuttu=0.745`, `MAE=1.287`, `kip_kaymasi=0.000`, `kept_verb=0.777`, BERTScore vs kaynak `P=0.894 / R=0.741 / F1=0.808`, vs DeepSeek `F1=0.879`.
  - `dev` karşılaştırması (`data/processed/m3_dev_compare.json`, `scripts/eval_m3_dev_compare.py`, 0 yeni API çağrısı): taşan boşluklarda (`n=7`) `turna_m3` hece sığma `%100`, gerçek `edge` TTS 1.0x `%85.7`, 1.2x `%100`, BERTScore F1 `0.774` (0 çağrı) ile `tts_only`, `llm_fit` ve `llm_best_of_n` tabanlarını geçti. 30/30 M3 testi geçti.
