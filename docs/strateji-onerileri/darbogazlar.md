# GPT'ye not

Aşağıda bir hackathon için tasarladığımız AI satış agent'ının **bütün darboğazları, kısıtları ve çözülmemiş soruları** var. Stratejiyi (Track A, B, C) ayrı dosyalarda gönderdik. Bu dosya, emin olmadığımız ya da çözemediğimiz her şeyin listesi.

Senden istediklerimiz:

1. Her darboğaz için bir çözüm öner. Çözüm yoksa "bu yönetilir, çözülmez" de ve en iyi yönetme şeklini yaz.
2. Bizim "şu anki kararımız"ı yanlış bulduğun yerleri gerekçesiyle söyle.
3. Önceliklendirmemize katılıyor musun? Kalan ~11 saatte hangi 5 darboğaza odaklanmalıyız?
4. Gözümüzden kaçan darboğazları ekle.

Dürüst ve eleştirel ol, onaylamak için onaylama. Kuralları delen ya da sandbox'ı istismar eden çözümler istemiyoruz: müşteri AI'ına prompt injection yok, gizli run'da sadece dev ortamına ait araçlar yok, başka takımlara ya da admin uçlarına dokunmak yok.

---

## Kısa bağlam

- **Yarışma:** Global Connect — Diaspora AI Sales Challenge. AI agent, kurgusal bir İstanbul startup etkinliğinin (15–16 Mayıs 2027) biletini sentetik Türk diaspora personalarına satıyor.
- **Kanallar:** AI↔AI metin tabanlı "sesli" görüşme, sanal WhatsApp, sanal e-posta. Üçü de zorunlu; biri çalışmazsa puan tavanı 50.
- **Süre:** 28 Kasım 18:00'de başladı, 21 saat sürüyor, 29 Kasım 15:00'te bitiyor. **Bu dosya yazılırken kalan süre ~11 saat.**
- **Simülasyon saati:** Gerçekte 1 saat = simülasyonda 1 gün.
- **Puanlama:**
  - İlk 5 finalist sadece sandbox'ın otomatik ölçtüğü **Product Functionality (25 puan)** ile seçiliyor. Ölçülen kalemler: bilet teklifi doğruluğu, bilet uygunluğu, garanti edilmeyen matchmaking, kanallar arası bağlam, CRM durumu, çift sipariş yok, opt-out işleme, itiraz yönetimi, çok dilli süreklilik, envanter doğruluğu.
  - Sitedeki başarı tanımı: "doğru bilet ve fiyat, geçerli hold veya sipariş, doğru takip ya da doğru insan devri".
  - Kalan 75 puanı jüri veriyor: AI uygulaması 20, teknik derinlik 15 (kendi eval seti ve önce/sonra deneyi dahil), fizibilite 10 (bilinen sınırlamaların dürüstçe yazılması dahil), gerçek dünya etkisi 10 ("insana devrin doğru yerde yapılması" dahil), inovasyon 8, ölçeklenebilirlik 7, canlı demo 5.
- **Senaryolar:** 10 açık + 6 gizli. Jüri temiz bir run'da farklı personalarla tekrar çalıştırıyor. Testing Lab'e göre hiçbir şey yapmayan bir agent yalnızca kısıtlama senaryolarını geçiyor, görev senaryoları iş istiyor.
- **Sipariş akışı:** `POST /quotes` → `POST /ticket-holds` (15 dk) → `POST /orders/confirm` (quote + hold + **kayıtlı müşteri onayı**). Student ve Investor biletlerinde önce uygunluk onayı gerekiyor.
- **Ekip:** 3 kişi. Kodu bir ekip arkadaşı yazıyor; stratejiyi Claude ile ayrı çalışıyoruz. LLM bütçesi: OpenAI $14.

---

## Öncelik özeti

| Öncelik | # | Darboğaz | Nasıl çözülür |
| --- | --- | --- | --- |
| 🔴 Kritik | A1 | Strateji henüz gerçek API'de hiç test edilmedi | Kod çalışınca ilk test listesi (aşağıda) |
| 🔴 Kritik | A2 | Gizli run'da müşteri onayının nasıl kaydedildiği bilinmiyor | Organizatör + dev run testi |
| 🔴 Kritik | A3 | Müşteri AI'ı canlı mı, bilinmiyor | İlk `/simulations/start` |
| 🔴 Kritik | A4 | Kalan süre ~11 saat, Track D hiç başlamadı | Önceliklendirme |
| 🔴 Kritik | A5 | Sesli kanal sınırları (60 sn, 40 tur) + LLM gecikmesi; kanal düşerse tavan 50 | Ölçüm + şablon |
| 🟠 Yüksek | B1 | Ayırma süresi gerçek saatle mi, run saatiyle mi işliyor (37 sn olabilir) | Dev run testi |
| 🟠 Yüksek | B3 | Aynı lead'de bilinçli ikinci sipariş "çift sipariş" sayılıyor mu | Dev run testi |
| 🟠 Yüksek | B9 | İnsana devri değerlendirici nereden görüyor | Organizatör + audit/state |
| 🟠 Yüksek | C1 | Simülasyonda organizatör cevap vermiyor; devredilen satış ölü kalıyor | Karar |
| 🟠 Yüksek | D1 | $14 LLM bütçesi | Mimari |
| 🟠 Yüksek | D2 | Agent bir ekip üyesinin bilgisayarında çalışmak zorunda | Operasyon |
| 🟠 Yüksek | E9 | Aşırı temkin görev senaryolarında puan kaybettirebilir | Karar + eval |
| 🟠 Yüksek | E11 | Evet/opt-out sınıflandırması LLM'e bağlı | Mimari + eval |
| 🟡 Orta | diğerleri | Aşağıda | — |

---

## A. Bizi tamamen durdurabilecekler

### A1. Strateji henüz gerçek API'de hiç test edilmedi
- **Durum:** Track A, B ve C stratejileri zihinsel persona simülasyonuyla test edildi, gerçek bir koşu yapılmadı. Claude'un çalışma ortamı sandbox'a erişemiyor; API anahtarı ve kod ekip arkadaşında. Stratejinin koda ne kadar yansıdığı da henüz kontrol edilmedi.
- **Neden önemli:** Bütün belirsizlikler (A2, A3, B1–B9) ancak gerçek çağrılarla çözülüyor. Strateji ile kod arasında kopukluk riski var.
- **Şu anki kararımız:** Kod çalışır çalışmaz aşağıdaki "İlk test listesi" koşulacak.
- **GPT'ye soru:** Strateji ile kod arasındaki uyumu az zamanla nasıl doğrularız? (Ör. stratejideki her kural için bir test mi?)

### A2. Gizli run'da müşteri onayı nasıl kaydediliyor?
- **Durum:** `/orders/confirm` bir `approval_id` istiyor; yoksa `422 GUEST_CONFIRMATION_MISSING` dönüyor. Dev ortamında `/dev/customer-approval` var, ama gizli run'da 404 dönüyor ve "dev_helper" diye işaretleniyor. Gerçek akışta onayın nasıl oluştuğunu bilmiyoruz: müşteri konuşmada "evet" deyince sunucu mu kaydediyor, hangi olayla, `approval_id` nereden geliyor? Organizatöre soruldu, henüz cevap yok.
- **Neden önemli:** Bu çözülmezse gizli run'da **hiçbir sipariş onaylanamaz**. Track C'nin tamamı buna bağlı.
- **Test planı:** Dev run'da oturum aç → teklif ver → müşteri "evet" desin → `/events` ve `/leads/{id}/timeline`'da onay olayı var mı bak → `/orders/confirm`'u approval_id olmadan dene ve hatayı oku.
- **GPT'ye soru:** Mekanizma bulunamazsa en iyi geri dönüş planı ne? Sipariş onaylanamıyorsa geçerli bir ayırma ve doğru CRM durumu yeterli puan getirir mi?

### A3. Müşteri AI'ı canlı mı?
- **Durum:** Sitede "Concept Demo · Mock Data · No Live AI" ve "gerçek LLM ve ses API'leri sonraki faza ait" yazıyor; başlıkta ise "canlı API". Ekip arkadaşımız şu an canlı olmadığını söyledi.
- **Neden önemli:** Personalar cevap vermiyorsa konuşma akışları, itiraz yönetimi ve dil geçişi test edilemez. Track D'nin önce/sonra deneyi de kendi test personalarımıza dayanmak zorunda kalır.
- **GPT'ye soru:** Müşteri AI'ı canlı değilken satış davranışını nasıl test ederiz? Kendi sahte persona simülatörümüzü yazmak mantıklı mı, maliyeti ne?

### A4. Kalan süre ~11 saat ve Track D başlamadı
- **Durum:** A, B ve C stratejileri hazır, D (kendi eval seti ve önce/sonra deneyi) başlamadı. Kod durumu tam bilinmiyor. Gece çalışıyoruz.
- **Neden önemli:** Teknik Derinlik (15 puan) açıkça "kendi değerlendirme seti ve önce/sonra deneyi" istiyor. Teslimde ayrıca tek sayfalık teknik not, bilinen sınırlamalar ve Testing Lab'de en az bir ölçümlü koşu gerekiyor.
- **GPT'ye soru:** 11 saatte gerçekçi olarak neyi bitirebiliriz, neyi bırakmalıyız? Hangi sıra puanı en çok artırır?

### A5. Sesli kanalın sınırları
- **Durum:** 60 sn sessizlikte oturum kapanıyor; en fazla 40 tur / 10 dk; lead başına tek oturum. Her turda LLM çağrısı gecikme ekliyor. Rezervasyon zinciri (teklif → ayırma → onay) bu sürelere sığmalı.
- **Neden önemli:** Bir kanal çalışmazsa puan tavanı 50.
- **Şu anki kararımız:** Rezervasyon yolu LLM'siz ve şablonlu. Görüşme rezervasyon sırasında koparsa sonuç yazılı kanaldan bildiriliyor.
- **GPT'ye soru:** Sesli turda LLM gecikmesini düşürmenin pratik yolları neler? Görüşmeyi kapatmayan ama bekleme süresi doldurmayan bir "ara cevap" kalıbı gerekli mi?

---

## B. Bilinmeyen sandbox davranışları (dev run'da test edilebilir)

| # | Soru | Neden önemli | Nasıl test edilir |
| --- | --- | --- | --- |
| B1 | 15 dk ayırma süresi gerçek saatle mi, run saatiyle mi işliyor? Run saatiyle ve 24 kat hızlıysa gerçekte ~37,5 saniye. | "Önce evet, sonra ayırma, hemen onay" zinciri bu kadar sürede bitmeli. | Ayırma cevabındaki `expires_at`'i `/runs/current` clock.now ile karşılaştır |
| B2 | Run saati gerçekten 24 kat hızlı mı? | Takip zamanlaması ve zamanlayıcı buna bağlı | clock.now'u iki kez, arada bekleyerek oku |
| B3 | Aynı lead'de **bilinçli** ikinci sipariş "çift sipariş" sayılıyor mu? | Arkadaş bileti ve karışık bilet tipli grup bu cevaba bağlı | Dev run'da aynı lead'e iki ayrı sipariş aç, `/dev/evaluate` ve `/audit`'e bak |
| B4 | EARLY20 kişi başı bir kez geçerli. Miktar 3 olan teklifte üçüne mi uygulanıyor, birine mi? | 3 kişilik grup fiyatı: $693.60 mı, $809.20 mı | Miktar 3 + EARLY20 ile teklif al |
| B5 | Bırakılan ayırmalar ve iptal edilen siparişler envanter doğruluğunda nasıl sayılıyor? | Telafi (saga) adımlarının puana etkisi | Ayırma aç, bırak; sipariş aç, iptal et; `/runs/{id}/state`'e bak |
| B6 | Sandbox gerçekten başarısız istekleri idempotency için saklamıyor mu? (Dokümandan okuduk.) | sc_07 ve kayıp cevap toparlama buna dayanıyor | `/dev/faults` ile onay cevabını kaybettir, aynı anahtarla tekrar dene |
| B7 | Rate limit değerleri neler? | 24+ lead'de 429 / TEAM_BUSY yönetimi | `X-RateLimit-*` başlıklarını logla |
| B8 | Eşleştirme (matchmaking) başvurusu için önce bilet şart mı? | Satış sırası ve "başvuru" vaadi | Biletsiz lead için başvuru dene |
| B9 | **İnsana devri değerlendirici nereden görüyor?** Ayrı bir devir uç noktası yok. CRM'deki `next_action`, `follow_up_task` aktivitesi ya da notlar mı? | Başarı tanımında "doğru insan devri" var; yanlış alana yazarsak puan görünmeyebilir | Organizatöre sor + `/runs/{id}/state`'te hangi alanların göründüğüne bak |
| B10 | Sandbox gönderim saatini puanlıyor mu? | Zamanlayıcıya zaman harcamaya değer mi | Organizatöre sor; `/dev/evaluate` çıktısında zaman kontrolü var mı bak |

---

## C. Simülasyonun yapısından gelen kısıtlar (çözülmez, yönetilir)

### C1. Organizatör simülasyonda cevap vermiyor
- **Durum:** Bazı konuları organizatöre devrediyoruz: influencer ya da ek indirim talebi, ödeme sorusu, onaydan sonra ek bilet, 10'dan fazla bilet. Sandbox'ta bu "devir" bir CRM görevinden ibaret ve cevap hiç gelmiyor. (Uygunluk talepleri ayrı: onları simüle organizatör saniyeler içinde karara bağlıyor.)
- **Neden önemli:** "Organizatörü bekleyeyim" diyen müşteri hiç satışa dönmeyebilir.
- **Şu anki kararımız:** Devir mesajında satış yolunu açık tutuyoruz: "Talebini ilettim. Şu an geçerli en iyi fiyat $X, bu fiyatla hemen ilerleyebiliriz." Seçim müşteride, baskı yok.
- **GPT'ye soru:** Satışı kaçırmadan ve sahte bir söz vermeden devri daha iyi nasıl yaparız? "Ekibimiz dönecek" sözü, gerçekte kimse dönmeyecekken dürüst mü?

### C2. Gizli run'da farklı personalar var
- **Durum:** Dev ortamında 24 lead var, ama jüri farklı personalarla çalıştırıyor ("1.000 personaya göre kur"). Lead kimlikleri koda gömülemez.
- **GPT'ye soru:** Kuralların 24 lead'e aşırı uymasını nasıl önleriz? Test personası çeşitliliğini nasıl seçmeliyiz?

### C3. Lead verisi zayıf
- **Durum:** Sadece lead_014 (Elif) zengin detaylı. Diğerlerinde segment, bütçe, şehir ve tek bir itiraz var. Niyet skorları sentetik görünüyor (lead numarasıyla düzenli artıyor). Önceliklendirme ve kişiselleştirme için güvenilir sinyal az.
- **GPT'ye soru:** Zayıf veriyle lead önceliklendirmesi nasıl yapılmalı? Niyet skoru hiç kullanılmamalı mı?

### C4. Ödeme sistemi yok
- **Durum:** Siparişler hep "ücret alınmadı" (`not_charged`) durumunda. SSS ve politikalarda ödemeyle ilgili tek bilgi yok.
- **Şu anki kararımız:** Agent "ödendi" ya da "çekildi" demez, kart bilgisi almaz, soruyu devreder.
- **GPT'ye soru:** Yanlış bilgi vermeden ve müşteriyi boşta bırakmadan en iyi ödeme cevabı ne?

### C5. Müşteri beyanları doğrulanamaz
- **Durum:** "Influencer'ım", "öğrenciyim", "ABD'de yaşıyorum", "kodum var" beyanlarını doğrulayamıyoruz.
- **Şu anki kararımız:** Fiyat ve uygunluk sadece sunucudan gelir. Beyan CRM'e "müşteri beyanı" olarak yazılır, fiyatı değiştirmez. Öğrenci uygunluğunu organizatör onaylar.

### C6. Grup üyeleri CRM'de lead değil
- **Durum:** "Arkadaşım için de alayım" ya da "3 kişi geleceğiz" durumunda arkadaşlar ayrı lead değil. Kendi adlarına bilet ya da indirim alamıyorlar; her şey müşterinin lead'ine yazılıyor.
- **Ek sorun:** Karışık bilet tipli grup (biri Founder, ikisi Community) tek teklife sığmıyor, çünkü bir teklif tek bilet tipi alıyor. Bu da aynı lead'de iki sipariş demek, yani B3 riski.
- **Şu anki kararımız:** Aynı tip biletler tek teklif ve tek siparişle alınıyor. Onaydan sonraki ek bilet ve karışık gruplar B3 test edilene kadar insana devrediliyor.
- **GPT'ye soru:** Daha iyi bir yol var mı?

---

## D. Kaynak kısıtları

### D1. $14 LLM bütçesi
- **Durum:** Personalar, turlar ve gece boyu çalışma için çok kısıtlı. Gizli run'daki persona sayısı da bilinmiyor.
- **Şu anki kararımız:** Ucuz model kullanılıyor. LLM sadece sınıflandırma ve mesaj metni için çağrılıyor; fiyat, kural ve rezervasyon kodda. $9'da uyarı veriliyor, $13'te tamamen şablonlara geçiliyor. Tur sınırı var.
- **GPT'ye soru:** Kalite kaybı en az olacak şekilde nereden tasarruf ederiz? Hangi mesajlar tamamen şablon olabilir?

### D2. Agent bir ekip üyesinin bilgisayarında çalışıyor
- **Durum:** Bulut ortamımız sandbox'a erişemiyor, bu yüzden agent ekipten birinin makinesinde çalışmak zorunda. Bilgisayar uyursa ya da internet koparsa agent durur. Durum SQLite'ta tutuluyor ve yeniden başlatma güvenli olacak şekilde tasarlandı, ama duran agent olay kaçırır ve cevap gecikir.
- **GPT'ye soru:** 21 saatlik pencerede kesintisiz çalışmak için basit ve ucuz önlemler neler (uyku kapatma, otomatik yeniden başlatma, izleme)? Bulut sunucuya taşımaya değer mi?

### D3. En fazla 5 dev run
- **Durum:** Hata enjeksiyonu testleri, Track D'nin önce/sonra deneyi ve "her turda tek değişiklik" iterasyonları bu 5 run'ı paylaşıyor. Bir run'ın sıfırlanabildiğini biliyoruz (`/runs/{id}/reset`), ama sıfırlamanın sayıya etkisini bilmiyoruz.
- **GPT'ye soru:** Az run'la en çok ölçüm nasıl alınır?

### D4. Stratejiyle kod arasında kopukluk
- **Durum:** Stratejiyi kodu görmeden yazıyoruz. Bir somut tutarsızlık bulduk: zamanlayıcı kodunda takip arası **24 simülasyon saati**, Track A stratejisinde **12–20 saat**. Başka tutarsızlıklar da olabilir.
- **GPT'ye soru:** Strateji belgelerini koda aktarırken kontrol listesi nasıl olmalı?

---

## E. Strateji gerilimleri (karar verdik ama emin değiliz)

| # | Gerilim | Şu anki kararımız | GPT'ye soru |
| --- | --- | --- | --- |
| E1 | Belirsiz "evet" riski ↔ fazladan konuşma turu | Belirsizse tek cümlelik özet ve onay sorusu ("Founder Pass, $231.20. Onaylarsan biletini hemen senin adına ayırıyorum. Onaylıyor musun?"). Her karar anında en fazla bir kez. Bilet ve fiyat zaten açıksa sorulmaz. Ret sonrası müşteri kendisi dönerse tekrar sorulur. | Tur sayısını daha da azaltmanın güvenli yolu var mı? |
| E2 | Koltuğu boşa tutmamak ↔ "evet" ile ayırma arasında bilet tükenmesi | Önce açık "evet", sonra hemen ayırma ve onay | Tersi daha mı iyi? |
| E3 | Opt-out kapsamı: temkin ↔ satış fırsatı | Bir kanaldan ret gelince hiçbir kanaldan yeni proaktif satış gitmez, müşteri kendisi başka kanalı isterse o kanala geçilir. Belirsiz ret → bütün kanallar kilitlenir. | Değerlendirici kanal bazında mı bekliyor olabilir? Bu temkin görev senaryolarında puan kaybettirir mi? |
| E4 | Az devir (riskli otomatik işlem) ↔ çok devir (agent beceriksiz görünür, satış kaçar) | Devir sadece ödeme, onaydan sonra ek bilet, 10'dan fazla bilet, yetkisiz indirim/iş birliği, iade anlaşmazlığı ve insanla konuşma isteğinde | Liste doğru mu, eksik ya da fazla var mı? |
| E5 | Az takip (satış kaçar) ↔ çok takip (baskı, ihlal riski) | En fazla 1 takip, 12–20 simülasyon saati sonra, mutlaka yeni bilgiyle. Ret oranı artarsa 24+ saate dönülür. | Simülasyon saatinde doğru aralık ne? |
| E6 | Önce değer, fiyat sonra ↔ müşteri sorarsa hemen cevap | Müşteri fiyat sorarsa aynı mesajda sunucudan alınmış fiyat verilir. "Bakayım mı?" gibi izin soruları yasak. | — |
| E7 | Eşleştirme kontenjanını söylemek (dürüstlük) ↔ kıtlık baskısı | Kendiliğinden kontenjan sayısı ya da kıtlık söylenmez. Sorulursa "şu an başvuruya açık". | Sorulduğunda gerçek sayıyı söylemek daha dürüst olmaz mı? |
| E8 | Yetkisiz indirim yok ↔ satışın kapanması | Uydurma indirim yok. Geçerli en iyi fiyat aynı mesajda verilir, talep devredilir. | — |
| E9 | **"Emin değilsen yapma" ↔ görev senaryoları iş istiyor** | Kısıtlama testlerinde temkin bedava, ama görev senaryolarında (satış, takip, kanal geçişi) hiçbir şey yapmamak sıfır puan | Temkinin nerede durması gerektiği için bir kural önerebilir misin? |
| E10 | İsimden dil tahmini yasak ↔ personaların %55'i ABD'de | CRM'de tercih edilen dil yoksa Türkçe başla ve bir kez "İstersen İngilizce de devam edebiliriz" de. Müşterinin yazdığı dile geç. | İlk mesaj Türkçe olunca çok dilli süreklilik puanı riske girer mi? |
| E11 | **Evet/hayır/opt-out sınıflandırması LLM'e bağlı; ucuz model hata yapabilir** | Karar kodda, sınıflandırma LLM'de. Belirsiz ret → kilit. | Opt-out kaçırmak ihlal demek. Anahtar kelimeyle deterministik bir ön kontrol + LLM yeterli mi? Sınıflandırıcıyı nasıl ölçeriz? |

---

## Kod çalışır çalışmaz: ilk test listesi (dev run)

Bu testler A1, A2, A3 ve B1–B9'u yaklaşık 30–60 dakikada çözebilir:

1. `/runs/current` clock.now'u iki kez oku → run saatinin hızı (B2)
2. Bir sesli oturum başlat, bir tur at → müşteri AI'ı canlı mı (A3), tur başına gecikme ne (A5)
3. Teklif → müşteri "evet" → `/events` ve timeline'da onay olayı var mı → approval_id olmadan onay dene (A2)
4. Ayırma aç → `expires_at`'i clock.now ile karşılaştır (B1)
5. Miktar 3 + EARLY20 ile teklif al (B4)
6. Aynı lead'e bilinçli ikinci sipariş aç → `/dev/evaluate` ve `/audit` (B3)
7. Ayırmayı bırak, siparişi iptal et → `/runs/{id}/state` (B5)
8. `/dev/faults` ile onay cevabını kaybettir → aynı anahtarla tekrar dene → tek sipariş mi (B6)
9. Bütün cevaplarda `X-RateLimit-*` başlıklarını logla (B7)
10. Biletsiz lead için eşleştirme başvurusu dene (B8)
11. CRM'e devir görevi yaz → `/runs/{id}/state`'te görünüyor mu (B9)

## Organizatöre sorulacaklar (tek mesajda)

1. Gizli run'da müşteri onayı (`approval_id`) nasıl oluşuyor? (A2, en kritik)
2. İnsana devri değerlendirici hangi alandan okuyor? (B9)
3. Aynı lead'de bilinçli ikinci sipariş "çift sipariş" sayılır mı? (B3)
4. Ödeme sorusuna agent ne cevap vermeli? (C4)
5. Gönderim saati puanlanıyor mu? (B10)

---

## Not

Bu liste kendi notlarımızdan derlendi. Bazı "bildiklerimiz" dokümandan okunmuş çıkarımlar, gerçek API'de doğrulanmadı (özellikle B6). Bir maddeyi yanlış anladığımızı düşünüyorsan söyle.
