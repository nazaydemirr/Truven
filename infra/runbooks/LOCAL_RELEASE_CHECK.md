# Yerel yayın provası

Prova, `.env.example` ile rastgele adlı ayrı bir Compose projesi ve boş volume'lar oluşturur. Mevcut `truven` ortamını kullanmaz. PostgreSQL/MinIO parolaları ve inceleme tokenı her çalıştırmada üretilir; gerçek bağlantı değişkenleri ve AI anahtarı devralınmaz. Tüm veriler sentetiktir, harici AI çağrısı kapalıdır ve yayınlanan portlar yalnız loopback'e bağlanır.

Proje kökünden, çalışan yerel Docker Desktop ve Python 3 ile:

```sh
python3 infra/scripts/local_release_check.py
python3 -m pytest infra/tests -q -o asyncio_default_fixture_loop_scope=function
```

İkinci komut yerel pytest kurulumu gerektirir. Prova aracı yalnız Python standart kütüphanesini, Docker Compose'u ve projenin mevcut image tanımlarını kullanır. Image'lar cache'te yoksa ilk çalışma daha uzun sürebilir.

## Kontroller

Prova, ayardan verilen `https://web.staging.example` origin'inin preflight isteğinin geçtiğini ve benzer görünümlü izin dışı bir origin'in reddedildiğini kontrol eder. İzinli yanıtta correlation ID okunabilir. Varsayılan web image'ının HTML ve aynı-origin API proxy'si de gerçek HTTP istekleriyle doğrulanır.

1. İki 30 satırlık CSV, gerçek HTTP import job uçlarından yüklenir; Redis worker'ı ve PostgreSQL/MinIO üzerinden kalıcı clean sürümler doğrulanır. Raw sürümden export isteğinin `422` aldığı kontrol edilir.
2. Sentetik bir inceleme öğesi oluşturulur. Tokensız karar `401` alır; workspace üyeliği bulunan test kullanıcısı onay verebilir ve öğe pending listesinden çıkar.
3. Kayıtlı tool analizi arka planda tamamlanır. Teknik bağlantının kapsamı ve deterministik, doğrulanmış içgörü kaydı kontrol edilir.
4. Temiz CSV/Excel, kanıt PDF, birleşik yönetici önizlemesi/PDF ve proje ZIP akışları job uçlarıyla çalıştırılır. Beş indirilebilir dosyanın biçimi kontrol edilir; başka projeden erişim `404` alır.
5. API ve worker yeniden başlatılır. Kalıcı rapor/içgörü kayıtları ve indirilen dosyaların SHA-256 özetleri aynı kalmalıdır.
6. Worker durdurulur. PostgreSQL custom-format dump ayrı `restore_check` veritabanına yüklenir; public schema içindeki her tablonun sıralanmış satır özeti kaynakla karşılaştırılır. MinIO nesneleri ayrı test bucket'ına okunup yeniden yazılır ve her nesnenin SHA-256 özeti karşılaştırılır.

## Kanıt ve temizlik

Sonuç `test-artifacts/local-release-check.json` dosyasına yazılır; `--output /mutlak/yol/sonuc.json` ile değiştirilebilir. Dosya kontrol sonuçları, sayılar, istek correlation ID'leri, zamanlar ve dump özeti içerir. Token, parola, dump veya dosya içerikleri kaydedilmez.

Başarıda ve normal hata durumunda yalnız o çalıştırmada üretilen Compose projesinin servisleri/volume'ları temizlenir. `cleanup_completed: false` varsa prova tamamlanmış sayılmaz; rapordaki tam proje adını kullanarak kalan kaynakları inceleyin. İşlem zorla sonlandırılırsa aynı temizlik kaydı kontrol edilmelidir.

## 28 Ekim 2026 sonucu

- Durum: başarılı; CORS ve web proxy kontrolleriyle 12 kontrolün tamamı geçti.
- Beş çıktı yeniden başlatma sonrasında birebir korunuyor.
- PostgreSQL: 29 tablo geri yüklemesi eşleşti.
- MinIO: 32 nesnenin içerik özeti eşleşti.
- İstek correlation ID'leri JSON kanıtında kaydedildi; geçici ortam temizlendi.
- Kanıt: [local-release-check.json](../../test-artifacts/local-release-check.json).

Bu, yerel logical restore ve nesne içerik bütünlüğü provasıdır. Production için point-in-time recovery, şifreli yedek saklama, retention, object metadata/policy geri yüklemesi, dış staging UAT ve rollback sorumlusu kararı ayrıca doğrulanmalıdır.
