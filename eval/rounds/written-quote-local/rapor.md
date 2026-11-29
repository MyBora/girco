# Yazılı tekliften sonra gelen müşteri soruları

29 Kasım 2026. Yerel başlangıç sürümü `37a4e53`. Önceki 50 vakada seyahat masrafı ve yatırımcı görüşmesi soruları sesli aşamadaydı. Bu turda müşteri, fiyatlı teklifi aldıktan sonra e-posta veya WhatsApp üzerinden soru sordu. [Önceki vakalar](../blind-50-local/cases.json)

| Aynı testlerle karşılaştırılan davranış | Önce | Sonra |
| --- | ---: | ---: |
| Sorulan bilgiyi doğru dilde ve satış sorusu eklemeden iletme | 0/4 | 4/4 |
| Bilgi yanıtından sonra satın almak isteyen müşteriye güncel tutarı ve adedi gösterip doğrudan onayla tek sipariş açma | 0/1 | 1/1 |
| E-posta izni kaldırıldığında gönderimi engelleme | 1/1 | 1/1 |
| **Toplam** | **1/6** | **6/6** |

Önceki sürüm “Uçak ve otel bilete dahil mi?” sorusuna iki Founder Pass için 462,40 USD tutarını tekrarlayıp sipariş onayı istedi. Yeni sürüm uçak, otel ve vize masraflarının kapsam dışında olduğunu açıklıyor. Yatırımcı görüşmesi sorusuna Founder Pass için başvuru gerektiğini, görüşmenin kontenjana ve organizatörün onayına bağlı olduğunu söylüyor. Müşterinin bilgi mesajına verdiği kısa “evet” dört vakada da sıfır onay kaydı, sıfır rezervasyon ve sıfır sipariş üretti.

### Teklif hâlâ satın alınabiliyor mu?

- Müşteri iki bilgi yanıtından sonra doğrudan ilk fiyatlı teklife yanıt verip onayladığında aynı tekliften iki biletlik tek sipariş oluştu. Araya kaynağını doğrulayamadığımız başka bir gönderim girdiğinde eski teklife gelen “evet” işlem başlatmadı.
- Müşteri e-postadaki sorusunun yanıtını WhatsApp'tan istediğinde ajan kanal iznini kontrol etti. İzin açıkken bilgiyi bir kez WhatsApp'tan gönderdi. Kapalıyken mock sunucuda engellenmiş temas denemesi de kaydedilmedi.
- Sunucu bilgi mesajını kabul ettikten hemen sonra yerel işlem kesildi. Müşteriden yeni yanıt gelmediyse aynı anahtarla yeniden deneme yapıldı. Bu sırada müşteri yanıt verdiyse ajan gönderimi mesaj kaydından doğruladı. İki durumda da tek bilgi mesajı kaldı. Bir gönderimin makbuzu doğrulanamıyorsa CRM üzerinden ekip incelemesi gerekir.

Bu altı ek kontrolle birlikte yeni dosyada **12/12** test geçti. Genel yerel test paketinde **172** test geçti. İsteğe bağlı 100 persona testini çalıştırmadık. Önceden kaydedilmiş 50 vakayı aynı çevrimdışı modda tekrar çalıştırdığımızda ajan **50/50** aldı. Bu turda yeni kör model çağrısı yapılmadı. [Yazılı yolculuk testleri](../../../tests/test_written_objections.py) · [Önceki kör karşılaştırma](../blind-50-local/rapor.md)

### Ölçümün kapsamı

İtiraz yönetimi, izinli kanal ve bağlama bağlı onay, Product Functionality ve AI Implementation kriterleriyle ilişkili. Özellikle `sc_03` yatırımcı görüşmesi ve `sc_14` seyahat masrafları davranışlarını hedefledik. Yeni örnekler aynı sentetik Founder lead'ini kullanıyor. Gerçek dönüşüm, canlı model kalitesi ve jüri puanı bu deneyde ölçülmedi. [Depodaki puanlama ve senaryo tanımları](../../../docs/06-sandbox-bulgulari.md)

Ölçüm şu iki komutla yerelde tekrarlanabilir.

```shell
python -m pytest -q tests/test_written_objections.py
python -m eval.ask_act_stop --round-dir eval/rounds/blind-50-local --local-only
```
