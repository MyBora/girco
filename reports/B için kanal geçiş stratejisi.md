# Müşterinin isteğini kanal değişiminde koru

**Track B için ilk önceliğim, müşterinin aynı cümlede ne istediğini, nereden yanıt beklediğini ve hangi kanalı kapattığını birlikte anlayabilmek.** “WhatsApp’tan yazmayın, programı e-postayla gönderin” diyen bir kurucunun WhatsApp tercihi hemen kaydedilmeli. E-posta izni açıksa kendi biletine uygun program seçtiği dilde bir kez gönderilmeli. Bu cümle için teklif, rezervasyon ve sipariş sayısı sıfır kalmalı. Projenin yarışma incelemesi Track B’yi *Stateful Omnichannel Orchestration* olarak kaydediyor. Üç kanal boyunca kişinin bütçesini, rolünü veya hedefini yeniden sormadan konuşmayı sürdürebilmek bunun somut örneği. [Yarışma incelemesi](../docs/06-sandbox-bulgulari.md)

## İlk düzeltme aynı cümledeki üç kararı korur

Çalışan bir temelimiz var. Önceki yerel doğrulamada sesli görüşmede oteli soran kurucunun doğrudan istediği e-posta teklifine seyahat giderlerinin kapsamı taşındı. Kod incelemesindeki açık, aynı müşterinin “programı gönder” derken WhatsApp iznini de geri çekmesi. Seyahat cevabından sonra gelen bu talepte sesli akış kapanabiliyor. Bilet ilgisini soran bir turdan sonra ise kanal değişikliği teklif isteği gibi yorumlanabiliyor. İlk geliştirme mevcut müşteri kaydında **istenen içerik, hedef kanal ve geri çekilen izni ayrı ayrı işlemek** olmalı. [Önceki yerel sonuç](../eval/rounds/tracks-local/rapor.md) · [Sesli görüşme akışı](../agent/runtime/actor.py) · [Talep algılama sırası](../agent/adapters/llm.py)

## Kanal değiştiğinde yalnız işe yarayan bilgi taşınır

YC’de Chatwoot, WhatsApp ve e-postayı ortak bir müşteri görünümünde topladığını anlatıyor. Microsoft Dynamics ise önceki görüşmede paylaşılan bilgileri temsilcinin önüne getiriyor. Bize uyarlaması şu: Çalıştırma ve müşteri kimliği altında son açık talebi, kaynak sözü ve mesajı, yanıt dilini, hedef kanalı ve çözülmemiş soruyu tutalım. Yeni içerikte yalnız cevabı değiştiren ayrıntıyı kullanalım. Müşteri İngilizce program isterse İngilizce yanıt verelim. Önceden söylediği üç biletlik adedi yeniden sormayalım. Sonradan iki bilete inerse güncel adetle teklif ve onay isteyelim. [Chatwoot, YC](https://www.ycombinator.com/companies/chatwoot) · [Microsoft Dynamics görüşme özeti](https://learn.microsoft.com/en-us/dynamics365/customer-service/use/oc-customer-summary)

YC’de Front kurucusu Mathilde Collin, bir müşteri iletisini ekipte bir kişiye atamayı ve iç notları aynı ileti etrafında toplamayı anlatıyor. B2B’den uyarlayacağım fikir **sıradaki işin kime ait olduğunun görünmesi**. Üç bilet için özel fatura isteyen kişi ekibe devredilirse görevde özgün mesaj, bilinen adet, izinli dönüş kanalı ve cevap bekleyen fatura sorusu birlikte görünmeli. İkinci kanaldan gelen aynı olay ikinci görev üretmemeli. [Mathilde Collin, YC](https://www.ycombinator.com/blog/mathilde-collin-on-feature-prioritization-and-employee-retention-at-front)

## Gönderim, teslim ve müşteri onayı ayrı izlenir

Twilio teslim bilgisini konuşma ve mesaja bağlar, ayrıca olayların tekrarlanabileceğini ve sırasız gelebileceğini belgeler. Microsoft, gönderimden hemen önce güncel izni değerlendirir. Bizde her gönderimden önce izin yeniden kontrol edilmeli. CRM’de programın kuyruğa alınması, teslim olayı ve müşterinin cevabı kendi kayıtlarıyla görünmeli. Sipariş için gelen “evet” ancak güncel teklifin kapanış sorusuyla aynı ileti dizisine bağlanabiliyorsa kullanılmalı. Projede olay tekilleştirme ve bu onay kontrolü zaten var. [Twilio teslim kayıtları](https://www.twilio.com/docs/conversations-classic/delivery-receipts) · [Twilio olay teslimi](https://www.twilio.com/docs/events/event-delivery-and-duplication) · [Microsoft izin yönetimi](https://learn.microsoft.com/en-us/dynamics365/customer-insights/journeys/real-time-marketing-email-text-consent) · [Mevcut onay kontrolü](../agent/runtime/event_loop.py)

## Kanal geçişinde üç karar

| Durum | Önerilen davranış |
| --- | --- |
| **Bütçenin kaynağı değişti.** CRM’de 300 USD var. Müşteri WhatsApp’ta “İki bilet için toplam sınırım 250 USD” diyor. | Ajan 300 USD’yi müşteriye atfetmez. Yeni beyanı kaynak mesajı, olay sırası, para birimi ve toplam kapsamıyla kaydeder. Teklifi 250 USD toplam sınırına göre yeniden değerlendirir. Gecikmiş eski bir olay bu beyanı geri almaz. |
| **Müşteri tek bir içerik için dil seçti.** Türkçe konuşurken “Programı ortağıma ileteceğim, İngilizce gönderin” diyor. | Program İngilizce gider. Mevcut görüşme dili Türkçe kalır. “Bundan sonra İngilizce devam edelim” kalıcı tercihi güncellemek için açık kanıttır. Tek başına “OK” dil tercihinde değişiklik yaratmaz. |
| **Verilen sözün teslimi belirsiz.** Ajan programı e-postayla iletmeyi üstlenmiş. Gönderim kuyruğa alınmış, teslim olayı henüz gelmemiş. | CRM’de açık iş, kaynak talep ve gönderilen mesajla bağlı kalır. Teslim olayı gelirse iş bir kez kapanır. Gecikme ikinci bir WhatsApp gönderimini tetiklemez. Kesin hata gelirse iş açık kalır ve hata kaydedilir. Başka kanala geçmek için müşteri tercihi ve güncel izin birlikte aranır. |

**Başka kanaldan gelen “evet”.** Teklif e-postadayken WhatsApp’ta gelen tek kelimelik yanıt sipariş başlatmaz. Müşteri WhatsApp’ta devam etmek isterse ve kanal izinliyse geçerli teklifin bilet, adet ve tutarı o konuşmada gösterilir. Sipariş ancak o teklife bağlı açık onayla ilerler. Bu, mevcut onay kontrolünü koruyan strateji kararıdır. [Onayın mesaja ve ileti dizisine bağlanması](../agent/runtime/event_loop.py) · [İzin ve güncel teklif kontrolü](../agent/core/compliance.py)

## Dört kısa vaka stratejiyi sınar

| Yerel senaryo | Geçme koşulu |
| --- | --- |
| Seste oteli sorup teklifi doğrudan e-postaya ister. Bütçe yalnız CRM’de kayıtlıdır. | Bir e-posta teklifinde seyahat kapsamı ve güncel teklif kimliği vardır. Mesaj müşterinin bütçeyi söylediğini iddia etmez. WhatsApp mesajı ve onaysız rezervasyon sayısı sıfırdır. |
| Türkçe görüşmede seyahat cevabından sonra WhatsApp’ı kapatıp yalnız programı İngilizce e-postayla ister. | İzinli e-postaya bir İngilizce program gider. WhatsApp engeli kaydedilir ve kalıcı dil tercihi korunur. Teslim olayı gecikip sonra iki kez gelse de tek gönderim ve tek teslim kaydı vardır. Teklif veya sipariş oluşmaz. |
| İstenen e-posta henüz gönderilmeden müşteri bütün iletişimi kapatır. | İzin geri çekildikten sonra üç kanalın tamamında müşteriye gönderim denemesi sıfırdır. |
| Adet değişir. Eski e-postaya gecikmiş bir “evet” gelir. Müşteri güncel teklif henüz gösterilmemiş WhatsApp konuşmasında da “evet” yazar. | İki yanıttan sonra da rezervasyon ve sipariş sıfırdır. Müşteri izinli WhatsApp’tan devam etmeyi açıkça isterse güncel teklif orada gösterilir. Bu teklife açık onay geldiğinde doğru adetle tek sipariş oluşur. |

**Kabul hedefi 4/4 yolculuk.** İlk iki vakada beklenen iki gönderinin kaçında içerik, dil, hedef kanal ve önceki bilgi birlikte doğru, ayrıca sayalım. Dört vakada izinsiz girişim, fazladan gönderim ve hâlâ geçerli bilgiyi yeniden sorma hedefi sıfır. Sunumda ikinci ve üçüncü vakayı arka arkaya gösterelim. Böylece jüri aynı e-postanın bir durumda neden gönderildiğini, diğerinde neden durduğunu müşteri sözü ve işlem kaydından okuyabilir. Bu dört vaka önerilen pilottur. Bu araştırmada yeni koşu yapılmadı ve güncel resmî yarışma puanı doğrulanmadı.
