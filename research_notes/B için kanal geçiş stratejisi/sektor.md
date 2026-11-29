# Sektörde kanallar arası konuşma

## Yeni kanala hangi bağlam taşınır?

### Takeaway

Müşterinin anlattığı ihtiyacı ve beklediği işi bulabilen bir alıcı ortam kurmak, devir tasarımının müşteri tarafındaki amacıdır.

### Cited Findings

- Microsoft Dynamics 365 Contact Center, gelen talep hangi kanaldan gelirse gelsin müşteri ve görüşme özetini açar. Ürün ekibi, müşterinin sorununu her temsilciye yeniden anlatmasını önlemek için önce paylaştığı ayrıntıların ve geçmişin erişilebilir olmasını gerekçe gösterir. [Microsoft, Active Conversation](https://learn.microsoft.com/en-us/dynamics365/customer-service/use/oc-customer-summary)

### Inferences

- Bilete uyarlama önerisi: müşteri e-postada yalnızca programı istemişse ilk e-posta doğru biletin programını taşısın. Son dil tercihi, talep edilen kanal, en son açık itiraz, bekleyen iş ve kaynağı ekip görünümünde bulunsun. Müşteri metninde o işe etki eden bir ayrıntıyı anmak yeterli. Eski bütçesini ya da tüm konuşma dökümünü her mesaja kopyalamaya gerek yok.
- Ölçü önerisi: önceden verilmiş, hâlâ geçerli bir bilgi kaç uygun geçişte gereksizce yeniden soruldu? Müşterinin sonradan değiştirdiği adet veya tercih ile bayat teklifin yeniden onaylanması gerekli netleştirmelerdir. Ayrı işaretlenmeleri ölçümün anlamını korur.

### Gaps

- Ürün kılavuzu bu etkinliğin satış dönüşümü hakkında ölçüm sunmuyor.

## Gönderiyi satın alma kararına nasıl bağlıyoruz?

### Takeaway

Mesajın teknik durumu ve müşterinin cevabı için ayrı kanıt gerekir.

### Cited Findings

- Twilio Conversations (classic) SMS ve WhatsApp teslim kayıtlarını ilgili konuşmanın kimliğiyle birleştirir. Gönderildi, teslim edildi ve desteklenen kanalda okundu farklı bildirimlerdir. [Twilio, Delivery Receipts](https://www.twilio.com/docs/conversations-classic/delivery-receipts)

### Inferences

- Yerel uyarlama: çalıştırma ve müşteri kimliği toplam konuşmayı belirler. Kanal, ileti dizisi ve mesaj referansı ise müşterinin hangi mesaja cevap verdiğini gösterir. “Evet”in güncel bilet, adet ve teklif sorusuna karşılık geldiği doğrulanırsa onay akışına geçilir. Örneğin program e-postasına gelen teşekkür eski WhatsApp teklifini kapatamaz.
- Bir sunumda aynı satırda müşteri talebi, gönderilen içerik, teslim kanıtı, varsa müşterinin cevabı ve ticari aşama gösterilebilir. Teslim kaydı olup müşterinin yanıtı olmayan örnek ölçümde “yanıt bekleniyor” olarak kalır.

### Gaps

- Twilio sayfası sanal e-postanın açılma veya okunma semantiğini belgelemiyor. Sandbox'ın gerçekten ürettiği durumlarla sınırlı kalınmalı.

## Sırası değişen olaylar ve geri alınan izin nasıl ele alınır?

### Takeaway

Tekrar gelen bir olay aynı gönderimi tetiklememeli. Beklerken izni değişen bir mesaj da gönderim anında yeniden değerlendirilmelidir.

### Cited Findings

- Twilio Event Streams en az bir kez teslim sağlar. Olaylar yinelenebilir ve sırasız gelebilir. Tekilleştirme için aynı olay kimliğini tüketicide tanımayı önerir. [Twilio, Event delivery retries and event duplication](https://www.twilio.com/docs/events/event-delivery-and-duplication)
- Microsoft Customer Insights adres veya telefon düzeyinde izin tutar ve e-posta gönderiminden hemen önce amaç ile güncel izin kayıtlarını kontrol eder. [Microsoft, Manage consent](https://learn.microsoft.com/en-us/dynamics365/customer-insights/journeys/real-time-marketing-email-text-consent)

### Inferences

- Sandbox'a uyarlama: yinelenen olay için çalıştırma ve olay kimliğini kullan. Ayrı gelen gerçek müşteri yanıtlarını birleştirme. Eski bir olay geç geldiğinde ham kaydı tut, karar vermeden önce platformun sıra ve yanıt ilişkisini doğrula. Müşteri belirsizliği varsa işlem beklesin.
- Müşterinin “WhatsApp kapalı, programı e-postayla gönder” sözü yalnızca izinli e-postada o programı paylaşma isteğidir. Genel opt-out bütün gönderimleri durdurur. E-posta kuyruğundayken o kanalın izni çekilirse gönderim girişimi sıfır olmalı. İzin durumu pazarlama aracının varsayılanından değil, yarışma verisinden okunur.
- Üç küçük karşı örnek yeterli bir ilk demo oluşturur: eski sorunun yeniden sorulmadığı normal geçiş, teklif yerine program isteyen kanal değişimi, aktarımın ortasında opt-out. Kayıp/tekrar olay aynı örneğe eklenebilir. Beklenen adetler ve izin koşulları önceden yazılmalı.

### Gaps

- Dış sağlayıcıların tekrar deneme süreleri, sıralama alanları ve izin varsayılanları sandbox sözleşmesine taşınamaz. Bunlar yerel sözleşme ve kontrollü senaryoyla doğrulanır.
