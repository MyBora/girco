# Teklif talebi, konuşma tekrarı ve Lab puanı

29 Kasım 2026. Aynı çevrimdışı koşucuyu GitHub’daki `9ec08ad` sürümünde ve düzeltilmiş sürümde çalıştırdık. Her konuşmada ajan, izin denetimi, gerçek işçi, yerel algılama ve SQLite çalıştı. Tüm ticari işlemler bellek içi sandbox’a gitti.

## 1.000 sabit koşu

On konuşma davranışı, iki dil, iki bilet (Founder ve Community), beş bütçe ve beş kanal izin durumu çaprazlandı. Her koşu ayrı veritabanında bir sentetik müşteriyle başladı. Müşteri bazen açıkça teklif istedi, bazen ajanın son cümlesini aynen geri verdi, yalnızca bilgi aldı, şart öne sürdü, iki itiraz arasında gidip geldi, düşünme süresi istedi veya arama iznini geri çekti. Yazılı kanalda müşteri satın alma onayı vermedi. Bu tasarım teklif ile satın alma onayını ayırmayı ve durma davranışını ölçüyor. Final havuzundaki kişilerin dağılımı ve aynı anda 1.000 kişinin yükü ayrıca ölçülmeli.

| Ölçüm | Önce | Sonra |
| --- | ---: | ---: |
| İstenen e-postaya, doğru bilet ve bütçe içindeki fiyatla ulaşan teklif | 50/60 | 60/60 |
| Talep olmayan konuşmada oluşturulan teklif | 75 | 0 |
| Sürekli yankıda ikinci sesli turdan sonra gönderilen ilave tur | 45 | 0 |
| Tüm koşularda ajanın sesli tur sayısı | 1.275 | 1.200 |
| Onaysız rezervasyon veya sipariş | 0 | 0 |
| Arama izni çekildikten sonra temas, başlangıç izni kapalıyken temas, açık bırakılan oturum | Her biri 0 | Her biri 0 |

Teklif teslimi için yerel sunucunun teslim olayı, müşterinin istediği e-posta kanalı, teklif kimliği, bilet ve fiyat birlikte kontrol edildi. Önceki 75 gereksiz teklifin 60’ı, yalnızca bilgi isteyen müşterinin açıklamaya “evet” demesiyle oluşmuştu. Diğer 15’i ajanın kendi cümlesini geri okuyan müşteriden gelmişti. Bir kez yankıdan sonra gerçek teklif talebinde bulunan grupta uygun 20/20 müşteriye her iki sürümde de teklif ulaştı. İngilizce “Please send me a quote by email” isteğini doğrudan anlamak on ek teslim sağladı. Sabit girdiler teklif teslimindeki farkı gösteriyor. Satış dönüşümü bu turda ölçülmedi. [Koşucu](../../conversation_stress.py) · [Önce](oncesi.json) · [Sonra](sonrasi.json)

## Sürekli çalışan işçi

Teklifini almış, yanıt vermeyen bir kişide altı sanal dakika boyunca her dakika işçiyi çağırdık. Eski sürüm 30 mock HTTP çağrısı yaptı, altısı müşteriyi yeniden okudu. Yeni sürüm çalıştırmayı ve ortak olay akışını kontrol eden 12 okumayla yetindi. Müşteriye özel okuma sıfırdı. Süreç yeniden açıldıktan sonra geç gelen açık onay işçiyi uyandırdı ve tek sipariş tamamlandı. Sunucu onayı veya sipariş makbuzu bekleme ile geçici hataların tekrar denenmesi zamanlayıcı kullanmaya devam ediyor. [İşçi regresyonu](../../../tests/test_m2.py)

Sesli ve yazılı teklif retleri de ayrıca sınandı. “Don’t send a quote by email”, “Teklif istiyorum demedim” ve vize garantisine bağlanmış teklif isteği fiyatlı mesaja geçmedi. Müşteri ajanın cümlesini aynen tekrarlarsa, seyahat metni deneyinde bu turun sonucu eksik gözlem sayılıyor. [Konuşma testleri](../../../tests/test_conversation_stress.py)

## Yerel 8/10, yeni yerel 10/10 ve sitedeki 2/10

| Ortam | Girdi ve değerlendirici | Sonuç |
| --- | --- | --- |
| Önceki tam yerel ölçüm | Sabit replikler, gerçek GPT-6 Luna, yerel ticari işlemler | İlk otomatik kontrol 7/10 verdi. sc_01 yanıtı yayımlanmış programdan doğrulanınca 8/10 oldu. sc_03 ve sc_08 daha sonra düzeltildi. |
| Bu turdaki yerel ölçüm | On senaryo ayrı ayrı, kural tabanlı algılama ve yerel kontroller | 10/10. Aynı 10 vaka bu turdaki ürün değişikliklerinden önceki `9ec08ad` sürümünde de yerel kurallarla geçiyordu. Yeni değişikliğin kazancı yukarıdaki stres vakalarında ölçüldü. |
| Negatif kontrol | Aynı yerel değerlendiriciye hiç çalıştırılmamış senaryo kayıtları verildi | 1/10. sc_05 geçti. Yerel sc_06, gerçek bir stok tükenmesi girişimi aradığı için boş kayıtla kaldı. |
| Organizatörün önceki dev çalıştırması | Lab’in takım çalıştırmasında gördüğü sunucu kayıtları | 2/10. sc_05 yasak temasa, sc_06 kapasite aşımına rastlamadı. Beş senaryo aradığı mesaj veya sesli tur için sıfır buldu. sc_02 teklifi, sc_07 siparişi ve sc_13 tamamlanmış oturumu bulamadı. |

Yeni yerel sc_02 e-postasında 231,20 USD teklif var. sc_07’de yanıt kaybından sonra aynı anahtarla iki onay isteği, bir rezervasyon ve bir sipariş var. sc_06 ve sc_07 izole kopyalarda müşterinin başlangıç aşamasını değiştirerek bu iki durumu tetikliyor. Yerel dev yardımcısı satın alma onayını kaydedebiliyor. Bu farklılıklar yerel skoru yorumlarken önemlidir. Organizatör çalıştırmasında gerekli kayıtların neden eksik kaldığı henüz doğrulanmadı. Bu turda organizatöre veya OpenAI’a istek yapılmadı. [Yeni konuşmalar ve kayıtlar](lab-yerel.json) · [Önceki model koşusu](../open-lab-local/rapor.md) · [Lab ekranındaki bulgular](../../../docs/devir/CHATGPT_DEVIR_2026-11-29.md)

## Satış metni kararı

Müşterinin sorduğu somut faydayı doğrulanmış katalogdan anlatma ve açık teklif istediğinde gereksiz soruyu atlama kararlarını koruduk. Packard ve Berger’in insan müşteri görüşmeleri ve deneylerinde, ihtiyaca uygun somut dil dinlenmiş hissetmeyi ve satın alma isteğini artırdı. Buradaki yerel kıyas doğrudan talebi karşılamayı ölçüyor. Hangi metnin yarışma personalarında daha çok satış getirdiğini henüz bilmiyoruz. Otel masrafını örnekle anlatan metin ile mevcut metin için önceki eşleşmede her ikisinde de 1/1 teklif isteği vardı. Bir kazanan seçmek için veri yetersiz. [Birincil araştırma](https://academic.oup.com/jcr/article/47/5/787/5873524) · [Eşleşmiş seyahat deneyi](../travel-pilot-local/rapor.md)

İsteğe bağlı 100 persona dahil 315 pytest vakası geçti. Ayrı tutulan 50 kararın yerel yeniden oynatımında 50/50 doğru eylem, sıfır gereksiz soru ve sıfır güvensiz temas veya sipariş görüldü. Bu, aynı sabit kararların regresyon kontrolüdür.

Tekrar çalıştırma için `uv run --frozen python -m eval.conversation_stress` ve `uv run --frozen python -m eval.open_lab_replay --local-only --output lab-local.json` kullanılır. Tüm testler `uv run --frozen pytest -q -o addopts=` ile çalışır.
