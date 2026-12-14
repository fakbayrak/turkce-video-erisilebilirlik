# #28 SRL metriği

Onay: 2026-12-14.

Amaç: aday betimlemeyi referansa karşı anlamsal rol çerçeveleri düzeyinde P/R/F1 ile puanlamak (#30'da insan puanıyla korelasyon).

1. **Eşleme birimi**: boşluk. Adayın boşluktaki çerçeveleri, zamanı örtüşen referans çerçeveleriyle açgözlü (en yüksek benzerlik önce) eşlenir.
2. **Çerçeve benzerliği**:
   - Yüklem: lemma eşitse 1; değilse karakter 3-gram F (chrF benzeri), eşik altı 0.
   - Roller (özne, nesne, alıcı, araç, yer, zaman): her rol karakter n-gram benzerliği; iki taraftan birinde olan rollerin ortalaması.
   - Olumsuzluk uyuşmazlığı → çerçeve puanı 0.
   - Düşen özne: `carry_subjects` ile taşınan özne karşılaştırmaya girer.
3. **Çıktı**: klip/sistem başına P/R/F1 + rol dökümü. `src/tvacc/srl_metric.py`, `scripts/srl_score.py`; çıkarım önbelleği (aynı cümle DeepSeek'e tekrar gitmez).
4. **Test**: el yapımı çerçevelerle birim testleri; S0/S1/S2 birbirine karşı koşulup sıralama makullüğü.

Sınır: referans betimleme (#19–20) yok; asıl doğrulama #30'da.
Kota: DeepSeek ≤30 çağrı.

## Durum
- [x] 1–2 metrik çekirdeği + testler
- [x] 3 betik + önbellek
- [x] 4 sistemler arası deneme
