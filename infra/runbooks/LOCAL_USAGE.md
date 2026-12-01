# Truven yerel kullanım rehberi

Bu rehber mevcut bilgisayardaki Docker Compose kurulumu içindir. Komutları Truven proje klasöründe çalıştırın. Docker Desktop açık olmalıdır.

## Başlatma ve durdurma

Mevcut kurulumunuzu başlatmak için:

```sh
docker compose up -d
docker compose ps
```

Varsayılan uygulama adresi [http://localhost:5173/](http://localhost:5173/), API hazırlık adresi [http://localhost:8000/ready](http://localhost:8000/ready)'dir. Portları değiştirdiyseniz `.env` içindeki `TRUVEN_WEB_PORT` ve `TRUVEN_API_PORT` değerlerini kullanın.

İlk kurulumda, yalnız `.env` henüz yoksa `.env.example` dosyasını `.env` olarak kopyalayın ve `docker compose up -d --build` çalıştırın. Mevcut `.env` dosyasını örnek dosyayla değiştirmeyin; bağlantı, parola ve isteğe bağlı AI ayarlarınız burada tutulur.

Kullanım sonunda servisleri durdurmak için:

```sh
docker compose stop
```

Tekrar açarken `docker compose up -d` kullanın. Durdurma, verilerin saklandığı volume'ları korur. Worker'ın yürüyen işi güvenli noktada bırakabilmesi için durdurma işleminin tamamlanmasını bekleyin; Compose worker için iki dakikaya kadar kapanış süresi tanır.

Kaynak kodu güncellendikten sonra uygulama image'larını yenilemek için:

```sh
docker compose up -d --build api worker web
```

## İlk analiz

1. Sol üstteki şirket seçiciden şirketinizi seçin veya ekleyin.
2. Ana sayfada **Yeni proje oluştur** ile proje adı ve isteğe bağlı amacını girin.
3. Projeyi açıp **Veri ekle** ile dosyalarınızı seçin. CSV, XLSX, JSON, PDF, PNG ve JPG/JPEG desteklenir. Varsayılan sınırlar dosya başına 50 MB, 1.000.000 satır ve XLSX için 15 sayfadır.
4. **Veri ve analiz** ekranında hazırlık sonucunu inceleyin. **Karar bekleyenler** varsa ilgili öneriyi okuyup karar verin. İnceleme kararı için yetkili oturum gerekir; token yapılandırılmadığında sistem karar isteğini reddeder.
5. Hazır verilerle analizi çalıştırın; **İçgörüler** ekranında bulguyu, kanıtı ve sınırlılıklarını inceleyin.
6. **Raporlar** ekranında hazırlanmış temiz sürüm veya doğrulanmış içgörü üzerinden çıktı oluşturun. Tamamlanan çıktı aynı projenin rapor listesinde indirilebilir.

Şirket ve proje seçimi veri kapsamını belirler. Yanlış projedeyseniz dosya yüklemeden önce bağlamı değiştirin. Tarayıcı sekmesini kapatmak arka plandaki işi iptal etmez; uygulamaya dönüp iş göstergesinden sonucu kontrol edebilirsiniz.

AI açıklamaları isteğe bağlıdır. Anahtar/model olmadan veri analizi ve raporlar çalışır; **AI ile açıkla** ve **Kanıta sor** yapılandırma gerektiğini bildirir. Kurulum için [README'deki NVIDIA bölümü](../../README.md#nvidia-ile-kanıt-temelli-ai) kullanılır.

## Arşivleme ve verilerin saklanması

Ana sayfadaki proje satırında **Arşivle**, projeyi aktif listeden arşivlenmiş listeye taşır. **Arşivlenmiş → Geri al** ile tekrar aktif edebilirsiniz; veri setleri, içgörüler ve raporlar korunur. İşlem başarısızsa satırdaki mesajı okuyup aynı eylemi yeniden deneyin.

**Sil**, ad yazarak onaylanan kalıcı silme işlemidir; arşivleme yerine kullanmayın. Açık işi bulunan projelerde önce işi tamamlamak veya iptal etmek gerekir.

| İçerik | Saklandığı yer |
| --- | --- |
| Şirketler, projeler, sürümler, işler ve çıktı kayıtları | PostgreSQL `postgres_data` volume'u |
| Ham dosyalar, temiz çıktılar ve rapor dosyaları | MinIO `minio_data` volume'u |
| Kalıcı kuyruk/AOF | Redis `redis_data` volume'u |
| Yerel bağlantı ve isteğe bağlı AI ayarları | Proje klasöründeki `.env` |

Normal kapatma için `docker compose stop` yeterlidir. `docker compose down --volumes` ve Docker Desktop'ta volume silme işlemleri bu verileri kaldırır; günlük kapatma adımı değildir.

Volume kalıcılığı ayrı bir yedek oluşturmaz. Mevcut projelerinizi yedeklemek için `python3 infra/scripts/local_backup.py` kullanın; komut kısa süreli bakım duruşu gerektirir. İçerik, saklama ve hata sonrası toparlanma [yerel yedek rehberinde](LOCAL_BACKUP.md) açıklanır. Dışarı indirdiğiniz raporlar tüm çalışma alanını geri yüklemeye yeterli değildir. [Yerel yayın provası](LOCAL_RELEASE_CHECK.md) ise yalnız sentetik verilerle çalışır.

## Sorun giderme

Önce servis durumuna bakın:

```sh
docker compose ps --all
```

API, worker, PostgreSQL, Redis ve MinIO için `healthy` beklenir. Web'in `running` olması yeterlidir; migration'ın `Exited (0)` olması normaldir. İlk açılışta bağımlılıkların hazır hale gelmesi zaman alabilir.

| Belirti | Kontrol ve sonraki işlem |
| --- | --- |
| Sayfa açılmıyor | Docker Desktop'ı ve `web` servisini kontrol edin. `.env` içinde web portu değişmişse doğru adresi açın. |
| API `503 not_ready` dönüyor | PostgreSQL, Redis ve MinIO durumuna bakın. Bağımlılıklar toparlanınca readiness kendiliğinden açılır. |
| İş uzun süre sırada kalıyor | Worker durumunu ve iş çekmecesindeki mesajı kontrol edin. `docker compose logs --tail 100 worker` ile son kayıtları inceleyin. |
| Bir istek hata veriyor | Ekrandaki tekrar deneme yolunu kullanın. API kayıtları için `docker compose logs --tail 100 api` çalıştırın. |
| Proje listesi boş görünüyor | Seçili şirketi, arama metnini ve aktif/arşivlenmiş filtresini kontrol edin. Yükleme hatası varsa önce **Tekrar dene** kullanın. |
| İnceleme kararı yetki hatası veriyor | Yetkili kullanıcı/token eşlemesini kontrol edin; `.env.example` ilgili ayarı açıklar. Yeni token tek başına veritabanı üyeliği oluşturmaz. |
| AI yapılandırılmadı mesajı var | İsteğe bağlı AI anahtarı/model ayarlarını kontrol edin; değişiklik sonrası API/worker'ı yukarıdaki build komutuyla yenileyin. |

## Geliştirme doğrulaması

Günlük kullanım için testleri çalıştırmanız gerekmez. Kod değişikliğinden sonra gerçek PostgreSQL/Redis/MinIO testleri için proje kökünde:

```sh
python3 infra/scripts/service_tests.py
```

Bu komut kendi geçici test ortamını oluşturup temizler; mevcut uygulamanın depolarını ve AI anahtarını kullanmaz. HTTP/worker, rapor indirme, restart ve geri yükleme provası için [LOCAL_RELEASE_CHECK.md](LOCAL_RELEASE_CHECK.md)'ye bakın.
