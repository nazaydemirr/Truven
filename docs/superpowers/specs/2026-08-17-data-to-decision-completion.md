# Veri–Karar Akışı Tamamlama Tasarımı

## Amaç

Seçili proje bağlamında gerçek veri önizlemesi, kalite/analiz çıktıları, proje özeti, içgörü, rapor ve insan karar akışını tutarlı ve denetlenebilir biçimde tamamlamak.

## Sınırlar

- Tüm veriler `workspace_id` ve `project_id` ile izole kalır.
- Arayüzde uydurma satır, sayaç, içgörü veya tarih gösterilmez.
- Özet bilgiler backend'de tek bir proje özeti sözleşmesinde toplanır; tarayıcı proje başına çoklu istekle sayım yapmaz.

## Paket 1 — Veri doğruluğu

Veri merkezi, seçili veri sürümünün gerçek sütunlarını ve sınırlı satır önizlemesini döndürür. Kalite profili gerçek satır/sütun sayılarıyla görünür. Dönüşümler yalnızca kalıcı temiz sürümlerde gösterilir; veri yoksa araçlar devre dışıdır.

## Paket 2 — Proje özeti

Şirket altındaki proje listesi tek bir özet API'sinden veri seti, içgörü, rapor, bekleyen karar sayısı ve son etkinlik zamanını alır. Durum sırası: `VERI_BEKLIYOR`, `ANALIZE_HAZIR`, `INCELEME_GEREKLI`, `GUNCEL`, `ARSIVLENDI`.

## Paket 3 — Sonuç ve karar deneyimi

Ana sayfa yalnızca seçili projenin en fazla üç kanıtlı içgörüsünü gösterir. Raporlar kaynak sürümü ve durumuyla listelenir. İnceleme kuyruğu kararın sebebini, etkisini ve önerilen değişikliği gösterir. Her ekran doğru boş/hata durumuna sahiptir.

## Doğrulama

İki şirket, birden fazla proje ve kontrollü CSV ile: kapsam izolasyonu, önizleme, kalite, analiz, içgörü, inceleme, export ve arşiv senaryoları API ve tarayıcı testleriyle doğrulanır.
