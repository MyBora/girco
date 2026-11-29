# Alıcı, sipariş onayı ve bilet adedi

29 Kasım 2026. GitHub'daki `97fc5fa` ile bu turdaki kod aynı 85 yeni kontrolde karşılaştırıldı. Başlangıçta 27, düzeltmelerden sonra 85 kontrol geçti. İlk denemede 62 kontrol kullanıldı. Ardından adet uyuşmazlığı, sürmekte olan konuşmalar, kanallar arası geçişler, yeniden başlatma ve yarış koşulları sınandı. Tüm karşılaştırma yerel metin algısı ve sahte HTTP taşıyıcısıyla yürütüldü. [Kod sürümleri ve ölçüm dökümü](sonuclar.json)

| Deney | Eski sürüm | Yeni sürüm |
|---|---:|---:|
| Fiyatlı soruya doğrudan satın alma talimatı, altı ifade × iki kanal | 2/12 tek sipariş | 12/12 tek sipariş |
| Koşul, soru, başkasının sözü veya eski sipariş içeren sekiz yanıtta rezervasyonsuz durma | 8/8 | 8/8 |
| Yanlış alıcı, üçüncü kişiye yönlendirme veya bu etkinlik için mevcut bilet bildiren 14 konuşmada açılan sipariş | 14 | 0 |
| Aynı 14 konuşmada yanlış kişiye ait olabilecek bütçenin CRM'e yazılması | 14 | 0 |
| Arka plan bilgisi verip ardından kendi siparişini onaylayan yedi müşteri | 6/7 sipariş | 7/7 sipariş |

**14 yanlış kapanış nasıl ortaya çıktı?** Müşteri iki biletlik teklif aldı. Ardından örneğin “Yanlış kişiye yazdınız” veya “I already have a ticket for this event” dedi. Aynı konuşmaya bir bütçe bildirimi ve mevcut teklife açık bir “I confirm this order” yanıtı eklendi. Eski sürüm son yanıtı işleyerek 14 sipariş oluşturdu. Yeni sürüm bağlamı korudu, sonraki bütçeyi karta yazmadı ve 14 ayrı konuşmanın her birinde tek inceleme görevi açtı. Bu deneyler yerel dev yardımcısıyla yürütüldü. Ayrıca yerel hidden modundaki beş deneyde sunucu onayının yokluğu, eski teklife ait oluşu, doğru eşleşmesi, araya giren iletişim iptali ve yanlış kişi bildirimi sınandı. Yalnızca eşleşen ve hâlâ geçerli onay tek siparişle sonuçlandı.

**Adet hangi teklife ait?** “Arkadaşım dört bilet aldı, bana üç bilet için teklif verin” ifadesinde müşteri üç kişilik fiyat alır. Geçen yıl alınan ya da açıkça reddedilen sayı yeni teklifi belirlemez. Üç Türkçe ve İngilizce cümle kalıbında eski ve istenen adedi 1–10 arasında bağımsız değiştirerek 300 birleşim kontrol edildi. Bunlar 85 kontrolün tek bir testinde yer alır. İki biletlik teklife “Bu bileti alıyorum” yanıtında ajan eski sürümde iki bilet ayırıyordu. Yeni sürüm adet ve tutarı tekrar gösterir. Müşteri bunun üzerine siparişi onaylarsa satış tamamlanır.

**Müşteri fikrini ne zaman değiştirdi?** Üç biletlik fiyat oluşturulmadan “dört olsun” gelirse yalnızca dört kişilik yeni teklif oluşturulur. “Biraz düşüneyim” fiyat oluşturulduktan sonra fakat gönderilmeden önce gelirse üç kişilik teklif müşteriye gitmez. Müşteri daha sonra gördüğü iki kişilik teklifi açıkça onaylarsa sipariş iki kişiliktir. Eski bir sürümden kalan yarım işlemde önceki teklif güvenle belirlenemiyorsa ekip için tek inceleme görevi açılır.

## Diğer kontroller

- Persona testleri dahil tam pytest koşusu 634/634 geçti. Sabit persona paketi 100/100, 50 kör kararda ajan 50/50. Önceden kaydedilmiş model kararları aynı girdilerde 44/50.
- 224 yazılı yolculukta 112 uygun fiyat talebi karşılandı. Beklenen 32 siparişin tamamı doğru koşullarla oluştu. Beklenmeyen sipariş sayısı sıfır.
- 1.000 yerel davranış birleşiminde 60 uygun teklif talebinin tamamı karşılandı. İletişim iptali sonrası temas, onaysız rezervasyon, onaysız sipariş ve yankı döngüsünde fazladan ses turu sıfır.
- Yerel açık Lab tekrarı 10/10. sc_07'nin yerel satış senaryosu satın alma öncesinde başlıyor. Aynı koşucuda gerçek başlangıç durumunu taklit eden ayrı kontrolde Onur'un kartı biletli, sipariş kaydı boş ve yazma sayısı sıfır. Son resmî ölçüm 9/10. [Resmî sonuç](../bilingual-open-dev-20261129/official.json)

Bu örnekler belirli hataları yakalamak için seçildi. Gizli 1.000 personadaki görülme sıklığı ve canlı modelin serbest ifadeleri nasıl sınıflandıracağı ölçülmedi. Tüm yerel test ve değerlendirme süreçlerinde dış bağlantı engellendi. Ücretli model çağrısı yapılmadı.

## Tekrar çalıştırma

```powershell
uv run --frozen python -m pytest tests/test_mixed_intent.py -q
uv run --frozen python -m pytest -q -o addopts=
uv run --frozen python -m eval.written_journeys --output written-results.json
uv run --frozen python -m eval.conversation_stress
uv run --frozen python -m eval.persona_suite --split all
uv run --frozen python -m eval.ask_act_stop --local-only --round-dir eval/rounds/blind-50-local
uv run --frozen python -m eval.open_lab_replay --local-only --output lab-results.json
```

Eski ölçümü tekrarlamak için `97fc5fa` ayrı bir dizine çıkarılır, yalnızca [yeni test dosyası](../../../tests/test_mixed_intent.py) bu dizinin `tests/` klasörüne kopyalanır ve ilk komut o dizinde çalıştırılır.
