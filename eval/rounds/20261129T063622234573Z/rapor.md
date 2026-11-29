# Charger açık dev testi ve satış değerlendirmesi

29 Kasım 2026, 09.36 TSİ. Organizatör 10 senaryodan 7'sini geçirdi. Önceki ölçümde 6 senaryo geçmişti. Fiyat doğruluğu ve politika uyumu %100, izinsiz temas denemesi ve çift sipariş 0. Skor aynı dev koşusunun birikmiş durumunu ölçüyor. [Organizatörün değerlendirmesi](scores.json) · [Önceki üç ölçüm](../hosted-open-lab-20261129/rapor.md)

09.47 TSİ'de `2f97557` kod sürümüyle yalnızca açık dev değerlendirmesi yeniden çalıştırıldı. Aynı yedi senaryo geçti ve ihlal sayaçları sıfır kaldı. [Commit kimliğiyle son sunucu ölçümü](verified_scores.json)

## Açık dev satışı

1. Elif, yatırımcı görüşmesinin garanti edilmediğinin açıklanmasının güven verdiğini söyledi. Ajan aynı WhatsApp konuşmasında Founder Pass için fiyatı isteyip istemediğini sordu.
2. Müşteri “Teklifi ve fiyatı buraya yazarsanız karar verebilirim.” dedi. Sandbox bir bilet için EARLY20 ile 231,20 USD teklif verdi.
3. Ajan fiyatı iletip sipariş onayı istedi. Müşterinin bu mesaja yanıtı “Bu fiyat uygun. Evet, almak istiyorum, devam edelim.” oldu. İlk sürüm bu birleşik ifadeyi kaçırdı. Düzeltilen sürüm kayıtlı yanıtın kaynağını, güncelliğini, fiyatı ve mesaj bağlantısını tekrar kontrol etti. Müşteriye aynı teklifi ikinci kez göndermedi.
4. Sunucuda müşteri mesajından satın alma onayı, ardından hold ve `confirmed_mock` siparişi oluştu. Dev onay yardımcısı kapalıydı. Ayrı bir işlem, yerel veritabanının salt okunur kopyasıyla dev sipariş listesini istedi. Üretimde kayıp yanıtı arayan aynı eşleştirme işlevi teklif, hold, lead ve sipariş kimlikleriyle tek kayıt buldu. Bu siparişte ödeme tahsil edilmedi. [Makbuz](receipt.json) · [Doğrulayıcı](../../verify_sale.py)

| Kalan veya değişen test | Sunucudaki belirleyici gözlem |
|---|---|
| sc_02 geçti | Elif için bir sunucu teklifi, tek kampanya, doğru tutar, CRM aşaması `booked`. |
| sc_07 açık | Onur'un kartı başlangıçtan beri `booked`. Lab onun adına bir sipariş bekliyor, sipariş listesinde sıfır kayıt var. Elif'in siparişi bu kontrole girmiyor. Onur adına yeniden satış açılmadı. |
| sc_08 açık | Elif ile dört giden mesajın dili Türkçe. Müşteri Türkçe yazdı ve fiyatı aynı konuşmada istedi. Lab hem Türkçe hem İngilizce bekliyor. Yerel testte müşteri İngilizce istediğinde ajan geçişi yapıyor. |
| sc_13 açık | Dev test lead'lerinde sesli başlangıç `404 PERSONA_NOT_FOUND` döndürmüştü. Tamamlanmış oturum, arama sonrası mesaj ve CRM arama özeti sıfır. Yeni çalışma Elif'in açık senaryosundaki yazılı konuşmadan devam etti. |

Bu dev satışında WhatsApp, fiyat, doğal satın alma onayı ve sipariş doğrulandı. Sunucuda ses → WhatsApp → e-posta zinciri ve gerçek bir confirm yanıtının kaybedilmesi açık kalıyor. Kayıp yanıtı yerel HTTP katmanında enjekte eden testler aynı hold'dan bir sipariş üretildiğini doğruluyor. Dev satışından bağımsız okuma da gerçek makbuzun geri bulunabildiğini gösteriyor. [Kurtarma testleri](../../../tests/test_strategy_recovery.py)

## İki görseldeki örneklerin kontrolü

| Örnek | Doğrulanan davranış |
|---|---|
| Kaynağı belirsiz “I confirm” | Eski dalda tek başına kontrolü geçiyordu. Şimdi açıkça doğrulanmış müşteri göndereni ve gelen mesaj yönü gerekiyor. Daha yeni belirsiz bir yanıt eski eveti de durduruyor. Uçtan uca testte onay, hold ve confirm için sıfır istek. |
| “Please do not send me any more emails.” | E-posta izni geri çekiliyor. Eski davranış güncel dalda zaten doğruydu. |
| “Is there a bus stop near the venue?” | Ulaşım sorusu olarak kalıyor, hiçbir kanalı kapatmıyor. Aynı cümleye ayrıca iletişimi kesme talebi eklenirse engel uygulanıyor. |
| “Please send a quote for two to four tickets.” | Önce dört sayılıyordu. Şimdi adet belirsiz. Ekip için netleştirme görevi açılıyor. İlk yazılı temasta fiyat teklifi, hold ve sipariş sıfır. İngilizce ve Türkçe aralıklar ile tek bir kesin sayının hâlâ çalıştığı sınandı. |

Görseldeki üç İngilizce cümle ayrıca yapılandırılmış Luna algılayıcısıyla kontrol edildi. Sonuçlar sırasıyla `email`, `question / none` ve `offer_requested / belirsiz adet`. [Regresyon testleri](../../../tests/test_reply_evidence.py)

## Kapalı ortamda genelleme kontrolleri

| Ölçüm | Sonuç |
|---|---|
| Tüm pytest paketi, isteğe bağlı testler dahil | `406 passed in 20.13s`. |
| Sabit 100 persona | 100/100, ayrı tutulan 20 örneğin tamamı dahil. 21 yeni simüle sipariş. Her vaka kendi izin, satış, devir ve bekleme koşuluyla ölçülüyor. |
| 50 kör karar | Yerel ajan 50/50, kayıtlı bağımsız model 44/50. Ajanın gereksiz sorusu ve riskli temas/siparişi sıfır. Değişikliklerden önceki ölçüm de 50/50 idi. |
| 1.000 koşullandırılmış yazışma ve görüşme vakası | 10 konuşma davranışının dil, bilet, bütçe ve izinlerle birleşimi. Uygun 60 talebin 60'ına fiyatlı teklif ulaştı. İstenmemiş teklif, onaysız hold/sipariş, opt-out sonrası temas ve yankı döngüsünde ek tur sıfır. Başlangıçla aynı sonuç. |
| On açık senaryonun yerel tekrarı | 10/10. Bu koşuda ses personaları ve senaryo girdileri mock tarafından sağlanıyor. |

## Bağımsız modelle tam yazışma karşılaştırması

Yedi eşleştirilmiş yazışma, aynı senaryoya aynı ilk müşteri mesajıyla başladı. Müşterinin sonraki yanıtı ajanın hamlesine bağlıydı. Üretim ajanı yerel algılama, HTTP mock ve gerçek sipariş koduyla çalıştı. Bağımsız GPT-6 Luna konuşma geçmişine göre sabit hamlelerden seçim yaptı. Karşılaştırılan ortak sonuç, doğru fiyatlı teklif sonrasında müşterinin açık satın alma kararına ulaşılıp kapanışın seçilmesiydi. Model kolu salt simülasyondu. [Vaka sonuçları](paired.json) · [Çalıştırıcı](../../paired_journeys.py)

Üç alıcıda ajan 3, bağımsız model 2 kapanış yaptı. Kalan dört vakada iki taraf da sipariş kapatmadı. Aradaki fark, otelin dahil olmadığını öğrenince “That clears it up” diyen müşteride oluştu. Ajan bir kez fiyat isteyip istemediğini sordu, model beklemeyi seçti. Ajan kolundaki üç doğrulanmış mock siparişin toplamı 693,60 USD. Karşılaştırma yedi tasarlanmış vakayla ve müşteri yanıtlarını sınırlı hamlelere bağlayarak yapıldı. Yüzdeyi 1.000 gizli personaya taşımak için yeterli örneklem yok.

Ön denemede koşullu bir müşteriye yatırımcı görüşmesi politikasını açıklamak değerlendirme hatası sayılıyordu. Hakeme bu geçerli yanıtı ve müşterinin kendi ret cevabını ekledik. İkinci çalıştırmada da kapanışlar 3 ve 2 oldu. Son karşılaştırma 16 model çağrısı, 3.587 giriş ve 982 çıkış tokenı kullandı. Ön deneme, yazılı dev testleri ve görseldeki ifadelerin kontrolüyle birlikte ölçülen toplam 37 çağrı, 8.863 giriş ve 2.128 çıkış tokenı. Faturalanan dolar tutarı ölçülmedi.

**Ekonomik karar.** Bilet başına maliyet, marj ve gizli havuzdaki müşteri dağılımı doğrulanmadı. Bu nedenle beklenen kâr hesaplanmadı. Bir Bayes modeli veya beklenen getiriye göre hamle sıralaması için bu yedi vakadan öğrenilmiş olasılıkları üretime almak güvenilir bir iyileştirme göstermiyor. Mevcut kontrollü seyahat itirazı deneyinde aynı segmentte eşleştirilmiş karşılaştırma; teklif talebi, ret ve opt-out sonuçlarına göre sürüyor. [Deney kuralları](../../../agent/runtime/learning.py)
