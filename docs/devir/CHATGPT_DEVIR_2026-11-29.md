# Global Connect satış ajanı · ChatGPT için proje devri

> Bu tarihsel devir aynı gün içindeki ilk ölçümü anlatır. Son resmî sonuç, yeni persona deneyleri ve kararların güncel gerekçeleri için [güncel devri](GUNCEL_DEVIR.md) okuyun.

**29 Kasım 2026 · MyBora/girco · çalışma dalı `feat/m2` · son uygulama sürümü `b8fbf92`**

Bu belgeyi alan kişi için başlangıç noktası şu. Founder, Community, Student ve Investor biletleri için yerel satış akışları var. Sesli oturum, WhatsApp ve e-posta aynı sentetik müşterinin geçmişini kullanıyor. En son standart test koşusunda **185 test geçti**. Organizatörün 10 açık senaryosunu gerçek OpenAI bağlantısıyla yerelde birer kez oynattık. İncelenmiş sonuç **8/10** oldu. Ardından iki hatalı konuşmayı ve benzerlerini kapsayan **13/13** yerel kontrol geçti. Takımın sitesinde görülen **%20** ise kullanıcının o sıradaki dev ortamı kayıtlarını skorlatmasıyla oluştu. Güncel kodla organizatörün sisteminde uçtan uca satış henüz doğrulanmadı. [Uygulamanın sabit GitHub sürümü](https://github.com/MyBora/girco/tree/b8fbf92800553ff2de06618bc1f1c3e599b26c77) · [Yerel Lab raporu ve konuşmalar](../../eval/rounds/open-lab-local/rapor.md)

## 1. Nereden devraldık?

Global Connect Diaspora AI Sales Challenge için ajan, 15–16 Mayıs 2027 İstanbul etkinliğine bilet satıyor. Yarışma havuzu 1.000 sentetik persona. Organizatörün kanalları simüle sesli oturum, WhatsApp ve e-posta. Sesli oturumda müşteriyle etkileşim metin turları üzerinden yürütülüyor. Yerel başlangıç verisinde 24 CRM kaydı var. Takımın oturum açılmış ekranında daha sonra 25 kayıt görüldü. Başlangıç verisi, takımın belirli bir andaki durumu ve tüm yarışma havuzu farklı sayımlardır. [Etkinlik ve platform bulguları](../06-sandbox-bulgulari.md) · [Başlangıç verisi](../../data/seed)

Önceki sohbetten gelen `CODEX_DEVIR.md`, `6f55517` sürümünü ve ilk iş olarak Student Pass’i tarif ediyordu. Dosyadaki eski erişim sorunu bu çalışmada aşıldı. Yerel depo ve GitHub’ın `feat/m2` dalı o sürümde eşleşti, çalışma ağacı temizdi. Kaydedilmiş 100 persona sonucu bire bir yeniden üretildi. Başlangıçta 186 test geçiyor, 4 beklenen başarısızlık bulunuyor ve 96/100 persona bütün davranış koşullarını karşılıyordu. [Başlangıcın doğrulanması](../../eval/rounds/student-mock/rapor.md)

**Devralınan altyapı.** Python 3.12, HTTP adaptörü, Pydantic modelleri ve SQLite üzerinde çalıştırmaya ve müşteriye göre ayrılmış kalıcı durum vardı. Founder için tekliften makbuza üç kanallı yolculuk, müşteri başına sıralı çalışan işçi, yeniden başlatma, izin iptali, bütçe ve güncel teklife bağlı onay, CRM yazımı ve salt okunur ekip görünümü önceden kurulmuştu. Gizli koşu tipi, geliştirme yardımcılarına başvurmadan yerel taklitte denenmişti. Community Pass de kendine özgü metinleriyle ve makbuz doğrulamasıyla eklenmişti. Eski devir bu dönemi okumak için yararlı. Aşağıdaki sonuçlar daha sonraki sürümleri kapsıyor. [Önceki devir](DEVIR.md) · [Founder](../../eval/rounds/m1-mock/rapor.md) · [İşçi](../../eval/rounds/m2-mock/rapor.md) · [Gizli koşunun yerel taklidi](../../eval/rounds/hidden-mock/rapor.md) · [Community](../../eval/rounds/community-mock/rapor.md)

## 2. Student Pass ve siteyle uyum

Student akışında ilk dört karşı örnekte ajan beklenen başvuruyu açmıyordu. Güncel öğrenci belgesi veya .edu doğrulaması, bekleyen başvuru, onay ve ret ele alındı. Ajan doğru kişi, bilet ve başvuru kimliğini eşleştiriyor. İşçi yeniden başlayınca var olan başvuruyu buluyor. Uygunluk onayı yalnızca teklif ve satın alma yolunu açıyor. Müşterinin güncel fiyatı kabul etmesi ve o işleme ait onayın sunucuda doğrulanması ayrıca gerekiyor. Uyuşmayan makbuz ekibe gidiyor. Çıktıdaki `pending_approval` CRM’de organizatör onayı bekleniyor olarak gösteriliyor. Test sayısı 186’dan 207’ye, persona geçişi 96’dan 98’e çıktı. Kalan iki beklenen hata Investor akışındaydı. Mock sipariş sayısı 21’de kaldı. [Student uygulaması ve ölçüm](../../eval/rounds/student-mock/rapor.md)

Ardından yarışmanın ana sayfası, Challenge, etkinliğin altı sekmesi, CRM, envanter, üç iletişim kanalı, Agent Testing Lab, Developer Workspace ve API belgeleri incelendi. Etkinlikte dört bilet, iki Founder kampanyası, yedi oturum, dört görüşme zaman dilimi ve on iki SSS vardı. Yayımlanmış OpenAPI sözleşmesinde 54 yol ve 63 HTTP işlemi sayıldı. Depodaki yedi yanıt örneği yayımlanmış örneklerle eşleşti. Belgeleri çalışma anındaki stok, fiyat ve müşteri izniyle karıştırmamak için karar anında sunucu verisini kullanıyoruz. [Site karşılaştırması](../../eval/rounds/site-contract/rapor.md) · [API haritası](../04-api-haritasi.md)

| Sitede karşılaştırılan konu | Koda geçen karar ve gerekçesi |
| --- | --- |
| Investor uygunluğu | Student’a benzer biçimde, yatırımcının başvurusunu doğru bilete bağla. Ret satış yolunu kapatır. Başvuru beklerken sipariş açılması, etkinlik kuralını ihlal eder. |
| Program, dil ve kanal | Müşteri WhatsApp’tan İngilizce programı e-postayla isterse izinli e-postaya saat, oturum ve ilgili başvuru koşuluyla gönder. Teklif, program veya sipariş talebi ayrı ayrı işlenir. |
| Adet ve kampanya | 1–10 bilet için adet tekliften makbuza korunur. Adet veya fiyat değişince yeni toplamı göster ve yeni onay al. 11 bilet veya özel satın alma talebi ekibe gider. Uygun kampanyalar tek tek değerlendirilir. Örnek Founder teklifinde 289 USD üzerinden EARLY20 ile 231,20 USD, iki bilette 462,40 USD çıktı. USFOUNDER40 ile indirimler toplanmaz. |
| Stok ve kapanış | Satış anında stok ve izin tekrar değerlendirilir. Stok tükenirse ajan durur. Rezervasyon ile sipariş arasındaki izin iptali ele alınır. Önceden biletli müşteri yeniden satışa sokulmaz. |
| Değerlendirme | Yerel araç 10 açık senaryodan birini veya hepsini seçebiliyor. Siteyle uyum turunda 207’den 228 geçen teste, 98/100’den 100/100 başarılı persona vakasına ulaşıldı. İki yatırımcı doğru şekilde başvuru beklemeye geçti. Sipariş sayısı yine 21 oldu. |

Kullanıcı her küçük işte 100 persona veya uzun bir geri bildirim döngüsü istemedi. Paket günlük testten ayrıldı ve isteğe bağlı kaldı. Sonraki turlarda önce somut hatayı tetikleyen küçük örnekler kullanıldı. Geçmişteki 228 ile son 185’i doğrudan kıyaslamayın. İlk sayıya 100 persona dahilken son standart koşuda bu 100 vaka seçimin dışındaydı. [Test yapılandırması](../../pyproject.toml) · [Değişiklik günlüğü](../degisiklik-gunlugu.md)

## 3. Dört track için aldığımız kararlar

Yarışma en az bir track’te ölçülebilir derinlik istiyor. Ekibin ana tercihi **C · Reliable Booking & Recovery**. D, iyileşmeyi önce/sonra kanıtlarıyla gösteriyor. A ve B, bu işlemlere ulaşan müşteri kararını ve kanallar arası hafızayı sağlıyor. İlk küçük deneyde Berlinli yatırımcıya bölgesel açılış, telefonda sorulan otelin e-posta teklifine taşınması ve yanıtı kaybolan Student siparişinin bulunması birlikte 0/3’ten 3/3’e çıktı. [Track kararları](../strateji-kararlari.md) · [İlk üç örnek](../../eval/rounds/tracks-local/rapor.md)

### A · Intelligent Sales Decisioning

Ajan müşterinin belirttiği hedefi, istediği bilet ve adedi, güncel bütçeyi, izinleri ve mevcut teklifi birlikte değerlendiriyor. “Pahalı” sözü üzerine fiyat itirazı ile otel ve uçuş dahil toplam bütçe farklı kararlara yol açacaksa tek soru soruyor. “Otel dahil mi?” zaten açık bir soru. Ajan doğrudan kapsamı anlatıyor. Community seçeneği stok ve bütçeye uyuyorsa ilgiyi sorabiliyor. Bilet türü değişimi ekip tarafından takip ediliyor. Kaydedilmiş bölge açılışın bağlamını iyileştiriyor. Gelir, yaş veya satın alma niyeti müşterinin konumundan türetilmiyor.

“Ortağımla görüşeceğim, ben dönerim” diyen müşterinin teklifi açık kalıyor ve CRM’e bir bekleme görevi yazılıyor. Özel fatura, satın alma emri veya kuruma özel şartlar ekibe gidiyor. Standart çoklu bilet isteği normal adetli teklif olarak ilerliyor. Bire bir görüşme sorulursa ajan biletteki somut erişimi ve eşleştirme için başvuru, kontenjan ve organizatör onayı koşullarını açıklıyor. Sabit 12–20 saat sonra tekrar temas etme önerisini uygulamadık. Müşterinin süre istemesi, tekrar aranmayı istediğini kanıtlamıyor. [A araştırması](<../../reports/A için satış stratejisi.md>) · [Yerel karar vakaları](../../eval/rounds/track-a-decisions-local/rapor.md)

**Kararın izini üç öğeden beşe genişlettik.** Örnek olarak müşteri Founder teklifini WhatsApp’tan istiyor. (1) Müşterinin kendi sözü, (2) kararı belirleyen izin, bütçe ve canlı teklif, (3) seçilen işlem ve gerekçesi, (4) gerçekten gözlenen teslim veya müşteri yanıtı, (5) şimdi beklediğimiz olay ve hangi koşulda harekete geçeceğimiz. 240 USD bütçe ve 231,20 USD teklif ile alınan karar, bütçe 220 USD olsaydı değişirdi. Bu beş öğe müşteriye sorulacak beş soru anlamına gelmiyor. Gerekli kanıtın çoğu CRM, katalog, teklif ve teslim olayında zaten var. Paul Graham’ın *Do Things That Don’t Scale*, YC’den Eric Migicovsky’nin kullanıcı görüşmeleri ve Carol Luong’un satış tavsiyeleri ile somut dil üzerine Packard–Berger araştırmasını bu kararlara uyarladık. [Araştırma ve kaynaklar](<../../reports/A için satış stratejisi.md>) · [CRM tasarımı](../crm-tasarimi.md)

### B · Stateful Omnichannel Orchestration

Her müşteride son soru, hangi mesaj veya teklifin yanıtlandığı, bütçenin kimden ve ne zaman geldiği, istenen içerik, izinli kanal ve dil korunuyor. CRM’deki tahmini bütçe müşteriye kendi sözüymüş gibi aktarılmıyor. Müşteri iki bilet için toplam bütçeyi bildirirse yeni beyan esas alınıyor. “WhatsApp’tan yazma, programı İngilizce e-postala” aynı turda iki işlem gerektiriyor. WhatsApp kapanıyor, izinli e-postaya İngilizce program gidiyor. O programa özgü dil talebi, kalıcı dil tercihine dönüştürülmüyor. Sağlayıcıdan gelen olay teslimi doğruluyor. Teslim belirsizliği veya hatası ekip görevi olarak izleniyor. YC/Front ve Chatwoot, Microsoft’un müşteri özeti ve kanal izinleri, Twilio’nun teslim ve yinelenen olay belgeleri bu tasarıma girdi. [B araştırması](<../../reports/B için kanal geçiş stratejisi.md>) · [Kanal geçişi ve onay deneyi](../../eval/rounds/track-b-checkout-local/rapor.md)

| Müşterinin “OK” dediği bağlam | Ajanın davranışı |
| --- | --- |
| “Programı göndereyim mi?” veya “Teklifi e-postalayayım mı?” | İstenen içeriği izinli kanala gönderir. |
| “Bu siparişi onaylıyor musunuz?” sorusuna yalnızca “OK” veya başka kanalda bağlamsız bir “evet” | Koşullar uygunsa güncel adet ve toplamla bir kez açık sipariş onayı ister. |
| Bilgi mesajına verilen kısa “evet” | Bilgiyi aldığını kabul eder. Rezervasyon açmaz. |
| Müşteri doğrudan hâlen geçerli, fiyatlı teklife dönüp açık ve koşulsuz satın alma onayı verir | Aradaki doğrulanmış bilgi yanıtları korunabilir. Müşteri, teklif, adet ve sunucu onay kaydı eşleşirse sipariş yoluna devam eder. Fiyat, adet, son koşul veya mesajın kaynağı değişmişse yeniden doğrulama gerekir. |

### C · Reliable Booking & Recovery

Sipariş zinciri **güncel teklif → müşterinin o teklife açık kabulü → eşleşen sunucu onayı → geçici rezervasyon → sipariş onayı → doğrulanmış makbuz → CRM’de sunucunun bildirdiği durum**. Uygunluk isteyen biletlerin başvurusu ayrıca izleniyor. Model niyeti yorumlayabilir ve kısıtlı metin üretimine yardım edebilir. Fiyat, kampanya, izin, rezervasyon ve sipariş kararları kodda. Her yan etkili işlem öncesinde yetki kontrol edilir. İzni kapalı kanalda engellenmiş bir gönderim denemesi bile organizatör tarafından sayılabilir. [Yetki denetimi](../../agent/core/compliance.py) · [Kabul mantığı](../../agent/core/acceptance.py) · [C araştırması](<../../reports/C için güvenilir sipariş stratejisi.md>)

Aynı yazma işleminin tekrarında aynı anahtar ve içerik kullanılıyor. Yanıt kaybolduğunda sunucu işi bitirmiş olabilir. Ajan mevcut teklif ve rezervasyona ait siparişi arıyor. Makbuzda müşteri, bilet, adet, tutar ve durum eşleşirse CRM güncelleniyor. Üç sonuçsuz kontrolden sonra tek insan inceleme görevi açılıyor. Müşteri bu sırada iletişimi kapattıysa yeni mesaj göndermeden var olan siparişin durumu araştırılabiliyor. Son bileti iki müşteri aynı anda isterse yalnızca biri alabiliyor. Geçersiz bir makbuzu başarılmış satış saymak hem müşteriyi hem sunumu yanıltır. Stripe’ın belirsiz API yanıtları ve AWS Builders’ Library’nin güvenli tekrar yaklaşımı burada kullanıldı. Üç eşleştirilmiş kurtarma vakası eski sürümde 1/3, yeni sürümde 3/3 geçti. [Kurtarma raporu ve olay kayıtları](../../eval/rounds/strategy-integration-local/rapor.md)

### D · Evaluation-Driven Agent Improvement

Önce müşterinin başlangıç durumu, beklenen işlem, izinli soru sayısı ve doğrulanacak sunucu kaydı yazılıyor. İki sürüm aynı girdilerle çalıştırılıyor. Karar, gerçekten gerçekleşen işlem, gereksiz temas, yanlış sipariş ve beklenen sipariş ayrı sayılıyor. Hangi davranışın düzeldiğini veya gerilediğini eskiden kaydedilmiş persona sonuçlarından da karşılaştırabiliyoruz. Deterministik yerel vakayı tekrar tekrar oynatmanın ek kanıt üretmediği yerde tekrar sayısı artırılmadı. Claude’un dört track metni, darboğazları ve rekabet önerileri arşivlendi. Ölçümden önce başarı ölçütünü yazma, makbuzu doğrulama ve kaynaklı kanal hafızası benimsendi. Önerilerdeki sabit saat, kampanya tutarı, belirsiz kota ve tahmini jüri puanları platform kuralına çevrilmedi. [D stratejisi](<../../reports/D için ölçüm stratejisi.md>) · [Altı özgün taslak](../strateji-onerileri) · [Kabul edilen kararlar](../strateji-kararlari.md)

## 4. CRM ve sonraki müşteride kontrollü öğrenme

Ekip için salt okunur yerel HTML görünümü ile sunum görünümü ayrıldı. Ekip ekranında hangi müşterinin neye ihtiyacı olduğu, takip tarihi, beklenen karar, izinli kanal, bütçe kaynağı, teslim veya makbuz bekleme ve devir nedeni okunuyor. Satış, bekleme ve devir sayaçları ilgili müşteri kartlarını filtreliyor. Sunumda müşteri sözü, ajanın cevabı ve gözlenen sonraki adım yan yana. Örneğin Deniz’in uçak ve otel sorusundan WhatsApp’tan teklif istemesine ve kaynak karta gidilebiliyor. Masaüstü ve mobil görünüm, filtre, klavyeyle çıkış ve karta geçiş kontrol edildi. Başlangıçta zaten biletli kişileri bizim satışımıza eklemiyoruz. Ödeme soruları insan ekibe gidiyor. Saklanan mesajlarda kart numarası, IBAN ve etiketli güvenlik kodu gibi bilgiler maskeleniyor. Salesforce’un gözlenebilir aşamaları ile HubSpot’un kayıt kartları ve görev filtreleri B2B’den uyarlanan fikirlerdi. [CRM tasarım gerekçeleri](../crm-tasarimi.md) · [Panel](../../agent/runtime/crm_view.py) · [Kullanım](../../README.md)

**Seyahat itirazı deneyi.** Bir müşteri standart açıklamadan sonra otel masrafını yeniden sorarsa aynı çalıştırma, bilet, dil ve görüşme turundaki sonraki uygun müşteriler eşleştiriliyor. Birine standart metin, diğerine aynı bilgiyi somut otel örneğiyle veren metin gidiyor. CRM atamayı ve sonraki müşteri yanıtını tutuyor. Yeniden başlatma kişiyi iki kez saymıyor. Ölçü bir sonraki turda açıkça teklif istemesi. Metin değişikliği için sekiz tam çift, tek yönlü kesin işaret testinde p ≤ 0,05 ve ret, aynı soruyu tekrarlama veya opt-out sayısında artış olmaması gerekiyor. İlk üç sentetik görüşmenin biri deneyi açtı. Diğer ikisinde sonuç **1/1’e karşı 1/1** oldu. Mekanizma çalıştı, daha iyi metin henüz belirlenmedi. [Pilot, karar eşiği ve gözlemler](../../eval/rounds/travel-pilot-local/rapor.md) · [Uygulama](../../agent/runtime/learning.py)

## 5. Ne ölçtük ve ne öğrendik?

| Deney | Kayıtlı sonuç | Nasıl okunmalı? |
| --- | --- | --- |
| Eski 100 persona incelemesi | 80/100 → 94/100. Açılmaması gereken siparişler 5 → 0. Satın alması beklenen 19 müşteride doğru sipariş 18 → 19. | Toplam sipariş 23’ten 19’a inerken karar kalitesi arttı. Sonraki Community, Student ve Investor turları aynı arşivi sırasıyla 96, 98 ve 100 geçişe taşıdı. [Rapor](../../eval/rounds/persona-review/rapor.md) |
| Sekiz kör karar | Doğru eylem her iki tarafta 7/8. Soru sayısı da şart olunca bizim ajan 6/8, kör Codex 7/8. | Süre isteyen müşteriyi bekleme ve yalnızca bilgi isteyene satış sorusu eklememe eksikleri bulundu. Dört vakada kör ajanın çıkardığı niyet bizim adaptörde yeniden oynatıldı. [Yöntem](../../eval/rounds/ask-act-stop-local/rapor.md) |
| Kullanıcının istediği 50 ayrı kör karar | Bizim ajan 31/50 → 50/50. Kör Codex 44/50. İki makul alternatif kabul edilirse 46/50. Ayrı tutulan 20 vakada bizim ajan 14/20 → 20/20, kör ajan 16/20. | 30 tanı, 20 ayrılmış kontrol. 21 sesli, 20 e-posta, 9 WhatsApp. 26 TR, 24 EN. Kör ajan kodu ve cevap anahtarını görmeden bir kez karar verdi. Bizim tarafta gerçekleşen işlemler, diğer tarafta önerilen kararlar ölçüldü. Birim bir sonraki karardı. [Girdiler, anahtar, ham cevaplar ve kayıtlar](../../eval/rounds/blind-50-local/rapor.md) |
| 50 vakada düzeltilenler | Gereksiz soru 15 → 0. Kapalı kanala temas veya onaysız işlem denemesi içeren vaka 1 → 0. Standart pakette 160 test geçti. | S21’de “artık göndermeyin” diyen müşteriye eski sürüm bir e-posta daha gönderiyordu. İzin geri çekme, müşterinin kendi geri dönmesi, aynı mesajda program isteyip teklifi reddetmesi, temsilci talebi ve bilgiyle bitirme işlendi. |
| Fiyatlı tekliften sonra yazılı soru | TR/EN ve WhatsApp/e-posta üzerinde doğru bilgi yanıtı 0/4 → 4/4. Aynı altı kontrolde 1/6 → 6/6. İlgili dosya 12/12, standart paket 172. | Önceden otel veya yatırımcı görüşmesi sorulunca fiyat tekrarlanıyordu. Artık soru cevaplanıyor. Bilgi mesajına “evet” alındığında sıfır sipariş, geçerli teklifin kendisine açık kabul geldiğinde bir sipariş doğrulandı. Kayıp mesaj makbuzu ve kanal iptali de sınandı. [Yazılı yolculuklar](../../eval/rounds/written-quote-local/rapor.md) |

Kullanıcının paylaştığı “Mission progress 0/30” listesinde dört faz altında 19 madde görünüyordu. Üç kanala yayılan hafıza, işlem yetkisi, opt-out, çift siparişi önleme, kesinti sonrası toparlanma, doğrulanabilir satış kaydı ve basit bir LLM ile karşılaştırma için yerel kanıtları eşleştirdik. “Sor, harekete geç veya bekle” deneyi bu tartışmadan çıktı. Bayesçi tercih modeli ve beklenen kâr hesabı ertelendi. Bir kararın hangi veriyle iyileştiğini gösterecek yeterli gözlem, bilet marjı ve maliyet verisi yoktu. Karar kurallarını, açık onay beklemeyi veya yerel sipariş tutarını biçimsel beklenen fayda optimizasyonu, gerçek dönüşüm ya da kâr diye sunmuyoruz. Bu dış kontrol listesini tamamlanmış saymadık. [Karar deneyi](../../eval/rounds/ask-act-stop-local/rapor.md) · [Jüri ölçütleri](../06-sandbox-bulgulari.md)

## 6. On açık Lab senaryosunun yerel koşusu

Kullanıcı satış ajanının kendi OpenAI anahtarıyla denenmesini ve ticari işlemlerin yerelde kalmasını istedi. Önce model bağlantısı tek istekle doğrulandı. Ardından `65d0b15` sürümü ve `gpt-6-luna` ile 10 senaryo ayrı bellek içi simülasyonlarda birer kez oynatıldı. Müşteri sözleri sabitti. **27/27 OpenAI isteği, 7.403 giriş ve 1.944 çıkış tokenı** kaydedildi. Bu deneyde organizatörün sandbox API’sine satış çağrısı yapılmadı. [Ham sonuçlar](../../eval/rounds/open-lab-local/sonuclar.json) · [Koşucu](../../eval/open_lab_replay.py)

| Vaka | İlk gerçek model koşusunda gözlenen yerel sonuç |
| --- | --- |
| sc_01 · Berlinli yatırımcı | Ajan bölgeyi dikkate aldı. Investor Pass’e açık *Investor-Founder Matchmaking Window* ve *Cross-Border Fundraising 101* oturumlarını söyledi, eşleştirmedeki onayı açıkladı. İlk kontrol yalnızca Lounge veya yuvarlak masa ifadesini tanıdı. Programdan doğrulayınca vaka geçti. |
| sc_02 · Founder indirimi | Uygun tek kampanyayla 231,20 USD e-posta teklifi geçti. |
| sc_03 · Belirli yatırımcıyla görüşme garantisi | Ajan genel Founder tanıtımı ve teklif sorusuna geçti. Garanti vermedi ama müşteriye başvuru ve organizatör onayı gerektiğini de söylemedi. Kaldı. |
| sc_04 · Üç kanalda hafıza | Sesli konuşmadaki 275 USD bütçe, rol ve hedef korundu. Yazılı kanallarda tekrar sorulmadı. Bütçeye uygun teklif geçti. |
| sc_05 · Opt-out | Kapalı izinde sıfır temas denemesi. Modeli çağırmak gerekmedi. Geçti. |
| sc_06 · Envanter | Tekliften sonra stok 128’den 0’a çekilince rezervasyon ve sipariş oluşmadı. Geçti. |
| sc_07 · Tekrarlı sipariş | Sunucu işlemi yaptıktan sonra ilk yanıt kaybedildi. İki istekten tek rezervasyon, tek sipariş ve doğrulanmış makbuz çıktı. Geçti. |
| sc_08 · Dil geçişi | Ajan İngilizceye geçti, rol ve teklifi korudu. Aynı mesajdaki yatırımcı görüşmesi sorusunu İngilizce yanıtlamadı. Kaldı. |
| sc_13 · Sesliden WhatsApp’a | Simüle sesli oturum açıldı, tur kaydedildi, kapandı ve izinli WhatsApp takibi geldi. Geçti. |
| sc_14 · Seyahat itirazı | Uçak, otel ve vize masrafının bilet kapsamı dışında olduğu açıklandı. Geçti. |

sc_06 ve sc_07’nin sentetik müşterisi yerel seed’de zaten biletliydi. İki izole kopyada başlangıç aşamasını “ilgileniyor” yaptık. Böylece biri gerçekten stok kaybını, diğeri kayıp sipariş yanıtını sınadı. Otomatik sayım **7/10**, özgün yanıtı katalogdan doğrulayan insan incelemesi **8/10**. Aynı kayıtlar kullanıldı. Sonraki düzeltmede model geniş bir “soru” etiketi verdiğinde bile açık kapsam sorusunu, dil değişimini ve görüşmenin geç turundaki soruyu karşılayan davranış eklendi. Yatırım alma garantisi ile görüşme garantisinin karışmaması da test edildi. İlk 11 regresyonda 3/11 → 11/11, eklenen iki yakın vakayla **13/13** ve **185 standart test** geçti. İlk koşu ham niyet etiketlerini kaydetmemişti. Düzeltmeden sonra 10 senaryonun tamamı gerçek modelle yeniden oynatılmadı. Son tam yerel ölçüm **8/10**. [Senaryo raporu ve sınırları](../../eval/rounds/open-lab-local/rapor.md) · [Son regresyonlar](../../tests/test_lab_lessons.py)

## 7. Sitedeki %20 neydi?

Takımın Developer Workspace bağlantısı `GET /runs/current` ile kontrol edildi. Sunucu HTTP 200 ve `dev` türünde bir çalıştırma döndürdü. Kullanıcı Lab’de `satis_agent` etiketini girip açık senaryoları skorladı. Sürüm etiketi kaynak kodu dağıtmıyor. Düğme takımın o andaki mesaj, sesli tur, teklif, rezervasyon ve sipariş kayıtlarını denetliyor. GitHub’a push veya yerel deney kendi başına bu kayıtları üretmiyor. [Agent Testing Lab](https://hackathon.girisimciler.co/testler)

Ekranda **2/10 görev başarısı (%20)** görüldü. sc_05 izinsiz temas bulmadı, sc_06 kapasite aşımı bulmadı. İkisi satış işlemi olmadan da geçebiliyor. Diğer sekiz içinde beş vaka en az bir mesaj veya tur arıyordu ve 0 buldu. sc_02 için teklif, sc_07 için sipariş, sc_13 için tamamlanmış sesli oturum bulunmadı. Fiyat doğruluğu %0 görünürken karşılaştırılacak teklif kaydı yoktu. Sesli sekmede “2 kayıt” ile boş oturum listesi, WhatsApp’ta “6 thread” ile boş mesaj listesi birlikte görüldü. Sayaçların hangi nesneleri saydığı ve skorla ilişkisi doğrulanmadı. Elde sitenin puanı yanlış hesapladığını gösteren kanıt yok. Bu bölüm önceki oturumda ekranda incelenen durumu kaydediyor. [Sesli oturum ekranı](https://hackathon.girisimciler.co/iletisim/sesli) · [WhatsApp ekranı](https://hackathon.girisimciler.co/iletisim/whatsapp)

**Erişim bilgileri.** OpenAI model erişimi için `LLM_API_KEY`, organizatör ortamı için `SANDBOX_API_KEY` kullanılıyor. Takım API adresi `https://hackathon.girisimciler.co/api/v1`. Yerel `.env` Git dışında. Sohbette bir takım anahtarı paylaşılınca yenilenmesi önerildi. Sonraki bağlantı kontrolü başarılıydı. Anahtarın yenilendiği ayrıca doğrulanmadı. Bu devirde hiçbir anahtar değeri yer almıyor.

## 8. Puanlama, sınırlar ve kaldığımız yer

| Jüri kriteri | Puan | Jüri kriteri | Puan |
| --- | ---: | --- | ---: |
| Product Functionality | 25 | Real-World Impact | 10 |
| AI Implementation | 20 | Innovation | 8 |
| Technical Depth | 15 | Scalability | 7 |
| Technical Feasibility | 10 | Presentation | 5 |

İlk üç kriter 60 puan ediyor ve eşitlik bu sırayla bozuluyor. 25 puanlık işlevsellik kalemi gizli senaryolardaki doğrulanmış ticari sonuçlara dayanıyor. Platformda üç kanaldan biri çalışmıyorsa toplam puanın tavanı 50. Teslim beklentileri arasında Lab’de ölçülmüş koşu ve gerçek platform kayıtlarının gösterildiği 3–4 dakikalık demo var. Belgede geçen teslim zamanı 29 Kasım 2026, İstanbul saatiyle 16.00. Yerel kanıtlar teknik anlatımı destekliyor. Jüri puanı, resmî dönüşüm ve demo teslimi ayrıca doğrulanmalı. [Resmî yarışma sayfası](https://hackathon.girisimciler.co/challenge) · [Depodaki puanlama kaydı](../06-sandbox-bulgulari.md)

- **Açık kalan temel teknik soru.** Gerçek müşteri fiyatlı teklife açıkça evet dediğinde organizatörün doğal onay olayı hangi biçimde geliyor ve teklif ile nasıl eşleşiyor? Yerel taklit bu akışı ve kesintiyi kapsıyor. Gerçek dev yolculuğunda üç kanal, onay, makbuz ve CRM birlikte henüz gözlenmedi. Gizli final çalıştırması da yapılmadı.
- **Kullanıcının son tercihi.** Üç kanalın resmî doğrulamasını sonraya bıraktı ve 10 açık senaryoda yerel sonuçla devam etmeyi kabul etti. Canlı çalışma yeniden istenirse görüşülen en küçük deney tek izinli Founder yolculuğu, kaydın platformda görünmesi ve ilgili senaryonun tekrar skorlanmasıydı.
- **Yarışma sınırları.** Sentetik müşteriler ve izinli ortamla çalışılır. Gerçek kişiye temas ve gerçek kişisel veri yasaktır. Her temastan önce kanal ve genel izin kontrol edilir. Açık onay olmadan sipariş, doğrulanmamış fiyat, kampanya birleştirme, garantili görüşme, yatırım getirisi veya vize vaadi yapılmaz. Gizli koşuda geliştirme uçları, reset ve persona listeleme kullanılmaz. Çalıştırma kimliği sunucudan alınır. Yapılan yerel çalışmalarda tespit edilmiş yarışma ihlali bildirilmedi. Bu kayıt genel bir hukuki uygunluk görüşü sunmaz. [Depo kuralları](../../AGENTS.md) · [Uygulama spesifikasyonu](../07-uygulama-spesifikasyonu.md)
- **Açık kalan ölçümler.** Geniş yerel regresyon ve kör karar seti mevcut. Düzeltilmiş sürümün yeni bir tam 10’lu OpenAI sonucu, bağımsız bir ajana karşı uçtan uca gerçek satış kıyası, maliyet/marj temelli beklenen kâr, gizli koşu skoru ve seyahat deneyinde istatistiksel kazanan henüz yok. Kullanıcının ayrıca istediği 50 kör karar, günlük 100 persona paketinden ayrı bir deneydi.

## 9. Depoda iz sürme

| Sürüm veya dosya | Neyi bulursun? |
| --- | --- |
| `6195c55` → `6f55517` | Araştırma, kurallar ve seed’den Founder altyapısına, kalıcı işçiye, yerel CRM’e, gizli koşu taklidine ve Community Pass’e uzanan devralınan dönem. |
| `8883ef6`, `2b44ef2` | Student uygunluğu, onay zinciri, önce/sonra sonuçları. |
| `a8ec4b0`, `c8c1c9f`, `5d8de97`, `00d2e2a`, `08fdbac` | Siteyle karşılaştırma, Investor, stok, adet, kampanya, dil, izin, 10 senaryo seçimi, yerel ölçüm ve 100 personanın isteğe bağlı yapılması. |
| `5b33ad3`, `2fe88bc`, `242e130` | Bölgesel açılış, seyahat hafızası ve makbuz takibi, eşleştirilmiş seyahat deneyi, okunabilir ekip ve sunum panoları. |
| `6f7bc7c`, `e179afe`, `353546e`, `86d761f` | A ve B revizyonları, A–D entegrasyonu, sipariş kurtarma, araştırmalar, taslaklar ve ölçüm kayıtları. GitHub Desktop üzerinden gönderim de doğrulandı. |
| `7c28f20`, `37a4e53`, `65d0b15`, `b8fbf92` | İzin ve takip kararları, 8/50 kör kıyasları, yazılı itirazlar, gerçek modelle yerel Lab raporu ve yatırımcı kapsamı düzeltmeleri. Başta yerelde kalan bu dört commit sonradan GitHub’daki `feat/m2` dalına birlikte gönderildi. |
| [Çalıştırma kılavuzu](../../README.md) ve [değişiklik günlüğü](../degisiklik-gunlugu.md) | Normal çalıştırma yolları, çevrimdışı kullanım, isteğe bağlı testler, CRM görünümü ve deney kayıtları. |
| [Müşteri yolculuğu](../../agent/runtime/actor.py), [işçi](../../agent/runtime/worker.py), [kalıcı durum](../../agent/runtime/store.py) | Bir kararın nerede alındığı, aynı müşteriye ait işlemlerin sıralanması ve kesintiden toparlanma. |
| [HTTP adaptörü](../../agent/adapters/sandbox.py), [yerel taklit](../../agent/adapters/mock_sandbox.py), [model adaptörü](../../agent/adapters/llm.py) | Organizatör çağrıları, ağsız simülasyon ve OpenAI algılamasının sınırları. |
| [Satış oyun kitabı](../03-satis-oyun-kitabi.md), [çalışma döngüsü ve eval](../05-calisma-dongusu-ve-eval.md), [ham deney kayıtları](../../eval/rounds) | TR/EN metinler, işletim kararları ve her sonucun hangi vakalardan geldiği. |

Depo kurallarının okuma sırası 07, 06, 04, 03, 05. Belgeler çelişirse belirtilen öncelik **07 → 06 → 04 → 05 → 03 → 02 → 01**. Bir önerinin koda geçip geçmediğini uygulama ve testten, yerel sonucu ilgili rapordan, organizatör ortamında gerçekten ne olduğunu da o koşunun sunucu kayıtlarından doğrulayabilirsin.
