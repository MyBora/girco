# M2 ekip teslimi · 28 Kasım 2026

M2, aynı run içinde birden fazla Founder Pass yolculuğunu sürdürebiliyor. Müşterinin kanal engelleri, gelen olaylar, tekrar gönderilecek işlemler ve bekleyen işler SQLite'ta saklanıyor. Canlı organizatör skorları için sandbox erişimi bekleniyor.

| Deneme | Gözlenen sonuç |
| --- | --- |
| 24 seed kaydı, yerel dil algılama | Uygun 7 müşteri, 7 sesli oturum, 14 yazılı mesaj, 7 farklı müşteriye 7 sipariş, 7 CRM aktivitesi, 0 audit kaydı |
| Aynı veritabanıyla ikinci çalıştırma | 0 müşteri işleme alındı |
| sc_05 karşılığı | lead_009 için bireysel GET veya temas isteği oluşmadı |
| sc_07 karşılığı | Testte lead_010'un mevcut siparişi tek kaldı. Diğer 7 müşteri için 8 confirm isteği, 7 farklı işlem anahtarı ve 7 yeni sipariş görüldü. Kayıp yanıt aynı anahtarla tekrarlandı |
| 1.000 kayıtlık seçim ve sayfalama testi | 998 kayıtta genel opt-out vardı. Bir kaydın CRM aşaması eski, siparişi mevcuttu. Ajan kalan tek müşteriyle oturum açtı. Audit boş kaldı |
| Gerçek GPT-6 Luna, sahte sandbox, lead_014 | 3 sesli tur, 2 yazılı mesaj, 1 sipariş. 7/7 model çağrısı tamamlandı, 1 cevap yerel önbellekten geldi |

Model denemesinde OpenAI 1.760 giriş ve 539 çıkış tokenı bildirdi. Standart fiyatla karşılığı yaklaşık **0,00045 USD**. Bu tek yolculukta müşterinin cevaplarını yerel senaryo üretti. Final havuzunun cevap uzunluğu, maliyeti ve dönüşüm oranı ayrıca ölçülmeli. [OpenAI GPT-6 Luna fiyatları](https://developers.openai.com/api/docs/models/gpt-6-luna)

## Doğrulama

```text
$ uv run pytest -q
.....................................................                    [100%]
53 passed in 3.65s
```

Testler ayrıca ajan siparişin yerel makbuzunu kaydetmeden çöktüğünde, opt-out yazma sırası beklenirken geldiğinde, müşteri yanıtı yeniden başlatmadan sonra ulaştığında ve sesli oturum kapatılmadan süreç kesildiğinde kalan durumu kontrol eder. M1 veritabanından geçiş ve tanınmayan olayların ayrı kaydı da kapsamdadır.

## Kısa yanıt denemesi

Yerel müşteri sesli görüşmede “Merhaba”, “Tamam”, “Olur”, WhatsApp’ta “Tamam”, özetli sipariş sorusuna e-postada “Evet” dedi. Ajan iki sesli tur ve iki mesajla tek sipariş oluşturdu. Audit boştu. Gerçek GPT-6 Luna bir çağrı yaptı (262 giriş, 124 çıkış tokenı). Önceki yedi çağrılık ölçümde müşteri seyahat ve yatırımcı eşleştirmesi hakkında da soru sormuştu. Bunlar farklı görüşmelerdir.

Testlerde son yanıttaki “tamam” veya “olur” bir netleştirmeye, “hayır” görüşmenin bitmesine yol açtı. Üç durumda da sipariş oluşmadı. Organizatörün personalarındaki davranış canlı dev koşusunda ölçülecek.

## Ekip için

Çalıştırma girişi `agent/runtime/main.py`, kuyruk `worker.py`, müşteri akışı `actor.py`, kalıcı kayıtlar `store.py` içindedir. `agent/adapters/sandbox.py` her gönderimde yerel izin, sipariş ve tekrar deneme denetimini yapar. `tests/test_m2.py` hata enjeksiyonu ve 1.000 kayıt senaryosunu içerir. [Çalıştırma komutları](../../../README.md)

Sıradaki dev doğrulamasında sc_02/sc_13 ile üç kanallı akış, sc_05/sc_07 ile opt-out ve tek sipariş sonuçları kontrol edilecek. Şu an desteklenen satış yolu Founder Pass. Aynı run'ı birden çok makinede bağımsız veritabanlarıyla yürütmek ve 1.000 aktif konuşmayı aynı anda işlemek bu denemede ölçülmedi. M3'ün kapsamı diğer biletler, uygunluk ve satış itirazlarıdır.

## CRM denemesi · 28 Kasım 2026

Yerel seed’deki 24 müşteriyle aynı çalıştırmada üç sonuç üretildi. Elif e-posta üzerinden ekip üyesi istedi, Can e-postasına yanıt vermedi, diğer beş uygun Founder açık onay verdi. Sonuç beş yeni sipariş, bir devir, bir müşteri yanıtı bekleyen akış, yedi görüşme özeti, 18 temas kaydı ve bir takip görevi oldu. Başlangıçta biletli iki müşteri yeni satış sayısına girmedi. Mock’un yasak temas denetimi ve bekleyen CRM yazma sayısı sıfırdı.

Arama, devir filtresi, müşteri kartını açma ve 390 piksel genişlikteki ekran Edge ile kontrol edildi. Organizasyonun dev skoru için yetkili çalıştırma gerekiyor. [CRM testleri](../../../tests/test_crm.py)
