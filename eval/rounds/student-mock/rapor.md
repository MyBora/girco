# Student Pass yerel ölçümü

28 Kasım 2026. Başlangıçta yerel `feat/m2` ve GitHub dalı aynı commit’teydi (`6f55517`). Çalışma ağacı temizdi. Başlangıçta yeniden üretilen 100 vaka kaydı, Community Pass raporundaki kayıtlarla birebir eşleşti. Student Pass uygulamasının commit’i `8883ef6`.

| Yerel ölçüm | Başlangıç | Student Pass sonrası |
| --- | ---: | ---: |
| Geçen pytest testi | 186 | 207 |
| Beklenen başarısızlık | 4 | 2 |
| Bütün davranış kontrollerini geçen persona | 96/100 | 98/100 |
| Geliştirme grubu | 76/80 | 78/80 |
| Ayrı tutulan kontrol grubu | 20/20 | 20/20 |
| Persona koşusunda oluşan sipariş | 21 | 21 |

Yalnızca p018 ve p047 değişti. İkisi de doğru müşteri ve Student bileti için tek uygunluk başvurusu açtı, CRM’e başvuru kimliğini yazdı ve karar bekledi. Personaların her ikisinde de teklif, rezervasyon ve sipariş sayısı sıfırdı. Kalan iki beklenen başarısızlık Investor vakaları p061 ve p091. [Vaka sonuçları](sonuclar.json) · [Başlangıç referansı](../community-mock/sonuclar.json)

## Karşı örnekler ve sonuçları

İlk dört Student testi uygulama değişikliğinden önce aynı nedenle kırıldı. `lead_005` için beklenen `pass_student` başvurusu yerine boş bir başvuru listesi vardı.

- Kayıtta öğrenci doğrulaması eksikken müşteri, güncel öğrenci belgesi veya .edu doğrulaması gerektiğini öğrendi. Yeniden başlatılan işçi aynı bekleyen başvuruyu buldu ve ikinci bir bildirim göndermedi.
- İşçi, karar geldiğinde organizatörün başvuru listesindeki müşteri, bilet ve başvuru kimliğini eşleştirdi. Başka kayda ait onay ilerlemeyi sağlamadı. Ret, bildirim kanalı kapatılmışken de CRM’e işlendi.
- Uygunluk onayından sonra müşteri sessizken rezervasyon sayısı sıfır kaldı. Müşteri güncel teklifi kabul ettiğinde de ayrıca o teklife ait satın alma onay kaydı beklendi. Fiyat değişince yeni tutar bildirildi. Daha yeni koşul veya ret eski kabulü geçersiz kıldı.
- Ayrı bir kabul testinde geçerli iki onaydan sonra confirm yanıtı kaybedildi. Tekrar denemede tek rezervasyon ve tek `pending_approval` sipariş makbuzu oluştu. CRM siparişi onay bekliyor olarak gösterdi. Müşterisi, bileti, adedi, tutarı, ödeme veya sipariş durumu uyuşmayan makbuzlar insan incelemesine gitti. [Student testleri](../../../tests/test_student.py)

## Tekrarlama

```powershell
uv sync --locked --python 3.12
uv run pytest -q
uv run python -m eval.persona_suite --split all --compare eval/rounds/community-mock/sonuclar.json
```

Bu ölçümde Python 3.12.14 kullanıldı. Ortamda `uv` bulunmadığından yerel wheel dosyaları `uv.lock` içindeki SHA-256 özetleriyle doğrulandı ve ayrı bir sanal ortama çevrimdışı kuruldu. Windows test sürecinde asyncio’nun uyandırma sinyali yerel bir pipe üzerinden taşındı. HTTP istekleri bellekteki mock’a gitti. Uygunluk kararlarının zamanlamasını testler belirledi. Canlı organizatör sonucu ve ücretli model ölçümü bu turun kapsamı dışındaydı.
