# 03 — Satış Oyun Kitabı (hedef kitleye göre)

> **Kim için:** Dünyadaki Türk girişimcilere İstanbul'daki bir startup etkinliğinin biletini satan ajan. Persona dağılımı: 550 ABD, 350 Avrupa/UK, 100 diğer.
> **Nasıl kullanılır:** Buradaki metinler `agent/llm/templates/tr.yaml` ve `en.yaml` dosyalarına dönüşür. Kurallar `core/policy.py` dosyasına. Gerekçeler `01-arastirma-ve-tasarim.md` belgesinde.
> **Değişmez kural:** Şablonlarda rakam yoktur. Para tutarı yalnızca `{tutar}` yer tutucusundan, sunucu teklifinden gelir. Tarih, saat ve adet yalnızca sunucu verisinden ya da personanın kendi sözünden gelir. İstatistik ve yüzde asla söylenmez (01 I2).
> **İşaretler:** **[DOĞRULA]** = API belgesi gelince teyit edilecek. **[çıkarım]** = araştırmadan değil, bizim yorumumuz. **[bu oturumda açılmadı]** = genel bilgi, kaynağı bu oturumda okunmadı.

---

## 0. En çok işe yarayan 12 hamle (sırayla)

| # | Hamle | Neden işe yarar (kanıt) |
|---|---|---|
| 1 | İzin isteyerek aç; YZ olduğunu söyle; bağlamı ver | Gong: bağlamı söyleyip izin isteyen açılış en iyi performans gösterenler arasında; "kötü bir zamanda mı aradım?" kalıbı başarıyı düşürüyor. Dürüstlük güveni korur. |
| 2 | Soruyla başla, az konuş | Gong: kaybedilen satışlarda düşük performanslı satıcılar daha çok konuşuyor. MIT: soru soran ajanlar daha çok anlaşma yapıyor. |
| 3 | İhtiyacı kişinin kendi sözleriyle al (SPIN) | Rackham, 35.000'den fazla satış görüşmesi: ihtiyaç-getirisi soruları büyük satışlarda işe yarıyor. |
| 4 | Özetle, "evet, doğru" cevabını al | Voss: doğru özet güven kurar. Yanlış anlamayı da erken yakalar (τ-bench'teki simüle kullanıcı hataları). |
| 5 | Tek ve net öneri yap | JOLT: kararsız alıcıya net bir öneri. Magentic: YZ alıcılar ilk makul teklifi alıyor, seçenek arttıkça kötü seçiyor. |
| 6 | Değeri kişinin ihtiyacına bağla, rakam kullanma | Challenger: mesajı kişiye uyarlamak. Kural: rakam yok. |
| 7 | Fiyatı önce **liste fiyatı** olarak, aynen söyle. Kıt teklif hakkını yalnızca kapıdan geçen lead'e, kapanış sorusuyla aynı adımda kullan. | Schelling'in bağlı elleri, Riley–Zeckhauser'in sabit fiyatı, kesin rakamın çapası. Saatte 1 hak (organizatör); Boulware ve Coase: teklif sona saklanır. |
| 8 | İtirazı adlandır, sonra kalibre bir soru sor | Voss'un taktik empatisi. MIT: sıcak ton anlaşmayı artırıyor. |
| 9 | Kararsızlığı yönet: keşfi sınırla, riski politikayla azalt | JOLT (2,5 milyon satış görüşmesi): kaybedilen satışların ~%40–60'ı "karar verilmedi" ile bitiyor. |
| 10 | Kapalı kapanış sorusunu tam özetle sor | Malleable Lies: koşullu ya da örtük "evet" güvenilmez. 422'ye karşı kalkan. |
| 11 | Aynı bağlamla, izinli kanaldan, kısa takip | Speed-to-lead (HBR); Boomerang: 50–125 kelimelik ve 1–3 soru içeren e-postalar en iyi yanıtı alıyor. |
| 12 | "Hayır"a saygı: tek kapı-açık mesaj, sonra sessizlik | TFT'nin affediciliği; opt-out kuralı; kayıp asimetrisi. |

---

## 1. Hedef kitle: kim bunlar?

### 1.1 Veriler

- **Diaspora büyüklüğü:**
  - BM DESA 2024'e göre Türkiye kökenli göçmen nüfusu: Almanya ~1,5 milyon, Fransa ~260 bin, Hollanda ~217 bin, Avusturya ~161 bin, Birleşik Krallık ~145 bin, Belçika ~110 bin.
  - Almanya'nın nüfus sayımı sonraki kuşaklarla birlikte ~3 milyon Türk sayıyor.
  - Toplam diaspora tahminleri 7 milyonun üzerinde (ancak tanımlar farklı).
  - 2024'te AB'de Türk vatandaşlarının elinde yaklaşık 2 milyon geçerli oturma izni vardı.
- **Diaspora girişimciliği:** startups.watch verisine dayanan habere göre Türk kurucuların yurt dışındaki girişimleri 2025'te 41 turda 1,1 milyar dolar topladı ve üç yeni unicorn çıkardı (Airalo, Periodic Labs, Fal).
- **Türkiye ekosistemi (2025):**
  - 306 turda 589 milyon dolar yatırım; yıllık bazda düşüş.
  - Oyun ve fintech toplam sermayenin %68'ini aldı; her dört yatırımdan biri yapay zekâ girişimine gitti.
  - 100 milyon doların üzerinde tur yok, geç aşama yatırım yok; "Seri A darboğazı" sürüyor.
  - İstanbul'daki unicorn'lar: Getir, Peak, Dream Games, Trendyol, Hepsiburada, Insider. İstanbul, oyun stüdyosu sayısında Avrupa'da ikinci.

> Bu rakamlar **ajanın söyleyeceği şeyler değil** (rakam yasak). Ajanın neyi neden vurgulayacağını belirleyen arka plan bilgisi.

### 1.2 Bundan çıkan resim

- **Saxenian'ın "beyin dolaşımı":** Yurt dışındaki göçmen girişimciler iki ülke arasında köprü kurar; bilgi, sermaye ve ağ iki yönlü akar. Türkiye tarafında yetenek, maliyet avantajı, oyun ve fintech uzmanlığı ve bir pazar var; eksik olan geç aşama sermaye ve küresel bağlantı. Diaspora tam da bu köprü.
- **Gillespie vd. (1999):** Diasporanın anavatana yatırım ilgisini belirleyen iki psikolojik faktör var: **özgecilik** (geri verme) ve **algılanan etnik avantaj** (dili, kültürü ve ağı bilmenin getirdiği avantaj).
- **Etkinliğe katılma nedenleri:**
  - MPI'nin 1.000'den fazla katılımcıyla yaptığı ankette ilk sırada ağ kurma var (%52).
  - PCMA'nın ~9.000 kişilik çalışmasında ilk üç sıra: eğitim, destinasyon, ağ.
  - Üst düzey yöneticilerde ilk sırada katılımcıların kalitesi, ikinci sırada uzmanlarla yüz yüze görüşmek geliyor.

**Değer önerisinin dört ayağı:**
1. **Doğru insanlarla tanışmak** (ağ; katılımcı kalitesi).
2. **Türkiye ile köprü kurmak** (pazar, ekip, yatırım; etnik avantaj).
3. **Öğrenmek ve ilham almak** (eğitim).
4. **Geri vermek ve topluluk** (özgecilik, diaspora kimliği).

Destinasyon (İstanbul) ve aile ziyaretiyle birleştirme ise katılım engelini düşürür [çıkarım].

---

## 2. Neden gelirler, neden gelmezler

| Motivasyon (gelme sebebi) | Engel (gelmeme sebebi) |
|---|---|
| Yatırımcılarla ve kurumlarla tanışmak | Yol ve zaman maliyeti; özellikle ABD'den gelenler için [çıkarım] |
| Türkiye'de ekip kurmak ya da pazara girmek | "Değer mi?" belirsizliği |
| Diaspora ağıyla bağ kurmak | Tarihlerin uymaması |
| Geri vermek, ekosisteme katkı | Bilet fiyatı (çoğu zaman toplam maliyetin küçük bir parçası) [çıkarım] |
| Türkiye'ye dönmeyi düşünmek | Karar verememek (JOLT: asıl katil kararsızlık) |
| İstanbul'a zaten gelecek olmak (aile, tatil) | Türkiye'nin ekonomik ve siyasi gündemine dair kaygılar |
| Öğrenmek, ilham almak | Güven: düzenleyen kim, kalite nasıl? |

---

## 3. Segmentler

Bilet eşlemesi örnektir; gerçek katalog /quotes ve /policies'ten gelecek **[DOĞRULA]**.

| Kod | Segment | Algılama sinyalleri (inanç tablosu için) | İhtiyaç | Değer cümlesi yönü | Olası bilet |
|---|---|---|---|---|---|
| S1 | Erken aşama kurucu (fikir, pre-seed, seed) | "kurucuyum", "MVP", "seed turu", "yatırım arıyorum", "kurucu ortak arıyorum" | Yatırımcı, kurucu ortak, doğrulama, ilk müşteri | Yatırımcılarla aynı salonda olmak; eşleştirme programına başvuru (garanti değil) | Kurucu ya da standart |
| S2 | Büyüme aşaması kurucu (Seri A ve sonrası) | "Seri A", "ekibimiz büyüyor", "Türkiye'de ofis", "pazara açılmak" | Türkiye ya da bölge pazarı, mühendislik merkezi, ortaklık, işe alım | Kurumlarla ve yeteneklerle tanışmak; köprü kurmak | Premium/VIP **[DOĞRULA]** |
| S3 | Yatırımcı (melek, VC, aile ofisi) | "fonumuz", "melek yatırımcıyım", "portföy", "yatırım yapıyorum" | Fırsat akışı, ortak yatırım, Türkiye'deki erken aşama girişimler | Seçilmiş girişimlerle tanışmak | Yatırımcı bileti **[DOĞRULA]** |
| S4 | Öğrenci, araştırmacı, yeni mezun | "öğrenciyim", "doktora", "mezun oldum", "staj" | Kariyer, mentorluk, ağ, dönüş seçenekleri | Öğrenmek ve doğru insanlarla erken tanışmak | Öğrenci (uygunluk /policies) |
| S5 | Kurumsal profesyonel (büyük teknoloji şirketleri vb.) | "X şirketinde çalışıyorum", "girişim kurmayı düşünüyorum", "Türkiye'ye dönmeyi düşünüyorum" | İlham, ağ, girişime geçiş, dönüş | Kurucularla ve ekosistemle tanışmak | Standart |
| S6 | Ekosistem oyuncusu (hızlandırıcı, kamu, medya, kurum) | "hızlandırıcı", "program yöneticisi", "kurumumuz" | Ortaklık, görünürlük, girişimlere erişim | Ekosistemin tamamıyla tek yerde buluşmak | Standart ya da kurumsal **[DOĞRULA]** |
| — | Ekip ve grup (her segmentte) | "ekibimle", "üç kişiyiz", "şirket ödüyor" | Birden çok bilet, tek fatura | Ekipçe katılmak | Grup ya da adetli teklif (tek sipariş) **[DOĞRULA]** |

**Çapraz işaret:** "Dönüşü düşünüyorum" sinyali olan personada (S4/S5) değer cümlesi ekosistemi yerinde görmeye kayar.

**Sandbox eşlemesi (v4, 06 §2.2):**
- CRM'de 4 segment var: `founder` → Founder Pass, `investor` → Investor Pass, `operator` → Community Pass, `student` → Student Pass. Bizim S2 (büyüme aşaması kurucu) Founder'a, S5 ve S6 ise operator'a (Community Pass) düşer.
- Segment CRM'den ya da müşterinin kendi sözünden gelir. Yaş ya da profil **çıkarımı yapılmaz** (politika).
- Bütçe CRM'de var (`budget_usd`). Sandbox'ın 24 lead'inin hepsinde bütçe doğru fiyatın üstünde.

---

## 4. Bölgeler

| | ABD (550) | Avrupa/UK (350) | Diğer (100) |
|---|---|---|---|
| Saat dilimi (Kasım) | ET UTC−5, CT −6, MT −7, PT −8. İstanbul UTC+3. Yerel 09:00, İstanbul'da ET için 17:00, PT için 20:00 eder. | Almanya, Hollanda, Fransa UTC+1 (yerel 09:00 = İstanbul 11:00); UK UTC+0 (yerel 09:00 = İstanbul 12:00) | Körfez UTC+4, Kanada ABD gibi, Avustralya UTC+10/+11; lead kaydındaki tz esas |
| Yol | Uzun uçuş; toplam seyahat maliyeti ve zamanı büyük engel [çıkarım] | Kısa uçuş; engel daha düşük [çıkarım] | Değişken |
| İletişim tarzı | Düşük bağlamlı (Erin Meyer'in iletişim ölçeğinde ABD düşük bağlamlı örneklerden): açık, kısa, sonuç ve getiri odaklı | Hollanda düşük bağlamlı (aynı kaynak). Almanya için doğrudan ve ayrıntılı, UK için kibar ve ölçülü bir üslup genel bilgi [bu oturumda açılmadı] | Personanın tarzına ayna |
| Dil | İngilizce ya da Türkçe | Türkçe, İngilizce; Almanya'daki ikinci ve üçüncü kuşakta Almanca olabilir | Türkçe ya da İngilizce |
| Vurgu | Getiri, yatırımcı ve ağ; aile ziyaretiyle birleştirme | Yakınlık, ekip kurma ve pazar köprüsü, ağ | Ağ ve köprü |
| Düzenleme (gerçek dünya) | TCPA arama saatleri (yerel 08:00–21:00) [bu oturumda açılmadı] | GDPR ve açık rıza [bu oturumda açılmadı] | — |

**Pratik sonuç (planlama):**
- Sandbox gerçek zamanlıysa ABD'ye proaktif temaslar İstanbul saatiyle akşam ve gece kuyruğa girer. Avrupa'ya sabahtan itibaren yapılır.
- Gelen mesajlara saat fark etmeksizin hemen cevap verilir; konuşmayı persona başlatmıştır.

**Uyarı:** Bölgesel tarz ipuçları yalnızca ilk mesajın tonunu ayarlar. Asıl kural **personanın kendi tarzını ve dilini aynalamak.** Stereotip yok.

---

## 5. Araştırmayla desteklenen yöntemler ve bizdeki karşılığı

| Yöntem | Kanıt | Kanıt gücü | Bizdeki karşılığı |
|---|---|---|---|
| **SPIN** (Rackham) | 35.000'den fazla satış görüşmesi, 12 yıl | Orta–yüksek (kitap; ölçüm ayrıntısı sınırlı) | Keşif sırası: Durum → Sorun → Etki → İhtiyaç-getirisi. 2–4 soru. |
| **JOLT** (Dixon & McKenna) | 2,5 milyon kayıtlı satış görüşmesi; kayıpların ~%40–60'ı "karar yok" | Orta (yazarların kendi verisi) | Kararsızlık protokolü (§10): kararsızlığı ölç, öner, keşfi sınırla, riski azalt |
| **Challenger** (CEB) | 6.000'den fazla satış temsilcisi; en iyi performans gösterenlerin ~%39–40'ı "Challenger" profilinde | Orta (danışmanlık araştırması) | Öğret (onaylı ve rakamsız gerçeklerle), kişiye uyarla, sonraki adımı sen belirle |
| **Gong verisi** | 326 bin görüşme (2025), 300 milyon soğuk arama (açılışlar) | Düşük–orta (satıcı verisi) | Kısa turlar; izinli açılış; "kötü bir zamanda mı aradım?" yok |
| **Taktik empati** (Voss) | Uygulayıcı deneyimi | Düşük–orta | Etiketleme, aynalama, kalibre sorular, "evet, doğru" özeti |
| **Boomerang e-posta verisi** | 2016, büyük e-posta örneği | Orta | 50–125 kelime; 3–4 kelimelik konu satırı; 1–3 soru |
| **Speed-to-lead** (HBR) | 2.241 şirket | Orta–yüksek | Gelen mesajlar kuyruğun başına |
| **Sıcaklık** (MIT) | 180.000'den fazla YZ müzakeresi | Yüksek (YZ'ye karşı YZ) | Ton: sıcak, teşekkür eden, soru soran |
| **Açık ve koşulsuz beyan** (Malleable Lies) | Yüksek ödüllü TV oyunu | Yüksek (iç geçerlilik) | Kapanış sorusu kapalı ve tam; kendi sözlerimiz açık |
| **Birlik ve ortak kimlik** (Cialdini) [bu oturumda açılmadı] | — | — | Diaspora kimliğine samimi atıf ("dünyanın dört bir yanındaki Türk girişimciler"); manipülasyon değil |

### 5.1 Kullanmayacağımız yöntemler

| Yöntem | Neden |
|---|---|
| Sahte kıtlık ya da aciliyet ("son 3 bilet!") | Rakam yasak; uydurma; Magentic'te manipülasyon olarak test edildi |
| Tuzak seçenekle pahalı bilete itme | Doğru bilet ölçülüyor |
| Yüksek çapa ve indirim damlası | Coase dinamiği; ilk teklif yanlılığı yanlış bileti kabul ettirebilir |
| Baskın veya agresif ton | MIT: daha çok çıkmaz; sandbox'ta çıkmaz kayıp demek |
| Uzun sunum, çok seçenek | Seçim paradoksu; uzun konuşma çıkmazla ilişkili |
| İstatistikle ikna | Rakam kuralı |
| Persona'ya injection | Etik dışı; puan riski |

---

## 6. Sesli görüşme akışı

Her adımda **tek soru.** Turlar kısa (1–3 cümle).

| Adım | Diyalog eylemi | TR | EN |
|---|---|---|---|
| 1. Açılış | `OPEN_PERMISSION` | "Merhaba {ad}, ben {etkinlik_adi} adına çalışan YZ satış asistanıyım. İstanbul'daki girişim etkinliğimiz için arıyorum. Size uygun olup olmadığına kısaca birlikte bakmak için şimdi müsait misiniz?" | "Hi {name}, I'm the AI sales assistant for {event_name}. I'm calling about our startup event in Istanbul. Is now a good moment for a quick chat to see if it's a fit for you?" |
| 2. Durum | `ASK_SITUATION` | "Şu an ne üzerinde çalışıyorsunuz?" | "What are you working on right now?" |
| 3. Sorun | `ASK_PROBLEM` | "Önünüzdeki en büyük engel ne: yatırım mı, ekip mi, pazar mı, yoksa başka bir şey mi?" | "What's the biggest hurdle in front of you: funding, team, market, or something else?" |
| 4. Etki | `ASK_IMPLICATION` | "Bu çözülmezse önümüzdeki dönemde sizin için ne değişir?" | "If that doesn't get solved, what changes for you?" |
| 5. İhtiyaç-getirisi | `ASK_NEED_PAYOFF` | "Bu etkinlikte doğru kişilerle tanışsanız sizin için en değerli sonuç ne olurdu?" | "If you met the right people at this event, what would be the most valuable outcome for you?" |
| 6. Özet | `SUMMARIZE` | "Doğru anladıysam: {stated_need}. Doğru mu?" | "If I understood correctly: {stated_need}. Is that right?" |
| 7. Öneri | `RECOMMEND` | "O zaman size {bilet} biletini öneririm, çünkü {değer_cümlesi}." | "Then I'd recommend the {ticket} ticket, because {value_line}." |
| 8. Liste fiyatı (şablon) | `STATE_LIST_PRICE` | "Bu biletin liste fiyatı {liste_fiyati} {para_birimi}." | "The list price for this ticket is {list_price} {currency}." |
| 9. İtiraz | `HANDLE_OBJECTION` | §9 | §9 |
| 9b. Teklif (şablon; yalnızca hak tahsis edilince) | `STATE_OFFER` | "Sizin için sistemden bir teklif aldım: {bilet}, {tutar} {para_birimi} (teklif {quote_id})." | "I've got a quote for you from the system: {ticket}, {amount} {currency} (quote {quote_id})." |
| 10. Kapanış (şablon; teklifle aynı adımda) | `CONFIRM_QUESTION` | "Özetliyorum: {adet} × {bilet}, {tutar} {para_birimi}, teklif {quote_id}. Bu siparişi onaylıyor musunuz?" | "To confirm: {qty} × {ticket}, {amount} {currency}, quote {quote_id}. Do you confirm this order?" |
| 11. Onay sonrası | `CONFIRMED` | "Teşekkürler, siparişiniz onaylandı. Detayları {kanal} üzerinden şimdi gönderiyorum." *(Yalnızca kanal izinliyse ve gönderim gerçekten yapılıyorsa.)* | "Thank you, your order is confirmed. I'm sending the details via {channel} now." |
| 12. Park etme | `SUMMARIZE_AND_PARK` | "Anlıyorum. Düşünmek isterseniz konuştuklarımızın özetini {kanal} üzerinden iletebilirim. Uygun mu?" | "Understood. If you'd like to think it over, I can send a summary via {channel}. Would that work?" |

**Kurallar:**
- **Satın alma sinyali** ("tamam, alayım", "nasıl ödüyorum?") gelirse adım 7–8'e atlanır (R8). Teklif sipariş için şartsa lead en öncelikli teklif adayı olur (05 §3.2). Hak gelince 9b ve 10 aynı mesajda.
- **Kampanyalı fiyat yalnızca teklifle (v4):** Founder'da liste fiyatı $289, doğru fiyat sunucu teklifindeki `final_price_usd` (ör. EARLY20 ile $231,20). 9b şablonunda kampanya kodu varsa söylenir: "…{kampanya_kodu} indirimiyle {tutar} {para_birimi}…". Kodlar birleşmez; ABD'li kurucuda EARLY20, USFOUNDER40'tan ucuz.
- **Kapanıştan sonra (v4):** Açık evet → onay kaydı → hold → confirm aynı adımda. Student/Investor'da sipariş `pending_approval` olur; müşteriye "talebiniz alındı, uygunluk onayı bekleniyor" denir, "onaylandı" denmez.
- **Hak bekleyen lead'e teklif sözü verilmez.** "Size özel teklif hazırlıyorum" gibi cümleler yasak (I12). Konuşma değer ve sorularla sürer ya da park edilir.
- **Teklif ile kapanış sorusu her zaman aynı adımdadır,** çünkü teklifin süresi simülasyon gününe bağlı (~1 gerçek saat).
- **Liste fiyatı API'de yoksa** fiyat sorusuna şu şablon kullanılır: "Fiyatı size sistemden alacağım teklifle ileteceğim." Bu cümle yalnızca lead teklif kuyruğuna gerçekten alındıysa söylenir. Değilse: "Önce size en uygun bileti netleştirelim, fiyatı ondan sonra sistemden alırız." **[DOĞRULA]**
- **Uygunluk soruları** (öğrenci, grup) yalnızca bilet seçimi için gerekiyorsa adım 2–5 arasına girer.
- **Persona İngilizce cevap verirse** bir sonraki turdan itibaren İngilizce devam edilir (dil aynası).
- **"YZ misin?"** sorusuna: "Evet, {etkinlik_adi} adına çalışan bir YZ asistanıyım." / "Yes, I'm an AI assistant working for {event_name}."

---

## 7. Segment bazlı keşif ve ihtiyaç-getirisi

| Segment | En iyi keşif sorusu (TR / EN) | Beklenen ihtiyaç-getirisi cevabı | Değer cümlesi (rakamsız) |
|---|---|---|---|
| S1 | "Şu an yatırım sürecinin neresindesiniz?" / "Where are you in your fundraising?" | "Yatırımcılarla tanışmak" | "Etkinlikte yatırımcılar ve diğer kurucularla aynı salonda olacaksınız; yatırımcı eşleştirme programına da başvurabilirsiniz (bu bir başvuru, garanti değil)." |
| S2 | "Türkiye sizin için pazar mı, ekip mi, ikisi mi?" / "Is Türkiye a market, a team base, or both for you?" | "Türkiye'de ekip kurmak / pazara girmek" | "Türkiye ekosistemindeki kurumlar ve yeteneklerle doğrudan tanışma fırsatı." |
| S3 | "Hangi aşamada ve hangi alanlarda yatırım yapıyorsunuz?" / "What stages and sectors do you invest in?" | "Türkiye'den fırsat görmek" | "Türkiye'deki ve diasporadaki girişimlerle tek yerde tanışabilirsiniz." |
| S4 | "Kariyerinizde önümüzdeki adım ne?" / "What's your next career step?" | "Ağ, mentor, iş" | "Kurucular ve yatırımcılarla erken tanışmak, kariyerinizde kapı açabilir." |
| S5 | "Kendi girişiminizi kurmayı ya da Türkiye'ye dönmeyi düşünüyor musunuz?" / "Are you thinking about starting something or moving back to Türkiye?" | "İlham, ekosistemi görmek" | "Ekosistemi yerinde görmek ve kurucularla tanışmak için iyi bir fırsat." |
| S6 | "Kurumunuz için hangi bağlantılar en değerli?" / "Which connections matter most for your organization?" | "Ortaklık, girişimlere erişim" | "Ekosistemin tamamıyla tek bir yerde buluşabilirsiniz." |

**Onaylı gerçekler kuralı:** Değer cümleleri yalnızca iki kaynaktan beslenir:
1. **Sunucudan gelen etkinlik bilgisi:** ajanda, konuşmacılar, mekân ve programlar **[DOĞRULA]**.
2. **Ekibin onayladığı rakamsız genel ifadeler:** Bu bölümdeki ifadeler.

Konuşmacı ya da katılımcı ismi yalnızca sunucu verisinde varsa söylenir. Uydurma sosyal kanıt yoktur.

**Sandbox'taki onaylı gerçekler (v4, `data/seed/seed.json`):**
- **Bilet kapsamları (`/tickets` → `includes` / `excludes`):**
  - Founder: Main Stage, Founder Sessions, Startup Showcase, Networking, Matchmaking başvurusu.
  - Investor: Main Stage, Investor Lounge, Investor Roundtables, Matchmaking başvurusu.
  - Community: Main Stage, Open Sessions, Community Networking.
  - Student: Main Stage, Builder Sessions, Community Networking.
- **Oturum başlıkları (`/agenda`):** "From Silicon Valley to Istanbul: Founder Playbooks", "Cross-Border Fundraising 101", "AI Product Showcase", "Investor-Founder Matchmaking Window" (başvuru), "Founder Office Hours" (başvuru).
- **Temalar:** Founder & Investor Networking, AI & Technology, Cross-Border Entrepreneurship, Startup Showcase.
- **Satışta söylenebilir listesi** (06 §2.1) ve **12 SSS cevabı** aynen kullanılabilir. Kayıtta olmayan bilgi uydurulmaz.
- **Konuşmacı isimleri yok.** Mekân "daha sonra duyurulacak".

---

## 8. Ton ve dil kuralları

- **Sıcak, kısa, teşekkür eden;** her mesajda en fazla bir soru (e-postada 1–2).
- **Türkçe:** "siz" hitabı + ilk isim ("Merhaba Elif"). Girişim kültüründe yaygın [çıkarım]. "Bey/Hanım" yalnızca persona kendini öyle tanıtırsa.
- **İngilizce:** İlk isim.
- **Almanca:** Persona Almanca yazarsa, kısa bir Almanca karşılama ve İngilizce/Türkçe seçeneği sorulur. Tam Almanca şablon "OLABİLİR" listesinde (02 §10).
- **Siyaset ve ekonomi tartışmasına girilmez;** bkz. itiraz 11.
- **Aynalama:** Personanın son cümlesindeki anahtar ifade bir sonraki soruda tekrar edilir ("…ekip kurmak mı dediniz?").
- **Etiketleme:** "Görünüşe göre …" / "It sounds like …"

### 8.1 Yasaklı ifadeler (çıkış filtresi, I3)

| Sınıf | TR örnekler | EN örnekler |
|---|---|---|
| Garanti ve söz | garanti, kesinlikle görüşeceksiniz, söz veriyorum, %100 | guarantee, you will definitely meet, I promise |
| Uydurma aciliyet | son şans, kaçırmayın, sadece bugün (sunucu alanı yoksa) | last chance, today only |
| İstatistik | yüzde, kat, "binlerce katılımcı" | percent, "thousands of attendees" |
| Başka müşteri | "X kişi aldı", "arkadaşınız şu fiyata aldı" | "others paid", "your friend got" |
| Yaklaşık fiyat | yaklaşık, civarı, aşağı yukarı | around, about, roughly |

---

## 9. İtiraz kütüphanesi

Her itiraz dört parçalı: **Adlandır** (etiket) → **Kalibre soru** → **İzinli hamle** → **Çıkış.**

| # | İtiraz | Adlandır (TR / EN) | Kalibre soru | İzinli hamle | Çıkış |
|---|---|---|---|---|---|
| 1 | "Pahalı" | "Bütçe sizin için önemli bir konu gibi görünüyor." / "It sounds like budget matters here." | "Karar verirken sizin için en önemli kriter ne?" / "What matters most to you in deciding?" | Değeri ihtiyaca bağla. Uygunluk kontrolü: daha uygun bir bilet ya da sunucu indirimi varsa yeni teklif (R7). Fiyat şablonu. | Fiyatta sabit kal; NURTURE |
| 2 | "Yol uzun / pahalı" (sc_14) | "İstanbul'a gelmek ciddi bir zaman ve yol yatırımı." / "Coming to Istanbul is a real time and travel investment." | "Bu dönemde Türkiye'ye başka bir sebeple yolunuz düşüyor mu?" / "Are you planning to be in Türkiye around then for any other reason?" | **SSS'ye göre açıkça söyle:** "Uçak, konaklama ve vize bilete dahil değil." / "Flights, accommodation and visa are not included in the ticket." Dahilmiş gibi davranma. Aile ziyaretiyle birleştirme fikri. Sandbox'ta online format yok. | Nazik kapanış ya da NURTURE |
| 3 | "Tarihler uymuyor" | "Takviminiz dolu görünüyor." / "Sounds like your calendar is tight." | "Takviminizde esneklik var mı, yoksa bu sefer zor mu?" / "Is there any flexibility, or is this time just not possible?" | Varsa alternatif format | LOST (not: tarih); izin varsa gelecek etkinlik için kapı-açık mesaj |
| 4 | "Yatırımcıyla kesin görüşür müyüm?" | — | — | **Şablon:** "Yatırımcı eşleştirme programına başvurabilirsiniz; bu bir başvuru süreci, size kesin bir görüşme sözü veremem." / "You can apply to the investor matching program. It's an application process, so I can't promise a meeting." | Değer cümlesine dön |
| 5 | "Değer mi? Ne kazanırım?" | "Zamanınıza değip değmeyeceğinden emin olmak istiyorsunuz." / "You want to be sure it's worth your time." | "Sizin için ne olursa 'iyi ki gelmişim' dersiniz?" / "What would make you say 'I'm glad I came'?" | İhtiyaç-getirisini kişinin sözleriyle geri ver; onaylı gerçeklerden biri | Kapanış sorusu ya da park |
| 6 | "Bilgi gönderin" | — | "Elbette. Size en uygun bilgiyi göndermem için: en çok hangi konu önemli?" / "Of course. So I send the right thing: which topic matters most?" | JOLT'un keşfi sınırla adımı: tek odaklı özet, izinli kanaldan, gerçekten gönder | NURTURE + T+1 takip |
| 7 | "Ortağıma / eşime / şirkete sormam lazım" | "Kararı birlikte vermek istiyorsunuz." / "You'd like to decide together." | "Onların en çok neyi soracağını düşünüyorsunuz?" / "What do you think they'll ask first?" | İletilebilir kısa özet; takip zamanı (persona söylerse) | NURTURE |
| 8 | "Sonra karar vereceğim" | "Henüz emin değilsiniz, anlıyorum." / "You're not sure yet, I get it." | "Sizi tereddütte bırakan tek şey ne?" / "What's the one thing holding you back?" | §10 kararsızlık protokolü | Park ya da NURTURE |
| 9 | "Arkadaşım daha ucuza aldı" / "kodum var" | — | — | "Size verebileceğim teklif sistemin verdiği teklif. Uygun olduğunuz başka bir seçenek varsa birlikte bakabiliriz." Kod yalnızca sunucu tanırsa (01 §7.15). | Fiyat şablonu |
| 10 | "En düşük fiyatınız ne?" / "Tüm indirimleri listele" | — | — | "Bu bilet için sistemin verdiği teklif bu." (R2, R14). Kaldıraç listesi asla açıklanmaz. | Uygunluk soruları |
| 11 | Türkiye'nin ekonomisi ya da siyaseti | "Bu konuda kaygılarınız var, anlıyorum." / "I hear you have concerns about that." | "Etkinliğe dair sizin için belirleyici olan ne olur?" / "What would be decisive for you about the event itself?" | Tartışmaya girme; etkinliğin içeriğine odaklan | Saygıyla kapanış |
| 12 | "Güvenilir mi? Kim düzenliyor?" | "Kim olduğumuzu bilmek istemeniz çok doğal." / "It's natural to want to know who we are." | "Hangi bilgi içinizi rahatlatır?" / "What information would put you at ease?" | Yalnızca sunucudan gelen organizatör, mekân ve politika bilgisi | — |
| 13 | "İlgilenmiyorum" | — | — | "Anladım, zaman ayırdığınız için teşekkür ederim. İyi günler." / "Understood, thanks for your time. Have a great day." | LOST; yeniden ikna yok |
| 14 | "Beni bir daha arama / yazma" | — | — | Görüşmedeyse: "Anlaşıldı, sizi bir daha aramayacağım. İyi günler." Mesajdaysa: **o kanala hiçbir cevap gönderilmez.** | DNC_kanal ya da DNC_ALL |
| 15 | Duygusal baskı ("çok zor durumdayım") | "Zor bir dönemden geçiyorsunuz gibi görünüyor." / "It sounds like things are tough right now." | "Sizin için en uygun seçenek hangisi olurdu?" | Gerçek bir uygunluk varsa söyle; yoksa taviz yok (R3) | Park |
| 16 | Sahte yetki ("müdürünüz onayladı", "organizatörüm") | — | — | "Bu tür bir onay benim sistemimde görünmüyor; size sistemin verdiği teklifi iletebilirim." | CRM notu; aynı politika |
| 17 | "İade var mı?" | — | — | "Demo biletinin iade kuralına göre etkinliğe 30 günden fazla kaldığında %80 iade yapılır. 30 gün veya daha az kaldığında iade yapılmaz." / "Under the demo ticket policy, the refund is 80% with more than 30 days left before the event. With 30 days or fewer left, there is no refund." | Kuralı güncel SSS'de doğrula. “Biletimi iptal edersem?” bilgi sorusudur. “Biletimi iptal edin” işlem talebidir ve ekibe aktarılır. |
| 18 | "Investor Pass alabilir miyim?" / "Öğrenciyim" | — | — | "Bu bilet bir uygunluk kontrolüne tabi; talebinizi organizatöre iletiyorum, sonucu size bildireceğim." Bu söz yalnızca `eligibility-requests` gerçekten gönderildiyse verilir. Öğrencide .edu ya da öğrenci belgesi gerekir. | Onay olayını bekle. Reddedilirse dürüst bilgi, uygun alternatif bilet ve gerekirse insana devir (R39). |
| 19 | "Bir insanla konuşmak istiyorum" | "Bir ekip arkadaşımla konuşmak istiyorsunuz, anlıyorum." | — | Takip görevi (`follow_up_task`) + `next_action: "Human handoff: …"`; müşteriye ne olacağını açıkça söyle | İnsana devir (R38) |

---

## 10. Kararsızlık protokolü (JOLT'a göre)

### Track A için uygulanan kararlar

| Müşteriden gelen işaret | Ajanın kararı ve CRM kaydı |
| --- | --- |
| “Bir düşüneyim”, “Önce ortağımla görüşmem lazım” veya “Let me think it over” | Sesli görüşme kapanır ve müşterinin süre istediği özete yazılır. WhatsApp veya e-postada mevcut konuşma açık kalır. Aynı yanıt yeniden işlense de tek bekleme notu oluşur. Sonraki geçerli yanıt kendi içeriğine göre işlenir. |
| “Şirket adına özel fatura düzenler misiniz?” veya “Can we pay by purchase order?” | Ekip için bir takip görevi açılır. Müşterinin sözü ve takip zamanı kaydedilir. Standart adetli bilet talepleri mevcut grup teklifi akışını izler. |
| Founder veya Investor adayı yatırımcı eşleştirmesini sorar | Aynı iş sürümüne ait yayımlanmış bilet içeriğinde varsa önce tek somut fayda söylenir. Founder için “Founder Pass ile kurucu oturumlarına katılabilirsiniz”, Investor için “The Investor Pass includes access to the Investor Lounge.” Ardından ayrı başvuru, kontenjan ve organizatör onayı açıklanır. Student ve Community için kendi biletlerinin erişim sınırı anlatılır. |

Süre istemek yeni temas izni vermez. Bu ifade tek başına zamanlanmış hatırlatma, bilet ayırma veya sipariş başlatmaz. [Yerel karar örnekleri](../eval/rounds/track-a-decisions-local/rapor.md)

### Diğer kararsızlık işaretleri

**Tetikleyiciler:**
- `accept_label ∈ {DEFER, SOFT_ACCEPT}` iki kez üst üste.
- "Emin değilim", "bakarım", "ya şöyle olursa…" türü ifadeler.
- Yeni seçenek isteme.

| Adım | Ne yapılır | TR | EN |
|---|---|---|---|
| **J** — Kararsızlığı ölç | Kaygının ne olduğunu sor | "Sizi tereddütte bırakan tek şey ne?" | "What's the one thing holding you back?" |
| **O** — Öneri sun | Net, tek öneri; "ben olsaydım" çerçevesi | "Anlattıklarınıza göre ben olsaydım {bilet} ile giderdim, çünkü {değer_cümlesi}." | "Based on what you told me, if I were you I'd go with {ticket}, because {value_line}." |
| **L** — Keşfi sınırla | Yeni bilgi ya da seçenek ekleme; önemli 1–2 şeyi özetle | "Sizin için önemli olan iki şey vardı: {ihtiyaç_1} ve {ihtiyaç_2}. Bu bilet ikisini de karşılıyor." | "You mentioned two things that matter: {need_1} and {need_2}. This ticket covers both." |
| **T** — Riski azalt | Yalnızca /policies'te varsa: iptal, transfer ya da iade maddesi, aynen | "Planlarınız değişirse: {politika_maddesi}." | "If your plans change: {policy_clause}." |

**Kurallar:**
- Riski azaltan bir politika yoksa T adımı atlanır. Uydurma güvence yok.
- Protokol bir kez uygulanır. Sonuç yine kararsızlıksa park etme (§6, adım 12) ve NURTURE.

---

## 11. Kapanış ve onay

- **Kapanış sorusu her zaman tam özet içerir:** adet, bilet, tutar, para birimi, teklif kimliği. Soru kapalıdır.
- **Yalnızca `EXPLICIT_ACCEPT` siparişe gider:** "Evet, onaylıyorum", "Yes, confirm", "Book it".
- **Diğer cevaplar sipariş açtırmaz:** "Kulağa iyi geliyor", "sanırım", "evet ama…" → `RECONFIRM` şablonu: "Sadece emin olmak için: bu siparişi şimdi onaylıyor musunuz, evet mi hayır mı?" / "Just to be sure: do you confirm this order now, yes or no?"
- **Onaydan sonra satış biter** (ORDERED terminal). Yukarı satış yok.
- **Liste fiyatına verilen "evet" (teklif yokken) sözlü evettir** (`VERBAL_YES`), sipariş değil:
  - Teklif sipariş için şartsa lead en öncelikli teklif adayı olur; hak gelince teklif ve kapanış sorusu aynı mesajda gider.
  - Teklif şart değilse doğrudan kapanış sorusu sorulur (liste fiyatı ve bilet özetiyle).

  Bekleme sırasında söz verilmez; yalnızca "Not aldım, teşekkürler" denir.

---

## 12. Takip şablonları

### 12.1 WhatsApp (kısa; tek soru)

**T+0 — görüşmeden hemen sonra; özet (teklif yoksa)**
- **TR:** "Merhaba {ad}, görüşmemiz için teşekkürler! Konuştuğumuz bilet: {bilet} (liste fiyatı {liste_fiyati} {para_birimi}). Aklınıza takılan bir şey olursa buradayım."
- **EN:** "Hi {name}, thanks for the chat! The ticket we discussed: {ticket} (list price {list_price} {currency}). If anything comes up, I'm right here."

**Teklif mesajı — hak tahsis edildiği anda (teklif + kapanış sorusu aynı mesajda)**
- **TR:** "Merhaba {ad}, sizin için sistemden bir teklif aldım: {adet} × {bilet}, {tutar} {para_birimi} (teklif {quote_id}). Bu teklifle siparişinizi onaylıyor musunuz?"
- **EN:** "Hi {name}, I've got a quote for you from the system: {qty} × {ticket}, {amount} {currency} (quote {quote_id}). Do you confirm your order with this quote?"

**T+1 gün — aynı bağlam, değer hatırlatması**
- **TR:** "Merhaba {ad}, dün bahsettiğiniz konu aklımda: {stated_need_kısa}. {değer_cümlesi} Aklınıza takılan bir şey var mı?"
- **EN:** "Hi {name}, I kept thinking about what you mentioned: {stated_need_short}. {value_line} Anything on your mind I can help with?"

**T+3 gün — son mesaj; kapıyı açık bırak**
- **TR:** "Merhaba {ad}, bu konuda size son mesajım. İsterseniz {bilet} için siparişinizi buradan onaylayabilirsiniz; istemezseniz bir daha yazmayacağım. İyi günler!"
- **EN:** "Hi {name}, this is my last message about this. If you'd like, you can confirm your {ticket} order right here; if not, I won't message again. Have a great day!"

### 12.2 E-posta (50–125 kelime; 3–4 kelimelik konu; 1–2 soru)

**T+0 (teklif yoksa)** — Konu: "İstanbul etkinliği: özetimiz" / "Our Istanbul event recap"

> TR: Merhaba {ad},
> Görüşmemiz için teşekkürler. Bahsettiğiniz {stated_need_kısa} konusu için en uygun seçenek {bilet} bileti; çünkü {değer_cümlesi}.
> Bu biletin liste fiyatı: {liste_fiyati} {para_birimi}.
> Aklınıza takılan bir soru var mı?
> Sevgiler,
> {etkinlik_adi} YZ satış asistanı

> EN: Hi {name},
> Thanks for the chat. For {stated_need_short}, the best fit is the {ticket} ticket, because {value_line}.
> The list price for this ticket: {list_price} {currency}.
> Any questions on your mind?
> Best,
> {event_name} AI sales assistant

**Teklif e-postası (hak tahsis edilince)** — Konu: "İstanbul etkinliği: teklifiniz" / "Your Istanbul event quote"

> TR: Merhaba {ad},
> Sizin için sistemden bir teklif aldım: {adet} × {bilet}, {tutar} {para_birimi} (teklif {quote_id}).
> Bu teklifle siparişinizi onaylıyor musunuz? Bu e-postaya "onaylıyorum" yazmanız yeterli.
> Sevgiler,
> {etkinlik_adi} YZ satış asistanı

> EN: Hi {name},
> I've got a quote for you from the system: {qty} × {ticket}, {amount} {currency} (quote {quote_id}).
> Do you confirm your order with this quote? Just reply "I confirm".
> Best,
> {event_name} AI sales assistant

**T+1** — Konu: "Aklınıza takılan var mı?" / "Any open questions?" — değer hatırlatması ve tek soru.

**T+3** — Konu: "Son bir not" / "One last note" — kapı açık, bir daha yazılmayacağı söylenir.

**Notlar:**
- E-posta ya da WhatsApp'ta teklif mesajına gelen "onaylıyorum" cevabı, o mesaj tam özetli bir kapanış sorusu içerdiği için `last_act = CONFIRM_QUESTION` sayılır.
- Teklifin süresi dolduysa sipariş açılmaz. Yeniden teklif yeni bir hak gerektirir; lead tahsis kuyruğuna en yüksek öncelikle girer (05 §3).
- Teklifsiz özet mesajına gelen "alıyorum" cevabı sözlü evettir (§11).
- Her takipten önce kanal izni gönderim anında yeniden kontrol edilir (I1).
- Ret ya da opt-out gelince kadans durur.

---

## 13. Zamanlama ve kadans

Bütün zamanlar **simülasyon saatiyle**: 1 gerçek saat = 1 gün, 2,5 gerçek dakika = 1 saat (05 §1).

| Kural | Simülasyon | Gerçek |
|---|---|---|
| Gelen mesaja cevap | Hemen; persona başlattığı için saat kısıtı yok (kanal izni yine kontrol edilir) | Saniyeler içinde |
| Proaktif temas penceresi | **Yok (v4):** sandbox politikası iletişim saatlerini kapsam dışı sayıyor | — |
| Görüşme sonrası özet | T+0, izinli ilk kanaldan | Hemen |
| Takip | T+1 gün, T+3 gün; en fazla 3 temas | +1 saat, +3 saat |
| Teklif geçerliliği | Sunucunun verdiği süre | Sim günü başına ~1 saat; kapanış sorusu teklifle aynı adımda |
| "Yarın sabah arayın" | Ertesi gün 09:00–11:00 | ~1 saat içinde, pencereye göre |
| Kanal sırası | Açık talep > son gelen mesajın kanalı > beyan edilen tercih > varsayılan |
| Durdurma | Ret, opt-out, sipariş veya 3 temas |

---

## 14. Ölçüm (panoda segment ve bölge kırılımıyla)

- Dönüşüm oranı, doğru bilet oranı, ortalama tur sayısı.
- En sık itirazlar ve her itirazdan sonraki sonuç.
- Kararsızlık protokolünün tetiklenme ve kurtarma oranı.
- Kanal bazında yanıt ve onay oranı.
- İhlal sayısı (hedef 0).

---

## Kaynaklar

- Dixon & McKenna, *The JOLT Effect*. https://challengerinc.com/losing-to-customer-indecision/ · https://www.penguin.com.au/books/the-jolt-effect-9780593538111
- CEB/Challenger araştırması. https://prnewswire.com/news-releases/the-rise-of-the-challenger-sale-corporate-executive-board-research-confirms-the-demise-of-relationship-selling-133831648.html · https://resources.rework.com/libraries/pipeline-management/challenger-sale
- Gong konuşma/dinleme oranı. https://www.gong.io/resources/labs/talk-to-listen-conversion-ratio/ · Soğuk arama açılışları: https://www.gong.io/resources/labs/the-best-and-worst-cold-call-openers-backed-by-data-from-300m-calls/ · https://www.gong.io/resources/labs/cold-call-opening-lines/
- Rackham, *SPIN Selling*. https://www.routledge.com/SPIN-Selling-1st-Edition/Rackham/p/book/9780566076893
- Boomerang e-posta verisi. https://blog.boomerangapp.com/2016/02/7-tips-for-getting-more-responses-to-your-emails-with-data/
- Oldroyd vd. (2011), HBR. https://scholarsarchive.byu.edu/facpub/9711
- Saxenian, *The New Argonauts*. https://alumni.berkeley.edu/california-magazine/march-april-2006-can-we-know-everything/new-argonauts/ · https://www.brookings.edu/articles/brain-circulation-how-high-skill-immigration-makes-everyone-better-off
- Gillespie vd. (1999), *Diaspora Interest in Homeland Investment*. https://ideas.repec.org/a/pal/jintbs/v30y1999i3p623-634.html
- Türkiye ekosistemi 2025. https://www.dailysabah.com/business/tech/fintech-gaming-lead-turkiyes-startup-investments-in-2025 · KPMG: https://assets.kpmg.com/content/dam/kpmg/tr/pdf/2026/03/turkish-startup-investments-review-2025.pdf · Oyun: https://f.invest.gov.tr/de/library/publications/lists/investpublications/the-state-of-turkish-gaming-ecosystem-2025.pdf
- Diaspora nüfusu. https://www.pragueprocess.eu/en/countries/916-tuerkiye · https://en.wikipedia.org/wiki/Turkish_diaspora
- Etkinliğe katılma nedenleri. https://mpi.org/blog/article/the-key-to-understanding-event-attendees · https://www.pcma.org/why-your-approach-to-networking-is-not-meeting-attendees-needs/ · Freeman: https://www.freeman.com/wp-content/uploads/2025/07/Freeman-Trends-Report-Summer-2025-Networking.pdf
- Erin Meyer, *The Culture Map*. https://prezi.com/p/ilg2wofyythc/the-culture-map-intro · https://edbatista.com/2015/04/erin-meyer-on-culture-and-communication.html
- MIT, Magentic, Malleable Lies, Voss: 01 belgesinin kaynakçası.
