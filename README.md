# Global Connect · Diaspora AI Sales Agent

Girişimciler Global Connect hackathonu için outbound satış ajanı. Ajan, organizatörün sandbox'ında dünyadaki Türk girişimcilere kurgusal bir İstanbul startup etkinliğinin (15–16 Mayıs 2027) biletlerini satar. Kanallar: simüle sesli oturum (AI↔AI, metin), sanal WhatsApp ve sanal e-posta. Başarı, sandbox durumunda doğrulanabilir sonuçla ölçülür: doğru bilet ve fiyat, tek sipariş, izinlere uyum, kanallar arası bağlam.

## Çalışan ajan ve jüri panosu

[Ajan ve Atlas panosu (`feat/dashboard`)](https://github.com/MyBora/girco/tree/feat/dashboard) · [Pano kurulum rehberi](https://github.com/MyBora/girco/blob/feat/dashboard/dashboard/README.md)

Jürideki kayıtlı satışı kendi bilgisayarınızda açmak için depo kökünde çalıştırın:

```sh
git fetch origin
git switch feat/dashboard
git pull --ff-only
uv run --frozen python -m dashboard.server --replay dashboard/replays/founder-sale.json --port 8129
```

[Olay 20’deki siparişi açın](http://127.0.0.1:8129/?lead=lead_014#/replay?seq=20). **Inspect order references** bölümünde sunucunun sipariş kaydıyla ajanın kaydı karşılaştırılır. Bu kayıtlı gösterim takım anahtarı gerektirmez.

## Belgeler

| Belge | İçerik |
|---|---|
| [docs/07-uygulama-spesifikasyonu.md](docs/07-uygulama-spesifikasyonu.md) | **Başlangıç noktası.** Kesinleşmiş kararlar, modüller, akışlar, invariantlar, bilinmeyenler, iş paketleri |
| [docs/06-sandbox-bulgulari.md](docs/06-sandbox-bulgulari.md) | Sandbox'ın gerçek kuralları, API sözleşmesi, puanlama, açık senaryolar |
| [docs/04-api-haritasi.md](docs/04-api-haritasi.md) | Uç nokta → modül → invariant eşlemesi |
| [docs/03-satis-oyun-kitabi.md](docs/03-satis-oyun-kitabi.md) | Hedef kitle, segmentler, TR/EN konuşma ve takip şablonları, itiraz kütüphanesi |
| [docs/05-calisma-dongusu-ve-eval.md](docs/05-calisma-dongusu-ve-eval.md) | Eşzamanlılık, öncelik kuyruğu, eval modeli, otomatik iyileştirme döngüsü |
| [docs/02-yol-haritasi.md](docs/02-yol-haritasi.md) | Yol haritası, risk kaydı, kesme listesi |
| [docs/01-arastirma-ve-tasarim.md](docs/01-arastirma-ve-tasarim.md) | Araştırma: pazarlık, oyun teorisi, YZ'ye karşı YZ; mimari gerekçeleri; 54 test senaryosu |
| [docs/README.md](docs/README.md) | Belge dizini |

## Veri

- `data/seed/`: Sandbox sayfalarındaki seed verisinin kopyası (etkinlik, biletler, kampanyalar, program, politikalar, SSS, 24 lead). Tamamen sentetik.
- `data/site/docs.txt`: Sandbox API dokümanının metin hâli.

## Kurulum (kod yazıldığında)

```bash
cp .env.example .env   # SANDBOX_API_KEY ve LLM_API_KEY değerlerini takım doldurur
```

Sandbox: `https://hackathon.girisimciler.co/api/v1`. Agent anahtarı Developer Workspace'te takım tarafından oluşturulur.
