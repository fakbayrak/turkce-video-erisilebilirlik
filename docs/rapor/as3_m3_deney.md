# AS3 Deneyi: Konuşma Boşluğu Sığdırma — Büyük LLM ve Damıtılmış TURNA Karşılaştırması

## Özet

AS3 deneyi, sesli betimlemede konuşma boşluğuna sığmayan ifadelerin daraltılmasında damıtılmış 1,1B parametreli yerel modelin (`turna_m3`) yalnızca TTS hızlandırmaya (`tts_only`) ve büyük bulut LLM tabanlarına (`llm_fit`, `llm_best_of_n`) karşı performansını test eder. Üç test klibindeki 49 taşan (`overflow`) boşlukta `turna_m3`, sıfır API çağrısıyla `tts_only` tabanını tüm sığma ölçütlerinde istatistiksel olarak anlamlı biçimde geçer (`1,0×` TTS sığma `%81,6` vs `%20,4`, $p = 1,9 \times 10^{-9}$; `1,2×` TTS sığma `%95,9` vs `%53,1`, $p = 9,5 \times 10^{-7}$). Gerçek `edge` TTS sığma oranları (`%81,6` / `%95,9`) ve BERTScore F1 (`0,826`) açısından `turna_m3`, büyük `deepseek-chat` tabanlarıyla (`llm_fit`: `%77,6` / `%93,9`, F1 `0,828`, 81 çağrı; `llm_best_of_n`: `%85,7` / `%98,0`, F1 `0,808`, 49 çağrı) istatistiksel olarak denk performans verir (McNemar $p \ge 0,727$); ayrıca BERTScore Precision (`0,913`) değerinde her iki LLM tabanından anlamlı biçimde yüksek ve GPT-2 NLL değerinde (`5,56`) `llm_best_of_n` tabanından (`5,82`) anlamlı biçimde düşük (daha akıcı) sonuç üretir. Buna karşın `turna_m3`, özellikle `<3,0 sn` kısa boşluklarda (`1,2×` sığma `%84,6`) ve çok-eylemli cümlelerde özne-yüklem/nesne kaynaşması, renk halüsinasyonu ve aşırı kısaltma gibi kritik nitel hata modları taşır.

---

## 1. Deney Kurulumu

- **Veri ve bölünme:** `data/annotations/splits.json` test bölümündeki üç klibin ham, sıkıştırılmamış VLM betimleme çıktıları kullanıldı:
  - `sivas_bzOjtoGhtqM_3000`: 26 dolu boşluk (21 taşan)
  - `bavul_hYKtmYgIqZo_30`: 23 dolu boşluk (14 taşan)
  - `teamul_3HFwnZfNlSs_300`: 27 dolu boşluk (14 taşan)
  - Toplam: **76 dolu boşluk**, **49 taşan (`overflow`) boşluk** (`27` boşluk baştan hece bütçesine sığmaktadır).
- **Dondurulmuş modeller ve eşit girdi:** Tüm sistemler ve parametreler (`models/turna-m3-lora/`, `fit.py`, `m3_baselines.py`, `turna_compress.py`) deney öncesinde donduruldu; test sonuçlarına göre ayar değişikliği yapılmadı. Dört yöntemin tamamı aynı girdiyle (`original` betimleme metni, `priority=""`, `max_syl = capacity(duration, engine="edge", fast=True)`, `lead=0,10 sn`, `tail=0,05 sn`, maksimum hız `1,2×`) değerlendirildi.
- **Karşılaştırılan yöntemler:**
  1. `tts_only`: Metni değiştirmeden kopyalar; yalnızca TTS hızlandırmayla (`1,0×–1,2×`) sığdırmaya çalışır (0 API çağrısı).
  2. `llm_fit`: `deepseek-chat` ile hedef hece sayısına sığdırma ve taşma halinde en fazla 2 yeniden deneme (`max_retries=2`); taşan 49 boşlukta toplam **81** LLM çağrısı.
  3. `llm_best_of_n`: `deepseek-chat` ile tek çağrıda `N=5` aday üretip `count_syllables` ile `<= max_syl` sığan en uzun (en çok bilgi koruyan) adayı seçme; taşan 49 boşlukta toplam **49** LLM çağrısı.
  4. `turna_m3`: Damıtılmış yerel TURNA + LoRA modeli (`models/turna-m3-lora`, `num_beams=4`, `retry_step=2`, `max_new_tokens=96`); **0** LLM çağrısı (taşan 49 boşluk için toplam 57 üretim denemesi).
  - Deney boyunca toplam **130** DeepSeek API çağrısı yapıldı; toplam deney süresi 1001,26 sn'dir (`bertscore`: 4,41 sn, `fluency`: 56,98 sn).
- **Ölçütler:**
  - **Süre ve sığma (`edge`, `kadin` sesi):** Hece bütçesine sığma (`syl_fit`), ilk denemede sığma (`attempt1_fit`), gerçek TTS `1,0×` sığma, gerçek TTS `1,2×` sığma, uygulanan TTS hızı (`mean_rate`), metnin boşluğa sığması için gereken teorik hız (`mean_needed_rate`), ortalama hece sayısı ve sıkıştırma oranı (`çıkış hecesi / giriş hecesi`).
  - **Anlam koruması:** BERTurk tabanlı BERTScore **Precision (P)**, **Recall (R)** ve **F1** ayrı ayrı raporlandı.
  - **Akıcılık ve biçim:** Yerel `ytu-ce-cosmos/turkish-gpt2` ile ortalama token NLL ve medyan Perplexity (PPL) ölçüldü; ayrıca kural tabanlı `kept_verb` (orijinalin son sözcük yüklem kökünün korunması), `kip_kaymasi`, `bozuk_bicim` ve boş çıktı oranları hesaplandı. Orijinal ham metinlerin (`original_reference`) NLL / medyan PPL değerleri `overflow` kümesinde `4,98` / `137,5`, `all` kümesinde `5,00` / `139,5`'tir.

---

## 2. Ana Sonuçlar

### Tablo 1: Birincil Küme — Taşan (`overflow`, n=49) Boşluklar

| Ölçüt | `tts_only` | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|---|
| Hece sığma (`syl_fit`) | %0,0 | %91,8 | %87,8 | %83,7 |
| 1. deneme sığma (`attempt1_fit`) | — | %51,0 | %87,8 | %83,7 |
| Gerçek TTS `1,0×` sığma | %20,4 | %77,6 | %85,7 | %81,6 |
| Gerçek TTS `1,2×` sığma | %53,1 | %93,9 | %98,0 | %95,9 |
| Ort. uygulanan TTS hızı | 1,135× | 1,036× | 1,020× | 1,022× |
| Ort. gereken TTS hızı | 1,446× | 0,876× | 0,780× | 0,799× |
| Ort. hece sayısı | 34,3 | 22,9 | 21,3 | 20,8 |
| Sıkıştırma oranı | 1,000 | 0,681 | 0,637 | 0,616 |
| BERTScore P | 1,000 | 0,883 | 0,878 | **0,913** |
| BERTScore R | 1,000 | **0,781** | 0,751 | 0,757 |
| BERTScore F1 | 1,000 | **0,828** | 0,808 | 0,826 |
| `kept_verb` | %100,0 | %65,3 | %75,5 | %57,1 |
| Kip kayması | %0,0 | %2,0 | %2,0 | **%0,0** |
| GPT-2 NLL (ort.) | 4,98 | 5,63 | 5,82 | **5,56** |
| GPT-2 PPL (medyan) | 137,5 | 237,5 | 336,0 | **220,1** |
| Toplam LLM çağrısı | 0 | 81 | 49 | **0** |
| Ort. üretim süresi (sn/boşluk) | 0,00 | 1,11 | 3,35 | 3,62 |

Not: `bozuk_bicim`, boş çıktı (`empty_rate`) ve kopya (`copy_rate`, `tts_only` hariç) oranları taşan kümede tüm yöntemler için `%0,0`'dır.

### Tablo 2: Tüm Dolu Test Boşlukları (`all`, n=76)

Taşmayan 27 boşluk (%35,5) üç sıkıştırıcı yöntem tarafından da doğrudan kopyalandığı için (`copy_rate = %35,5`), tam test setinde yöntemler arasındaki farklar daralmakla birlikte sıralama korunmaktadır:

| Ölçüt | `tts_only` | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|---|
| Hece sığma (`syl_fit`) | %35,5 | %94,7 | %92,1 | %89,5 |
| 1. deneme sığma (`attempt1_fit`) | — | %68,4 | %92,1 | %89,5 |
| Gerçek TTS `1,0×` sığma | %44,7 | %81,6 | %86,8 | %84,2 |
| Gerçek TTS `1,2×` sığma | %69,7 | %96,1 | %98,7 | %97,4 |
| Ort. uygulanan TTS hızı | 1,092× | 1,028× | 1,018× | 1,020× |
| Ort. gereken TTS hızı | 1,178× | 0,810× | 0,749× | 0,761× |
| Ort. hece sayısı | 30,8 | 23,5 | 22,4 | 22,1 |
| Sıkıştırma oranı | 1,000 | 0,795 | 0,766 | 0,753 |
| BERTScore P / R / F1 | 1,000 / 1,000 / 1,000 | 0,924 / 0,859 / 0,889 | 0,921 / 0,840 / 0,876 | **0,944** / 0,843 / 0,888 |
| `kept_verb` / Kip kayması | %100,0 / %0,0 | %77,6 / %1,3 | %84,2 / %1,3 | %72,4 / **%0,0** |
| GPT-2 NLL / Medyan PPL | 5,00 / 139,5 | 5,42 / 201,5 | 5,55 / 236,9 | **5,37** / 208,4 |
| Toplam LLM çağrısı / Ort. süre | 0 / 0,00 sn | 81 / 0,72 sn | 49 / 2,16 sn | **0** / 2,33 sn |

### Tablo 3: Süre Kırılımı — Kısa (`<3,0 sn`, n=13) ve Uzun (`≥3,0 sn`, n=36) Taşan Boşluklar

Proje planında öngörülen kısa boşluk riski ayrı ayrı incelenmiştir (`<3,0 sn` olan 13 boşluğun tamamı taşan kümededir):

| Alt Küme & Ölçüt | `tts_only` | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|---|
| **Kısa (`<3,0 sn`, n=13)** — Hece sığma | %0,0 | %84,6 | %69,2 | %76,9 |
| Kısa — TTS `1,0×` / `1,2×` sığma | %0,0 / %7,7 | %69,2 / **%100,0** | %53,8 / %92,3 | %69,2 / %84,6 |
| Kısa — Ort. gereken hız / Ort. hece | 2,217× / 28,4 | 0,944× / 13,8 | 0,992× / 14,2 | 1,003× / 14,2 |
| Kısa — Sıkıştırma oranı | 1,000 | 0,532 | 0,540 | 0,542 |
| Kısa — BERTScore P / R / F1 | 1,000 / 1,000 / 1,000 | 0,846 / 0,704 / 0,766 | 0,857 / 0,699 / 0,769 | **0,882** / 0,701 / **0,780** |
| Kısa — GPT-2 NLL / Medyan PPL | 5,12 / 166,4 | 6,22 / 567,1 | **5,94** / **404,0** | 6,25 / 560,2 |
| **Uzun (`≥3,0 sn`, n=36)** — Hece sığma | %0,0 | %94,4 | %94,4 | %86,1 |
| Uzun — TTS `1,0×` / `1,2×` sığma | %27,8 / %69,4 | %80,6 / %91,7 | **%97,2** / **%100,0** | %86,1 / **%100,0** |
| Uzun — Ort. gereken hız / Ort. hece | 1,167× / 36,4 | 0,852× / 26,2 | 0,704× / 23,8 | 0,725× / 23,1 |
| Uzun — Sıkıştırma oranı | 1,000 | 0,736 | 0,672 | 0,643 |
| Uzun — BERTScore P / R / F1 | 1,000 / 1,000 / 1,000 | 0,896 / **0,809** / **0,850** | 0,885 / 0,770 / 0,822 | **0,924** / 0,777 / 0,843 |
| Uzun — GPT-2 NLL / Medyan PPL | 4,93 / 128,0 | 5,42 / **206,2** | 5,78 / 333,2 | **5,31** / 208,9 |

Kısa boşluklarda ham betimleme ortalama `2,217×` hız gerektirdiğinden `tts_only` neredeyse tamamen başarısız olur (`%7,7` `1,2×` sığma). Sıkıştırma ile tüm yöntemler `~%53–54` sıkıştırma düzeyine iner; ancak `llm_fit` `%100,0` `1,2×` sığma sağlarken `turna_m3` 13 boşluğun 2'sinde (`%84,6`) `1,2×` sınırını aşar ve GPT-2 NLL tüm yöntemlerde `5,94–6,25` bandına çıkarak çok kısa cümlelerde akıcılık maliyetini gösterir. Buna karşılık `≥3,0 sn` uzun boşluklarda `turna_m3` gerçek `1,2×` TTS'te `%100,0` sığmaya, `0,843` BERTScore F1'e ve `5,31` NLL'e ulaşır.

### Tablo 4: Klip Bazlı Kırılım (`overflow`)

| Klip (`overflow` n) & Yöntem | `syl_fit` | TTS `1,0×` | TTS `1,2×` | Ort. hece | BS P / R / F1 | `kept_verb` / Kip | NLL (PPL) |
|---|---|---|---|---|---|---|---|
| **Sivas 3000 (n=21)** `tts_only` | %0,0 | %19,0 | %57,1 | 34,4 | 1,000 / 1,000 / 1,000 | %100,0 / %0,0 | 5,15 (159,7) |
| Sivas 3000 `llm_fit` (32 çağrı) | %100,0 | %71,4 | %90,5 | 24,1 | 0,891 / 0,793 / 0,838 | %71,4 / %0,0 | 5,80 (288,0) |
| Sivas 3000 `llm_best_of_n` (21 çağrı) | %90,5 | %90,5 | %100,0 | 22,2 | 0,877 / 0,761 / 0,814 | %81,0 / %0,0 | 6,02 (411,4) |
| Sivas 3000 `turna_m3` (0 çağrı) | %90,5 | %71,4 | %100,0 | 21,3 | 0,905 / 0,756 / 0,822 | %57,1 / %0,0 | 5,77 (304,6) |
| **Bavul (n=14)** `tts_only` | %0,0 | %35,7 | %64,3 | 37,1 | 1,000 / 1,000 / 1,000 | %100,0 / %0,0 | 4,80 (108,2) |
| Bavul `llm_fit` (22 çağrı) | %92,9 | %85,7 | %100,0 | 24,7 | 0,890 / 0,801 / 0,843 | %64,3 / %0,0 | 5,44 (216,9) |
| Bavul `llm_best_of_n` (14 çağrı) | %92,9 | %92,9 | %92,9 | 23,3 | 0,879 / 0,762 / 0,815 | %85,7 / %0,0 | 5,95 (367,1) |
| Bavul `turna_m3` (0 çağrı) | %71,4 | %92,9 | %92,9 | 23,3 | 0,928 / 0,788 / 0,851 | %71,4 / %0,0 | 5,30 (195,0) |
| **Teamül (n=14)** `tts_only` | %0,0 | %7,1 | %35,7 | 31,4 | 1,000 / 1,000 / 1,000 | %100,0 / %0,0 | 4,90 (124,8) |
| Teamül `llm_fit` (27 çağrı) | %78,6 | %78,6 | %92,9 | 19,4 | 0,863 / 0,744 / 0,797 | %57,1 / %7,1 | 5,57 (156,6) |
| Teamül `llm_best_of_n` (14 çağrı) | %78,6 | %71,4 | %100,0 | 17,8 | 0,878 / 0,726 / 0,793 | %57,1 / %7,1 | 5,40 (168,0) |
| Teamül `turna_m3` (0 çağrı) | %85,7 | %85,7 | %92,9 | 17,4 | 0,910 / 0,727 / 0,807 | %42,9 / %0,0 | 5,50 (207,6) |

Bavul klibinde `turna_m3`'ün hece sığması `%71,4` kalmasına karşın gerçek TTS `1,0×` ve `1,2×` sığması `%92,9` olmuştur; bunun nedeni Türkçe açık/uzun seslilerle hece tahmini ile gerçek TTS okuma süresi arasındaki farktır.

---

## 3. İstatistiksel Anlamlılık (`overflow`, n=49)

İkili sığma oranları kesin iki yönlü McNemar testiyle, sürekli ölçütler ise eşleştirilmiş bootstrap (%95 güven aralığı, 5000 tekrar) ve iki yönlü Wilcoxon işaretli sıra testiyle değerlendirilmiştir.

### Tablo 5a: McNemar Kesin İki Yönlü Test Sonuçları (`overflow`, n=49)

| Karşılaştırma (A vs B) | `syl_fit` (A / B / diff / $p$) | TTS `1,0×` (A / B / diff / $p$) | TTS `1,2×` (A / B / diff / $p$) |
|---|---|---|---|
| `turna_m3` vs `tts_only` | 41 / 0 / +0,837 / **$9,1 \times 10^{-13}$** | 30 / 0 / +0,612 / **$1,9 \times 10^{-9}$** | 21 / 0 / +0,429 / **$9,5 \times 10^{-7}$** |
| `turna_m3` vs `llm_fit` | 3 / 7 / −0,082 / 0,344 | 6 / 4 / +0,041 / 0,754 | 3 / 2 / +0,020 / 1,000 |
| `turna_m3` vs `llm_best_of_n` | 4 / 6 / −0,041 / 0,754 | 3 / 5 / −0,041 / 0,727 | 0 / 1 / −0,020 / 1,000 |
| `llm_best_of_n` vs `llm_fit` | 2 / 4 / −0,041 / 0,688 | 6 / 2 / +0,082 / 0,289 | 3 / 1 / +0,041 / 0,625 |

*(Not: A / B sütunları yalnızca A'nın veya yalnızca B'nin sığdığı uyumsuz çift sayılarıdır.)*

### Tablo 5b: Eşleştirilmiş Bootstrap (%95 GA, 5000 tekrar) ve Wilcoxon Testleri (`overflow`, n=49)

| Karşılaştırma (A − B) | Ölçüt | Fark (A − B) | %95 GA | Bootstrap $p$ | Wilcoxon $p$ |
|---|---|---|---|---|---|
| `turna_m3` vs `tts_only` | BS P | −0,087 | [−0,098; −0,076] | 0,0004 | $1,1 \times 10^{-9}$ |
| | BS R | −0,243 | [−0,267; −0,220] | 0,0004 | $1,1 \times 10^{-9}$ |
| | BS F1 | −0,174 | [−0,192; −0,156] | 0,0004 | $3,6 \times 10^{-15}$ |
| | Uygulanan hız | −0,112× | [−0,135; −0,089] | 0,0004 | $6,8 \times 10^{-8}$ |
| | Hece | −13,55 | [−15,73; −11,55] | 0,0004 | $1,1 \times 10^{-9}$ |
| | GPT-2 NLL | +0,578 | [+0,377; +0,787] | 0,0004 | $9,5 \times 10^{-7}$ |
| `turna_m3` vs `llm_fit` | BS P | **+0,030** | [+0,016; +0,046] | **0,0004** | **0,0006** |
| | BS R | **−0,025** | [−0,046; −0,003] | **0,0312** | **0,0276** |
| | BS F1 | −0,002 | [−0,020; +0,017] | 0,8514 | 0,7749 |
| | Uygulanan hız | −0,013× | [−0,036; +0,009] | 0,2464 | 0,2532 |
| | Hece | **−2,18** | [−3,41; −0,96] | **0,0012** | **0,0017** |
| | GPT-2 NLL | −0,075 | [−0,298; +0,162] | 0,5363 | 0,4180 |
| `turna_m3` vs `llm_best_of_n` | BS P | **+0,036** | [+0,021; +0,050] | **0,0004** | **$7,4 \times 10^{-5}$** |
| | BS R | +0,005 | [−0,017; +0,027] | 0,6459 | 0,6854 |
| | BS F1 | +0,018 | [−0,001; +0,035] | 0,0644 | 0,0987 |
| | Uygulanan hız | +0,002× | [−0,009; +0,012] | 0,7467 | 0,7567 |
| | Hece | −0,51 | [−1,82; +0,84] | 0,4439 | 0,2777 |
| | GPT-2 NLL | **−0,268** | [−0,513; −0,022] | **0,0316** | **0,0274** |
| `llm_best_of_n` vs `llm_fit` | BS P | −0,005 | [−0,018; +0,008] | 0,4655 | 0,2909 |
| | BS R | **−0,030** | [−0,047; −0,012] | **0,0012** | **0,0013** |
| | BS F1 | **−0,019** | [−0,034; −0,004] | **0,0132** | **0,0050** |
| | Uygulanan hız | −0,015× | [−0,037; +0,006] | 0,1636 | 0,1791 |
| | Hece | **−1,67** | [−2,57; −0,80] | **0,0004** | **0,0007** |
| | GPT-2 NLL | **+0,193** | [+0,006; +0,364] | **0,0448** | **0,0141** |

**Ana istatistiksel yorum:**
- **`turna_m3` vs `tts_only`:** Damıtılmış model tüm sığma metriklerinde ($p \le 9,5 \times 10^{-7}$), uygulanan hızda ($-0,112\times$) ve hece kısaltmada ($-13,55$ hece) son derece anlamlı üstünlük sağlar; buna karşılık zorunlu bilgi eksiltmesi nedeniyle BERTScore P/R/F1 düşer ve GPT-2 NLL $+0,578$ artar.
- **`turna_m3` vs `llm_fit`:** Gerçek TTS sığma oranlarında ($p = 0,754$ ve $p = 1,000$), BS F1'de ($p = 0,851$) ve GPT-2 NLL'de ($p = 0,536$) fark anlamsızdır. Ancak `turna_m3` anlamlı biçimde daha yüksek BERTScore P ($+0,030$, $p = 0,0004$), daha düşük BS R ($-0,025$, $p = 0,031$) ve ortalama $2,18$ hece daha kısa çıktı ($p = 0,0012$) verir — yani aynı TTS başarısını daha agresif cümle elemesiyle, kalan sözcüklerin sadakatini koruyarak sağlar.
- **`turna_m3` vs `llm_best_of_n`:** TTS sığma oranları ($p \ge 0,727$) ve hece sayısı ($p = 0,444$) denktir. `turna_m3` BERTScore P değerinde anlamlı üstün ($+0,036$, $p = 0,0004$), GPT-2 NLL'de ise anlamlı biçimde daha düşüktür ($-0,268$, $p = 0,032$); BS F1 eğilimi de `turna_m3` lehinedir ($+0,018$, $p = 0,064$).
- **`llm_best_of_n` vs `llm_fit`:** `llm_best_of_n`, `%40` daha az API çağrısıyla (49 vs 81) aynı TTS sığma oranlarına ulaşmasına karşın, daha kısa ($-1,67$ hece, $p = 0,0004$) seçimler yaptığı için BS R ($-0,030$), BS F1 ($-0,019$) ve GPT-2 NLL ($+0,193$) ölçütlerinde `llm_fit`'in anlamlı biçimde gerisinde kalır.

---

## 4. Nitel Hata ve Başarı Analizi

Aşağıda `as3_test_results.json` içinden seçilen 10 somut örnek (`turna_m3` güçlü yönleri ve kritik hata modları) verilmiştir.

### A. `turna_m3` Güçlü Örnekleri (4 örnek)

1. **`teamul #12` (Kip hatasız, yüksek akıcılık; `dur=7,94 sn`, `max_syl=30`)**
   - *Orijinal (`51` hece):* "Kahverengi ceketli erkek, mavi arabayı iterek ileriye doğru hareket ettirir. Beyaz başörtülü yaşlı kadın, arabadan geçip sola yürüyor."
   - *`llm_fit` (`31` hece, `1,0×` sığdı, `kip=True`, BS F1 `0,828`, NLL `5,07`):* "Kahverengi ceketli erkek mavi arabayı iter. Yaşlı kadın arabadan geçip sola gider."
   - *`llm_best_of_n` (`17` hece, `1,0×` sığdı, `kip=True`, BS F1 `0,742`, NLL `5,43`):* "Kahverengi ceketli erkek mavi arabayı iter."
   - *`turna_m3` (`29` hece, `1,0×` sığdı, `kip=False`, BS P/R/F1 `0,941`/`0,793`/`0,861`, NLL `4,27`):* "Kahverengi ceketli erkek, mavi arabayı iterek ileri doğru hareket ettirir."
   - *Yorum:* Her iki LLM tabanı "hareket ettirir / yürüyor" kip yapısını bozup ("iter / gider") hece kısaltmaya giderken `turna_m3`, ikinci cümleyi temiz biçimde eleyip ilk cümlenin sözdizimini ve kipini (`ettirir`) eksiksiz korumuştur.

2. **`sivas #07` (`1,2×` sığma kazanımı; `dur=4,11 sn`, `max_syl=27`)**
   - *Orijinal (`41` hece):* "İki kişi çamurlu yolda ilerler. Birisi durur, geri döner; diğeri kırmızı etekli olarak yürüyüşe devam eder." *(tts_only `1,2×`'te dahi taşar: gereken hız `1,793×`)*
   - *`llm_fit` (`27` hece, `1,2×`'te taştı, gereken hız `1,283×`):* "İki kişi çamurlu yolda yürür. Biri döner, kırmızı etekli diğeri ilerler."
   - *`turna_m3` (`21` hece, `1,1×` ile sığdı, BS P/R/F1 `0,929`/`0,767`/`0,840`, NLL `4,58`):* "İki kişi çamurlu yolda ilerler. Birisi durur, geri döner."
   - *Yorum:* Hece bütçesini `27/27` dolduran `llm_fit` gerçek `edge` TTS'te taşarken, `turna_m3` `21` heceye çekerek `1,1×` hızla sığmış ve orijinal üslubu korumuştur.

3. **`sivas #16` (`1,0×` TTS sığma kazanımı; `dur=4,11 sn`, `max_syl=27`)**
   - *Orijinal (`38` hece):* "Yeşil ceketli çocuk, ipi tutan büyük bir köpekle koşar. Arka planda iki kişi gelir; çocuk durur, köpek de durur." *(tts_only `1,2×` taşar, gereken hız `1,856×`)*
   - *`llm_fit` (`26` hece, `1,2×` taşar):* "Yeşil ceketli çocuk köpekle koşar. Arkadan iki kişi gelir; ikisi durur."
   - *`llm_best_of_n` (`28` hece, `1,15×` ile sığar):* "Yeşil ceketli çocuk, ipi tutan köpekle koşar; arkadan iki kişi gelince durur."
   - *`turna_m3` (`17` hece, `1,0×` ile sığar, NLL `5,59`):* "Çocuk köpekle koşar. Arka planda iki kişi gelir."
   - *Yorum:* Hızlandırma gerektirmeden (`1,0×`) sığan tek çıktı `turna_m3`'tür; ancak "durma" eylemi dışarıda kalmıştır.

4. **`teamul #22` (Tek geçişte `1,0×` sığma; `dur=3,94 sn`, `max_syl=26`)**
   - *Orijinal (`37` hece):* "Sakallı adam başını kaldırıp genç erkeğe bakar. Genç, renkli tişört ve siyah ceket giymiş, sessizce karşılık verir." *(tts_only `1,2×` taşar, gereken hız `2,048×`)*
   - *`llm_fit` (`26` hece, `1,2×` taşar, gereken hız `1,452×`):* "Sakallı adam başını kaldırıp genç erkeğe bakar. Genç sessizce karşılık verir."
   - *`turna_m3` (`17` hece, `1,0×` sığar, BS P/R/F1 `0,952`/`0,664`/`0,782`, NLL `5,14`):* "Sakallı adam başını kaldırıp genç erkeğe bakar." *(Not: `llm_best_of_n` de birebir aynı cümleyi seçmiştir.)*

### B. `turna_m3` Kritik Hata Modları ve Metrik Yanılması (6 örnek)

5. **`bavul #00` (Özne-yüklem/nesne kaynaşması ve BERTScore yanılması; `dur=6,33 sn`, `max_syl=30`)**
   - *Orijinal (`50` hece):* "İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine yanaşır. Zeminde su lekeleri ve yeşil bir sulama borusu uzanır."
   - *`turna_m3` (`29` hece, `1,0×` sığdı, BS P/R/F1 `0,949`/`0,779`/`0,856`, NLL `5,42`):* "İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine uzanır."
   - *Hata:* Model ilk cümlenin özne/dolaylı tümlecini ikinci cümlenin yüklemiyle ("uzanır") birleştirerek "ayakların zeminin üzerine uzanması" şeklinde sahneyi bozan anlamsal bir kaynaşma üretmiştir. Buna rağmen sözcük örtüşmesi yüksek olduğu için BERTScore F1 `0,856` gibi yanıltıcı biçimde yüksek çıkmıştır.

6. **`bavul #07` (Renk halüsinasyonu + hece taşması; `dur=5,95 sn`, `max_syl=30`)**
   - *Orijinal (`40` hece):* "Başörtülü kadın, balkon camından içeri bakarken kırmızı kıyafeti indirip yerine siyah birini asmaya başlar."
   - *`turna_m3` (`33/30` hece — hece sınırı aşıldı, `1,0×` TTS'e sığdı, BS P/R/F1 `0,931`/`0,880`/`0,905`, NLL `5,39`):* "Başörtülü kadın camdan içeri bakarken siyah kıyafeti indirip yerine siyah asmaya başlar."
   - *Hata:* "kırmızı kıyafeti" ifadesi "siyah kıyafeti"ne dönüşmüş, renk değişimi nedeniyle betimleme olgusal olarak yanlış hale gelmiştir; üstelik `33` hece ile hece bütçesi aşılmıştır. Burada da BERTScore F1 (`0,905`) kritik renk hatasını yakalayamamıştır.

7. **`teamul #07` (Kısa boşlukta ağır anlam kayması; `dur=2,18 sn`, `max_syl=14`)**
   - *Orijinal (`27` hece):* "Bisikletli kişi, yeşil arabayı iterek yavaşça yolun ortasına giriyor."
   - *`llm_fit` (`17/14` hece, `1,1×` sığar):* "Bisikletli yeşil arabayı itip yola giriyor."
   - *`turna_m3` (`13/14` hece, `1,0×` sığar, BS P/R/F1 `0,857`/`0,651`/`0,740`, NLL `7,00`, PPL `1101,0`):* "Bisikletli kişi arabaya giriyor."
   - *Hata:* Sıkıştırma baskısı altında "yolun ortasına" tümleci düşmüş, nesne ("arabayı") dolaylı tümlece ("arabaya") kayarak anlamı tamamen değiştirmiştir.

8. **`bavul #14` (Aşırı kısaltma / eylem kaybı; `dur=7,29 sn`, `max_syl=30`)**
   - *Orijinal (`31` hece — yalnızca 1 hece taşma):* "Başörtülü kadın diz çökmüş, çantayı düzeltir. Sonra sepeti kaldırıp koşarak dışarı çıkar."
   - *`llm_fit` (`25/30` hece, BS F1 `0,863`):* "Başörtülü kadın çantayı düzeltir, sepeti alıp koşarak dışarı çıkar."
   - *`turna_m3` (`13/30` hece, `1,0×` sığar, BS P/R/F1 `0,865`/`0,639`/`0,735`, NLL `4,45`):* "Başörtülü kadın çantayı düzeltiyor."
   - *Hata:* `30` hece bütçesi rahatça iki eylemi de almaya yeterken `turna_m3` yalnızca 13 hecelik çıktı üretip ikinci cümledeki ana olay akışını ("sepeti kaldırıp koşarak dışarı çıkar") tamamen silmiştir.

9. **`bavul #20` (`<2,0 sn` aşırı dar boşlukta hem taşma hem özne düşürme; `dur=1,87 sn`, `max_syl=11`)**
   - *Orijinal (`39` hece):* "Kapıda iki kişi birbirine sarılırken, üçüncüsü yanında durur. Sarılma sona erer; biri geri adım atar."
   - *`llm_fit` (`12/11` hece, `1,05×` ile sığar, BS F1 `0,631`, NLL `4,58`):* "İki kişi sarılır, biri çekilir."
   - *`turna_m3` (`16/11` hece, `1,2×`'te dahi taşar — gereken hız `1,325×`, NLL `7,42`, PPL `1660,7`):* "Kapıda sarılırken, üçüncüsü yanında durur."
   - *Hata:* 11 hecelik aşırı dar bütçede `turna_m3` hem `16` heceyle sığamamış hem de "iki kişi birbirine" ögesini attığı için kimin sarıldığı belirsizleşmiştir.

10. **`sivas #08` (Kısa boşlukta kapsam daralması ve yüksek PPL; `dur=2,40 sn`, `max_syl=15`)**
    - *Orijinal (`42` hece):* "Kırmızı şallı çocuk koşarak mavi kapıya gider. Diğer çocuklar da kapıya doğru ilerler. Ön planda beyaz kürk, izleyip durur."
    - *`llm_fit` / `llm_best_of_n` (`14/15` hece, `1,0×` sığar, BS F1 `0,707`, NLL `8,07`):* "Kırmızı şallı çocuk mavi kapıya koşar."
    - *`turna_m3` (`9/15` hece, `1,0×` sığar, BS P/R/F1 `0,796`/`0,502`/`0,615`, NLL `8,70`, PPL `5976,9`):* "Çocuk mavi kapıya gider."
    - *Hata:* Üç cümlelik yoğun sahne `15` heceye sığdırılırken `llm_fit` ayırt edici niteliği ("kırmızı şallı") ve eylem biçimini ("koşar") korurken `turna_m3` bütçenin altında (`9` hece) kalıp bunları da silmiştir (BS R `0,502`).

---

## 5. Kör İnsan Akıcılık / Anlam Şablonu ve Sınırlılıklar

- **Kör insan değerlendirmesi hazırlığı:** Üç sıkıştıran yöntemin (`llm_fit`, `llm_best_of_n`, `turna_m3`) anlam ve akıcılık kalitesini otomatik metriklere bağlı kalmadan ölçmek için tabakalı örneklenmiş 20 taşan boşluk × 3 yöntem = **60 satırlık** kör değerlendirme çalışma kitabı `data/annotations/as3_akicilik_kor.xlsx` oluşturulmuştur (yöntem kimlikleri gizli anahtar dosyası `data/annotations/as3_akicilik_anahtar.json` içinde saklıdır). İnsan puanlaması tamamlandığında ek doğrulama bulgusu olarak bu rapora eklenecektir.
- **Sınırlılıklar:**
  1. **TTS motor farkı:** Süre ölçümleri ücretsiz `edge` (`kadin`) sesiyle yapılmıştır; nihai sistemde ElevenLabs sesine geçildiğinde hız ve duraklama katsayıları farklılaşabilir.
  2. **Eğitim verisi kapsamı:** `turna_m3` yalnızca 797 sentetik geliştirme çiftiyle eğitilmiştir; dar (`<3,0 sn`) veya çok-eylemli sahnelerde gözlenen özne-yüklem kaynaşması ve renk halüsinasyonu gibi hatalar veri çeşitliliği ve karşıt-örnek sınırlılığından kaynaklanmaktadır.
  3. **`kept_verb` ölçütü sınırı:** Kural tabanlı `kept_verb` kontrolü yalnızca cümle sonu sözcüğünün kökünü karşılaştırdığından, birden fazla cümleden ikincisinin elendiği geçerli kısaltmalarda (ör. `teamul #12`) yapay olarak düşük (`%57,1`) çıkmaktadır.
  4. **Sonraki görev girdisi:** `data/processed/as3_test_results.json` içindeki 49 taşan boşluk çıktısı, `#47` numaralı görevde (`Sıkıştırma işlemleri analizi`) yapılacak ~50 çıktılık dilsel strateji (zarf-fiil, eksiltme, özne düşürme) incelemesinin doğrudan girdisidir.
