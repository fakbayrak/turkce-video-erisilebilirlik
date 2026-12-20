# Uçtan uca çok kipli LLM karşılaştırması: aday araştırması (20 Aralık 2026)

Tüm fiyatlar 20.12.2026'da resmi sayfalardan okundu; sayfalar sık değişir, çağrıdan önce yeniden kontrol edin.

## 1. Gemini (Vertex AI)
- Model kimliği `gemini-3.1-pro-preview`; girdi: metin, görüntü, ses, video; çıktı: metin. Kaynak: https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/3-1-pro
- Video: Gemini 3'te 1 kare/sn, kare başı 70 token (varsayılan), `MEDIA_RESOLUTION_HIGH` 280; her kareye ~5 zaman damgası tokeni. Yani ~75 tok/sn. Ses ayrıca faturalanır. Kaynak: https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/video-understanding
- Ses: 25 token/sn (fiyat sayfası). Kaynak: https://cloud.google.com/vertex-ai/generative-ai/pricing
- Girdi yolu: satır içi (inline) en çok 256 MB (toplam istek 500 MiB, base64 +%33); `gs://` en çok 2 GiB; genel HTTP URL 15 MiB. Süre sınırı ~45 dk (sesli). Chat Completions (OpenAI uyumlu) desteklenir, ancak **o uçta video/ses parçası desteği doğrulanamadı**; güvenli yol yerel `google-genai` SDK'sı (vertexai=True) + `gs://`.
- "global" bölge: fiyat tablosu "Global endpoint" üzerinden veriliyor; global dışı uçlar ~%10 pahalı. Model sayfasında bölge listesi bulunamadı, global uç kullanılabilir görünüyor (doğrulanamadı: sayfada açık bölge listesi yok).
- Fiyat (global, ≤200K girdi, 1M token): 3.1 Pro Preview girdi 2,00 (ses dahil 2,00), çıktı 12,00. 3.6/3.7/3.8 Flash girdi 0,75 (ses 0,75), çıktı 3,75; **1 Ocak 2027'den itibaren ikiye katlanır** (1,50 / 7,50). 3 Flash Preview görüntü/video 0,50, ses 1,00 (çıktı fiyatı okunan kısımda yok). 3.5 Flash 1,50 / 9,00. Düşünme tokenleri çıktı fiyatından faturalanır.

## 2. Qwen-Omni (Alibaba Model Studio, Singapur / uluslararası)
Kaynaklar: https://www.alibabacloud.com/help/en/model-studio/qwen-omni , https://www.alibabacloud.com/help/en/model-studio/model-pricing , https://www.alibabacloud.com/help/en/model-studio/qwen3-omni-flash
- Video dosyasıyla birlikte sesi OpenAI uyumlu uçta `video_url` (genel URL veya `data:;base64,...`) ile alır; görsel ve ses bilgisi ayrı faturalanır. Base64 en çok 10 MB; yeniden kodlama önerisi H.264 + AAC.
- Sınırlar: `qwen3-omni-flash` 150 sn, 256 MB, 1 video (3–5 dk klipler **bölünmek zorunda**); `qwen3.5-omni-plus/flash` 1 saat, 2 GB; `qwen3.8-omni-flash` 2 saat, yalnız metin çıktısı. 3-Omni-Flash ve 3.5-Omni için `stream=True` zorunlu.
- Fiyat (USD/1M, Singapur): qwen3.5-omni-plus girdi metin/görüntü/video 1,4, ses 11, çıktı metin 8,3. qwen3.5-omni-flash 0,4 / 3 / 2,2. qwen3.8-omni-flash girdi 0,15, çıktı 0,47 (ses ayrı listelenmemiş). qwen3-omni-flash: metin 0,43, ses 3,81, görüntü/video 0,78, çıktı metin 3,06 (altı değerin eşlemesi sayfada belirsiz; bu okuma yorumdur).
- Türkçe: sayfa 119 dilde metin, 20 dilde konuşma etkileşimi diyor ama Türkçeyi adıyla saymıyor; **Türkçe desteği doğrulanamadı**, pilotla sınanmalı.
- Saniye başı token oranı sayfalarda verilmiyor; maliyet hesabı varsayıma dayanır.

## 3. Ek adaylar
- OpenAI: `gpt-realtime` girdisi metin/ses/görüntü; video yok (https://developers.openai.com/api/docs/models/gpt-realtime). API'de video+ses girdisi **bulunamadı**, aday yapılmadı (yalnız-görüntü notu: kare dizisi + ayrı ses olarak kullanılabilir ama uçtan uca değil).
- Amazon Nova 2 Omni: Artificial Analysis'te 0,30 girdi / 2,50 çıktı $/1M (üçüncü taraf, https://artificialanalysis.ai/models/nova-2-0-omni/providers). Bedrock'ta video+ses ve resmi kipe göre fiyat **doğrulanamadı**. Türkçe desteği doğrulanamadı. Yedek aday.
- Yerel: RTX 5070 Laptop 8 GB. Qwen3-Omni-30B-A3B bu belleğe sığmaz (nicemlemeyle bile, kendi bilgime göre; doğrulanmadı). Qwen2.5-Omni-3B/7B veya MiniCPM-o 2.6 (int4) sığabilir ama bu sürümler için kaynak aramadım; Türkçe kalitesi ve video+ses birlikte girdi doğrulanmadı. Ana aday yapılmadı; "ucuz alt sınır" olarak isteğe bağlı.
- Yalnız görüntü alan modeller (not): Qwen3-VL, GPT görüntü modelleri, Claude; ses ayrı verilmedikçe uçtan uca değil.

## 4. Maliyet hesabı (6 klip × 2 koşul = 12 çağrı)
Varsayım: toplam süre 25 dk = 1500 sn (aralık 20–30 dk); her klip iki kez gönderilir → 3000 sn medya. İstem yükü ~1k token × 12. Çıktı 2k × 12 = 24k token. Düşünme tokeni için ayrıca ek senaryo: çağrı başı +8k.

Gemini (video 75 + ses 25 = 100 tok/sn):
- Girdi = 3000 × 100 + 12k = 312k token.
- 3.1 Pro: 0,312 × 2 = 0,62; çıktı 0,024 × 12 = 0,29; toplam ≈ **0,91 $** (düşünme dahil 120k çıktı: 0,62 + 1,44 = ≈ 2,06 $).
- 3.6/3.8 Flash (2026 tanıtım): 0,312 × 0,75 = 0,23; çıktı 0,024 × 3,75 = 0,09; toplam ≈ **0,32 $** (düşünmeyle ≈ 0,68 $; 2027'den sonra ×2).
- 3 Flash Preview: video 225k × 0,5 = 0,11; ses 75k × 1,0 = 0,075; ≈ 0,19 $ + çıktı (fiyat doğrulanamadı).

Qwen (token oranı **varsayım**: ses 25 tok/sn, video 300 tok/sn; 3000 sn → ses 75k, video 900k; çıktı 24k):
- 3.5-omni-plus: 900k × 1,4 + 75k × 11 + 24k × 8,3 = 1,26 + 0,83 + 0,20 ≈ **2,29 $**.
- 3.5-omni-flash: 0,36 + 0,225 + 0,05 ≈ **0,64 $**.
- 3.8-omni-flash: (975k) × 0,15 + 24k × 0,47 ≈ **0,16 $**.
- 3-omni-flash (klipler ≤150 sn parçalanır; 12 çağrı yerine ~30–36): 0,70 + 0,29 + 0,07 ≈ **1,07 $**.
Bu oranlar yanlışsa Qwen sonuçları ±2–3 kat oynar; ilk çağrının `usage` alanından düzeltin. Ücretsiz kota (1M token, 90 gün) bazı Qwen modellerinde var.

## 5. Literatür (uçtan uca / MLLM ile AD)
- Venugopalan vd., "Mind The Gap (MTG-AD): Dataset and Fine-grained Evaluation for End-to-End Inline Audio Descriptions", arXiv:2610.39955, 29 Eki 2026 (ön baskı; model adları özetten doğrulanamadı). https://arxiv.org/abs/2610.39955
- Xie vd., "AutoAD-Zero: A Training-Free Framework for Zero-Shot Audio Description", arXiv:2407.15850, 2024 (ön baskı; yayın yeri sayfada yok; hakemli sürüm doğrulanamadı). https://arxiv.org/abs/2407.15850
- Shot-by-Shot: Film-Grammar-Aware Training-Free Audio Description Generation, arXiv:2504.01020, 2025 (iki aşamalı, uçtan uca değil; yayın yeri bulunamadı). https://arxiv.org/abs/2504.01020
- Ayrıca: LLM-AD arXiv:2405.00983; ADx3 arXiv:2602.02684 (iş akışı, VLM üretimi); Cue2Narrate (EMNLP 2026 ana, LongLSMDC) https://aclanthology.org/2026.emnlp-main.432.pdf — bunların içeriğini yalnız arama özetinden okudum.

## Öneri
1. Gemini 3.1 Pro (ana güçlü aday, ~1–2 $).
2. Gemini 3.6/3.8 Flash (ucuz; 2027 öncesi fiyat).
3. Qwen3.5-Omni-Plus (veya Flash); kullanıcı Qwen3-Omni istedi, ancak 150 sn sınırı yüzünden `qwen3-omni-flash` yerine 3.5/3.8 öncelikli, 3-omni-flash parçalamayla yedek.
4. İsteğe bağlı: Nova 2 Omni (fiyat/Türkçe doğrulanmadı) veya yerel MiniCPM-o/Qwen2.5-Omni.
