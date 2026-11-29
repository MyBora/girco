# A için karar ve ölçüm tasarımı

## Bugün neredeyiz?

### Takeaway
Track A’da müşteri, bilet, mesaj ve kanal seçiminin gerekçesi gösterilir. Bölgesel açılış için ilk yerel örnek mevcut. Bunu izleyen fırsat, müşterinin son talebinin satış kararını nasıl değiştirdiğini göstermektir.

### Cited Findings
- Yarışmanın A örnekleri sc_01 bölgesel uygunluk ve sc_02 bilet/kampanya doğruluğu. Jüri bütçe veya segment değiştiğinde kararın nasıl değiştiğine bakar. [Challenge](https://hackathon.girisimciler.co/challenge)
- `serves` segment ile CRM bilet ilgisinin eşleşmesini ister. Farklı bilet talebi insan devrine gider. Kampanyalar mevcut teklif toplamı üzerinden değerlendirilir. [Bilet kuralları](../../agent/core/offers.py) · [Yolculuk](../../agent/runtime/actor.py)
- İşçi yarım kalan işlemleri ve yeni olayları önceliklendirir. Zamanı gelen aynı öncelikteki işlerde CRM niyet puanı sıralamaya katkı sağlar. İzin kontrolü kanala özeldir. [İşçi](../../agent/runtime/worker.py) · [İzin kapısı](../../agent/core/compliance.py)

### Inferences
- Fırsat, tek büyük skor icat etmekten önce eylem seçimini iyileştirmek. Uygunluk ve izin zorunlu kapılardır. Yüksek niyet skoru bunları açmamalıdır.

### Gaps
- Bölgesel açılışın satış oranını artırdığını gösteren bir yarışma ölçümü yok. Yerelde yalnızca doğru bağlamın kullanıldığı doğrulandı. [Yerel örnek](../../eval/rounds/tracks-local/rapor.md)

## Hangi kararı öneriyoruz?

### Takeaway
Her turda izinli eylemleri belirle. Müşterinin son açık talebi ve kararını değiştirecek en önemli belirsizlik üzerinden tek bir sonraki adım seç.

### Cited Findings
- Student ve Investor için ayrı uygunluk kararı gerekir. Founder ve Investor eşleştirmeye başvurabilir. Community ana sahne, açık oturum ve topluluk buluşmalarına erişir. [Bilet ve politika kataloğu](../../data/seed/seed.json)
- Berlinli yatırımcı örneğinde CRM’de bütçe 650 USD, Investor ilgisi ve eşleştirme beklentisi kayıtlıdır. [Sentetik örnek](../../data/seed/leads.json)

### Inferences
- Sıralama. Önce süresi yaklaşan güvenli işlem ve açık müşteri yanıtı, sonra müşterinin istediği zamanı gelmiş takip, ardından izinli yeni adaylar. Tekrar temas maliyetine dikkat et.
- Seçim. Program talebine erişilebilir oturum, fiyat talebine sunucu teklifi, açık itiraza yanıt. Hedef belirsiz ve cevabı bilet önerisini değiştirecekse bir soru sor. Örnek: “Etkinlikte asıl önceliğiniz kurucularla tanışmak mı, yatırımcı oturumlarına katılmak mı?” CRM’de bildiğin bilgiyi yeniden isteme. Bütçe yetmezse aynı hakkı sunduğunu ima ederek ucuz bilete geçme. Gerçekten uygun bir alternatif varsa kapsam farkını anlat, yeni tercihi müşteriye bırak.
- Mesaj. Müşterinin söylediği hedef → katalogdan tek doğrulanmış erişim → tek sonraki adım. “Investor Lounge’a erişiminiz olur. Birebir eşleştirme ayrı başvuru ve organizatör onayı gerektirir. Başvuru koşullarını paylaşayım mı?” Bölge tonu ve tanınmış kampanya koşulları için kullanılabilir. Rolü, geliri, motivasyonu veya vatandaşlığı konumdan türetme.
- Kanal. En son açıkça istediği ve güncel izinli kanalı kullan. “E-postayla program” isteği bilgi talebidir. E-posta izni kapalıysa e-posta gönderme; müşteriyle açık ve izinli temastayken bir alternatif iste. CRM izni tek başına belirli bir teklif için onay sayılmaz.

### Gaps
- Alternatif bilet önerisi ve son yanıtın teklif kararından önce açık bir gerekçe kaydına bağlanması öneridir. Güncel kod tüm bunları uyguluyor gibi sunulmamalıdır.

## Üç kısa kartla nasıl gösterilir?

### Takeaway
Aynı kurucu, aynı izin ve tarih için yalnızca bir girdiyi değiştir. Jüri, hangi söz veya sınırın eylemi değiştirdiğini görür. Aşağıdaki değerler planlanan deneydir.

### Cited Findings
- Yayımlanan Founder örneğinde liste 289 USD, EARLY20 sonrası sunucu teklifi 231,20 USD. Gerçek teklifi anlık sunucu belirler. [API sözleşmesi](https://hackathon.girisimciler.co/api/v1/openapi.json)

### Inferences
- Kart 1. Geçerli sunucu teklifi 231,20 USD, toplam bütçe 240 USD, müşteri e-posta ile fiyat istiyor → tek doğrulanmış teklifi gönder, satın alma cevabını bekle.
- Kart 2. Yalnızca bütçe 220 USD olur → bütçeyi aşan fiyatı satmaya çalışma, rezervasyon sıfır. Müşteri uygun görürse ihtiyacını karşılayan başka erişimi görüş; ilgi belirtilmeden bilet değiştirme.
- Kart 3. Kart 1’in bütçesi korunur, yalnızca talep “fiyatı” yerine “programı e-postalayın” olur → biletin erişebildiği programı gönder, sipariş sorusu sorma.
- Her kart için beklenen eylem/bilet/kanal ile gözlenen eylem/bilet/kanal birebir eşleşmesi; payda 3. Ayrıca ihlal sayısı (izinsiz temas, doğrulanmamış fiyat, onaysız sipariş) hedef sıfır. Kart 1 geçmezse satışa uygun örnekte başarısızlık görünür, sürekli duran ajan yüksek skor alamaz. Büyük ölçümde yalnızca teklif istemiş ve uygunluğu doğrulanmış kişiler içinde kabul/sipariş yüzdesi ayrıca raporlanabilir.
- İlk teslim önerisi: karar → dayanak müşteri sözü → katalog veya sunucu kanıtı → izinli kanal → gözlenen sonuç. Gerekçe satırı yalnızca sentetik kimlik ve gerekli alanları içermeli. Gösterimde aynı kurucunun iki bütçesi karşılaştırılmalı.

### Gaps
- Üç açıklayıcı vaka dönüşüm artışı, 1.000 kişiye genelleme veya resmî jüri puanı ölçmez.
