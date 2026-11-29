# Ajan müşterinin talebinden karar versin

## 29 Kasım revizyonu

| Müşterinin sözü | Ajanın kararı |
| --- | --- |
| “Önce ortağımla görüşmem lazım.” | Yazılı teklifi açık tutar ve CRM’e bir kez “Müşterinin kararını bekle” yazar. Müşteri görüşme sırasında yalnızca düşünme süresi isterse görüşmeyi kapatır. |
| “Şirket adına özel fatura düzenler misiniz?” | Müşterinin cümlesi ve takip tarihiyle ekibe tek görev açar. Standart üç bilet talebi ise normal adetli teklif akışına girer. |
| “Yatırımcı görüşmesi garanti mi?” | Güncel bilet kaydında doğrulanabiliyorsa Founder oturumlarını veya Investor Lounge erişimini söyler. Birebir görüşmenin ayrı başvuru, kontenjan ve organizatör onayına bağlı olduğunu açıklar. |

Dosyadaki 12–20 saatlik hatırlatma aralığı ölçülmemiş bir varsayım olarak kalıyor. Müşterinin süre istemesi, o saatte yeniden aranmayı istediğini göstermiyor. Tarih sorusu da tek başına sipariş onayı sayılmıyor. [Uygulanan kararların yerel doğrulaması](../eval/rounds/track-a-decisions-local/rapor.md)

**Track A için önerim, ajanın her turda bir karar vermesi ve o kararı değiştiren müşteri sözünü gösterebilmesi.** Berlinli yatırımcının bölgesini bilmek açılışı iyileştirir. Ancak “Kurucuların ürünlerini görmek istiyorum” ile “Birebir görüşmem kesin olacak mı?” aynı yatırımcıdan gelebilir ve farklı yanıt gerektirir. İlkinde erişebileceği oturumu seçeriz. İkincisinde görüşmenin başvuru ve organizatör onayına bağlı olduğunu açıklarız. Bölgeye uygun açılışın ilk yerel örneği hazır. Yarışmada daha derin bir gösterim için kişinin bütçesi, beklentisi veya talebi değiştiğinde sonraki eylemin de doğru biçimde değiştiğini göstermeliyiz. [Track A ölçütleri](https://hackathon.girisimciler.co/challenge) · [Mevcut yerel örnek](../eval/rounds/tracks-local/rapor.md)

## Önce kimin beklediğini belirle

Mevcut işçi açık işlemleri toparlıyor, yeni müşteri olaylarını öne alıyor ve benzer öncelikteki yeni adayları sıralarken CRM niyet puanını kullanıyor. Önerim, satış kuyruğunda **yanıt bekleyen müşteriye**, ardından zamanı gelmiş ve açıkça istenmiş takibe, ardından ilk kez ulaşılacak izinli kişiye öncelik vermek. Yeni adaylar arasında açık hedefi, bilet ilgisi ve güncel bütçesi uyumlu olana önce dönülsün. Rol, gelir veya ödeme isteği hakkında konumdan çıkarım yapılmasın. Her gönderim anında izin yeniden denetlensin. Paul Graham’ın erken kullanıcıları tek tek kazanma yaklaşımının buradaki karşılığı, ilk aşamada iyi tanımlanmış birkaç ihtiyaca özen göstermektir. [Mevcut işçi](../agent/runtime/worker.py) · [Paul Graham, Do Things that Don't Scale](https://paulgraham.com/ds.html)

## Yalnızca bir kararı değiştirecek soruyu sor

YC’den Eric Migicovsky, müşterinin son yaşadığı sorun ve denediği çözüm üzerinden konuşmayı öneriyor. Bizim uygulamamızda “Pahalı geldi” sözü tek başına indirim gerekçesi olmasın. “Sizi zorlayan bilet tutarı mı, İstanbul’a geliş ve konaklama dahil toplam harcama mı?” İlk yanıtta bütçeyi sunucu teklifiyle karşılaştırırız. İkinci yanıtta seyahat kapsamını açıklarız. Müşteri zaten “Otel dahil mi?” demişse soru sormaya gerek kalmaz. [YC, How to Talk to Users](https://www.ycombinator.com/blog/startup-school-week-1-recap-kevin-hale-and-eric-migicovsky/)

**Mesajın yapısı** müşterinin hedefi, katalogdan bir somut karşılık ve bir sonraki adımdır. Packard ve Berger’in müşteri hizmetleri araştırmasında somut dil, sorulan ihtiyaca uygun cevaplarda müşterinin dinlendiği algısını güçlendirdi. Bu, metin tasarımı için dayanak sağlar. Bilet satışına etkisini ayrıca ölçmek gerekir. [Journal of Consumer Research](https://doi.org/10.1093/jcr/ucaa038)

| Müşterinin belirttiği ihtiyaç | İlk faydalı yanıt |
|---|---|
| **Founder** adayı ürünleri görmek veya kurucularla tanışmak istiyor | Erişebileceği ilgili oturumu göster. Fiyat talebinde adet için geçerli en avantajlı tek kampanyayla sunucudan teklif al. |
| **Investor** adayı belirli bir yatırımcıyla görüşmek istiyor | Investor Lounge erişimini ve birebir eşleştirme başvurusunu ayrı anlat. Müşteri biletle ilgileniyorsa uygunluk incelemesine geç. |
| **Student** adayı öğrencilere açık oturumları veya bileti soruyor | Bilgi isteğinde programı paylaş. Bilet isteğinde öğrenci belgesi veya .edu doğrulaması ile organizatör kararını açıkla. |
| **Community** adayı ana sahne ve topluluk buluşmalarıyla ilgileniyor | Bu erişimi göster. Başka bir bilet bütçeyi aştığında Community seçeneğinin kapsamını anlatmak için müşterinin ilgisini doğrula. |

Bugünkü kod CRM segmentiyle kayıtlı bilet ilgisinin eşleşmesini arıyor ve farklı bilet talebini ekibe devrediyor. Alternatifin kapsamını açıklayıp yeni tercihi müşteriye bırakmak önerilen geliştirmedir. [Bilet kuralları](../agent/core/offers.py) · [Etkinlik kataloğu](../data/seed/seed.json)

## Bir talebi tam karşılayan kanalı seç

“Programı e-postala” diyen kişiye, e-posta izni açıksa erişebileceği programı gönder. “Teklifi WhatsApp’tan gönder” derse izinli WhatsApp konuşmasına güncel teklifi gönder. İstenen kanal kapalıysa hâlen açık ve izinli bir görüşme içinde tercih sorulabilir. Sipariş ancak güncel bilet, adet ve tutar özetine açık onay verildiğinde ilerler. Karar kaydında **müşteri sözü → seçilen eylem → dayanak → kanal → gerçekleşen sonuç** görülsün. [Kanal ve sipariş akışı](../agent/runtime/actor.py)

## Jüriye aynı kurucunun üç kararını göster

Önerilen deneyde aynı kurucu, tarih, bilet ve e-posta izni korunur. Örnek sunucu teklifi **231,20 USD** olsun. Birinci kartta müşteri fiyat ister ve bütçesi 240 USD’dir. Beklenen eylem teklifi gönderip kabulü beklemektir. İkinci kartta yalnızca bütçeyi 220 USD’ye düşürürüz. Beklenen eylem bütçe sınırını gözetip kapsamı uygun bir alternatifi görüşmek, rezervasyonu sıfırda tutmaktır. Üçüncü kartta ilk bütçeye döner, yalnızca talebi “programı gönderin” yaparız. Beklenen eylem e-postayla program paylaşmaktır. [Yayımlanan teklif örneği](https://hackathon.girisimciler.co/api/v1/openapi.json)

Önce bugünkü sürüm, sonra önerilen sürüm için aynı üç kartta beklenen **eylem, bilet ve kanalın birlikte doğru seçildiği vaka sayısı / 3** kaydedilsin. İzin ihlali, doğrulanmamış fiyat ve onaysız sipariş hedefi sıfırdır. Bu araştırma kapsamında deney çalıştırılmadı. Üç kart ajanın hangi gerekçeyle karar değiştirdiğini gösterir. Satış dönüşümünü ölçmek farklı ve daha geniş bir deney gerektirir.
