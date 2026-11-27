# Agent mimarisi (2026-11-27)

Amaç: projeyi bir orchestrator ve uzman subagent'larla paralel yürütmek.

## Orchestrator
`.claude/agents/orchestrator.md`, Opus, orta efor. Ana oturum bu agent olarak açılır (`.claude/settings.json` içinde `"agent": "orchestrator"`; tek seferlik değiştirmek için `claude --agent <ad>`).
Planlar, onay alır, karar verir; işleri subagent'lara dağıtır, bağımsız işleri paralel başlatır; sonuçları birleştirir. Görev tablosu ve commit yalnız onda.

## Subagent'lar (hepsi Sonnet, düşük efor)
| Agent | Görev | Sahip olduğu dosyalar | Görevler |
|---|---|---|---|
| ses | WhisperX, konuşmacı ayrımı, VAD, boşluk tespiti, SRT, AudioSet, ses yerleştirme | scripts/transcribe.py, find_gaps.py, render_ad.py; src/tvacc/gaps.py (boşluk kısmı), mix.py, yeni subtitles.py, audio_events.py | #10, #11, #15, #16, #36 |
| betimleme | VLM betimleme hattı ve istemleri, M2 diyalog bağlamı | src/tvacc/describe.py, two_stage.py; scripts/describe_*.py | #12, #35, #42 |
| sikistirma | Hece sayacı, sığdırma, sentetik veri, TURNA | src/tvacc/fit.py, gaps.py hece fonksiyonları, tests/test_syllables.py, fit_descriptions.py, yeni eğitim betikleri | #13, #38-41 |
| karakter | Yüz kümeleme, kadro eşleme, diyalogdan adlandırma | yeni src/tvacc/faces.py, naming.py | #33, #34, #37 |
| api | LLM/VLM/TTS sağlayıcı entegrasyonu, kota, önbellek | src/tvacc/llm.py, tts.py, configs/models.toml, check_env.py, check_llm.py, tts_*.py | #46 ve altyapı |
| degerlendirme | Olay yakalama, halüsinasyon, SRL metriği, BLEU/chrF/BERTScore, korelasyon, ablasyon | src/tvacc/evaluate.py, yeni metrik modülleri, evaluate_ad.py | #24, #28-30, #45 |
| gorsellestirme | Grafik, tablo, diyagram, demo videosu | notebooks/, docs/figures/ | #51 |
| belge | Rapor, kılavuz, rubrik, e-posta taslakları, .docx | docs/ (plans hariç), *.docx | #6, #17, #23, #49-50 |
| arastirma | Web araştırması, literatür, kaynakça doğrulama; kod yazmaz | docs/notes/ | #7 desteği |

## Ortak kurallar (her agent tanımında)
- Subagent commit/push yapmaz, .env'e dokunmaz, sahibi olmadığı dosyayı düzenlemez; gereken değişikliği raporda bildirir.
- Kod yazan iki agent aynı anda çalışıyorsa her biri ayrı worktree'de; birleştirme orchestrator'da.
- Kota: ElevenLabs (40k karakter/ay), Gemini (~17 çağrı/gün) ve ücretli VLM çağrıları orchestrator onayı olmadan yapılmaz; rapor çağrı sayısını içerir.
- Ortam tuzakları her tanımda kısaca.
- Rapor: önce sonuç; değişen dosyalar; varsayımlar; kontrol edilmeyenler.
- Orchestrator'ın görevlendirmesi, global kurallardaki "plan onayı" yerine geçer.

## Ek
- ponytail plugin'i (DietrichGebert/ponytail 5.3.3) kullanıcı kapsamında kuruldu; kuralları subagent'lara da eklenir.

## Doğrulama
`claude agents` listesinde 10 agent; iki subagent'a paralel salt okuma görevi, ikisi de Sonnet ile yanıt verir.
