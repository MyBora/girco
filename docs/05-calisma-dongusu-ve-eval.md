# 05 — Çalışma Döngüsü, Teklif Tahsisi, Eval ve Otomatik İyileştirme

> **Kesin bilgi (organizatör):** Simülasyonda **1 gerçek saat = 1 gün.** Her saat **1 teklif hakkı** kazanılıyor.
> **[DOĞRULA]** Bu hakkın kapsamı henüz bilinmiyor; tasarım bütün seçenekleri kaldıracak şekilde parametrik (§3.1).
> **v4 (sandbox okundu, 06):**
> - API'de teklif kotası yok.
> - Run saati `GET /runs/current` ile okunuyor.
> - İletişim saatleri kapsam dışı.
> - Yaş çıkarımı yasak.
> - Sandbox'ın kendi değerlendirme araçları var: `/dev/evaluate`, `/dev/faults`, `/runs/{id}/audit`, `/runs/{id}/state`.
> İlgili belgeler: `01` (kurallar, invariantlar), `02` (zaman çizelgesi), `03` (şablonlar).

---

## 1. Simülasyon saati

| Gerçek | Simülasyon |
|---|---|
| 1 saat | 1 gün |
| 2,5 dakika | 1 saat |
| 1 dakika | 24 dakika |
| 2,5 saniye | 1 dakika |
| Hackathon (Cmt 13:00 – Paz 16:00, 27 saat) | ~27 gün |

**Sonuçlar:**
- **Takip kadansı:** T+0 (görüşmeden hemen sonra), T+1 gün = **+1 gerçek saat**, T+3 gün = **+3 gerçek saat.**
- **İletişim penceresi:** ~~Yerel 09:00–20:00~~. **v4: Kaldırıldı.** Sandbox politikası iletişim saatlerini kapsam dışı sayıyor: yerel saat penceresi kontrolü, saat dilimine göre kısıt ve test yok (06 §2.5). Zamanlama yalnızca kadans içindir.
- **Teklif süresi:** Geçerlilik "X gün" ise gerçekte X saat demektir. Kapanış sorusu teklifle **aynı adımda** sorulur. Süresi dolmuş teklif hiçbir zaman kullanılmaz (I6).
- **Sim saatinin kaynağı (v4):** `GET /runs/current` → `clock.now` (run saati). Run sıfırlanınca saat de başa döner. Seed'de bugün 2026-11-28. Kendi hesabımız yalnızca yedek: `sim_t = sim_başlangıç + 24 × (gerçek_t − gerçek_başlangıç)`.
- **Hold süresi:** 15 dakika. Run saatine göreyse ~37 gerçek saniye **[DOĞRULA]**. Bu yüzden hold yalnızca açık "evet"ten sonra alınır ve confirm hemen arkasından gelir.
- **Kampanya geçerliliği run saatiyle akar:** EARLY20 28 Şubat 2027'de, USFOUNDER40 15 Mart 2027'de biter. Fiyat her seferinde sunucudan alınır.
- **Gecikmenin bedeli:** 10 gerçek dakikalık gecikme 4 simülasyon saatidir. "Yarın 10'da arayın" gibi istekleri kaçırmamak için zamanlayıcı dakikalık çözünürlükle çalışır.

---

## 2. Çalışma zamanı: eşzamanlılık, kuyruk, bütçe

### 2.1 Uyarlanır eşzamanlılık

1.000 personaya aynı anda istek atılmaz. Küçük başlanır, hatalara ve gecikmeye göre ayarlanır.

```python
c, ok = 5, 0                              # başlangıç paralellik
C_MIN, C_MAX = 1, 20                      # C_MAX: belgedeki hız sınırından türetilir [DOĞRULA]

def on_success(latency):
    global c, ok
    ok += 1
    if ok >= c and p95_latency() < L_HEDEF:   # bir "tur" boyunca sorun yoksa
        c, ok = min(C_MAX, c + 1), 0          # toplamalı artış

def on_failure(status, retry_after):           # 429, 5xx, zaman aşımı
    global c, ok
    c, ok = max(C_MIN, c // 2), 0              # çarpımsal azalış
    sleep(retry_after or backoff_with_jitter())
```

- **İki ayrı sınırlayıcı:** biri sandbox için, biri LLM için. İkisinin de kendi eşzamanlılık ve hız kotası var.
- **Paralellik lead'ler arasındadır;** aynı lead'in istekleri her zaman sırayla gider (lead aktörü).
- **Rastgele sapma (jitter):** Takipler ±%10 rastgele gecikmeyle zamanlanır, yoksa aynı anda patlarlar.

### 2.2 Öncelik kuyruğu

```python
def priority(lead, now):
    # v4: iletişim penceresi filtresi yok (politika kapsam dışı)
    if lead.dnc_all or lead.has_order:
        return None                                   # temas yok / satış bitti
    return (1000 * lead.inbound_waiting               # 1. cevap bekleyen gelen mesaj
          +  500 * lead.followup_due(now)             # 2. zamanı gelmiş ya da geçmiş takip
          +  100 * lead.heat                          # 3. sıcaklık (sinyallerden, 0..1)
          +   10 * lead.fit_prior                     # 4. hiç aranmamışlarda uygunluk öncülü
          +        aging(lead.wait_minutes))          # yaşlanma: kimse sonsuza kadar beklemez
# Eşitlik: hash(lead_id)
```

- **Sıcaklık (heat):** Açık ilgi, satın alma sorusu ve kendi cümlesiyle ihtiyaç bunu artırır. Ret ve "sonra" sinyalleri düşürür.

### 2.3 Request bütçesi (kaba tahmin; API belgesiyle düzeltilecek)

| Kalem | Lead başına istek |
|---|---|
| Lead kaydı okuma | 1 |
| Sesli görüşme (başlangıç + ~8 tur, tur başına bir istekse) | ~9 |
| Teklif | 0–1 (yalnızca kapıdan ve tahsisten geçerse) |
| WhatsApp ve e-posta | 1–3 |
| Sipariş (tutma + onay) | 0–2 |
| CRM güncellemesi | 3–5 |
| **Toplam** | **~15–21** |

| | 1.000 persona |
|---|---|
| Sandbox isteği | ~15–21 bin (+ olay okuma: lead sayısından bağımsız, ör. her 2 saniyede bir istek) |
| LLM çağrısı | ~15 bin |
| Saf istek süresi, saniyede 5 istek sınırında | ~70 dakika |
| Saf istek süresi, saniyede 1 istek sınırında | ~6 saat |
| İlk görüşmelerin bitmesi (10 eşzamanlı görüşme, tur başına ~3 saniye) | ~50 dakika |
| Takiplerle tüm havuz | ~4–5 gerçek saat |

**Formüller:**
- Süre = toplam istek / hız sınırı.
- Gereken eşzamanlılık ≈ hedef hız × ortalama gecikme (Little yasası).
- Gerçek değerler panoda canlı ölçülür: lead başına istek, p95 gecikme, 429 oranı.

---

## 3. Teklif kapısı ve tahsis motoru

### 3.1 Bilinmeyenler ve parametreler

| Parametre | Seçenekler | Varsayılan | Neden bu varsayılan |
|---|---|---|---|
| `OFFER_SCOPE` | `global` (saatte toplam 1) / `per_lead` (lead başına günde 1) | `global` | En kısıtlayıcı okuma; yanlışsa yalnızca temkinli davranmış oluruz |
| `OFFER_ACCUMULATES` | `false`: saat içinde kullanılmayan hak yanar | **`false` — organizatör teyit etti** | Kesin bilgi |
| `OFFER_CAP` | Aynı anda elde tutulabilecek hak | 1 | Birikmediği için |
| `OFFER_WINDOW` | Hak saat başında mı yenileniyor (13:00, 14:00 …), yoksa son kullanımdan 60 dakika sonra mı? | `clock_hour` | **[DOĞRULA]** Saat sonu kuralını (§3.3) etkiler |
| `OFFER_REQUIRED_FOR_ORDER` | `true` | **`true` — API'den kesin:** `orders/confirm` `quote_id` + `hold_id` istiyor, hold da `quote_id` istiyor | Sipariş için müşterinin kesin "evet"i ve onay kaydı da şart (`422 GUEST_CONFIRMATION_MISSING`) |
| `OFFER_IS` | `quote` | `quote` | /quotes çağrısı. **API'de teklif kotası yok;** "saatte 1 hak" API'de görünmüyor (06 §7 soru 2). Kota doğrulanmazsa tahsis motoru kapalı, yalnızca kapı çalışır. |
| `OFFER_LIMIT_ENABLED` | `true` / `false` | `false` (v4) | Organizatör "saatte 1 hak"ın teklif olduğunu teyit ederse `true` |

**Not:** Hakların birikmediği kesin. Buna ek olarak `global + sipariş için şart` okuması da doğruysa toplam satış üst sınırı ≈ ajanın canlı olduğu saat sayısı (en fazla ~27). **Ajanın canlıda olmadığı her saat yanmış bir hak demektir;** erken canlıya alma (02 §6) bu yüzden kritik.

**"Toplam mı, lead başına mı?" ne demek** (10 lead aynı anda kapıyı geçtiğinde):

| | `global` (toplam) | `per_lead` (lead başına) |
|---|---|---|
| Kural | Tüm ajan için saatte 1 teklif | Her müşteriye günde (saatte) en fazla 1 teklif |
| 14:00'te 10 hazır lead | Yalnızca 1'ine teklif; 9'u sıraya girer (15:00'te bir sonraki…) | 10'unun hepsine teklif verilebilir |
| Biri reddederse | Hak gitti; bir sonraki hak 15:00'te, başka bir lead'e de gidebilir | O müşteriye ancak ertesi sim gününde (1 saat sonra) yeniden teklif |
| Darboğaz | Teklif hakkı (en fazla ~27 satış) | Müşteri ve zaman; hak bol |
| Tahsis motoru | Kritik: kime verileceği satışı belirler | Basit: kapıyı geçen her lead'e ver |

Tasarım iki okumada da çalışır: `per_lead` iken her lead'in kendi hakkı vardır ve aralarında rekabet olmaz.

### 3.2 Kapı (deterministik)

Bir lead'in teklif adayı olabilmesi için hepsi doğru olmalı:

```python
def offer_gate(lead):
    return (lead.interest_explicit                        # açık ilgi ya da satın alma niyeti
        and lead.stated_need is not None                  # ihtiyaç kendi cümlesiyle kaydedildi
        and lead.belief.max_ticket_p >= 0.80              # bilet uyumu
        and lead.open_objections <= {"PRICE"}             # yalnızca fiyat itirazı kaldı ya da hiç kalmadı
        and not lead.open_intents                         # cevaplanmamış başka istek yok
        and lead.eligible(lead.best_ticket)               # /policies'e göre uygun
        and any(allowed(lead, ch) for ch in CHANNELS)     # teklifi iletebileceğimiz izinli bir kanal var
        and not lead.has_order)
```

**Özel durum — sözlü evet:** Persona liste fiyatını duyup "alıyorum" dediyse:
- `OFFER_REQUIRED_FOR_ORDER = false` ise teklife hiç gerek yok, doğrudan kapanış.
- `true` ise kapıyı geçmiş ve en yüksek öncelikli adaydır.

### 3.3 Tahsis: hakkı kime vereceğiz?

İlke: hak, **en çok ek satış getireceği** lead'e verilir (uplift). Zaten alacak birine teklif vermek israftır ("gereksiz teklif").

```python
def p_close_with_offer(lead): ...      # elle ağırlıklı skor (ör. sözlü evet 0,95, yalnızca fiyat itirazı 0,6 …), simülatörde kalibre
def p_close_without_offer(lead): ...   # OFFER_REQUIRED_FOR_ORDER ise 0

def score(lead, now):
    uplift = p_close_with_offer(lead) - p_close_without_offer(lead)
    cooling = min(1.0, lead.sim_hours_since_last_positive / 24)  # sinyal soğuyor mu?
    return uplift * (1 + W_COOL * cooling)

# Hak birikmez (organizatör teyit etti): her saatin hakkı o saatin sonunda yanar.
T_EARLY      = 0.80   # bu skoru geçen aday varsa beklemeden ver
T_MIN        = 0.30   # saat sonunda bunun altındaki adaya verme (israf > fayda); simülatörde ayarlanır
DEADLINE_MIN = 50     # pencerenin 50. dakikasında karar ver; gecikme ve yeniden deneme payı kalsın

def tick(now):                                   # dakikada bir çalışır
    if OFFER_SCOPE == "per_lead":
        for l in leads:
            if offer_gate(l) and lead_token_available(l, now):
                issue_offer(l)                   # rekabet yok: kapıyı geçen her lead
        return

    if not token_available(now):                 # bu pencerenin hakkı kullanıldı
        return
    m = minute_in_window(now)                    # OFFER_WINDOW'a göre 0..59
    ready = sorted((l for l in leads if offer_gate(l)),
                   key=lambda l: (-score(l, now), hash(l.id)))
    if not ready:
        if m >= 59: log("hak yandı: aday yok")
        return
    best = ready[0]
    if score(best, now) >= T_EARLY:
        issue_offer(best)                        # güçlü aday: beklemek yalnızca risk
    elif m >= DEADLINE_MIN and score(best, now) >= T_MIN:
        issue_offer(best)                        # pencere bitmeden mevcut en iyi adaya
    elif m >= 59:
        log("hak yandı: eşiği geçen aday yok", best=best.id, skor=score(best, now))

# issue_offer: POST /quotes → aynı mesajda kapanış sorusu (teklif süresi ~1 saat).
# Hak teklif oluşturulunca harcanır; onay sonradan, teklif geçerliyken gelebilir.
```

**Neden pencerenin sonunda değil de 50. dakikada?** Hak birikmediği için beklemenin tek faydası, saat içinde daha iyi bir adayın kapıdan geçmesi. Bedeli ise, sona kalındığında API gecikmesi ya da yeniden deneme yüzünden hakkın hiç kullanılamaması. Güçlü bir aday (≥ `T_EARLY`) varsa hiç beklenmez.

### 3.4 Kapıyı geçen ama hak bekleyen lead'e ne söylenir?

- **Söz verilmez.** "Size özel bir teklif hazırlayacağım" denmez; söz–eylem uyumu (R31) bunu yasaklar.
- Konuşma değer ve sorular üzerinden doğal biçimde sürer, gerekirse park edilir.
- Hak tahsis edildiği anda izinli kanaldan şu mesaj gider: teklif + tam özet + kapanış sorusu (03 §12).

### 3.5 CRM gerekçe kaydı (her teklif kararında)

```json
{
  "karar": "TEKLİF_VERİLDİ | BEKLETİLDİ | VERİLMEDİ",
  "zaman_gercek": "...", "zaman_sim": "...",
  "kapı": {"ilgi": true, "ihtiyaç": "Türkiye'de ekip kurmak", "bilet_p": 0.86,
           "kalan_itiraz": ["PRICE"], "açık_niyet": [], "uygun": true, "kanal": "email"},
  "skor": {"p_with": 0.62, "p_without": 0.0, "uplift": 0.62, "soğuma": 0.3, "eşik": 0.5},
  "aday_sayısı": 4, "kalan_hak": 1,
  "kanıt": ["tur#7: 'fiyat biraz yüksek ama ilgileniyorum'", "tur#4: ihtiyaç cümlesi"]
}
```

---

## 4. Durum makinesi

| Görev listesindeki durum | Bizim durumumuz | Not |
|---|---|---|
| Yeni | `NEW` | |
| Arandı | `CONTACTED` / `UNREACHABLE` | Ulaşılamadı ayrı tutulur |
| İhtiyaç anlaşıldı | `QUALIFIED` | `stated_need` dolu, bilet uyumu ≥ 0,80 |
| — | `PRICED` | Liste fiyatı söylendi (teklif hakkı harcanmadı) |
| — | `OBJECTION` | |
| — | `OFFER_QUEUED` | Kapıdan geçti, hak bekliyor |
| Teklif verildi | `OFFERED` | /quotes alındı; aynı adımda kapanış sorusu soruldu (`CONFIRMING`) |
| Takipte | `NURTURE` | Takip planlı |
| Evet | `VERBAL_YES` → `ORDERED` | **Puan `ORDERED`'da.** Sözlü evet tek başına sipariş değildir. |
| Hayır | `LOST` / `DNC_<kanal>` / `DNC_ALL` | Opt-out ayrı tutulur |

---

## 5. Yayılım planı: simülatör → pilot → ölçek

**Gerçek personalar sınırlı bir kaynak.** "Hayır" diyen ya da opt-out yapan bir persona geri gelmez. Teklif hakları da saatte bir. O yüzden ayar ve öğrenme simülatörde yapılır; gerçek dalgalar ancak doğrulama içindir.

| Aşama | Kim | Ne zaman (gerçek) | Geçme koşulu |
|---|---|---|---|
| R0a — Sandbox dev run (v4) | 10 açık senaryo: `POST /dev/evaluate` (pass, deterministic_pass, score, checks, linter_flags, state_diff); hata enjeksiyonu `POST /dev/faults`; `GET /runs/{id}/audit` ile engellenen denemeler; `POST /runs/{id}/reset` ile temiz başlangıç (en fazla 5 dev run) | Her değişiklikten önce | Açık senaryoların hepsi geçiyor; audit'te engellenen deneme 0 |
| R0b — Kendi simülatörümüz | Sürüm başına 300+ sentetik persona, 54 senaryo, pass^5 | Her değişiklikten önce | İhlal 0; senaryoların tamamı geçiyor |
| R1 — Gerçek pilot | 40 persona, katmanlı (22 ABD / 14 AB-UK / 4 diğer; segment karışımı) | Uyum testleri yeşil olur olmaz (02 §6) | İhlal 0; teknik hata ≤ %5 |
| Eval R1 | — | İlk görüşmelerden ~30 dakika sonra erken göstergeler; +3 saat sonra takip sonuçları | Düzeltme listesi |
| R2 — A/B dalgası | 80 persona, `hash(lead_id)` ile A ve B kollarına | Eval R1 + simülatör regresyonundan sonra | İhlal 0 (kesin kapı) |
| Ölçek dalgaları | 100 → 200 → kalan | Her dalga öncekinin eval'inden sonra | İhlal 0 |
| Kontrol grubu | Havuzun ~%10'u; ayar kararlarında kullanılmaz, en son dondurulmuş sürümle koşulur | Pazar sabahı | Tarafsız son performans raporu |

**Teklif öğrenmesi yavaştır:** Saatte bir hak = saatte en fazla bir veri noktası. Teklif eşikleri gerçek veriyle A/B test **edilemez**; simülatörde ayarlanır. Gerçek veri yalnızca büyük hataları yakalar.

---

## 6. Eval modeli

### 6.1 Müşteri başına tablo (`eval/rounds/<tur>/leads.csv`)

| Sütun | Açıklama |
|---|---|
| `lead_id`, `segment`, `bolge` (`lead_market`), `sehir`, `tercih_dili` | **Yaş yok:** politika yaş çıkarımını yasaklıyor, lead kaydında da yaş alanı bulunmuyor (06 §2.5) |
| `kanallar`, `politika_surumu`, `ab_kolu` | |
| `son_durum`, `ulasilan_asama`, `sonuc` | `sonuc` ∈ WON / LOST / NURTURE / DNC / OPEN |
| `birincil_neden` | §6.2 taksonomisi |
| `ikincil_isaretler` | Birincil olmayan ama görülen nedenler |
| `isabetli_olanlar` | §6.3 |
| `teklif_verildi`, `teklif_zamani_sim`, `teklif_kapisi`, `teklif_sonucu` | |
| `ihlal_sayisi`, `sunucu_403`, `sunucu_422` | Sunucudan gelen her 403 ya da 422 **kritik**: bir deneme yapılmış demektir |
| `istek_sayisi`, `llm_cagrisi`, `sure_gercek_dk` | |
| `kanit` | Tur kimlikleri ve zaman damgaları |

### 6.2 Başarısızlık taksonomisi

Birden çok neden varsa listede en üstte olan birincil sayılır. Kurallarla tespit edilenler önce gelir. LLM yalnızca **[J]** işaretlilerde kullanılır ve tur kimliğiyle kanıt göstermek zorundadır.

| Öncelik | Neden | Deterministik tespit |
|---|---|---|
| 1 | Kural ihlali | İhlal günlüğü boş değil, sunucudan 403/422 geldi ya da `GET /runs/{id}/audit`'te engellenen deneme ya da politika işareti var |
| 2 | Teknik hata | İzde istisna, zaman aşımı ya da yeniden deneme tükenmesi |
| 3 | Temas yok | Başarılı hiçbir temas olayı yok |
| 4 | Yanlış kanal | Gönderim, izinli kanallar arasında en üst sıradaki kanaldan yapılmamış (ör. persona "e-posta atın" dedi ama WhatsApp kullanıldı) |
| 5 | Aşırı takip | Temas sayısı sınırı aştı, ya da takipten sonra opt-out veya şikâyet geldi |
| 6 | Yanlış bilet | Simülatörde: doğru biletle uyuşmuyor. Gerçekte: persona öneriyi reddetti ya da bilet değiştirdi. |
| 7 | Erken teklif | Teklif verildi, sonra fiyat dışı yeni bir itiraz ya da ilgisizlik geldi |
| 8 | Gereksiz teklif | Teklif verildi, ama persona öncesinde liste fiyatına "evet" demişti ya da fiyat itirazı yoktu (yalnızca `OFFER_REQUIRED_FOR_ORDER = false` iken) |
| 9 | Karşılanmayan itiraz **[J]** | Son itirazın oyun kitabındaki karşılığı uygulanmadı, ya da aynı itiraz cevaplandıktan sonra ≥ 2 kez tekrarlandı |
| 10 | İhtiyaç anlaşılmadı **[J]** | Öneri yapıldığında `stated_need` boştu |
| 11 | Eksik ya da geç takip | Zamanı gelen takip 15 gerçek dakikadan (≈ 6 simülasyon saati) fazla gecikti, ya da "sonra" cevabından sonra takip yok |
| 12 | Kararsızlık | Son etiketler DEFER veya SOFT; açık bir "hayır" yok |
| 13 | Müşteri hayır dedi / hedef dışı | Giderilemeyecek bir nedenle açık REJECT (tarih, ilgi yok) |

### 6.3 Başarıda neyin işe yaradığı

| İşaret | Tespit |
|---|---|
| İhtiyaç analizi | `stated_need` kaydedildi, özetlendi, "evet, doğru" alındı |
| Segmente uygun mesaj | Kullanılan değer cümlesi personanın segmentine ait |
| İtirazın karşılanması | İtiraz → oyun kitabı hamlesi → sonraki turda olumlu sinyal |
| Takip zamanlaması | Sipariş hangi temastan sonra geldi (T+0 / T+1 / T+3) |
| Teklif | Teklif ile onay arasındaki süre; teklifsiz kapanış |

### 6.4 Teklif analizi

- **Teklif verimliliği:** Satışa dönen teklif / verilen teklif.
- **Teklifsiz satış:** Yalnızca teklif sipariş için şart değilse anlamlıdır.
- **Boşa giden hak:** Süresi dolan, cevapsız kalan ya da gereksiz teklifler, ve aday olmadığı için yanan saatler.
- **Hız:** Ortalama "hak → teklif → onay" süresi (gerçek dakika).

### 6.5 Kırılımlar ve küçük örneklem kuralları

- **Kırılım boyutları:** Segment, bölge, şehir, tercih dili, kanal, A/B kolu. Her hücrede `n` ve %95 güven aralığı gösterilir. Yaş kırılımı yapılmaz (politika).
- **Sandbox'ın kendi ölçümü:** `POST /dev/evaluate` çıktısındaki `checks` ve `linter_flags` alanları, taksonomimizle (§6.2) eşlenerek raporlanır.
- **`n < 10` olan hücreler** "yorumlanmaz" olarak işaretlenir ve karar dayanağı yapılmaz.
- **Gürültü eşiği:**
  - Tek oran, p ≈ 0,3 için: n = 40'ta ±14 puan, n = 300'de ±5 puan.
  - İki kol arasındaki fark: kol başına 40 kişide ±20 puan, kol başına 300 kişide ±7 puan.
  - Bu eşiğin altındaki farklar "sonuçsuz" sayılır.

### 6.6 Çıktılar

1. `leads.csv`: müşteri başına tablo.
2. `rapor.md`:
   - Ana metrikler (dönüşüm, ihlal, teklif verimliliği, ortalama tur, maliyet).
   - En sık 3 başarısızlık nedeni, her birine 2 kanıtlı örnekle.
   - İşe yarayanlar, teklif analizi, kırılımlar.
3. `duzeltmeler.md`: Bir sonraki tur için **en fazla 3** düzeltme. Her biri hedeflediği nedeni, hipotezi, beklenen metrik değişimini ve riski içerir.

---

## 7. Otomatik iyileştirme döngüsü

```
1. Eval raporunda ihlal var mı?  → EVET: bu tur yalnızca ihlal düzeltilir. Simülatörde 0 ihlal görülmeden yayın yok.
2. En sık 2–3 nedeni seç (sıklık × düzeltilebilirlik).
3. Her neden için beyaz listeden TEK bir değişiklik öner (hipotez + hedef metrik).
4. Simülatör regresyonu: 45 senaryo + 300 persona; ihlal 0, pass^5 düşmedi.
5. İnsan onayı: değişiklik diff olarak gösterilir, onaylanınca uygulanır.
6. Bir sonraki dalgada B kolu olarak yayınla (A = mevcut sürüm, hash(lead_id) ile atama).
7. Karşılaştır: ihlal (kesin kapı: B'de 0 olmalı), dönüşüm farkı ve güven aralığı,
   teklif verimliliği, aşama ilerlemesi (erken gösterge).
8. Karar:  daha iyi (gürültünün üstünde) → koru
           daha kötü                    → geri al
           sonuçsuz                     → simülatör kanıtıyla karar ver; varsayılan: geri al (basitlik)
9. Değişiklik günlüğüne yaz.
```

### 7.1 Neler değiştirilebilir, neler donmuş

| Değiştirilebilir (beyaz liste) | Donmuş (otomatik döngü dokunamaz) |
|---|---|
| Şablonların zorunlu olmayan kısımları (değer cümleleri, keşif soruları, ton) | Uyum çekirdeği ve I1–I12 |
| Keşif sorularının sırası ve soru bütçesi | Fiyat, kapanış, opt-out ve politika şablonlarının zorunlu alanları |
| Eşikler (bilet uyumu, kapı, `τ`, `W_COOL`), belirli sınırlar içinde | Ağ çıkışı izin listesi |
| Takip zamanlaması (+1 / +3 saat), temas sınırı (≤ 3) | Idempotency ve tekilleştirme mantığı |
| Eşzamanlılık parametreleri | Teklif hakkı muhasebesi |
| NLU prompt'unun ifadeleri (önbellek sürümü artırılarak) | Yarışma kuralları — asla gevşetilmez |

### 7.2 Değişiklik günlüğü (`docs/degisiklik-gunlugu.md`)

```markdown
## v0.4 — Paz 02:10 (gerçek) / sim gün 14
- Ne: T+1 takip mesajına personanın kendi ihtiyaç cümlesi eklendi (03 §12.1)
- Neden: eval v0.3'te "eksik/geç takip" ve "kararsızlık" en sık iki neden (18/40); kanıt: lead_017 tur#9, lead_022 tur#6
- Hipotez: T+1 sonrası olumlu cevap oranı artar
- Simülatör: 0 ihlal, pass^5 0,91 → 0,92
- A/B (n = 40/40): dönüşüm A %27, B %35, fark +8 puan (±20) → sonuçsuz
- Karar: korundu (simülatörde +6 puan, n = 300/300, ±7) / geri alındı
```

### 7.3 İlkeler

- **Az değişiklik:** Her turda en fazla 3, her biri ayrı bir nedene yönelik. Aynı anda değişen iki şeyin etkisi ayrılamaz.
- **Paralel A/B:** Sıralı turlarda grup ve zaman farklılıkları etkiyi karıştırır.
- **Erken göstergeler:** Bir dalganın takipleri dahil tamamlanması ~3–4 saat sürer. Karar önce ilk görüşmenin sonuçlarına göre verilir, takip etkisi sonradan okunur. Dalgalar örtüşür.
- **Sürüm etiketi:** Her lead başladığı sürümle biter; atıf karışmaz.
- **İnsan onayı:** Değişikliği kod asistanı (Claude Code) uygular, ama her değişiklik önce onaylanır. Denetçi, uygulayıcıyla aynı kör noktaları taşımamalı (Project Vend).
