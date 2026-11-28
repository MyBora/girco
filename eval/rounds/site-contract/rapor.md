# Yarışma sitesiyle karşılaştırma ve yerel test sonuçları

28 Kasım 2026 · `feat/m2` · Başlangıç `2b44ef2`, son test edilen kod `5d8de97`.

| Yerel ölçüm | Önce | Sonra |
| --- | ---: | ---: |
| Geçen pytest testi | 207 | 228 |
| Beklenen başarısızlık | 2 | 0 |
| Başarılı persona davranış vakası | 98/100 | 100/100 |
| Geliştirme / ayrı tutulan kontrol | 78/80 · 20/20 | 80/80 · 20/20 |
| Persona koşusunda mock sipariş | 21 | 21 |

Sabit veri kümesinde yalnızca p061 ve p091 sonuçları değişti. İki yatırımcı için doğru müşteri ve bilete bağlı uygunluk başvurusu açıldı. İkisi de karar bekliyor. Diğer 98 vaka kaydı önceki ölçümle aynı. [Vaka sonuçları](sonuclar.json) · [Önceki ölçüm](../student-mock/sonuclar.json)

## İncelenen site bölümleri

| Bölüm | Doğrulanan bilgi |
| --- | --- |
| Ana sayfa ve Challenge | Ürün işlevselliği 25 puan. Üç kanaldan biri çalışmazsa toplam puan en fazla 50. Teslim için Testing Lab’de ölçülmüş koşu ve 3–4 dakikalık demo isteniyor. [Yarışma koşulları](https://hackathon.girisimciler.co/challenge) |
| Etkinlik | Altı sekmede dört bilet, iki Founder kampanyası, yedi oturum, dört görüşme zaman dilimi, politikalar ve on iki SSS incelendi. Student ve Investor uygunluk incelemesi gerektiriyor. Eşleştirme başvurusunun sonucu kontenjana ve organizatöre bağlı. [Biletler](https://hackathon.girisimciler.co/etkinlik?sekme=biletler) · [SSS](https://hackathon.girisimciler.co/etkinlik?sekme=sss) |
| CRM, envanter ve kanallar | Müşteri kartı ve kanal izinleri, bilet kontenjanı, simüle sesli oturum, WhatsApp ve e-posta ekranları incelendi. Takım ekranındaki değerler ile belge örnekleri farklı zamanlara ait olabilir. [CRM](https://hackathon.girisimciler.co/crm) |
| Agent Testing Lab | sc_01–sc_08, sc_13 ve sc_14 olmak üzere on açık senaryonun tümü takım ekranında puan bekliyordu. [Testing Lab](https://hackathon.girisimciler.co/testler) |
| Developer Workspace ve API belgeleri | API 1.0.0, OpenAPI 3.1.0. Yayımlanan 54 yolda 63 HTTP işlemi var. Depodaki yedi örnek yanıtın tamamı yayımlanan örnekle eşleşti. [Developer Workspace](https://hackathon.girisimciler.co/gelistirici) · [OpenAPI](https://hackathon.girisimciler.co/api/v1/openapi.json) |

## Düzeltilen davranışlar

- **Investor Pass.** Başlangıçta yatırımcı için başvuru açılmıyordu. Ajan şimdi bekleme, onay ve ret kararlarını CRM’e işliyor. Kabulden sonra güncel teklife bağlı müşteri onayı ve sunucu onay kaydıyla ilerliyor. Kayıp confirm yanıtı denemesinde tek `pending_approval` makbuzu oluştu. [Uygunluk testleri](../../../tests/test_student.py)
- **Program ve dil.** Workspace örneğindeki müşteri WhatsApp üzerinden programı e-postayla istiyordu. Ajan artık istenen oturumları tarih, saat ve başvuru koşuluyla e-postalıyor. Bu talep sipariş açmıyor. Müşterinin Türkçe söylediği İngilizceye geçiş isteği sonraki sesli turda uygulanıyor. [Kanal testleri](../../../tests/test_site_contract.py)
- **WhatsApp ve izin.** Yalnızca WhatsApp isteyen müşteri güncel fiyatı ve kapanış sorusunu o konuşmada alıyor. Başka kanaldaki veya eski teklife ait cevap kapanışı onaylayamıyor. İzin confirm sırasında geri çekilirse açık rezervasyon bırakılıyor. [Mesaj ve izin testleri](../../../tests/test_site_contract.py)
- **Adet ve fiyat.** Üç ve on bilet isteyen müşterilere önce tek bilet satılıyordu. Artık adet teklif, rezervasyon ve makbuz boyunca korunuyor. Sonradan değişen adet için yeni toplam ve yeni onay gerekiyor. On bir bilet talebi ekibe devrediliyor. Bir kampanya teklif sırasında geçersizleşirse sunucunun bildirdiği diğer uygun indirim dikkate alınıyor. [Ticari işlem testleri](../../../tests/test_site_contract.py)
- **Envanter ve değerlendirme.** Teklif sırasında `TIER_SOLD_OUT` alınırsa satış kapanıyor. Sunucunun uygunluk reddi de satış akışını durduruyor. Değerlendirme aracı on açık senaryonun her birini veya tamamını seçebiliyor. [Sözleşme testleri](../../../tests/test_site_contract.py)

## Tekrarlama ve resmî ölçüm

```powershell
uv run pytest -q
uv run python -m eval.persona_suite --split all --compare eval/rounds/student-mock/sonuclar.json
```

Ölçüm Python 3.12.14 ve yerel HTTP mock’u ile yapıldı. Windows test ortamında asyncio uyandırması yerel bir pipe kullandı. Site incelemesi salt okunurdu. Resmî dev puanı, gizli koşudaki satın alma onayı olayının biçimi ve final performansı henüz ölçülmedi.
