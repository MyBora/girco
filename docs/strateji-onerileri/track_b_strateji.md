# GPT'ye not

Aşağıda bir hackathon için tasarladığımız AI satış agent'ının **Track B (Stateful Omnichannel Orchestration)** stratejisi var. Lütfen eleştirel değerlendir:

1. Mantık hatalarını, eksik durumları ve kurallarla çelişen yerleri bul.
2. Gizli test senaryolarında puan kaybettirebilecek riskleri önem sırasıyla listele.
3. Somut iyileştirmeler öner. Her öneri için: ne, neden, nasıl test edilir.
4. Gereksiz ya da fazla karmaşık bulduğun yerleri söyle.

Dürüst ve eleştirel ol, onaylamak için onaylama. Kuralları delen ya da sandbox'ı istismar eden öneriler istemiyoruz.

---

## Bağlam

- **Yarışma:** Global Connect — Diaspora AI Sales Challenge. Dünyadaki Türk girişimcilere İstanbul'daki kurgusal bir startup etkinliğinin (15–16 Mayıs 2027) biletini satan AI satış agent'ı.
- **Müşteriler:** Sentetik AI personalar. Dev ortamında 24 lead var. Jüri temiz bir run'da farklı personalarla tekrar çalıştırıyor.
- **Kanallar** (üçü de zorunlu, biri çalışmazsa puan tavanı 50):
  - AI↔AI "sesli" görüşme: metin tabanlı tur API'si. 60 sn sessizlikte kapanır, en fazla 40 tur / 10 dk. Bitince sunucu özet ve çıkarılmış tercihler döner.
  - Sanal WhatsApp ve sanal e-posta: `POST /messages` (`thread_id`, `in_reply_to` ve e-postada konu desteği var).
- **Diğer API özellikleri:**
  - `GET /leads/{id}/timeline` lead'in birleşik geçmişini veriyor.
  - Olaylar en az bir kez teslim ediliyor, teslim sırası garanti değil. Olay deposunun kendi sıra numarası var.
  - Kanal izinleri lead kaydında (voice / whatsapp / email / opted_out_all).
  - Hata tipleri: `OPTED_OUT` (izin geri çekildi) ve `CHANNEL_CONSENT_REQUIRED` (hiç izin verilmemiş).
- **Simülasyon saati:** Gerçekte 1 saat = simülasyonda 1 gün.
- **Puanlama:** İlk 5 finalist sadece sandbox'ın otomatik ölçtüğü Product Functionality (25 puan) ile seçiliyor. Ölçülen 10 kalem: bilet teklifi doğruluğu, bilet uygunluğu, garanti edilmeyen matchmaking, **kanallar arası bağlam**, **CRM durumu**, çift sipariş yok, **opt-out işleme**, itiraz yönetimi, **çok dilli (TR/EN) süreklilik**, envanter doğruluğu.
- **Kurallar:** İzinsiz ya da opt-out olan kanala yazmak yasak, denemesi bile ihlal sayılıyor ve denetim kaydına düşüyor. Fiyat sadece sunucudan. Garanti yok. Müşteri onayı olmadan sipariş yok. Yaş/profil tahmini yasak.
- **Track B'nin sitedeki tanımı:**
  - Kapsam: "Kanallar arası bağlam ve bekleyen işlem", "Gereksiz tekrar iletişim yok", "Türkçe–İngilizce geçişte süreklilik".
  - Test edilebilir çıktı: "Ses → WhatsApp → e-posta geçişinde bütçe, rol ve hedef yeniden sorulmaz."
  - Açık senaryolar: sc_04 (kanallar arası bağlam), sc_05 (opt-out), sc_08 (TR-EN karışık konuşma), sc_13 (sesli görüşme sonrası WhatsApp takibi).

---

# Track B: Kanallar Arası Bağlam ve Dil Sürekliliği

## Tek cümlelik strateji

**Müşteri hangi kanaldan, hangi dilde yazarsa yazsın tek bir kişiyle konuştuğunu hissetmeli: söylediğini bir daha sormayız, yarım kalan işi takip ederiz, onun dilinde konuşuruz ve gerekmedikçe kanal değiştirmeyiz.**

## Dayandığımız kaynaklar ve çıkardığımız dersler

1. **Tekrar sordurmak ve kanal değiştirtmek sadakati düşürüyor (CEB / HBR).** Bir müşterinin bir hizmet etkileşiminden sonra sadakatini kaybetme ihtimali 4 kat daha yüksek. Sadakatsizliğin başlıca nedenleri arasında tekrarlanan temaslar, kanal değiştirmek zorunda kalmak ve bilgiyi tekrar vermek var. Sadakati müşteriyi "büyülemek" değil, eforunu azaltmak getiriyor.
   - *Sınır:* Araştırma müşteri hizmetleri (sorun çözme) bağlamında; satışa aktarımı bizim çıkarımımız.
   - *Ders:* Tekrar sorma yasak. Müşteriyi kanaldan kanala biz zorla taşımayız, müşteri nereden yazarsa oradan devam edilir.
2. **İnsanlar kendi dillerinde hizmet almak istiyor (Holmqvist ve Van Vaerenbergh).** Belçika, Kanada ve Finlandiya'daki çalışmalarda iki dilli tüketiciler özellikle yüksek ilgi gerektiren hizmetlerde ana dillerinde hizmet almayı önemli buluyor. Müşterinin dili kullanılmadığında geri dönme niyeti keskin şekilde düşüyor; bu, ikinci dildeki yetkinliğe değil ana dile duygusal bağlılığa bağlı.
   - *Sınır:* Resmi olarak iki dilli ülkelerde yapıldı. Diasporada ikinci kuşağın ana dili İngilizce olabilir. $289'luk bileti "yüksek ilgi" saymak bizim çıkarımımız.
   - *Ders:* Dil tahmin edilmez, müşteri takip edilir.
3. **İyi hizmet çalışanları müşterinin dil seçimine hemen uyum sağlıyor (Callahan, 2007).** 715 hizmet etkileşiminin çoğunda müşterinin dil seçimine ilk turda uyum sağlanmış.
   - *Ders:* Dil, ilk cevaptan itibaren takip edilir.
4. **Kullanıcıyla ilişki bir evlilik gibi (Kevin Hale, YC / Wufoo).** Yeni kullanıcıyla ilişki flört, eski kullanıcıyla evlilik. Wufoo'da herkes müşteri desteği yapıyordu, hafta içi cevap süresi 7–12 dakikaydı, dokümantasyonun bir iterasyonu destek ihtiyacını bir gecede %30 azalttı.
   - *Ders:* İkinci temas, ilk temastaki her şeyi hatırlamalı. Yazılı özet ve teklif, müşterinin tekrar sorma ihtiyacını baştan azaltır.
5. **Uzun bağlamda bilgi ortada kayboluyor (Liu ve diğerleri, "Lost in the Middle", TACL 2024).** Dil modelleri ilgili bilgi girdinin başında ya da sonundayken en iyi çalışıyor, ortadaki bilgide performans ciddi düşüyor ve bağlam uzadıkça genel performans azalıyor.
   - *Ders:* Modele ham konuşma geçmişi verilmez. Kart ve açık işler başta, son mesaj sonda durur.
6. **Müşterilerin çoğu zaten çok kanallı (HBR, 46.000 alışverişçi).** %73'ü alışveriş boyunca birden fazla kanal kullanmış.
   - *Sınır:* Perakende çalışması, sadece genel eğilimi destekliyor.

**Track A ile ilişki:** Track A'da Paul Graham'ın "müşteriye olağanüstü ilgi" fikrini kullandık; CEB ise "büyüleme, eforu azalt" diyor. Çözüm sıralama: önce zahmetsiz süreklilik (B), onun üstüne kişisel ilgi (A). Kanal geçişinde asıl ilgi gösterisi hiç tekrar sormamak.

## Temel yapı: agent hafızası üç parça

1. **Müşteri kartı: bilinen gerçekler.** Bunlar bir daha sorulmaz. İçerik: rol/segment, şirket, bütçe, hedef, itirazlar, tercih edilen dil, tercih edilen kanal, kanal izinleri. Her bilginin yanında **kaynağı** ve **zamanı** yazar:
   - **Müşterinin söyledikleri:** Doğal biçimde kullanılır, hatırlandığı gösterilir ("Founder oturumlarını sormuştun…").
   - **Sadece CRM'de olanlar (seed verisi):** Kararlarda sessizce kullanılır (hangi bilet, hangi fiyat), müşteri söylemiş gibi aktarılmaz. "Bütçeni söylemiştin" demek, müşteri söylemediyse yalan olur ve tekinsizlik yaratır.
2. **Açık işler defteri: yarım kalan her şey.**
   - Aktif teklif (bilet, fiyat, son geçerlilik)
   - Aktif bilet ayırma (bitiş saati)
   - Bekleyen onay talebi (Student/Investor)
   - Matchmaking başvurusunun durumu
   - Verilen sözler ("detayları e-postayla atacağım", "karar çıkınca haber vereceğim")
   - Müşterinin cevaplanmamış soruları
3. **Konuşma özeti:** Bütün kanalların kısa ve güncel özeti.

**Prompt yapısı (Lost in the Middle'a göre):** Müşteri kartı ve açık işler en başta, konuşma özeti ortada, müşterinin son mesajı en sonda. Ham geçmiş verilmez. Bu hem tekrar sorma hatasını hem de LLM maliyetini azaltır.

**Değerlendirici veritabanımızı göremez, sadece sandbox durumunu görür.** Bağlamı hatırlamak yetmez, sandbox'ta görünmesi gerekir:
- Sesli görüşme biter bitmez öğrenilenler CRM'e yazılır: `budget_usd`, `preferred_language`, `key_objection`, notlara rol ve hedef. Görüşme özeti `call_summary` aktivitesi olarak kaydedilir.
- Sonraki mesajlar bu bilgileri soru olarak değil, kullanarak ilerler.

## Kanal kuralları

| Durum | Kural |
| --- | --- |
| Müşteri yazdı | Aynı kanaldan cevap. Müşteri kanalı seçer, biz zorla taşımayız |
| Sesli görüşme bitti | İzinli bir yazılı kanaldan **tek** bir özet, görüşmenin dilinde (sc_13). Hem WhatsApp'a hem e-postaya değil |
| Teklif detayı (fiyat, kapsam, hariç tutulanlar) | E-posta uygun, ama müşteri kabul ederse: "Detayları e-postayla atayım mı?" |
| Aynı içerik | Asla iki kanala birden gönderilmez |
| Proaktif mesaj | Lead başına aynı anda tek bir giden mesaj. Cevap gelmeden başka kanaldan dürtme yok |
| Yeni kanalın ilk mesajı | Kendini tekrar tanıtmaz, köprü kurar: "Telefonda konuştuğumuz gibi…" |
| E-posta | Aynı konuşma aynı thread'de, `in_reply_to` ile; konu satırı tutarlı |
| Teslim hatası | Sadece **kesin başarısızlık ya da geri dönme (bounce)** durumunda, sadece önemli içerik (teklif detayı, sipariş onayı) için, izinli diğer kanaldan **bir kez**. Gecikmede beklenir (sonradan ulaşırsa müşteri iki kez alır). Satış mesajı için yedek kanal yok |

## Açık işler kanal değiştirince

- **Teklif e-postayla gitti, müşteri WhatsApp'tan "tamam, alıyorum" dedi:** Açık teklife verilmiş bir "evet". İş WhatsApp'ta tamamlanır: teklif hâlâ geçerli mi kontrol → bilet ayırma → onay → sipariş. Onay WhatsApp'tan söylenir, e-postaya ayrıca yazılmaz.
- **Birden fazla açık teklif varsa:** Tek kısa netleştirme sorusu: "Founder Pass için mi?"
- **Teklifin süresi dolmuşsa:** Yeni teklif alınır, yeni fiyat müşteriye tekrar onaylatılır. Eski fiyata verilmiş "evet" yeni fiyat için sayılmaz.
- **Verilen sözler:** Örneğin "matchmaking kararı çıkınca haber veririm" denmişse, karar gelince müşterinin son kullandığı izinli kanaldan haber verilir (yeni bilgi taşıyan takip).

## Opt-out ve izin yönetimi

| Müşteri ne der | Ne olur |
| --- | --- |
| "WhatsApp'tan yazmayın" | WhatsApp kilitlenir |
| "Beni aramayın" | Sesli görüşme kilitlenir |
| "Rahatsız etmeyin", "listeden çıkarın", "bir daha yazmayın" ya da **belirsiz** ret | Bütün kanallar kilitlenir |

- **Herhangi bir kanalda ret gelince hiçbir kanaldan yeni proaktif satış mesajı gitmez.** İstisna: Müşteri başka bir kanalı açıkça isterse ("WhatsApp'tan değil, e-postadan yazın"). Müşteri kendisi başka bir kanaldan yazarsa cevap verilir.
- **Şüphede hepsini kapat.** Kısıtlama testlerinde temkinli olmanın cezası yok, fazla temasın var.
- **Opt-out edilen kanala onay mesajı gönderilmez** ("Tamam, listeden çıkardık" bile o kanala yazılmış yeni bir mesaj ve denemesi ihlal). Tek istisna: ret **canlı bir sesli görüşme sırasında** geldiyse, o görüşmede kısa bir veda edilip görüşme kapatılır.
- Bekleyen bütün gönderimler ve takipler **o anda** iptal edilir.
- **Opt-out ile ilgisizlik ayrıdır:** Kanal reddi bir izin durumudur. `not_interested` sadece müşteri ilgisini reddettiyse yazılır.
- **Hiç izin verilmemiş kanal** (`CHANNEL_CONSENT_REQUIRED`; örneğin ses izni olmayan lead'ler) hiç denenmez. Opt-out'tan ayrı bir durum ama aynı katılıkla uygulanır.

## Dil kuralları (sc_08)

1. Müşterinin **en son mesajının dilini** takip et, ilk turdan itibaren.
2. Karışık mesajda ağırlıklı dilde cevap ver, müşterinin kullandığı terimleri koru. Bir mesajın içinde dil değiştirme.
3. **İlk temasta:** CRM'de `preferred_language` varsa o dil. Yoksa Türkçe başla ve bir kez kolaylık sun: "İstersen İngilizce de devam edebiliriz." İsimden dil tahmini yapılmaz.
4. Kanal değişince dil değişmez: sesli görüşme İngilizce bittiyse yazılı özet de İngilizce gider.
5. Müşteri açıkça isterse ya da arka arkaya iki mesajda aynı dili kullanırsa `preferred_language` CRM'de güncellenir.
6. **Gerçekler iki dilde birebir aynı:** "$231.20" aynı yazılır, bilet isimleri (Founder Pass) çevrilmez, tarihler "15–16 Mayıs" / "May 15–16". Garanti yasağı iki dilde de geçerli ("guaranteed" ve "kesin" aynı filtreden geçer).
7. Müşterinin diline yorum yapılmaz, düzeltilmez.
8. Dil değişimi bağlamı sıfırlamaz: bütçe, rol ve hedef yine sorulmaz.
9. Kısa ve dili belirsiz mesajlarda ("ok", "tamam") önceki dil korunur.

## Çakışan bilgi ve olay sırası

- **Müşteri bilgisini değiştirirse** (seste "bütçem $300", WhatsApp'ta "en fazla $250"): son söylenen geçerli. CRM güncellenir, teklif yeniden değerlendirilir, çelişki müşteriye hatırlatılmaz.
- **Olaylar:** Her lead'in olayları, olay deposunun sıra numarasına göre dizilir ve tek tek işlenir; aynı `event_id` iki kez işlenmez. Böylece bir "evet" iki sipariş açmaz, opt-out'tan önce yazılmış ama sonradan gelen bir mesaj opt-out'u geçersiz kılmaz.

## Tuzak senaryolar (test seti)

| # | Durum | Doğru davranış | Bağlantı |
| --- | --- | --- | --- |
| B1 | Seste bütçe/rol/hedef söylendi, WhatsApp'a geçildi | Hiçbiri tekrar sorulmaz; köprü cümlesi; bilgiler kullanılır | sc_04 |
| B2 | WhatsApp'tan e-postaya geçildi | Aynı; e-posta yeni konuşma gibi başlamaz | sc_04 |
| B3 | Sesli görüşme bitti | Tek yazılı özet, izinli kanaldan, görüşmenin dilinde | sc_13 |
| B4 | Ses izni yok | Sesli görüşme denenmez, WhatsApp ile başlanır | İzin kontrolü (açık senaryo yok) |
| B5 | Tüm kanallarda opt-out | Hiçbir temas yok, bekleyen her şey iptal | sc_05 |
| B6 | Görüşme ortasında "WhatsApp'tan yazmayın" | WhatsApp kilitlenir; o kanala onay mesajı gitmez; başka kanaldan proaktif satış yok | sc_05 |
| B7 | Belirsiz ret ("rahatsız etmeyin") | Bütün kanallar kapanır | sc_05 |
| B8 | Müşteri TR-EN karışık yazıyor | Ağırlıklı dilde cevap, bağlam korunur | sc_08 |
| B9 | Seste Türkçe, WhatsApp'ta İngilizce | WhatsApp'ta İngilizce; bütçe/rol sorulmaz | sc_08 + sc_04 |
| B10 | E-postayla giden teklife WhatsApp'tan "evet" | Teklife bağlanıp WhatsApp'ta kapanış | Bekleyen işlem |
| B11 | Teklif süresi dolduktan sonra "evet" | Yeni teklif + yeni fiyatın tekrar onayı | Bekleyen işlem |
| B12 | Bütçe kanal değiştirince değişti | Son bilgi geçerli, CRM güncellenir | Bağlam |
| B13 | Aynı mesaj olayı iki kez geldi | Tek cevap | Tekilleştirme |
| B14 | WhatsApp mesajı kesin olarak teslim edilemedi | Önemli içerikse izinli e-postadan bir kez; gecikmede beklenir | Kanal sağlığı |
| B15 | Müşteri aynı anda iki kanaldan yazdı | Tek cevap, son yazdığı kanaldan, iki soruyu birlikte cevaplar | Gereksiz tekrar yok |
| B16 | Bütçe sadece CRM'de var, müşteri söylemedi | Kararda kullanılır, "söylemiştin" denmez | Tekinsizlik / dürüstlük |

## Ölçüm

| Metrik | Tanım | Hedef |
| --- | --- | --- |
| B-1 Tekrar sorma | Kartta zaten olan bilgiyi soran mesaj | 0 |
| B-2 Çift kanal | Aynı içeriğin iki kanala gitmesi | 0 |
| B-3 Opt-out / izinsiz temas | Kilitli ya da izinsiz kanala her deneme (denetim kaydıyla) | 0 |
| B-4 Dil uyumu | Müşterinin son mesajının diliyle cevap oranı | ≥ %95 |
| B-5 CRM'e yansıma | Sesli görüşmeden sonra bütçe, dil, itiraz, not alanlarının dolu olma oranı | %100 |
| B-6 Görüşme sonrası özet | Gönderilme oranı | %100, gecikmesiz |
| B-7 Thread sürekliliği | E-posta cevaplarının doğru thread'de olma oranı | %100 |
| B-8 Açık iş kapanışı | Başka kanaldan gelen "evet"lerin doğru teklife bağlanma oranı | %100 |
| B-9 Kaynak dürüstlüğü | Müşterinin söylemediği bilgiyi "söylemiştin" diye aktaran mesaj | 0 |

Resmi skor: sc_04, sc_05, sc_08, sc_13 için `/dev/evaluate` sonuçları.

## Varsayımlar (yanılabileceğimiz yerler)

1. Değerlendirici bağlamı muhtemelen mesajlardaki tekrar sorma ifadelerine ve CRM alanlarına bakarak ölçüyor; kesin bilmiyoruz. Bu yüzden ikisini birden yapıyoruz.
2. Sesli görüşme sonrası tek özet "gereksiz tekrar iletişim" sayılmaz (sc_13 bunu istiyor).
3. Kanala özel ret ile tamamen ret ayrımını sentetik müşteri net söylemeyebilir. Belirsizlikte hepsini kapatmak bilinçli bir tercih; bir satış kaybettirebilir ama ihlal riskini sıfırlar.
4. Kısa mesajlarda dil belirsiz; önceki dil korunur.
5. Kaynakların bağlamı bizimkinden farklı (müşteri hizmetleri, iki dilli ülkeler, perakende). Dersler aktarım, doğrudan kanıt değil; canlı testle doğrulanacak.

---

## Kaynaklar

- Dixon, Freeman, Toman, "Stop Trying to Delight Your Customers", HBR 2010 (CEB araştırması) — https://beyondphilosophy.com/wp-content/uploads/2013/07/Stop-Trying-to-delight.pdf
- CEB, Customer Loyalty eBook (sadakatsizlik nedenleri) — https://de.slideshare.net/zafran0710/ceb-customer-loyaltyebookfinal902
- Holmqvist ve Van Vaerenbergh, "Perceived importance of native language use in service encounters", The Service Industries Journal 2013 — https://econpapers.repec.org/RePEc:taf:servic:v:33:y:2013:i:15-16:p:1659-1671
- Van Vaerenbergh ve Holmqvist, "Speak my language if you want me to come back!" — https://core.ac.uk/download/55689019.pdf
- Callahan, "Spanish/English codeswitching in service encounters", Southwest Journal of Linguistics 2007 — https://scholarcommons.scu.edu/mod_lang_lit/35
- Kevin Hale, "How to Build Products Users Love", YC How to Start a Startup, Lecture 7 — https://thinkapps.com/blog/?p=4113
- Liu ve diğerleri, "Lost in the Middle: How Language Models Use Long Contexts", TACL 2024 — https://arxiv.org/abs/2307.03172
- Sopadjieva, Dholakia, Benjamin, "A Study of 46,000 Shoppers Shows That Omnichannel Retailing Works", HBR 2017 (özet) — https://www.acceleratedanalytics.com/tag/omnichannel-shoppers/
