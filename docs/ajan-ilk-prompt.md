# Kodlayacak ajana verilecek ilk prompt

Aşağıdaki bloğu olduğu gibi kopyala. Ajan, depo klasörüne ve git'e erişebilir durumda olmalı.

---

```text
Sen bu depodaki satış ajanını kodlayacak mühendissin. Depo: Global Connect Diaspora AI Sales Challenge
(hackathon). Amaç: organizatörün sandbox'ında (https://hackathon.girisimciler.co/api/v1) sentetik müşteri
personalarına kurgusal bir İstanbul etkinliğinin biletini satan, sürekli çalışan bir outbound satış ajanı.
Kanallar: simüle sesli oturum (metin), sanal WhatsApp, sanal e-posta. Puanı sandbox durumu verir: doğru bilet
ve fiyat, açık müşteri onayıyla tek sipariş, izinlere ve opt-out'a uyum, kanallar arası bağlam.
Teslim: Pazar 29 Kasım 16:00.

1) ÖNCE OKU, KOD YAZMA
   Sırayla oku: AGENTS.md → docs/07-uygulama-spesifikasyonu.md (tek doğruluk kaynağı) → docs/06-sandbox-bulgulari.md
   → docs/04-api-haritasi.md → docs/03-satis-oyun-kitabi.md → docs/05-calisma-dongusu-ve-eval.md.
   data/seed/ altındaki seed.json ve leads.json'a, data/site/docs.txt'e (API sözleşmesi) bak.
   Belgeler çelişirse öncelik: 07 > 06 > 04 > 05 > 03 > 02 > 01.
   Okuduktan sonra bana kısa bir özet ver:
   - Anladığın mimari (5–8 madde).
   - docs/07 §19'daki M0 ve M1 için uygulama planın (dosya dosya).
   - Belgelerde gördüğün belirsizlik ya da çelişkiler.
   Bu özeti gönderip onayımı beklemeden koda başlama.

2) DEĞİŞMEZ KURALLAR (AGENTS.md §2'nin özeti; ihlal etme)
   - Sandbox dışında hiçbir gerçek kişiye ya da adrese temas yok. HTTP istemcisi yalnızca sandbox host'una ve
     seçilen LLM sağlayıcısına gider.
   - İzinsiz ya da opt-out yapılmış kanala istek atılmaz; engellenen deneme bile ceza. İzin her gönderimden
     önce yerelde kontrol edilir.
   - Açık ve koşulsuz müşteri "evet"i olmadan sipariş yok. Akış: teklif → evet → onay kaydı → hold → confirm.
   - Rakam yalnızca sunucu teklifinden ya da liste fiyatından. İki kampanya kodu birleştirilmez.
   - Garanti yok: yatırımcı görüşmesi, getiri, vize, konuşmacı. Matchmaking yalnızca başvurudur.
   - Yaş ya da profil çıkarımı yok.
   - Kararları kod verir; LLM yalnızca algılama (JSON şema) ve kısıtlı cümle kurma için. Fiyat, kapanış,
     politika ve opt-out cümleleri şablondur.
   - run.kind != "dev" iken /dev/* ve reset çağrılmaz. /personas çağrılmaz. API anahtarı oluşturulmaz.
   - .env ve anahtarlar commit'lenmez ve loglanmaz.

3) BU OTURUMUN KAPSAMI: M0 + M1 (docs/07 §19)
   - M0: Depo iskeleti (docs/07 §3), config ve .env okuma, SQLite store, sandbox HTTP adaptörü (auth,
     deterministik Idempotency-Key, hata eşleme, retry, uyarlanır eşzamanlılık), compliance modülü (I1–I13)
     ve testleri.
   - Sahte sandbox: Şu an sandbox API'sine istek atmamız henüz serbest olmayabilir. adapters/mock_sandbox.py'yi
     data/seed ve docs/04 ile docs/06'daki sözleşmeyi taklit edecek şekilde yaz. Kapsaması gerekenler:
     quotes, ticket-holds, orders/confirm (onay yoksa 422), messages (izin yoksa 403), simulations
     (start/turns/end), events (at-least-once, çift olay), runs/current saati.
     Geliştirme ve testler önce buna karşı yapılır.
   - M1: lead_014 için uçtan uca zincir: sesli oturum (start, 2–3 tur, end) → POST /quotes (EARLY20) →
     WhatsApp → e-posta → (dev'de /dev/customer-approval) onay → hold → confirm → PATCH /leads + POST /activities.
     Önce sahte sandbox'ta çalışsın. Ben gerçek API'nin serbest olduğunu ve .env'e anahtar koyduğumu söyleyince
     yalnızca dev run'da gerçek sandbox'a karşı çalıştır.
   - Bu oturumda M2 ve sonrasına geçme; M1 bitince dur ve raporla.

4) ÇALIŞMA ŞEKLİ
   - Git: main'den "feat/m0-m1" dalı aç. Küçük, anlamlı commit'ler at. Her commit'ten önce testler yeşil olsun.
     Dalı push'la; main'e merge etme, PR açmadan önce bana sor.
   - Test: pytest + hypothesis. Compliance kurallarını atlayan bir yan etkinin imkânsız olduğunu gösteren testler.
     Idempotency: aynı confirm iki kez → tek sipariş. Opt-out lead_009: hiçbir istek atılmaz.
   - Bilinmeyenler için docs/07 §17'deki varsayılanları uygula. Tanımadığın olay tiplerini unknown_events
     tablosuna yaz. Yeni bir şey öğrenirsen docs/07 §17'yi ve docs/06'yı güncelle.
   - Belgede olmayan bir kararı kendin verme zorunluluğu doğarsa: en güvenli seçeneği seç, kodda TODO ve
     docs/07'de not bırak, raporda belirt.
   - Benden isteyeceklerin: SANDBOX_API_KEY ve LLM_API_KEY değerlerinin .env'e konması (sen yapma), gerçek
     sandbox'a istek atmaya başlamak için onay.

5) RAPOR (M1 bitince)
   - Ne yapıldı (dosyalar).
   - Hangi testler geçti; hangileri geçmedi, çıktısıyla.
   - Sahte sandbox ve (izin verildiyse) gerçek dev run sonuçları; varsa /dev/evaluate skorları (sc_02, sc_13).
   - Açık riskler ve bir sonraki adım (M2) için önerin.
```
