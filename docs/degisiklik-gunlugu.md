# Değişiklik Günlüğü (eval turları)

## 29 Kasım 2026 · Mevcut rezervasyonu devralma

Yerel geçmişi boş ajan geçerli rezervasyonu ve onayı eşleştirerek tek sipariş açtı. CRM önceki siparişlerin numarasını ve durumunu gösteriyor. 708 test geçti. Aktif dev koşusunda resmî skor 7/10. Önceki koşuda 9/10. [Deney raporu](../eval/rounds/inherited-checkout-dev/rapor.md)

> 05 §7.2 biçiminde, her eval turundan sonra en üste eklenir. Kural ihlali düzeltmeleri önce gelir. Yarışma kuralları asla gevşetilmez.

## 29 Kasım 2026 · Pano üst çubuğu, sunum makbuzu ve tam konuşma

Üst çubuktaki kaynak rozeti, REPLAY etiketi, tam genişlikteki kayıt şeridi ve dosya adı ipucu tek bir durum düğmesinde birleşti: "Live", "Recorded" (sunucu `--replay` ile başlatıldı), "Offline" (canlı veriye ulaşılamıyor, son anlık görüntü gösteriliyor) ya da "Connecting", ardından "Official sandbox" veya "Mock sandbox". Kayıt zamanı, run, sandbox saati ve son olay düğmeye tıklanınca açılan ayrıntıda duruyor. Ajan günlüğünde eksik olan sesli turlar ve müşteri yanıtları, aynı anlık görüntüdeki sandbox olaylarından kendi olay numaralarıyla konuşmaya eklendi. Böylece kayıtlı resmî satışta müşterinin "Evet, almak istiyorum" yanıtı (#17) görünüyor. Sunum makbuzu sırasıyla liste fiyatını, kampanyayı, sunucu teklifini, müşterinin yanıtını ve siparişi gösteriyor, her biri oynatıcıdaki olaya bağlanıyor. Ajanın kendi kontrollerinden üçü başarısız olduğu için makbuzda "review" uyarısı korunuyor ve yanıt yeşil yerine nötr işaretleniyor. Standart pakette 620, persona paketinde 100 test geçti. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Sipariş kaynağının doğrulanması

Oynatıcı sipariş karesinde GET /orders kaydındaki teklif, onay ve hold kimliklerini aynı koşu ve müşterinin önceki olaylarıyla karşılaştırır. Kanıt açıldığında teklif ve sipariş tutarları, kaynak olay bağlantıları ve yerel ajanda aynı sipariş kimliğinin bulunup bulunmadığı gösterilir. Eksik referanslar başarılı kontrol olarak sayılmaz.

## 29 Kasım 2026 · Müşteri olaylarını yeniden izleme

Müşteri dosyasından açılan olay oynatıcısı, konuşmaları ve kayıtları sandbox sıra numarasıyla gösterir. Seçili ana kadar görülen teklif, onay, hold ve sipariş kayıtları kendi defter satırlarına bağlanır. Yerel ajan transkripti bulunmayan resmî koşularda da organizatörün olayları incelenebilir.

## 29 Kasım 2026 · Bağımsız kabul testi ve skor kaynağı

`--score-only --live-dev --expect-run RUN_ID` ajanı çalıştırmadan organizatörün mevcut koşu için verdiği JSON raporunu saklar. Pano resmî dev ölçümü ile yerel eğitim turlarını ayrı görünümlerde sunar. Resmî rapordaki onay kaynağı, fiyat doğruluğu ve olay sayıları incelenebilir, rapor JSON olarak indirilebilir.

## 29 Kasım 2026 · CRM dizini ve senaryo sonuçları

Müşteri dizininde şehir ve aşama sayıları filtreye bağlandı. Dar ekranlarda müşteri ve durum birlikte okunuyor, diğer sütunlar istek üzerine açılıyor. Skor ekranında başarısız kontroller önce görünüyor. Aynı koşuya ait müşteri dosyası değerlendirmeden açılabiliyor.

## 29 Kasım 2026 · CRM aşamaları ve bağlantı kesintileri

Yerel görüşme geçmişi olmayan müşterilerde resmî CRM aşaması korunuyor. Temas sayacı yalnızca bu koşunun olaylarından hesaplanıyor. Canlı okuma başarısız olursa veya liste imleci ilerlemezse pano son tam kaydı tekrar oynatma olarak sunuyor.

## 29 Kasım 2026 · Jüri sunumu ve kurulum

Tek komutla yerel ajanın ve panonun aynı dosyada başlatılması sağlandı. Resmî dev bağlantı kontrolü ayrı port kullanır. Müşteri dosyası adı, şehri ve sonucuyla aranabilir. Sunumda kanal geçişleri, mesaj sayıları ve kaynak olaylar aynı dosyada incelenebilir.

## 29 Kasım 2026 · Ajan ve pano bağlantısı

Ajanın standart CLI komutu ile panonun HTTP uç noktası aynı SQLite dosyasında uçtan uca sınandı. Seçilmiş müşterinin yolculuğu boşsa başka bir müşterinin kaydı gösterilmiyor. Sunucudaki tekrar oynatma önbelleği dosya, koşu ve müşteri seçimine göre ayrılıyor. Sandbox koşu kimliği yerel ajan kaydıyla uyuşmazsa pano verileri birleştirmiyor.

## 29 Kasım 2026 · Kanal bazlı dosya incelemesi

Müşteri dosyasında ses, WhatsApp ve e-posta konuşmaları ayrı okunabiliyor. Kanıt bağlantıları ilgili kanalı ve mesajı açıyor. Sipariş dökümü fiyatı, indirimi ve onay kaynağını gösteriyor. Etkinlik görseli için Galata Köprüsü fotoğrafının arşiv baskısı kullanıldı. [Library of Congress, ppmsc.06062](https://www.loc.gov/pictures/item/2001699427/)

## 29 Kasım 2026 · Müşteri kararından sipariş kanıtına

Müşterinin kayıtlı onayı veya iletişimden çıkma talebi, dosya başlığından konuşmadaki ilgili mesaja bağlanıyor. Sipariş kanıtında teklif, onay, koltuk tutma ve sipariş olayları adlarıyla gösteriliyor. Bekleyen ve başarısız kontroller önce geliyor. Müşteri seçimi sayfa adresine yazılıyor. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Açık zemin ve yeni tipografi

Panoda kâğıt tonları, koyu mürekkep ve kiremit rengi bağlantılar kullanılıyor. Müşteri adları ve tutarlar Newsreader, konuşmalar ve kontroller Public Sans ile gösteriliyor. Yazı tipleri yerel paketlerden yükleniyor. Satış kanıtındaki sipariş ve onay kimlikleri açılır ayrıntıda, olay bağlantıları doğrudan görünür durumda. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Komuta merkezinde müşteri dosyası

Konuşma ve bilinen bilgiler aynı alanda, karar, yürütme ve satış kanıtı yan sütunda gösteriliyor. Koşu metrikleri müşteri dosyasının altına taşındı. Satış adımları ve kanıt numaraları ilgili konuşma satırına veya olay defterindeki kayda doğrudan gidiyor. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Sunum görünümü ve pano gezintisi

Sunumda müşteri, tutar ve satış adımları ayrı bir başlık alanında gösteriliyor. Konuşmada ses, WhatsApp ve e-posta kayıtlarına doğrudan gidilebiliyor. Kanıt kaydındaki onay mesajı konuşmada işaretleniyor. Sipariş kanıtı ve kontroller tek bir panelde. Pano sayfaları sol menüye taşındı. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Jüri sunumu için pano düzeni

Komuta merkezinde müşteri, tutar ve satış hattı öne alındı. Konuşma genişletildi, karar, yürütme ve kanıt sekmelere taşındı. Sunumda konuşma ve satış kanıtı yan yana. CRM kartları sadeleşti, müşteri ayrıntıları kartın yan paneline taşındı. Arıza tatbikatlarında doğrulanan koşullar öne çıkarıldı. Skor ekranında organizatörün kaydedilmiş sonucu ile yerel persona testleri ayrı gösteriliyor. Olay tablosu klavyeyle açılabiliyor. Üç demo müşteriyle altı ekran 1440×900 ve 1920×1080 boyutlarında doğrulandı. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Pano: satış hattı, canlı olay şeridi, CRM dağılımı

Komuta merkezinin üstüne seçili müşterinin satış hattı eklendi: sesli arama, WhatsApp, uygunluk (Student/Investor), sunucu teklifi, açık onay, koltuk tutma, sipariş ve CRM adımları, her biri kanıt olay numarasıyla. Durdurulan yolculukta hattın hangi adımda neden durduğu görünüyor. Üst çubuk en son sandbox olayını (ör. "Seat held · müşteri") gösteriyor. CRM ekranına 24 müşterinin sütunlara dağılımını gösteren çubuk, her sütunun teklif/sipariş toplamı (Won sütununda yalnızca onaylı siparişler) ve kartlarda dört adımlı ilerleme işareti eklendi. Arka uç değişmedi. Standart pakette 252, persona paketinde 100 test geçti. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Panoda CRM ekranı ve görsel yenileme

Panoya CRM ekranı eklendi: 24 müşterinin hepsi takımın `crm_view.status()` etiketleriyle aşama panosunda, görev listesi, huni ve müşteri kartı (CRM etkinlik geçmişiyle) görünüyor. Arayüz Geist yazı tipiyle yeniden düzenlendi: sohbet balonları, kural kapısının engellediği adımların kurala göre gruplanması, bağlantılı yürütme adımları ve yalnızca anlam taşıyan renkler. Sunum modu yeni mesajları ve sipariş kanıtını kendisi takip ediyor. Standart pakette 252, persona paketinde 100 test geçti. [Pano](../dashboard/README.md)

## 29 Kasım 2026 · Pano bugünkü ajana uyarlandı

Pano dört bilet türünü okuyor. Student ve Investor için uygunluk başvurusu, organizatör kararı ve `pending_approval` sipariş ayrı adım olarak görünüyor; bekleyen onay başarısız kontrol sayılmıyor. Ajan mesajları artık şablon kataloğuyla eşleştirilerek etiketleniyor, böylece konuşma durumu ilerlese de eski mesajın etiketi korunuyor. Aday adımlar ajanın `journey_message` ve `authorize` fonksiyonlarıyla denetleniyor. Scoreboard, takımın Agent Testing Lab kaydını (2/10) ve 100 persona serisini (80 → 100) gösteriyor. Standart pakette 249, persona paketinde 100 test geçti. Fault lab tatbikatları bugünkü ajanla yeniden çalıştırıldı. [Pano](../dashboard/README.md) · [Senaryo](teslim/demo-senaryosu.md) · [Testler](../tests/test_dashboard.py)

## 29 Kasım 2026 · 12.26 TSİ, açık Lab yine 9/10

Hakem mevcut dev koşusunu yeniden puanladı. `sc_07` için beklenen 1 sipariş, gerçekleşen 0. `lead_010` bu koşuda Derya Güler, yerel seed’de Onur Ateş. Kart biletli ve sunucuda bu lead için teklif, hold, sipariş veya müşteri onayı bulunmuyor. Yerel tekrar denemesi ve 682 test geçti. [Resmî skor, defterler ve iki başlangıç koşulu](../eval/rounds/sc07-official-recheck-20261129/rapor.md)

## 29 Kasım 2026 · Satın almadan önce bilgi isteyen 27 yeni persona

Dört bilet türündeki 27 yeni yerel müşterinin beklenen sonucu 2/27'den 27/27'ye çıktı. Tarih, mekân veya iade koşulunu öğrendikten sonra fiyat isteyen ve açık onay veren 11 müşterinin her biri tek siparişle kapandı. Dokuz kişi kararını erteledi, altı istek ekip incelemesine gitti ve bir kişi iletişimi sonlandırdı. [Deney, sınırlar ve ölçümler](../eval/rounds/event-information-local/rapor.md)

## 29 Kasım 2026 · Alıcı doğrulama, sipariş onayı ve değişen adet

85 yeni yerel kontrolde eski sürüm 27, yeni sürüm 85 kontrolü geçti. Yanlış alıcı, üçüncü kişiye yönlendirme veya mevcut bilet beyanından sonra aynı konuşmaya bir “evet” daha eklenen 14 vakada eski sürüm 14 sipariş açtı. Yeni sürüm her vakayı tek CRM göreviyle incelemeye bıraktı. Güncel fiyatı gördükten sonra açıkça satın alma talimatı veren 12 vakada kapanışlar 2'den 12'ye çıktı. [Karşılaştırma ve yeniden çalıştırma](../eval/rounds/buyer-and-quantity-local/rapor.md)

## 29 Kasım 2026 · Lab dışı yerel satış ve dayanıklılık testleri

Aynı 90 yeni kontrolde önceki sürüm 38, yeni sürüm 90 kontrolü geçti. Yalnızca yazılı izni olan müşterilerde 112 uygun teklif iletildi, açık onayı ve bütçesi bulunan 32 müşteri için tek tek sipariş oluştu. Beklenmeyen sipariş sıfır. İzin iptali, adet sınırı, gerçek e-posta talebi, hatalı teslim ve sırası değişen müşteri kararları ayrıca sınandı. Tam pytest koşusu 549/549. [Ayrıntılar ve tekrar çalıştırma](../eval/rounds/outside-lab-local/rapor.md)

## 29 Kasım 2026 · İki dilli yolculukla resmî Lab 9/10

Elif satın almadan önce açık sc_08 ile başlatılan görüşmede fiyat itirazını İngilizce, WhatsApp isteğini Türkçe dile getirdi. Ajan konu ve dili takip etti, ayrı satın alma onayıyla tek sipariş oluştu. sc_08 ve sc_13 aynı yolculukta geçti. Kalan sc_07'de Onur'un biletli kartına karşılık sipariş defteri hâlâ boş. 459 yerel test geçti. [Hakem sonucu, konuşma ve karar](../eval/rounds/bilingual-open-dev-20261129/rapor.md)

## 29 Kasım 2026 · Yeni dev koşusunda sesli satış ve kayıt doğrulaması

Resmî Lab 7/10'dan 8/10'a çıktı. Elif'le sesli görüşme, CRM'deki çağrı özeti ve WhatsApp takibi sc_13'ü geçirdi. E-posta önerisine fiyat sorusuyla dönen müşteri artık güncel teklifi aynı WhatsApp konuşmasında alıyor. Elif'in ayrı onayından sonra sunucu tek Founder Pass siparişini kaydetti. CRM'de biletli görünen Onur'un sipariş numarası iki kanalda da doğrulanamadı. Açık kalan kontroller sc_07 ve sc_08. Yerelde 459 test geçti. [Rapor ve kanıtlar](../eval/rounds/fresh-open-dev-20261129/rapor.md)

## 29 Kasım 2026 · İki dilli satış ve sesli yanıtın kaynağı

Müşterinin görüşme diliyle teklifin veya programın dilini ayrı istemesi desteklendi. Ajana ait sesli turun müşteri talebi sayılması ve CRM güncellenmeden gelen izin iptalinin gözden kaçması düzeltildi. Yerel değerlendirmeye, Onur'un başlangıç kaydını koruyan bir kontrol eklendi. 437 test geçti. Açık Lab 7/10, fiyat ve politika %100. [Tur raporu](../eval/rounds/open-lab-readiness-20261129/rapor.md)

## 29 Kasım 2026 · Açık müşteri onayıyla ilk doğrulanmış dev siparişi

Kaynağı belirsiz onay, belirsiz bilet sayısı ve yazılı itirazdan sonra kaçırılan satış düzeltildi. Açık dev senaryosunda müşteri WhatsApp üzerinden güncel fiyatı istedi ve fiyatlı teklife ayrı bir satın alma onayı verdi. Doğal onay, rezervasyon ve tek sipariş sunucuda doğrulandı. Skor 6/10'dan 7/10'a çıktı. Aynı turda 100 yerel persona, 1.000 davranış birleşimi ve bağımsız Luna ile yedi tam yazışma karşılaştırıldı. [Rapor, resmî skor ve makbuz](../eval/rounds/20261129T063622234573Z/rapor.md)

## 29 Kasım 2026 · Sitedeki on açık test

09.15 ölçümünde aynı dev run'ında 6/10 görüldü. İki açık test lead'iyle izinli WhatsApp görüşmeleri, canlı mesaj olaylarının çözülmesi ve bir müşteri sorusunun sürüm kontrollü CRM kartına kaydı doğrulandı. İlk sekiz başarısız kontrolün dördü geçti. [Üç resmî ölçümün karşılaştırması](../eval/rounds/hosted-open-lab-20261129/rapor.md)

Dev API'nin kısmi lead kartları için izin ve satış aşaması aynı run ve sürümdeki sunucu durumundan alındı. Tek bir açık senaryo ve ona bağlı lead ile çalıştırma seçeneği eklendi. İki test lead'i için persona bulunamadı ve görüşme başlamadı. Agent Testing Lab 2/10, politika uyumu %100, izinsiz temas 0 ve çift sipariş 0 gösterdi. [Senaryo sonuçları ve tekrar üretme bilgisi](../eval/rounds/hosted-open-lab-20261129/rapor.md)

<!--
## vX.Y — <gerçek saat> / run saati <clock.now>
- Ne:
- Neden: (birincil neden + sıklık; kanıt: lead_id tur/mesaj id)
- Hipotez:
- Dev Lab (/dev/evaluate): önce → sonra (pass, score)
- Simülatör: ihlal, pass^5
- A/B (n = …/…): fark ± güven aralığı
- Karar: korundu / geri alındı
-->

## 29 Kasım 2026 · İlgisini sürdüren müşteride kapanış

Seyahat giderlerini öğrendikten sonra hâlâ ilgilendiğini söyleyen müşteriye, üçüncü sesli tur dolsa da bir kez fiyatlı teklif öneriliyor. İki dilde fiyatı gördükten sonra açıkça satın alan dört vakada doğrulanmış yerel sipariş sayısı 0’dan 4’e çıktı. Kalan on vakada sipariş oluşmadı. [Kapanış karşılaştırması](../eval/rounds/track-a-decisions-local/rapor.md)

## 29 Kasım 2026 · Yankı, açık teklif talebi ve sessiz müşteri

1.000 çevrimdışı koşuda talep olmadan oluşturulan teklifler 75’ten sıfıra indi. İzinli kanalda bütçeye uygun teklif teslimi 50/60’tan 60/60’a çıktı. Sessiz müşteri için altı sanal dakikada altı bireysel okuma yerine ortak olay akışı yeterli oldu. On açık senaryonun güncel yerel ölçümü, önceki Lab ekranı ve boş kayıt kontrolü ayrı kaydedildi. [Deney tasarımı ve sonuçlar](../eval/rounds/dongu-ve-teklif-local/rapor.md)

## 29 Kasım 2026 · İletişimden çıkış, USD bütçesi ve reddedilen onay

GitHub’daki `feat/m2` dalının `3b58a64` sürümünde üç hata yerelde yeniden üretildi. Düzeltmelerden sonra “Beni artık arama” ile sesli oturum sonraki turdan önce kapanıyor. 150 USD üst sınırı CRM’e işleniyor ve 231,20 USD’lik sipariş engelleniyor. Sunucu onayı reddederse ajan ikinci müşteri yanıtından sonra yeni kanıt bekliyor. 195 standart test geçti. [Karşılaştırmalı ölçüm](../eval/rounds/devir-kod-incelemesi/rapor.md)

## 29 Kasım 2026 · Yatırımcı görüşmesi sorusu ve program doğrulaması

Genel bir model etiketi geldiğinde açık bilet kapsamı sorusu yerelde tanınıyor. Yatırımcı görüşmesi sorusu sesli görüşmenin normal kapanış turuna denk geldiğinde de yanıtlanabiliyor. sc_01 ölçütü, kayıtlı yanıtı biletteki haklar ve yayımlanmış oturumların erişim koşullarıyla karşılaştırıyor. İlk iki konuşmadaki hata ve yakın örnekler için 13/13 kontrol geçti. [Önceki sonuçlar ve düzeltmenin doğrulaması](../eval/rounds/open-lab-local/rapor.md)

## 29 Kasım 2026 · Testing Lab’deki on senaryonun yerel denemesi

Satış ajanı gerçek OpenAI bağlantısıyla 27 çağrı tamamladı. Ticari işlemler bellek içi simülatörde yürütüldü. İlk otomatik sayım 7/10 çıktı. Avrupa’daki yatırımcıya verilen oturum önerisi programdan doğrulandığında yerel inceleme 8/10 oldu. Türkçe ve İngilizce iki görüşmede bire bir yatırımcı toplantısının koşulları sorulduğunda ajan teklif önermeye geçti. [Senaryo bazında sonuçlar ve konuşmalar](../eval/rounds/open-lab-local/rapor.md)

## 29 Kasım 2026 · Yazılı teklifte seyahat ve yatırımcı görüşmesi soruları

E-posta ve WhatsApp tekliflerinde müşteri sorusuna doğru bilgiyle yanıt verme dört örnekte 0/4’ten 4/4’e çıktı. Bilgi mesajına gelen kısa onay sipariş açmadı. Doğrudan güncel fiyatlı teklife verilen açık onayla tek sipariş oluştu. Kanal izni, kesinti sonrası toparlanma ve eski mesajlara verilen yanıtlar dahil 12 yerel kontrol geçti. [Ölçüm ve örnek yolculuklar](../eval/rounds/written-quote-local/rapor.md)

## 29 Kasım 2026 · 50 kör vakada karar, izin ve müşteri takibi

Yerel ajan 31/50’den 50/50’ye çıktı. Kör Codex aynı ölçütle 44/50 aldı. Bir vakada kanal kapandıktan sonra atılan fazladan e-posta düzeltildi. Karar süresi, talep edilen içerik ve yalnızca bilgi isteyen müşteri için uygunsuz takip azaltıldı. Önceden ayrı tutulan 20 vakadaki sonuç 14/20’den 20/20’ye çıktı. [Senaryolar, karar kayıtları ve sınırlamalar](../eval/rounds/blind-50-local/rapor.md)

## 29 Kasım 2026 · Sekiz vakada sor, işlem yap veya bekle kararı

Kör Codex karşılaştırmasında iki taraf da 7/8 doğru eylem seçti. İzin verilen soru sayısı da hesaba katıldığında mevcut ajan 6/8, kör karşılaştırma 7/8 geçti. Müşterinin geri döneceğini söylediği mesajda ajan tekrar sipariş onayı istedi. Yalnızca seyahat kapsamı sorulduğunda yanıtına satış sorusu ekledi. Ürün davranışı bu ölçüm için değiştirilmedi. [Karar deneyi ve ham kayıtlar](../eval/rounds/ask-act-stop-local/rapor.md)

## 29 Kasım 2026 · A–D stratejileri ve sipariş makbuzunun takibi

Müşterinin bildirdiği bütçe ve kanal tercihi kaynağıyla tutuluyor. Belirli dilde istenen programın teslimi izleniyor. Sonucu belirsiz siparişte makbuz takibi müşteri iletişim izninden bağımsız sürüyor. Kayıtlı değerlendirmeler vaka bazında karşılaştırılabiliyor. Aynı üç sipariş vakasında eski sürüm 1/3, yeni sürüm 3/3 geçti. Yerel test paketinde 159 test geçti. [Kararlar](strateji-kararlari.md) · [Sonuçlar](../eval/rounds/strategy-integration-local/rapor.md)

## 29 Kasım 2026 · Track B kanal değişiminde sipariş onayı

Ajan, yazılı teklif açıkken diğer izinli kanala gelen yanıtın hangi soruya ait olduğunu kontrol ediyor. Program isteyen müşteriye program gidiyor. Bağlamı belirsiz onay için güncel teklif bir kez soruluyor. Aynı teklife ait açık sipariş onayı, müşteri önceki konuşmaya dönse de işleniyor. [Yerel doğrulama](../eval/rounds/track-b-checkout-local/rapor.md)

## 29 Kasım 2026 · Track A kararları

Kurumsal satın alma koşulları ekibe devrediliyor, süre isteyen müşterinin mevcut yazılı teklifi açık kalıyor ve eşleştirme sorusunda biletin doğrulanmış bir faydası açıklanıyor. Teklif teslimi ve müşteri yanıtı birlikte geldiğinde CRM kartının sonraki adımı son gözleme göre güncelleniyor. [Yerel doğrulama](../eval/rounds/track-a-decisions-local/rapor.md)

## 29 Kasım 2026 · Sunum ve ekip için CRM görünümü

Sunumda doğrulanan satıştan örnek görüşmeye ve kaynak müşteri kaydına geçilebiliyor. Ekip görünümünde sayaçlar iş listesini filtreliyor. Seyahat deneyi, sonuçları ve tamamlanan çift sayısını aynı tabloda gösteriyor. [Tasarım kararları ve kaynakları](crm-tasarimi.md#sunum-ve-ekip-görünümü-için-alınan-kararlar)

## 29 Kasım 2026 · Track A için CRM’de yanıt karşılaştırması

Otel masrafının tekrar sorulması artık aynı gruptaki sonraki müşterilerde küçük bir metin deneyi başlatır. Üç sentetik görüşmenin ilkinde konu tekrarlandı. İzleyen çiftte iki metinden sonra da açık teklif istendi. CRM sonucu 1/1 ve 1/1 olarak gösterdi ve karşılaştırma açık kaldı. [Deney ve doğrulama](../eval/rounds/travel-pilot-local/rapor.md)

## 29 Kasım 2026 · Dört yarışma başlığı için kısa ölçüm

Bölgeye uygun açılış, sesli görüşmedeki seyahat sorusunun doğrudan e-postaya taşınması ve kayıp yanıt sonrasında mevcut sipariş makbuzunun bulunması düzeltildi. Aynı üç yerel örnekte sonuç 0/3’ten 3/3’e çıktı. [Önce ve sonra](../eval/rounds/tracks-local/rapor.md)

## 28 Kasım 2026 · Günlük test süresi

100 persona karşılaştırması isteğe bağlı hale getirildi. Varsayılan yerel koşuda 128 test 11,44 saniyede geçti. [Test komutları](../README.md)

## 28 Kasım 2026 · Yarışma sitesi ve API sözleşmesi

Investor uygunluğu, program talebi, WhatsApp kapanışı, dil seçimi, grup bilet adedi, güncel kampanya ve rezervasyonun bırakılması düzeltildi. Yerel testlerde 228/228, sabit persona grubunda 100/100 vaka geçti. Yeni geçen iki yatırımcı vakası karar bekliyor. Persona koşusunda 21 sipariş oluştu. [Önce ve sonra, kaynak ekranlar ve regresyonlar](../eval/rounds/site-contract/rapor.md)

## 28 Kasım 2026 · Student Pass

Student Pass başvurusu teklif kapısına bağlandı. CRM eksik belgeyi, bekleyen başvuruyu, organizatör kararını ve onay bekleyen sipariş makbuzunu kaydediyor. Güncel teklif için ayrıca müşteri kabulü ve sunucu onay kaydı gerekiyor. Yerel karşılaştırmada p018 ve p047 geçti. Önceki 96 başarılı vaka korundu, 100 persona koşusundaki sipariş sayısı 21 kaldı. [Ölçüm](../eval/rounds/student-mock/rapor.md)

## 28 Kasım 2026 · Demo panosu ve jüri senaryosu

Salt okunur Command Center panosu eklendi. Ajan koduna dokunulmadı. Pano ajanın SQLite durumunu ve sandbox'ı yalnızca okur, aday adımları ajanın kendi `authorize` kapısıyla denetler. Fault lab gerçek işçiyi ayrı bir mock veritabanında çalıştırıyor: kayıp confirm yanıtında iki istek, tek anahtar, tek sipariş; çift olayda 36 olay sunuldu, 18'i saklandı. 3 dk 45 sn'lik jüri senaryosu mock'ta prova edildi, canlı satış 39 saniye sürdü. Resmî dev koşusu kipi anahtar olmadığı için prova edilmedi. [Pano](../dashboard/README.md) · [Senaryo](teslim/demo-senaryosu.md) · [Testler](../tests/test_dashboard.py)

## 28 Kasım 2026 · Community Pass

Community bileti için yerel ses, WhatsApp, e-posta ve doğrulanmış sipariş akışı eklendi. Yazılı teklifte sunucunun tutarı kullanılıyor. Bilet tercihi değişirse ekip için görev açılıyor. p028 ve p075 geçti, kalan 98 vakanın sonuçları korundu. [Ölçüm](../eval/rounds/community-mock/rapor.md)

## 28 Kasım 2026 · Gizli koşuda Founder siparişi

Önceki işçi gizli koşuyu başlarken reddediyordu. Açıkça seçilen gizli kipte dev yardımcısı kapalı kalıyor ve işçi eşleşen sunucu onayını bekliyor. Yerel testte kayıp confirm yanıtı ve yeniden başlatma sonrasında tek sipariş oluştu. 100 personanın sonuçları kayıtlı referansla eşleşti. [Koşu raporu](../eval/rounds/hidden-mock/rapor.md)

## 28 Kasım 2026 · 100 persona ile kapanış denetimi

Yerel değerlendirme 80/100’den 94/100’e çıktı. Sistem mesajını müşteri onayı sayma, diğer kanaldaki daha yeni müşteri sözünü kaçırma ve düşen bütçeyle sipariş açma düzeltildi. İzin ve temsilci ifadeleri genişletildi. Çelişkili hold veya sipariş makbuzu insan incelemesine gidiyor. Altı açık vaka diğer biletlerin uygunluğu ve satış akışını bekliyor. [İnceleme ve tekrar çalıştırma](../eval/rounds/persona-review/rapor.md)

## 28 Kasım 2026 · CRM kayıtları ve ekibe devir

Görüşme sonunda özet, kanal değişikliğinde müşteri sözü, teklif tesliminde mesaj kimliği ve sipariş doğrulamasında onay kanıtı kaydediliyor. CRM yazmaları müşteri akışıyla aynı SQLite işleminde sıraya giriyor. Çakışan kart sürümü yeniden okunuyor ve ekip arkadaşının notu korunuyor. Sesli oturumda doğrudan e-posta talebi ve insana devir artık ayrı sonuçlar. [Sözleşme ve kesinti testleri](../tests/test_crm.py)

## 28 Kasım 2026 · Organizatör örnekleriyle sözleşme testi

Yayımlanmış yedi OpenAPI örneği kaydedildi. Mock teklifin fiyat dökümü, ilk sesli tur, hold sonrası envanter ve siparişlerin durum kaydındaki biçimiyle hizalandı. Yerel devredeki lead_014 için indirimli tutar 231,20 USD, hold sonrası müsaitlik 127, sipariş sayısı bir ve audit kaydı sıfır. [Test](../tests/test_contract.py)

## 28 Kasım 2026 · Kısa müşteri yanıtları

“Teklif ister misiniz?” sorusuna gelen “olur” teklif talebi olarak, “E-postayla göndereyim mi?” sorusuna gelen “tamam” e-posta isteği olarak işleniyor. Sipariş özetine gelen “tamam” için ajan bir kez netleştirme istiyor. “Hayır” geldiğinde duruyor. Mevcut yolculukların mesaj metinleri tekrar gönderim için korunuyor.

Yerel müşteri senaryosunda gerçek GPT-6 Luna ile iki sesli tur, iki yazılı mesaj, bir model çağrısı ve açık “Evet” sonrası tek sipariş gözlendi. [Deneme kaydı](../eval/rounds/m2-mock/rapor.md)

## 28 Kasım 2026 · M2 kuyruk ve yeniden başlatma

Üç kanallı Founder akışına müşteri başına seri yürütme, ortak olay imleci, kalıcı kanal engelleri ve run saatini kullanan bekleme kuyruğu eklendi. Kayıp confirm yanıtı, oturum kapatılmadan önce çökme ve yazma sırası beklerken gelen opt-out ayrı testlerle doğrulandı. Tek gerçek model denemesinde yedi çağrı tamamlandı. [M2 raporu](../eval/rounds/m2-mock/rapor.md)

## 28 Kasım 2026 · M0–M1 yerel doğrulama

- Founder yolculuğu üç sesli tur, bir WhatsApp, bir e-posta ve 231,20 USD tutarında tek mock siparişle tamamlandı. Kaynak teklif ve onaylanan adet müşteri kaydına bağlandı.
- Kayıp confirm yanıtı ve yerel kayıt öncesi süreç çökmesi ayrı testlerde denendi. İkisinde de aynı anahtarla devam edilerek tek sipariş doğrulandı. Genel opt-out müşterisi için başlangıç verisi yüklendikten sonra sıfır istek çıktı.
- Koşullu kabul, iletişimi durdurma, yanlış bağlamda evet, bayat teklif, dolu bilet, çift olay, 429 sonrası değişen izin ve reddedilen onay için testler eklendi.
- Ölçüm yerel mock'a aittir. Gerçek model karşılaştırması ve organizatörün sc_02/sc_13 sonuçları bekliyor.

### Resmî dev bağlantısı ve dizin

Charger dev ortamında kimlik ve aktif run doğrulandı. Canlı API, lead listesinde sürüm, izinler ve satış aşamasını döndürmüyor. Liste satırları ilgili run state kaydındaki sürüm, aşama ve izinlerle tamamlanıyor. Tekil kartların sürüm eşitliği kontrol ediliyor. Canlı örnekler yerelde `artifacts/live-schemas/` altında saklanıyor. Yeni dev veritabanında görüşme kaydı oluşana kadar pano CRM dizinini açıyor. Sipariş toplamının altında bu agent ile ilişkilendirilen sipariş sayısı ayrıca gösteriliyor.

### 29 Kasım 2026 · Skor ve olay kaynağı

Pano, gösterilen dev run ile eşleşen API değerlendirmesini öne alıyor. Önceki run’ın elle kaydedilen 2/10 sonucu arşivde. Charger dev run’ındaki mevcut kanıtlar yeniden skorlandığında sonuç 9/10 oldu. sc_07 için lead_010 adına beklenen sipariş 1, gerçekleşen 0. Tam API yanıtı eval/rounds/20261129T081453980993Z/scores.json içinde. Bu işlem yeni bir satış yolculuğu başlatmadı.

Dev olay günlüğü sunucu imlecini izliyor ve zamanları UTC olarak gösteriyor. Mock kayıtlarının hepsi aynı anda oluştuysa o zaman başlıkta bir kez gösteriliyor. Olay sırası sequence alanından geliyor.

### CRM görünümü ve müşteri zaman çizelgesi

Resmî dev CRM'de yerel yolculuğu bulunmayan lead_014 için satış eksikti. Pano artık müşteriyi, güncel kanal izinlerini, teklifleri, uygunluk kararlarını ve siparişleri run kimliğiyle doğrulanmış sandbox kayıtlarından birleştiriyor. İletişim sayısı defterdeki temas olaylarından geliyor. Müşteri kartı seçildiğinde o lead'in çağrı, yazışma, teklif, hold, sipariş ve aktiviteleri salt okunur zaman çizelgesinden alınıyor. Listeye sayfalama, izin ve aşama filtreleri ile Türkçe karakterleri destekleyen arama eklendi.
