# Claude Code hakemi betikte (onaylandı 2026-12-01)

- `evaluate_ad.py --judge claude`: halüsinasyon ve olay yakalama `claude -p` (abonelik, API yok) ile, model `sonnet`.
- Halüsinasyon: betimleme başına kare ızgarası (pencere boşluk sonuna kadar), Claude resmi Read ile okur, mevcut JSON biçiminde yanıtlar.
- Yanıtlar önbelleğe yazılır; aynı girdi yeniden puanlanmaz.
- Doğrulama: Sivas dev klibindeki 15 betimleme, elle verilen kararlarla karşılaştırılır.
