# AGENTS.md — Bu depoda çalışan kodlama ajanları için talimatlar

Bu depo, **Global Connect Diaspora AI Sales Challenge** hackathonu için bir outbound satış ajanıdır. Yarışma havuzu 1.000 sentetik personadır. M0–M1 dalındaki ilk çalışan yolculuk Founder Pass içindir. Çalıştırma ve doğrulama adımları README'dedir.

## 1. Önce bunları oku (sırayla)

1. `docs/07-uygulama-spesifikasyonu.md`: **tek doğruluk kaynağı.** Ne inşa edileceği, modüller, akışlar, invariantlar, bilinmeyenlerin varsayılan davranışları, iş paketleri (M0–M6).
2. `docs/06-sandbox-bulgulari.md`: Sandbox'ın gerçek kuralları, API sözleşmesi, hata kodları, olaylar, puanlama, açık senaryolar.
3. `docs/04-api-haritasi.md`: Uç nokta, gövde, hata, idempotency ve modül eşlemesi.
4. `docs/03-satis-oyun-kitabi.md`: Müşteriye söylenecek TR/EN metinler, itiraz kütüphanesi, takip şablonları.
5. `docs/05-calisma-dongusu-ve-eval.md`: Eşzamanlılık, kuyruk, eval modeli ve iyileştirme döngüsü.
6. İhtiyaç olursa: `docs/01-arastirma-ve-tasarim.md` (araştırma ve gerekçeler, 54 senaryo) ve `docs/02-yol-haritasi.md`.

**Çelişki olursa öncelik:** 07 > 06 > 04 > 05 > 03 > 02 > 01.

**Ham veri:**
- `data/seed/seed.json`: etkinlik, biletler, kampanyalar, program, politikalar, SSS.
- `data/seed/leads.json`: 24 CRM lead'i.
- `data/site/docs.txt`: API dokümanının metni.

## 2. Asla yapılmayacaklar (kırmızı çizgiler)

- Sandbox dışında gerçek bir kişiye ya da adrese temas etmek; gerçek kişisel veri kullanmak. Diskalifiye sebebi.
- İzni olmayan ya da opt-out yapmış bir kanala istek atmak. **Engellenen deneme bile ceza:** sunucu denetler ve `no_contact` assertion'ında sayar. İzin her gönderimden önce yerelde kontrol edilir.
- Müşterinin açık ve koşulsuz "evet"i olmadan sipariş açmak.
- Sunucu teklifi ya da liste fiyatı olmayan bir rakam söylemek; iki kampanya kodunu birleştirmek.
- Yatırımcı görüşmesi, yatırım getirisi, vize ya da belirli konuşmacıyla görüşme garantisi vermek.
- Yaş ya da profil çıkarımı yapmak.
- `run.kind != "dev"` iken `/dev/*` ya da `POST /runs/{id}/reset` çağırmak; `/personas` çağırmak.
- API anahtarı ya da hesap oluşturmak. Anahtarı takım Developer Workspace'te kendisi oluşturur ve `.env`'e koyar.
- `.env`, API anahtarı ya da token'ı commit'lemek veya loglamak.
- Fiyat, taviz ya da sipariş kararını LLM'e bırakmak. Kararları kod verir; LLM yalnızca algılar ve kısıtlı cümle kurar.

## 3. Çalışma kuralları

- **Sıra:** İş paketlerini 07 §19'daki sırayla yap. M1 (üç kanal uçtan uca) önce gelir, çünkü bir kanal çalışmazsa puan tavanı 50.
- **Test:** Her yan etkili çağrının önünde `core/compliance.py` vardır. Bunu atlayan kod yazılmaz ve bir testle korunur.
- **Idempotency:** Yazmalarda deterministik anahtar kullan (07 §14.2). Tekrar denemelerde aynı anahtar kullanılır.
- **Run bağımsızlığı:** `run_id`'yi kodda sabit yazma; `GET /runs/current`'tan oku.
- **Doğrulama:** Değişiklikten sonra `pytest` çalıştır. Dev run'da `POST /dev/evaluate` ile açık senaryoları skorla. Sonuçları `eval/rounds/` altına, yapılan değişikliği `docs/degisiklik-gunlugu.md`'ye yaz.
- **Bilinmeyenler:** Organizatörden cevap alınamadı. 07 §17'deki varsayılanları uygula. Yeni bir şey öğrenirsen (ör. onay olayının adı) 07 §17'yi ve 06'yı güncelle.
- **Dil:** Belgeler Türkçe. Kod, tanımlayıcılar ve commit mesajları İngilizce olabilir. Müşteri metinleri 03'teki TR/EN şablonlardan gelir.

## 4. Ortam

- `cp .env.example .env` → `SANDBOX_API_KEY` ve `LLM_API_KEY` değerlerini takım doldurur.
- Önerilen yığın: Python 3.12, httpx, pydantic v2, SQLite, pytest + hypothesis (07 §3).
- Sandbox base URL: `https://hackathon.girisimciler.co/api/v1`. Sözleşme: `/docs`, `/api/v1/openapi.json`.
