# Track B · Kanal değişiminde sipariş onayı

29 Kasım 2026 tarihinde yerel simülatörde altı yeni senaryo ve üç mevcut regresyon testi geçti.

| Müşterinin yaptığı | Gözlenen sonuç |
| --- | --- |
| E-postada iki biletlik teklif açıkken yeni WhatsApp konuşmasına “Evet” yazdı. Ardından gösterilen güncel teklife “Tamam, alıyorum” dedi. | İlk yanıt tek bir netleştirme üretti. İkinci yanıtla iki bilet için bir rezervasyon ve bir sipariş oluştu. Tekrar çalıştırma sayıları değiştirmedi. |
| WhatsApp’ta “Programı göndereyim mi?” sorusuna “Evet” dedi. | Aynı konuşmaya program gönderildi. Rezervasyon ve sipariş sayısı sıfır kaldı. |
| Teklifi WhatsApp’a istedi, sonra e-postadaki aynı güncel sipariş sorusunu açıkça onayladı. | Ek mesaj göndermeden aynı teklif için tek sipariş açıldı. |
| WhatsApp’ta adedi ikiden üçe çıkardı, ardından eski e-postaya “Yes” dedi. | Eski onay rezervasyon açmadı. Güncel WhatsApp teklifine gelen yeni onay üç biletlik bir sipariş açtı. |
| WhatsApp izni geri çekildikten sonra bu kanala “Evet” yazdı. | WhatsApp mesajı, rezervasyon ve sipariş sayısı sıfır kaldı. |
| WhatsApp’ta önce e-posta istedi. Teklif e-postaya gittikten sonra eski WhatsApp konuşmasına yeni bir “Evet” yazdı. | Ajan aynı WhatsApp konuşmasında güncel teklif için bir kez onay istedi. |

Üç mevcut test, onayın kanal ve konuşmayla eşleşmesini, adet değişince yeni teklif gerekmesini ve rezervasyon beklerken gelen daha güncel müşteri mesajının eski onayı geçersiz kılmasını kontrol etti. Çalıştırma yereldi. Canlı yarışma puanı ölçülmedi.
