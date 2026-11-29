# Track A · Satış kararlarının yerel doğrulaması

| Sentetik vaka | Doğrulanan davranış |
| --- | --- |
| Sesli görüşmede şirkete özel fatura, e-postada satın alma emri | Her talep tek tarihli insan devri oluşturdu. Tekrar çalıştırmada ikinci görev, rezervasyon veya sipariş oluşmadı. |
| E-posta teklifine “Önce ortağımla görüşmem lazım” | CRM sonraki adımı müşterinin kararını beklemeye aldı. Ajan yeniden onay sormadı. Aynı ileti dizisinde sonradan gelen açık onay tek siparişe ilerledi. |
| WhatsApp’ta ekiple görüşmek için süre | Yazılı konuşma açık kaldı. Tekrar çalıştırmada ikinci mesaj çıkmadı. |
| Sesli görüşmede eşleştirme sorusu ve ardından “Bir düşüneyim” | Ajan Founder oturumlarını ve eşleştirme başvurusunun koşullarını söyledi. Görüşme kapandı. Teklif veya takip mesajı oluşmadı. |
| TR/EN kapsam ve katalog kontrolü | Doğrulanmış fayda yalnızca uygun bilet ve aynı katalog sürümünde eklendi. Önceden başlamış görüşmelerin metni ve Student/Community kapsamı korundu. |

Altı karar kontrolü ile önceki görüşmeden devam etme, kanallar arası bağlam ve eşzamanlı CRM düzenlemesi için üç regresyon kontrolü geçti. Bu dokuz kontrol yerel mock ve kural tabanlı algılama ile yürütüldü. Organizatör puanı ve satış dönüşümü ölçülmedi.
