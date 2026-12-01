# Truven Deployment Runbook

Bu runbook sağlayıcıdan bağımsızdır. Mevcut çalışma ortamı yalnızca local Docker Compose’tur; bu belge hiçbir bulut kaynağı oluşturmaz. Dışarıdan erişilebilir ilk staging gerektiğinde, düşük maliyetli ilk aday Railway’dir; ayrıntı için [RAILWAY.md](RAILWAY.md) kullanılır.

## Ortamlar

- **Staging:** Production’a eş değer migration, secret referansı, object storage retention ve worker topology ile yayın öncesi test ortamı.
- **Production:** API ve worker ayrı deploy edilir; PostgreSQL, queue ve object storage yalnızca private ağdan erişilir.

## Railway Servis Ayrımı

- `web` production static artifact'ını Nginx ile sunar ve yalnız `VITE_API_ORIGIN` build arg'ını alır.
- `api` public route ile çalışır; `/health` proses liveness, `/ready` ise PostgreSQL, Redis ve object storage bağımlılıklarını kapsayan traffic readiness kontrolüdür.
- `worker` `python -m app.worker` komutuyla private çalışır; public route almaz. `python -m app.worker.health` döngü heartbeat'ini ve PostgreSQL, Redis, object storage bağımlılıklarını doğrular.
- `migrate` `python -m app.migrate` komutunu release aşamasında tek kez çalıştırır; public route almaz.

## Secret Yönetimi

- `DATABASE_URL`, queue URL, storage anahtarları, OAuth/LLM sağlayıcı anahtarları yalnızca merkezi secret manager referansı olarak inject edilir.
- Secret’lar `.env.example`, kaynak kodu, image layer, log, audit event veya product event içine yazılmaz.
- Deploy öncesi secret scan çalıştırılır; rotasyon ve erişim sahibi kaydı oluşturulur.

## Migration

1. Staging veritabanı yedeğinin restore edilebilir olduğunu doğrula.
2. Migration’ları tek writer release job ile sırayla uygula.
3. API/worker yeni şemaya uyumlu healthcheck ve smoke testlerini çalıştır.
4. İleriye dönük uyum yoksa production migration’ını durdur; şema değişimini ayrı release’e böl.

## Staging Doğrulaması

1. `/health` ve `/ready` endpoint’lerini doğrula; PostgreSQL, Redis ve object storage'ı ayrı ayrı keserek `/health` yanıtının `200`, `/ready` yanıtının hızlı bir `503` kaldığını ve her recovery sonrasında `/ready` yanıtının tekrar `200` olduğunu kanıtla.
2. Worker healthcheck'inin healthy olduğunu doğrula; worker prosesini geçici duraklatınca stale heartbeat nedeniyle, bağımlılıklardan birini kesince provider kontrolü nedeniyle kapanmalı ve her iki recovery sonrasında aynı proses üzerinde yeniden healthy olmalıdır.
3. Worker geçici dururken izole bir projede iş kuyruğa al; proje jobs endpoint'inin `queued_count`, `running_count` ve `oldest_queued_at` değerlerini yalnız o projenin aktif işlerinden ürettiğini, worker toparlandıktan sonra özetin sıfırlandığını doğrula.
4. `python3 infra/scripts/service_tests.py` eşdeğeri kalıcı store testini çalıştır.
5. Upload → review → clean dataset → connection → verified insight → export akışını test fixture ile tamamla.
6. Correlation ID ile job/tool/export loglarını ve PII redaction’ını denetle.

## Backup ve Restore

- Yerel, sentetik verili logical restore provası ve tekrar çalıştırma komutu: [LOCAL_RELEASE_CHECK.md](LOCAL_RELEASE_CHECK.md). Prova, mevcut uygulama veritabanından ayrı bir Compose projesinde çalışır.
- PostgreSQL için günlük encrypted backup ve düzenli point-in-time restore testi gerekir.
- Object storage için raw/clean/export retention politikası ve restore prosedürü tanımlanır.
- Restore işlemi staging’de kanıtlanmadan production rollout onayı verilmez.

## Rollback

1. API/worker image’ını bir önceki doğrulanmış sürüme döndür.
2. Geriye uyumlu migration varsa yeni uygulamayı geri al; destructive schema rollback otomatik uygulanmaz.
3. Gerekirse doğrulanmış backup’tan yeni bir restore ortamı kur ve veri kaybı değerlendirmesini kayda geçir.
4. Incident correlation ID, etkilenmiş workspace/job ve alınan aksiyonları audit/runbook kaydına ekle.
