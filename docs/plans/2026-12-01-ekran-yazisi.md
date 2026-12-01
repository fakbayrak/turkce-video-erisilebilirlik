# Ekrandaki yazıların seslendirilmesi (onaylandı 2026-12-01)

Amaç: izleyicinin başka yoldan alamadığı ekran yazısını okumak; duyulan diyaloğun çevirisini okumamak.

1. Aşama 1 istemi: ekranda okunabilir yazı ayrı olay olur: `{"t", "t_bitis", "tur": "yazi"|"altyazi", "yazi": "metin", "olay": "kısa bağlam"}`. Yabancı dildeki yazı Türkçeye çevrilir. Jenerik, kanal logosu, filigran yazılmaz.
2. Kod süzgeci: `tur == "altyazi"` olan olay, aralığında transkript konuşması varsa atılır (duyulan diyaloğun çevirisi).
3. Aşama 2: yazı olayları yazara `YAZI: "..."` olarak verilir; yazı aynı boşluktaki eylemden önce, doğal biçimde okunur ("Tahtada 'Seni seviyorum' yazıyor").
4. Deneme: yerdekiler (Gemini, ~$0,5) ve Sivas (İngilizce altyazılar okunmamalı).
