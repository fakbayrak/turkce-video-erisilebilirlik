# M1 Yüz Kümeleme, Görsel İşaretleme, Aktif Konuşmacı (`#33`, `#35`, `#36`)

**Tarih:** 2026-12-20
**Paralel iş:** Faruk aynı anda `#18`/`#20` altın etiketlemeyi yapıyor (`docs/plans/2026-12-20-altin-veri-etiketleme.md`).

## Kurallar (çakışma önleme)
- `data/interim/<klip>.json` ve `<klip>.gaps.json` **yalnız okunur**; çalışma kitaplarının segment/boşluk kimlikleri bunlara bağlı. M1 çıktıları yeni dosyalara yazılır.
- `src/tvacc/gold_io.py`, `scripts/gold_workbook.py`, `tests/test_gold_io.py`, `data/annotations/workbooks/` dokunulmaz, M1 commit'ine girmez.
- Sayısal doğruluk ölçümü `#20` altın karakter etiketleri gelince yapılır (`#37` AS1 ile).
- Kota: `#35` için Qwen en fazla 60 çağrı; Gemini/ElevenLabs yok.

## Adımlar ve Durum
- [x] `#33` (`karakter`) — 6 klip GPU'da (onnxruntime-gpu 1.23.2, CUDA 12); fotoğrafsız karakterler yüzünden yerdekiler/bavul'da 0 adlı küme
- Sapma (worktree yok): faces.py commit'lenmediği için worktree'de görünmez; #35/#36 aynı dalda, dosya kümeleri ayrık.
- Ek (#36): tek-yüz konuşma anlarından konuşmacı↔küme bağı kurulur; #34 adıyla fotoğrafsız kümeler de adlandırılır.
- [ ] `#33` takip: kadro fotoğrafı eksikleri (yerdekiler, bavul, sivas); eşik ayarı #20 altınıyla.
- [x] `#35`/`#36` tamam (179 test geçti; #35 12 Qwen çağrısı). Açık: #35 iki aşamalı hatta bağlanmadı; cd SPEAKER_03 Emre/Duygu çakışması; bir ad iki konuşmacıya düşebiliyor (sivas_900 Aslan).
- [x] `#35` (`betimleme`): yüz kutusu + isim çizili kareyle VLM istemi (`two_stage.py`/`describe.py`); bir dev klipte işaretli/işaretsiz kıyas (≤60 Qwen çağrısı).
- [x] `#36` (`ses`): konuşma anında tek yüz → konuşmacı = o kişi; `#34` diyalog adlarıyla birleştirme; SRT'de konuşmacı adı (`subtitles.py`); test.
- [x] Birleştirme, test doğrulaması, `Sprint Görevleri.xlsx` güncellemesi (`#17`, `#34` dahil).
