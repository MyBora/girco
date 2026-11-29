# Satın almadan önce bilgi isteyen müşteriler

29 Kasım 2026. Eski sürüm `003e5bd` ve yeni sürüm aynı 27 sentetik müşteriyle sınandı. Her müşteri ayrı CRM kimliğiyle izinli bir yazılı davet aldı. Sonraki davranışı sorusuna aldığı cevaba bağlıydı. Önceki sürümde beklenen sonucu yalnızca doğrudan iptal isteyen ve tüm teması durduran iki müşteri aldı. Yeni sürümde 27 müşterinin tamamı beklenen sonuca ulaştı. [Test girdileri](../../../tests/test_event_information_personas.py) · [Ölçüm dökümü](sonuclar.json)

| Müşteri kararı | Vaka | Beklenen ve gözlenen sonuç |
|---|---:|---|
| Bilgi yeterliyse fiyat iste ve güncel teklifi onayla | 11 | Doğru kanalda teklif, her müşteri için ayrı bir açık onay ve sunucu kaydından sonra tek sipariş |
| Bilgiyi al, kararı ertele | 9 | Soru cevaplandı. Teklif, rezervasyon ve sipariş açılmadı. |
| Mekân hizmetini, farklı bir iade durumunu veya iptal işlemini ekibe ilet | 6 | Müşteri başına tek inceleme görevi. Otomatik sipariş açılmadı. |
| İletişimi sonlandır | 1 | İptalden sonra mesaj ve sipariş yok. |

Grup 11 Founder, 12 Community, 2 Student ve 2 Investor profili içeriyor. Öğrenci ve yatırımcıların bilgi sorması uygunluk başvurusu açmadı. İlk 14 profilden sonra ikinci bir grubun yedi farklı ifadesi ilk düzeltmede başarısız oldu. Örneğin “Can I get my money back if I can't attend?” bir işlem talebi olarak ele alınmamalıydı. Bu ifadeler düzeltmede kullanıldı. Son altı profilin ifadeleri ayrıca sınandı ve ilk denemede altısı da geçti. Bu küçük grup ekip içinde yazıldı.

## Konuşmada ne değişti?

- Müşteri hangi tarihte ve nerede olduğunu birlikte sorabiliyor. Ajan tarih ve konumu organizatörün etkinlik kaydından okuyor. Açıklanmamış bir mekân için adres üretmiyor. Deneyde takvim ve mekân değiştirildiğinde yanıt da değişti.
- “Biletimi iptal edersem ne kadarı iade edilir?” diyen müşteriye organizatörün demo bilet kuralı açıklanıyor. İptal işlemi isteyen müşteri için CRM görevi açılıyor. Ajan bu kuralı otele, uçuşa veya organizatörün etkinliği iptal etmesine uygulamıyor.
- Fiyat sorusuna dönmeden önce açılan tarih veya mekân konuşmasında, bilgiye verilen “evet” bilet ayırmıyor. Müşteri sonra özellikle fiyat isteyebilir veya gördüğü fiyatlı mesaja dönüp siparişini onaylayabilir. Sesli görüşmede aynı bilgiyi tekrar tekrar soran müşteri için otomatik yanıtlar sınırlı.
- Kaynak sürümü eskirse, başlangıç ve bitiş tarihleri çelişirse ya da iade metni değişip doğrulanmış iki dilli şablondan ayrılırsa ekip için tek görev açılıyor. Yeni iade koşulunu müşteriye anlatmak için şablonun gözden geçirilmesi gerekiyor.

## Deneyin kapsamı

27 persona, üretimdeki zamanlayıcı ve yerel HTTP taşıyıcısıyla `hidden` modunda çalıştı. Kapanışlarda dev onay yardımcısı kullanılmadı. Test müşterisi geçerli fiyatı gördükten sonra açık onay verdi. Sahte sunucunun bu onayı kaydetmesinden önce rezervasyon açılmadığı da kontrol edildi. Ek kontrollerde sesli sorular, teklif sonrası WhatsApp, başka dilde yanıt, eski bilgi kaynağı ve gönderimden hemen önce değişen müşteri kararı sınandı.

Bu turdaki 48 kontrolün eski sürümde 4'ü, yeni sürümde 48'i geçti. Persona testleri dahil tam pytest koşusunda 682 test geçti. Sabit 100 personanın tamamı geçti. 224 yazılı yolculukta beklenen 32 siparişin tamamı oluştu ve fazladan sipariş çıkmadı. 1.000 yerel davranış birleşiminde izinsiz temas veya onaysız rezervasyon görülmedi. Yerel açık Lab 10/10. Son resmî sonuç 9/10. Bu turda canlı Lab ve ücretli model çağrısı yapılmadı. [Önceki resmî kayıt](../bilingual-open-dev-20261129/official.json)

Yeni müşterilerin kararları senaryoda önceden tanımlıdır. 11 kapanış, doğru bilgi isteyen ve satın almaya hazır olan bu 11 müşterinin yolculuk sonucudur. Gizli havuzun dönüşüm oranı ayrıca ölçülmelidir.

```powershell
uv run --frozen python -m pytest tests/test_event_information_personas.py -q
uv run --frozen python -m pytest -q -o addopts=
```

Eski ölçümü tekrarlamak için `003e5bd` ayrı bir dizine çıkarılır ve yalnızca yeni test dosyası o dizinin `tests/` klasörüne kopyalanır.
