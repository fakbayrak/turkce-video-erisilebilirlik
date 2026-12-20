# Kaynakça doğrulaması (sonuc_raporu.md) — 2026-12-20

Yöntem: arXiv özet sayfaları, Crossref, ACL Anthology, ISCA, Springer, Zenodo, DeepMind/Qwen sayfaları web'den okundu. "Doğru" = künye kaynakla uyuşuyor. Üç ve daha fazla yazarda "ilk yazar vd." kullanıldı (raporun kendi kuralı; mevcut metinde AutoAD, MAD, SPICE, ArcFace, AST, BERTScore, BLEU, Soldan gibi girdiler tüm yazarları sıralıyor, bu tutarsız).

## Girdi girdi

| # | Mevcut metin | Doğrulanmış künye | Durum | Kaynak |
|---|---|---|---|---|
| 1 | Anderson, Fernando, Johnson, Gould (2016) SPICE, ECCV, DOI ...46454-1_24 | Anderson vd. (2016). SPICE. ECCV 2016, LNCS 9909, s. 382–398. DOI aynı | Doğru (vd. biçimi düzeltildi) | https://link.springer.com/doi/10.1007/978-3-319-46454-1_24 ; arXiv:1607.08822 |
| 2 | Han vd. 2023a AutoAD, CVPR 2023, arXiv:2303.16899 | Han vd. (2023a). CVPR 2023 (Highlight). Altı yazar: Han, Bain, Nagrani, Varol, Xie, Zisserman | Doğru | https://arxiv.org/abs/2303.16899 |
| 3 | Han vd. 2023b AutoAD II, ICCV 2023, arXiv:2310.06838 | Başlık: "AutoAD II: The Sequel – Who, When, and What in Movie Audio Description"; ICCV 2023 | Doğru | https://arxiv.org/abs/2310.06838 |
| 4 | Han vd. 2024 AutoAD III, CVPR 2024, arXiv:2404.14412 | Başlık: "AutoAD III: The Prequel – Back to the Pixels"; CVPR 2024 | Doğru | https://arxiv.org/abs/2404.14412 |
| 5 | Lo ve Wu (2011) MEANT, ACL 2011, bağlantı yok | ACL Anthology kimliği P11-1023, s. 220–229, ACL-HLT 2011 (Portland). Anthology başlığı "...based on semantic roles"; PDF başlığı "...via semantic frames" (rapordaki başlık PDF sürümü). DOI: doğrulanamadı (Anthology DOI'si bu aramada görülmedi; tahmin edilmedi) | Düzeltildi (bağlantı eklendi) | https://aclanthology.org/P11-1023/ |
| 6 | Soldan vd. 2022 MAD, CVPR 2022, arXiv:2112.00431 | Yedi yazar doğru (Soldan, Pardo, Alcázar, Caba Heilbron, Zhao, Giancola, Ghanem); CVPR 2022 | Doğru (vd. biçimi) | https://arxiv.org/abs/2112.00431 |
| 7 | Venugopalan vd. (2026) MTG-AD, arXiv:2610.39955 (ön baskı) | Sekiz yazar (Venugopalan, Tan, Roper, Tobin, Kast, Martin, Sepah, Pavel). arXiv sayfası "NeurIPS 2026 Evaluations & Datasets Track" gönderimi diyor ve dergi künyesi olarak NeurIPS 2026'yı listeliyor; kabul/ciltli yayın durumu arXiv sayfasından kesin değil, bu nedenle "arXiv ön baskı, NeurIPS 2026 E&D" yazıldı | Doğru (venue notu eklendi) | https://arxiv.org/abs/2610.39955 |
| 8 | Xie vd. (2024) AutoAD-Zero, arXiv ön baskı | Hakemli yayını var: ACCV 2024, s. 2265–2281 (CVF Open Access). arXiv sayfasında venue yok | Düzeltildi (ACCV 2024 eklendi) | https://openaccess.thecvf.com/content/ACCV2024/html/Xie_AutoAD-Zero_A_Training-Free_Framework_for_Zero-Shot_Audio_Description_ACCV_2024_paper.html ; https://arxiv.org/abs/2407.15850 |
| 9 | Shot-by-Shot (2025), yazar listesi yok, ön baskı | Xie, Han, Bain, Nagrani, Khandelwal, Varol, Xie, Zisserman. "Shot-by-Shot: Film-Grammar-Aware Training-Free Audio Description Generation". ICCV 2025 (arXiv sayfasındaki not). "Bilinen açık" kapandı | Düzeltildi (yazar ve venue bulundu) | https://arxiv.org/abs/2504.01020 |
| 10 | Bain vd. (2023) WhisperX, Interspeech 2023, arXiv:2303.00747 | Bain, Huh, Han, Zisserman. Yazar sayısı 4, "vd." uygun. Interspeech 2023 | Doğru | https://arxiv.org/abs/2303.00747 |
| 11 | Bredin vd. (2020) pyannote.audio, ICASSP 2020, DOI ...9052974 | 10 yazar, ilk yazar Bredin; başlık Crossref'te "Pyannote.Audio: Neural Building Blocks for Speaker Diarization" | Doğru | https://doi.org/10.1109/ICASSP40776.2020.9052974 |
| 12 | Deng, Guo, Xue, Zafeiriou (2019) ArcFace, CVPR 2019, arXiv:1801.07698 | CVPR 2019 sürümü dört yazarlı (Deng, Guo, Xue, Zafeiriou) ve doğru. arXiv v4 ise TPAMI sürümü, altı yazarlı (Yang, Kotsia eklenmiş); rapor CVPR'a atıf yapıyorsa künye uyumlu. CVPR DOI'si bu taramada bakılmadı | Doğru (vd. biçimi); CVPR DOI doğrulanamadı | https://arxiv.org/abs/1801.07698 |
| 13 | Gemmeke vd. (2017) AudioSet, ICASSP 2017, DOI ...7952261 | 8 yazar, ilk Gemmeke; başlık "Audio Set: An ontology and human-labeled dataset for audio events" | Doğru | https://doi.org/10.1109/ICASSP.2017.7952261 |
| 14 | Gong, Chung, Glass (2021) AST, Interspeech 2021, DOI ...2021-698 | Üç yazar, pp. 571–575, DOI doğrulandı | Doğru (vd. biçimi) | https://www.isca-archive.org/interspeech_2021/gong21b_interspeech.html ; arXiv:2104.01778 |
| 15 | Hu vd. (2022) LoRA, ICLR 2022, arXiv:2106.09685 | Hu ve yedi ortak yazar (Microsoft). arXiv sayfasında venue yazmıyor; ICLR 2022 bilgisi bu taramada arXiv'den teyit edilemedi | Künye doğru; ICLR 2022 doğrulanamadı (arXiv sayfasından) | https://arxiv.org/abs/2106.09685 |
| 16 | Radford vd. (2023) Whisper, ICML 2023, arXiv:2212.04356 | Radford, Kim, Xu, Brockman, McLeavey, Sutskever. arXiv sayfasında venue yok; ICML 2023 (PMLR) bilgisi bu taramada doğrulanamadı | Künye doğru; venue doğrulanamadı | https://arxiv.org/abs/2212.04356 |
| 17 | Reimers ve Gurevych (2019) "Sentence-BERT" | Tam başlık: "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks". EMNLP-IJCNLP 2019 | Düzeltildi (tam başlık) | https://doi.org/10.18653/v1/D19-1410 |
| 18 | Schweter (2020) BERTurk, DOI zenodo.3770924 | Zenodo kaydı: Stefan Schweter, "BERTurk – BERT models for Turkish", 27 Nisan 2020, yazılım sürümü 1.0.0 | Doğru | https://zenodo.org/records/3770924 |
| 19 | Uludoğan vd. (2024) TURNA, arXiv ön baskı | Altı yazar (Uludoğan, Yirmibeşoğlu Balal, Akkurt, Türker, Güngör, Üsküdarlı). Hakemli: Findings of ACL 2024 | Düzeltildi (venue eklendi) | https://arxiv.org/abs/2401.14373 |
| 20 | Krippendorff (2011), Departmental Papers (ASC), UPenn | Doğru: Annenberg School for Communication, 25.01.2011 | Doğru | https://repository.upenn.edu/asc_papers/43 |
| 21 | McNemar (1947), Psychometrika 12(2), 153–157 | Doğru; DOI doğrulandı | Doğru | https://link.springer.com/doi/10.1007/BF02295996 |
| 22 | Papineni vd. (2002) BLEU, ACL 2002 | Dört yazar (Papineni, Roukos, Ward, Zhu); ACL 2002 (Crossref tarih alanı 2001 gösteriyor, konferans Temmuz 2002; 2002 korunmalı) | Doğru (vd. biçimi) | https://doi.org/10.3115/1073083.1073135 |
| 23 | Popović (2015) chrF, WMT 2015 | Tek yazar, WMT 2015 Lizbon, s. 392–395, DOI doğrulandı | Doğru | https://aclanthology.org/W15-3049/ |
| 24 | Zhang vd. (2020) BERTScore, ICLR 2020, arXiv:1904.09675 | Beş yazar; ICLR 2020 | Doğru | https://arxiv.org/abs/1904.09675 |
| 25 | Qwen3-Omni, Gemini 3.1 Pro, qwen3.5-omni, Vertex: "resmî sayfalar" | Gemini 3.1 Pro: DeepMind model kartı, Şubat 2026. Qwen3-Omni: Xu vd. (2025), arXiv:2509.17765 (Jin Xu + 37 yazar, Qwen Team). qwen3.5-omni ve Vertex fiyat sayfaları bu taramada bakılmadı | Düzeltildi (Qwen3-Omni, Gemini 3.1 Pro künye); qwen3.5-omni doğrulanamadı | https://arxiv.org/abs/2509.17765 ; https://deepmind.google/models/model-cards/gemini-3-1-pro/ |

## Rapor metninde atıf var, kaynakçada eksik / tersi

- Metinde atıflı ve kaynakçada olan eksik yok (Soldan, Han x3, Xie, Lo-Wu, Anderson, Bain, Radford, Bredin, Gong, Deng, Hu, Papineni, Popović, McNemar hepsi var). Bölüm 2.3'te Shot-by-Shot "(2025)" yazar-yılsız; "Xie vd., 2025" yapılmalı.
- Kaynakçada var ama aranan atıf kalıbıyla metinde bulunmayanlar: Gemmeke (AudioSet), Reimers, Schweter, Uludoğan, Krippendorff, Zhang (BERTScore) için `(Yazar, yıl)` kalıbı grep ile bulunmadı; metinde başka biçimde (ör. "TURNA", "BERTScore") anılıyor olabilir. Atıf eklenmeli ya da kaynakça girdisi kaldırılmalı.
- Metinde ad olarak geçip kaynakçası olmayanlar: Qwen-VL / Qwen3-VL (Bai vd., 2025, arXiv:2511.21631), Qwen3-Omni (Xu vd., 2025), Gemini 3.1 Pro (model kartı), DeepSeek, GLM, Kimi, Claude. Qwen3-VL: Shuai Bai + 63 yazar, Qwen Team, arXiv:2511.21631 (https://arxiv.org/abs/2511.21631). "Gemini teknik raporu" için 3.1 Pro model kartı yeterli; Gemini 2.5 raporu Comanici vd. (2025), arXiv:2507.06261 yalnızca 2.5 ailesini kapsar, 3.1 için uygun değil.
- Cue2Narrate: raporda geçmiyor. Doğrulandı: Gupta, Arora, Tombari, Rohrbach, Rohrbach (2026). "From Visual Cues to Spoken Narration: Rethinking Audio Description". EMNLP 2026, s. 9913–9938. https://aclanthology.org/2026.emnlp-main.432/. 2.3'e eklemeye değer (iki aşamalı, LongLSMDC).
- Haurilet vd. 2016: raporda geçmiyor. Bulunan: Haurilet, Tapaswi, Al-Halah, Stiefelhagen (2016), "Naming TV Characters by Watching and Analyzing Dialogs", WACV 2016. Kimin atfedildiği görevde belirtilen bu kaynağın AD ile doğrudan ilgisi yok (karakter adlandırma); karakter adlandırma bölümüne uygunsa eklenebilir. Künyeyi ben yalnızca KIT sayfası/poster aramasından teyit ettim, DOI doğrulanamadı.
- SRL ile ilgili kaynaklar (ör. SRL tanımı, PropBank): raporda atıf yok; MEANT ve SPICE yeterli. Eklenmek istenirse ayrıca doğrulanmalı (bu taramada aranmadı).
- CRITIC (AutoAD-Zero'nun metriği): raporda atıf yok; AutoAD-Zero makalesinde tanıtılıyor.

## "Türkçe için ilk" iddiası (bölüm 2.3)

Tarama kısa. Bulunan Türkçe işler hiçbiri tam otomatik sesli betimleme hattı değil:
- Citamak vd. (2021) MSVD-Turkish, Machine Translation dergisi: Türkçe video altyazılama veri kümesi, betimleme değil. arXiv:2012.07098. https://arxiv.org/abs/2012.07098
- Soğukpınar Gül ve Sayar (2026), Gazi Univ. J. Sci. Part A 13(1): BLIP kare altyazısı + FLAN-T5 ile Türkçe video anlatısı; çıktı metin, ses/zaman uyumu yok, SRL yok. https://dergipark.org.tr/en/pub/gujsa/article/1839173
- Dokuz Eylül çıkışlı 2020 bir sistem: bulut tabanlı görüntü tanıma, İngilizce çıktıyı Türkçeye çevirip sese dönüştürüyor. Künyesi okunamadı (PDF çözülemedi), "doğrulanamadı".
- İnsan yazımı AD üzerine Türkiye çalışmaları (British Journal of Visual Impairment 2023, 41(1), 130–142) otomatik değil.

Sonuç: Hece bütçeli sığdırma + karakter adlandırma + SRL değerlendirmesini birleştiren Türkçe bir hat bulunamadı; ancak tarama kapsamlı değil (Google Scholar/DergiPark/TÜBİTAK tez arşivi taranmadı). Mevcut hedge ifadesi ("bilindiği kadarıyla", okuma listesine dayanır) uygun; "ilk" yerine "bulabildiğimiz kadarıyla Türkçe için bu üçünü birleştiren bir çalışma görmedik, ancak Türkçe video betimleme (MSVD-Turkish; Soğukpınar Gül ve Sayar, 2026) ve çeviri tabanlı bir sesli betimleme prototipi vardır" biçimine getirilmesi önerilir.

## Rapora yapıştırılabilir düzeltilmiş kaynakça

`†` işaretleri kaldırılabilir (girdiler doğrulandı); üç ve daha fazla yazarda "vd." kullanıldı.

**Sesli betimleme ve çok kipli modeller**
- Anderson, P. vd. (2016). SPICE: Semantic propositional image caption evaluation. *ECCV 2016*, LNCS 9909, 382–398. https://doi.org/10.1007/978-3-319-46454-1_24
- Gupta, A. vd. (2026). From visual cues to spoken narration: Rethinking audio description (Cue2Narrate). *EMNLP 2026*, 9913–9938. https://aclanthology.org/2026.emnlp-main.432/ (yalnız metinde anılırsa)
- Han, T. vd. (2023a). AutoAD: Movie description in context. *CVPR 2023.* https://arxiv.org/abs/2303.16899
- Han, T. vd. (2023b). AutoAD II: The sequel – Who, when, and what in movie audio description. *ICCV 2023.* https://arxiv.org/abs/2310.06838
- Han, T. vd. (2024). AutoAD III: The prequel – Back to the pixels. *CVPR 2024.* https://arxiv.org/abs/2404.14412
- Lo, C. ve Wu, D. (2011). MEANT: An inexpensive, high-accuracy, semi-automatic metric for evaluating translation utility based on semantic roles. *ACL-HLT 2011*, 220–229. https://aclanthology.org/P11-1023/
- Soldan, M. vd. (2022). MAD: A scalable dataset for language grounding in videos from movie audio descriptions. *CVPR 2022.* https://arxiv.org/abs/2112.00431
- Venugopalan, S. vd. (2026). Mind the gap (MTG-AD): Dataset and fine-grained evaluation for end-to-end inline audio descriptions. arXiv:2610.39955 (NeurIPS 2026 Evaluations & Datasets Track'e gönderilmiş; ön baskı). https://arxiv.org/abs/2610.39955
- Xie, J. vd. (2024). AutoAD-Zero: A training-free framework for zero-shot audio description. *ACCV 2024*, 2265–2281. https://openaccess.thecvf.com/content/ACCV2024/html/Xie_AutoAD-Zero_A_Training-Free_Framework_for_Zero-Shot_Audio_Description_ACCV_2024_paper.html
- Xie, J. vd. (2025). Shot-by-Shot: Film-grammar-aware training-free audio description generation. *ICCV 2025.* arXiv:2504.01020. https://arxiv.org/abs/2504.01020

**Ses, görüntü ve dil modelleri**
- Bai, S. vd. (2025). Qwen3-VL technical report. arXiv:2511.21631 (ön baskı). https://arxiv.org/abs/2511.21631
- Bain, M. vd. (2023). WhisperX: Time-accurate speech transcription of long-form audio. *Interspeech 2023.* https://arxiv.org/abs/2303.00747
- Bredin, H. vd. (2020). Pyannote.audio: Neural building blocks for speaker diarization. *ICASSP 2020.* https://doi.org/10.1109/ICASSP40776.2020.9052974
- Deng, J. vd. (2019). ArcFace: Additive angular margin loss for deep face recognition. *CVPR 2019.* https://arxiv.org/abs/1801.07698
- Gemmeke, J. F. vd. (2017). Audio Set: An ontology and human-labeled dataset for audio events. *ICASSP 2017.* https://doi.org/10.1109/ICASSP.2017.7952261
- Gong, Y. vd. (2021). AST: Audio Spectrogram Transformer. *Interspeech 2021*, 571–575. https://doi.org/10.21437/Interspeech.2021-698
- Google DeepMind (2026). Gemini 3.1 Pro model card. https://deepmind.google/models/model-cards/gemini-3-1-pro/
- Hu, E. J. vd. (2022). LoRA: Low-rank adaptation of large language models. *ICLR 2022* (venue arXiv sayfasından teyit edilemedi). arXiv:2106.09685. https://arxiv.org/abs/2106.09685
- Radford, A. vd. (2023). Robust speech recognition via large-scale weak supervision. *ICML 2023* (venue arXiv sayfasından teyit edilemedi). arXiv:2212.04356. https://arxiv.org/abs/2212.04356
- Reimers, N. ve Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese BERT-networks. *EMNLP-IJCNLP 2019.* https://doi.org/10.18653/v1/D19-1410
- Schweter, S. (2020). BERTurk – BERT models for Turkish (yazılım, v1.0.0). Zenodo. https://doi.org/10.5281/zenodo.3770924
- Uludoğan, G. vd. (2024). TURNA: A Turkish encoder-decoder language model for enhanced understanding and generation. *Findings of ACL 2024.* arXiv:2401.14373. https://arxiv.org/abs/2401.14373
- Xu, J. vd. (2025). Qwen3-Omni technical report. arXiv:2509.17765 (ön baskı). https://arxiv.org/abs/2509.17765

**Türkçe ilgili çalışmalar (2.3'e eklenirse)**
- Citamak, B. vd. (2021). MSVD-Turkish: A comprehensive multimodal dataset for integrated vision and language research in Turkish. *Machine Translation.* https://doi.org/10.1007/s10590-021-09276-y (DOI bağlantısı arama sonucundaki Springer URL'sinden çıkarıldı; ayrıca açılmadı)
- Soğukpınar Gül, Ö. ve Sayar, A. (2026). Transforming frame-based video descriptions into text using large language models. *Gazi Univ. J. Sci. Part A, 13*(1). https://doi.org/10.54287/gujsa.1839173

**Değerlendirme ve istatistik**
- Krippendorff, K. (2011). Computing Krippendorff's alpha-reliability. *Departmental Papers (ASC)*, University of Pennsylvania. https://repository.upenn.edu/asc_papers/43
- McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika, 12*(2), 153–157. https://doi.org/10.1007/BF02295996
- Papineni, K. vd. (2002). BLEU: A method for automatic evaluation of machine translation. *ACL 2002.* https://doi.org/10.3115/1073083.1073135
- Popović, M. (2015). chrF: Character n-gram F-score for automatic MT evaluation. *WMT 2015*, 392–395. https://doi.org/10.18653/v1/W15-3049
- Zhang, T. vd. (2020). BERTScore: Evaluating text generation with BERT. *ICLR 2020.* https://arxiv.org/abs/1904.09675
