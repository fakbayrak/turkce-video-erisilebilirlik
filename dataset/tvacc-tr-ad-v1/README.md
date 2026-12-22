# tvacc-tr-ad-v1: Türkçe film/dizi kliplerinde zaman damgalı betimleme, altyazı ve ses olayı etiketleri

**English summary.** Annotation-only dataset (no video, audio or photos) for Turkish audio description (AD) and subtitling research. It covers 6 clips from Turkish films/TV series, each given as a YouTube video ID plus start offset, with timestamped speech transcripts and speaker labels, reference audio descriptions for dialogue gaps, character annotations and sound events. Every record carries a `source` field: `human` (annotated by the author) or `silver_vlm` (pre-filled by Gemini 3.1 Pro, not fully human-verified; evaluating a Gemini-based system against these labels is circular). Labels are released under CC BY-NC 4.0; the videos belong to their rights holders and are not included. Download the clips yourself with the `yt-dlp` commands below.

## Kapsam

Proje: Türk film/dizi kliplerinden Türkçe sesli betimleme ve altyazı üretimi (DDİ dersi projesi, Faruk Akbayrak). Kod ve deneyler: https://github.com/fakbayrak/turkce-video-erisilebilirlik

| Sayı | Değer |
|---|---|
| Klip | 6 (dev 3, test 3) |
| Toplam süre | 990 sn |
| Transkript segmenti | 164 (4 Whisper halüsinasyonu) |
| Betimleme boşluğu | 137 (25 tanesi `(boş)`, yani betimlenecek bir şey yok) |
| Ses olayı | 35 |
| İkinci insan referansı (P2) olan boşluk | 19 |

İnsan / gümüş dağılımı (kayıt sayısı): transkript metni 70 insan / 94 gümüş; konuşmacı 70 insan / 94 gümüş; betimleme metni 56 insan / 81 gümüş; boşluk karakterleri 47 insan / 90 gümüş; ses olayları 13 insan / 22 gümüş. Klip başına ayrıntı `stats.json` içindedir.

| Klip | Küme | Yapım | Süre (sn) | Segment | Boşluk | Ses olayı |
|---|---|---|---|---|---|---|
| `sivas_bzOjtoGhtqM_900` | dev | Sivas | 180 | 53 | 24 | 8 |
| `cd_8qpR3Xbqq6A_1416` | dev | Çocuklar Duymasın (1. Bölüm, ATV) | 90 | 43 | 3 | 4 |
| `yerdekiler_huqBz7K8REQ_180` | dev | Yerdekiler | 180 | 6 | 34 | 7 |
| `sivas_bzOjtoGhtqM_3000` | test | Sivas | 180 | 23 | 26 | 5 |
| `bavul_hYKtmYgIqZo_30` | test | Bavul | 180 | 10 | 23 | 5 |
| `teamul_3HFwnZfNlSs_300` | test | Teamül (Tradition) | 180 | 29 | 27 | 6 |

`dev` kliplerinde ayar yapılır, `test` klipleri yalnız ölçüm içindir.

## Dosyalar

- `clips/<klip>.json`: klip başına tek kayıt (`schema.json` ile doğrulanır). Alanlar: `clip_id`, `youtube_id`, `start_s` (YouTube'daki başlangıç saniyesi), `duration_s`, `production`, `split`, ardından `transcript`, `ad_refs`, `characters`, `sound_events`.
- Zamanlar iki biçimdedir: `start`/`end` klip içi saniye, `yt_start`/`yt_end` YouTube saati (`start_s` + klip içi). Klip adındaki son sayı başlangıç saniyesidir (`<yapım>_<YouTubeID>_<başlangıç sn>`); bu, her klip için betikte `tvacc.gold_io` ofset hesabıyla çapraz kontrol edilir.
- `cast/<yapım>.json`: karakter listesi (ad, oyuncu, hitaplar, görünüm, kaynak bağlantıları). Kadro fotoğrafları telif nedeniyle yoktur.
- `schema.json`, `stats.json`, bu README.
- Üretim: `scripts/build_dataset.py` (depodaki kaynak etiketlerden yeniden üretir).

## Videoları indirme

Videolar pakette yoktur. Her klip, YouTube videosunun bir kesitidir; ana depodaki indirme komutuyla aynı biçimde (`yt-dlp`; depo ortamında `.venv\Scripts\yt-dlp.exe`):

```
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*900-1080" --force-keyframes-at-cuts -o "data/raw/sivas_bzOjtoGhtqM_900.mp4" "https://www.youtube.com/watch?v=bzOjtoGhtqM"
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*1416-1506" --force-keyframes-at-cuts -o "data/raw/cd_8qpR3Xbqq6A_1416.mp4" "https://www.youtube.com/watch?v=8qpR3Xbqq6A"
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*180-360" --force-keyframes-at-cuts -o "data/raw/yerdekiler_huqBz7K8REQ_180.mp4" "https://www.youtube.com/watch?v=huqBz7K8REQ"
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*3000-3180" --force-keyframes-at-cuts -o "data/raw/sivas_bzOjtoGhtqM_3000.mp4" "https://www.youtube.com/watch?v=bzOjtoGhtqM"
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*30-210" --force-keyframes-at-cuts -o "data/raw/bavul_hYKtmYgIqZo_30.mp4" "https://www.youtube.com/watch?v=hYKtmYgIqZo"
yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*300-480" --force-keyframes-at-cuts -o "data/raw/teamul_3HFwnZfNlSs_300.mp4" "https://www.youtube.com/watch?v=3HFwnZfNlSs"
```

`*başlangıç-bitiş` saniye cinsindendir. Yeniden kodlama ve sürüm farkları saniye düzeyinde kayma yaratabilir; videolar kaldırılmış veya sürümü değişmiş olabilir.

## Etiket kılavuzu

Etiket tanımları, karakter kodları (`KadroDisi_N`, `DisSes`, `Kalabalik`, `Belirsiz`), `(boş)` kuralı ve ses olayı listesi: https://github.com/fakbayrak/turkce-video-erisilebilirlik/blob/master/docs/etiketleme_kilavuzu.md (sürüm v1.0).

## Gümüş etiketler ve öz-referans uyarısı

`source: "silver_vlm"` kayıtları insan etiketleyici yerine **Gemini 3.1 Pro** (`gemini-3.1-pro-preview`) ile ön-doldurulmuştur; kılavuza göre üretilmiş, ancak tamamen insan doğrulamasından geçmemiştir. Proje hattında da Gemini kullanıldığı için, gümüş etiketlere karşı Gemini tabanlı bir sistemi değerlendirmek **öz-referans** (döngüsel) ölçüm yapar ve başarımı olduğundan iyi gösterebilir. Karşılaştırmalı sonuçlar için `source == "human"` alt kümesini kullanın veya iki sonucu ayrı raporlayın. `second_reference` alanı, bağımsız ikinci insan etiketleyicinin referansıdır (yalnız bir alt kümede).

## Lisans

- Etiketler (bu paketteki JSON dosyaları): **CC BY-NC 4.0** (https://creativecommons.org/licenses/by-nc/4.0/).
- Videolar, ses ve görüntüler hak sahiplerine aittir ve pakette **yoktur**. Karakter/oyuncu adları ve kaynak bağlantıları yalnız kimliklendirme amaçlıdır.

## Atıf

Akbayrak, F. (2026). *tvacc-tr-ad-v1: Türkçe film/dizi kliplerinde zaman damgalı sesli betimleme, altyazı ve ses olayı etiketleri.* DDİ dersi projesi. https://github.com/fakbayrak/turkce-video-erisilebilirlik
