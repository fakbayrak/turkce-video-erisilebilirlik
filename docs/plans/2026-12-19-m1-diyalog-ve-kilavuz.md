# Plan: #34 Diyalogdan Adlandırma + #17 Etiketleme Kılavuzu (2026-12-19)

Onay: Faruk, 2026-12-19.
İlgili Sprint Görevleri: `#34` (M1 diyalogdan adlandırma, önkoşul `#3, #10`), `#17` (etiketleme kılavuzu, önkoşul `#7`).

## Varsayımlar ve Kısıtlar
- `#39b` aktif GPU süreci çalıştığı için **GPU kesinlikle kullanılmaz** (yalnız CPU/metin).
- `#34` sıfır LLM/API çağrısıyla deterministik Türkçe kural + `cast.json` kadro sözlüğü + konuşma sırası (turn-taking) tabanlı kurulur.
- Veri sızıntısı yasağı: `#34` geliştirme ve çıktı doğrulaması yalnız 3 `dev` klibinde (`sivas_bzOjtoGhtqM_900`, `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180`) yapılır; `test` kliplerine dokunulmaz.
- `#39`/`#40` paralel sürdüğünden onların dosyalarına (`compress_data.py`, `m3_baselines.py`, `turna_compress.py` vb.), `two_stage.py`'ye ve `Sprint Görevleri.xlsx`'e dokunulmaz.
- `#17` kapsamında `docs/etiketleme_kilavuzu.md` içinde kurallar, `dev` örnekleri ve şemalar tanımlanır; boş veri şablonu üretimi `#19`/`#20`'ye bırakılır.

## Adımlar
- [x] 1. **`#34` M1 diyalogdan adlandırma (`gelistirici`):** `src/tvacc/naming.py`, `scripts/name_dialogue.py`, `tests/test_naming.py`; 3 `dev` klibinde `data/interim/<klip>.dialogue_names.json` üretimi ve özet tablosu.
- [x] 2. **`#17` Etiketleme kılavuzu (`belge`):** `docs/etiketleme_kilavuzu.md` (Genel ilkeler, Referans AD, Karakter/Konuşmacı etiketleri, Ses olayı etiketleri, Kalite kontrol ve `#21` ikinci etiketleyici kuralları).
- [x] 3. **Doğrulama (`orchestrator`):** `pytest tests/test_naming.py` (15/15 geçti), `scripts/name_dialogue.py --split dev` ve `--split test` güvenlik kilidi (exit 2), `docs/etiketleme_kilavuzu.md` tutarlılık kontrolü ve `git status` teyidi (`#39`/`#40` dosyalarına ve `Sprint Görevleri.xlsx`'e dokunulmadı).
