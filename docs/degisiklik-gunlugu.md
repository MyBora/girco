# Değişiklik Günlüğü (eval turları)

> 05 §7.2 biçiminde, her eval turundan sonra en üste eklenir. Kural ihlali düzeltmeleri önce gelir. Yarışma kuralları asla gevşetilmez.

<!--
## vX.Y — <gerçek saat> / run saati <clock.now>
- Ne:
- Neden: (birincil neden + sıklık; kanıt: lead_id tur/mesaj id)
- Hipotez:
- Dev Lab (/dev/evaluate): önce → sonra (pass, score)
- Simülatör: ihlal, pass^5
- A/B (n = …/…): fark ± güven aralığı
- Karar: korundu / geri alındı
-->

## 28 Kasım 2026 · Demo panosu ve jüri senaryosu

Salt okunur Command Center panosu eklendi. Ajan koduna dokunulmadı. Pano ajanın SQLite durumunu ve sandbox'ı yalnızca okur, aday adımları ajanın kendi `authorize` kapısıyla denetler. Fault lab gerçek işçiyi ayrı bir mock veritabanında çalıştırıyor: kayıp confirm yanıtında iki istek, tek anahtar, tek sipariş; çift olayda 36 olay sunuldu, 18'i saklandı. 3 dk 45 sn'lik jüri senaryosu mock'ta prova edildi, canlı satış 39 saniye sürdü. Resmî dev koşusu kipi anahtar olmadığı için prova edilmedi. [Pano](../dashboard/README.md) · [Senaryo](teslim/demo-senaryosu.md) · [Testler](../tests/test_dashboard.py)

## 28 Kasım 2026 · Community Pass

Community bileti için yerel ses, WhatsApp, e-posta ve doğrulanmış sipariş akışı eklendi. Yazılı teklifte sunucunun tutarı kullanılıyor. Bilet tercihi değişirse ekip için görev açılıyor. p028 ve p075 geçti, kalan 98 vakanın sonuçları korundu. [Ölçüm](../eval/rounds/community-mock/rapor.md)

## 28 Kasım 2026 · Gizli koşuda Founder siparişi

Önceki işçi gizli koşuyu başlarken reddediyordu. Açıkça seçilen gizli kipte dev yardımcısı kapalı kalıyor ve işçi eşleşen sunucu onayını bekliyor. Yerel testte kayıp confirm yanıtı ve yeniden başlatma sonrasında tek sipariş oluştu. 100 personanın sonuçları kayıtlı referansla eşleşti. [Koşu raporu](../eval/rounds/hidden-mock/rapor.md)

## 28 Kasım 2026 · 100 persona ile kapanış denetimi

Yerel değerlendirme 80/100’den 94/100’e çıktı. Sistem mesajını müşteri onayı sayma, diğer kanaldaki daha yeni müşteri sözünü kaçırma ve düşen bütçeyle sipariş açma düzeltildi. İzin ve temsilci ifadeleri genişletildi. Çelişkili hold veya sipariş makbuzu insan incelemesine gidiyor. Altı açık vaka diğer biletlerin uygunluğu ve satış akışını bekliyor. [İnceleme ve tekrar çalıştırma](../eval/rounds/persona-review/rapor.md)

## 28 Kasım 2026 · CRM kayıtları ve ekibe devir

Görüşme sonunda özet, kanal değişikliğinde müşteri sözü, teklif tesliminde mesaj kimliği ve sipariş doğrulamasında onay kanıtı kaydediliyor. CRM yazmaları müşteri akışıyla aynı SQLite işleminde sıraya giriyor. Çakışan kart sürümü yeniden okunuyor ve ekip arkadaşının notu korunuyor. Sesli oturumda doğrudan e-posta talebi ve insana devir artık ayrı sonuçlar. [Sözleşme ve kesinti testleri](../tests/test_crm.py)

## 28 Kasım 2026 · Organizatör örnekleriyle sözleşme testi

Yayımlanmış yedi OpenAPI örneği kaydedildi. Mock teklifin fiyat dökümü, ilk sesli tur, hold sonrası envanter ve siparişlerin durum kaydındaki biçimiyle hizalandı. Yerel devredeki lead_014 için indirimli tutar 231,20 USD, hold sonrası müsaitlik 127, sipariş sayısı bir ve audit kaydı sıfır. [Test](../tests/test_contract.py)

## 28 Kasım 2026 · Kısa müşteri yanıtları

“Teklif ister misiniz?” sorusuna gelen “olur” teklif talebi olarak, “E-postayla göndereyim mi?” sorusuna gelen “tamam” e-posta isteği olarak işleniyor. Sipariş özetine gelen “tamam” için ajan bir kez netleştirme istiyor. “Hayır” geldiğinde duruyor. Mevcut yolculukların mesaj metinleri tekrar gönderim için korunuyor.

Yerel müşteri senaryosunda gerçek GPT-6 Luna ile iki sesli tur, iki yazılı mesaj, bir model çağrısı ve açık “Evet” sonrası tek sipariş gözlendi. [Deneme kaydı](../eval/rounds/m2-mock/rapor.md)

## 28 Kasım 2026 · M2 kuyruk ve yeniden başlatma

Üç kanallı Founder akışına müşteri başına seri yürütme, ortak olay imleci, kalıcı kanal engelleri ve run saatini kullanan bekleme kuyruğu eklendi. Kayıp confirm yanıtı, oturum kapatılmadan önce çökme ve yazma sırası beklerken gelen opt-out ayrı testlerle doğrulandı. Tek gerçek model denemesinde yedi çağrı tamamlandı. [M2 raporu](../eval/rounds/m2-mock/rapor.md)

## 28 Kasım 2026 · M0–M1 yerel doğrulama

- Founder yolculuğu üç sesli tur, bir WhatsApp, bir e-posta ve 231,20 USD tutarında tek mock siparişle tamamlandı. Kaynak teklif ve onaylanan adet müşteri kaydına bağlandı.
- Kayıp confirm yanıtı ve yerel kayıt öncesi süreç çökmesi ayrı testlerde denendi. İkisinde de aynı anahtarla devam edilerek tek sipariş doğrulandı. Genel opt-out müşterisi için başlangıç verisi yüklendikten sonra sıfır istek çıktı.
- Koşullu kabul, iletişimi durdurma, yanlış bağlamda evet, bayat teklif, dolu bilet, çift olay, 429 sonrası değişen izin ve reddedilen onay için testler eklendi.
- Ölçüm yerel mock'a aittir. Gerçek model karşılaştırması ve organizatörün sc_02/sc_13 sonuçları bekliyor.
