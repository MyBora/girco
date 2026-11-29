# A–D entegrasyonu · 29 Kasım 2026

**Ölçülen değişiklik.** Sipariş onayı sunucuya ulaştığı hâlde yanıt kaybolursa ve iletişim izni hemen ardından geri çekilirse, ajan mevcut siparişi takip edebilmeli. Deney aynı test dosyası ve aynı beklenen sonuçlarla önce `e179afe`, sonra `353546e` üzerinde yerel HTTP simülatöründe çalıştırıldı.

| Önceden sabitlenen vaka | e179afe | 353546e | Doğrulanan sonuç |
| --- | --- | --- | --- |
| Student Pass makbuzu ikinci sorguda görünüyor | Kaldı | Geçti | Var olan sipariş bulundu. CRM, organizatör incelemesini beklediğini gösterdi. |
| Makbuz üç sorguda da görünmüyor | Kaldı | Geçti | Ekip için tek inceleme görevi açıldı. Ajan siparişi başarılı saymadı. |
| İki müşteri aynı son bileti onaylıyor | Geçti | Geçti | Tek bilet ve tek sipariş oluştu. Diğer müşterinin CRM kaydına stok sonucu işlendi. |

İlk iki vakada sunucuya yalnızca ilk sipariş onayı gönderildi. İletişim izni geri çekildikten sonra müşteriye yeni gönderim yapılmadı. Üç vakadan ikisi düzeldi, önceden geçen vaka korundu. [Kullanılan test](../../../tests/test_strategy_recovery.py) · [Vaka bazında JSON](sonuclar.json)

**Yerel doğrulama.** Standart `pytest -q` çalışmasında 159 test geçti. İsteğe bağlı 100 persona vakası seçimin dışında kaldı. Program teslimi, talebe özel dil, bütçe kaynağı, ödeme verisinin maskelenmesi ve kısa onayın bağlamı da test edildi. Organizatörün dev veya gizli ortamında bu sürüme ait puan ölçülmedi. [Müşteri isteği testleri](../../../tests/test_strategy_requests.py)

Üç eşleştirilmiş vakayı tek başına çalıştırmak için:

```sh
uv run pytest -q tests/test_strategy_recovery.py -k "reconcile_after_consent or two_approved_buyers"
```
