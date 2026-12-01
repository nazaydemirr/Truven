# Railway Staging Hazırlık Runbook’u

Bu belge yalnızca gelecekteki staging dağıtımı için sözleşmeyi tanımlar; Railway projesi, servis, eklenti veya ücretli kaynak oluşturmaz.

## Hedef Topoloji

- **web:** `frontend/Dockerfile` ile production Vite build'ını Nginx üzerinden sunan public servis. Build arg: `VITE_API_ORIGIN=https://<api-domain>`.
- **API:** `backend/Dockerfile` ile FastAPI public web servisi; Railway health check yolu `/ready`.
- **worker:** Aynı backend image ile `python -m app.worker` komutunu çalıştıran private servis; worker'a public HTTP endpoint vermeyin.
- **migrate:** Aynı backend image ile yalnız bir kez `python -m app.migrate` komutunu çalıştıran private release servisi.
- **PostgreSQL:** Railway managed PostgreSQL eklentisi; uygulamaya yalnızca `DATABASE_URL` verir.
- **Redis:** Railway managed Redis eklentisi; uygulamaya yalnızca `REDIS_URL` verir.
- **Object storage:** S3-compatible bir sağlayıcı; Railway ortamına `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY` ve `S3_SECRET_KEY` inject edilir.

## Ortak Environment Sözleşmesi

API, worker ve migrate aynı private provider değişkenlerini kullanır:

```text
TRUVEN_ENV=staging
TRUVEN_DATABASE_PROVIDER=postgresql
DATABASE_URL=<Railway PostgreSQL URL>
TRUVEN_QUEUE_PROVIDER=redis
REDIS_URL=<Railway Redis URL>
TRUVEN_OBJECT_STORAGE_PROVIDER=s3-compatible
S3_ENDPOINT_URL=<S3-compatible endpoint>
S3_BUCKET=<bucket name>
S3_ACCESS_KEY=<secret reference>
S3_SECRET_KEY=<secret reference>
TRUVEN_SECRET_PROVIDER=environment
```

`web` yalnız `VITE_API_ORIGIN` build arg değerini alır. Database, queue, object storage ve `TRUVEN_LLM_*` değerleri yalnız API, worker ve migrate servislerine Railway secret/environment arayüzünden girilir; kaynak koda, image layer'a veya `.env.example` dosyasına gerçek değer yazılmaz.

## Ayrı Web/API Adresleri

`VITE_API_ORIGIN` dolu olduğunda web image'ı bağımsız Nginx modunda derlenir; yerel `api:8000` DNS adına ihtiyaç duymaz. Tarayıcı istekleri build sırasında verilen API adresine gider ve web üzerindeki `/api/` yolu `404` döner. Build arg boşsa Local Compose'taki aynı-origin `/api/` proxy modu korunur. Bu seçim build zamanındadır; API adresi değiştiğinde web image'ını yeniden derleyin.

API servisine yalnız gerçek web origin'lerini açıkça verin:

```text
TRUVEN_CORS_ORIGINS_JSON=["https://<web-domain>"]
```

Origin değerleri `https://host[:port]` biçimindedir; path, trailing slash, query, fragment veya kullanıcı bilgisi içermez. Wildcard kabul edilmez. Varsayılanlar yalnız `http://localhost:5173` ve `http://127.0.0.1:5173` adresleridir; `[]` cross-origin erişimi kapatır ve aynı-origin proxy kullanımına izin verir. CORS izni authentication veya workspace authorization yerine geçmez. İzinli origin, tarayıcıdan `X-Correlation-ID` yanıt başlığını okuyabilir.

Bağımsız image kontrolü, API DNS'i ve ağ erişimi olmadan çalıştırılabilir:

```sh
docker build --build-arg VITE_API_ORIGIN=https://api.staging.example -f frontend/Dockerfile -t truven-web-staging-smoke .
docker run --rm --network none truven-web-staging-smoke nginx -t
```

28 Ekim 2026'da bağımsız Nginx, bundle'daki API adresi ve gerçek HTTP root/API-404 kontrolleri geçti; kanıt `test-artifacts/staging-web-smoke.json`. İzinli/izinsiz origin preflight ve aynı-origin proxy kontrolleri [yerel yayın provasına](LOCAL_RELEASE_CHECK.md) dahildir.

## Staging’e Geçmeden Önce

1. Local Compose testlerini ve Docker iç ağ PostgreSQL test paketini çalıştırın.
2. web, API ve worker'ı ayrı servis olarak tanımlayın; worker'a public HTTP endpoint vermeyin.
3. Önce staging veritabanı migration'larını `python -m app.migrate` çalıştıran tek writer release servisiyle uygulayın.
4. Object storage sağlayıcısında raw, clean ve export prefixlerini ayırın.
5. UAT akışını `Upload → Review → Clean Dataset → Connection → Verified Insight → Export` sırasıyla tamamlayın.
6. Gerçek OAuth, sandbox izolasyonu, retention ve veri bölgesi kararları olmadan production’a geçmeyin.

## Taşınabilirlik Sınırı

Bu sözleşme Railway’den AWS’ye veya başka bir sağlayıcıya geçerken URL/secret değerlerinin değişmesini hedefler. Gerçek sandbox izolasyonu ve production secret manager entegrasyonu ayrı bir karar ve uygulama gerektirir.
