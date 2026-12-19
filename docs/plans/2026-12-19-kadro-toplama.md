# #3 Kadro/Karakter Listeleri ve Fotoğraflarını Toplama — 2026-12-19

Onay: Faruk, 2026-12-19.

## Kapsam (5 Yapım — `dev` + `test`)
1. `sivas` — *Sivas* (2014), YouTube `bzOjtoGhtqM` (`sivas_bzOjtoGhtqM_900` dev + `sivas_bzOjtoGhtqM_3000` test → tek klasör `data/cast/sivas/`)
2. `cd` — *Çocuklar Duymasın*, YouTube `8qpR3Xbqq6A` (`cd_8qpR3Xbqq6A_1416` dev)
3. `yerdekiler` — YouTube `huqBz7K8REQ` (`yerdekiler_huqBz7K8REQ_180` dev)
4. `bavul` — YouTube `hYKtmYgIqZo` (`bavul_hYKtmYgIqZo_30` test)
5. `teamul` — YouTube `3HFwnZfNlSs` (`teamul_3HFwnZfNlSs_300` test)

## Kurallar ve Kısıtlar
- **Veri sızıntısı yasağı:** Test kliplerinin (`sivas_bzOjtoGhtqM_3000`, `bavul_hYKtmYgIqZo_30`, `teamul_3HFwnZfNlSs_300`) kendi video karelerinden kesinlikle kırpma yapılmaz.
- **Dev kısa filmi (`yerdekiler`):** Dış kaynakta fotoğraf bulunamazsa dev klibinden kırpma yapılmadan `foto_yok: true` işaretlenir (tüm yapımlarda tek standart).
- **Dosya adlandırma:** ASCII karakterli dosya adları (`<KarakterAdi>_1.jpg`, kişi başı 1–3 net yüz).
- **Git / telif:** `data/cast/*/cast.json` repo'ya girer; indirilen basın/dış kaynak görselleri (`data/cast/**/*.jpg`) ve geçici kontrol sayfası (`data/cast/kontrol.html`) `.gitignore`'a eklenir.
- **Ortam:** Proje yolunda `ğ` bulunduğu için OpenCV/InsightFace betikleri göreli yolla ve `np.fromfile` + `cv2.imdecode` ile çalışır (`.venv\Scripts\python.exe`).

## Şema (`data/cast/<yapim>/cast.json`)
- Üst düzey: `yapim`, `baslik`, `yil`, `youtube_id`, `klipler` (`dev`/`test`), `karakterler`, `kaynaklar`.
- Karakter kaydı: `ad`, `oyuncu`, `hitaplar` (`#34` için hitap/lakap/akrabalık-unvan), `gorunum`, `fotolar`, `foto_yok`, `kaynak`.

## Adımlar
- [x] 1. 5 yapımın YouTube açıklamaları (`yt-dlp --dump-json --skip-download`), mevcut transkriptleri (`data/interim/*.json`) ve web kaynaklarından (IMDb, TMDB, SinemaTürk, Wikipedia, basın) karakter/oyuncu/hitap ve dış fotoğraf adaylarını topla.
- [x] 2. Her yapım için `data/cast/<yapim>/cast.json` dosyalarını üret; `.gitignore` güncellemesini yap.
- [x] 3. Dış kaynakta fotoğrafı bulunan oyuncular için döneme uygun 1–3 net yüz fotoğrafı indir (`<KarakterAdi>_1.jpg`), bulunamayanları `foto_yok: true` işaretle.
- [x] 4. `scripts/check_cast_faces.py` ile InsightFace (`buffalo_l`) ön kontrolünü (tek yüz doğrulaması, `det_score`, yüz boyutu, kişi içi benzerlik, kişiler arası çakışma) çalıştır ve `tests/test_cast_schema.py` ile şema/bütünlük testini geçir.
- [x] 5. Görsel kontrol sayfasını (`data/cast/kontrol.html`) ve özet raporu Faruk'un onayına sun; onay sonrası gerekli düzeltmeleri yapıp `Sprint Görevleri.xlsx` içinde `#3` görevini kapat.
  - Sonuç (2026-12-19): 5 yapım (`sivas`: 11 karakter / 11 foto, `cd`: 9 karakter / 24 foto, `yerdekiler`: 2 karakter / 0 foto, `bavul`: 3 karakter / 0 foto, `teamul`: 10 karakter / 12 foto) toplam 35 karakter ve 47 dış kaynak tek-yüz fotoğrafı üretildi (`OK=45, WARN=2, FAIL=0`, `pytest` 95/95). Faruk görsel onayı verdi; `#3` `Sprint Görevleri.xlsx` içinde kapatıldı.
