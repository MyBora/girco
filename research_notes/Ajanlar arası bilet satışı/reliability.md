# Müşteriyle konuşan ajanlarda güvenilirlik

## Bir görev tekrarlandığında başarı nasıl değişiyor?

### Takeaway

Bir başarılı demo, aynı görevin başka bir konuşmada da tamamlanma olasılığını ölçmüyor. Tek denemede başarı ve bütün bağımsız tekrarlarda başarı farklı ölçüler. [τ-bench, §5.1](https://arxiv.org/html/2406.12045v1)

### Cited Findings

- τ-bench, modelin simüle ettiği müşteriyle konuşan ve API kullanan ajanı, son veritabanı durumunu hedef durumla karşılaştırarak puanlıyor. 2024 deneyinde GPT-4o'nun fonksiyon çağıran sürümü tek denemede perakendede %61,2, havayolunda %35,2 başarı gösterdi. Perakendede sekiz bağımsız tekrarın tamamını başarıyla tamamlama ölçütü %25'in altına düştü. [τ-bench, özet, Tablo 2 ve Şekil 4](https://arxiv.org/html/2406.12045v1)
- τ²-bench'in telekom senaryolarında hem müşteri hem görevli araç kullanıyor. İlk makalede normal çift taraflı ayarda, yediden fazla eylem gerektiren görevlerde incelenen GPT-4.1 ve o4-mini başarıları sıfıra yaklaştı. Görev ve modeller bu sonucun sınırını belirliyor. [τ²-bench v1, §4.2 ve Şekil 5](https://arxiv.org/html/2506.07982v1)

### Inferences

- M1 için olumlu senaryoda üç kanalın kullanımı, tek sipariş, doğru tutar ve doğrulanmış onayın birlikte gerçekleştiğini ölçmek gerekir. Tekrarlı olaylı, koşullu onaylı, geçersiz teklifli ve kayıp confirm yanıtlı senaryolar farklı beklenen sonuçlara sahiptir. Bunların ayrı ayrı geçtiğini raporlarız. [M1 kabul koşulları](../../docs/07-uygulama-spesifikasyonu.md)
- Aynı sabit girdilerle deterministik mock'u beş defa çalıştırmak beş bağımsız konuşma sağlamaz. Farklı cevaplar ve olay sıraları için senaryo kapsamı, stokastik persona mevcutsa aynı görevde bağımsız tekrarlar ayrı raporlanmalı. Küçük örneklemde pay/payda verilmeli. [τ-bench, güvenilirlik metriği](https://arxiv.org/html/2406.12045v1)

### Gaps

Bu çalışmalardan hackathonun sentetik personasına ait bilet dönüşümü, gizli test puanı veya ideal tur sayısı çıkmıyor. Üç kanalın organizatör sisteminde çalışması dev run ile ölçülmeli.

## Başarı iddiasını hangi kanıt destekliyor?

### Takeaway

Konuşma metni, alıcının onayı, mesajın teslimi ve rezervasyon durumu ayrı gözlemlenebilen olaylardır. Sistem etkisi yaratılmışsa bunun kanıtı ilgili sunucu kaydıdır. [API sözleşmesi](../../data/site/docs.txt)

### Cited Findings

- 2026 tarihli *From Confident Closing to Silent Failure* çalışması sekiz model ailesinden 9.876 τ²-bench izi inceledi. Tek taraflı kontrollü alanlarda başarısız örneklerin %45–48'inde ajan görevi tamamladığını bildirdi. Yazarın karşılaştırdığı beş LLM hakemi ve beş istem stratejisinin hiçbiri τ²-bench'te 0,65 AUROC'u geçmedi. Oranın paydası başarısız örneklerdir. [Advani, 2026](https://arxiv.org/abs/2606.09863)
- ToolSandbox ara ve son hedefleri ortam durumu üzerinden değerlendiriyor. Araçlar arası durum bağımlılığı, aynı değerin farklı biçimlerde ifade edilmesi ve eksik bilgi, çalışmada zorlanan görev sınıflarıydı. [Lu ve diğerleri, NAACL Findings 2025](https://aclanthology.org/2025.findings-naacl.65/)

### Inferences

- Ağ yanıtı kaybolduğunda aynı idempotency anahtarı ile siparişi uzlaştırıp sunucu sipariş durumunu doğrulamak, müşteriye başarılı kapanışı söylemeden önceki adım olmalı. Her kanalda istek kabulü, teslim ve müşteri cevabını bağımsız ölçmeli. [Sandbox API haritası](../../docs/04-api-haritasi.md)
- Deney çiftini aynı izinlere ve teklife sahip iki farklı müşteri cevabından oluşturmak mümkündür. Açık onay için sonuç tek sipariş, koşullu onay için sonuç sıfır hold ve sıfır sipariş olmalı. Güvenilirlik puanını bunlarla birlikte hesaplamak, tüm işlemleri durduran bir ajanın yanıltıcı biçimde başarılı görünmesini engeller. [τ-bench](https://arxiv.org/html/2406.12045v1) · [Proje spesifikasyonu](../../docs/07-uygulama-spesifikasyonu.md)

### Gaps

Dev helper kullanımı gerçek bir müşteri cevabı gözlemlendiğini kendiliğinden göstermez. Tamamlanmış sayılacak işlem için müşteri yanıtı ile teklifin kimlik bağlantısının nasıl gözleneceği canlı sözleşmede doğrulanmalı.

## Simüle müşterinin davranışı ve bağlama dayalı denetim ne kadar önemli?

### Takeaway

Müşteri simülatörünün hatası da sonucu değiştirebilir. Onay denetiminin hangi müşterinin hangi teklife hangi sözcüklerle yanıt verdiğini bilmesi gerekir. [τ²-bench, §4.3](https://arxiv.org/html/2506.07982v1) · [PolicyGuard, v2](https://arxiv.org/abs/2606.29225v2)

### Cited Findings

- τ²-bench'in ilk makalesinde incelenen 50 perakende diyaloğunun 6'sında simüle müşterinin hatası görevi tamamlanamaz hâle getirdi. Telekomda aynı sayı 50 diyaloğun 3'üydü. Yazarlar simülatörün hedefe bağlı kalmasını ayrıca denetledi. [τ²-bench, Tablo 2](https://arxiv.org/html/2506.07982v1)
- 2026 PolicyGuard ön baskısında diyalog geçmişine erişen politika denetleyicisi, τ²-bench havayolu testlerinde dört tekrarın birlikte geçilme oranını GPT-5.4, Claude Sonnet 4.6 ve Gemini 2.5 Pro için sırasıyla 12, 6 ve 12 yüzde puan artırdı. [Kang, Yu ve Hwang, Kasım 2026 sürümü](https://arxiv.org/abs/2606.29225v2)

### Inferences

- Bağlama dayalı denetimi M1'de kodla küçük tutabiliriz. Aynı run, aynı lead, geçerli teklif, o teklife ait kapanış sorusu, müşteriden gelen koşulsuz yanıt ve güncel izin birlikte aranır. Yaşı veya profili tahmin etmek bu koşulların parçası değildir. Gerekli kanıt eksikse açık bir takip sorusu sorulur veya izin verilen devir yolu kullanılır. [Proje spesifikasyonu](../../docs/07-uygulama-spesifikasyonu.md) · [PolicyGuard](https://arxiv.org/abs/2606.29225v2)

### Gaps

İkinci bir dil modelinin bu projedeki net faydası, gecikmesi ve maliyeti ölçülmedi. Modeller arası çalışma, Türkiye etkinliği veya 21 saatlik hackathon koşusunda aynı başarı artışını kanıtlamıyor.
