# S3 İnsan Puanlama Rubriği (Türkçe Sesli Betimleme)

Bu belge `data/annotations/s3_puanlama.xlsx` sayfasını puanlarken yanınızda açık tutmanız içindir.

## 1. Ne puanlıyorsunuz?

Her satır, bir diyalog boşluğu için bir sistemin yazdığı betimlemedir. Aynı boşluğun üç sistemi (gizli kod A/B/C) ardışık satırlardadır. Hangi kodun hangi sistem olduğu size gösterilmez. Başlangıç/Bitiş sütunları yalnız videoda yer bulmak içindir. Sütunlar: Klip, Boşluk, Başlangıç, Bitiş, Betimleme, Kod, Doğruluk, Önem, Anlaşılırlık, Zamanlama, En iyi, Not.

## 2. Uygulama adımları

1. Klibi açın (`data/raw/<klip>.mp4`).
2. Satırdaki Başlangıç zamanına gidin, boşluğu (Başlangıç–Bitiş) ve çevresini izleyin.
3. Aynı boşluğun üç satırını okuyun.
4. Her satır için dört boyutu 1–5 tam sayıyla puanlayın; her boyutu ayrı değerlendirin (biri düşük diye hepsini düşürmeyin).
5. Boşluğun ilk satırına "En iyi" olarak A/B/C yazın.

## 3. Boyutlar ve çapalar

2 ve 4 ara durumlardır: iki çapa arasında kalıyorsa ara değeri verin.

### Doğruluk: söylenen ekranda gerçekten var mı?
- **5:** Her söylenen ekranda var; kişi, eylem, nesne doğru. *"Kadın kapıyı açıp içeri giriyor."* (kadın gerçekten giriyor)
- **3:** Çoğu doğru, bir parça yanlış ya da kesin olmayan tahmin. *"Kadın kapıyı açıp ağlayarak giriyor."* (girişi doğru, ağlama yok)
- **1:** Ana içerik uydurma ya da yanlış kişi/eylem. *"Çocuk arabaya biniyor."* (sahnede çocuk yok, kadın yürüyor)

### Önem: o anda anlatılması gereken en önemli görsel bilgi seçilmiş mi?
- **5:** Hikâyeyi ya da anlamı belirleyen olay anlatılmış. *"Adam cebinden bir silah çıkarıp masaya bırakıyor."*
- **3:** Sahneyle ilgili ama ikincil bir bilgi; asıl olay anlatılmamış ya da yalnız kısmen. *"Adam elini cebine atıyor."* (cepten çıkan şey söylenmemiş)
- **1:** Önemsiz ayrıntı; asıl olay kaçmış. *"Masanın üstünde mavi bir örtü var."* (aynı anda silah çıkıyor)

### Anlaşılırlık: görmeyen dinleyici kimin ne yaptığını anlıyor mu?
- **5:** Özne ve eylem açık, Türkçe doğal, tek dinlemede anlaşılır. *"Yaşlı adam bahçe kapısını kapatıp eve yürüyor."*
- **3:** Anlaşılır ama özne belirsiz, cümle ağır ya da biraz yapay. *"Kapatılıp yürünüyor ve eve doğru gidiliyor."*
- **1:** Kimin ne yaptığı anlaşılmıyor; bozuk ya da çevrilmiş gibi Türkçe. *"O ona onu verdiği şeyle orada olan."*

### Zamanlama: anlatılan olay bu boşluğun zamanına mı ait?
Sayfa betimlemenin boşluk içinde tam hangi saniyede başladığını göstermez (gizlilik için). Bu yüzden yalnız şuna bakın: anlatılan olay bu boşlukta (Başlangıç–Bitiş arasında) ya da hemen çevresinde mi oluyor? Boşluk içindeki saniye düzeyinde yerleşim otomatik ölçülür.
- **5:** Anlatılan olay tam bu boşlukta ya da hemen ardından gerçekleşiyor. *(Betimleme "kız merdivenden iniyor" derken kız iniyor.)*
- **3:** Olaydan belirgin erken ya da geç, ama dinleyici ilişkiyi kurabilir. *("Kız merdivenden iniyor" deniyor, kız birkaç saniye sonra iniyor.)*
- **1:** Olay boşluktan çok önce/sonra; dinleyiciyi yanıltır. *("Adam kapıdan çıkıyor" deniyor, adam çoktan çıkmış ve diyalog başka konuda.)*

## 4. "(boş)" satırı

Sistem o boşluğa bir şey yazmamışsa:
- Boşlukta anlatılacak önemli bir şey yoksa: **Önem 5**, diğer boyutlar boş.
- Önemli bir olay kaçırılmışsa: **Önem 1**, diğer boyutlar boş.

## 5. "En iyi"

Boşluk başına bir kez, o boşluğun **ilk satırına** A/B/C yazın. Eşitlikte en iyilerden birini seçip Not'a "eşit" yazın.

## 6. Sık karşılaşılan durumlar

- **Kısmen doğru cümle:** Doğruluk'u düşürün (genelde 2–3); Önem ve Anlaşılırlık'ı doğru kısma göre ayrıca değerlendirin.
- **Doğru ama önemsiz:** Doğruluk 5 olabilir; Önem düşük (1–2) verilir.
- **Kişi adı yerine "adam", "kadın" demek hata değildir:** Karakter adlandırma henüz sistemde yok. Dinleyici için kimin kim olduğu belirsiz kalıyorsa bunu yalnız Anlaşılırlık'ta değerlendirin.
- **Okunma süresine sığmıyor gibi görünse de** metni değerlendirin; sığma/süre sorunu bu puanlamanın konusu değil. Zamanlama yalnız olayla eşzamanlılıktır.
- Kararsızsanız Not sütununa kısa bir gerekçe yazın.

## 7. Ön deneme

İki puanlayıcı önce aynı ~20 satırı birbirinden bağımsız puanlar. Uyuşma Krippendorff alfa ile ölçülür; düşük çıkan boyutların çapaları tartışılıp düzeltilir, sonra asıl puanlamaya geçilir. Uyuşmayı ölçenler insan puanlayıcılardır; LLM hakemi ayrı bir ölçüttür ve bu uyuşmaya dahil değildir.
