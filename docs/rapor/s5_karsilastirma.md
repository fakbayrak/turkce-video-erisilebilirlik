# S5: Sistem karşılaştırması (#46 uçtan uca, modüler hat, ablasyon)

Betik: `scripts/eval_systems.py`; ham sonuç: `data/processed/eval_systems.json`. 6 klip, 137 boşluk (insan 56, gümüş 81). Metrikler referansı dolu boşluklarda (sistem boşsa 0 sayılır); doldurma ve doğru susma sırasıyla referansı dolu / boş boşluklarda oran.

## 1. #46 tablosu: insan alt kümesi (ANA SONUÇ)
| Sistem | n_boşluk | Doldurma | Doğru susma | Hece sığma | chrF | BERTScore F1 | BLEU-4 | SRL F1 |
|---|---|---|---|---|---|---|---|---|
| e2e:gemini-3.1-pro | 137 | 0.907 | 0.692 | 1.000 | 0.188 | 0.541 | 0.042 | 0.120 |
| e2e:gemini-3.8-flash | 137 | 0.581 | 0.769 | 1.000 | 0.138 | 0.342 | 0.026 | 0.105 |
| e2e:qwen3.5-omni-plus | 137 | 1.000 | 0.000 | 0.875 | 0.207 | 0.607 | 0.039 | 0.100 |
| e2e:qwen3-omni-flash | 137 | 1.000 | 0.000 | 0.804 | 0.206 | 0.563 | 0.029 | 0.056 |
| modular:son | 134 | 1.000 | 0.154 | 1.000 | 0.223 | 0.619 | 0.062 | 0.124 |

`modular:son` = mevcut en güncel modüler çıktı (`fit.2v5-gemini-3.1-pro-preview.deepseek-chat.json`); cd klibinde bu dosya yok, 134 boşluk. Doğru susma n=13 (insan), yani çok küçük örnek.

## 2. Gümüş alt küme (UYARI: referanslar Gemini 3.1 Pro ile üretildi, Gemini tabanlı sistemler kayrılır)
| Sistem | n_boşluk | Doldurma | Doğru susma | Hece sığma | chrF | BERTScore F1 | BLEU-4 | SRL F1 |
|---|---|---|---|---|---|---|---|---|
| e2e:gemini-3.1-pro | 137 | 0.957 | 0.083 | 1.000 | 0.275 | 0.620 | 0.110 | 0.237 |
| e2e:gemini-3.8-flash | 137 | 0.551 | 0.167 | 0.979 | 0.177 | 0.353 | 0.047 | 0.108 |
| e2e:qwen3.5-omni-plus | 137 | 1.000 | 0.000 | 0.938 | 0.243 | 0.615 | 0.051 | 0.139 |
| e2e:qwen3-omni-flash | 137 | 1.000 | 0.000 | 0.852 | 0.184 | 0.555 | 0.035 | 0.036 |
| modular:son | 134 | 0.925 | 0.091 | 1.000 | 0.173 | 0.542 | 0.049 | 0.109 |

## 3. Serbest koşul (zaman damgalı, boşluksuz): çakışma ölçüsü
| Model | Çakışma (sn) | Toplam AD (sn) | Oran |
|---|---|---|---|
| gemini-3.1-pro | 53.1 | 595 | 0.089 |
| gemini-3.8-flash | 18.7 | 296 | 0.063 |
| qwen3-omni-flash | 108.9 | 525 | 0.208 |
| qwen3.5-omni-plus | 96.9 | 712 | 0.136 |

## 4. Ablasyon (AS2)
Koşullar (6 klip, 137 boşluk; aynı model/bayraklar, tek koşu): tam = M1+M2(yakın)+M3; m2siz = diyalog bağlamı yok; genis = geniş diyalog bağlamı; m1siz = ad/işaret yok; m3suz = `betimleme_ham` (sığdırma öncesi). İnsan alt kümesi (doldurma n=43, susma n=13):

| koşul | Doldurma | Doğru susma | Hece sığma | chrF | BERTScore | SRL F1 | chrF farkı (koşul−tam), Wilcoxon p |
|---|---|---|---|---|---|---|---|
| tam | 0,930 | 0,538 | 0,978 | 0,226 | 0,562 | 0,106 | — |
| m2siz | 0,907 | 0,462 | 0,957 | 0,261 | 0,561 | 0,163 | +0,035, p=0,029 |
| genis | 0,930 | 0,538 | 0,978 | 0,245 | 0,564 | 0,170 | +0,018, p=0,66 |
| m1siz | 0,907 | 0,538 | 0,978 | 0,276 | 0,573 | 0,205 | +0,050, p=0,054 |
| m3suz | 0,907 | 0,538 | — (ham n=45, tam n=46; karşılaştırılamaz) | 0,222 | 0,556 | 0,106 | −0,004, p=0,18 |

BERTScore farklarının hiçbiri anlamlı değil (p≥0,10); doldurma farkları McNemar p=1,0. Tüm boşluklarda (n=112) hiçbir chrF/BERTScore farkı anlamlı değil (p≥0,17). `m2siz` p=0,029 Bonferroni (4 karşılaştırma, eşik 0,0125) sonrası anlamlı değil. M1/M2'yi kaldırmak örtüşmeyi düşürmedi; nedenler için sonuc_raporu.md bölüm 3.11.

## 5. Yorum
- İnsan alt kümesinde chrF/BLEU/SRL değerleri tüm sistemlerde düşük (chrF 0.14-0.22, SRL F1 0.06-0.12); sistemler arası farklar küçük, güven aralığı verilmedi, sıralama temkinli okunmalı.
- Qwen omni modelleri her boşluğu doldurur (susma 0.0); Gemini 3.1 Pro insan boşluklarında susmayı kısmen yapar (0.69). Gemini flash çok boşluk atlar (doldurma 0.58).
- Modüler hat insanda en yüksek chrF (0.223) ve BERTScore (0.619) değerlerine sahip, hece sınırına tam uyar; ancak susma zayıf (0.15).
- Qwen omni modelleri hece sınırını aşıyor (sığma 0.80-0.88); Gemini ve modüler hat sığıyor.

## 6. Sınırlılıklar
- İnsan alt kümesi küçük (43 dolu, 13 boş boşluk); anlamlılık testi ve aralık yok (tek koşu, her sistem tek çıktı).
- Gümüş referans Gemini kaynaklı; yalnız bilgi amaçlı.
- SRL çıkarımı DeepSeek, önbellekli; yeni 703 çağrı.
- Ablasyonun `tam` koşulu AS1 adlandırma hatasını içerir; yeniden koşu yok.
- Modüler hat çıktısı geliştirme sürecinde üretilmiş eski koşudur; ablasyondaki `tam` ile aynı olmayabilir.
