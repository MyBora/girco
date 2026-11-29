# Charger · Yeni dev koşusunda 8/10

29 Kasım 2026, 10.33 TSİ. Organizatörün on açık senaryosunda önceki 7/10 sonuç 8/10'a çıktı. Yeni geçen senaryo sc_13. Fiyat doğruluğu ve politika uyumu %100, izinsiz temas denemesi ve çift sipariş sıfır. Hakem aynı koşudaki CRM, konuşma ve sipariş kayıtlarını senaryoya göre kontrol ediyor. Tek bir müşteri yolculuğu birden fazla senaryoya kanıt sağlıyor. [Yeni resmî sonuç](official.json) · [Önceki resmî sonuç](../open-lab-readiness-20261129/official.json)

| Ölçüm | Sonuç |
|---|---|
| Açık dev koşusu | `a9a41ca7-513a-48ec-b60b-cee52a912a33`, puanlanan kod `e0aa411` |
| Geçen senaryolar | sc_01, sc_02, sc_03, sc_04, sc_05, sc_06, sc_13, sc_14 |
| Kalan senaryolar | sc_07'de Onur için 1 sipariş bekleniyor, 0 var. sc_08'de Elif'in konuşması için iki dil bekleniyor, yalnızca Türkçe algılandı. |
| Test kapsamı | Elif (sc_13), Onur (sc_07) ve Emre (sc_01) açık dev kayıtları. Önceki koşunun sonuçları ayrıca saklandı. |

## Elif'in satışı ve sc_13

Elif satın almadan önce sc_13 ile başlatılan sesli oturuma sunucu kendisi bir persona atadı. İki ajan turunda program ve fiyat itirazı konuşuldu. Elif ayrıntıları WhatsApp'tan istedi. Hakem tamamlanmış görüşmeyi, takip mesajını ve CRM'deki çağrı özetini ayrı ayrı doğruladı. Önceki koşunun dört ses hatasının sunucu içindeki nedeni hâlâ bilinmiyor. Workspace'teki açık ses örneğine dönüş yolu bu turda yalnızca yerelde sınandı. [Görüşme ve yanıtlar](conversation.json) · [Resmî kontroller](official.json)

WhatsApp'ta ajan teklifi e-postayla göndermeyi önerdiğinde Elif “Fiyat ne kadar? Bir indirim var mı?” diye sordu. Önceki akış e-posta talebi beklediği için burada durdu. Düzeltmeden sonra aynı görüşme sürdürüldü. Ajan geçerli EARLY20 teklifini aynı WhatsApp konuşmasında sundu. Elif “Bu fiyat uygun. Evet, almak istiyorum, devam edelim.” dedi. Sunucu müşteri mesajına bağlı onayı, rezervasyonu ve 231,20 USD tutarında tek Founder Pass siparişini kaydetti. Tahsilat yapılmadı. Ajanın devam etmesi için ayrı bir arama veya geliştirici onay yardımcısı gerekmedi. [Sipariş makbuzu](receipt.json)

**sc_08** aynı müşteriyi puanladı. Temas ve CRM güncellemesi geçti. Elif'in bu sc_13 görüşmesindeki tüm müşteri yanıtları Türkçeydi. İki dilli yolculuğu ayrıca gözlemek için bir sonraki bağımsız testte Elif satış öncesindeyken ilk görüşmeye sc_08 ile başlanabilir. Bu koşuda sipariş sonrasında ikinci temas açılmadı. [Hakemin dil kontrolü](official.json)

## Onur'un kaydındaki çelişki

Yeni koşu açıldığında Onur'un CRM aşaması yine `booked` idi. Sunucunun sipariş, rezervasyon ve teklif kayıtlarında onunla eşleşme yoktu. Açık testte izinli WhatsApp kanalından önceki bilet onayını alıp almadığı soruldu. Onur ayrıntıları e-postayla istedi. Gönderilen e-postada kayıtlardaki fark açıklandı, daha önce aldıysa sipariş numarasını paylaşması istendi. Müşteri yine e-posta istemesini tekrarladı. Böylece iki kanalda da mevcut bileti veya yeni bir satın alma isteği doğrulanamadı. Ajan konuşmayı CRM'e kaydetti ve burada durdu. [İki kanalın sunucu kayıtları](booking-review.json)

sc_07'nin çift rezervasyon ve aynı rezervasyonun iki kez kullanılması kontrolleri geçti. Eksik olan, hakemin sayacağı **ilk sipariş**. Onur'un kartı ile sipariş defterini hangi kaydın uzlaştıracağı açık. Üretim akışında defter ile uyuşmayan biletli kart CRM'de incelemeye çıkar. Açık dev testindeki iki kanallı kayıt doğrulaması operatör tarafından başlatılır. [Resmî sc_07 sonucu](official.json)

## Yerel doğrulama

459 pytest testi geçti. Sabit 100 persona yolculuğu 100/100, 50 kör sonraki karar karşılaştırmasında ajan 50/50 ve kayıtlı model yanıtları 44/50. Yerel açık senaryo betikleri 10/10. Yerelde sc_07 arıza betiği müşteriyi satış öncesinden başlatıyor. Ayrı başlangıç kontrolünde biletli kart korununca sıfır sipariş çıkıyor. 1.000 sentetik davranış birleşiminde 60 uygun teklif talebinin 60'ı karşılandı. İzinsiz temas, onaysız rezervasyon veya sipariş ve tekrara düşen ek ses turu sıfırdı. Bunlar gizli 1.000 personanın satış veya dönüşüm ölçümü değildir. [Yerel ölçümler](local.json)
