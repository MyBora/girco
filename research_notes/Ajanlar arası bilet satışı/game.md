# Sabit fiyatlı bilette oyun teorisi

## Hangi fiyat ve konuşma stratejileri uygulanabilir?

### Takeaway

Kurallı bir ajan için karar alanı bilet uyumu, sorulacak soru, tercih edilen kanal ve müşterinin onayıdır. Fiyatı organizatör hesaplar. [Sandbox sözleşmesi](https://hackathon.girisimciler.co/docs)

### Cited Findings

- Riley ve Zeckhauser’in ardışık satış modelinde risk-nötr alıcılarla tek tek karşılaşan ve taahhüt verebilen satıcı her alıcıya bir kesin fiyat sunarak beklenen kazancını eniyiler. Sonuç modelin varsayımlarına bağlıdır. Teorem tüm müşterilere tek bir sayısal fiyat vermeyi gerektirmez. [Riley ve Zeckhauser, QJE, 1983](https://scholar.harvard.edu/files/rzeckhauser/files/optimal_selling_strategies.pdf)
- He ve arkadaşları stratejik eylem seçimini cümle üretiminden ayırdı. CraigslistBargain insan değerlendirmesinde denetimli eylem modelinin anlaşma oranı %84, faydayı eniyileyen pekiştirmeli eylem modelininki %22. İkinci ajan simüle rakip ile eğitiminde kazandıran ısrarı insanlarla da sürdürdü. Bu yüzdeler belirli sistemlerin kendi deneylerindeki sonuçlar. [He ve arkadaşları, EMNLP, 2018, Tablo 7 ve §4.4](https://www-nlp.stanford.edu/pubs/he2018decouple.pdf)

### Inferences

- M1’de biletin doğruluğunu ve kampanya uygunluğunu doğrula, seçilen `quote_id` ile tutarı eşleştir. Fiyat itirazı gelirse doğrulanmış alternatif veya tek uygun kampanyayı değerlendir. Müşterinin karşı teklif ettiği tutarı ayrı bir indirim gibi sisteme yazmak sözleşmeyi bozar. [Sandbox sözleşmesi](https://hackathon.girisimciler.co/docs)
- Eylem ve metni ayırma fikrini aktarabiliriz. Fiyat tavizi, kâr marjı veya karşı tarafı sürekli aynı teklifle zorlama varsayımlarının sandbox puanlamasında ödüllendirildiğine dair kanıt yok. [He ve arkadaşları](https://www-nlp.stanford.edu/pubs/he2018decouple.pdf) · [Yarışmanın ölçütleri](https://hackathon.girisimciler.co/challenge)

### Gaps

- Organizatör personasına karşı hangi tonun veya soru dizisinin daha iyi skor ürettiği ancak birden çok izinli run ve persona ile ölçülebilir. Çalışmalarda bu organizatörün personası kullanılmadı.

## Hangi belirsizlik için soru sormak gerekir?

### Takeaway

Bir yanıt politikayı değiştirecekse netleştirme sorusu değer taşır. Bilinen alanları tekrar sormanın fırsat maliyeti vardır. Kuralın tasarım dayanağı karar teorisidir, doğrudan bilet dönüşümü ölçümü yapılmamıştır. [Kaelbling, Littman ve Cassandra, 1998](https://people.smp.uq.edu.au/YoniNazarathy/Control4406_2014/resources/KaelblingLittmanCassandra1998.pdf)

### Cited Findings

- Kısmi gözlemlenebilir karar modelinde bilgi edinme eylemleri hem belirsizliği hem kalan zaman ve kaynakları etkiler. En iyi politikanın hesaplanabilmesi için ödül ve geçiş/gözlem modeli gerekir. [Kaelbling, Littman ve Cassandra, §1 ve §5](https://people.smp.uq.edu.au/YoniNazarathy/Control4406_2014/resources/KaelblingLittmanCassandra1998.pdf)
- Horvitz’in LookOut prototipinde eyleme geçmek, soru sormak veya beklemek seçenekleri karşılaştırılır. Tasarım yanlış tahminin maliyetini, soru maliyetini ve kullanıcının süreci sonlandırmasını hesaba katar. [Horvitz, CHI, 1999](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/11/chi99horvitz-1.pdf)

### Inferences

- Önerilen M1 kuralı, müşteri mevcut bilgiyi doğruladığında hangi önermeyi doğruladığını kaydetmek. “Evet, kurucuyum” keşfi tamamlar. Sipariş ancak geçerli teklif ve kapalı sipariş sorusuna uygun müşteri cevabıyla ilerler. İlgisiz, koşullu veya belirsiz yanıta tek netleştirme, ardından takip veya durma. Rol ve bütçe zaten kayıtlıysa yeni kanalda aynı soruyu sormamak hem tur bütçesini hem bağlamı korur. [Yarışmanın ölçütleri](https://hackathon.girisimciler.co/challenge) · [Horvitz](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/11/chi99horvitz-1.pdf)

### Gaps

- Olasılıkları ve keşif maliyetini kalibre edebilecek gerçek persona cevap dağılımı bilinmiyor. Tam bir POMDP çözücüsü, minimax veya öğrenen bir bandit için kanıtlanmış model parametreleri yok.

## Yirmi bir sanal günlük pencerede hangi deneyi yapalım?

### Takeaway

Ekibin aktardığı süreyi operasyon planına al. Süre bitimine yakın işlem güvenliğini sunucunun run saati ve teklife ait `expires_at` ile doğrula. [Run ve teklif sözleşmesi](https://hackathon.girisimciler.co/docs)

### Cited Findings

- Gallego ve van Ryzin, sonlu ufukta stoktan stokastik talebe satış modelinde geliri eniyileyen politikayı analiz etti. Yüksek satış hacmi limitinde basit sabit fiyat politikalarının asimptotik sonucu, kendi talep ve fiyat kontrolü varsayımlarına bağlı. [Gallego ve van Ryzin, Management Science, 1994](https://business.columbia.edu/faculty/research/optimal-dynamic-pricing-inventories-stochastic-demand-over-finite-horizons)
- Sandbox önceki başarılı yazmayı aynı kimlik anahtarıyla geri döndürebilir. Teklif bayatlayabilir, hold süresi dolabilir. Kayıp confirm yanıtı açık hata enjeksiyonlarından biridir. [Sandbox sözleşmesi](https://hackathon.girisimciler.co/docs)

### Inferences

- Yerel karşılaştırma aynı müşteri yanıtlarını iki politikaya oynatabilir. A sürümü bilinen bilgileri yeniden soruyor, B sürümü tek belirsizliği çözüp öneriye geçiyor. Ölçüm çıktıları doğru bilet ve tutar, gereksiz soru sayısı, geçerli onaya kadar tur sayısı, izinsiz temas, çift sipariş ve onaysız sipariş. Hata yolları için iki politika da opt-out, süresi geçmiş teklif ve kayıp confirm cevabı almalı. [He ve arkadaşları](https://www-nlp.stanford.edu/pubs/he2018decouple.pdf) · [Yarışmanın testleri](https://hackathon.girisimciler.co/testler)
- Saatte tek teklif hakkı veya tek yetkinin otomatik yenilenmesi, pencere uzunluğundan türetilemez. İlk dev run ölçümü gerçekleştiğinde gerçek ve sanal zaman damgalarını birlikte kaydet. Sıfır ihlal, daha az tur ve doğrulanmış sonuç hipotezini yeniden denemelerle ölç. [Sandbox sözleşmesi](https://hackathon.girisimciler.co/docs)

### Gaps

- Yirmi bir saatlik pencerenin açılış saati ve hız oranı için burada bağımsız doğrulama yok. Gizli senaryo dağılımı, müşteri davranış modeli ve kampanya değişim sıklığı bilinmiyor. Bu yüzden beklenen dönüşüm artışına yüzde vermiyoruz.
