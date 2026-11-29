# Track A · Satış kararlarının yerel doğrulaması

| Sentetik vaka | Doğrulanan davranış |
| --- | --- |
| Sesli görüşmede şirkete özel fatura, e-postada satın alma emri | Her talep tek tarihli insan devri oluşturdu. Tekrar çalıştırmada ikinci görev, rezervasyon veya sipariş oluşmadı. |
| E-posta teklifine “Önce ortağımla görüşmem lazım” | CRM sonraki adımı müşterinin kararını beklemeye aldı. Ajan yeniden onay sormadı. Aynı ileti dizisinde sonradan gelen açık onay tek siparişe ilerledi. |
| WhatsApp’ta ekiple görüşmek için süre | Yazılı konuşma açık kaldı. Tekrar çalıştırmada ikinci mesaj çıkmadı. |
| Sesli görüşmede eşleştirme sorusu ve ardından “Bir düşüneyim” | Ajan Founder oturumlarını ve eşleştirme başvurusunun koşullarını söyledi. Görüşme kapandı. Teklif veya takip mesajı oluşmadı. |
| TR/EN kapsam ve katalog kontrolü | Doğrulanmış fayda yalnızca uygun bilet ve aynı katalog sürümünde eklendi. Önceden başlamış görüşmelerin metni ve Student/Community kapsamı korundu. |

Altı karar kontrolü ile önceki görüşmeden devam etme, kanallar arası bağlam ve eşzamanlı CRM düzenlemesi için üç regresyon kontrolü geçti. Bu dokuz kontrol yerel mock ve kural tabanlı algılama ile yürütüldü. Organizatör puanı ve satış dönüşümü ölçülmedi.

## Geç gelen seyahat itirazından satışa geçiş

29 Kasım'da GitHub’daki `769d38c` sürümünü aynı Türkçe ve İngilizce müşteri yanıtlarıyla karşılaştırdık. Müşteri ilk teklif sorusuna otelin bilete dahil olup olmadığını sorarak karşılık verdi. Ajan kapsamı açıkladı, “Etkinlik yine de ilginizi çekiyor mu?” diye sordu ve üçüncü sesli tur dolduğu için olumlu cevabın ardından görüşmeyi bitirdi.

Yeni davranışta ajan böyle bir olumlu cevaptan sonra bir kez “Founder Pass için güncel toplam fiyatı kontrol edip size teklif göndereyim mi?” diye soruyor. Müşteri teklifi isteyince izinli e-postaya sunucudaki 231,20 USD fiyat ve sipariş onayı sorusu gidiyor. Müşterinin bu mesaja açık cevabı ve yerel dev sunucusunun onay kaydıyla tek sipariş kapanıyor.

| Önceden belirlenen müşteri kararı | Vaka | Önce | Sonra |
| --- | ---: | --- | --- |
| Seyahati ayrıca karşılayacak, teklifi istiyor ve fiyatı görünce açıkça onaylıyor | 4 | 0 sipariş | 4 doğrulanmış tekil sipariş |
| Etkinlikle ilgileniyor ama teklif istemiyor | 2 | Teklif sorusuna ulaşamadı | Teklif sorusunu reddetti, fiyatlı mesaj ve sipariş yok |
| Teklifi istiyor ama fiyatı görünce düşünme süresi istiyor | 2 | Fiyatlı mesaja ulaşamadı | Teklif iletildi, yeniden dürtme ve sipariş yok |
| Yalnızca bilgi istiyor, oteli şart koşuyor veya kararı erteliyor | 6 | İleri satış adımı yok | İleri satış adımı yok |

Önce 14 kontrolden 6’sı, sonra 14’ü de geçti. Bu dört sipariş, bu koşullarda kapanış yolunun çalıştığını gösteriyor. Müşteri yanıtları sabitti. Gizli havuzun satın alma eğilimi ve canlı dönüşüm oranı bu deneyle ölçülemez. [Yeniden oynatılabilir testler](../../../tests/test_track_a_decisions.py)
