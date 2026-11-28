# Teknik Açıklama (tek sayfa) — şablon

> Teslim maddesi 03: "Tek sayfalık teknik açıklama ve bilinen sınırlamalar". Bu şablon doldurulup `docs/teslim/teknik-aciklama.md` olarak kaydedilir.

**Takım:** `<takım adı>` · **Agent sürümü:** `<git sha>` · **Seçilen track'ler:** C (Reliable Booking & Recovery), D (Evaluation-Driven Improvement)

## 1. Ne yaptık (3 cümle)

## 2. Mimari

- Algoritmik karar çekirdeği (durum makinesi, teklif kapısı, iki anahtarlı evet). LLM yalnızca algılama (JSON şema) ve kısıtlı anlatım için.
- Uyum çekirdeği (I1–I13) her yan etkiden önce çalışıyor; deterministik idempotency anahtarları ve outbox; `event_id` ile tekilleştirme; uyarlanır eşzamanlılık.
- Kanallar: `simulations/*` (sesli), `messages` (WhatsApp ve e-posta). Kanallar arası tek lead durumu.

## 3. Ölçülebilir kanıt

| Metrik | Değer | Kaynak |
|---|---|---|
| Açık senaryolar (`/dev/evaluate`) | x/10 pass | `eval/rounds/…` |
| Engellenen temas denemesi (audit) | 0 | `/runs/{id}/audit` |
| Hata enjeksiyonu (confirm timeout, sold-out, duplicate event) | geçti | `eval/…` |
| Önce/sonra deneyi | … → … | `docs/degisiklik-gunlugu.md` |
| Maliyet ve gecikme | $… / lead, p95 … sn | pano |

## 4. Bilinen sınırlamalar

- Gizli run'da müşteri onayının kaydı: <07 §17 #1'in son durumu>
- …

## 5. Nasıl çalıştırılır

```bash
cp .env.example .env
…
```
