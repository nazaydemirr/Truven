# Truven

**Ham iş verisinden, kaynağına kadar izlenebilen içgörülere ve raporlara.**

Truven, farklı dosyalardan gelen veriyi şirket ve proje bazında düzenleyen bir veri analizi çalışma alanıdır. Kaynak dosyayı saklar, temizlenmiş sürümler üretir ve insan kararı gereken durumları incelemeye açar. Bir bulguya baktığınızda hangi veriye dayandığını, nasıl hesaplandığını ve hangi sınırlamalarla yorumlanması gerektiğini görebilirsiniz.

[Hızlı başlangıç](#hızlı-başlangıç) · [Örnek analiz](#örnek-analiz) · [Mimari](#mimari) · [Geliştirme](#geliştirme-ve-testler)

## Uygulamadan ekranlar

![Truven proje genel bakışı](docs/images/proje-genel-bakis.jpg)

*Proje genel bakışı, seçili projenin kaynaklarını ve analiz durumunu bir araya getirir.*

![Truven Veri ve analiz ekranı](docs/images/veri-ve-analiz.jpg)

*Veri ve analiz ekranında kaynak dosyaları, hazırlık sonuçlarını ve analiz adımlarını takip edebilirsiniz.*

![Truven İçgörüler ekranı](docs/images/icgoruler.jpg)

*İçgörüler ekranı, bulguları ve bunların dayandığı kanıtları gösterir. Görsellerde sentetik demo verisi kullanılmıştır.*

## Neler yapabilirsiniz?

| Aşama | Truven’de yapabilecekleriniz |
| --- | --- |
| **Kaynakları ekleme** | CSV, XLSX ve JSON verilerini içe aktarın. PDF, PNG ve JPEG dosyalarından metin ve incelenebilir tablo adayları çıkarın. |
| **Veriyi hazırlama** | Sütun tiplerini, eksik değerleri ve tekrarları inceleyin. Temizleme planı uygulandığında ayrı bir veri sürümü oluşur ve kaynak dosya korunur. |
| **İnceleme** | Karar gerektiren temizleme, tablo çıkarımı ve veri birleştirme önerilerini ilgili proje içinde değerlendirin. |
| **Analiz ve doğrulama** | Hazırlanmış veri üzerinde analiz çalıştırın. Bulguları kullanılan veri, hesaplama ve sınırlamalarla birlikte inceleyin. Arka plan işlerinin durumunu üst çubuktan izleyin. |
| **Raporlama** | Temiz veriyi dışa aktarın, doğrulanmış bulgulardan PDF rapor hazırlayın veya proje çıktılarından ZIP paketi oluşturun. |
| **Yapay zekâ desteği** | NVIDIA bağlantısı yapılandırıldığında doğrulanmış bir bulguyu açıklatın veya **Kanıta sor** ile bulgunun kapsamına ilişkin soru sorun. |

Varsayılan yükleme sınırları dosya başına 50 MB, 1.000.000 satır ve XLSX dosyası başına 15 çalışma sayfasıdır.

## Hızlı başlangıç

Git ve Docker Compose gerekir. Docker Desktop kullanıyorsanız başlatın. Depoyu GitHub’dan alıyorsanız hesabınızın özel depoya erişimi olmalıdır.

```sh
git clone https://github.com/nazaydemirr/Truven.git
cd Truven
test -f .env || cp .env.example .env
docker compose up -d --build
docker compose ps --all
```

| Adres | Ne için kullanılır? |
| --- | --- |
| [http://localhost:5173](http://localhost:5173) | Truven web uygulaması |
| [http://localhost:8000/docs](http://localhost:8000/docs) | Etkileşimli FastAPI dokümantasyonu |
| [http://localhost:8000/ready](http://localhost:8000/ready) | PostgreSQL, Redis ve nesne depolama hazırlık kontrolü |
| [http://localhost:9001](http://localhost:9001) | MinIO yönetim konsolu |

İlk açılışta imajlar oluşturulur ve `migrate` servisi PostgreSQL şemasını hazırlar. Bu servisin `Exited (0)` durumuna geçmesi normaldir. `/ready` başarılı yanıt verdiğinde uygulamayı açabilirsiniz.

## Örnek analiz

1. Sol üstteki şirket seçiciden bir şirket ekleyin ve **Yeni proje oluştur** ile bir proje açın.
2. Projede **Veri ekle** düğmesine basın. Ekran görüntülerindeki örneği denemek için [sentetik bölgesel satış verisini](docs/examples/bolgesel-satislar.csv) indirin ve yükleyin.
3. **Veri ve analiz** ekranında yüklemeyi ve hazırlık sonucunu inceleyin. **Karar bekleyenler** bölümünde bir öğe varsa ilgili öneriyi değerlendirin. İnceleme kararı için yetkili oturum gerekir. [Yerel kullanım rehberi](infra/runbooks/LOCAL_USAGE.md)
4. Hazır veri üzerinde analizi çalıştırın. İş ilerlemesini üst çubuktaki arka plan işleri göstergesinden izleyebilirsiniz.
5. **İçgörüler** ekranında bulguyu ve dayandığı kanıtı açın. Sonucu paylaşmak için **Raporlar** ekranından uygun çıktıyı oluşturun.

Şirket ve proje seçimi, göreceğiniz veri setlerini, incelemeleri, içgörüleri ve raporları belirler. Arka plan işleri tarayıcı sekmesi kapansa da devam eder.

## Mimari

```mermaid
flowchart LR
    Browser["Tarayıcı"] --> Web["React · TypeScript · Nginx"]
    Web -->|"/api"| API["FastAPI"]
    API -->|İş kaydı| PG[("PostgreSQL")]
    API -->|Kuyruğa al| Redis[("Redis")]
    API --> MinIO[("MinIO")]
    Redis --> Worker["Python worker"]
    Worker --> PG
    Worker --> MinIO
    Worker --> DuckDB["DuckDB ve analiz servisleri"]
    API -.-> NVIDIA["NVIDIA API · isteğe bağlı"]
    Worker -.-> NVIDIA
```

| Bileşen | Sorumluluk |
| --- | --- |
| **Web** | React ve TypeScript arayüzünü sunar. Nginx, yerel Compose ortamında `/api` isteklerini FastAPI’ye yönlendirir. |
| **API ve worker** | API proje kapsamını, istekleri ve iş kayıtlarını yönetir. Worker uzun süren veri hazırlama, analiz ve dışa aktarma işlerini arka planda yürütür. İş sahipliği ve heartbeat, yeniden başlatma sonrası yarım kalan işlerin toparlanmasını sağlar. |
| **PostgreSQL ve Redis** | PostgreSQL şirketleri, projeleri, sürümleri ve iş kayıtlarını saklar. Redis, kalıcı arka plan iş kuyruğunu tutar. |
| **MinIO ve DuckDB** | MinIO ham dosyaları, temiz çıktıları ve raporları saklar. DuckDB, analiz servislerinde veri sorgulamak için kullanılır. |

Kodun ana giriş noktaları [web uygulaması](frontend/src/App.tsx), [API](backend/app/main.py) ve [worker](backend/app/worker/__main__.py) dosyalarıdır. Veritabanı migrasyonları [backend/migrations](backend/migrations), çalıştırma ve bakım rehberleri [infra/runbooks](infra/runbooks) altında yer alır.

## Yapılandırma

Yerel ayarlar proje kökündeki `.env` dosyasından okunur. Değişkenlerin açıklamaları ve örnek değerleri [.env.example](.env.example) dosyasında bulunur.

| Ayar | Kullanım |
| --- | --- |
| `TRUVEN_WEB_PORT`, `TRUVEN_API_PORT`, `TRUVEN_MINIO_CONSOLE_PORT` | Port çakışmalarında yerel adresleri değiştirir. |
| `TRUVEN_BIND_HOST` | Yerel servislerin bağlandığı adresi belirler. Varsayılan değer `127.0.0.1`’dir. |
| `TRUVEN_AUTH_TOKEN_SUBJECTS_JSON` | Yerel inceleme kararları için token’ı mevcut kullanıcı kimliğiyle eşleştirir. İlgili çalışma alanı üyeliği ayrıca gerekir. |
| `DATABASE_URL`, `REDIS_URL`, `S3_ENDPOINT_URL`, `S3_BUCKET` | Kalıcı servislerin bağlantı ayarlarıdır. Yerel Compose bağlantıları varsayılan olarak kendi servislerine yönlendirir. |

Gerçek parolaları ve API anahtarlarını yerel `.env` dosyasında veya dağıtım ortamının gizli değişkenlerinde saklayın. Web ve API ayrı adreslerde çalışacaksa web imajındaki `VITE_API_ORIGIN` ile API’deki `TRUVEN_CORS_ORIGINS_JSON` ayarlarını eşleştirin. [Dağıtım rehberi](infra/runbooks/DEPLOYMENT.md) · [Railway staging rehberi](infra/runbooks/RAILWAY.md)

### NVIDIA ile kanıt temelli AI

AI anahtarı ve model boşken veri hazırlama, analiz ve raporlama kullanılabilir. **AI ile açıkla** ve **Kanıta sor** özelliklerini açmak için yerel `.env` dosyasında şu alanları doldurun.

```dotenv
TRUVEN_LLM_PROVIDER=nvidia
TRUVEN_LLM_BASE_URL=https://integrate.api.nvidia.com/v1
TRUVEN_LLM_API_KEY=
TRUVEN_LLM_MODEL=
```

`TRUVEN_LLM_API_KEY` alanına NVIDIA API Catalog anahtarınızı, `TRUVEN_LLM_MODEL` alanına seçtiğiniz model kimliğini girin. Ardından `docker compose up -d api worker` ile ayarları uygulayın.

**AI ile açıkla** ve **Kanıta sor**, doğrulanmış bulgunun kanıt özetini kullanır. Hesaplamalar analiz servislerinde yapılır. Ham satırlar ve kişisel veri içeren kanıtlar bu açıklama akışında sağlayıcıya gönderilmez.

## Geliştirme ve testler

Container imajları backend için Python 3.11, frontend için Node.js 24 kullanır. Aşağıdaki yerel komutları proje kökünden çalıştırın.

**Backend ve altyapı testleri**

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r backend/requirements-test.txt
PYTHONPATH=backend python -m pytest backend/tests infra/tests -q
```

Bazı belge ve OCR testleri için yerel ortamda Tesseract ve Poppler gerekir. Docker backend imajı bu araçları içerir.

**Frontend testleri ve derleme**

```sh
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

**Kalıcı servis ve yayın kontrolleri**

```sh
python3 infra/scripts/service_tests.py
python3 infra/scripts/local_release_check.py
```

İlk komut PostgreSQL, Redis ve MinIO entegrasyonlarını geçici bir Compose ortamında test eder. İkinci komut HTTP üzerinden analiz, arka plan işleri, rapor indirme, yeniden başlatma sonrası kalıcılık ve geri yüklemeyi sentetik veriyle doğrular. [Kabul matrisi](docs/ACCEPTANCE_MATRIX.md) · [Yayın provası](infra/runbooks/LOCAL_RELEASE_CHECK.md)

## Yerel bakım

| İhtiyaç | Komut |
| --- | --- |
| Servislerin ve migration’ın durumunu kontrol etme | `docker compose ps --all` |
| API ve worker günlüklerini inceleme | `docker compose logs --tail 100 api worker` |
| Kod değişikliklerinden sonra imajları yenileme | `docker compose up -d --build api worker web` |
| Servisleri durdurma | `docker compose stop` |
| Yerel veri yedeği alma | `python3 infra/scripts/local_backup.py` |

PostgreSQL, Redis ve MinIO verileri adlandırılmış Docker volume’larında saklanır. `docker compose stop` bu verileri korur. Yedekleme kısa bir bakım duruşu gerektirir. [Yerel kullanım](infra/runbooks/LOCAL_USAGE.md) · [Yedekleme ve geri yükleme](infra/runbooks/LOCAL_BACKUP.md)
