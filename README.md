# Truven

Truven, ham iş verisini güvenli import, temizleme, doğrulama ve kanıtlı içgörü akışına dönüştüren bir data intelligence workspace’idir.

## Kullanım Akışı

1. İlk girişte sol üstteki **Şirketler** alanından yalnızca şirket adını girerek ilk şirketinizi oluşturun.
2. Aynı menüden başka bir şirket ekleyin veya mevcut şirketi seçin.
3. Ana sayfadan seçili şirket için proje oluşturun. Her proje; kendi veri setleri, incelemeleri, içgörüleri ve raporları için ayrı bağlamdır.
4. Seçili projenin **Veri ve analiz** ekranında **Veri ekle** eylemini kullanın. Sistem import isteğine proje kimliğini ekler ve farklı workspace'e ait bir projeyi kabul etmez.

Kavramsal hiyerarşi: `Workspace → Şirket → Proje → Veri setleri / İncelemeler / İçgörüler / Raporlar`.

## Yerel Çalıştırma

Günlük başlatma/durdurma, ilk analiz, arşivleme, veri kalıcılığı ve sorun giderme için [yerel kullanım rehberini](infra/runbooks/LOCAL_USAGE.md) kullanın.

Mevcut projeleri yedeklemek için `python3 infra/scripts/local_backup.py` çalıştırın. Komut kısa süreli bakım duruşuyla üç yerel veri volume'unu alır ve servisleri yeniden açar; ayrıntılar [yerel yedek rehberinde](infra/runbooks/LOCAL_BACKUP.md).

1. İlk kurulumda, yalnız `.env` henüz yoksa `cp .env.example .env` ile yerel değişkenleri oluşturun. Mevcut ayar dosyanızı değiştirmeyin.
2. `docker compose up --build` komutunu çalıştırın.
3. API readiness: `http://localhost:8000/ready`; web uygulaması: `http://localhost:5173`.

`/health` yalnız API prosesinin canlılığını bildirir. `/ready`, kalıcı runtime'da PostgreSQL, Redis ve object storage bağlantılarını doğrular; bu bağımlılıklardan biri erişilemezken güvenli bir `503 not_ready` yanıtı verir ve bağlantılar geri geldiğinde otomatik toparlanır.

Compose; PostgreSQL, Redis, MinIO, API, worker ve web uygulamasını başlatır. Bu, mevcut tek çalışma ortamıdır; herhangi bir ücretli bulut kaynağı oluşturulmaz.
Yayınlanan portlar varsayılan olarak yalnız `127.0.0.1` arayüzüne bağlanır. Yerel port çakışmalarında `.env` içindeki `TRUVEN_API_PORT`, `TRUVEN_WEB_PORT` ve `TRUVEN_MINIO_CONSOLE_PORT` değerlerini değiştirin; farklı bir host arayüzüne açmak bilinçli olarak gerekirse `TRUVEN_BIND_HOST` değerini açıkça ayarlayın.
Web container'ı yalnız API ile ortak `edge` ağına katılır; PostgreSQL, Redis ve MinIO erişimi API/worker/migration/test servislerine ayrılmış `backend` ağında kalır.
API ve worker beklenmeyen proses çıkışlarında `unless-stopped` politikasıyla otomatik yeniden başlar; bilinçli Compose stop çağrısından sonra kapalı kalır. Worker'ın kalıcı lease, heartbeat ve startup recovery akışı yarım kalan işleri güvenli biçimde yeniden kuyruğa alır. Worker healthcheck'i ayrıca polling/recovery döngüsünün güncel heartbeat'ini ve PostgreSQL, Redis ile object storage erişimini doğrular; aktif uzun işlerde başarılı lease yenilemeleri heartbeat'i taze tutar.
Seçili projenin `/api/workspaces/{workspace_id}/projects/{project_id}/jobs` yanıtı geçmiş iş listesine ek olarak proje-kapsamlı `queued_count`, `running_count` ve `oldest_queued_at` özeti verir. Arayüz bu bilgiyi iş çekmecesinde kuyruk akışı veya artan iş yükü sinyali olarak gösterir; global Redis kuyruk boyutu workspace/proje sınırının dışına çıkarılmaz ve bu sinyal readiness yerine kullanılmaz.
PostgreSQL de aynı restart politikasını kullanır. Veriler `postgres_data` named volume'unda kalır; healthcheck yalnız veritabanı yeniden bağlantı kabul ettiğinde servisi healthy işaretler.
Redis kuyruğu da `unless-stopped` ile yeniden başlar. AOF verileri `redis_data` volume'unda tuttuğu için queue listesi ve dedup seti proses yeniden başladığında birlikte yüklenir.
MinIO object storage aynı politikayla yeniden başlar; bucket ve nesneler `minio_data` volume'unda korunur. Healthcheck yalnız S3 API yeniden hazır olduğunda servisi healthy işaretler.
Stateless Nginx web container'ı da `unless-stopped` kullanır; proses yeniden başladığında derlenmiş arayüzü sunmaya ve `/api` isteklerini API servisine yönlendirmeye devam eder.

## Taşınabilir Ortam Sözleşmesi

Uygulama bağlantılarını provider adı ve environment değişkenleriyle alır. Local Compose varsayılan olarak PostgreSQL, Redis, MinIO ve environment tabanlı secret çözümlemesi kullanır. Railway veya ileride başka bir sağlayıcıda aynı isimli değişkenler platformun secret/environment ayarlarından inject edilir; uygulama kodu değişmez.

- `TRUVEN_DATABASE_PROVIDER=postgresql`, `DATABASE_URL`
- `TRUVEN_QUEUE_PROVIDER=redis`, `REDIS_URL`
- `TRUVEN_OBJECT_STORAGE_PROVIDER=s3-compatible`, `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- `TRUVEN_SECRET_PROVIDER=environment`

Railway için henüz deploy işlemi yapılmaz; ilerideki düşük maliyetli staging akışı için [Railway runbook’u](infra/runbooks/RAILWAY.md) hazır tutulur.

Ayrı web/API adreslerinde web image'ına `VITE_API_ORIGIN`, API servisine `TRUVEN_CORS_ORIGINS_JSON=["https://web-adresi"]` verilir. Dolu API origin'i bağımsız web image'ı üretir; boş değer Local Compose proxy'sini kullanır. İzin listesi ve bağımsız Nginx kontrolü Railway runbook'unda açıklanır.

## NVIDIA ile Kanıt-Temelli AI

AI katmanı isteğe bağlıdır. Anahtar ve model adı boş kaldığında veri analizi, doğrulanmış içgörüler ve raporlar normal çalışır; yalnız AI ile açıklama ve Kanıta sor eylemleri güvenli biçimde “yapılandırılmadı” durumunu gösterir.

NVIDIA API Catalog anahtarını aldıktan sonra yalnız yerel `.env` dosyanıza şu değerleri ekleyin:

```env
TRUVEN_LLM_PROVIDER=nvidia
TRUVEN_LLM_API_KEY=nvapi-anahtariniz
TRUVEN_LLM_BASE_URL=https://integrate.api.nvidia.com/v1
TRUVEN_LLM_MODEL=build.nvidia.com üzerinde seçtiğiniz model kimliği
TRUVEN_LLM_TIMEOUT_SECONDS=45
TRUVEN_LLM_MAX_OUTPUT_TOKENS=900
```

Ardından API ve worker’a yeni değişkenlerin geçmesi için `docker compose up -d --build api worker` çalıştırın. Seçili projede doğrulanmış bir içgörüyü açıp **AI ile açıkla** eylemini kullanın veya **Kanıta sor** ekranında aynı projedeki doğrulanmış bir içgörüyü kaynak seçin.

Sistem ham dosya/satır verisi ya da PII göndermez; yalnız kanıt paketi özetini gönderir. Model yeni sayı hesaplayamaz, kesin nedensellik iddiası üretemez ve serbest SQL/Python/shell çalıştıramaz. NVIDIA API Catalog geliştirme erişiminde oran/kota sınırları olabilir; bu nedenle gerçek anahtar ile ilk kontrolünüz yalnız yapay veya PII içermeyen bir doğrulanmış içgörü üzerinde olmalıdır.

## Yerel Testler

```bash
python3 -m pip install -r requirements.txt -r backend/requirements-test.txt

TRUVEN_PYTHONPATH=/Users/nazlicanaydemir/Library/Python/3.9/lib/python/site-packages \
PYTHONPATH="$TRUVEN_PYTHONPATH:backend" python3 -m pytest backend/tests -q

(cd frontend && npm test -- --run && npm run build)

python3 infra/scripts/service_tests.py
```

Servisli test komutu her çalıştırmada ayrı bir geçici Compose projesi oluşturur. PostgreSQL, Redis ve MinIO yalnız test ağına bağlıdır; depolar bellekte tutulur. Sonuç başarılı veya başarısız olsa da geçici servisler temizlenir. Mevcut uygulamanın verileri ve AI anahtarları kullanılmaz. Komutları proje kökünden çalıştırın.

Gerçek HTTP/Redis worker akışları, rapor indirme, restart kalıcılığı ve PostgreSQL/MinIO geri yükleme için `python3 infra/scripts/local_release_check.py` çalıştırın. Bu komut sentetik verili ayrı bir geçici Compose ortamı oluşturup temizler; ayrıntılar [yerel yayın provasında](infra/runbooks/LOCAL_RELEASE_CHECK.md).

## Güvenlik Notu

`.env.example` yalnızca örnek değerler içerir. Yerel `.env` dosyanız gerçek parola ve API anahtarları içerebilir; source control’e yazılmaz.
