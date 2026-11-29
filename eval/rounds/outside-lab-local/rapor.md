# Lab dışındaki satış yolculukları

29 Kasım 2026. Aynı 90 yeni kontrolü önce takımın GitHub sürümü `1078d36` üzerinde, sonra `ff98583` üzerinde çalıştırdık. Önce 38, sonra 90 kontrol geçti. Bunlar özellikle zorlanan davranışları araştırmak için seçilmiş vakalardır. Genel müşteri havuzundaki hata sıklığı bu oranlardan hesaplanamaz. Son doğrulamada test süreçlerinin dış ağ erişimi kapatıldı ve dış bağlantı denemesi sıfırdı. [Ölçümler](sonuclar.json)

## Hangi davranışlar değişti?

| Müşteri veya olay | Önceki davranış | Doğrulanan davranış |
|---|---|---|
| Arama izni kapalı, e-posta ya da WhatsApp izni açık | Müşteri baştan atlanıyordu. Eski persona testleri bu sonucu başarılı sayıyordu. | Temas geçmişi ve kayıtlı ret yoksa izinli yazılı kanalda bir tanıtım yapılır. Yanıt gelmezse tanıtım tekrarlanmaz. Geçmişteki açık kanal iptalinden sonra başka kanala geçerek yeni temas başlatılmaz. |
| Müşteri özellikle WhatsApp'tan fiyat istiyor veya fiyatı başka dilde soruyor | Ajan bazı açık taleplerde e-postaya geçmeyi öneriyor veya görüşmeyi kapatıyordu. | Geçerli teklif, istenen kanalda ve talep edilen dilde verilir. Fiyat isteği tek başına rezervasyon oluşturmaz. |
| Müşteri e-postanın adını geçiriyor | Hatalı bir model sınıflandırması kanalı değiştirebiliyordu. | E-posta isteğinin müşteri sözünde ve önceki soruda karşılığı aranır. “Biletler e-postayla mı geliyor?” kanal değişikliği başlatmaz. “Teklifi e-postadan incelemek isterim” teklifi getirir. |
| “En fazla dört bilet” veya “yaklaşık üç bilet” | Üst sınır veya tahmin kesin adet olarak alınabiliyordu. | Belirsiz adet için netleştirme gerekir. Sayı kesinleşmeden o miktarda teklif hazırlanmaz. |
| “Bütçem 180 USD. Otel dahil mi?” | Soru işareti veya otel sözcüğü tüm mesajdaki bütçeyi geçersiz kılıyordu. | Açık toplam sınır korunur. Ayrı bir soru 231,20 USD'lik teklifin gönderilmesini mümkün kılmaz. Kişi başı tutar ve koşullu bütçe ayrı tutulur. |
| “Beni e-posta listenizden çıkarın” anlamındaki farklı ifadeler veya “Can I stop by the venue?” | Bazı açık iptaller kaçıyor, mekâna uğramakla ilgili soru tüm kanalları kapatabiliyordu. | Yeni TR/EN örneklerinde ilgili kanal kapanır. Mekân sorusundan ret çıkarılmaz. Eski kayıtlar yeniden açılırken daha önce kaçmış yazılı iptaller de taranır. |
| Kuyruğa alınan fiyat mesajının teslimi başarısız | Ajan, müşterinin görmediği teklife yanıt bekliyordu. | Aynı mesaja ait son teslim kanıtı ve müşteri yanıtı kontrol edilir. Doğrulanmış teslim hatasında tek CRM görevi açılır. Kanallar arasında istemsiz tekrar önlenir. |
| Bir mesajın konuşma kimlikleri çelişiyor veya içerik bozuk | Tek kayıt ortak olay sayfasını ya da ilgili işlemi kesebiliyordu. | Etkilenen müşteri incelemeye ayrılır. Aynı sayfadaki başka bir müşterinin izin iptali işlenir. Bozuk kayıttan eski bir satın alma onayı yeniden geçerli olmaz. |

## Tekliften siparişe bağımsız kontrol

224 yazılı yolculukta iki dil, iki bilet türü, e-posta ve WhatsApp, iki bütçe, yedi satın alma davranışı ve çalışanın yeniden başlatılması çaprazlandı. Sentetik müşteri ancak doğru kanalda, doğru sunucu teklifi ve tutarıyla karşılaşırsa sipariş sorusuna cevap verir. Onayından sonra duraklayan veya iznini geri çeken müşteri ile yanlış konuşmaya gelen cevap ayrıca sınandı. Mock sunucu açık yanıtı ayrı bir onay olayıyla kaydetti. Dev onay yardımcısı kullanılmadı. [Çalıştırılabilir deney](../../written_journeys.py)

| Ölçü | Önce | Sonra |
|---|---:|---:|
| Doğru kanaldaki fiyatlı yanıt, 112 beklenen | 0 | 112 |
| Bütçe ve açık onayla beklenen 32 sipariş | 0 | 32 |
| Beklenmeyen sipariş | 0 | 0 |
| Tüm beklentileri karşılayan yolculuk | 0/224 | 224/224 |

Bu deney özellikle ses izni olmayan müşterileri seçti. Eski sürüm bu gruba hiç ulaşmadığı için başlangıç değeri sıfırdır. 32 satış senaryo tasarımındaki beklentidir. Paydadan yarışma dönüşüm oranı çıkarılamaz.

## Önceki ölçümler korundu mu?

- Toplam 549 pytest testi geçti. Buna 90 yeni kontrol ve 100 sabit persona dahil. Persona girdilerinin özeti değişmedi. Ses izni kapalı iki persona için başarı ölçütü, izinli tek yazılı temas ve sıfır arama olarak düzeltildi.
- 1.000 davranış birleşiminde 60 uygun fiyat talebinin tamamı karşılandı. 200 yalnızca yazılı izinli vakada birer tanıtım teslim edildi. İzinsiz yazma, onaysız rezervasyon/sipariş, iptalden sonra temas ve yankı döngüsünde fazladan ses turu sıfır.
- Bir ara sürüm e-posta talebini çok dar yorumladığı için sabit 50 kararda 47'ye düştü. Açık e-posta talebiyle bir e-posta sorusunu ayırdıktan sonra 50/50 geri geldi. Önceden kaydedilmiş bağımsız model kararları aynı girdilerde 44/50.
- Yerel açık senaryolar 10/10. Teklifin kanal değiştirmesinden sonra mock müşterinin zaten gönderdiği yanıtı değerlendirme koşucusu da üretimdeki zamanlayıcıyla işliyor. Yerel sc_07 hâlâ ayrı bir satış öncesi başlangıca dayanıyor. Bu turda canlı Lab ve ücretli model çağrısı yapılmadı. Önceki resmî ölçüm 9/10. [Resmî kaydı](../bilingual-open-dev-20261129/official.json)

Yerel metin algısı ve ayrıca bilerek hatalı sınıflandırmalar kullanıldı. Bu sonuçlar Luna'nın her serbest metni doğru sınıflandırdığını ölçmez. Teslimi kesin olarak başarısız olan ve ikinci kanal için açık müşteri isteği bulunmayan bir mesaj ekibe aktarılır. Bu durumda otomatik kurtarılmış bir satış sayılmaz.

## Tekrar çalıştırma

```powershell
uv run --frozen python -m pytest -q -o addopts=
uv run --frozen python -m eval.written_journeys --output written-results.json
uv run --frozen python -m eval.conversation_stress
uv run --frozen python -m eval.persona_suite --split all --output persona-results.json
uv run --frozen python -m eval.ask_act_stop --local-only --round-dir eval/rounds/blind-50-local
uv run --frozen python -m eval.open_lab_replay --local-only --output lab-results.json
```
