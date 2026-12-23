# Türkçe Video Erişilebilirlik Sistemi

Türk film ve dizi kliplerinden otomatik **Türkçe sesli betimleme** (görme engelliler için, diyalog boşluklarına yerleşen anlatım) ve **ayrıntılı altyazı** (konuşma, konuşmacı adı, ses olayları) üreten bir hat. Dil ve Doğal İşleme dersi dönem projesi, Faruk Akbayrak.

Hat: WhisperX + pyannote ile transkript ve konuşmacı ayrımı, AST ile ses olayları, konuşma boşluklarının bulunması, InsightFace ile yüz kümeleme ve diyalogdan karakter adlandırma, VLM ile iki aşamalı betimleme (olay günlüğü, ardından boşluğa göre cümle yazımı), betimlemeyi boşluğun hece kapasitesine sığdırma, TTS ile seslendirme ve videoya yerleştirme, SRT üretimi.

![Sistem mimarisi](docs/basvuru/sistem_mimarisi.png)

## Klasör yapısı

| Yol | İçerik |
|---|---|
| `src/tvacc/` | Ana paket (aşağıda) |
| `scripts/` | Komut satırı betikleri: hat adımları, değerlendirme ve deney betikleri |
| `configs/models.toml` | Sağlayıcı ve model ayarları (yalnız ortam değişkeni adı yazar, anahtar yazmaz) |
| `data/annotations/` | İnsan etiketleri, `splits.json` (dev/test/rezerv), puanlama çalışma kitapları (depoda) |
| `data/cast/` | Yapım başına `cast.json` (depoda); kadro fotoğrafları `.gitignore`'da |
| `data/raw/`, `data/interim/`, `data/processed/` | Videolar, ara çıktılar, üretilen videolar (`.gitignore`'da) |
| `docs/` | Planlar (`plans/`), araştırma, başvuru ve mimari (`basvuru/`), deney raporları (`rapor/`), etiketleme kılavuzu |
| `tests/` | pytest testleri |
| `models/` | Model önbellekleri (`.gitignore`'da) |

`src/tvacc/` modülleri:

| Modül | Görev |
|---|---|
| `llm.py` | OpenAI uyumlu tek istemci (OpenAI, Qwen, GLM, DeepSeek, Gemini, Vertex) + disk önbelleği |
| `media.py` | ffmpeg ile kare çıkarma |
| `gaps.py` | Konuşma boşluklarını bulur, hece kapasitesi verir |
| `audio_events.py` | AST (AudioSet) ile ses olayı ve duygusal ses etiketleme |
| `subtitles.py` | Kelime zamanlarından SRT kartları |
| `faces.py` | InsightFace `buffalo_l` ile yüz tespiti, kümeleme, kadro fotoğrafı eşleme |
| `naming.py` | Diyalogdan (hitap, akrabalık, unvan) karakter adlandırma, deterministik |
| `active_speaker.py` | Aktif konuşmacı sezgisi ve `SPEAKER_xx` -> ad birleştirme |
| `describe.py` | Taban (tek aşamalı) VLM betimleme |
| `two_stage.py` | İki aşamalı betimleme (olay günlüğü + cümle yazımı), bağlam ve yüz işaretleme |
| `video_events.py` | Olay günlüğünü kare yerine video parçasından üretme deneyi |
| `omni.py` | Uçtan uca çok kipli betimleme (video+ses tek modele; Gemini, Qwen-Omni) |
| `fit.py` | Betimlemeyi boşluk kapasitesine sığdırma tabanı (LLM + hece sayacı) |
| `turna_compress.py` | TURNA tabanlı yerel hece kontrollü sıkıştırma |
| `m3_baselines.py` | Sıkıştırma tabanları (yalnız TTS hızlandırma, Best-of-N) |
| `compress_data.py`, `compress_ops.py` | Sentetik sıkıştırma verisi; sıkıştırma işlemleri analizi |
| `tts.py` | ElevenLabs (ana), yazgi-tts (yerel), edge-tts, Piper |
| `mix.py` | Betimleme seslerini üretip videoya yerleştirir (ducking, orijinal ses ikinci iz) |
| `evaluate.py` | Olay yakalama (LLM hakem) ve halüsinasyon (VLM hakem) |
| `srl.py`, `srl_metric.py`, `srl_embed.py` | SRL çerçeve çıkarımı ve SRL tabanlı metrik |
| `ref_metrics.py` | BLEU, chrF, BERTScore, Spearman |
| `agreement.py` | Krippendorff alfa |
| `panel.py` | LLM puanlama paneli (istem, yanıt ayrıştırma) |
| `as3_eval.py` | Anlamlılık testleri, yerel Türkçe GPT-2 akıcılık |
| `gold_io.py` | Altın veri Excel çalışma kitabı üretici, doğrulayıcı, JSON dönüştürücü |

## Kurulum

Gereksinimler: Windows, Python 3.11 (`pyproject.toml`: `>=3.11,<3.12`), [uv](https://docs.astral.sh/uv/), ffmpeg (PATH'te), NVIDIA GPU (CUDA 12.8; CPU'da WhisperX, InsightFace ve AST çok yavaş).

```powershell
# Ana ortam
uv venv .venv --python 3.11
uv pip install --python .venv\Scripts\python.exe -r requirements.lock.txt --extra-index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv\Scripts\python.exe -e .

# Yerel TTS ortamı (yazgi-tts; ana ortamdan ayrı tutulur, tts.py onu alt süreç olarak çağırır)
uv venv .venv-tts --python 3.11
# yazgi-tts paketini bu ortama kurun (kilit dosyası yok; yalnız yerel TTS yedeği için gerekir)

# Ortam kontrolü: GPU, kütüphaneler, ffmpeg, .env anahtarları
.venv\Scripts\python.exe scripts\check_env.py
```

GPU notu: kilit dosyası `torch==2.8.0+cu128` (CUDA 12.8) ve `onnxruntime-gpu==1.23.2` sabitler; `+cu128` tekerlekleri için yukarıdaki PyTorch indeksi gerekir. ffmpeg yoksa kare çıkarma, karışım ve mux çalışmaz.

## API anahtarları

`.env.example` dosyasını `.env` olarak kopyalayıp doldurun (`.env` `.gitignore`'dadır; değerler depoda yok):

| Değişken | Kullanım |
|---|---|
| `HF_TOKEN` | pyannote konuşmacı ayrımı (Hugging Face, model şartları kabul edilmiş hesap) |
| `DASHSCOPE_API_KEY` | Qwen (VLM, metin, Qwen-Omni) |
| `DEEPSEEK_API_KEY` | DeepSeek (sığdırma, SRL, sıkıştırma) |
| `OPENAI_API_KEY`, `ZHIPUAI_API_KEY` | İsteğe bağlı sağlayıcılar (`models.toml`) |
| `GEMINI_API_KEY` | Kullanılmaz; Gemini için Vertex kullanılır |
| `ELEVENLAB_API_KEY` | ElevenLabs TTS (yazım `tts.py`'deki gibi, tek L) |

Vertex (varsayılan VLM ve yazar, `--vlm vertex`): `gcloud auth application-default login` ile ADC kimliği; `configs/models.toml` içindeki `base_url` kendi GCP projenize göre değiştirilmelidir. Vertex, ElevenLabs ve Qwen çağrıları ücretlidir veya kotalıdır; çalıştırmadan önce kotanızı kontrol edin.

## Veri

Videolar telif nedeniyle **depoda yoktur**. Klip adı biçimi: `<yapım>_<YouTubeID>_<başlangıç sn>`; örnek `bavul_hYKtmYgIqZo_30` = YouTube `hYKtmYgIqZo` videosunun 30. saniyesinden başlayan klip. Kliplerin tam listesi (dev / test / rezerv) `data/annotations/splits.json` içindedir; her yapımın YouTube kimliği `data/cast/<yapım>/cast.json` içinde de bulunur. Mevcut kliplerin süresi 180 sn'dir (`cd_8qpR3Xbqq6A_1416` 90 sn).

Depoda indirme betiği yoktur; `yt-dlp` kuruludur (`check_env.py` içe aktarır). Elle indirme (örnek, 180 sn'lik klip):

```powershell
.venv\Scripts\yt-dlp.exe -f "bv*[height<=720]+ba/b" --merge-output-format mp4 `
  --download-sections "*30-210" --force-keyframes-at-cuts `
  -o "data/raw/bavul_hYKtmYgIqZo_30.mp4" "https://www.youtube.com/watch?v=hYKtmYgIqZo"
```

`*30-210` = adın sonundaki başlangıç sn ile başlangıç + süre. Çıktı dosya adı klip adıyla birebir aynı olmalıdır (`data/raw/<klip>.mp4`); betikler ara dosyaları bu ada göre bulur. Yeniden kodlama ve sürüm farkları saniye düzeyinde kayma yaratabilir.

Kadro fotoğrafları (`data/cast/<yapım>/*.jpg`) **depoda yoktur** (`.gitignore`): üçüncü taraf haber/galeri sitelerinden alınmıştır. Kaynak adresleri `data/cast/<yapım>/cast.json` içindeki `kaynak` alanlarındadır, fotoğraf dosya adları `fotolar` alanındadır; indirip aynı klasöre bu adlarla koyarsanız `cluster_faces.py` çalışır. `foto_yok: true` olan karakterler fotoğrafsız eşleştirilir.

`data/annotations/` altındaki etiketler ve insan puanlama dosyaları depodadır.

## Çalıştırma

Tüm komutlar proje kökünden, **göreli yolla** verilir (OpenCV, ASCII dışı mutlak yolu açamaz; proje yolunda `ğ` var). Ara çıktılar `data/interim/`, son video `data/processed/` altına yazılır.

**Uçtan uca (tek komut):**

```powershell
.venv\Scripts\python.exe scripts\run_pipeline.py data\raw\yerdekiler_huqBz7K8REQ_180.mp4
```

Adımlar sırayla: transcribe, detect_sounds, find_gaps, describe, fit, render, srt, mux. Çıktısı olan adım atlanır; `--force` hepsini yeniden çalıştırır, `--until fit` o adımda durur. Bayraklar: `--vlm vertex`, `--stage1 video|frames`, `--sparse`, `--writer vertex`, `--fitter deepseek`, `--engine eleven`, `--min-speakers N`. Çıktı: `data/processed/<klip>.final.mp4` (betimlemeli ses, orijinal ses, kapatılabilir altyazı).

**Adım adım:**

```powershell
# 1) Transkript + konuşmacı ayrımı (-> data/interim/<klip>.json, .srt)
.venv\Scripts\python.exe scripts\transcribe.py data\raw\<klip>.mp4 [--names "Haluk, Meltem"] [--min-speakers N]
# 2) Ses olayları (wav, transcribe tarafından üretilir)
.venv\Scripts\python.exe scripts\detect_sounds.py data\interim\<klip>.wav
# 3) Boşluklar
.venv\Scripts\python.exe scripts\find_gaps.py data\raw\<klip>.mp4 data\interim\<klip>.json [--min-gap 1.5]
# 4) Yüz kümeleme + kadro eşleme (-> <klip>.faces.json); kadro fotoğrafı gerekir
.venv\Scripts\python.exe scripts\cluster_faces.py --clip <klip>     # veya --split dev,test
# 5) Konuşmacı adlandırma (-> <klip>.speakers_named.json, <klip>.named.srt)
.venv\Scripts\python.exe scripts\name_speakers.py --clip <klip>
# 6) İki aşamalı betimleme
.venv\Scripts\python.exe scripts\describe_two_stage.py data\raw\<klip>.mp4 data\interim\<klip>.gaps.json `
    --stage1 frames --context yakin --named-dialogue --mark-faces
# 7) Sığdırma (hece kapasitesi)
.venv\Scripts\python.exe scripts\fit_descriptions.py data\interim\<klip>.desc.<etiket>.json [--provider deepseek] [--rate fast|normal]
# 8) TTS + videoya yerleştirme
.venv\Scripts\python.exe scripts\render_ad.py data\raw\<klip>.mp4 data\interim\<klip>.fit.<etiket>.<llm>.json [--engine eleven|edge] [--voice kadin]
# 9) Altyazı
.venv\Scripts\python.exe scripts\make_srt.py data\interim\<klip>.json --sounds data\interim\<klip>.sounds.json --out data\processed\<klip>.srt
```

`describe_two_stage.py` bayrakları: `--context yok|yakin|genis` (diyalog bağlamı), `--named-dialogue` (`SPEAKER_xx` yerine ad; `<klip>.speakers_named.json` gerekir), `--mark-faces` (yalnız `--stage1 frames`; kareleri `<klip>.faces.json` ile kutu ve adla işaretler), `--events` (hazır olay günlüğü, VLM çağrılmaz), `--suffix` (çıktı etiketi), `--no-cache`. `describe_gaps.py` ve `compare_marking.py` taban ve işaretli/işaretsiz kıyas betikleridir.

**Uçtan uca çok kipli karşılaştırma (#46):** `omni.py` modellerine video+ses tek çağrıda verilir; ücretli çağrı yapar.

```powershell
.venv\Scripts\python.exe scripts\run_e2e.py --probe --model gemini-3.1-pro      # tek çağrı, maliyet tahmini
.venv\Scripts\python.exe scripts\run_e2e.py --model <model> --split dev --cond hepsi
.venv\Scripts\python.exe scripts\run_e2e.py --summary                            # çağrısız özet
```

`--model`: `gemini-3.1-pro`, `gemini-3.8-flash`, `qwen3.5-omni-plus`, `qwen3-omni-flash`; `--cond serbest|bosluklu|hepsi`; `--clip` veya `--split dev|test|all`.

**Değerlendirme:**

```powershell
.venv\Scripts\python.exe scripts\evaluate_ad.py data\raw\<klip>.mp4 data\processed\<klip>.ad.<etiket>.json [--judge claude] [--no-halluc]
```

Olay yakalama için referans `data/annotations/<klip>.events.json`, VAD `data/interim/<klip>.vad.json` gerekir. Diğer deney ve değerlendirme betikleri: `srl_score.py` (SRL metriği), `s3_*.py` (insan değerlendirmesi S3), `run_as3_experiment.py` (AS3 akıcılık deneyi), `run_m3_baselines.py`, `train_turna_m3.py`, `eval_m3_dev_compare.py`, `eval_turna_val.py`, `analyze_compress_ops.py` (M3 sıkıştırma). Her betiğin kullanımı dosya başındaki docstring ve `--help` çıktısındadır. Dev/test ayrımı: ayarlar yalnız dev kliplerinde yapılır, test klipleri yalnız ölçüm içindir.

**Demo videosu:** `make_demo_tam.py`, ardından `final_demo.py` (çıktı `demo/`; ara çıktılar ve ElevenLabs anahtarı gerekir).

## Veri seti

Videosuz, zaman damgalı etiket paketi [`dataset/tvacc-tr-ad-v1/`](dataset/tvacc-tr-ad-v1/README.md) altındadır: 6 klip (dev 3, test 3), 164 transkript segmenti, 137 betimleme boşluğu ve 35 ses olayı; her kayıtta `source` alanı (`human` / `silver_vlm`) bulunur. Gümüş etiketler Gemini 3.1 Pro ile ön-doldurulmuştur (öz-referans uyarısı pakette), etiketler CC BY-NC 4.0 ile önerilir; videolar pakette yoktur ve `yt-dlp` komutları paket README'sindedir. Paket `scripts/build_dataset.py` ile yeniden üretilir.

## Testler

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Son çalıştırma: **194 geçti**, 11 sn (API çağrısı yapmaz, GPU gerektirmez).

## Sonuçlar ve rapor

Deney raporları ve sonuç raporu: [`docs/rapor/`](docs/rapor/) (`sonuc_raporu.md` dahil; M3 sıkıştırma stratejileri, AS3 deneyi, S3 insan değerlendirmesi). Planlar ve kapı raporları: [`docs/plans/`](docs/plans/), [`docs/kapi1.md`](docs/kapi1.md).

## Lisans ve kaynak notu

Kullanılan açık modeller kendi lisanslarına tabidir; bu depo onları dağıtmaz, çalışma anında indirilir.

- **WhisperX** (`large-v3`) ve **pyannote.audio**: transkript ve konuşmacı ayrımı. pyannote modelleri Hugging Face'te şart kabulü gerektirir.
- **InsightFace `buffalo_l`**: yüz tespiti ve gömme. Önceden eğitilmiş modeller **yalnızca ticari olmayan araştırma** kullanımı içindir; bu proje akademik amaçlıdır.
- **AST (Audio Spectrogram Transformer, AudioSet)**: ses olayı etiketleme.
- **TURNA** (Türkçe T5 tabanlı): hece kontrollü sıkıştırma ve LoRA ince ayarı.
- **paraphrase-multilingual** cümle gömme modeli (sentence-transformers): SRL metriği V2; yerel Türkçe GPT-2: akıcılık ölçümü.
- Ticari API'ler (Gemini/Vertex, Qwen, DeepSeek, ElevenLabs) kendi kullanım şartlarına tabidir. Kadro fotoğrafları ve videolar üçüncü taraf telifidir ve depoya konmamıştır.
