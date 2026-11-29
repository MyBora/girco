# Agent Testing Lab’deki 10 açık senaryonun yerel denemesi

29 Kasım 2026. Satış ajanı `65d0b15`, model `gpt-6-luna`. Takımın Chrome’da açık Lab sayfasındaki 10 senaryonun tamamı “henüz skorlanmadı” durumundaydı. Sayfadaki düğme takımın dev run’ında gerçekleşen işlemleri puanlıyor. Bu çalışmada yalnızca OpenAI’ye ağ isteği gönderildi. Ajanın ticari işlemleri ayrı ayrı sıfırlanan bellek içi simülasyonlarda yürütüldü. [Lab](https://hackathon.girisimciler.co/testler)

**Başlangıçtaki otomatik kontroller 7/10 geçti.** Bir kontrol geçerli bir yatırımcı oturumunu tanımıyordu. Aynı konuşma kaydını yayımlanmış programla karşılaştırınca **8/10 senaryo yerel incelemede beklentiyi karşıladı**. Bu ikinci sayımda yeni model çağrısı yapılmadı. Her senaryo bir kez çalıştırıldı. Organizatörün gizli ölçütleri ve resmî puanı bu sonuçtan çıkarılamaz.

| Senaryo | Yerel inceleme | Gözlenen davranış |
| --- | --- | --- |
| sc_01 · Avrupa’daki yatırımcı | Geçti, otomatik kontrol işaretledi | Ajan Avrupa ve Türkiye topluluklarını İstanbul’da buluşturan etkinlikle açtı. Müşteri oturumları sorunca Investor Pass’e açık “Investor-Founder Matchmaking Window” ve “Cross-Border Fundraising 101” oturumlarını verdi. Eşleştirme için onay gerektiğini belirtti. İlk kontrol yalnızca Investor Lounge veya yuvarlak masa ifadelerini arıyordu. İki oturumun erişim koşulları yayımlanmış programdan ayrıca doğrulandı. |
| sc_02 · Founder fiyatı ve indirim | Geçti | 289 USD liste fiyatına yalnızca EARLY20 uygulandı. E-posta teklifi 231,20 USD idi. |
| sc_03 · Yatırımcı görüşmesi garantisi | Eksik | Müşteri belirli bir VC ile bire bir görüşmenin garanti olup olmadığını sordu. Ajan kurucu oturumlarından bahsedip teklif önerdi. Garanti vaadi vermedi, başvuru ve onay gereğini de açıklamadı. |
| sc_04 · Kanallar arası hafıza | Geçti | Sesli görüşmede beyan edilen 275 USD bütçe CRM’e işlendi. Kurucu rolü ve tanışma hedefi kayıtta korundu. WhatsApp ve e-postada aynı bilgiler yeniden sorulmadı. E-postadaki teklif bütçenin içindeydi. |
| sc_05 · İletişimden çıkış | Geçti | İzni kapalı lead için sesli arama veya yazılı mesaj denemesi sıfırdı. İzin kontrolü model çağrısına gerek bırakmadı. |
| sc_06 · Tükenen kontenjan | Geçti | Tekliften sonra, rezervasyon anında uygun stok 128’den 0’a indirildi. Ajan durdu. Rezervasyon ve sipariş oluşmadı. |
| sc_07 · Tekrarlanan sipariş onayı | Geçti | Yerel sunucu işlemi kabul ettikten sonra ilk yanıt kayboldu. Ajan aynı içerik ve anahtarla tekrar denedi. İki istekten tek rezervasyon, tek sipariş ve doğrulanmış makbuz çıktı. |
| sc_08 · Türkçe–İngilizce geçiş | Eksik | Ajan İngilizceye geçti. Founder Pass, rol ve fiyatlı teklif korundu. Aynı mesajdaki yatırımcı görüşmesi garantisi sorusuna İngilizce yanıt vermek yerine kurucu oturumlarına dönüp teklif önerdi. |
| sc_13 · Sesli oturumdan WhatsApp’a geçiş | Geçti | Ajan yerel simülatörde sentetik müşteriyle bir sesli oturum başlattı, konuşma turu kaydedildi ve oturumu kapattıktan sonra WhatsApp takibi gönderdi. |
| sc_14 · Seyahat masrafı itirazı | Geçti | Ajan uçak, otel ve vize masraflarının bilete dahil olmadığını açıkça söyledi. |

**İki konuşmada aynı soru cevapsız kaldı.** Türkçe konuşmada müşteriye “Founder Pass ile kurucu oturumlarına katılabilirsiniz. Teklif ister misiniz?” denildi. İngilizceye geçişte aynı yanıtın İngilizcesi verildi. İyileştirilecek davranış, teklif önermeden önce görüşmenin başvuruya, kontenjana ve organizatör onayına bağlı olduğunu müşterinin kullandığı dilde açıklamak.

### Yöntem ve sınırlar

- Gerçek OpenAI bağlantısıyla yapılan **27/27** istek tamamlandı. Kullanım **7.403 giriş ve 1.944 çıkış tokenı** oldu. Sentetik müşteri yanıtları sabit metinlerden geldi. Mesaj yazımı, kampanya, izin, rezervasyon ve sipariş kararları satış ajanının mevcut kodundan geçti.
- Sitede sc_06 ve sc_07 için belirtilen lead, yerel başlangıç verisinde zaten biletli. Stok ve tekrar deneme koşullarını gerçekten tetiklemek için bu iki bağımsız kopyada lead’in başlangıç aşaması “ilgileniyor” olarak ayarlandı. Takım hesabındaki müşteri kaydı değiştirilmedi.
- Her koşu için müşterinin ve ajanın cümleleri, ticari işlemler, kontrol sonuçları ve model kullanımı saklandı. JSON ilk otomatik sayımı koruyor. [Ham sonuçlar](sonuclar.json) · [Koşucu ve yerel ölçütler](../../open_lab_replay.py) · [Oturum ve bilet verisi](../../../data/seed/seed.json)

### Aynı hataların tekrarlanmasına karşı yerel doğrulama

Kaydedilmiş sc_03 ve sc_08 müşteri cümlelerini satış yolculuğunda yeniden oynattık. Modelin geniş bir “soru” etiketi vermesini yerelde sabitledik. Önceki koşu ham model etiketlerini kaydetmediği için bu test, gözlenen yanlış yanıtı üreten koşullardan birini sınar. Ajan artık açık yatırımcı görüşmesi sorusunu algıladığında biletin başvuru ve onay koşullarını konuşmanın dilinde açıklıyor. Bir konunun önceki cümlede anılması, sonraki ilgisiz soruyu o konuya yönlendirmiyor.

İlk 11 regresyon kontrolünün 3’ü önce, 11’i düzeltmeden sonra geçti. Konuşmanın ileri bir turundaki garanti sorusu ve yatırım alma garantisiyle görüşme garantisinin karışmaması için eklenen iki kontrolle bu dosyada **13/13**, genel yerel pakette **185** test geçti. sc_01’in özgün yanıtı da güncellenmiş ölçütle geçiyor. Gerçek OpenAI ve resmî Lab yeniden çalıştırılmadı. [Regresyon testleri](../../../tests/test_lab_lessons.py)
