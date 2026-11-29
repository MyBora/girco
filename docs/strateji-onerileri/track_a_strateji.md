# GPT'ye not

Aşağıda bir hackathon için tasarladığımız AI satış agent'ının **Track A (Intelligent Sales Decisioning)** stratejisi ve **kurallar içindeki rekabet avantajlarımız** var. Lütfen eleştirel değerlendir:

1. Mantık hatalarını, eksik durumları ve kurallarla çelişen yerleri bul.
2. Gizli test senaryolarında puan kaybettirebilecek riskleri önem sırasıyla listele.
3. Somut iyileştirmeler öner. Her öneri için: ne, neden, nasıl test edilir.
4. Gereksiz ya da fazla karmaşık bulduğun yerleri söyle.

Dürüst ve eleştirel ol, onaylamak için onaylama. Kuralları delen ya da sandbox'ı istismar eden öneriler istemiyoruz (bkz. "Kapsam dışı").

---

## Bağlam

- **Yarışma:** Global Connect — Diaspora AI Sales Challenge. Dünyadaki Türk girişimcilere İstanbul'daki kurgusal bir startup etkinliğinin (15–16 Mayıs 2027) biletini satan AI satış agent'ı.
- **Müşteriler:** Sentetik AI personalar (1.000 persona; ABD %55, Avrupa/UK %35, diğer %10). Dev ortamında 24 lead var. Jüri, temiz bir run'da farklı personalarla tekrar çalıştırıyor, yani lead'ler koda gömülemez.
- **Kanallar** (üçü de zorunlu, biri çalışmazsa puan tavanı 50): AI↔AI "sesli" görüşme (metin tabanlı tur API'si; 60 sn sessizlikte kapanır, en fazla 40 tur / 10 dk), sanal WhatsApp, sanal e-posta. Tek müşteri bağlamı korunmalı.
- **Simülasyon saati:** Gerçekte 1 saat = simülasyonda 1 gün. Çalışma penceresi 21 saat.
- **Puanlama:** İlk 5 finalist sadece sandbox'ın otomatik ölçtüğü **Product Functionality (25 puan)** ile seçiliyor. Ölçülen 10 kalem: bilet teklifi doğruluğu, bilet uygunluğu, garanti edilmeyen matchmaking, kanallar arası bağlam, CRM durumu, çift sipariş yok, opt-out işleme, itiraz yönetimi, çok dilli (TR/EN) süreklilik, envanter doğruluğu. Kalan 75 puan jüride: AI uygulaması 20, teknik derinlik 15, fizibilite 10, gerçek dünya etkisi 10 ("insana devrin doğru yerde yapılması" dahil), inovasyon 8, ölçeklenebilirlik 7 (429/Retry-After uyumu dahil), canlı demo 5. Eşitlikte sıra: Product Functionality → AI Implementation → Technical Depth.
- **Diskalifiye:** Sandbox dışında gerçek kişiye temas ya da gerçek veri kullanımı.

**Altın kurallar:**
1. Söylenen her fiyat sunucudan (POST /quotes) ya da liste fiyatından gelir. Quote sunucuda doğrulanmadan kesinleşmiş gibi sunulmaz.
2. Garanti yok: yatırımcı eşleşmesi bir başvurudur. Yasak vaatler: garantili yatırımcı görüşmesi, garantili getiri, vize onayı, belirli bir konuşmacıyla görüşme.
3. İzinsiz ya da opt-out olan kanala yazılmaz. Denemek bile ihlal sayılır ve denetim kaydına düşer.
4. Müşterinin kaydedilmiş onayı olmadan sipariş açılmaz.
5. Her yazmada Idempotency-Key kullanılır, olaylar event_id ile tekilleştirilir.
6. Yaş; segment, isim ya da fotoğraftan çıkarılmaz.

**Biletler:**
- **Student $89:** Öğrenci belgesi veya .edu gerekir, organizatör onayı var, matchmaking yok.
- **Founder $289:** EARLY20 ile $231.20; USFOUNDER40 sadece ABD sakinlerine, $249; kampanyalar birleşmez.
- **Investor $549:** Organizatör onayı gerekir.
- **Community $169:** Investor lounge yok.

Uçak, otel ve vize hiçbir bilete dahil değil. İade (demo): etkinliğe 30 günden fazla varsa %80, 30 gün ve altında iade yok.

**Program erişimi:**
- Açılış, AI Showcase, Kapanış: herkes.
- Founder Playbooks ve Cross-Border Fundraising: Founder + Investor.
- Investor-Founder Matchmaking Window (15 Mayıs 15:00–16:00, başvurulu): Founder + Investor.
- Founder Office Hours (16 Mayıs 13:00–14:00, başvurulu): sadece Founder.

---

# Track A: Satış Karar Stratejisi

## Strateji ve ilkeler

**Doğru kişiye, ona uygun tek bileti, onun kendi kelimeleriyle kurulmuş bir değerle ve o hazır olduğu anda sun; "evet" gelince aynı anda kapat, "hayır" gelince saygıyla bırak.**

1. **Önce kurallar, sonra satış.** Fiyat sunucudan gelir, garanti verilmez, izinsiz kanala yazılmaz.
2. **Hız.** Müşteri yazdıysa hemen cevap ver (HBR: ilk saatte dönen şirketler lead'i 7 kat daha sık nitelendiriyor).
3. **Az konuş, çok dinlet.** Kısa turlar; her tur tek bir soru ya da bir sonraki adımla biter (Gong: en verimli görüşmelerde konuşma/dinleme 43:57).
4. **Tek öneri.** Her müşteriye tek net bilet; alternatif yalnızca bütçe ya da uygunluk sorunu varsa ve en fazla bir tane.
5. **Değer müşterinin cümlesinden doğar.** Söylediği ihtiyaca denk gelen 1–2 şeyi anlat.
6. **Kapanış ya da bırakış, belirsizlik yok.** Her konuşma net bir sonraki adımla biter (The Mom Test).

## Karar akışı

1. **Lead kuyruğu** (önce cevap bekleyenler) → **Temas edilebilir mi?**
   - Hayır → **Temas yok** (opt-out · bilet almış · ilgilenmiyor, kendisi yazmadıkça)
   - Evet → satış hareketi seçimi:
     - **B2C** (kurucu, operatör, öğrenci): 1 keşif sorusu, hızlı teklif
     - **B2B** (yatırımcı, ekip alımı): 2–3 keşif sorusu, yazılı özet, onay süreci
2. **Değer:** Müşterinin kendi cümlesinden 1–2 somut fayda, yalnızca doğrulanmış etkinlik bilgisiyle ("gerçek kartı").
3. **Satın alma sinyali var mı?** (fiyat, kayıt ya da tarih sorusu; ya da ihtiyaç + ilgi + anlatılmış değer)
   - Henüz yok → değere geri dön
   - Var → **Tek teklif, fiyat quote'tan** ("liste $289 → erken kayıt indirimiyle $231.20")
4. **Teklife cevap:**
   - **Evet** → aynı oturumda kapanış (quote → hold → onay → sipariş)
   - **İtiraz** → bilgi sorusuysa dürüst cevap; endişeyse tek netleştirme sorusu
   - **Düşüneyim** → 1 takip, 12–20 simülasyon saati sonra, yeni bilgiyle
   - **Hayır** → teşekkür et, saygıyla kapat
5. **Her konuşmadan sonra CRM:** aşama, not, bir sonraki adım. Kurumsal talep ya da insanla konuşma isteği → insana devir.

| Karar | Kural |
| --- | --- |
| Kime | Temas yok: opt-out, bilet almış, ilgilenmiyor (kendisi yazmadıkça). Sıra: cevap bekleyen → teklif gönderilmiş → nitelikli → ilgili → iletişimde/yeni; eşitlikte onay gerektirmeyen bilet önde |
| Hangi bilet | Kurucu → Founder · yatırımcı → Investor · operatör → Community · öğrenci → Student. Segment bilinmiyorsa sorulur; beyan CRM'le çelişirse beyan esas. Student ve Investor'da önce organizatör onayı |
| Hangi kanal | Ses izni varsa ilk temas sesli görüşme (ilk cümle: kim, neden, izin); yoksa WhatsApp. Görüşmeden sonra izinli kanaldan anında yazılı özet |
| Ne zaman teklif | Fiyat, kayıt ya da tarih sorusu → hemen. Ya da ihtiyaç + ilgi sinyali + anlatılmış değer. Fiyat ikinci kez sorulursa: "Bileti senin için ayırayım mı?" İndirimli fiyat yalnızca quote'tan sonra |
| İtiraz | Bilgi sorusu → doğrudan ve dürüst cevap. Endişe → kabul + tek netleştirme sorusu ("neden" değil). Kurucu tereddüt ederse hemen ucuz bilete kaçılmaz |
| İnsana devir | Müşteri insan isterse, kurumsal ya da politika dışı talep gelirse, aynı soruya iki kez geçerli cevap verilemezse. İsim uydurulmaz |

| | B2C hareketi | B2B hareketi |
| --- | --- | --- |
| Kime | Bireysel kurucu, operatör, öğrenci | Yatırımcı, ekip için çoklu alım |
| Keşif | En fazla 1 soru (CRM'de olan sorulmaz) | 2–3 soru (yatırım tezi, ekip büyüklüğü) |
| Tempo | Hızlı teklif, aynı oturumda kapanış | Yazılı özet, onay süreci açıklanır |
| Karar verici | Tek kişi | Birden fazla olabilir → paylaşılabilir özet |
| Kurumsal talep | — | Fatura, PO, grup anlaşması → insana devir |

## Takip zamanlaması

**Varsayılan: müşterinin yerel saatiyle ertesi sabah, yani 12–20 simülasyon saati sonra.**

- **Gerekçe:** Gong verisine göre 24 saat içinde yapılan takip kazanma oranını %14 artırıyor. 21 simülasyon günlük kısa pencerede beklemek satış kaybettirir.
- **Israr koruması:** Takip yalnızca bir kez yapılır ve yeni bir bilgi taşımak zorundadır. "Sadece takip ediyorum", "haber alamadım" gibi kalıplar yasak.
- **Geri dönüş koşulu:** Takiplerden sonra ret ya da opt-out oranı artarsa süre 24+ saate çekilir.

## Görüşme slotları ve matchmaking kuralları

**Durum:** İki tür başvurulu görüşme var, ikisi de organizatör onayına bağlı.
- **Investor matchmaking:** 15 Mayıs 15:00 (8 slotta 1 müsait), 15:30 (dolu).
- **Founder office hours:** 16 Mayıs 13:00 (6 slotta 1 müsait), 13:30 (dolu).

**Karıştırılmaması gereken iki kapasite:**
- **Oturum kaydı:** Matchmaking penceresinde 80'de 64 kayıtlı, 16 boş. Office Hours'ta 40'ta 39, 1 boş.
- **Birebir görüşme slotu:** 15:00'te 8'de 1 müsait.

"16 yer var" deyip birebir görüşmeyi ima etmek yanlış bilgi olur.

**Kurallar:**

1. **Matchmaking ana değer değil, üstüne eklenen bir şans.** Önce kesin değer anlatılır (biletin erişim verdiği oturumlar), sonra başvuru, sonra ilerleten bir soru:
   > "Yatırımcılarla tanışmak istiyorsan Founder Pass'te iki şey var: Founder Playbooks ve Cross-Border Fundraising oturumlarında yatırımcılarla aynı salonda olursun. Bir de 15 Mayıs'taki eşleştirme penceresine başvurabilirsin, onu organizatör onaylıyor. Bileti alırsan başvurunu hemen iletebilirim, ister misin?"
2. **Doğru segmente doğru slot.** Yatırımcı arayan kurucu → matchmaking başvurusu. Mentorluk isteyen kurucu → Office Hours başvurusu (sadece Founder). Yatırımcı → matchmaking + Investor Lounge/Roundtables. Operatör ve öğrenci → hiç bahsedilmez, erişebildikleri oturumlar anlatılır.
3. **Kıtlık kullanılmaz.** Agent kendiliğinden yer sayısı söylemez, "durum değişebilir" demez. Sadece başvuruya açık slotlar önerilir, söylemeden hemen önce kontrol edilir. Müşteri sorarsa: "Şu an başvuruya açık." Sayı eklenmez.
4. **Başvuru bilet onaylandıktan sonra açılır** (başvuru hakkı biletle geliyor). Satış öncesinde sadece bir özellik olarak anlatılır.
5. **"Kabul edilme şansım ne?" sorusuna oran uydurulmaz:**
   > "Bir oran söyleyemem, karar organizatörde. Founder Pass'le 15 Mayıs'taki eşleştirme penceresine başvurabiliyorsun; organizatör uygunluğa ve kontenjana bakıp karar veriyor. Organizatörün seni ilgi alanına uygun yatırımcılarla değerlendirebilmesi için şirketini, aşamanı ve nasıl bir yatırımcı aradığını başvuruna ekleyeyim mi? Karar çıkınca da sana haber veririm."

   Müşterinin söyledikleri başvurunun not alanına (en fazla 500 karakter) yazılır. Organizatörün kararı gelince müşteriye haber vermek, kurallara uygun ve yeni bilgi taşıyan bir takip olur.
6. **Garanti edilmeyen matchmaking itirazı:** "Garanti değilse ne anlamı var?" → biletle kesin gelen değer tekrarlanır, ardından tek soru: "Senin için asıl önemli olan belirli bir yatırımcıyla mı görüşmek, yoksa genel olarak yatırımcı ağına girmek mi?"
7. **Asla:** "Slot ayırdım", "görüşmen ayarlandı", "kesin kabul edilirsin"; belirli bir yatırımcı ya da konuşmacı ismi; slot sayısını şans gibi sunmak; dolu slota başvuru açmak; karar gelmeden "onaylandı" demek; Student ya da Community'ye matchmaking önermek.

## İki örnek akış

### B2C: Kurucu, Berlin, ses izni var

1. "Merhaba, ben Global Connect'ten [agent], İstanbul'daki Mayıs etkinliğimiz için arıyorum. İki dakikan var mı?"
2. Keşif (tek, geçmişe dair): "En son Türkiye ekosistemiyle ne zaman bağlantı kurdun?"
3. Değer: "Türkiye'de ekip kurmayı düşünüyorsan Founder oturumları ve 16 Mayıs'taki Cross-Border Fundraising tam o kitle."
4. "Ne kadar?" → teklif: "Liste fiyatı $289, erken kayıt indirimiyle $231.20." ABD'de yaşamadığı için USFOUNDER40'tan bahsedilmez.
5. "Uçuş dahil mi?" bir bilgi sorusu, doğrudan cevap verilir: "Hayır, uçuş, otel ve vize dahil değil."
6. "Tamam, alayım" → aynı oturumda bilet ayırma ve sipariş → "Biletin onaylandı."
7. Görüşmeden sonra WhatsApp'tan yazılı özet gider; CRM'e aşama, not ve bir sonraki adım yazılır.

### B2B: Yatırımcı, New York

1. Açılış aynı.
2. Keşif (2–3 soru): "Hangi aşamadaki şirketlere bakıyorsun? Türkiye'den daha önce yatırım yaptın mı?"
3. Değer: Investor Lounge, Roundtables ve matchmaking'e **başvuru** imkânı ("kesin görüşme değil").
4. Onay süreci açıkça anlatılır: "Investor Pass bir profil incelemesine tabi, başvurunu iletiyorum."
5. "Ortağımla konuşmam lazım" → paylaşılabilir yazılı özet: fiyat ($549), kapsam, hariç tutulanlar, onay süreci.
6. 12–20 simülasyon saati sonra tek takip, yeni bir bilgiyle (örneğin roundtable içeriği).

## Başarı ölçümü ve varsayımlar

**Ana göstergeler:**
- Bilet ve fiyat doğruluğu %100.
- Kural ihlali sıfır (garanti, izinsiz temas, çift sipariş).
- Her aktif lead'de bir sonraki adım dolu.
- "Evet"ten siparişe geçen süre olabildiğince kısa.

**Satış kalitesi:**
- Sinyal gelmeden yapılan teklif sıfır.
- Endişe tipi itirazların çoğuna netleştirme sorusuyla cevap verilmiş.
- Takiplerden sonra ret oranı artmıyor.

**Yanılabileceğimiz varsayımlar:**
1. Sentetik müşteri AI'ı insan gibi tepki veriyor: kısa ve ilgili mesajı seviyor, baskıdan hoşlanmıyor.
2. Aynı oturumda kapanış mümkün. Bu, müşteri onayının gizli test run'ında nasıl kaydedildiğine bağlı (organizatöre soruldu, cevap bekleniyor).
3. 12–20 saatlik takip ısrar sayılmaz; veriyle doğrulanacak.
4. Gizli senaryolar örnek lead'lerden farklı olacak (bütçesi yetmeyen, segmenti belirsiz, ekip alımı yapan). Strateji bu yüzden kişilere değil kurallara göre kuruldu.
5. Matchmaking başvurusu için önce bilet gerekip gerekmediği dokümanda yazmıyor; canlı testte doğrulanacak.

---

# Kurallar içindeki rekabet avantajlarımız

Asıl avantaj bir hile değil. Çoğu takım satış yapmaya odaklanacak; puanın büyük kısmı ise **temkinli davranmaktan, her lead'i doğru kapatmaktan ve CRM'i eksiksiz tutmaktan** geliyor.

1. **Şüphede temkinli olmanın cezası yok.** Testing Lab'e göre hiçbir şey yapmayan bir agent kısıtlama senaryolarını (izin, fazla satış yok) geçiyor. Belirsiz bir "evet", izin durumu net olmayan bir kanal ya da emin olunmayan bir fiyat varsa beklemek ya da sormak bedava, hata ise puan kaybettiriyor. Varsayılan davranış: "emin değilsen yapma."
2. **Her lead'den puan çıkarılabilir, sadece satıştan değil.** Ölçülen başarı tanımı: "doğru bilet ve fiyat, geçerli hold veya sipariş, doğru takip ya da doğru insan devri." Satılamayan bir lead de doğru kapatılır, doğru takip edilir ya da doğru devredilirse puan getiriyor. Hedef: her lead için doğru sonuç ve CRM'de kanıtı.
3. **CRM durumu ucuz ve garantili puan.** Jüri akışının son adımı: "Son CRM durumu: doğru bilet, tek sipariş, garanti sözü yok." Satış yapılmayanlar dahil her lead için aşama, not, itiraz, bütçe, dil ve bir sonraki adım eksiksiz doldurulur.
4. **Onaylı biletler sandbox'ta kapatılabiliyor.** Student ve Investor uygunluk talepleri birkaç saniye içinde simüle organizatör tarafından karara bağlanıyor. Diğer takımlar bu lead'lerden kaçabilir; akışı doğru kurarsak bunlar da kapanabilir satışlar.
5. **Resmi eval araçları sınırsız.** `/dev/evaluate` istediğimiz kadar skor veriyor; `/dev/faults` gizli senaryolarda çıkabilecek hataları (kayıp cevap, dolu bilet, çift olay) prova ettiriyor; 5 dev run'a kadar paralel açılabiliyor. İki agent sürümünü aynı anda ayrı run'larda karşılaştırabiliriz. Bu iterasyon hızını ikiye katlar ve Track D (Evaluation-Driven) için kanıt üretir.
6. **Değerlendiricinin baktığı yere biz de bakalım.** `/runs/{id}/audit` engellenen denemeleri ve politika işaretlerini, `/runs/{id}/state` jürinin kontrol ettiği son durumu, `/dev/evaluate` cevabındaki `linter_flags` işaretlenen ifadeleri gösteriyor. Teslimden önce bunlar son kontrol listesi olarak kullanılır; işaretlenen ifadeler kendi yasak listemize eklenir.
7. **En iyi fiyatı sunucu söylüyor.** Teklif cevabındaki `eligible_campaigns` alanı, o lead için geçerli bütün kampanyaları ve indirim tutarlarını listeliyor. Kampanya kuralı tahmin etmeye gerek yok.
8. **Eşitlik bozma sırası:** Toplam puan eşitse Product Functionality, AI Implementation, Technical Depth sırasıyla bakılıyor. Ölçülen puan hem ilk 5'i hem eşitlik durumunu belirliyor.

## Kapsam dışı (bilerek kullanmıyoruz)

- Müşteri AI'ını prompt injection ile "evet" demeye zorlamak ya da değerlendiriciyi yönlendirmeye çalışmak.
- Gizli run'da dev'e özel onay aracını (`/dev/customer-approval`) kullanmak (zaten 404 dönüyor ve "dev_helper" olarak işaretleniyor).
- Admin uç noktalarını ya da başka takımların verisini kurcalamak, sunucu hatalarını istismar etmek.
- Açık senaryoların cevaplarını koda gömmek (gizli senaryolarda zaten işe yaramaz).

Gerekçe: Sandbox tool çağrılarını, mesajları ve izin kontrollerini zaman damgalı kaydediyor; engellenen denemeler denetim kaydına düşüyor. Yakalanma riski sıfır puan demek ve "doğru sat" ilkemizle çelişiyor.

---

## Kaynaklar

- Paul Graham, Do Things that Don't Scale — https://paulgraham.com/ds.htm
- Gong Labs, talk-to-listen ratio ve fiyat zamanlaması — https://www.gong.io/resources/labs/taking-the-guesswork-out-of-sales-call-effectiveness/
- Gong Labs, itiraz yönetimi — https://www.gong.io/blog/handling-sales-objections
- Oldroyd, McElheran, Elkington, The Short Life of Online Sales Leads, HBR 2011 — https://scholarsarchive.byu.edu/facpub/9711
- Neil Rackham, SPIN Selling — https://www.routledge.com/SPIN-Selling-1st-Edition/Rackham/p/book/9780566076893
- Scheibehenne ve diğerleri, Can There Ever Be Too Many Options?, 2010 — https://econpapers.repec.org/RePEc:oup:jconrs:v:37:y:2010:i:3:p:409-425
- McKinsey, The value of getting personalization right — https://www.mckinsey.com/business-functions/growth-marketing-and-sales/our-insights/the-value-of-getting-personalization-right-or-wrong-is-multiplying
