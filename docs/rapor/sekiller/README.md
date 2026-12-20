# Rapor şekilleri

Hepsi `scripts/figures/<ad>.py` ile üretilir (proje kökünden: `.venv\Scripts\python.exe scripts/figures/<ad>.py`); ortak stil `scripts/figures/_ortak.py`. PNG, 200 dpi, ~16 cm genişlik. Sayılar kaynak dosyalardan okunur.

| Dosya | Açıklama | Veri kaynağı |
|---|---|---|
| `s3_insan_puanlari.png` | 3 sistemin (Taban/Ara/Güncel) uzman puanlı Doğruluk/Önem/Anlaşılırlık ortalamaları (36 satır) ve uzman–2. puanlayıcı Krippendorff α (24 satır, eşik 0,67). | `data/annotations/s3_puanlama_faruk.xlsx`, `s3_puanlama_puanlayici2.xlsx`, `s3_sistem_anahtari.json` (α: `src/tvacc/agreement.py`) |
| `insan_tavani.png` | İnsan–insan tavanı (Faruk–P2) ile 3 sistemin SRL F1, chrF, BERTScore F1, BLEU-4 değerleri (19 boşluk, tek insan referansı). | `data/processed/s3_coklu_referans.json` (`human_human_ceiling.birlesik`, `slices.birlesik.system_summary`) |
| `m3_sikistirma.png` | Taşan 49 boşlukta TTS sığma oranı, anlam korunumu ve dilbilimsel strateji kullanım oranları (tts_only, llm_fit, best-of-N, TURNA). | `data/processed/as3_test_results.json`, `data/processed/m3_strateji_ozet.json` (etiketler: `data/annotations/m3_strateji_etiketleri.json`) |
| `e2e_karsilastirma.png` | 4 uçtan uca çok kipli modelin 6 klip toplamında hece sığma oranı, doldurulan boşluk oranı ve serbest koşulda diyalogla çakışma. | `data/interim/e2e/ozet.json` |
| `m1_isaretli_kare.png` | M1 görsel işaretleme: aynı kare işaretsiz/işaretli ve iki koşulun ürettiği betimleme (cd klibi, boşluk 1; kare düşük çözünürlük). | `data/interim/m1_marking/cd_8qpR3Xbqq6A_1416.{plain,marked}.json`, `data/interim/marked_frames/`, `data/interim/frames/` |
| `yuz_kumeleme.png` | Klip başına yüz tespiti sayısı ve kadro eşlemesiyle adı bulunan tespit oranı ("Belirsiz" ad sayılmaz). | `data/interim/*.faces.json` |
| `ornek_giris_cikis.png` | cd klibinde 0–78 sn zaman çizelgesi: altyazı kartları, diyalog, boşluklar, yerleştirilen (sığdırılmış) betimlemeler. | `data/interim/cd_8qpR3Xbqq6A_1416.{json,gaps.json,named.srt,fit.qwen3-vl-plus.deepseek-chat.json}` |
| `srl_metrik.png` | SRL çıkarımında iki LLM'in uzlaşısı (166 çerçeve çifti) ve tahmini doğrulukları (hakem kararı + 20 kontrol). | `data/annotations/srl_hakem/sonuc.json` |
