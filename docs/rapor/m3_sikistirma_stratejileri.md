# M3 Türkçe Sıkıştırma Stratejileri Analizi: Büyük LLM ve Damıtılmış TURNA Karşılaştırması

## Özet

Bu rapor, AS3 konuşma boşluğu sığdırma deneyindeki 49 taşan (`overflow`) test boşluğunda üç sıkıştırıcı yöntemin (`llm_fit`, `llm_best_of_n` ve damıtılmış 1,1B parametreli `turna_m3`) ürettiği toplam **147** çıktıyı Türkçe dilbilimsel sıkıştırma stratejileri açısından inceler. Proje belgesindeki *"Türkçenin eklemeli yapısı sayesinde cümleyi kırpmak yerine daha yoğun eklerle ifade etme"* iddiası doğrudan sınandığında iki belirgin rejim ortaya çıkar: büyük bulut LLM tabanları (`llm_fit`, `llm_best_of_n`) Türkçeye özgü **eklemeli yoğunlaştırma** (`%57,1` / `%42,9`) ve **zarf-fiil birleştirme / kısa zarf-fiile indirgeme** (`-arak/-ken → -ıp`, `%24,5` / `%20,4`) stratejilerini aktif biçimde kullanırken, damıtılmış `turna_m3` neredeyse saf **ekstraktif kesmeye** yaslanmaktadır (`novel_token_ratio = 0,019` vs `0,095`/`0,076`, $p \le 0,0008$; eklemeli yoğunlaştırma `%8,2`, zarf-fiil `%4,1`).

Bu strateji ayrımı, AS3 deneyinde gözlenen iki temel bulguyu doğrudan açıklar:
1. **`turna_m3` yüksek Precision / düşük Recall profili:** Sözcük türetmeden (`novel_token_ratio = 0,019`) yalnızca mevcut sıfatları, zarfları veya yan cümleleri kırptığı için `turna_m3` çıktılarındaki sözcükler kaynak metinle yüksek örtüşme gösterir (BERTScore Precision `0,913`), ancak bilgi eksiltmesi ve cümle atma nedeniyle Recall (`0,757`) düşer.
2. **Tam anlam korunumu (`anlam_kaymasi = yok`) açığı:** Anlam kayması olmadan sığdırma oranı `llm_fit`'te `%63,3` (`31/49`), `llm_best_of_n`'de `%40,8` (`20/49`), `turna_m3`'te ise `%28,6` (`14/49`) düzeyindedir; ağır anlam hatası yalnızca `llm_fit` (`%6,1`, `3/49`) ve `turna_m3`'te (`%14,3`, `7/49`) görülür.
3. **Özne koruma ilkesi:** **Tam özne düşürme** her üç yöntemde de çok nadirdir (`%2,0`, her yöntemde `1/49`). Sesli betimlemede *"kim yapıyor?"* bilgisinin zorunluluğu nedeniyle modeller özneyi tamamen silmek yerine **özne niteleyici kısaltmasını** (`%24,5–%32,7`) tercih etmektedir.

---

## 1. Yöntem ve Taksonomi

- **Veri kapsamı:** `data/processed/as3_test_results.json` içindeki üç test klibinin (`sivas_bzOjtoGhtqM_3000`: 21, `bavul_hYKtmYgIqZo_30`: 14, `teamul_3HFwnZfNlSs_300`: 14) tamamındaki **49 taşan (`overflow`) boşluk** × **3 sıkıştırıcı yöntem** (`llm_fit`, `llm_best_of_n`, `turna_m3`) = **147** sıkıştırılmış çıktı incelenmiştir (`tts_only` metin değiştirmediği için kapsam dışıdır).
- **Taksonomi (6 strateji + 1 anlam korunumu bayrağı):**
  1. **`zarf_fiil`:** Yeni eklenen Türkçe zarf-fiil ekleriyle (`-ıp/-arak/-ken/-ınca/-madan`) birden fazla eylemi birleştirme veya uzun zarf-fiilleri (`-arak/-ken`) kısa `-ıp` biçimine indirgeme.
  2. **`ozne_dusurme` (`tam` / `kisaltma`):** `tam` açık öznenin cümleden tamamen düşmesi; `kisaltma` özne çekirdeği korunurken önündeki niteleyicinin/sıfatın eksiltilmesi (*"Kırmızı şallı çocuk" → "Çocuk"*). Analizlerde ikisinin birleşimi `ozne_dusurme_herhangi` olarak da raporlanmıştır.
  3. **`sifat_zarf_eksiltme`:** Sıfat, zarf, giysi/renk ayrıntısı veya ikincil yer/zaman belirteci çıkarma.
  4. **`cumle_olay_atma`:** Çok cümleli veya çok eylemli kaynak betimlemede bir yan cümleyi ya da ikincil olayı tamamen atma.
  5. **`ekle_yogunlastirma`:** Çok sözcüklü öbeği Türkçe yapım/çekim ekleriyle daha kısa bir yapıya indirme (*"çizgili çorap ... ile" → "çizgili çoraplı"*, *"zeminin üzerine" → "zemine"*, *"hareket ettirir" → "iter"*).
  6. **`sozcuk_degistirme`:** Daha kısa eşanlamlı sözcük seçimi veya sözcüksel yeniden yazma (*"sona erer" → "biter"*).
  7. **`anlam_kaymasi` (`yok` / `hafif_eksik` / `agir_hata`):** `yok` tüm ana eylem ve katılımcıların korunması; `hafif_eksik` ikincil ayrıntı/yan olay kaybı; `agir_hata` özne-yüklem kaynaşması, yanlış nesne/yönelme, renk halüsinasyonu veya ana eylem bozulması.
- **İki katmanlı ölçüm ve çapraz doğrulama:**
  - *Katman 1 — Kural/biçimbilim dedektörü (`src/tvacc/compress_ops.py`):* Her çıktı için cümle düşürme (`sentence_dropped`), yeni zarf-fiil eklenmesi (`zarf_fiil_added`), baş içerik sözcüğünün düşmesi (`head_token_dropped`), yeni sözcük oranı (`novel_token_ratio`), sözcük atma oranı (`word_drop_ratio`), hece tasarrufu (`syl_saved`), yüklem korunumu (`kept_verb`) ve kip kayması (`tense_shift`) sinyalleri otomatik hesaplanmıştır.
  - *Katman 2 — Dilbilimsel etiketleme (`dil-hakemi`):* Üç klip paralel olarak Türkçe dilbilgisi hakemi tarafından etiketlenmiş ve `data/annotations/m3_strateji_etiketleri.json` (`147/147` kayıt) oluşturulmuştur.
  - *Çapraz tutarlılık denetimi:* Otomatik sinyaller ile `dil-hakemi` etiketleri karşılaştırıldığında toplam **17** uyarı üretilmiş ve tümü tek tek incelenmiştir: bunların **7**'si `-arak/-ken → -ıp` kısa zarf-fiil indirgemesi (`zarf_fiil_etiket_var_otomatik_yok`), **4**'ü ilk cümle atıldığı için baş sözcüğün düşüp özne düşürme sayılmaması (`bas_sozcuk_dustu_ama_ozne_yok`), **6**'sı ise meşru noktalama/virgül birleştirmesi (`cumle_dustu_ama_atma_ve_zarf_fiil_yok`: 3) veya aynı yuvada eşanlamlı fiil değişimi (`zarf_fiil_otomatik_var_etiket_yok`: 3) kaynaklıdır. Etiket hatası sayısı **0**'dır.
- **İstatistiksel testler:** İkili strateji varlık oranları kesin iki yönlü McNemar testiyle, sürekli ölçütler (`novel_token_ratio`, `word_drop_ratio`, `syl_saved`, `ops_count`) ise eşleştirilmiş bootstrap (%95 güven aralığı, `5000` tekrar, `seed=42`) ile değerlendirilmiştir (`data/processed/m3_strateji_ozet.json`).

---

## 2. Yöntemlere Göre Strateji Dağılımı (`all_overflow`, n=49)

### Tablo 1: Strateji Kullanımı, Anlam Korunumu ve Yüzeysel Sinyaller (`overflow`, n=49)

| Kategori ve Ölçüt | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|
| **Dilbilimsel stratejiler** | | | |
| `zarf_fiil` | **%24,5** (12/49) | %20,4 (10/49) | %4,1 (2/49) |
| `ozne_dusurme` — `tam` | %2,0 (1/49) | %2,0 (1/49) | %2,0 (1/49) |
| `ozne_dusurme` — `kisaltma` | %26,5 (13/49) | %24,5 (12/49) | **%32,7** (16/49) |
| `ozne_dusurme` — `herhangi` | %28,6 (14/49) | %26,5 (13/49) | %34,7 (17/49) |
| `sifat_zarf_eksiltme` | %95,9 (47/49) | %89,8 (44/49) | %89,8 (44/49) |
| `cumle_olay_atma` | %36,7 (18/49) | **%55,1** (27/49) | %49,0 (24/49) |
| `ekle_yogunlastirma` | **%57,1** (28/49) | %42,9 (21/49) | %8,2 (4/49) |
| `sozcuk_degistirme` | **%42,9** (21/49) | %26,5 (13/49) | %10,2 (5/49) |
| **Anlam korunumu (`anlam_kaymasi`)** | | | |
| `yok` (tam anlam korunumu) | **%63,3** (31/49) | %40,8 (20/49) | %28,6 (14/49) |
| `hafif_eksik` | %30,6 (15/49) | %59,2 (29/49) | %57,1 (28/49) |
| `agir_hata` | %6,1 (3/49) | **%0,0** (0/49) | %14,3 (7/49) |
| **Yüzeysel / biçimbilimsel sinyaller** | | | |
| `sentence_dropped` (cümle sayısı azalması) | %18,4 (9/49) | %28,6 (14/49) | %28,6 (14/49) |
| `zarf_fiil_added` (otomatik yeni zarf-fiil) | %18,4 (9/49) | %18,4 (9/49) | %4,1 (2/49) |
| `head_token_dropped` (baş içerik sözcüğü düşmesi) | %4,1 (2/49) | %18,4 (9/49) | %16,3 (8/49) |
| Ort. `novel_token_ratio` | **0,095** | 0,076 | 0,019 |
| Ort. `word_drop_ratio` | 0,325 | 0,368 | **0,407** |
| Ort. hece tasarrufu (`mean_syl_saved`) | 11,37 | 13,04 | **13,55** |
| Çıktı başına ort. işlem (`mean_ops_per_item`) | **2,86** | 2,61 | 1,96 |

Tablo 1'de üç yöntem arasındaki yapısal fark nettir:
- Üç yöntemin tamamı `%89,8–%95,9` oranında `sifat_zarf_eksiltme` ile başlar; ancak burada duran `turna_m3` çıktılarının neredeyse yarısı (`%49,0`) doğrudan `cumle_olay_atma` yoluna giderken eklemeli yoğunlaştırmaya (`%8,2`), sözcük değiştirmeye (`%10,2`) ve zarf-fiil birleştirmeye (`%4,1`) çok seyrek başvurur. Bu nedenle çıktı başına ortalama işlem sayısı (`1,96`) düşük, sözcük atma oranı (`0,407`) ve hece tasarrufu (`13,55`) en yüksek, yeni sözcük türetme oranı (`0,019`) ise taban düzeydedir.
- Buna karşılık `llm_fit`, yeniden deneme döngüsünde bütçeye sığarken bilgiyi korumak için en yüksek işlem yoğunluğunu (`2,86` işlem/çıktı) kullanır: `%57,1` eklemeli yoğunlaştırma, `%42,9` sözcük değiştirme ve `%24,5` zarf-fiil stratejisiyle `cumle_olay_atma` oranını `%36,7` düzeyinde tutar ve `%63,3` tam anlam korunumuna ulaşır.
- `llm_best_of_n` ise `N=5` aday içinden `<= max_syl` koşulunu sağlayan en uzun adayı seçerken pratikte en sık `cumle_olay_atma` (`%55,1`) uygulayan adaylara yönelir; bu sayede `agir_hata` oranını `%0,0`'da tutsa da tam anlam korunumu `%40,8`'e iner.

### Tablo 2: Yöntemler Arası İstatistiksel Anlamlılık (`all_overflow`, n=49)

Aşağıdaki tabloda `summary.significance.all_overflow` içindeki tüm istatistiksel olarak anlamlı ($p < 0,05$) ve sınırda ($0,05 \le p < 0,10$) farklar raporlanmıştır.

#### Tablo 2a: McNemar Kesin İki Yönlü Test Sonuçları (İkili Strateji Farkları)

| Karşılaştırma (A vs B) | Ölçüt | Uyumsuz Çift (A / B) | Fark (A − B) | $p$ | Durum |
|---|---|---|---|---|---|
| `turna_m3` vs `llm_fit` | `ekle_yogunlastirma` | 0 / 24 | −0,490 | **$1,2 \times 10^{-7}$** | Anlamlı |
| | `sozcuk_degistirme` | 3 / 19 | −0,327 | **0,0009** | Anlamlı |
| | `zarf_fiil` | 2 / 12 | −0,204 | **0,0129** | Anlamlı |
| | `zarf_fiil_added` | 2 / 9 | −0,143 | 0,0654 | Sınırda |
| `turna_m3` vs `llm_best_of_n` | `ekle_yogunlastirma` | 1 / 18 | −0,347 | **$7,6 \times 10^{-5}$** | Anlamlı |
| | `anlam_kaymasi_agir` | 7 / 0 | +0,143 | **0,0156** | Anlamlı |
| | `zarf_fiil` | 2 / 10 | −0,163 | **0,0386** | Anlamlı |
| | `sozcuk_degistirme` | 3 / 11 | −0,163 | 0,0574 | Sınırda |
| | `zarf_fiil_added` | 2 / 9 | −0,143 | 0,0654 | Sınırda |
| `llm_best_of_n` vs `llm_fit` | `cumle_olay_atma` | 10 / 1 | +0,184 | **0,0117** | Anlamlı |
| | `head_token_dropped` | 7 / 0 | +0,143 | **0,0156** | Anlamlı |
| | `sozcuk_degistirme` | 2 / 10 | −0,163 | **0,0386** | Anlamlı |
| | `sentence_dropped` | 5 / 0 | +0,102 | 0,0625 | Sınırda |
| | `ekle_yogunlastirma` | 3 / 10 | −0,143 | 0,0923 | Sınırda |

*(Not: Tabloda yer almayan `sifat_zarf_eksiltme`, `ozne_dusurme_tam`, `ozne_dusurme_kisaltma` ve `ozne_dusurme_herhangi` farklarının tamamında $p \ge 0,250$'dir; `turna_m3` vs `llm_fit` için `head_token_dropped` $p = 0,109$, `cumle_olay_atma` $p = 0,180$, `anlam_kaymasi_agir` $p = 0,344$'tür.)*

#### Tablo 2b: Eşleştirilmiş Bootstrap (%95 GA, 5000 tekrar) Sonuçları

| Karşılaştırma (A − B) | Ölçüt | Fark (A − B) | %95 GA | Bootstrap $p$ | Durum |
|---|---|---|---|---|---|
| `turna_m3` vs `llm_fit` | `novel_token_ratio` | **−0,076** | [−0,115; −0,042] | **0,0004** | Anlamlı |
| | `word_drop_ratio` | **+0,081** | [+0,040; +0,122] | **0,0008** | Anlamlı |
| | `syl_saved` | **+2,18** | [+0,96; +3,43] | **0,0012** | Anlamlı |
| | `ops_count` | **−0,90** | [−1,22; −0,57] | **0,0004** | Anlamlı |
| `turna_m3` vs `llm_best_of_n` | `novel_token_ratio` | **−0,057** | [−0,089; −0,027] | **0,0008** | Anlamlı |
| | `ops_count` | **−0,65** | [−0,98; −0,33] | **0,0004** | Anlamlı |
| | `word_drop_ratio` | +0,038 | [−0,002; +0,079] | 0,0588 | Sınırda |
| | `syl_saved` | +0,51 | [−0,82; +1,84] | 0,4663 | Anlamsız |
| `llm_best_of_n` vs `llm_fit` | `word_drop_ratio` | **+0,043** | [+0,018; +0,069] | **0,0024** | Anlamlı |
| | `syl_saved` | **+1,67** | [+0,82; +2,59] | **0,0004** | Anlamlı |
| | `ops_count` | −0,24 | [−0,53; +0,02] | 0,0964 | Sınırda |
| | `novel_token_ratio` | −0,019 | [−0,049; +0,009] | 0,1828 | Anlamsız |

**Ana istatistiksel bulgular:**
- **`turna_m3` vs `llm_fit`:** Damıtılmış model eklemeli yoğunlaştırmada `−49,0` puan ($p = 1,2 \times 10^{-7}$), sözcük değiştirmede `−32,7` puan ($p = 0,0009$) ve zarf-fiil birleştirmede `−20,4` puan ($p = 0,0129$) anlamlı biçimde geridedir; aynı zamanda `novel_token_ratio` değeri `−0,076` daha düşük ($p = 0,0004$), `word_drop_ratio` değeri `+0,081` daha yüksektir ($p = 0,0008$).
- **`turna_m3` vs `llm_best_of_n`:** Eklemeli yoğunlaştırma (`−34,7` puan, $p = 7,6 \times 10^{-5}$), zarf-fiil (`−16,3` puan, $p = 0,0386$) ve `novel_token_ratio` (`−0,057`, $p = 0,0008$) farkları korunurken, `turna_m3`'teki ağır anlam hatası (`%14,3` vs `%0,0`) istatistiksel olarak anlamlıdır ($p = 0,0156$).
- **`llm_best_of_n` vs `llm_fit`:** `llm_best_of_n`, `llm_fit`'e göre anlamlı biçimde daha fazla cümle/olay (`+18,4` puan, $p = 0,0117$) ve baş sözcük (`+14,3` puan, $p = 0,0156$) atar, daha az sözcük değiştirir (`−16,3` puan, $p = 0,0386$) ve daha fazla hece (`+1,67`, $p = 0,0004$) ile sözcük (`+0,043`, $p = 0,0024$) eksiltir.

---

## 3. Süre Kırılımı: Kısa (`<3,0 sn`, n=13) vs. Uzun (`≥3,0 sn`, n=36) Boşluklar

### Tablo 3: Boşluk Süresine Göre Strateji Kayması (`short_lt3s` vs `long_ge3s`)

| Alt Küme & Ölçüt | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|
| **Kısa (`<3,0 sn`, n=13)** — `zarf_fiil` | %30,8 (4/13) | %15,4 (2/13) | %7,7 (1/13) |
| Kısa — `ozne_dusurme` (`tam` / `kisaltma`) | %0,0 / %30,8 | %0,0 / %30,8 | %7,7 / %30,8 |
| Kısa — `sifat_zarf_eksiltme` | %92,3 (12/13) | %76,9 (10/13) | %100,0 (13/13) |
| Kısa — `cumle_olay_atma` | **%69,2** (9/13) | **%61,5** (8/13) | **%61,5** (8/13) |
| Kısa — `ekle_yogunlastirma` | %38,5 (5/13) | %38,5 (5/13) | %0,0 (0/13) |
| Kısa — `sozcuk_degistirme` | %53,8 (7/13) | %46,2 (6/13) | %7,7 (1/13) |
| Kısa — `anlam_kaymasi` (`yok` / `hafif` / `agir`) | %30,8 / %69,2 / %0,0 | %30,8 / %69,2 / %0,0 | %30,8 / %53,8 / %15,4 |
| Kısa — Ort. `novel_token_ratio` / `word_drop_ratio` | **0,185** / 0,478 | **0,149** / 0,460 | **0,019** / 0,482 |
| Kısa — Ort. hece tasarrufu / işlem sayısı | 14,54 / 3,15 | 14,15 / 2,69 | 14,23 / 2,15 |
| **Uzun (`≥3,0 sn`, n=36)** — `zarf_fiil` | %22,2 (8/36) | %22,2 (8/36) | %2,8 (1/36) |
| Uzun — `ozne_dusurme` (`tam` / `kisaltma`) | %2,8 / %25,0 | %2,8 / %22,2 | %0,0 / %33,3 |
| Uzun — `sifat_zarf_eksiltme` | %97,2 (35/36) | %94,4 (34/36) | %86,1 (31/36) |
| Uzun — `cumle_olay_atma` | %25,0 (9/36) | %52,8 (19/36) | %44,4 (16/36) |
| Uzun — `ekle_yogunlastirma` | **%63,9** (23/36) | %44,4 (16/36) | %11,1 (4/36) |
| Uzun — `sozcuk_degistirme` | %38,9 (14/36) | %19,4 (7/36) | %11,1 (4/36) |
| Uzun — `anlam_kaymasi` (`yok` / `hafif` / `agir`) | **%75,0** / %16,7 / %8,3 | %44,4 / %55,6 / %0,0 | %27,8 / %58,3 / %13,9 |
| Uzun — Ort. `novel_token_ratio` / `word_drop_ratio` | **0,062** / 0,270 | **0,049** / 0,335 | **0,018** / 0,379 |
| Uzun — Ort. hece tasarrufu / işlem sayısı | 10,22 / 2,75 | 12,64 / 2,58 | 13,31 / 1,89 |

Süre kırılımı, boşluk daraldığında üç yöntemin nasıl farklı uyum sağladığını gösterir:
- **Kısa boşluklarda (`<3,0 sn`, n=13) yapısal yeniden yazma sıçraması:** Uzun boşluklardan kısa boşluklara geçildiğinde `word_drop_ratio` tüm yöntemlerde `0,270–0,379` bandından `0,460–0,482` bandına, `cumle_olay_atma` ise `%61,5–%69,2` bandına yükselir. Bu ağır baskı altında `llm_fit` (`0,062 → 0,185`) ve `llm_best_of_n` (`0,049 → 0,149`) yeni sözcük üretme oranını yaklaşık üç katına çıkararak yeniden ifadeye geçerken (`llm_fit` `sozcuk_degistirme` `%53,8`), `turna_m3` neredeyse hiç yeni sözcük üretemez (`0,019`, her iki LLM'e karşı bootstrap $p = 0,0004$) ve `%0,0` eklemeli yoğunlaştırma ile yalnızca kesme yapabildiği için `%15,4` (`2/13`) ağır hata oranına ulaşır.
- **Uzun boşluklarda (`≥3,0 sn`, n=36) LLM tabanlarının ayrışması:** Bütçe rahatladığında `llm_fit` `%63,9` eklemeli yoğunlaştırmayla `cumle_olay_atma` oranını `%25,0`'te tutar ve `%75,0` tam anlam korunumuna ulaşır. `llm_best_of_n` ise uzun boşluklarda bile `cumle_olay_atma` oranını `%52,8` düzeyinde sürdürür (`llm_fit`'e karşı McNemar $p = 0,0020$). `turna_m3` uzun boşluklarda dahi `ekle_yogunlastirma` (`%11,1`, $p = 3,8 \times 10^{-6}$ vs `llm_fit`, $p = 0,0018$ vs `llm_best_of_n`) ve `zarf_fiil` (`%2,8`, $p = 0,0391$) kullanamayıp `%44,4` oranında cümle/olay atmaya devam ettiği için tam anlam korunumu `%27,8`'de kalır.

---

## 4. Strateji ↔ AS3 Metrik İlişkisi ve Otomatik Metrik Körlüğü

### Tablo 4: Strateji ve Anlam Durumuna Göre AS3 Ölçütleri (`n=147` çıktı havuzu)

| Değişken / Durum | `n` | BS P | BS R | BS F1 | GPT-2 NLL | TTS `1,0×` | TTS `1,2×` | Ort. hece tas. |
|---|---|---|---|---|---|---|---|---|
| `cumle_olay_atma` = `True` | 69 | 0,878 | **0,715** | **0,786** | 5,73 | %81,2 | %95,7 | 16,94 |
| `cumle_olay_atma` = `False` | 78 | 0,903 | 0,806 | 0,851 | 5,61 | %82,1 | %96,2 | 8,86 |
| `sentence_dropped` = `True` | 37 | 0,872 | **0,691** | **0,769** | 5,62 | %81,1 | %91,9 | 20,95 |
| `sentence_dropped` = `False` | 110 | 0,898 | 0,787 | 0,838 | 5,69 | %81,8 | %97,3 | 9,86 |
| `zarf_fiil` = `True` | 24 | 0,865 | 0,763 | 0,810 | 5,70 | **%87,5** | **%100,0** | 11,42 |
| `zarf_fiil` = `False` | 123 | 0,896 | 0,763 | 0,823 | 5,66 | %80,5 | %95,1 | 12,89 |
| `zarf_fiil_added` = `True` | 20 | 0,868 | 0,753 | 0,805 | 5,58 | **%95,0** | **%100,0** | 12,85 |
| `zarf_fiil_added` = `False` | 127 | 0,895 | 0,765 | 0,823 | 5,68 | %79,5 | %95,3 | 12,62 |
| `ekle_yogunlastirma` = `True` | 53 | 0,880 | **0,775** | **0,824** | 5,89 | %81,1 | %96,2 | 12,21 |
| `ekle_yogunlastirma` = `False` | 94 | 0,897 | 0,756 | 0,819 | 5,55 | %81,9 | %95,7 | 12,90 |
| `anlam_kaymasi` = `yok` | 65 | 0,902 | 0,803 | 0,849 | 5,69 | %87,7 | %96,9 | 8,82 |
| `anlam_kaymasi` = `hafif_eksik` | 72 | 0,882 | 0,727 | 0,796 | 5,67 | %75,0 | %95,8 | 16,28 |
| `anlam_kaymasi` = `agir_hata` | 10 | 0,884 | **0,760** | **0,817** | **5,56** | **%90,0** | %90,0 | 11,50 |

Tablo 4'ten iki kritik sonuç çıkmaktadır:
1. **Türkçeye özgü stratejilerin metrik profili:** `cumle_olay_atma` ve `sentence_dropped` çok yüksek hece tasarrufu sağlasa da (`16,94` ve `20,95` hece) BERTScore Recall'u sert biçimde düşürür (`−0,091` ve `−0,097`). Buna karşılık `ekle_yogunlastirma` BERTScore Recall'u `+0,019` (`0,775` vs `0,756`) artırır; `zarf_fiil` ise Recall'u neredeyse hiç kaybettirmeden (`0,763` vs `0,763`) `1,0×` TTS sığmasını `%87,5`'e ve `1,2×` sığmayı `%100,0`'e çıkarır (otomatik yeni zarf-fiil eklenen `20` örnekte `1,0×` TTS sığma `%95,0`'tir). Eklemeli yoğunlaştırmada GPT-2 NLL'in hafifçe yüksek çıkması (`5,89` vs `5,55`), yoğunlaştırılmış bileşik yapıların (`çantalı`, `yana`) dil modelinde daha seyrek token dizileri oluşturmasından kaynaklanır.
2. **Otomatik metrik körlüğünün nicel kanıtı:** `anlam_kaymasi = agir_hata` (`n=10`) kayıtlarında ortalama BERTScore F1 (`0,817`) ve Recall (`0,760`) değerleri `hafif_eksik` (`n=72`, F1 `0,796`, Recall `0,727`) grubundan **daha yüksek** çıkmıştır; dahası `agir_hata` grubunun GPT-2 NLL ortalaması (`5,56`), anlamını tamamen koruyan `yok` (`5,69`) ve `hafif_eksik` (`5,67`) gruplarından **daha düşük (daha akıcı)** ölçülmüştür. Bunun nedeni, özne-yüklem kaynaşması (`bavul #00`), renk halüsinasyonu (`bavul #07`) veya yönelme/nesne kayması (`teamul #07`) gibi ağır olgusal hataların kaynak sözcüklerin çoğunu ve yüzeysel sözdizimsel akıcılığı koruyabilmesidir. Sonuç olarak anlamsal örtüşme (BERTScore) ve akıcılık (GPT-2 NLL) metrikleri, tek başına işlevsel doğruluğu denetlemekte yetersizdir.

---

## 5. Türkçeye Özgü Somut Örnekler (`records`)

Aşağıda `data/processed/m3_strateji_ozet.json` içinden seçilen somut örnekler dört strateji grubunda sunulmuştur:

### A. Eklemeli Yoğunlaştırma
1. **`bavul #00`** (`dur=6,33 sn`, `max_syl=30`, kaynak `50` hece):
   - *Orijinal:* "İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine yanaşır. Zeminde su lekeleri ve yeşil bir sulama borusu uzanır."
   - *`llm_fit` (`30` hece, `novel=0,154`, BS F1 `0,758`, `anlam=yok`):* "Çizgili çoraplı ayaklar ıslak zemine yanaşır. Yerde su lekeleri ve yeşil boru var." — *"çorap ... ile" → "çoraplı"* (`-lı` yapım eki) ve *"zeminin üzerine" → "zemine"* (yönelme durumu eki) ile 20 hecelik yoğunlaştırma sağlanmıştır.
2. **`bavul #02`** (`dur=6,33 sn`, `max_syl=30`, kaynak `41` hece):
   - *Orijinal:* "Kısa saçlı kişi, elinde çamaşır sepetiyle kırmızı gömleğin arkasından çıkıyor ve ön tarafa doğru adım atıyor."
   - *`llm_fit` (`28` hece, `novel=0,091`, BS F1 `0,852`, `anlam=yok`):* "Kısa saçlı kişi, sepetle kırmızı gömleğin arkasından çıkıp öne adım atıyor." — *"ön tarafa doğru" → "öne"* yoğunlaştırması ve *"çıkıp"* zarf-fiil birleştirmesi birlikte uygulanmıştır (`llm_best_of_n` yalnızca virgülü kaldırarak aynı yapıyı seçmiştir).
   - *`turna_m3` (`31` hece — bütçeyi aşar, `novel=0,000`, `anlam=hafif_eksik`):* "Kısa saçlı kişi, elinde çamaşır sepetiyle çıkıyor ve ön tarafa doğru adım atıyor." — Ek yoğunlaştırması yapamadığı için *"kırmızı gömleğin arkasından"* öbeğini tamamen kesmiştir.
3. **`sivas #11`** (`dur=2,41 sn`, `max_syl=15`, kaynak `24` hece):
   - *Orijinal:* "Sırt çantası olan çocuk koşar, arkasından bir çocuk ve beyaz köpek gelir."
   - *`llm_fit` (`14` hece, `novel=0,167`, `anlam=hafif_eksik`):* "Çantalı çocuk koşar, ardından köpek gelir." (`llm_best_of_n` `15` hece: *"Sırt çantalı çocuk koşar, ardından köpek gelir."*) — *"Sırt çantası olan" → "Çantalı"/"Sırt çantalı"* ve *"arkasından" → "ardından"*.
   - *`turna_m3` (`15` hece, `novel=0,000`, `anlam=yok`):* "Çocuk koşar, arkasından çocuk ve köpek gelir." — Niteleyicileri tamamen keserek sığmıştır.
4. **`teamul #12`** (`dur=7,94 sn`, `max_syl=30`, kaynak `51` hece):
   - *Orijinal:* "Kahverengi ceketli erkek, mavi arabayı iterek ileriye doğru hareket ettirir. Beyaz başörtülü yaşlı kadın, arabadan geçip sola yürüyor."
   - *`llm_fit` (`31` hece, `novel=0,083`, BS F1 `0,828`, `anlam=yok`):* "Kahverengi ceketli erkek mavi arabayı iter. Yaşlı kadın arabadan geçip sola gider." — Ettirgen öbek *"hareket ettirir"* yerine tek köklü *"iter"* fiiliyle yoğunlaştırma yapılmıştır.
   - *`turna_m3` (`29` hece, `novel=0,000`, BS F1 `0,861`, `anlam=hafif_eksik`):* "Kahverengi ceketli erkek, mavi arabayı iterek ileri doğru hareket ettirir." — İlk cümleyi bozmadan ikinci cümleyi tamamen atmıştır.

### B. Zarf-fiil Birleştirme ve `-arak/-ken → -ıp` Kısa Zarf-fiile İndirgeme
5. **`bavul #07`** (`dur=5,95 sn`, `max_syl=30`, kaynak `40` hece):
   - *Orijinal:* "Başörtülü kadın, balkon camından içeri bakarken kırmızı kıyafeti indirip yerine siyah birini asmaya başlar."
   - *`llm_fit` (`27` hece, `novel=0,300`, BS F1 `0,809`, `anlam=yok`):* "Başörtülü kadın camdan bakıp kırmızı kıyafeti indirir, siyah birini asar." — `bakarken → bakıp` kısa zarf-fiil indirgemesi ve `asmaya başlar → asar` yoğunlaştırmasıyla tüm olaylar korunmuştur.
   - *`turna_m3` (`33` hece, BS F1 `0,905`, `anlam=agir_hata`):* "Başörtülü kadın camdan içeri bakarken siyah kıyafeti indirip yerine siyah asmaya başlar." — `"kırmızı"` rengi `"siyah"` olarak halüsinasyon görmüş ve hece sınırını aşmıştır; buna rağmen BS F1 `0,905` çıkmıştır.
6. **`sivas #13`** (`dur=5,16 sn`, `max_syl=30`, kaynak `31` hece):
   - *Orijinal:* "Çocuklar tepedeki beton yapıda ve etrafında duruyor. Bir çocuk kayarak yere devrilir."
   - *`llm_fit` (`25` hece, `novel=0,100`, `anlam=yok`):* "Çocuklar tepedeki beton yapıda duruyor. Bir çocuk kayıp yere devrilir." (`llm_best_of_n` `20` hece: *"Çocuklar beton yapıda duruyor; biri kayıp yere devrilir."*) — İki heceli `-arak` eki tek heceli `-ıp` (`kayarak → kayıp`) biçimine indirgenmiştir.
   - *`turna_m3` (`20` hece, `novel=0,000`, `anlam=hafif_eksik`):* "Çocuklar tepedeki beton yapıda ve etrafında duruyor." — İkinci cümledeki kayma olayını tamamen silmiştir.

### C. Özne Kısaltma vs. Tam Özne Düşürme
7. **`bavul #20`** (`dur=1,87 sn`, `max_syl=11`, kaynak `39` hece):
   - *Orijinal:* "Kapıda iki kişi birbirine sarılırken, üçüncüsü yanında durur. Sarılma sona erer; biri geri adım atar."
   - *`turna_m3` (`16` hece — bütçeyi aşar, `ozne_dusurme=tam`, `anlam=hafif_eksik`):* "Kapıda sarılırken, üçüncüsü yanında durur." — Nadir `tam` özne düşürme örneklerinden biridir (`1/49`); `"iki kişi"` öznesi silindiği için sarılma eyleminin öznesi belirsizleşmiştir. (Diğer iki `tam` özne düşürme vakası `sivas #12` `llm_fit` çıktısındaki özne kayması ile `sivas #16` `llm_best_of_n` çıktısındaki *"köpek de durur"* düşmesidir.)
   - *`llm_fit` (`12` hece, `ozne_dusurme=yok`, `anlam=hafif_eksik`):* "İki kişi sarılır, biri çekilir." — Özne çekirdeği (`İki kişi`) korunmuştur.
8. **`sivas #08`** (`dur=2,40 sn`, `max_syl=15`, kaynak `42` hece):
   - *Orijinal:* "Kırmızı şallı çocuk koşarak mavi kapıya gider. Diğer çocuklar da kapıya doğru ilerler. Ön planda beyaz kürk, izleyip durur."
   - *`llm_fit` / `llm_best_of_n` (`14` hece, `ozne_dusurme=yok`, `anlam=hafif_eksik`):* "Kırmızı şallı çocuk mavi kapıya koşar." — Ayırt edici özne niteleyicisi korunurken `"koşarak gider" → "koşar"` yoğunlaştırılmıştır.
   - *`turna_m3` (`9` hece, `ozne_dusurme=kisaltma`, `anlam=hafif_eksik`):* "Çocuk mavi kapıya gider." — Tipik özne niteleyici kısaltması (`"Kırmızı şallı çocuk" → "Çocuk"`): özne çekirdeği korunur ancak görsel ayırt edicilik kaybolur.

### D. TURNA Ekstraktif Kesme ve Kritik Hata Örnekleri
9. **`bavul #00`, `teamul #07`, `sivas #01` ve `sivas #24`:**
   - **`bavul #00`** (`dur=6,33 sn`, `max_syl=30`): `llm_fit` eklemeli yoğunlaştırmayla tüm anlamı korurken, `turna_m3` (`29` hece, `novel=0,000`, BS F1 `0,856`, NLL `5,42`, `anlam=agir_hata`) *"İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine uzanır."* üreterek ilk cümlenin öznesini ikinci cümlenin yüklemiyle (`uzanır`) hatalı biçimde kaynaştırmış ve yüksek BS F1 (`0,856`) ile otomatik metriği yanıltmıştır.
   - **`teamul #07`** (`dur=2,18 sn`, `max_syl=14`, kaynak `27` hece): Orijinal *"Bisikletli kişi, yeşil arabayı iterek yavaşça yolun ortasına giriyor."* cümlesini `llm_fit` (`17` hece, `anlam=yok`) *"Bisikletli yeşil arabayı itip yola giriyor."* şeklinde hem kısa zarf-fiil (`iterek → itip`), hem özne kısaltma (`Bisikletli kişi → Bisikletli`), hem de eklemeli yoğunlaştırmayla (`yolun ortasına → yola`) çözerken; `turna_m3` (`13` hece, BS F1 `0,740`, `anlam=agir_hata`) *"Bisikletli kişi arabaya giriyor."* üreterek belirtili nesneyi dolaylı tümlece çevirmiş ve sahneyi tamamen bozmuştur.
   - **`sivas #01`** (`dur=5,91 sn`, `max_syl=30`): Orijinal *"Mavi ceketli çocuk, yanında yatan diğer çocuğun yanından kalkıp yavaşça ileri doğru sürüneerek uzaklaşıyor."* cümlesinde `llm_fit` (`24` hece, `anlam=hafif_eksik`) `"çocuğun yanından" → "çocuktan"` yoğunlaştırması yaparken, `turna_m3` (`25` hece, BS F1 `0,833`, `anlam=agir_hata`) `"kalkıp ... sürüneerek uzaklaşıyor"` yerine `"geçip gidiyor"` eylemini uydurmuştur.
   - **`sivas #24`** (`dur=2,79 sn`, `max_syl=18`): Orijinal *"Çocuklar bir koyunu çevreleyip yavaşça tutuyor; biri eğilip koyunun başına dokunuyor."* cümlesinde `turna_m3` (`17` hece, BS F1 `0,756`, `anlam=agir_hata`) `"Çocuklar koyunu tutup tutuyor; biri dokunuyor."` biçiminde bozuk zarf-fiil yinelemesi üretmiştir.

---

## 6. Sonuç, Damıtma İçin Çıkarımlar ve Sınırlılıklar

### Sonuç ve Damıtma (`#38`) İçin Çıkarımlar
1. **Eklemeli yapı farkı damıtma darboğazıdır:** `turna_m3` uzun boşluklarda (`≥3,0 sn`) cümle eleme yoluyla iyi TTS sığması ve akıcılık yakalasa da, Türkçeye özgü eklemeli yoğunlaştırma (`%8,2` vs `%57,1`) ve zarf-fiil birleştirme (`%4,1` vs `%24,5`) yeteneğini öğrenememiştir. Bu nedenle bilgi yoğunluğunu artırmak yerine sözcük/cümle silmeye (`word_drop_ratio = 0,407`, `novel_token_ratio = 0,019`) bağımlıdır.
2. **Eğitim verisi kürasyonu:** Gelecekteki TURNA damıtma verisi (`#38`) yalnızca uzunluk kısıtını sağlayan rastgele kısaltmalarla değil, yüksek kaliteli `ekle_yogunlastirma`, `-arak/-ken → -ıp` kısa zarf-fiil indirgemesi ve `anlam_kaymasi = yok` etiketli çiftlerle dengeli biçimde zenginleştirilmelidir. Ayrıca `bavul #00`, `bavul #07` ve `teamul #07` örüntülerini hedefleyen karşıt-örnekler (özne-yüklem kaynaşması, renk değişimi, hal eki kayması) eğitim/filtreleme hattına eklenirse küçük modelin ekstraktif kesme bağımlılığı ve ağır hata oranı (`%14,3`) azaltılabilir.
3. **Değerlendirme protokolü:** BERTScore F1 ve GPT-2 NLL'in ağır olgusal hatalara karşı kör olduğu (`agir_hata` F1 `0,817`, NLL `5,56`) nicel olarak gösterildiğinden, otomatik değerlendirmelerin yanında insan puanlaması veya rol/nesne tutarlılığı denetimi zorunludur.

### Sınırlılıklar
1. **Tek dilbilgisi hakemi:** Strateji ve anlam kayması etiketleri tek bir `dil-hakemi` (LLM tabanlı dilbilgisi hakemi) tarafından atanmış ve kural tabanlı biçimbilim sinyalleriyle (`compress_ops.py`) çapraz doğrulanmıştır; kör insan akıcılık/anlam puanlaması (`data/annotations/as3_akicilik_kor.xlsx`) henüz eklenmemiştir.
2. **Kısa boşluk örneklem boyutu:** `<3,0 sn` alt kümesinde yalnızca `n=13` taşan boşluk bulunduğu için bu kesitteki oran farklarında istatistiksel güç sınırlıdır.
3. **Yüzeysel dedektör kapsamı:** `src/tvacc/compress_ops.py` tam bir biçimbilimsel ayrıştırıcı yerine ek kalıpları ve sözlük listeleri kullanır; bu nedenle `-arak/-ken → -ıp` gibi mevcut bir zarf-fiilin kısaltılması kural sinyali (`zarf_fiil_added`) tarafından yeni zarf-fiil olarak yakalanmamış, `dil-hakemi` katmanıyla tamamlanmıştır.
