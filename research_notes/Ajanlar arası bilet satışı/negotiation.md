# AI ajanları arasında bilet teklifleri

## AI alıcılar ve satıcılar hangi koşullarda anlaşmış?

### Takeaway

İletişim tarzı ile fiyat stratejisi iki ayrı değişken. Ajanın tonu sıcak tutulabilir. Hangi teklifin geçerli olduğunu sandbox belirler.

### Cited Findings

- Vaccaro ve arkadaşlarının turnuvasında 286 katılımcının tasarladığı ajanlar 182.812 müzakere yürüttü. Sıcak üslup daha yüksek anlaşma oranıyla ilişkiliydi. Sorular, olumlu dil ve teşekkür de anlaşmalarla ilişkiliydi. Yalnızca anlaşmayla biten görüşmeler incelendiğinde sıcak ajanların kazandığı pay daha düşüktü. Çok sayıda özelliği birlikte içeren promptlar ve aynı temel modelin kullanılması, tek bir üslup değişikliğinden nedensel etki çıkarmayı sınırlar. [Vaccaro ve ark., yöntem, sonuçlar ve sınırlılıklar](https://arxiv.org/html/2503.06416v3)
- Bergemann ve arkadaşları, beş modelin 15.000 fiyat pazarlığında, açılış fiyatı ve sonraki tavizlerin sertliği ile modelin elde ettiği ekonomik pay arasında ilişki gördü. Deneyde bağlayıcı teklif ve kabul, konuşma metninden ayrı araç işlemleri olarak kaydedildi. Ödülü kapanışa bağlayan eğitim bazı durumlarda düşük faydalı anlaşmaları artırdı. Bu oyunda iki tarafın gizli rezervasyon fiyatı var ve satıcı fiyatı değiştirebiliyor. [Bergemann ve ark., Cowles çalışma metni, s. 1–2](https://cowles.yale.edu/sites/default/files/2026-04/d2514.pdf)

### Inferences

- M1 için Elif'in itirazını kısa karşılayıp sonraki adımı tek soruyla netleştir. Takibe izin, içerik talebi ve sipariş onayı ayrı diyalog eylemleri olsun. “Evet, e-postayı gönder” yalnızca kanal talebi olarak işlenir.
- Seçilmiş teklifin özeti sipariş sorusuyla birlikte verilsin. Evet cevabı o kapanış sorusuna ve hâlâ geçerli teklifin kimliğine bağlansın. Yalnızca sipariş sayısını optimize etmek cayma, yanlış bilet veya koşullu onay vakalarındaki hataları gizler.

### Gaps

- Turnuva İstanbul etkinliği, Türkçe-İngilizce kod değiştirme veya çok kanallı takip için bir baz dönüşüm oranı sağlamıyor. M1'in konuşma biçiminin etkisi sandbox'ta ayrıca ölçülmeli.

## Sabit fiyatlı sandbox hangi algoritmalara elverişli?

### Takeaway

Serbest fiyat pazarlığında alıcının kârını artıran stratejiden, daha güvenilir bir teknik fikir alınabilir. Ticari kararı hesaplayan mekanizma, onu ifade eden dil katmanından ayrılabilir.

### Cited Findings

- Xia ve arkadaşlarının OG-Narrator yöntemi fiyat aralığını belirleyen algoritmayı LLM anlatıcıya bağladı. Makale, alıcı tarafında anlaşma oranının %26,67'den %88,88'e çıktığını raporladı. Çalışma iki tarafın karşı teklif yaptığı bir ürün pazarlığı deneyiydi. [Xia ve ark., ACL Findings 2024](https://aclanthology.org/2024.findings-acl.213/)
- Riley ve Zeckhauser'in teorik sonucunda satıcı bağlayıcı taahhüt verebildiğinde, sırayla karşılaştığı risk-nötr alıcılara tek bir fiyat sunması optimal olabiliyor. Sonucun koşulları oyunun kurallarına bağlı. [Riley ve Zeckhauser, QJE 1983](https://academic.oup.com/qje/article-abstract/98/2/267/1872115)
- Cason, Friedman ve Milam'ın 12 eşleştirilmiş laboratuvar piyasası deneyinde ikili pazarlıkta sabit fiyat kurumuna göre daha fazla karşılıklı faydalı işlem kaçtı. Deneyler insan katılımcılar, satıcı değiştirme maliyeti ve oynak fiyatlandırma maliyetleri içeriyordu. [Cason ve ark., International Journal of Industrial Organization 2003](https://www.sciencedirect.com/science/article/pii/S0167718702000565)
- Microsoft'un Magentic Marketplace deneyinde GPT-4.1, yüklenici arama koşulunda ilk gelen teklifi %60, üçüncü geleni %13,3 oranında seçti. Deney farklı satıcıların tekliflerinin birbiriyle yarıştığı bir pazar kurdu. [Microsoft Research, bölüm 5 ve şekil 9](https://www.microsoft.com/en-us/research/wp-content/uploads/2025/10/multi-agent-marketplace.pdf)

### Inferences

- M1'de sunucunun katalog ve uygunluk verilerinden bir bilet ve en avantajlı uygun tek kampanyayı seç. Teklifi sunucudan al ve göster. Hız üstünlüğü deneyini Elif'e itirazları cevaplamadan fiyat göndermeye gerekçe yapmanın dayanağı yok.
- Olası sonraki kontrollü deneyde şu değişkeni karşılaştır: aynı geçerli fiyat ve kapanış sorusunda, kişiye kendi söylediği hedefe bağlı tek etkinlik özelliğini sunmak. Aynı test kullanıcılarında, rol, hedef, itiraz ve dili yeniden soran tur sayısı ile geçerli sipariş ve ret/izinsiz temas sonuçlarını izle.

### Gaps

- Bu yayınların hiçbiri hackathon skorlayıcısını, sandbox persona modelini veya uç noktanın fiyat politikasını çalıştırmadı. Hak kısıtı açıklanana kadar fiyat stratejisi için kuramsal bir saatlik hak tahsisi kurmak yeterince temellendirilemez.
