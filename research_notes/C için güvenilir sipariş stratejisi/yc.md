# YC ve Segment deneyiminden Track C için dersler

## Müşteri açısından hangi sonuç değerli?

### Takeaway

Paul Graham, ilk kullanıcıların bir ürünü kullanırken yaşadığı bütün deneyime özen göstermeyi öneriyor. Track C’ye uyarlamamız, “Biletim ayrıldı mı?” sorusunun işlem yarıda kesildiğinde bile doğru cevaplanabilmesi. [Paul Graham, Do Things that Don’t Scale, Experience bölümü](https://paulgraham.com/ds.html)

### Cited Findings

- Graham, ilk ürün eksikken bile kurucuların ilk kullanıcıların deneyimini birebir izleyebildiğini ve bu gözlemin ürünü geliştirebildiğini anlatıyor. Hatanın bedelinin yüksek olduğu alanları hızlı çıkma tavsiyesinin istisnaları arasında sayıyor. [Paul Graham, Do Things that Don’t Scale](https://paulgraham.com/ds.html)

### Inferences

- Tek bir sentetik müşterinin onayından makbuzuna kadar yaşadıklarını jüriye gösterelim. Bağlantı kesildiğinde CRM’de operatörün görebileceği “Sipariş sonucu araştırılıyor” kaydı kalsın. Eşleşen sunucu makbuzu geldiğinde aynı sipariş numarasıyla sonuç gösterilsin. Müşterinin aynı işi baştan yapması gerekmesin. Bu, Graham’ın ürün yaklaşımından çıkardığımız demo önerisi. [Paul Graham](https://paulgraham.com/ds.html)

### Gaps

- Graham’ın yazısının konusu erken aşamada kullanıcı deneyimi. Tekrar deneme algoritması, yarışma puanı ve hata oranıyla ilgili bir ölçüm sunmuyor. [Paul Graham](https://paulgraham.com/ds.html)

## İşlem gerçekleştiği halde yanıt kaybolursa neyi örnek alabiliriz?

### Takeaway

Segment’in mühendislik yazısında istemcinin sunucunun işlediği olayın yanıtını kaçırması, aynı olayı tekrar göndermesine yol açıyor. Ekip çökme sonrasında yayımlanmış çıktıyı okuyup kendi kaydını onunla eşleştiriyor. [Twilio Segment, Delivering billions of messages exactly once](https://www.twilio.com/en-us/blog/insights/exactly-once-delivery)

### Cited Findings

- Segment, YC’nin 2011 yaz grubundan. Mühendislik örneğinin kaynağı Segment ekibinin yayımladığı vaka. [YC şirket kaydı](https://www.ycombinator.com/companies/segment) · [Segment mühendislik yazısı](https://www.twilio.com/en-us/blog/insights/exactly-once-delivery)
- Yazıda istemci olayına kimlik veriliyor. İşleyici çökerse tekrar başladığında önce çıktıda o olayın yayımlanıp yayımlanmadığına bakıyor ve yerel kayıtla arasındaki farkı düzeltiyor. [Segment, Reading the output topic](https://www.twilio.com/en-us/blog/insights/exactly-once-delivery)

### Inferences

- Bizde yayımlanmış çıktının karşılığı, sandbox’taki doğrulanabilir sipariş. Sipariş oluşturma yanıtı kaybolduğunda aynı çalıştırmada müşteri, teklif ve rezervasyonla eşleşen makbuzu aramak ilk adım olmalı. Makbuz bulunursa yerel kaydı onunla tamamlayabiliriz. Tek başına zaman aşımı veya henüz boş gelen liste, sonucun ne olduğunu kanıtlamaz. Bunlar vaka çalışmasının rezervasyona uyarlanmasıdır. [Segment mühendislik yazısı](https://www.twilio.com/en-us/blog/insights/exactly-once-delivery)

### Gaps

- Segment’in örneği analitik olay işleme üzerine. Kendi saklama penceresi, üretim hacmi ve mimari seçimleri hackathon sandbox’ı için sözleşme veya hedef oluşturmuyor. [Segment mühendislik yazısı](https://www.twilio.com/en-us/blog/insights/exactly-once-delivery)
