# Yerel proje yedeği

`local_backup.py`, çalışan yerel Compose kurulumunun PostgreSQL, Redis ve MinIO volume'larını tek bakım aralığında yedekler. Python 3, Docker Desktop ve mevcut yerel kurulumun image'ları yeterlidir; yeni paket veya image indirmez. macOS/Linux üzerinde çalışır.

## Yedek alma

Uygulamada yeni işlem başlatmayı bırakın ve proje kökünde çalıştırın:

```sh
python3 infra/scripts/local_backup.py
```

Komut önce altı servisin çalıştığını, sağlıklı olduğunu ve mevcut Compose ayarlarıyla eşleştiğini kontrol eder. API/worker bağlantılarının yerel depolara işaret etmesini, üç named volume'un beklenen container'a bağlı olmasını ister. Dış PostgreSQL/Redis/S3 bağlantıları, bind mount, harici volume veya kısmi/stale kurulum varsa servisleri durdurmadan reddeder.

Kontroller geçerse web, API, worker ve depolar durdurulur. Depoların düzgün kapandığı doğrulanır; volume'lar salt okunur mount ile ayrı arşivlere alınır. Ardından depolar ve uygulama servisleri açılır; API/worker healthcheck'leri beklenir. Bu aralıkta uygulamaya erişilemez. İşlem sırasında terminali veya Docker Desktop'ı kapatmayın.

Başarılı sonuç `backups/truven-<UTC-zamanı>-<rastgele-kimlik>/` altında oluşur. Aynı isimli dosyanın üzerine yazılmaz; ikinci eşzamanlı yedekleme reddedilir. Başka konum veya Compose proje adı kullanmak için:

```sh
python3 infra/scripts/local_backup.py --output-dir /mutlak/yedek/klasoru --project mevcut-proje-adi
```

Özel ortam dosyası varsa `--env-file /mutlak/yol/.env` ekleyin. Veritabanı/uygulama ayarlarını değiştirdiyseniz önce [yerel kullanım rehberindeki](LOCAL_USAGE.md) güncelleme komutuyla çalışan servisleri ayarlarla eşleştirin.

## Yedek içeriği

| Dosya | İçerik |
| --- | --- |
| `postgres.tar.gz` | PostgreSQL veri klasörü, metadata ve iş kayıtları |
| `redis.tar.gz` | Redis kalıcı kuyruk/AOF verileri |
| `minio.tar.gz` | Ham dosyalar, temiz çıktılar, raporlar ve MinIO verileri |
| `compose.config.json` | Yedek anındaki çözümlenmiş Compose ayarları |
| `manifest.json` | Tamamlanma durumu, image kimlikleri, dosya boyutları ve SHA-256 özetleri |

Yedek klasörü `700`, dosyaları `600` izinleriyle oluşturulur. Yedek şifreli değildir; gerçek veri ve çözümlenmiş ayarlardaki parola/API anahtarlarını içerebilir. `backups/` kaynak kontrolü ve Docker build context'i dışında tutulur. Özel hedef seçerseniz aynı dışlama sorumluluğu o konum için geçerlidir. Yedeği paylaşmayın; gerektiğinde şifreli, erişimi sınırlı ayrı bir depoda saklayın.

Bu fiziksel volume formatıdır. Geri yükleme aynı platformdaki uyumlu servis image'larını gerektirir; manifest image kimliklerini kaydeder ama image dosyalarını veya uygulama kaynak kodunu arşivlemez. Image'ları/uygulama sürümünü yedekle birlikte erişilebilir tutun. Yeni PostgreSQL major sürümüne doğrudan veri klasörü aktarımı yapmayın.

## Hata veya kesinti

Arşivleme başarısız olsa veya `Ctrl+C` ile kesilse de komut servisleri yeniden başlatmayı dener. Docker daemon'ının kapanması, disk dolması, bilgisayarın kapanması veya zorla proses öldürülmesi bu toparlanmayı engelleyebilir. Böyle bir durumda:

```sh
docker compose ps --all
docker compose up -d
```

Başarı için `manifest.json` içinde `status: complete` bulunmalı ve `INCOMPLETE` işareti kalmamalıdır. Yarım klasör geri yükleme kaynağı olarak kullanılmaz; hata giderildikten sonra yeni yedek alınır. Kısmi dosyalar otomatik silinmez. Kilit dosyası `.local-backup.lock` normal çıkışta kalabilir; dosyanın varlığı çalışan kilit anlamına gelmez, işletim sistemi kilidi proses kapanınca bırakır.

## Geri yükleme doğrulaması

Tekrarlanabilir sentetik prova:

```sh
python3 infra/scripts/local_backup_check.py
```

Prova iki rastgele adlı, ayrı Compose projesi kullanır. İlkinde sentetik import/analiz/rapor verisi ve Redis kontrol kayıtları oluşturur, yukarıdaki gerçek backup komutunun uygulamasını çalıştırır. Üç arşivi ikinci projenin yeni volume'larına yükler. PostgreSQL tablolarının sıralı satır özetlerini, Redis key/value içeriklerini ve her MinIO nesnesinin byte özetini karşılaştırır. Kaynak ortamın yedek sonrası değişmediğini de kontrol eder.

Sonuç `test-artifacts/local-backup/restore-check.json` altında tutulur. Prova kendi servislerini, volume'larını ve sentetik yedeğini temizler; mevcut kullanıcı uygulamasını durdurmaz ve mevcut projeleri yedeklemez. `cleanup_completed: true` olmalıdır. İlk çalışmada image build gerekebilir.

Gerçek bir yedeği geri yüklerken kaynak klasörü koruyun; SHA-256 özetlerini doğrulayın, manifestteki image'larla **yeni ve boş** volume'lar kullanan ayrı bir Compose projesi kurun. Uygulama/veri servisleri kapalıyken üç arşivi karşılık gelen volume'lara açın; çözümlenmiş ayarlardan veritabanı ve storage kimlik bilgilerini aynı tutup host portlarını ayırın. Sonra servisleri açıp readiness, proje/dosya/rapor erişimini kontrol edin. Bu komut mevcut uygulama volume'larının üzerine otomatik geri yükleme yapmaz. Kullanıcı verisini değiştiren gerçek geri yükleme ayrı bir bakım işlemidir.
