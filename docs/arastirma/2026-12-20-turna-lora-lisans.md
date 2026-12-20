# TURNA LoRA paylaşımı: lisans araştırması (20 Aralık 2026)

Hukuki tavsiye değildir; resmî sayfalardan okunan metne dayanır.

## 1. TURNA model kartı
- Kaynak: https://huggingface.co/boun-tabi-LMG/TURNA (ham: .../raw/main/README.md), 20.12.2026'da okundu.
- Meta veri: `license: other`; `license_name`/`license_link` yok.
- Metin: "The model is shared with the public to be used solely for non-commercial academic research purposes." Kapsam dışı: "Any commercial or malicious activity."
- Türev model/adaptör için açık bir izin ya da yasak yok. Sınırın türevlere de geçtiği varsayılmalı (ticari olmayan akademik). Atıf şartı biçimsel olarak yok; BibTeX "Coming soon!" yazıyor. Makale: arXiv 2401.14373 (ön baskı).
- Doğrulanamadı: depoda ayrı bir LICENSE dosyası var mı (kart tek kaynak olarak görüldü).

## 2. DeepSeek Terms of Use
- Kaynak: https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html (son güncelleme 27 Mart 2026).
- 4.2: çıktıların hakları kullanıcıya devredilir; 4.2(3): "training other models (such as model distillation)" yasal ve koşullara uygun olmak şartıyla serbest.
- Yayımlanan içerikte yapay zekâ üretimi olduğu belirtilmeli (3.1), etiket silinmemeli (5.3); doğruluk kullanıcıya ait (3.1, 5.1).
- Bizim kullanım (kısaltma verisi üretip küçük model eğitmek, paylaşmak) izinli görünüyor. Belirsizlik: 3.5/3.6'daki tersine mühendislik ve otomatik kazıma maddeleri ile damıtma izni arasındaki ilişki metinde açıklanmamış; normal API kullanımı bunun dışında.

## 3. Qwen / Alibaba Cloud Model Studio
- Kesin metin doğrulanamadı: Model Studio ürün şartları sayfası (alibabacloud.com/help/.../model-studio) 404 verdi. Arama, çıktıyı başka modeli eğitmek için kullanmayı yasaklayan bir madde göstermedi (kesin yokluk kanıtı değil).
- Kaynaklar: https://help.aliyun.com/en/model-studio/bailian-service-notes , https://help.aliyun.com/en/model-studio/related-agreements
- Qwen3-VL'yi yerelde açık ağırlıkla çalıştırdıysanız geçerli olan model kartındaki lisanstır (çoğu Qwen modeli Apache-2.0; sürümünüz için kartı doğrulayın, burada doğrulanmadı). API'den kullandıysanız Model Studio şartları geçerli.
- Veri yalnızca betimleme metni; kare ve altyazı yok, bu üçüncü taraf telif riskini azaltır.

## 4. Sonuç
- Paylaşım uygun, şu koşulla: ticari olmayan akademik amaçla ve TURNA kısıtını devralarak.
- Etiket: `license: other`, `license_name: turna-non-commercial-academic-research` (kısa bir LICENSE/kart metni ile). CC-BY-NC gibi standart bir etiket seçmeyin: TURNA'nın kendi metnini (akademik, ticari olmayan) tam yansıtmaz. `base_model: boun-tabi-LMG/TURNA` meta verisini ekleyin.
- Zorunlu/önerilen: TURNA'ya atıf (Uzunoğlu vd., arXiv 2401.14373 — yazar listesini makaleden doğrulayın); temel model bağlantısı; "ticari kullanım yasak" uyarısı; verinin DeepSeek (deepseek-chat) ile sentetik üretildiği ve yapay zekâ çıktısı olduğu; kaynak betimlemelerin Qwen3-VL ile üretildiği; çıktıların hatalı olabileceği.
- Riskler: TURNA lisansı belirsiz (türev maddesi yok); TURNA sahiplerine e-posta ile teyit en güvenlisi. Eğitim verisini ayrıca yayımlayacaksanız DeepSeek 3.1 etiketi gerekir. Qwen şartları doğrulanamadı.
