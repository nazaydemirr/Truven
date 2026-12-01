# Truven İlerleme Kaydı

Bu dosya, PLAN.md’ye göre yapılan her çalışmanın kalıcı kaydıdır. Her geliştirme turunda görev durumu, değişen dosyalar, doğrulama kanıtı, açık risk ve sıradaki görev güncellenir.

## Çalışma Kuralları

- Yeni iş, `PLAN.md`deki sırayla yürütülür; sırası değişirse gerekçesi bu dosyaya yazılır.
- Tamamlandı işareti yalnızca güncel test/build/QA kanıtıyla verilir.
- Bir eksik gereksinim veya plan dışı karar ortaya çıkarsa önce **Açık Kararlar** bölümüne eklenir.
- Frontend değişikliği öncesi ilgili DESIGN.md maddeleri ve kısa tasarım özeti kaydedilir.

## Güncel Durum

**Tarih:** 2026-10-28  
**Aktif görev:** Yerel kullanım, günlük rehber, yedek komutu ve izole restore provası tamamlandı. Mevcut gerçek yerel projelerin yedeği de alınıp bütünlüğü doğrulandı; servisler yeniden hazır.  
**Sonraki planlı görev:** Bu yerel aşamada ek görev yok. Yeni çalışma kullanıcı tarafından bildirilen ihtiyaçla açılacak; dış staging/deploy aktif kapsamda değil.  
**Genel durum:** Yerel HTTP/worker uçtan uca akışı, beş rapor çıktısı, restart kalıcılığı ve PostgreSQL/MinIO logical restore kanıtlandı. Production yayın onayı verilmedi; dış altyapı kararları ve staging UAT bekleniyor. Tekrar çalıştırma: `infra/runbooks/LOCAL_RELEASE_CHECK.md`.

## Kayıtlar

### 2026-08-12 — Plan ve takip altyapısı

- **Durum:** Tamamlandı.
- **Yapılan:** PRD ve DESIGN.md yeniden incelendi; 10 aşamalı uygulama planı `PLAN.md` olarak kaydedildi. Kalıcı ilerleme dosyası oluşturuldu.
- **Etkilenen dosyalar:** `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Dosyaların kökte bulunduğu, planın tam 10 aşama ve 32 görev içerdiği doğrulandı; placeholder taraması sonuç vermedi.
- **Açık risk:** PLAN.md’nin bir kısmı teknoloji seçimi içerir; §15 Açık Sorular tamamlanmadan production teknoloji/sağlayıcı kararı uygulanmayacak.

### 2026-08-12 — Plan öncesi prototip başlangıcı

- **Durum:** Bilgilendirme; plan görevi olarak tamamlandı sayılmaz.
- **Yapılan:** `backend/` altında FastAPI in-memory demo API; confidence/workflow/import/quality/connection/insight başlangıçları eklendi. `frontend/` altında Vite/React overview prototipi eklendi.
- **Doğrulama kanıtı:** Backend testleri bir turda `6 passed`; frontend Vitest `1 passed`; frontend Vite production build başarılıydı.
- **Bilinen uyumsuzluklar:** Prototip PostgreSQL, Redis, object storage, auth, durable worker, full XLSX/PDF/image, Drive, sandbox, semantic tokens ve DESIGN.md’in tüm screen-state QA şartlarını henüz karşılamaz. Frontend’de doğrudan renk değerleri ve DESIGN anti-patternleri bulunabilir; T01.3 ve ilgili ekran görevlerinde düzeltilmelidir.
- **Karar:** Bu prototip, T01.1–T01.3 çalışması sırasında ya plan mimarisine refactor edilir ya da yerine geçer; bu karardan önce yeni feature eklenmez.

### 2026-08-12 — T01.1 Monorepo ve yerel servis geliştirme ortamı

- **Durum:** Tamamlandı.
- **Yapılan:** `docker-compose.yml` ile PostgreSQL, Redis, MinIO, API, worker ve web servisleri; backend/frontend Dockerfile’ları; `backend/pyproject.toml`, `.env.example` ve `README.md` eklendi. API’ye `/ready` readiness endpoint’i eklendi.
- **Etkilenen dosyalar:** `docker-compose.yml`, `.env.example`, `README.md`, `backend/{Dockerfile,pyproject.toml,app/main.py,app/worker.py,tests/test_health_endpoints.py}`, `frontend/Dockerfile`.
- **Doğrulama:** `python3 -m pytest backend/tests/test_health_endpoints.py backend/tests/test_core.py backend/tests/test_api.py -q` → `7 passed`; `docker compose --env-file .env.example config --quiet` → başarılı; `docker compose config --quiet` → `POSTGRES_DB must be set` ile fail-closed yapılandırma hatası.
- **Açık risk:** Worker entrypoint yalnızca compose service sınırını tanımlar; durable queue işleme T05.1 kapsamındadır. API’nin typed runtime settings doğrulaması T01.2’de eklenecektir.

### 2026-08-12 — T01.2 Backend hata, config ve API sözleşmesi

- **Durum:** Tamamlandı.
- **Yapılan:** Typed `Settings` ve production dependency kontrolü; merkezi recovery-action eşlemesi; `{error:{code,message,action}}` hata sözleşmesi; tüm istek/TruvenError yanıtlarında `X-Correlation-ID` eklendi.
- **Etkilenen dosyalar:** `backend/app/config.py`, `backend/app/core/errors.py`, `backend/app/api/{__init__,schemas}.py`, `backend/app/main.py`, `backend/tests/test_config_errors.py`.
- **Doğrulama:** Kırmızı testte recovery action ve correlation ID eksikti. Sonrasında `python3 -m pytest backend/tests -q` → `9 passed`.
- **Açık risk:** Tam PII detection flow T03.3’te devreye girecek; bu aşamada yalnızca hata sözleşmesi ve recovery action altyapısı vardır.

### 2026-08-12 — T01.3 Tasarım uygulama özeti (onay bekliyor)

- **Durum:** Tasarım özeti hazır; frontend kodu henüz değiştirilmedi.
- **Ekran kapsamı:** Bu görev yalnızca ortak token ve UI bileşen altyapısıdır; yeni ürün ekranı veya feature eklenmeyecektir.
- **Uygulanacak DESIGN.md maddeleri:**
  - §6 ve §17: tüm renk/type/space/radius/shadow/motion değerleri merkezi semantic token’lara taşınacak; bileşenlerde doğrudan hex olmayacak.
  - §8–§10: Source Sans 3/Manrope/IBM Plex Mono font rollerini, 4px tabanlı spacing ölçeğini, 6px control ve 8px panel radius’ını; border-first elevation yaklaşımını uygulayacak.
  - §10: Button, Status, EmptyState, DataTable ve Tabs için ortak default/hover/active/focus/disabled/loading/error/selected state’leri oluşturulacak.
  - §11, §14–§15: loading/empty/error/warning/success durumları, 2px görünür focus ring, semantic landmarks, aria-live sınırlaması ve reduced-motion fallback uygulanacak.
  - §16: sparkle/neon/glow/gauge/dekoratif KPI/card-heavy davranışlarını mevcut UI’dan kaldıracak veya token tabanlı nötr veri düzenine hazırlayacak.
- **Responsive kabulü:** Token/bileşenler 768px ve 1200px kırılımlarında çalışacak; geniş tablolar yatay kaydırmayı koruyacak, satırlar karta dönüştürülmeyecek.
- **Doğrulama planı:** Vitest component state testleri, production build, klavye focus/reduced-motion CSS incelemesi ve desktop/tablet/mobile görsel QA.
- **Onay gereksinimi:** DESIGN.md’ye göre bu özet onaylanmadan T01.3 frontend kodlaması başlamaz.

### 2026-08-12 — T01.3 Semantic token ve ortak UI bileşenleri

- **Durum:** Kısmi tamamlandı; ekran düzeyi Design QA bekliyor.
- **Yapılan:** Central token file; erişilebilir Button, Status, EmptyState, Tabs ve yatay kaydırmalı DataTable bileşenleri; loading/focus/selected/reduced-motion durumları eklendi.
- **Etkilenen dosyalar:** `frontend/src/styles/tokens.css`, `frontend/src/components/ui/{Button,Status,EmptyState,Tabs,DataTable}.tsx`, `frontend/src/components/ui/ui.test.tsx`, `frontend/src/{main,styles}.css`.
- **Doğrulama:** Kırmızı testte Button modülü yoktu. Sonrasında `npm test -- --run` → `5 passed`; `npm run build` → başarılı.
- **Açık risk:** Mevcut overview prototipi bu ortak bileşenlere T03.4 ve T04.4’te taşınacaktır; T01.3 yalnızca tasarım altyapısıdır.

### 2026-08-12 — T01.3 Desktop Design QA

- **Durum:** Desktop doğrulandı; tablet/mobil doğrulaması bekliyor.
- **Yapılan:** Overview ekranı semantic token referanslarıyla yeniden bağlandı; border-first yüzeyler, tek primary action, status metinleri, focus ve reduced-motion davranışları kontrol edildi.
- **Doğrulama:** `npm test -- --run` → `5 passed`; `npm run build` → başarılı; localhost masaüstü screenshot ile hiyerarşi, evidence erişimi ve uzun Türkçe içerik incelendi.
- **Açık iş:** DESIGN §13/§18 gereği tablet ve mobil QA tamamlanmadan T01.3 tamamlandı sayılmayacak.

### 2026-08-12 — T01.3 Responsive QA tamamlandı

- **Durum:** Tamamlandı.
- **Doğrulama:** 768px tablet ve 390px mobil viewport’larda ana başlık ve temel arayüz görünürlüğü doğrulandı; viewport override temizlendi.

### 2026-08-12 — T02.1 Workspace model başlangıcı

- **Durum:** Devam ediyor.
- **Yapılan:** `users`, `workspaces`, `workspace_members`, `audit_events` tablo/foreign-key sözleşmesi için PostgreSQL migration ve workspace-scoped repository contract’i eklendi.
- **Doğrulama:** Kırmızı test model modülü yokken başarısız oldu; ardından tüm backend suite `11 passed`.
- **Açık iş:** Repository’nin gerçek PostgreSQL adapter’ı ve migration’ın boş PostgreSQL instance’da uygulanma doğrulaması T02.1 tamamlanmadan önce yapılacak.

### 2026-08-12 — T02.1 PostgreSQL bağlantı adapteri

- **Durum:** Devam ediyor.
- **Yapılan:** SQLAlchemy/psycopg bağımlılıkları ve connection readiness adapter’i eklendi.
- **Doğrulama:** Tüm backend testleri `12 passed`; SQLite gerçek SQL bağlantısı üzerinde readiness testi geçti.
- **Açık iş:** Docker PostgreSQL üzerinde `001_identity.sql` migration uygulaması ve repository persistence adapter’i kaldı.

### 2026-08-12 — T02.1 PostgreSQL migration doğrulaması

- **Durum:** Devam ediyor.
- **Yapılan:** Yerel `postgres:16-alpine` konteyneri başlatıldı; `001_identity.sql` uygulandı.
- **Doğrulama:** `users`, `workspaces`, `workspace_members`, `audit_events` tabloları ve audit index’i PostgreSQL üzerinde oluştu.
- **Açık iş:** Repository’nin in-memory yerine bu PostgreSQL schema’sına yazması kaldı.

### 2026-08-12 — T02.1 Persistent repository adapter

- **Durum:** Devam ediyor.
- **Yapılan:** `PostgresWorkspaceRepository` eklendi; workspace ve audit event yazımı SQLAlchemy transaction ile migration şemasına bağlandı.
- **Doğrulama:** Backend suite `12 passed`.
- **Açık iş:** PostgreSQL adapter için kullanıcı oluşturma/membership sorguları ve container üzerinden integration testi kaldı; T02.1 bu tamamlanmadan kapanmayacak.

### 2026-08-12 — T02.1 User ve membership repository contract

- **Durum:** Devam ediyor.
- **Yapılan:** User oluşturma, owner/member rol doğrulaması ve workspace-user membership scope contract’i eklendi.
- **Doğrulama:** Kırmızı test `create_user` eksikliğiyle başarısız oldu; sonrasında backend suite `13 passed`.
- **Açık iş:** Aynı kullanıcı/membership işlemlerinin PostgreSQL adapter’ında uygulanması ve container integration testi kaldı.

### 2026-08-12 — T02.1 PostgreSQL persistent workspace doğrulaması

- **Durum:** Tamamlandı.
- **Yapılan:** Persistent repository entegrasyon testinin kullanıcı kimliğini her çalıştırmada benzersiz oluşturacak şekilde güncelledim ve testi Docker iç ağında çalıştırdım. PostgreSQL host porta açılmadı.
- **Etkilenen dosyalar:** `backend/tests/test_workspace_isolation.py`, `backend/migrations/001_identity.sql`, `backend/app/{db.py,models/identity.py}`, `docker-compose.yml`.
- **Doğrulama:** Yerel test `3 passed, 1 skipped`; migration uygulanmış `postgres:16-alpine` container’ına karşı `docker compose --env-file .env.example --profile test run --rm db-test` → `4 passed in 1.13s`.
- **Açık risk:** Migration runner’ın yeni ve boş bir deployment veritabanında otomatik uygulanması T10.1 deployment görevinin kapsamındadır.

### 2026-08-12 — T02.2 Immutable dataset/version ve evidence şeması

- **Durum:** Tamamlandı.
- **Yapılan:** Dataset, immutable version, import/source file, sheet, transformation ve lineage tabloları; review, analysis job, checkpoint, event, tool run, evidence package ve insight tabloları eklendi. In-memory ve PostgreSQL dataset adapter’ları parent version ile idempotency zincirini; workflow adapter’ı transaction içi izinli state geçişi/checkpoint kaydını uygular.
- **Etkilenen dosyalar:** `backend/migrations/002_data_workflow_lineage.sql`, `backend/app/models/{datasets,workflow,analysis}.py`, `backend/tests/test_lineage.py`, `docker-compose.yml`.
- **Doğrulama:** Kırmızı testlerde önce eksik model/adapter import’ları, sonra migration öncesi eksik PostgreSQL tabloları görüldü. Uygulanan migration sonrası container içi test `11 passed in 1.41s`; tüm yerel backend suite `17 passed, 4 skipped in 1.96s`.
- **Açık risk:** Migration’ların boş bir release veritabanına otomatik uygulanması T10.1’te deployment pipeline’ına bağlanacak; bu görevde şema migration’ı ve persistence adapter’ları doğrulandı.

### 2026-08-12 — T02.3 Sağlayıcıdan bağımsız authentication ve workspace authorization

- **Durum:** Tamamlandı (adapter sözleşmesi).
- **Yapılan:** Bearer token doğrulama adapter’ı, authenticated user context’i ve workspace membership policy’si eklendi. Korumalı access endpoint’i authentication ile authorization hatalarını sırasıyla 401/403 döndürüyor.
- **Etkilenen dosyalar:** `backend/app/security/{__init__,auth,authorization}.py`, `backend/app/main.py`, `backend/tests/test_authorization.py`.
- **Doğrulama:** Kırmızı API testi endpoint yokken 404 döndü; uygulama sonrası `3 passed in 1.30s`.
- **Açık karar:** Gerçek identity provider/JWT issuer seçilmediği için production token doğrulaması bu provider-neutral adapter’a T10.1 öncesinde bağlanacak. Bu karar beklenirken diğer PRD işleri bağımsız ilerleyebilir.

### 2026-08-12 — T03.1 Güvenli upload gateway ve import metadata

- **Durum:** Tamamlandı (yerel storage adapter).
- **Yapılan:** Desteklenen dosya uzantısı/50 MB limiti ve macro fail-closed kontrolü; SHA-256, byte size, workspace-scoped raw storage ref ve immutable object storage contract’i eklendi. Import API artık bu metadata’yı döndürüyor.
- **Etkilenen dosyalar:** `backend/app/services/{imports,storage}.py`, `backend/app/main.py`, `backend/tests/{test_import_limits,test_api}.py`.
- **Doğrulama:** Kırmızı testte imports/storage modülleri, sonra API import metadata alanı eksikti. Uygulama sonrası import-limit testleri `3 passed`; tüm backend suite `23 passed, 4 skipped in 2.00s`.
- **Açık risk:** Bu local adapter S3/MinIO’nun üretim implementasyonu değildir; seçilecek sağlayıcıya bağlantı T10.1 deployment/storage göreviyle yapılacak. Upload endpoint’in gerçek streaming transport uygulaması da bu adapterın ötesindeki operasyonel sertleştirme kapsamındadır.

### 2026-08-12 — T03.2 Güvenli CSV/XLSX parser sözleşmesi

- **Durum:** Tamamlandı (parser service katmanı).
- **Yapılan:** UTF-8-BOM ve Shift-JIS decoding, deterministic delimiter/header okuma ve XLSX read-only sheet discovery eklendi. XLSX sekme sınırı fail-closed uygulanıyor; çoklu sheet, kullanıcı seçimi yapılacak aday listesini üretir.
- **Etkilenen dosyalar:** `backend/app/parsers/{__init__,csv_parser,xlsx_parser}.py`, `backend/tests/test_parsers.py`.
- **Doğrulama:** Kırmızı testte parser modülleri yoktu. Uygulama sonrası parser testleri `2 passed`; tüm backend suite `25 passed, 4 skipped in 2.43s`.
- **Açık risk:** Parser service’leri import API worker akışına tam bağlanmadı; bu endpoint orchestration’ı T08 durable worker göreviyle birleştirilecek. Başlık/encoding belirsizlikleri halihazırda error ile durur; kullanıcı tercihinin kalıcı review nesnesi T04.3 kapsamındadır.

### 2026-08-12 — T03.3 Extraction yönlendirme ve fail-closed PII gateway

- **Durum:** Tamamlandı (sağlayıcı adapter sözleşmesi).
- **Yapılan:** Extraction result için confidence route sözleşmesi eklendi; düşük güven `WAITING_FOR_REVIEW` durumuna gider. E-posta/telefon değerleri harici payload’da maskelenir; kimlik olasılığı taşıyan belirsiz kolonlar `PII_DETECTION_UNCERTAIN` ile durur.
- **Etkilenen dosyalar:** `backend/app/services/{extraction,pii}.py`, `backend/tests/test_pii_gateway.py`.
- **Doğrulama:** Kırmızı testlerde iki yeni service modülü yoktu. Uygulama sonrası PII/extraction testleri `3 passed`; tüm backend suite `28 passed, 4 skipped in 2.38s`.
- **Açık karar:** Gerçek OCR/multimodal sağlayıcı, bölge ve model fallback stratejisi PRD’de belirtilmedi. Bu nedenle yalnızca sağlayıcıdan bağımsız, güvenli result/egress sözleşmesi uygulandı; dış sağlayıcı seçimi bekleniyor.

### 2026-08-12 — T03.4 frontend tasarım geçidi

- **Durum:** Onaylandı; uygulama devam ediyor.
- **Neden:** DESIGN.md’in zorunlu akışına göre New Analysis gibi yeni frontend ekranı kodlanmadan önce ekran özeti, uygulanacak tasarım kuralları ve responsive/state kapsamı kullanıcı tarafından onaylanmalıdır.
- **Onay:** Kullanıcı, 2026-08-12 tarihinde “onay veriyorum devam et” diyerek ekranın uygulanmasını onayladı.

### 2026-08-12 — T03.4 New Analysis başlangıç ekranı ve responsive QA

- **Durum:** Devam ediyor.
- **Yapılan:** Hedef girişi, cihaz/Drive kaynak seçimi, dosya limiti bilgisi, compact stepper, drag/drop alanı, empty queue, accepted/rejected queue satırları, kaldırma eylemi ve fail-closed makro ret mesajı eklendi. Tek primary action, token tabanlı stil, semantic heading/label/list yapısı ve görünür focus state korunuyor.
- **Etkilenen dosyalar:** `frontend/src/features/import/{NewAnalysis,NewAnalysis.test}.tsx`, `frontend/src/{App.tsx,styles.css,styles/tokens.css}`.
- **Doğrulama:** Kırmızı testte `NewAnalysis` modülü yoktu; `.xlsm` davranış testinde export eksikliği görüldü. Uygulama sonrası frontend testleri `8 passed`; `npm run build` başarılı. In-app browser ile desktop görünümü incelendi; 768×900 tablet ve 390×844 mobil viewport’larda `Yeni analiz başlat` görünür doğrulandı ve viewport resetlendi.
- **Açık iş:** Cihazdan seçilen dosyanın gerçek `/api/imports` isteği, uploading/validation/duplicate/retry/error iş durumları ve Drive picker adapter’ı bir sonraki T03.4 diliminde bağlanacak.

### 2026-08-12 — T03.4 cihaz import API bağlantısı

- **Durum:** Devam ediyor.
- **Yapılan:** Cihazdan seçilen dosya için test edilmiş `multipart/form-data` import API helper’ı eklendi. Kuyruk, doğrulama sırasında `Doğrulanıyor`, başarılı istekte `Hazır`, güvenli hata cevabında `Reddedildi` durumuna geçer. Makro dosyası client tarafında da kesin ret mesajı verir.
- **Etkilenen dosyalar:** `frontend/src/features/import/{importApi,importApi.test,NewAnalysis}.tsx`.
- **Doğrulama:** Kırmızı testte `importApi` modülü yoktu; uygulama sonrası import API testi geçti. Tüm frontend suite `9 passed`; production build başarılı.
- **Açık iş:** Backend demo endpoint’i şu an yalnızca CSV’yi gerçek parse işlemine alıyor; UI’nin destek biçimleriyle tam parity, XLSX/PDF/image worker orchestration’ı ve Google Drive OAuth T08.1 kapsamına bağlı. Duplicate, password-protected, encoding ambiguity ve partial-choice UI durumları da backend karar nesneleri oluştuğunda T04.3/T08.2 ile tamamlanacak.

### 2026-08-12 — T03.4 import durumları ve ekran tamamlanması

- **Durum:** Tamamlandı (frontend kapsamı).
- **Yapılan:** Duplicate, limit exceeded, password protected, encoding ambiguity ve partial-import choice durumlarının her biri için metinli status, güvenli açıklama ve sonraki eylem eklendi. Partial import, otomatik ilerlemek yerine “Sekmeleri incele” eylemiyle kullanıcı seçimini ister.
- **Etkilenen dosyalar:** `frontend/src/features/import/{NewAnalysis,NewAnalysis.test}.tsx`.
- **Doğrulama:** Kırmızı testte encoding/partial state için gerekli metinler yoktu. Uygulama sonrası feature testleri `4 passed`; tüm frontend suite `10 passed`; production build başarılı. Önceki desktop/tablet/mobile QA da geçerli.
- **Açık risk:** Bu durumlar backend review/job nesneleriyle gerçek zamanlı eşlenmedi; T04.3 review resume ve T08.2 durable worker bu bağlantıyı sağlayacak. Google Drive gerçek picker/OAuth T08.1 kapsamındadır.

### 2026-08-12 — T04.1 Profil ve workspace memory başlangıcı

- **Durum:** Devam ediyor.
- **Yapılan:** Deterministik profile katmanında aday identifier key ve tarih sütunlarından zaman granülerliği sinyali eklendi. Onaylı mapping memory, kaynak ve hedefi confidence/rationale ile yalnızca kendi workspace’inde saklar.
- **Etkilenen dosyalar:** `backend/app/services/{profiling,memory}.py`, `backend/tests/test_profiling_memory.py`.
- **Doğrulama:** Kırmızı testte profile/memory modülleri yoktu. Uygulama sonrası ilgili testler `2 passed`; backend suite `30 passed, 4 skipped in 3.60s`.
- **Açık iş:** Profil çıktısına missing/type/distribution gibi quality sinyalleri ve memory’nin kalıcı/audit-backed adapter’ı sonraki T04.1 diliminde eklenecek.

### 2026-08-12 — T04.1 Profil sinyalleri ve memory reuse audit

- **Durum:** Devam ediyor.
- **Yapılan:** Profil çıktısı her kolon için metric/text türü ve missing count, dataset için duplicate row count sağlıyor. Memory’de başarıyla bulunan mapping için workspace id, işlem adı ve kaynak alanı içeren audit kaydı oluşuyor.
- **Etkilenen dosyalar:** `backend/app/services/{profiling,memory}.py`, `backend/tests/test_profiling_memory.py`.
- **Doğrulama:** Yeni testler başlangıçta `columns` ve `audit_events` alanları olmadığından kırmızıydı. Duplicate fixture’da iki farklı satır hatası fark edildi ve gerçek duplicate’e düzeltildi. Sonrasında profiling/memory testleri `4 passed`; backend suite `32 passed, 4 skipped in 3.18s`.
- **Açık iş:** Workspace memory için kalıcı PostgreSQL adapter/migration ve mapping confidence kalibrasyonu henüz eklenmedi; T04.1 tamamlanmadan uygulanacak.

### 2026-08-12 — T04.1 Kalıcı workspace memory ve persistent audit

- **Durum:** Tamamlandı.
- **Yapılan:** `workspace_memory_entries` migration’ı, workspace-scope zorunlu PostgreSQL memory adapter’ı ve mapping bulununca `audit_events` tablosuna persistent reuse kaydı eklendi. Mapping upsert davranışı confidence/rationale alanlarını günceller.
- **Etkilenen dosyalar:** `backend/migrations/003_workspace_memory.sql`, `backend/app/services/memory.py`, `backend/tests/test_profiling_memory.py`, `docker-compose.yml`.
- **Doğrulama:** Kırmızı container testte `workspace_memory_entries` tablosu yoktu; migration sonrası mapping persistence geçti. Audit kabul testi başlangıçta kayıt bulamadı, persistent audit yazımı sonrasında container içi paket `16 passed in 2.13s`; backend suite `32 passed, 5 skipped in 3.53s`.
- **Açık risk:** Mapping confidence eşiklerinin ürün kalibrasyonu PRD’de net değil; değerler kayıtlı ama auto-apply eşiği T04.2/T04.3 review politikasında açık karar olarak korunacak.

### 2026-08-12 — T04.2 Data-loss hard-stop başlangıcı

- **Durum:** Devam ediyor.
- **Yapılan:** Temizleme öneri servisi raw input’u değiştirmeden yeni satır kopyası üretmek üzere kuruldu. Projected valid row count `max(100, originalin %10’u)` altına inerse `INSUFFICIENT_DATA` ile fail-closed durur.
- **Etkilenen dosyalar:** `backend/app/services/cleaning.py`, `backend/tests/test_cleaning.py`.
- **Doğrulama:** Kırmızı testte cleaning service yoktu. Uygulama sonrası ilgili test geçti; backend suite `33 passed, 5 skipped in 2.08s`.
- **Açık iş:** Missing/inconsistent/invalid quality issue’larının reason code üretimi ve auto/review transformation proposal ayrımı T04.2’nin sonraki dilimidir.

### 2026-08-12 — T04.2 Reason-coded quality findings

- **Durum:** Devam ediyor.
- **Yapılan:** Duplicate, missing ve expected metric tipine uymayan değerler için reason code’lu quality issue üretildi. Duplicate ve invalid metric bulguları review önerisi taşır; eksik değer sessizce silinmez ve `keep_as_is` önerisiyle görünür.
- **Etkilenen dosyalar:** `backend/app/services/quality.py`, `backend/tests/test_quality.py`.
- **Doğrulama:** Kırmızı testte quality service yoktu; invalid metric testinde `expected_types` sözleşmesi yoktu. Uygulama sonrası quality/cleaning testleri `3 passed`; backend suite `35 passed, 5 skipped in 3.41s`.
- **Açık iş:** Kategori/tarih standardizasyon dönüşüm önerileri ve bunların yeni immutable dataset version’a yazılması T04.2’nin sonraki dilimidir; review state/karar persistence T04.3’e bırakıldı.

### 2026-08-12 — T04.2 Güvenli normalization ve belirsiz format review’ı

- **Durum:** Tamamlandı.
- **Yapılan:** Kesin TR sayı biçimi (`1.200,50`) yalnızca yeni clean-row kopyasında `1200.50` olarak normalize edilir ve `METRIC_NORMALIZED` dönüşüm kaydı üretir. Belirsiz `1,200` biçimi hiç değiştirilmez; `AMBIGUOUS_METRIC_FORMAT` review item’ına dönüştürülür. Data-loss hard-stop, quality reason code ve raw immutability birlikte korunur.
- **Etkilenen dosyalar:** `backend/app/services/{cleaning,quality}.py`, `backend/tests/{test_cleaning,test_quality}.py`.
- **Doğrulama:** Metric normalization testi başlangıçta `metric_columns` sözleşmesi olmadığından, ambiguous format testi ise `review_items` olmadığı için kırmızıydı. Sonrasında cleaning testleri `3 passed`; backend suite `37 passed, 5 skipped in 3.31s`.
- **Açık karar:** Tarih/kategori standardizasyonu için otomatik güven eşiği PRD’de belirtilmemiştir. Bu nedenle T04.2 yalnızca deterministik ve kesin sayı biçimini otomatik normalize eder; diğer belirsiz dönüşümler review’a bırakılır.

### 2026-08-12 — T04.3 Review approval ve checkpoint resume başlangıcı

- **Durum:** Devam ediyor.
- **Yapılan:** Merkezi review item/decision service’i eklendi. Pending review onaylandığında aynı review item ikinci karar kabul etmez; ilgili job yalnızca `WAITING_FOR_REVIEW → RUNNING` izinli geçişiyle, önceden saklanmış checkpoint referansını koruyarak devam eder.
- **Etkilenen dosyalar:** `backend/app/services/reviews.py`, `backend/tests/test_review_resume.py`.
- **Doğrulama:** Kırmızı testte reviews servisi yoktu. Uygulama sonrası review/resume testi geçti; backend suite `38 passed, 5 skipped in 3.55s`.
- **Açık iş:** Approve/Reject/Edit kararlarının PostgreSQL persistence/aduit kaydı ve API endpoint’leri T04.3’ün sonraki dilimidir.

### 2026-08-12 — T04.3 Merkezi Review Queue kararları ve güvenli resume

- **Durum:** Tamamlandı.
- **Yapılan:** Merkezi review nesnesi artık `APPROVE`, `REJECT` ve yapılandırılmış payload içeren `EDIT` kararlarını tek-karar kuralıyla yönetiyor. Approve/Edit, yalnızca review bekleyen job’u saklı checkpoint’i koruyarak `RUNNING` durumuna getiriyor; Reject checkpoint’i ve bekleme durumunu koruyor. PostgreSQL adapter’ı karar payload’ını, review durumunu ve `review.approved`/`review.rejected`/`review.edited` audit olayını kalıcı olarak yazıyor. API, oluşturma ve karar endpoint’leri üzerinden karar, job durumu ve checkpoint referansını döndürüyor.
- **Etkilenen dosyalar:** `backend/app/{main.py,services/reviews.py}`, `backend/tests/test_review_resume.py`.
- **Doğrulama:** Structured edit API testi başlangıçta desteklenmeyen karar nedeniyle `400` ile kırmızıydı. Minimal implementasyon sonrası review suite `4 passed, 1 skipped`; tüm yerel backend suite `41 passed, 7 skipped in 2.95s`. Docker iç ağındaki PostgreSQL doğrulaması `22 passed in 2.72s` tamamlandı.
- **Açık risk:** Endpoint’ler mevcut prototipte in-memory workflow/review adapter’ını kullanıyor; kalıcı adapter’ın production dependency injection ile bağlanması T08.2 durable worker/orchestrator görevinin parçası olarak ele alınacak.

### 2026-08-12 — T04.4 Data Hub ve merkezi Review Queue arayüzü

- **Durum:** Tamamlandı (frontend kapsamı).
- **Yapılan:** Data Hub’da zorunlu `Original Data`, `Cleaned Data`, `Changes`, `Quality Issues` ve `Analysis` sekmeleri; veri seti sürüm bağlamı, toplam/görünür/seçili kayıt sayıları, salt-okunur kaynak uyarısı, değişiklik özeti ve Quality Issue’dan Review Queue’a geçiş eklendi. Review Queue’da masaüstü split-view (kuyruk + önce/sonra karşılaştırması), etki/sürüm/checkpoint bilgisi, yapılandırılmış ondalık ayraç düzenleme kontrolü ve sabit Approve/Reject/Edit eylemleri bulunuyor. Karar sonrası kullanıcıya sonucunun clean sürüm/checkpoint etkisi açıkça gösteriliyor. Mobilde split-view sıralı düzene geçiyor ve karar çubuğu korunuyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,styles.css,features/review/DataHubReview.tsx,features/review/DataHubReview.test.tsx}`.
- **Doğrulama:** Yeni SSR testleri başlangıçta component modülü bulunamadığı için kırmızıydı; uygulama sonrasında feature testi `2 passed`, tüm frontend suite `12 passed` ve production build başarılı. Yerel uygulamada Data Hub → Review Queue → Düzenle akışı erişilebilir DOM ile doğrulandı; 390×844 mobil görünümde kuyruk, karşılaştırma ve sabit karar eylemleri sıralı olarak görünür kaldı.
- **Açık risk:** Bu UI şu an demo review verisiyle çalışıyor; gerçek kalıcı job/review listesi, polling ve retry/cancel durumları T05.1 queue worker/orchestrator işiyle bağlanacak.

### 2026-08-12 — T05.1 Queue worker sözleşmesi ve giriş noktası

- **Durum:** Devam ediyor.
- **Yapılan:** Bağlantıdan bağımsız çalışan worker package’i, idempotent enqueue, timeout sonrası checkpoint’i koruyan retry, güvenli nokta cancel isteği ve kuyruktaki işlerin runner ile işlenmesi eklendi. Paket dönüşümünün Docker’daki `python -m app.worker` komutunu bozduğu tespit edildi; kök neden (`__main__.py` eksikliği) testle yeniden üretildi ve executable giriş noktası eklendi.
- **Etkilenen dosyalar:** `backend/app/worker/{__init__,__main__,orchestrator,runner}.py`, `backend/tests/test_workflow_durability.py`.
- **Doğrulama:** TDD akışında önce worker modülü yoktu, sonra executable entrypoint testi `ModuleNotFoundError` ile kırmızıydı. Uygulama sonrası durability suite `4 passed`; `python -m app.worker` başarıyla çalıştı; tüm yerel backend suite `45 passed, 7 skipped in 4.20s`.
- **Açık iş:** Orchestrator queue bellekte tutuluyor. PRD’nin worker restart sonrası devam şartı için PostgreSQL’de `QUEUED` işlerin yeniden keşfi ve persistent cancel flag kontrolü aynı T05.1 görevinin sonraki diliminde eklenecek.

### 2026-08-12 — T05.1 PostgreSQL queue recovery

- **Durum:** Devam ediyor.
- **Yapılan:** Workflow repository’lerine `list_queued` eklendi; yeni worker instance’ı PostgreSQL’de kalmış `QUEUED` işleri `recover_pending` ile tekrar local çalışma kuyruğuna alabiliyor. Recovery aynı işi iki kere enqueue etmiyor. Entegrasyon testi, geçmiş test çalışmasından kalan ek queue kaydını da gördüğü için yalnızca tek iş varsaymak yerine hedef işin recovery/complete edildiğini doğrulayacak şekilde düzeltildi.
- **Etkilenen dosyalar:** `backend/app/{models/workflow.py,worker/orchestrator.py}`, `backend/tests/test_workflow_durability.py`, `docker-compose.yml`.
- **Doğrulama:** PostgreSQL recovery testi önce `recover_pending` eksikliğiyle, ardından gerçek queue’da birden fazla iş olduğu için yanlış tekil beklentiyle kırmızıydı. Düzeltme sonrası Docker iç ağ test paketi `27 passed in 5.44s`; yerel backend suite önceki çalışmada `45 passed, 8 skipped` idi.
- **Açık iş:** PostgreSQL `cancel_requested` bayrağının worker tarafından checkpoint sınırında okunması ve retry count’un persistent güncellenmesi henüz eklenmedi; T05.1 tamamlanmadan bu iki davranış test edilecek.

### 2026-08-12 — T05.1 Kalıcı cancel ve retry bütçesi

- **Durum:** Tamamlandı.
- **Yapılan:** `cancel_requested` artık PostgreSQL’de saklanıyor ve worker işleyicisi tamamlandığı güvenli checkpoint sınırında bu bayrağı okuyarak işi `CANCELLED` durumuna geçiriyor; checkpoint referansı korunuyor. `retry_count` atomik biçimde veritabanında artırılıyor ve recovery ile tekrar başlayan worker retry bütçesini sıfırlamıyor. In-memory adapter aynı sözleşmeyi test ortamında sürdürüyor.
- **Etkilenen dosyalar:** `backend/app/{models/workflow.py,worker/orchestrator.py}`, `backend/tests/test_workflow_durability.py`.
- **Doğrulama:** Kalıcı cancel testi önce PostgreSQL adapter’ında `_get` bulunmadığı için, retry testi `retry_count` metodu bulunmadığı için kırmızıydı. Uygulama sonrası yerel backend suite `45 passed, 10 skipped in 3.54s`; PostgreSQL Docker iç ağ test paketi `29 passed in 5.02s`.
- **Açık risk:** Mevcut durable queue, PostgreSQL’deki job durumundan recovery yapan uygulama içi dispatcher’dır; Redis/harici queue sağlayıcısına gerçek transport bağlantısı sağlayıcı seçilmediği için T10.1 deployment/runtime kararına bırakılmıştır.

### 2026-08-12 — T05.2 Allowlist tool registry ve güvenli executor sözleşmesi

- **Durum:** Tamamlandı (uygulama içi güvenlik sözleşmesi).
- **Yapılan:** Version, input/output schema, timeout ve resource-profile metadata’sı taşıyan typed tool registry eklendi. Executor yalnızca kayıtlı tool adını kabul ediyor; shell/Python/SQL benzeri serbest tool adı ve şema dışı argümanlar `TOOL_VALIDATION_ERROR` ile fail-closed reddediliyor. Çıktı şeması da doğrulanıyor; süre aşımı `TOOL_TIMEOUT` ile güvenli hata veriyor. Executor ağ erişimini açan herhangi bir API/sözleşme sunmuyor.
- **Etkilenen dosyalar:** `backend/app/tools/{__init__,registry,schemas,sandbox}.py`, `backend/tests/test_tool_security.py`, `docker-compose.yml`.
- **Doğrulama:** Kırmızı testte `app.tools` modülü yoktu. Uygulama sonrası tool güvenlik testleri `3 passed`; tüm yerel backend suite `48 passed, 10 skipped in 4.05s`; Docker iç ağ regresyon paketi `32 passed in 6.04s`.
- **Açık risk:** Python callable’ını gerçek process/container boundary içinde CPU/RAM/disk kotası ve OS-level network namespace ile çalıştıracak runtime sağlayıcısı PRD’de seçilmemiştir. Bu nedenle burada uygulama içi allowlist/şema/timeout sınırı teslim edildi; gerçek sandbox transport’u T10.1 altyapı seçimiyle bağlanmalıdır.

### 2026-08-12 — T05.3 Global job indicator ve detay paneli

- **Durum:** Tamamlandı (frontend kapsamı).
- **Yapılan:** Top bar’a iş state + aktif aşama gösteren global indicator eklendi. Panel; gerçek state etiketi, geçen süre, checkpoint, güvenli iptal isteği, hata durumundaki retry eylemi ve `aria-live="polite"` duyurusunu sunuyor. Sahte yüzde/ETA kullanılmadı. Küçük ekranlarda panel alt taraftan tam genişlikte açılarak kritik eylemleri koruyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,styles.css,features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.test.tsx}`.
- **Doğrulama:** İlk testte kapalı panelin içeriği bekleniyordu; test `initialOpen` ile gerçek açık-drawer durumuna uyarlandı. Job feature testleri `2 passed`; tüm frontend suite `14 passed`; production build başarılı.
- **Açık risk:** Indicator demo job verisi kullanıyor. Kalıcı job API/polling bağlantısı, durable worker endpoint’i belirginleştiğinde ayrı adapter ile bağlanacak.

### 2026-08-12 — T06.1 Deterministik Connection Discovery çekirdeği

- **Durum:** Devam ediyor.
- **Yapılan:** Ortak identifier alanları için değer örtüşmesi (coverage) ve cardinality ölçen deterministik skorlayıcı eklendi. Yalnızca `%85+` coverage ve one-to-one cardinality otomatik onaylanıyor; aynı adlı alan dahi düşük coverage’de `REVIEW_REQUIRED` döndürüyor. Açıklama teknik bağlantıyı belirtir, nedensellik iddiası içermez.
- **Etkilenen dosyalar:** `backend/app/services/connections.py`, `backend/tests/test_connections.py`.
- **Doğrulama:** Kırmızı testte connections modülü yoktu. Uygulama sonrası feature testleri `2 passed`; tüm yerel backend suite `50 passed, 10 skipped in 3.40s`.
- **Açık iş:** Semantic/type/time granularity ölçüleri, persistent candidate/review kaydı ve API sözleşmesi T06.1’in kalan kapsamıdır.

### 2026-08-12 — T06.1 Connection Discovery API sözleşmesi

- **Durum:** Devam ediyor.
- **Yapılan:** `/api/connections` endpoint’i eski kolon-adı skoru yerine gerçek dataset satırlarını deterministik Connection Discovery servisinde değerlendiriyor. Response; key, coverage, cardinality, karar statüsü ve nedensellik iddiası taşımayan açıklamayı döndürüyor.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_api.py`.
- **Doğrulama:** API testi eski response’ta `explanation` olmadığı için kırmızıydı. Uygulama sonrası API+connection testleri `6 passed`; tüm yerel backend suite `51 passed, 10 skipped in 3.51s`.
- **Açık iş:** Kalıcı connection candidate/review kaydı ile semantic/type/time granularity ölçüleri T06.1 kapsamında devam ediyor.

### 2026-08-16 — T06.1 Connection Discovery ölçüm derinliği

- **Durum:** Devam ediyor; semantic/type/time ölçüm dilimi tamamlandı.
- **Yapılan:** `customer_id` ve `customer_no` gibi semantik olarak eşdeğer identifier kökleri artık aday eşleşme olarak değerlendirilir. Response semantic score, inferred value type uyumu ve time granularity sonucu taşır. Günlük/aylık zaman uyumsuzluğu, tam identifier coverage olsa dahi otomatik onayı engeller. Connections UI bu üç ölçümü teknik kanıt kartında açık etiketlerle sunar.
- **Doğrulama:** Yeni semantic-alias testi başlangıçta `NO_CANDIDATE` ile kırmızıydı; uygulama sonrası connections/API hedef paketi `9 passed`. Insights feature testi `3 passed`; production build başarılı.
- **Kalan iş:** Type uyumsuzluğu için daha zengin veri tipleri (özellikle tarih/kimlik normalizasyonu), adayların sıralanması ve Review Queue'ya otomatik review-item üretimi T06.1'in açık kapsamıdır.

### 2026-08-17 — T06.1 Aday sıralama ve Review Queue yönlendirmesi

- **Durum:** Devam ediyor; aday sıralama ve belirsiz bağlantı yönlendirmesi tamamlandı.
- **Yapılan:** Connection Discovery artık ilk görülen alanı değil, en yüksek coverage'lı aday eşleşmeyi seçer; coverage eşitliğinde alan adları sonucu kararlı hale getirir. `REVIEW_REQUIRED` sonucu proje-kapsamlı connection candidate kaydedildikten sonra workflow checkpoint'iyle birlikte `PENDING` review item üretir. Bu akış bellek ve PostgreSQL çalışma biçimlerinde kendi workflow/review repository sözleşmelerini kullanır.
- **Doğrulama:** Yeni aday-sıralama testi önce `legacy_id` seçildiği için, review yönlendirme testi ise `review_id` olmadığı için kırmızıydı. Uygulama sonrası connections + proje review hedef paketi `6 passed`.
- **Kalan iş:** Kimlik/tarih değerlerinde daha zengin normalizasyon ve review kararından sonra bağlantı adayının nihai durumunu güncelleme T06.1'in açık kapsamıdır.

### 2026-08-17 — T06.1 Connection Discovery karar kapanışı

- **Durum:** Tamamlandı.
- **Yapılan:** Adaylar coverage'a göre kararlı biçimde sıralanır; belirsiz bağlantı seçili projede checkpoint'li review item üretir. Review kararları candidate evidence sonucuna `APPROVED`, `REJECTED` veya `EDITED` olarak yansır.
- **Doğrulama:** Yeni karar-yansıtma testi önce `review_state` alanı olmadığı için kırmızıydı. Sonrasında connection/review hedef paketi `17 passed, 1 skipped`; tam backend regresyonu `123 passed, 13 skipped`.

### 2026-08-12 — T06.2 Deterministik analiz istatistik çekirdeği

- **Durum:** Devam ediyor.
- **Yapılan:** Trend, Pearson korelasyon, grup ortalaması ve MAD temelli outlier fonksiyonları eklendi. Fonksiyonlar ağ/LLM bağımlılığı olmadan çalışır ve aynı input için tekrar üretilebilir sonuç verir.
- **Etkilenen dosyalar:** `backend/app/analysis/{__init__,statistics,planner,tools}.py`, `backend/tests/test_analysis_determinism.py`.
- **Doğrulama:** Kırmızı testte analysis paketi yoktu. Uygulama sonrası analysis testi `1 passed`; tüm yerel backend suite `52 passed, 10 skipped in 3.82s`.
- **Açık iş:** Hipotez schema’sı, ToolRegistry’ye bağlı çalıştırma ve run/step/input/filter/join audit kaydı T06.2’nin kalan kapsamıdır.

### 2026-08-17 — T06.2 Tool-run persistence ve filtre audit’i

- **Durum:** Devam ediyor; deterministic yürütme ve filtre kapsamı tamamlandı.
- **Yapılan:** Planner; trend, outlier, correlation, lag correlation ve kategorik grup ortalaması adımlarını kararlı sırayla, her biri `claim` ve `measure` içeren deterministic hipotez şemasıyla üretir. Tool’lar allowlist/sandbox üzerinden yürütülür; sonuç JSON’ları workspace ve job kapsamlı storage referansına yazılır, run metadata’sı bellek veya PostgreSQL repository’sinde saklanır. Proje-scope’lu analiz endpoint’i, eşitlik tabanlı filtreyi veri satırlarına uygular ve `filters` ile hipotez bağlamını her tool-run argümanına ekler. Gövdesiz eski endpoint çağrıları boş filtre varsayımıyla korunur.
- **Doğrulama:** Filtreli analiz testi ilk çalıştırmada audit argümanında `filters` olmadığı için, hipotez testi ise plan adımlarında `hypothesis` olmadığı için kırmızıydı. Uygulama sonrasında analysis + project API hedef paketi `22 passed, 1 skipped`.
- **Kalan iş:** Fiziksel join ve Lazy query oluşturucusu T06.2 kapsamında açık.

### 2026-08-17 — T06.2 Onaylı connection join audit’i

- **Durum:** Devam ediyor; join koşulu audit bağlamı tamamlandı.
- **Yapılan:** Analiz isteği opsiyonel bir `connection_id` kabul eder. Candidate yalnız seçili proje kapsamındaysa, analiz edilen dataset’i içeriyorsa ve `AUTO_APPROVED` ya da review ile `APPROVED` durumundaysa kabul edilir. Connection kimliği, iki dataset kimliği ve teknik sol/sağ anahtarları tüm tool-run kayıtlarındaki `join` argümanına eklenir. Bu kontrol job oluşturulmadan önce yapılır.
- **Doğrulama:** Yeni join-audit testi başlangıçta `join` argümanı olmadığı için kırmızıydı. Uygulama sonrasında join endpoint + analysis determinizm hedef paketi `9 passed`.
- **Kalan iş:** Onaylı koşulun fiziksel join yürütmesi ve DuckDB/Polars Lazy query oluşturucusu henüz eklenmedi.

### 2026-08-17 — T06.2 Fiziksel DuckDB join yürütmesi

- **Durum:** Devam ediyor; filtreli fiziksel join ve query audit tamamlandı.
- **Yapılan:** DuckDB query builder, filtreleri parametreli uygular ve yalnız onaylı candidate'ın saklı anahtarlarıyla inner join yapar. Join çıktısı doğrudan planner'a aktarılır; query sürümü, satır sayısı, filtre ve join bağlamı tool-run'a yazılır. Keyfi SQL/join kabul edilmez.
- **Doğrulama:** Query builder ve API hedef paketi `17 passed, 1 skipped`; tam backend regresyonu `136 passed, 14 skipped`.

### 2026-08-17 — T06.3 Evidence budget hard-stop

- **Durum:** Tamamlandı.
- **Yapılan:** Evidence builder canonical JSON byte bütçesi altında zorunlu özet, kapsam, sınırlılık ve trace referansını korur; optional slice'ları kararlı sırada ekler. Zorunlu alanlar sığmazsa verifier `EVIDENCE_UNAVAILABLE` ile confidence/class üretmeden durur. Insight repository'nin yalnız verified ve evidence içeren sonucu kabul eden sınırı korunur.
- **Doğrulama:** Evidence builder ve hard-stop testleri `5 passed`; tam backend regresyonu `139 passed, 14 skipped`.

### 2026-08-12 — T06.3 Fail-closed verifier ve Evidence Package çekirdeği

- **Durum:** Devam ediyor.
- **Yapılan:** Verifier, örneklem 10 kaydın altındaysa confidence/class üretmeden `INSUFFICIENT_DATA` ile duruyor. Yeterli örneklemde data quality, coverage ve effect ölçülerinden tekrar üretilebilir confidence/class hesaplıyor; Evidence Package özet ölçüleri ve backend-retained trace işaretini taşıyor.
- **Etkilenen dosyalar:** `backend/app/analysis/{verifier,evidence}.py`, `backend/tests/test_verifier.py`.
- **Doğrulama:** Kırmızı testte verifier modülü yoktu. Uygulama sonrası verifier testleri `2 passed`; tüm yerel backend suite `54 passed, 10 skipped in 3.97s`.
- **Açık iş:** PRD’deki kesin confidence formülü/sabit eşikleri açık olarak kod tabanında bulunmadığından kullanılan ağırlıklar geçici teknik varsayımdır; kalıcı evidence serialization ve PRD formülü netleştiğinde güncellenecek.

### 2026-08-12 — T06.4 Evidence-only Insight / Ask AI policy çekirdeği

- **Durum:** Tamamlandı (policy katmanı).
- **Yapılan:** Insight validator yalnızca evidence içinde bulunan sayıları kabul ediyor; e-posta deseni/PII, `neden oldu`/`sebep oldu` türü nedensellik dili ve evidence dışı sayıları fail-closed reddediyor. Sağlayıcıdan bağımsız provider/prompt modül sınırları eklendi.
- **Etkilenen dosyalar:** `backend/app/ai/{__init__,provider,prompts,validator}.py`, `backend/tests/test_insight_policy.py`.
- **Doğrulama:** Kırmızı testte ai paketi yoktu. Uygulama sonrası insight policy testleri `2 passed`; tüm yerel backend suite `56 passed, 10 skipped in 3.73s`.
- **Açık risk:** Gerçek LLM sağlayıcısı ve feedback persistence PRD’de seçilmemiştir; yalnızca egress/output güvenlik sözleşmesi teslim edildi.

### 2026-08-12 — T06.5 Connections, Insights, Ask AI ve Show Your Work UI

- **Durum:** Tamamlandı (frontend kapsamı).
- **Yapılan:** Connections ekranında coverage/cardinality ve teknik bağlantı açıklaması; Insights ekranında confidence sınıfı, kapsam, sınırlılıklar ve açılır Show Your Work trace; Ask AI ekranında evidence-only/PII’siz kullanım bildirimi eklendi. Trace; dataset version, filtre, join ile run/step bilgisini gösteriyor. Metinler ilişkiyi nedensellik olarak sunmuyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,styles.css,features/insights/InsightWorkspace.tsx,features/insights/InsightWorkspace.test.tsx}`.
- **Doğrulama:** Kırmızı testte InsightWorkspace modülü yoktu; trace testi kapalı paneli beklediği için `initialTrace` test durumu ile gerçek açık-panel davranışına uyarlandı. Feature testleri `3 passed`; tüm frontend suite `17 passed`; production build başarılı.
- **Açık risk:** Ekranlar demo evidence verisiyle çalışıyor; kalıcı Connection/Analysis/Evidence API adapter’ı, T06 persistence açık işleri tamamlandığında bağlanacak.

### 2026-08-12 — T07.1 Google Drive user-selected adapter sözleşmesi

- **Durum:** Tamamlandı (provider-neutral kontrat).
- **Yapılan:** Google Drive adapter minimum `drive.file` scope ile tanımlandı. Sadece picker callback’inden gelen `{file_id, name}` bilgisi workspace kapsamında seçili dosya olarak saklanıyor; seçim audit olayı yaratıyor. Klasör kimliği, sürekli tarama niyeti ve seçilmemiş dosyayı indirme girişimi fail-closed reddediliyor.
- **Etkilenen dosyalar:** `backend/app/integrations/{__init__,google_drive}.py`, `backend/tests/test_drive_adapter.py`.
- **Doğrulama:** Kırmızı testte integrations paketi yoktu. Uygulama sonrası Drive adapter testleri `2 passed`; tüm yerel backend suite `58 passed, 10 skipped in 3.61s`.
- **Açık risk:** Google OAuth client ID/secret, callback URL, token şifreleme anahtarı ve gerçek Drive API adapter’ı PRD’de verilmediği için gerçek OAuth redirect/download/upload bağlantısı yapılamadı. Bu bilgiler sağlandığında mevcut güvenli selection contract’ına bağlanacak.

### 2026-08-12 — T07.2 Clean-only export ve PDF evidence report

- **Durum:** Tamamlandı (backend renderer sözleşmesi).
- **Yapılan:** CSV renderer yalnızca `CLEAN` dataset version kabul ediyor; raw sürüm export’u fail-closed reddediliyor. ReportLab ile üretilen evidence PDF, kaynak, kapsam, confidence ve sınırlılık alanlarının tamamını zorunlu kılıyor.
- **Etkilenen dosyalar:** `backend/app/services/exports.py`, `backend/tests/test_exports.py`.
- **Doğrulama:** Kırmızı testte exports modülü yoktu. Uygulama sonrası export testleri `2 passed`; tüm yerel backend suite `60 passed, 10 skipped in 4.04s`.
- **Açık risk:** XLSX renderer, export job/audit persistence, workspace permission kontrolü ve Drive’a gerçek upload; kalıcı dataset/export API modeline bağlanacak sonraki operasyonel işlerde tamamlanmalı.

### 2026-08-12 — T07.3 Reports UI

- **Durum:** Tamamlandı (frontend kapsamı).
- **Yapılan:** Reports ekranında workspace/dataset/period/author/status/updated bilgisi taşıyan rapor satırları; completed/processing/failed durumları; görünür retry eylemi ve kaynak/kapsam/confidence/sınırlılık koruyan report preview eklendi. Mobil düzen, preview’i önceleyerek liste satırlarının erişilebilir kalmasını sağlıyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,styles.css,features/reports/Reports.tsx,features/reports/Reports.test.tsx}`.
- **Doğrulama:** Kırmızı testte Reports modülü yoktu. Uygulama sonrası Reports testleri `2 passed`; tüm frontend suite `19 passed`; production build başarılı.
- **Açık risk:** Reports ekranı demo export kayıtlarını kullanıyor; gerçek export job/status API’si T07.2’nin persistence açık işi tamamlandığında adapter ile bağlanacak.

### 2026-08-12 — T08.1 İdempotent product event instrumentation

- **Durum:** Tamamlandı (event sözleşmesi).
- **Yapılan:** Workspace/import/review/export/insight/feedback/verifier rejection olay türleri için workspace, actor ve correlation ID içeren idempotent emitter eklendi. `first_verified_insight_minutes` ile `review_completion_rate` metriklerinin event-to-query haritası kodda tanımlı.
- **Etkilenen dosyalar:** `backend/app/telemetry/{__init__,events}.py`, `backend/tests/test_events.py`.
- **Doğrulama:** Kırmızı testte telemetry paketi yoktu. Uygulama sonrası events testleri `2 passed`; tüm yerel backend suite `62 passed, 10 skipped in 4.36s`.
- **Açık risk:** Emitter şu an in-memory contract’tır; kalıcı analytics sink ve dashboard sağlayıcısı PRD’de belirtilmediği için T10 deployment/observability kararına bağlanacak.

### 2026-08-12 — T08.2 PII-safe structured logs, metric ve trace

- **Durum:** Tamamlandı (observability sözleşmesi).
- **Yapılan:** Structured logger; correlation ID, job ID ve run ID zincirini koruyor; e-posta/telefon/token/API key/secret/authorization alanlarını `[REDACTED]` olarak maskeliyor. Queue depth, latency ve error code metriği için başlangıç sözleşmesi; operasyon runbook başlangıcı eklendi.
- **Etkilenen dosyalar:** `backend/app/telemetry/logging.py`, `backend/tests/test_correlation.py`, `infra/observability/README.md`.
- **Doğrulama:** Kırmızı testte telemetry logging modülü yoktu. Uygulama sonrası correlation testleri `2 passed`; tüm yerel backend suite `64 passed, 10 skipped in 3.07s`.
- **Açık risk:** Gerçek log sink, dashboard ve uyarı sağlayıcısı seçilmedi; infra README bu bağımlılığı T10.1 deployment kararına açıkça bırakıyor.

### 2026-08-12 — T09.1 PRD acceptance ve security test matrisi

- **Durum:** Tamamlandı.
- **Yapılan:** Makro/parola/CSV, PII egress, keyfi tool input, review/checkpoint resume, confidence/insufficient data, lineage/workspace izolasyonu, deterministik analiz, frontend akışları ve Docker iç ağ senaryolarını test/fixure/komutla eşleyen acceptance matrisi oluşturuldu.
- **Etkilenen dosyalar:** `docs/ACCEPTANCE_MATRIX.md`, `backend/tests/test_acceptance_matrix.py`.
- **Doğrulama:** Matris testi başlangıçta belge olmadığından kırmızıydı. Sonrasında matris testi `1 passed`; tüm backend suite `65 passed, 10 skipped in 4.09s`; frontend `19 passed` + build; PostgreSQL Docker iç ağ paketi `32 passed in 5.56s`.
- **Açık risk:** Gerçek process-level sandbox, OAuth ve üretim secret manager sağlayıcıları seçilmediği için matris bunları açık yayın öncesi kapı olarak işaretler.

### 2026-08-12 — T09.2 Performans ve resilience baseline

- **Durum:** Tamamlandı (smoke/contract kapsamı).
- **Yapılan:** 10.000 satırlık CSV parse için 4 saniye altı smoke bütçesi test edildi. Retry, checkpoint, worker restart, cancel ve import limit testleri ile resilience kanıtı bir performance baseline belgesinde toplandı.
- **Etkilenen dosyalar:** `backend/tests/test_performance_resilience.py`, `docs/PERFORMANCE_BASELINE.md`.
- **Doğrulama:** 10.000 satır parse smoke testi `1 passed in 0.13s`.
- **Açık risk:** Bu gerçek ilk-insight p50/p90 ölçümü değildir; gerçek worker/storage/LLM/OCR bağlandıktan sonra staging’de uçtan uca ölçülmelidir.

### 2026-08-12 — T09.3 Ekran bazlı Design QA ve kritik E2E navigasyonu

- **Durum:** Tamamlandı.
- **Yapılan:** Yerel uygulamada Data Hub → Review Queue → Data Hub → Insights → Reports akışı kontrol edildi. Data Hub tabları, Review Queue before/after karşılaştırması, insight Show Your Work ve Reports retry eylemi erişilebilir DOM üzerinden doğrulandı. 390×844 mobil görünümde Review Queue Onayla/Reddet ve Reports Yeniden dene eylemleri korunuyor.
- **Etkilenen dosyalar:** Kod değişikliği yok; QA kanıtı bu kayda eklendi.
- **Doğrulama:** Kritik ekran kontrolü başarılı; mobil içeriğin doğrulaması `reviewActions: true`, `reportRetry: true`. Yan menünün mobilde gizli olması DESIGN.md responsive kuralıyla uyumlu bulundu.
- **Açık risk:** Gerçek backend job/evidence/export API’leri yerine bazı ekranlar demo adapter verisi kullanıyor; kalıcı API bağlama işleri açık risklerde duruyor.

### 2026-08-12 — T10.1 Staging/production deployment runbook

- **Durum:** Tamamlandı (provider-neutral operasyon hazırlığı).
- **Yapılan:** Ortam topolojisi, central secret yönetimi, migration sırası, staging smoke, backup/restore ve non-destructive rollback adımlarını içeren deployment runbook eklendi.
- **Etkilenen dosyalar:** `infra/runbooks/DEPLOYMENT.md`, `backend/tests/test_deployment_runbook.py`.
- **Doğrulama:** Runbook testi başlangıçta belge bulunmadığı için kırmızıydı. Uygulama sonrası test `1 passed`; tüm yerel backend suite `67 passed, 10 skipped in 4.35s`.
- **Açık risk:** Gerçek cloud/managed servis sağlayıcısı, secret manager, region ve production kapasite kararı hala gerekli; runbook dış ortama deploy işlemi gerçekleştirmez.

### 2026-08-12 — T10.2 UAT demo ve release gate

- **Durum:** Tamamlandı (release kanıtı); production rollout bloklu.
- **Yapılan:** UAT demo akışını, otomatik test kanıtlarını, yayın öncesi kontrol maddelerini ve production bloklarını tek release gate belgesinde topladım. Upload → Review → Clean Dataset → Connection → Verified Insight → Export akışı açıkça tanımlandı.
- **Etkilenen dosyalar:** `docs/RELEASE_GATE.md`, `backend/tests/test_release_gate.py`.
- **Doğrulama:** Release gate testi başlangıçta belge bulunmadığı için kırmızıydı. Sonrasında release gate testi `1 passed`; tam backend suite `68 passed, 10 skipped in 4.15s`; frontend `19 passed` + production build; Docker PostgreSQL iç ağ paketi `32 passed in 3.38s`.
- **Bloklayan açık kararlar:** Gerçek OAuth client/secret/callback ve token şifreleme; process/container sandbox sağlayıcısı; managed PostgreSQL/queue/object storage/secret manager/log sink/region/retention seçimi; PRD’de net olmayan confidence/otomatik dönüşüm eşikleri. Bu kararlar olmadan gerçek production rollout yapılmayacak.

## Görev Durumu

| Görev | Durum | Kanıt | Not |
|---|---|---|---|
| T01.1 | Tamamlandı | 7 backend test + compose config doğrulaması | Local service manifesti ve readiness endpoint’i eklendi. |
| T01.2 | Tamamlandı | 9 backend test | Typed settings, safe error response ve correlation ID eklendi. |
| T01.3 | Tamamlandı | 5 frontend test + production build + responsive QA | Semantic token ve ortak UI primitives eklendi. |
| T02.1 | Tamamlandı | PostgreSQL iç ağ entegrasyon testi: 4 passed | Workspace, üyelik ve audit migration/adapter’ı doğrulandı. |
| T02.2 | Tamamlandı | PostgreSQL iç ağ entegrasyon testi: 11 passed | Dataset/version, workflow/checkpoint, evidence/insight şeması ve adapter’ları doğrulandı. |
| T02.3 | Tamamlandı | Auth/authorization API testleri: 3 passed | Provider-neutral auth ve workspace guard sözleşmesi eklendi. |
| T03.1 | Tamamlandı | Import metadata testleri: 3 passed | Upload validation, hash ve storage reference contract’i eklendi. |
| T03.2 | Tamamlandı | Parser testleri: 2 passed | CSV encoding/delimiter ve XLSX sheet discovery sözleşmesi eklendi. |
| T03.3 | Tamamlandı | PII/extraction testleri: 3 passed | Fail-closed PII egress ve düşük confidence review yönlendirmesi eklendi. |
| T03.4 | Tamamlandı | 10 frontend test + build + responsive QA | New Analysis import UI ve güvenli durum yüzeyleri eklendi. |
| T04.1 | Tamamlandı | PostgreSQL memory integration: 16 passed | Profil sinyalleri, workspace memory ve reuse audit doğrulandı. |
| T04.2 | Tamamlandı | Cleaning/quality testleri: 37 backend test | Data-loss hard-stop, reason codes ve fail-closed normalization eklendi. |
| T04.3 | Tamamlandı | 41 backend test; PostgreSQL iç ağ testi: 22 passed | Approve/Reject/Edit, audit ve checkpoint resume doğrulandı. |
| T04.4 | Tamamlandı | 12 frontend test + production build + desktop/mobile QA | Data Hub, Review Queue, structured edit ve responsive karar akışı eklendi. |
| T05.1 | Tamamlandı | 45 backend test; PostgreSQL iç ağ testi: 29 passed | Queue recovery, idempotency, checkpoint retry/cancel ve worker entrypoint doğrulandı. |
| T05.2 | Tamamlandı | 48 backend test; Docker iç ağ testi: 32 passed | Allowlist, şema doğrulama, timeout ve fail-closed tool sözleşmesi doğrulandı. |
| T05.3 | Tamamlandı | 14 frontend test + production build | Global job indicator, drawer, cancel/retry ve responsive davranış eklendi. |
| T06.4 | Tamamlandı | 56 backend test | Evidence-only validator, PII/nedensellik/sayı güvenlik politikası doğrulandı. |
| T06.5 | Tamamlandı | 17 frontend test + production build | Connections, Insights, Ask AI ve Show Your Work UI eklendi. |
| T07.1 | Tamamlandı | 58 backend test | User-selected Drive adapter, minimum scope ve fail-closed selection doğrulandı. |
| T07.2 | Tamamlandı | 60 backend test | Clean-only CSV ve evidence PDF renderer doğrulandı. |
| T07.3 | Tamamlandı | 19 frontend test + production build | Reports list, preview, status ve retry UI eklendi. |
| T08.1 | Tamamlandı | 62 backend test | İdempotent product event ve metric mapping doğrulandı. |
| T08.2 | Tamamlandı | 64 backend test | PII-safe structured log, correlation ve metric sözleşmesi doğrulandı. |
| T09.1 | Tamamlandı | Backend 65; frontend 19; Docker 32 test | Kabul/security test matrisi ve komutları doğrulandı. |
| T09.2 | Tamamlandı | 10k CSV parse: 0.13 sn | Performance smoke ve resilience baseline eklendi. |
| T09.3 | Tamamlandı | Desktop/mobile kritik UI QA | Data Hub, Review, Insights ve Reports akışları doğrulandı. |
| T10.1 | Tamamlandı | 67 backend test | Deployment secret/migration/backup/rollback runbook doğrulandı. |
| T10.2 | Tamamlandı (rollout bloklu) | Backend 68; frontend 19; Docker 32 test | Release gate ve UAT akışı belgeli; production kararları bekliyor. |

## Açık Kararlar

1. Auth provider ve session stratejisi seçilmedi.
2. Local geliştirme sağlayıcıları kesin: Docker Compose üzerinde PostgreSQL, Redis ve MinIO. Dışarıdan erişilebilir ilk staging gerektiğinde düşük maliyetli ilk aday Railway’dir; API, worker, PostgreSQL ve Redis ayrı servis olacaktır. AWS kaynakları bu aşamada oluşturulmayacaktır.
3. LLM/OCR sağlayıcıları ve veri işleme bölgesi seçilmedi.
4. DESIGN.md ilkesi gereği, T03.4 veya sonraki yeni frontend ekranı öncesinde kullanıcıya kısa tasarım özeti/onayı sunulacak.

## Sonraki Adım Kontrolü

- [x] T01.1 için mevcut prototip/manifestleri PLAN.md mimarisiyle karşılaştır.
- [x] T01.1 kabul testini yaz ve başlangıçta başarısız olduğunu doğrula.
- [x] Local service yapılandırmasını uygula.
- [x] Doğrulama komutlarını çalıştır; sonucu bu dosyaya ekle.
- [x] T01.1 yalnızca kanıt sonrası `Tamamlandı` durumuna geçir.
- [x] T01.2 için güvenli hata gövdesi, typed config ve correlation ID testlerini yaz.
- [x] T01.3 için DESIGN.md token/ortak bileşen testlerini yaz ve tasarım özetini kaydet.
- [x] T01.3 için desktop/tablet/mobile Design QA yap ve mevcut overview prototipini token sistemine bağla.
- [x] T02.1 için workspace izolasyonu veri modeli testini yaz.
- [x] T02.2 için dataset version lineage ve ham veri değişmezliği testlerini yaz.
- [x] T02.3 için authentication ve workspace authorization testlerini yaz.
- [x] T03.1 için upload limitleri ve import metadata testlerini yaz.
- [x] T03.2 için CSV/XLSX parser ve encoding testlerini yaz.
- [x] T03.3 için PII gateway fail-closed testlerini yaz.
- [x] T03.4 için frontend tasarım özeti onayı ve import UI state testlerini yaz.
- [x] T04.1 için profiling ve workspace memory testlerini yaz.
- [x] T04.2 için quality issue ve data-loss hard-stop testlerini yaz.
- [x] T04.3 için review decision ve checkpoint resume API testlerini yaz.
- [x] T04.4 için Data Hub ve merkezi Review Queue ekranı tasarım özeti/onayını al.
- [x] T05.1 için durable queue worker, checkpoint, retry/cancel ve idempotency testlerini yaz.
- [x] T05.2 için tool registry ve sandbox güvenlik testlerini yaz.
- [x] T05.3 için global job indicator tasarım özeti/onayını al.
- [x] T06.1 için deterministic connection discovery testlerini yaz.
- [x] T06.5 için Connections, Insights, Ask AI ve Show Your Work tasarım özeti/onayını al.
- [x] T07.1 için Google Drive OAuth/adapter sözleşmesi testlerini yaz.
- [x] T07.2 için clean-only export ve evidence report testlerini yaz.
- [x] T07.3 için Reports UI tasarım özeti/onayını al.
- [x] T08.1 için idempotent product event testlerini yaz.
- [x] T08.2 için PII-safe structured log ve correlation testlerini yaz.
- [x] T09.1 için PRD acceptance/security test matrisi oluştur.
- [x] T09.2 için benchmark ve resilience testlerini yaz.
- [x] T09.3 için ekran bazlı responsive/accessibility QA ve E2E kontrollerini çalıştır.
- [x] T10.1 için staging/production deployment runbook ve secret/migration kontrol listesini oluştur.
- [x] T10.2 için UAT demo/release gate checklist ve kanıt raporunu hazırla.
- [x] T10.3 local-first provider/environment sözleşmesini ve Railway hazırlık runbook’unu oluştur.

### 2026-08-12 — T10.3 Local-first deployment taşınabilirliği

- **Durum:** Tamamlandı; hiçbir harici/ücretli bulut kaynağı oluşturulmadı.
- **Yapılan:** Local Compose varsayılanları PostgreSQL, Redis ve MinIO olarak korundu. Database, queue, S3-compatible object storage ve secret çözümlemesi için provider-neutral runtime ayarları (`TRUVEN_*_PROVIDER`) ve environment tabanlı secret provider sözleşmesi eklendi. Railway’e ileride geçiş için API/worker/PostgreSQL/Redis’in ayrı servis kalacağı ve aynı environment isimlerinin kullanılacağı runbook eklendi.
- **Etkilenen dosyalar:** `backend/app/{config,providers}.py`, `backend/tests/{test_runtime_providers,test_deployment_runbook}.py`, `docker-compose.yml`, `.env.example`, `README.md`, `infra/runbooks/{DEPLOYMENT,RAILWAY}.md`, `PLAN.md`.
- **Doğrulama:** Yeni provider testleri başlangıçta `app.providers` bulunamadığı için kırmızıydı; Railway runbook testi dosya bulunamadığı için kırmızıydı. Uygulama sonrası hedef testler `5 passed`; `docker compose --env-file .env.example config --quiet` geçti. Tam regresyon: backend `72 passed, 10 skipped`; frontend `19 passed` ve production build başarılı; Docker iç ağ PostgreSQL paketi `32 passed`.
- **Local Compose smoke:** PostgreSQL, Redis, MinIO, API, worker ve web servisleri local Docker’da healthy/çalışır duruma getirildi. `GET http://localhost:8000/ready` beklenen readiness gövdesini; `GET http://localhost:5173` Vite HTML çıktısını döndürdü. Servisler yerel geliştirme için çalışır bırakıldı.

### 2026-08-12 — T10.4 Local MinIO object storage entegrasyonu

- **Durum:** Tamamlandı; harici veya ücretli bulut kaynağı oluşturulmadı.
- **Yapılan:** `ObjectStorage` sözleşmesine S3-compatible adapter eklendi. Runtime’da endpoint/bucket/credential bulunduğunda API artık MinIO’ya yazıyor; bunlar yoksa test ve bağımsız kullanım için in-memory adapter korunuyor. Boto3 yalnızca S3 adapterı çalıştırıldığında yüklenir. Compose test paketi MinIO’ya bağlı gerçek put/get testini içeriyor.
- **Etkilenen dosyalar:** `backend/app/{main.py,services/storage.py}`, `backend/tests/{test_import_limits.py,fixtures/local-compose-smoke.csv}`, `requirements.txt`, `backend/pyproject.toml`, `docker-compose.yml`, `PLAN.md`.
- **Doğrulama:** Factory testleri önce adapter bulunamadığı için kırmızıydı. Host test paketi `5 passed, 1 skipped`; Docker Compose PostgreSQL+MinIO iç ağ paketi `35 passed`. Yeniden oluşturulan local API’ye `local-compose-smoke.csv` gönderildi; HTTP 200 ile SHA-256, byte size ve `raw/demo_workspace/...` storage reference döndü. API, worker, PostgreSQL, Redis, MinIO ve web local Docker’da çalışır bırakıldı.
- **Sonraki teknik boşluk:** Worker orchestration hâlâ in-process queue adapter’ına dayanıyor; Redis’in gerçek durable queue taşıyıcısı olarak bağlanması local MVP dayanıklılığı için bir sonraki P0 dilimdir.

### 2026-08-12 — T10.5 Local Redis queue adapterı

- **Durum:** Tamamlandı; ücretli veya harici bulut kaynağı oluşturulmadı.
- **Yapılan:** API ve worker process’lerinin paylaşabileceği `RedisJobQueue` eklendi. Adapter job kimliklerini Redis listesine yazar/okur; URL ve queue adı constructor aracılığıyla taşınır. Mevcut in-memory `DurableOrchestrator` birim testleri ayrı fallback olarak korunur.
- **Etkilenen dosyalar:** `backend/app/worker/redis_queue.py`, `backend/tests/test_workflow_durability.py`, `requirements.txt`, `backend/pyproject.toml`, `docker-compose.yml`, `PLAN.md`.
- **Doğrulama:** Yeni test önce `app.worker.redis_queue` bulunamadığı için kırmızıydı. Unit test paketi `5 passed, 3 skipped`; Docker Compose PostgreSQL+Redis+MinIO iç ağ paketi `38 passed`.
- **Sonraki teknik boşluk:** API import endpoint’i hâlâ demo job’ını process içi `JOBS` koleksiyonunda oluşturuyor. Bu endpoint’in PostgreSQL workflow kaydı + Redis enqueue ile gerçek worker akışına bağlanması bir sonraki local MVP dilimidir.

### 2026-08-12 — T10.6 Kalıcı import workflow ve Redis worker tüketimi

- **Durum:** Tamamlandı; yalnızca local Docker Compose servisleri kullanıldı.
- **Yapılan:** Sıralı SQL migration runner ve `schema_migrations` ledger eklendi; önceden oluşturulmuş local şema, anchor tablolara göre güvenli biçimde ledger’a işlendi. Compose’a migration servisi eklendi. `postgresql://` bağlantıları uygulamada yüklü olan `psycopg` v3 sürücüsüne normalize edilir. Import endpoint’i local kalıcı workspace’i oluşturuyor, PostgreSQL `analysis_jobs` kaydı açıyor ve idempotent Redis queue mesajı yayımlıyor. Worker startup’ta kuyruk/veritabanı bekleyen işleri alıp `QUEUED → RUNNING → COMPLETED` state zincirini yazar; handler hatası `FAILED`a gider.
- **Etkilenen dosyalar:** `backend/app/{db,migrate,main.py,models/identity.py,services/import_dispatch.py,worker/{__main__,runner,redis_queue}.py}`, `backend/tests/{test_db,test_import_dispatch,test_workspace_isolation,test_workflow_durability}.py`, `docker-compose.yml`, `PLAN.md`.
- **Doğrulama:** Migration runner testleri başlangıçta export bulunamadığı için kırmızıydı; psycopg URL testi başlangıçta normalizer bulunamadığı için kırmızıydı; workspace/dispatcher/worker state testleri de eksik davranışlarda kırmızıydı. Local Compose doğrulamasında test CSV importu PostgreSQL’de `QUEUED`, Redis’te `1` mesaj oluşturdu. Worker başlatıldıktan sonra PostgreSQL’de `COMPLETED`, Redis `LLEN truven:jobs = 0` görüldü. Migration container `already current` sonucu döndürdü. Tam regresyon: backend `86 passed, 12 skipped`; frontend `19 passed` ve production build başarılı; Docker PostgreSQL+Redis+MinIO paketi `44 passed`.
- **Sonraki teknik boşluk:** Import parse/profil sonuçları hâlâ API process belleğinde tutuluyor. Worker’ın raw MinIO object’i okuyup parse/profil/cleaning çıktısını PostgreSQL dataset/version modellerine kalıcı yazması local MVP’nin sonraki veri-kalıcılığı dilimidir.

### 2026-08-12 — T10.7 Kalıcı raw dataset/version lineage kaydı

- **Durum:** Tamamlandı; local Compose dışı kaynak kullanılmadı.
- **Yapılan:** Kalıcı import workflow, workspace oluşturduktan sonra PostgreSQL dataset kaydı ve MinIO raw object referanslı immutable raw version oluşturuyor. Ardından Redis’e gönderilen workflow job artık dataset yerine raw dataset version UUID’sini taşıyor. API yanıtı persistent dataset ID’sini döndürüyor; mevcut UI/analiz prototipi için parse edilmiş satırlar process belleğinde geçici olarak erişilebilir kalıyor.
- **Etkilenen dosyalar:** `backend/app/{main.py,services/import_dispatch.py}`, `backend/tests/test_import_dispatch.py`, `PLAN.md`.
- **Doğrulama:** Raw-version dispatch testi başlangıçta workflow constructor’ının dataset repository kabul etmemesi nedeniyle kırmızıydı. Local Compose import smoke’unda PostgreSQL join sorgusu `local-compose-smoke`, doğru `raw/.../local-compose-smoke.csv` storage reference, `2` satır ve job JSON’unda raw version UUID’sini döndürdü.
- **Sonraki teknik boşluk:** Parse/profil/quality çıktılarının worker tarafından raw MinIO object’ten okunup PostgreSQL metadata tablolarına kalıcı yazılması gereklidir; API belleği yalnızca mevcut prototip UI desteği olarak kalmıştır.

### 2026-08-12 — T10.8 Kalıcı import/source-file metadata kaydı

- **Durum:** Tamamlandı; yalnızca local Docker Compose kullanıldı.
- **Yapılan:** UUID import kimliği, PostgreSQL `imports` ve `source_files` metadata repository’si eklendi. Raw dataset version artık `source_file_id` ile ham kaynağa bağlanıyor. Source file kaydı hash, byte size, storage ref ve parse metadata’sını saklıyor.
- **Etkilenen dosyalar:** `backend/app/{models/imports.py,models/datasets.py,services/import_dispatch.py,services/imports.py,main.py}`, `backend/tests/test_import_dispatch.py`, `PLAN.md`.
- **Doğrulama:** Source-file linkage testi başlangıçta workflow constructor’ı metadata repository kabul etmediği için kırmızıydı. Local Compose import smoke sorgusu SHA-256, `31` byte, raw version `source_file_id` ve `{"row_count": 2}` parse metadata’sını aynı lineage kaydında döndürdü.
- **Sonraki teknik boşluk:** Worker, raw MinIO object’i source-file kaydından çözerek parse/profil/quality sonuçlarını PostgreSQL’ye kalıcı yazmalı; API process belleği bu tamamlanana kadar yalnızca prototip UI desteğidir.

### 2026-08-12 — T10.9 Worker tabanlı parse/profil/quality metadata

- **Durum:** Tamamlandı; yalnızca local Docker Compose kullanıldı.
- **Yapılan:** Worker için `ImportProcessingHandler` eklendi. Handler dataset version’dan source file ref’ini çözüyor, MinIO’dan raw CSV’yi okuyor, deterministic parse/profil/quality hesaplıyor ve `source_files.parse_metadata` alanını güncelliyor.
- **Etkilenen dosyalar:** `backend/app/{models/imports.py,worker/{__main__,import_processing}.py}`, `backend/tests/test_import_processing.py`, `PLAN.md`.
- **Doğrulama:** Yeni handler testi başlangıçta modül bulunamadığı için kırmızıydı; uygulama sonrası `9 passed, 4 skipped`. Local Compose import smoke’unda PostgreSQL metadata’sı iki kolonlu profil, `row_count: 2`, boş PII ve boş quality issue listesiyle worker tarafından güncellendi.
- **Sonraki teknik boşluk:** Profil/quality sonuçları source metadata JSON’unda kalıcıdır; PRD’nin ayrı `data_profiles` ve `quality_issues` domain tabloları henüz oluşturulmadı. Bunlar review/cleaning ekranları ve sorgulanabilir audit için sonraki veri modeli dilimidir.

### 2026-08-12 — T10.10 Kalıcı data profile ve quality issue domain kayıtları

- **Durum:** Tamamlandı; local Compose dışında kaynak kullanılmadı.
- **Yapılan:** `004_profiles_quality.sql` migration’ı ile `data_profiles` ve reason-code’lu `quality_issues` tabloları eklendi. Worker her parse sonrası profile upsert ediyor, aynı version’a ait eski issue’ları yenileyip güncel quality sonuçlarını kalıcı tablolara yazıyor.
- **Etkilenen dosyalar:** `backend/migrations/004_profiles_quality.sql`, `backend/app/{models/imports.py,worker/import_processing.py}`, `backend/tests/{test_db,test_import_processing.py,fixtures/local-compose-duplicates.csv}`, `PLAN.md`.
- **Doğrulama:** Yeni persistence çağrısı olmayan handler testi önce kırmızıydı. Local Compose duplicate CSV smoke testinde `data_profiles` kayıt sayısı `2` ve en yeni quality reason code `DUPLICATE_RECORD` olarak sorgulandı.
- **Sonraki teknik boşluk:** Kalıcı quality issue/review kararlarının API ve Data Hub/Review Queue UI’dan okunması henüz memory prototipinden ayrılmadı; sonraki adım query API’leri ve UI veri kaynağını PostgreSQL’ye taşımaktır.
- **Sınır:** Bu çalışma gerçek Redis/S3 istemcisi, Railway deploy’u, OAuth ya da production sandbox uygulaması değildir. Bunlar yalnızca gerçek staging kararı verildiğinde ele alınacaktır.

### 2026-08-12 — T10.11 Kalıcı kalite profili ve sorun sorgu API'si

- **Durum:** Tamamlandı; yalnızca local Docker Compose doğrulaması kullanıldı.
- **Yapılan:** `QualityQueryService` ve `PostgresImportRepository.profile_and_issues_for_version` eklendi. `GET /api/dataset-versions/{dataset_version_id}/quality` endpoint'i kalıcı dataset version profili ile reason-code'lu kalite sorunlarını döndürüyor; kayıt yoksa 404, kalıcı sağlayıcı etkin değilse 503 veriyor. `db-test` profili migration container tamamlanmadan başlamayacak şekilde düzenlendi.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/imports.py,services/quality_query.py}`, `backend/tests/test_quality_query.py`, `docker-compose.yml`, `PLAN.md`.
- **Doğrulama:** Yeni test başlangıçta `app.services.quality_query` bulunamadığı için kırmızıydı. Sonrasında tam host regresyonu `91 passed, 12 skipped`; Docker db-test paketi `47 passed`. Gerçek local Compose smoke akışında duplicate CSV importu sonrası endpoint, `row_count: 2` profili ve `DUPLICATE_RECORD` reason code'lu kalite sorununu döndürdü. Compose config ayrıca `docker compose ... config --quiet` ile doğrulandı.
- **Sonraki teknik boşluk:** Data Hub ve Review Queue frontend sorgularının bu persistent endpoint'e bağlanması, ardından kalıcı review decision kayıtlarının aynı akışa taşınması gerekir.

### 2026-08-12 — T10.12 Import yanıtında dataset-version referansı

- **Durum:** Tamamlandı.
- **Yapılan:** Import API yanıtına `dataset_version_id` eklendi. Persistent akışta bu alan job'ın taşıdığı immutable raw version UUID'sidir; local in-memory fallback'te uyumluluk için dataset ID'sine eşittir.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_api.py`, `PLAN.md`.
- **Doğrulama:** Yeni API sözleşme testi alan henüz bulunmadığı için başlangıçta kırmızıydı; hedef API + kalite endpoint testleri `7 passed`, tam host regresyonu `92 passed, 12 skipped` verdi. Yeniden derlenen local Compose API import smoke yanıtı persistent dataset ID'sinden ayrı, raw version UUID'si olan `dataset_version_id` alanını döndürdü.
- **Sonraki teknik boşluk:** Data Hub/Review Queue, import yanıtındaki bu referansı kullanarak kalıcı kalite endpoint'ine bağlanmalıdır.

### 2026-08-12 — T10.13 Data Hub kalıcı kalite veri bağlama

- **Durum:** Tamamlandı; local Compose dışı kaynak kullanılmadı.
- **Yapılan:** Frontend'e `qualityApi` istemcisi eklendi. `NewAnalysis` import sonucunu App'e iletir; App selected dataset ve immutable dataset version bilgisini Data Hub'a geçirir. Data Hub kalite sekmesi `/api/dataset-versions/{id}/quality` endpoint'inden kalıcı profil/issue verisini okur ve loading, empty, error/retry, loaded durumlarını sunar. Reason code, etkilenen satır ve yalnızca `review` aksiyonundaki sorunlar görünür yönlendirme alır. Görsel kontrolde yakalanan kalite sekmesindeki yanlış `Clean v2` etiketi `Kaynak sürümü` olarak düzeltildi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,features/import/{NewAnalysis.tsx,importApi.ts,importApi.test.ts},features/review/{DataHubReview.tsx,DataHubReview.test.tsx,qualityApi.ts,qualityApi.test.ts}}`, `PLAN.md`.
- **Doğrulama:** Yeni quality API testi önce modül bulunamadığı için kırmızıydı; import sözleşme testi yeni sürüm alanını beklediğinde kırmızıydı; UI testinde sürüm etiketi helper'ı ilk kez eklendiğinde kırmızıydı. Son durumda frontend test paketi `22 passed`; TypeScript/Vite production build başarılı. Local Compose web akışında `local-compose-duplicates.csv` içe aktarıldı, Data Hub kalite sekmesinde `DUPLICATE_RECORD`, `2. satır` ve `İncele` görünür olarak doğrulandı. Son etiket düzeltmesi unit testle doğrulandı.
- **Sonraki teknik boşluk:** Review Queue'nun statik prototip liste/kararlarını `review_items` ve `review_decisions` kalıcı kayıtlarıyla API üzerinden değiştirmek gerekir.

### 2026-08-12 — T10.14 Bekleyen review listesi API'si

- **Durum:** Tamamlandı.
- **Yapılan:** `PostgresReviewService.list_pending` ve `GET /api/workspaces/{workspace_id}/reviews` eklendi. Endpoint yalnızca `PENDING` review öğelerini döndürür. Geçiş döneminde aynı API test çağrısında oluşturulan in-memory review kayıtları öncelikli okunur; aksi durumda runtime'ın PostgreSQL review servisi sorgulanır.
- **Etkilenen dosyalar:** `backend/app/{main.py,services/reviews.py}`, `backend/tests/test_review_resume.py`, `PLAN.md`.
- **Doğrulama:** Yeni endpoint testi başlangıçta 404 ile kırmızıydı. İlk Docker kontrolü, in-memory oluşturma ile kalıcı sorgu arasındaki geçiş uyumsuzluğunu ortaya çıkardı; kapsamlı olmayan tek düzeltmeyle bellek öğeleri önceliklendirildi. Sonrasında host backend paketi `93 passed, 12 skipped`; Docker db-test paketi `48 passed`.
- **Sonraki teknik boşluk:** Review Queue frontend'i bu endpoint'ten listeyi almalı; ardından create/decision endpoint'leri tam olarak persistent review service'e taşınmalıdır.

### 2026-08-12 — T10.15 Şirket-proje odaklı Türkçe navigasyon ve yönlendirme

- **Durum:** Tamamlandı; kalıcı şirket/proje backend modeli için bir sonraki dilim planlandı.
- **Yapılan:** Ana ekran, kullanıcıya açıkça “şirket seç → proje oluştur → veri analiz et” akışını anlatacak şekilde düzenlendi. Şirket/proje kartları Kuzey Yıldızı ve DöngürÇingin bağlamını gösterir; ana eylem artık “Yeni proje oluştur”dur. Sol navigasyon `Yeni proje`, `Veri merkezi`, `İçgörüler`, `Raporlar`, `Bağlantılar`, `Kanıta sor` ve `İnceleme kuyruğu` adlarıyla Türkçeleştirildi; her maddede hover ve klavye odağında küçük açıklama kartı görünür. Data Hub, Review Queue, Connections, Insights, Ask AI ve Reports içeriklerinin kullanıcıya dönük genel etiketleri Türkçeleştirildi. Görsel kontrolde şirket satırlarında başlık/açıklama sıkışıklığı saptanıp blok düzenine alındı.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx,styles.css,features/review/{DataHubReview.tsx,DataHubReview.test.tsx},features/insights/{InsightWorkspace.tsx,InsightWorkspace.test.tsx},features/reports/Reports.tsx}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Önce yeni ana ekran metni testi kırmızıydı; UI uygulamasından sonra eski İngilizce etiket bekleyen Data Hub/Insight testleri ortaya çıktı ve Türkçe kullanıcı sözleşmesine güncellendi. Nihai ön yüz paketi `9` test dosyasında `22 passed`; `npm run build` (TypeScript + Vite) başarılı. Güncel local Docker Compose web ekranı görsel olarak denetlendi.
- **Sınır / sonraki teknik boşluk:** Şirket ve proje kartları henüz kullanıcı akışını açıklayan arayüz verisidir; PostgreSQL’de gerçek `companies`/`projects` kayıtları henüz yoktur. T10.16 bu hiyerarşiyi kalıcı modele, seçili proje bağlamına ve ilgili izolasyon testlerine bağlayacaktır.

### 2026-08-12 — T10.16 Kalıcı şirket ve proje veri modeli

- **Durum:** Tamamlandı.
- **Yapılan:** `companies` ve `projects` tabloları ile dataset için opsiyonel `project_id` ilişkisi eklendi. Workspace altında şirket oluşturma/listeleme, şirket altında proje oluşturma/listeleme API’leri sağlandı. Import endpoint'i seçili `project_id`nin workspace'e ait olduğunu doğrular; başka workspace'e ait proje ile yükleme 404 döner. Kalıcı import workflow’u dataset kaydını seçilen proje kimliğiyle ilişkilendirir.
- **Etkilenen dosyalar:** `backend/{migrations/005_companies_projects.sql,app/{main.py,models/{companies.py,datasets.py},services/import_dispatch.py},tests/{test_company_projects.py,test_import_dispatch.py,test_db.py}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Host backend regresyonu `96 passed, 13 skipped`. Local Docker Compose PostgreSQL testinde şirket/proje API izolasyonu, kalıcı repository ve dataset–project ilişkisi `3 passed` ile doğrulandı.
- **Sonraki teknik boşluk:** Frontend'in statik şirket/proje kartları bu API'lere bağlanmalı; ardından seçili proje bağlamı New Project formu ve Data Hub/Insights sorgularında kalıcı olarak taşınmalıdır.

### 2026-08-12 — T10.17 Frontend şirket/proje API bağlama ve seçili proje bağlamı

- **Durum:** Devam ediyor.
- **Yapılan:** `submitImport` artık isteğe bağlı `project_id` parametresini güvenli biçimde import URL'sine ekliyor. New Project ekranı seçili şirket ve proje adlarını breadcrumb'da gösterebilecek prop sözleşmesini aldı; böylece seçili proje bağlamı dosya yüklemeye aktarılmaya hazır.
- **Doğrulama:** Yeni proje kimliği gönderim testi önce kırmızıydı; sonrasında `importApi` paketi `2 passed` ve frontend production build başarılı.
- **Sıradaki iş:** Şirket/proje istemcisi, ana ekranda API listesi ve proje oluşturma akışı; ardından seçili proje props'unu App'ten NewAnalysis'e geçirmek.
- **Güncelleme:** `companyApi` istemcisi ve ana ekranda kalıcı şirket listesi eklendi. Statik şirket kartları yerine workspace kapsamlı API yanıtı kullanılıyor; yükleniyor ve hata durumları görünür. Yeni istemci testi `1 passed`; production build başarılı.
- **Güncelleme:** Seçilen şirket için proje listeleme istemcisi eklendi. Şirket kartı seçildiğinde projeleri görünür; proje kartı seçildiğinde şirket/proje adı ve `project_id` New Project ekranına aktarılır. API istemci testleri `2 passed`; production build başarılı.
- **Güncelleme:** Ana ekrana isim-temelli şirket oluşturma formu eklendi. Boş çalışma alanında “İlk şirketinizi ekleyin”, mevcut listede “Farklı bir şirket ekle” dili kullanılır; oluşturulan şirket otomatik seçilir ve kullanıcı şirket kartlarından istediği şirkete dönebilir. Company API testleri `3 passed`; production build başarılı.
- **Belge eşitlemesi:** `PLAN.md` temel akış ve veri modeline `Workspace → Şirket → Proje` hiyerarşisini ekler; T10.17’nin tamamlanan ve kalan kabul kriterlerini ayırır. `README.md` ilk şirket oluşturma, şirket değiştirme ve proje bağlamlı import kullanımını açıklar.
- **Tamamlanma:** Arayüzden proje adı ve isteğe bağlı analiz amacıyla proje oluşturma eklendi. Şirket seçilmeden Yeni Proje açılırsa kullanıcı ana ekrana geri yönlendirilir; proje seçilmeden dosya yükleme görünmez. Proje oluşturulduğunda otomatik seçilir ve New Analysis ekranına geçilir. Data Hub breadcrumb'ı seçili şirket/proje bağlamını gösterir.
- **Doğrulama:** Yeni create-project API testi ilk olarak eksik fonksiyon nedeniyle kırmızıydı. Data Hub breadcrumb testi de props eklendikten sonra yeşile döndü. Nihai frontend paketi `10` test dosyasında `27 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** T10.18 — Kalıcı Review Queue frontend bağlama.

### 2026-08-12 — T10.18 Kalıcı Review Queue frontend bağlama

- **Durum:** Devam ediyor.
- **Yapılan:** `GET /api/workspaces/{workspace_id}/reviews` için frontend istemcisi eklendi. İnceleme kuyruğu workspace kapsamlı `PENDING` öğeleri yükler; yükleniyor, boş liste ve hata durumlarını kullanıcıya gösterir. Kuyruk breadcrumb'ı da seçili şirket/projeyi taşır.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,features/review/{DataHubReview.tsx,DataHubReview.test.tsx,reviewApi.ts,reviewApi.test.ts}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni review API istemci testi başlangıçta modül bulunamadığı için kırmızıydı. Son durumda frontend paketi `11` test dosyasında `28 passed`; TypeScript/Vite production build başarılı.
- **Kalan iş:** Kullanıcının listeden seçtiği review öğesinin detay ve karar eylemlerini kalıcı decision endpoint'ine bağlamak.
- **Güncelleme:** Kullanıcı listeden bir review seçmeden karar butonları pasif. Seçilen kalıcı öğenin `subject_ref` ve `PENDING` durumu detay paneline aktarılır; liste boşsa anlaşılır boş durum görünür. Tam frontend regresyonu `11` test dosyasında `28 passed`; production build başarılı.
- **Kalan iş:** Onay/Reddet/Düzenle işlemlerini authenticated actor ile kalıcı decision endpoint'ine göndermek ve başarılı karar sonrası listeyi yenilemek. Bu işlem mevcut auth sağlayıcısı/sesssion modeli kesinleştirilmeden güvenli varsayımla tamamlanmayacaktır.

### 2026-08-12 — Proje bağlamının ekranlar arası taşınması

- **Durum:** Tamamlandı; veri sorgularının proje bazında filtrelenmesi ayrı T10.19 kapsamına alındı.
- **Yapılan:** Seçili şirket/proje bağlamı artık Data Hub'a ek olarak Bağlantılar, İçgörüler, Kanıta Sor, Raporlar ve İnceleme Kuyruğu breadcrumb'larında görünür. Böylece kullanıcı hangi şirket ve proje üzerinde çalıştığını ekran değiştirirken kaybetmez.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,features/{insights/{InsightWorkspace.tsx,InsightWorkspace.test.tsx},reports/{Reports.tsx,Reports.test.tsx}}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Tam frontend paketi `11` test dosyasında `28 passed`; TypeScript/Vite production build başarılı.
- **Sınır:** Bağlam şu anda kullanıcı arayüzünde ve import/Data Hub akışında taşınır. Connections, Insights ve Reports satırları hâlâ prototip veri kullanır; bunların kalıcı project-scoped sorgulara taşınması T10.19'da yapılacaktır.

### 2026-08-12 — T10.19 Proje kapsamlı veri seti sorgusu

- **Durum:** Devam ediyor; veri seti dilimi tamamlandı.
- **Yapılan:** `GET /api/workspaces/{workspace_id}/projects/{project_id}/datasets` endpoint'i eklendi. Endpoint seçili projenin workspace'e ait olduğunu doğrular ve hem bellek fallback'inde hem PostgreSQL repository'sinde yalnızca o projeye bağlı dataset kayıtlarını döndürür. Importtan sonra veri setinin `project_id` bağlamı korunur. Frontend'e `projectDatasetApi` istemcisi eklendi; Veri Merkezi seçili projenin veri setlerini yükleme, boş ve hata durumlarıyla gösterir; aktif import edilen set ayrıca işaretlenir.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/datasets.py}`, `backend/tests/test_company_projects.py`, `frontend/src/{App.tsx,styles.css,features/projects/{projectDatasetApi.ts,projectDatasetApi.test.ts},features/review/{DataHubReview.tsx,DataHubReview.test.tsx}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni backend proje izolasyon testi başlangıçta import sonrası `project_id` aktarılmadığı için boş listeyle kırmızıydı; bağlam aktarıldıktan sonra geçti. Tam backend regresyonu `98 passed, 13 skipped`. Frontend API/UI testleri `5 passed`; tam frontend regresyonu `12` test dosyasında `29 passed`; TypeScript/Vite production build başarılı.
- **Kalan iş:** Review, connections, insights ve reports için kalıcı project-scoped veri modelleri/API'leri ve ilgili boş durumlar. Review kararını kalıcı olarak göndermek ayrıca T10.18'in açık alt maddesidir.

### 2026-08-12 — T10.19 Proje kapsamlı inceleme kuyruğu

- **Durum:** Devam ediyor; inceleme filtresi tamamlandı.
- **Yapılan:** `review_items.project_id` için migration eklendi. Review oluşturma isteği seçili proje kimliğini kabul eder ve proje/workspace sahipliğini doğrular. `GET /api/workspaces/{workspace_id}/projects/{project_id}/reviews` yalnızca o projedeki `PENDING` review kayıtlarını döndürür; frontend seçili proje varken bu endpoint'i kullanır.
- **Etkilenen dosyalar:** `backend/{migrations/006_review_project_scope.sql,app/{main.py,services/reviews.py},tests/test_company_projects.py}`, `frontend/src/{App.tsx,features/review/{reviewApi.ts,reviewApi.test.ts,DataHubReview.tsx}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni API izolasyon testi başlangıçta endpoint olmadığı için 404 ile kırmızıydı. Uygulama sonrası hedef backend testleri `10 passed, 3 skipped`; frontend hedef testleri `6 passed`; production build başarılı.
- **Kalan iş:** Connection, insight ve report çıktılarının kalıcı project-scoped sorgulara taşınması. Review kararlarının authenticated actor ile kalıcı gönderimi T10.18'de hâlâ açıktır.

### 2026-08-12 — T10.19 Bağlantı ve içgörü kapsam kontrolü

- **Durum:** Devam ediyor; fail-closed erişim koruması tamamlandı.
- **Yapılan:** Bağlantı testi isteği ile dataset içgörü endpoint'i opsiyonel `project_id` kabul ediyor. Datasetlerden biri seçili proje dışında kalırsa `404 Dataset not found in selected project` döner; farklı projeler arası teknik eşleştirme veya içgörü görüntüleme engellenir. Yeni review-project migration'ı migration sıralama testine dahil edildi.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/{test_company_projects.py,test_db.py}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni connection ve insight izolasyon testleri önce sırasıyla 200 döndüğü için kırmızıydı; kapsam denetiminden sonra geçti. Tam backend regresyonu `101 passed, 13 skipped`; frontend regresyonu `30 passed`; production build başarılı.
- **Kalan iş:** Kalıcı rapor kaynaklarının project-scoped sorguya taşınması. Bağlantı/içgörü ekranlarındaki mevcut örnek içeriklerin gerçek kalıcı analiz/evidence kayıtlarına bağlanması da ileri analiz katmanının kapsamındadır.

### 2026-08-12 — T10.19 Raporlar kapsamlı boş durum

- **Durum:** Devam ediyor; bağlamsız demo raporları kaldırıldı.
- **Yapılan:** Raporlar ekranı artık başka proje/şirketten gelebilecek statik örnek raporları göstermez. Seçili projede henüz rapor yoksa açıklayıcı boş durum, proje seçilmemişse yönlendirici durum gösterilir.
- **Etkilenen dosyalar:** `frontend/src/features/reports/{Reports.tsx,Reports.test.tsx}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Boş-proje ve proje-seçilmedi render testleri `2 passed`; TypeScript/Vite production build başarılı.
- **Kalan iş:** Export ve Evidence Package üretimi kalıcı `exports`/rapor modeliyle ilişkilendirildiğinde bu ekran proje-kapsamlı gerçek kayıtları listelemelidir.

### 2026-08-12 — T10.19 Kalıcı export metadata temeli

- **Durum:** Devam ediyor.
- **Yapılan:** `007_exports.sql` ile proje ve workspace'e bağlı export metadata tablosu eklendi. `ExportRepository`, kayıtları yalnızca ilgili workspace/proje için listeleyen in-memory sözleşmeyi sağlıyor.
- **Doğrulama:** Test önce export repository modülü olmadığı için kırmızıydı; uygulama sonrası export repository ve migration testleri `7 passed`.
- **Kalan iş:** PostgreSQL adapter, project-scoped liste endpoint'i, frontend API bağlama ve gerçek export worker'ının artifact/storage referansını bu kayda yazması.

### 2026-08-12 — T10.19 Proje-kapsamlı export listeleme API'si

- **Durum:** Devam ediyor.
- **Yapılan:** PostgreSQL export repository okuma adapter'ı ve `GET /api/workspaces/{workspace_id}/projects/{project_id}/exports` endpoint'i eklendi. Endpoint proje sahipliğini doğrular ve yalnızca seçili projenin export metadata kayıtlarını döndürür.
- **Doğrulama:** Yeni API izolasyon testi `2 passed`.
- **Kalan iş:** Frontend API bağlama ve gerçek export/PDF worker'ının kayıt oluşturması.

### 2026-08-12 — T10.19 Kanıt PDF artifact akışı

- **Durum:** Devam ediyor.
- **Yapılan:** Kanıt PDF export endpoint'i evidence alanlarını doğrulayıp PDF'i object storage'a yazıyor ve seçili proje altında `COMPLETED` export kaydı oluşturuyor. Proje-kapsamlı indirme endpoint'i artifact'i döndürüyor; indirme adı HTTP header güvenliği için export kimliğinden üretiliyor.
- **Doğrulama:** Endpoint önce 404 ile kırmızıydı; PDF indirmesinde Türkçe dosya adı header encoding hatası yakalandı ve düzeltildi. Hedef test paketi `2 passed`.
- **Kalan iş:** Clean CSV/XLSX exportunun aynı artifact akışına bağlanması; PostgreSQL runtime'da export oluşturma/güncelleme yazma adapter'ı ve Raporlar ekranında indirme eylemi.

### 2026-08-12 — T10.19 Export listeleme ve indirme UI'si

- **Durum:** Devam ediyor.
- **Yapılan:** Raporlar frontend API istemcisi project-scoped export listesini okuyacak şekilde eklendi. Seçili proje rapor bağlamına aktarıldı; `COMPLETED` durumundaki kayıtlar için workspace/proje kapsamlı indirme bağlantısı gösteriliyor. Export liste API'si artifact `storage_ref` alanını döndürüyor.
- **Doğrulama:** Rapor API/UI hedef testleri `3 passed`; TypeScript/Vite production build başarılı.
- **Sınır:** Ekran gerçek PostgreSQL export kayıtları geldiğinde listeleme yapar; henüz clean CSV/XLSX üreten worker yoktur.

### 2026-08-12 — T10.19 Kalıcı clean version hazırlık denetimi

- **Durum:** Analiz tamamlandı; uygulama bekliyor.
- **Mevcut altyapı:** Dataset repository, immutable raw version'dan `parent_version_id`, `operation_id`, `idempotency_key` ve object storage referansıyla clean version oluşturma sözleşmesini içeriyor.
- **Eksik bağ:** Worker temizlenmiş satırları object storage'a yazıp raw version'ı parent gösteren clean version oluşturmuyor. Bu tamamlanmadan CSV/XLSX export endpoint'i eklenmedi; aksi halde ham veya doğrulanmamış verinin clean çıktı diye dışa aktarılması riski oluşurdu.
- **Sonraki iş:** Worker clean çıktısını sakla → clean dataset version oluştur → lineage/review kararlarını bağla → yalnızca bu version üzerinden CSV/XLSX artifact üret.

### 2026-08-12 — T10.19 Raporlar API bağlama

- **Durum:** Devam ediyor.
- **Yapılan:** Raporlar ekranı project-scoped export endpoint'i için frontend istemcisi kullanıyor. App'te seçilen proje rapor bağlamına aktarılıyor; kayıtlar geldiğinde yalnızca o projenin PDF/CSV/XLSX export metadata'sı listelenir, kayıt yoksa güvenli boş durum korunur.
- **Doğrulama:** Rapor API/UI hedef testleri `3 passed`; TypeScript/Vite production build başarılı.
- **Kalan iş:** Gerçek clean-data/PDF export işlemlerinin `exports` tablosuna kayıt üretmesi ve artifact indirme bağlantısının eklenmesi.

### 2026-08-16 — T10.19 Kalıcı clean dataset version worker'ı

- **Durum:** Tamamlandı; clean CSV/XLSX export sonraki dar adımdır.
- **Yapılan:** Import worker'ı raw dataset version'ı repository üzerinden çözümler, raw artifact'i object storage'dan okur ve deterministic duplicate-cleaning işlemini uygular. Clean çıktı ayrı storage referansına yazılır; dataset repository `parent_version_id`, `operation_id=cleaning.v1` ve `{job_id}:cleaning.v1` idempotency anahtarıyla immutable clean version oluşturur. Aynı job yeniden çalıştığında worker mevcut clean version'ı storage yazımından önce bulur ve ikinci artifact/version üretmez.
- **Etkilenen dosyalar:** `backend/app/{worker/{import_processing.py,__main__.py},models/datasets.py}`, `backend/tests/test_import_processing.py`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni başarılı clean-artifact/lineage ve retry-idempotency testleri ilk olarak sırasıyla eksik worker bağımlılığı ve ikinci kez artifact yazımı nedeniyle kırmızıydı. Son durumda import-processing, lineage ve worker durability hedef paketi `15 passed, 7 skipped`; tam backend regresyonu `107 passed, 13 skipped`.
- **Sonraki iş:** Yalnızca clean version'dan CSV/XLSX artifact üretmek, export metadata kaydını kalıcı repository'ye yazmak ve project-scoped Reports indirme akışına bağlamak.

### 2026-08-16 — T10.19 Clean CSV/XLSX export artifact akışı

- **Durum:** Tamamlandı; Reports üretim eylemi için clean-version seçimi sonraki UI dilimidir.
- **Yapılan:** Clean version’dan CSV ve XLSX üreten fail-closed servis eklendi; raw veya doğrulanmamış version export edilmez. Export artifact object storage'a `exports/{workspace_id}/{project_id}/...` altında yazılır, `COMPLETED` export metadata'sı hem in-memory hem PostgreSQL repository sözleşmesinde kaydedilir. Project-scoped create endpoint'i version’ın ilgili workspace/projeye ait olduğunu doğrular; download endpoint’i artık CSV, XLSX ve PDF için uygun MIME türü ve uzantı döndürür.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/{datasets.py,exports.py},services/{exports.py,export_artifacts.py}}`, `backend/tests/{test_exports.py,test_export_artifacts.py}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** XLSX renderer testi başlangıçta export fonksiyonu olmadığı için, clean CSV artifact testi service tanımı olmadığı için, project-scoped API testi de endpoint olmadığı için kırmızıydı. Son durumda export/lineage/import hedef paketi `15 passed, 3 skipped`; tam backend regresyonu `111 passed, 13 skipped`.
- **Sonraki iş:** Reports ekranına clean-version seçimi ve export başlatma eylemi eklemek için Data Hub’dan seçili clean version kimliğini ekranlar arasında taşımak; ardından frontend API sözleşmesi ve UI durumlarını bağlamak.

### 2026-08-16 — T10.19 Raporlar clean export eylemi

- **Durum:** Tamamlandı.
- **Yapılan:** Proje-kapsamlı clean-version liste endpoint'i eklendi; yalnız `cleaning.v1` ile oluşmuş, parent sürümü olan version’lar döner. Frontend rapor istemcisi bu sürümleri okur ve seçili clean version için CSV/XLSX export isteği oluşturur. Raporlar ekranındaki yan panel clean version seçimi, CSV/Excel eylemleri, hazırlama durumu ve hata mesajı sunar; tamamlanınca export listesi yenilenir. App seçili proje/workspace bağlamını Raporlar ekranına aktarır.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/datasets.py}`, `backend/tests/test_export_artifacts.py`, `frontend/src/{App.tsx,styles.css,features/reports/{Reports.tsx,Reports.test.tsx,reportApi.ts,reportApi.test.ts}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Clean-version liste endpoint testi önce endpoint olmadığı için; frontend API testleri listeleme/oluşturma fonksiyonları olmadığı için; Reports render testi ise export kontrolleri görünmediği için kırmızıydı. Son durumda frontend `13` test dosyasında `34 passed`, TypeScript/Vite production build başarılı; backend `112 passed, 13 skipped`.
- **Sonraki iş:** Kalıcı Review Queue karar endpoint'ini authenticated actor ile bağlamak ve başarılı karar sonrası listeyi yenilemek (T10.18'in açık maddesi).

### 2026-08-16 — T10.18 Authenticated Review Queue kararları

- **Durum:** Tamamlandı; yerel Bearer adapter üretimde seçilecek sağlayıcının doğrulanmış token adapter'ı ile değiştirilebilir.
- **Yapılan:** Review decision request gövdesinden `actor_id` kaldırıldı. Backend actor kimliğini Bearer token’dan türetir; karar verilmek istenen review item’ın workspace üyeliğini bellek modunda `WorkspaceAccessPolicy`, PostgreSQL modunda `workspace_members` üzerinden denetler. Kalıcı servis bulunduğunda karar oraya yönlenir; duplicate/karara bağlanmış öğe 409 döner. Frontend token’ı yalnız Authorization başlığına gönderir, token yoksa karar vermez; onay, red veya yapılandırılmış düzenleme kararından sonra pending listeyi yeniden yükler.
- **Yapılandırma:** `TRUVEN_AUTH_TOKEN_SUBJECTS_JSON` token→mevcut kullanıcı UUID eşlemesini backend’e verir. Yerel frontend için `frontend/.env.example` içindeki `VITE_TRUVEN_BEARER_TOKEN` aynı token’ı kullanır. Browser’a gömülen token yalnız geliştirme içindir; üretimde kısa ömürlü sağlayıcı token’ı kullanılmalıdır.
- **Etkilenen dosyalar:** `backend/app/{config.py,main.py,services/reviews.py}`, `backend/tests/{test_authorization.py,test_review_resume.py}`, `.env.example`, `frontend/{.env.example,src/features/review/{DataHubReview.tsx,reviewApi.ts,reviewApi.test.ts}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Actor’sız karar isteği önce 422 ile kırmızıydı; yeni token tabanlı testte 200 ve doğrulanmış actor döndü. PostgreSQL üyeliği testinde başlangıçta bellek policy’si 403 döndürdü; runtime membership sorgusundan sonra geçti. Hedef auth/review paketi `11 passed, 2 skipped`; tam frontend regresyonu `35 passed`, production build başarılı; tam backend regresyonu `115 passed, 13 skipped`.
- **Sonraki iş:** T10.19 kapsamında Connections ve Insights ekranlarındaki prototip içeriklerin kalıcı, project-scoped analiz/evidence kayıtlarına bağlanması.

### 2026-08-16 — T10.19 Kalıcı Connections ve Insights kayıtları

- **Durum:** Tamamlandı.
- **Yapılan:** `009_project_analysis_records.sql` teknik bağlantı kanıtları için `connection_candidates` tablosunu, mevcut evidence/insight kayıtları için de proje ilişkisini ekledi. Bağlantı oluşturma/listeleme API'leri yalnız seçili workspace/projedeki iki dataset üzerinde çalışır ve sonucu kalıcı repository sözleşmesine yazar. İçgörü oluşturma, yalnız `VERIFIED` sonuçlarda evidence paketini önce saklar ve sonra insight kaydını yayınlar; yetersiz veri 422 ile fail-closed kalır. Connections ve Insights arayüzleri prototip içerik yerine proje veri setlerini, kalıcı kayıtları, oluşturma eylemlerini ve boş/hata durumlarını kullanır; Show Your Work alanları kullanıcıya dönük Türkçe etiketlenir.
- **Etkilenen dosyalar:** `backend/{migrations/009_project_analysis_records.sql,app/{main.py,models/analysis.py},tests/{test_company_projects.py,test_db.py,test_lineage.py}}`, `frontend/src/{App.tsx,features/insights/{InsightWorkspace.tsx,InsightWorkspace.test.tsx,insightApi.ts}}`, `PLAN.md`, `PROGRESS.md`.
- **Doğrulama:** Yeni connection ve verified-insight API testleri başlangıçta endpoint olmadığı için 404 ile kırmızıydı; uygulamadan sonra geçti. Tam backend regresyonu migration numarası çakışmasını ortaya çıkardı; migration `009`a taşındı ve sıra testi güncellendi. Nihai backend regresyonu `118 passed, 13 skipped`; frontend regresyonu `13` dosyada `35 passed`, TypeScript/Vite production build başarılı.

### 2026-10-16 — Dosya başına asenkron import işleri

- **Durum:** Tamamlandı.
- **Yapılan:** Proje-kapsamlı import başlatma ve sorgulama endpoint'leri eklendi. Her dosya bağımsız workflow işi olarak `QUEUED → RUNNING → COMPLETED/FAILED` zincirinde ilerler; frontend dosya kuyruğu her kaynağın gerçek backend aşamasını ayrı gösterir ve global iş göstergesini yeniler. Eski senkron import endpoint'i mevcut entegrasyonlar için korunur.
- **Doğrulama:** Gerçek API akışında `QUEUED → COMPLETED` gözlendi. Tam backend paketi `338 passed, 15 skipped`; tam frontend paketi `132 passed`; production build başarılı.

### 2026-10-16 — Proje işi güvenli iptal akışı

- **Durum:** Tamamlandı; başarısız işi yeniden deneme ayrı mikro adımdır.
- **Yapılan:** Proje-kapsamlı `POST /api/workspaces/{workspace_id}/projects/{project_id}/jobs/{job_id}/cancel` endpoint'i eklendi. İptal isteği bellek ve PostgreSQL workflow repository'lerinde saklanır; çalışan iş bir sonraki güvenli state geçişinde merkezi olarak `CANCELLED` olur. Başka projedeki işler görünmez, tamamlanmış işler iptal edilemez. Global iş çekmecesi gerçek API çağrısı sırasında yükleniyor, başarı ve hata durumlarını gösterir.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/workflow.py}`, `backend/tests/{test_company_projects.py,test_workflow_durability.py}`, `frontend/src/{App.tsx,features/jobs/{JobIndicator.tsx,JobIndicator.css,jobApi.ts,jobPresentation.ts}}` ve ilgili testler.
- **Doğrulama:** Tam backend regresyonu `340 passed, 15 skipped`; tam frontend regresyonu `136 passed`; TypeScript/Vite production build başarılı. Fast Refresh günlüğünde yeni uyumsuz export uyarısı kalmadı.
- **Sonraki iş:** Global iş çekmecesindeki “Başarısız adımı yeniden dene” komutunu iş türü ve özgün girdilerle ilişkili, idempotent bir retry sözleşmesine bağlamak.

### 2026-10-16 — Kalıcı import işi yeniden deneme

- **Durum:** Tamamlandı; yalnız özgün girdisi kalıcı ve tekrar çalıştırılması idempotent olan import worker işleri desteklenir.
- **Yapılan:** Proje-kapsamlı `POST /api/workspaces/{workspace_id}/projects/{project_id}/jobs/{job_id}/retry` endpoint'i eklendi. Başarısız durable import işi aynı job kimliği ve raw dataset version referansıyla Redis kuyruğuna döner. Retry sayısı kalıcı repository'de en fazla iki manuel denemeyle sınırlandırılır. Kuyruğa yazma başarısız olursa iş tekrar `FAILED` olur; sahte `QUEUED` durumu bırakılmaz.
- **Frontend:** İş listesi `retryable` yeteneğini taşır. Global iş çekmecesi yalnız desteklenen işlerde yeniden deneme butonunu etkinleştirir ve gönderiliyor, başarı ve hata durumlarını gösterir. Kalıcı girdisi olmayan AI/rapor işleri için komut pasif kalır.
- **Etkilenen dosyalar:** `backend/app/{main.py,core/workflows.py,services/job_control.py}`, `backend/tests/{test_job_control.py,test_company_projects.py}`, `frontend/src/{App.tsx,features/jobs/{JobIndicator.tsx,JobIndicator.css,jobApi.ts,jobPresentation.ts}}` ve ilgili testler.
- **Doğrulama:** Servis ve route düzeyinde aynı job kimliği, retry bütçesi, güvenli olmayan iş reddi ve queue failure geri dönüşü test edildi. Tam backend regresyonu `346 passed, 15 skipped`; tam frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı. Fast Refresh günlüğünde uyumsuz export uyarısı yok.
- **Sonraki iş:** AI açıklaması, Kanıta Sor ve rapor üretimi gibi diğer arka plan işleri için özgün istek gövdesini object storage veya PostgreSQL'de saklayan sürümlü bir `job input envelope` oluşturmak; ardından aynı retry sözleşmesini bu iş türlerine ayrı ayrı açmak.

### 2026-10-16 — Sürümlü iş girdisi ve AI açıklaması yeniden deneme

- **Durum:** Tamamlandı; bu dilim yalnız AI açıklaması işlerini kapsar.
- **Yapılan:** Object storage üzerinde `v1` iş girdisi zarfı eklendi. Zarf iş kimliği, iş türü, workspace ve proje kapsamını doğrular; beklenmeyen alanları, farklı sürümü, türü veya kapsamı fail-closed reddeder. AI açıklaması işi yalnız `insight_id` referansını saklar; ham kanıt veya model prompt'u kalıcı girdiye yazılmaz.
- **Retry davranışı:** Başarısız AI açıklaması aynı job kimliğiyle ve ortak iki-deneme bütçesiyle yeniden başlatılır. Global iş API'si `retryable` yeteneğini yalnız geçerli zarf bulunduğunda açar. Girdi saklanamazsa başlangıç endpoint'i `503` döner, iş `FAILED` kalır ve arka plan görevi başlatılmaz.
- **Etkilenen dosyalar:** `backend/app/{main.py,services/{job_control.py,job_inputs.py}}`, `backend/tests/{test_ai_explanations_api.py,test_job_control.py,test_job_inputs.py}`, `PROGRESS.md`.
- **Doğrulama:** Zarf round-trip ve bozuk/scope-dışı veri testleri; `FAILED → QUEUED → COMPLETED` endpoint retry akışı; storage failure fail-closed davranışı geçti. Hedef paket `50 passed, 1 skipped`; tam backend regresyonu `355 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı. Geliştirme sunucusunda HMR hatası görülmedi.
- **Sonraki iş:** `Kanıta Sor` arka plan işinin soru ve seçili insight referansını boyut sınırları korunarak aynı sürümlü zarf sözleşmesine bağlamak; retry desteğini bu iş türüne ayrı bir mikro adım olarak açmak.

### 2026-10-16 — Kanıta Sor kalıcı girdisi ve yeniden deneme

- **Durum:** Tamamlandı; rapor işleri bu dilime dahil edilmedi.
- **Yapılan:** Kanıta Sor arka plan işi, sürümlü job input zarfına bağlandı. Zarf yalnız normalize edilmiş `question` ve tek `insight_id` alanını taşır. Soru kuyruk öncesinde proje/içgörü kapsamı, 1000 karakter sınırı, boş değer ve mevcut PII kuralıyla doğrulanır.
- **Retry davranışı:** Yalnız `FAILED` durumundaki, `ask-ai` türü ve scope'u doğrulanan iş aynı job kimliğiyle yeniden başlatılır. Değiştirilmiş, fazladan alan içeren, PII taşıyan veya sınır dışı soru zarfı retry edilemez. Ortak iki-deneme bütçesi korunur; global iş çekmecesi mevcut `retryable` alanıyla otomatik etkinleşir.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_ask_ai_api.py`, `PROGRESS.md`.
- **Doğrulama:** Geçerli `FAILED → QUEUED → COMPLETED` retry akışı, aynı job kimliği, whitespace-only soru reddi ve değiştirilmiş zarf reddi doğrulandı. Hedef paket `58 passed, 1 skipped`; tam backend regresyonu `358 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Rapor ailesini tek seferde değiştirmeden, önce yönetici raporu taslağı arka plan işinin özgün `insight_id` girdisini aynı sürümlü zarf ve güvenli retry sözleşmesine bağlamak.

### 2026-10-16 — Yönetici raporu taslağı kalıcı girdisi ve yeniden deneme

- **Durum:** Tamamlandı; PDF üretimi ve diğer export işleri bu dilime dahil edilmedi.
- **Yapılan:** Birleşik yönetici raporu taslağı işi, sıralı `insight_ids` listesini sürümlü job input zarfında saklar. Girdi 1–5 içgörü sınırı, benzersizlik, string kimlikler, workspace/proje/job türü ve workflow üzerinde kayıtlı içgörü referanslarıyla birebir sıra eşleşmesi üzerinden doğrulanır.
- **Retry davranışı:** Yalnız `FAILED` durumundaki `manager-report-draft` işi aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden başlatılır. Değiştirilmiş veya başka işe ait içgörü listesi `409` ile fail-closed reddedilir. Girdi saklanamazsa iş `FAILED` olur ve background runner başlatılmaz.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_manager_reports.py`, `PROGRESS.md`.
- **Doğrulama:** Geçerli `FAILED → QUEUED → COMPLETED` akışı, aynı job kimliği, sonuçtaki insight sayısı ve değiştirilmiş referans reddi doğrulandı. Hedef paket `67 passed, 1 skipped`; tam backend regresyonu `360 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Arayüzün kullandığı birleşik yönetici raporu PDF arka plan işinin `insight_ids + name` girdisini sürümlü zarf ve güvenli retry sözleşmesine bağlamak. Tek-içgörü PDF yolu ayrı mikro adım olarak kalacak.

### 2026-10-16 — Birleşik yönetici raporu PDF güvenli yeniden deneme

- **Durum:** Tamamlandı; tek-içgörü PDF endpoint'i ve diğer export türleri bu dilime dahil edilmedi.
- **Yapılan:** Birleşik PDF işi `insight_ids + name` girdisini sürümlü, workspace/proje/job kapsamlı zarfta saklar. Seçili içgörüler kuyruk oluşturulmadan önce proje kanıtına karşı doğrulanır; boş rapor adı reddedilir. Beklenmeyen artifact/result storage hatası işi `RUNNING` durumunda bırakmak yerine `FAILED` yapar.
- **Idempotency:** Async birleşik PDF artifact'i kullanıcı adından bağımsız, job-kimlikli deterministic storage ref kullanır. Export repository aynı storage ref için mevcut metadata kaydını bulabilir; sonuç kaydı yazıldıktan önce kesinti olursa retry yeni export satırı veya ikinci artifact üretmeden mevcut kaydı kullanır.
- **Retry davranışı:** Yalnız `FAILED` durumundaki `combined-manager-report-pdf` zarfı, 1–5 benzersiz ve workflow referanslarıyla sıralı eşleşen içgörü listesiyle aynı job kimliğinde yeniden çalışır. Ortak iki-deneme bütçesi korunur.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/exports.py,services/export_artifacts.py}`, `backend/tests/{test_manager_reports.py,test_export_artifacts.py}`, `PROGRESS.md`.
- **Doğrulama:** Kısmi sonuç-storage hatası sonrası aynı export kimliğinin kullanıldığı ve metadata sayısının bir kaldığı; geçersiz içgörünün kuyruk öncesi reddedildiği doğrulandı. Hedef paketler `80 passed, 1 skipped` ve idempotency sonrası `33 passed`; tam backend regresyonu `363 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Tek-içgörü yönetici raporu PDF arka plan işinin `insight_id + name` girdisini ayrı job türüyle aynı sürümlü zarf, deterministic artifact ve güvenli retry sözleşmesine bağlamak.

### 2026-10-16 — Tek-içgörü yönetici raporu PDF güvenli yeniden deneme

- **Durum:** Tamamlandı; kanıt PDF ve diğer export işleri bu dilime dahil edilmedi.
- **Yapılan:** Tek-içgörü PDF işi `insight_id + name` girdisini ayrı `manager-report-pdf` zarfında saklar. İçgörü kuyruk oluşturulmadan önce seçili proje ve karar-uygun kanıt durumuna karşı doğrulanır; bu doğrulama opsiyonel rapor modelini çağırmaz. Boş rapor adı reddedilir.
- **Scope ve idempotency:** Tek-içgörü sonuç endpoint'i URL'deki `insight_id` ile workflow referansını birebir karşılaştırır. Artifact job-kimlikli deterministic storage ref kullanır; sonuç kaydı yazımında kısmi hata oluşursa retry mevcut export metadata ve artifact'i yeniden kullanır.
- **Retry davranışı:** Yalnız `FAILED` durumundaki, workflow üzerinde tam bir `insight_id` eşleşmesi ve geçerli adı bulunan `manager-report-pdf` işi aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Beklenmeyen storage hataları işi `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_manager_reports.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası tek export kaydı ve aynı export kimliği; yanlış insight URL'sine `404`; eksik insight'ın kuyruk öncesi reddi doğrulandı. Hedef paket `49 passed`; tam backend regresyonu `365 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Raporlar ekranındaki kanıt PDF arka plan işinin sınırlı `name + evidence` girdisini sürümlü zarfa almak, deterministic artifact kullanmak ve güvenli retry desteğini ayrı mikro adım olarak açmak.

### 2026-10-16 — Kanıt PDF sınırlı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; proje ZIP paketi ve veri export işleri bu dilime dahil edilmedi.
- **Girdi güvenliği:** Kanıt PDF isteği yalnız `source`, `scope`, `confidence`, `limitations` alanlarını kabul eder. Tüm alanlar boş olmayan string ve alan bazlı üst sınıra sahiptir; fazladan `raw_rows` benzeri içerik ve limit üstü metin kuyruk oluşturulmadan `422` ile reddedilir. Aynı doğrulama senkron ve asenkron endpoint'lerde kullanılır.
- **Retry ve idempotency:** Normalize edilmiş `name + evidence` girdisi sürümlü `evidence-pdf` zarfında saklanır. Async artifact job-kimlikli deterministic storage ref kullanır. Result storage yazımındaki kısmi hata sonrası aynı job ve export metadata kimliğiyle yeniden tamamlanır; ikinci artifact veya metadata kaydı oluşmaz.
- **Hata davranışı:** Beklenmeyen renderer/object-storage hataları işi `RUNNING` durumunda bırakmaz; `FAILED` ve tekrar denenebilir duruma taşır. Ortak iki-deneme bütçesi korunur.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Fazladan alan ve 4000 karakter üstü kapsam reddi; kısmi result-storage hatası sonrası aynı export kimliği ve tek metadata kaydı doğrulandı. Hedef paket `74 passed, 1 skipped`; tam backend regresyonu `367 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Raporlar ekranındaki proje ZIP paketi arka plan işinin `name` girdisini sürümlü zarfa almak; job-kimlikli ZIP artifact ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Proje ZIP paketi kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; temiz veri ve kaynak çıktı export işleri bu dilime dahil edilmedi.
- **Girdi güvenliği:** Proje paketi adı trim edilerek boş değer reddedilir ve sürümlü, workspace/proje/job kapsamlı `project-export-package` zarfında saklanır. Fazladan alan, değiştirilmiş ad, yanlış job türü veya kapsam uyuşmazlığı retry yetkisini fail-closed kapatır. Girdi saklanamazsa job `FAILED` olur ve background runner başlatılmaz.
- **Retry ve idempotency:** Yalnız `FAILED` durumundaki ZIP işi ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. ZIP artifact'i `workspace + project + job` tabanlı deterministic storage ref kullanır; sonuç JSON'u yazılırken kesinti olursa retry mevcut export metadata ve artifact'ini yeniden kullanır, ikinci ZIP kaydı üretmez.
- **Hata davranışı:** Beklenmeyen object storage veya result storage hataları işi `RUNNING` durumunda bırakmak yerine `FAILED` ve yeniden denenebilir duruma taşır. Paket sonuç endpoint'i proje kapsamını geçirerek global iş çekmecesinde `retryable` durumunu doğru gösterir.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_project_export_package.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası aynı export kimliği ve tek ZIP metadata kaydı; değiştirilmiş input zarfının `409` ile reddi doğrulandı. Hedef paket `6 passed`; ortak retry/export paketi `49 passed`; tam backend regresyonu `369 passed, 15 skipped`; frontend regresyonu `138 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Temiz veri sürümü CSV/XLSX arka plan işinin `dataset_version_id + export_type + name` girdisini sürümlü zarfa almak; job-kimlikli artifact ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Temiz veri sürümü export güvenli yeniden deneme

- **Durum:** Tamamlandı; kaynak bazlı ve kaynak grubu export işleri bu dilime dahil edilmedi.
- **Girdi ve scope:** CSV/XLSX işi `dataset_version_id + export_type + name` girdisini sürümlü `clean-version-export` zarfında saklar. Sürüm kuyruk oluşturulmadan önce seçili projede bulunmalı, bir parent sürüme sahip olmalı ve `cleaning.v1` çıktısı olmalıdır. Ad trim edilir; boş ad ve CSV/XLSX dışındaki format reddedilir. Workflow dataset referansı ile zarf sürümü birebir eşleşmezse retry kapatılır.
- **Sonuç erişimi:** Job sonuç endpoint'i URL'deki dataset version ve formatı kalıcı zarfla birebir karşılaştırır; aynı projedeki başka bir sürüm veya format üzerinden sonuç okunamaz.
- **Retry ve idempotency:** Yalnız `FAILED` durumundaki temiz export işi ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Artifact `workspace + project + job + format` tabanlı deterministic storage ref kullanır; sonuç JSON'u yazılırken kesinti olursa retry mevcut export metadata ve artifact'ini kullanır, ikinci kayıt oluşturmaz.
- **Hata davranışı:** Girdi saklanamazsa runner başlatılmaz. Beklenmeyen storage/result hataları işi `RUNNING` durumunda bırakmak yerine `FAILED` ve yeniden denenebilir duruma taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/services/export_artifacts.py`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası aynı export kimliği ve tek metadata kaydı; değiştirilmiş dataset version kapsamının retry sırasında `409`, yanlış sonuç URL'sinin `404` ile reddi doğrulandı. Hedef testler `4 passed`; ortak retry/export paketi `51 passed`; tam backend regresyonu `371 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Tek kaynak temiz çıktı CSV/XLSX arka plan işinin `dataset_id + export_type + name` girdisini sürümlü zarfa almak; sonuç scope'u, deterministic artifact ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Tek kaynak temiz çıktı export güvenli yeniden deneme

- **Durum:** Tamamlandı; kaynak grubu export işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve scope:** Görsel/belge kaynak temiz çıktı işi `dataset_id + export_type + name` girdisini sürümlü `source-clean-output-export` zarfında saklar. Dataset kuyruk oluşturulmadan önce seçili proje kapsamında yüklenir ve yalnız görsel ya da belge kaynakları kabul edilir. Ad trim edilir; boş ad ve CSV/XLSX dışındaki format reddedilir. Zarf dataset kimliği workflow dataset referansıyla birebir eşleşmezse retry kapatılır.
- **Sonuç erişimi:** Tek-kaynak sonuç endpoint'i URL'deki dataset ve formatı kalıcı zarfla karşılaştırır. Aynı projedeki başka dataset veya format üzerinden iş sonucu okunamaz; ortak source-output helper'ının kaynak grubu davranışı korunur.
- **Retry ve idempotency:** Yalnız `FAILED` durumundaki tek-kaynak export işi ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Artifact `workspace + project + job + format` tabanlı deterministic storage ref kullanır; sonuç kaydı kesintisinde mevcut export metadata ve artifact yeniden kullanılır.
- **Hata davranışı:** Girdi saklanamazsa runner başlatılmaz. Beklenmeyen artifact/result storage hataları işi `RUNNING` durumunda bırakmak yerine `FAILED` ve yeniden denenebilir duruma taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası aynı export kimliği ve tek metadata kaydı; değiştirilmiş dataset kapsamının retry sırasında `409`, yanlış dataset ve format sonuç URL'lerinin `404` ile reddi doğrulandı. Hedef testler `2 passed`; source/export/retry paketi `63 passed`; tam backend regresyonu `373 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Kaynak grubu CSV/XLSX arka plan işinin `source_type + export_type + name` girdisini sürümlü zarfa almak; sonuç scope'u, deterministic artifact ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Kaynak grubu export güvenli yeniden deneme

- **Durum:** Tamamlandı; export ailesindeki planlanan kalıcı girdi/retry dönüşümü tamamlandı.
- **Girdi ve scope:** Kaynak grubu işi `source_type + export_type + name` girdisini sürümlü `source-group-output-export` zarfında saklar. Kaynak türü yalnız `IMAGE/TABLE/DOCUMENT`, format yalnız `CSV/XLSX` olabilir; ad trim edilir ve boş ad reddedilir. Zarf tam alan kümesiyle doğrulanır, beklenmeyen alan veya normalize edilmemiş değer retry yetkisini kapatır.
- **Sonuç erişimi:** Grup sonuç endpoint'i URL'deki source type ve formatı kalıcı zarfla birebir karşılaştırır; aynı projedeki başka kaynak grubu veya format üzerinden sonuç okunamaz. Tek-kaynak result davranışı korunur.
- **Retry ve idempotency:** Yalnız `FAILED` durumundaki grup export işi ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Artifact `workspace + project + job + format` tabanlı deterministic storage ref kullanır; sonuç kaydı kesintisinde mevcut export metadata ve artifact yeniden kullanılır.
- **Hata davranışı:** Girdi saklanamazsa runner başlatılmaz. Beklenmeyen artifact/result storage hataları işi `RUNNING` durumunda bırakmak yerine `FAILED` ve yeniden denenebilir duruma taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası aynı export kimliği ve tek metadata kaydı; fazladan zarf alanının retry sırasında `409`, yanlış source type ve format sonuç URL'lerinin `404` ile reddi doğrulandı. Hedef testler `3 passed`; source/export/retry paketi `65 passed`; tam backend regresyonu `375 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Veri anlama arka plan işinin `dataset_id` girdisini sürümlü zarfa almak; dataset/job scope'u, kalıcı sonuç ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Veri anlama işi kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; analiz planı işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve scope:** Veri anlama işi `dataset_id` girdisini sürümlü `data-understanding` zarfında saklar. Zarf workspace, proje, job türü ve workflow üzerindeki tek dataset referansıyla birebir doğrulanır. Sonuç endpoint'i URL'deki dataset kimliğini bu kalıcı kapsamla karşılaştırır; değiştirilmiş zarf veya başka dataset URL'si `404` ile fail-closed reddedilir.
- **Retry davranışı:** Yalnız `FAILED` durumundaki ve `data-understanding-planning/fields` adımında kalan iş, ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Geçerli zarf yoksa global iş API'si `retryable` yeteneğini açmaz ve genel retry endpoint'i `409` döner.
- **Hata davranışı:** Girdi zarfı saklanamazsa runner başlatılmaz. Veri anlama sonucu object storage'a yazılamazsa iş artık `RUNNING` durumunda kalmaz; `WORKFLOW_TIMEOUT` koduyla `FAILED` olur ve güvenli retry akışına girer.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_data_understanding.py`, `PROGRESS.md`.
- **Doğrulama:** Geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; değiştirilmiş dataset kapsamının retry sırasında `409`, özgün ve değiştirilmiş dataset sonuç URL'lerinin `404` ile reddi doğrulandı. İlgili retry paketi `61 passed`; tam backend regresyonu `377 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Analiz planı arka plan işinin `dataset_id` girdisini sürümlü zarfa almak; dataset/job scope'u, kalıcı sonuç ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Analiz planı işi kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; doğal dil filtre önizleme işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve scope:** Analiz planı işi `dataset_id` girdisini sürümlü `analysis-plan` zarfında saklar. Zarf workspace, proje, job türü ve workflow üzerindeki tek dataset referansıyla birebir doğrulanır. Sonuç endpoint'i URL'deki dataset kimliğini kalıcı zarfla karşılaştırır; aynı projedeki başka, geçerli bir dataset üzerinden dahi job sonucu okunamaz.
- **Retry davranışı:** Yalnız `FAILED` durumundaki ve `analysis-plan-planning/profile` adımında kalan iş ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Eksik, değiştirilmiş veya kapsamı workflow referansıyla uyuşmayan zarf global `retryable` yeteneğini kapatır ve genel retry endpoint'inde `409` üretir.
- **Hata davranışı:** Girdi saklanamazsa runner başlatılmaz. Planlama sırasında oluşan doğrulama/HTTP hataları job'u `TOOL_VALIDATION_ERROR`, beklenmeyen sonuç-storage hataları ise `WORKFLOW_TIMEOUT` ile `FAILED` durumuna taşır; iş artık `RUNNING` durumunda takılı kalmaz.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_analysis_planning.py`, `PROGRESS.md`.
- **Doğrulama:** Geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; değiştirilmiş zarfın retry sırasında `409`, hem özgün hem aynı projedeki ikinci dataset sonuç URL'sinin `404` ile reddi doğrulandı. İlgili retry paketi `70 passed`; tam backend regresyonu `379 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Doğal dil filtre önizleme arka plan işinin `dataset_id + request_text` girdisini sürümlü zarfa almak; metin sınırlarını, dataset/job scope'unu, kalıcı sonucu ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Filtre önizleme işi kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; master dataset planı işi ayrı mikro adım olarak bırakıldı.
- **Girdi normalizasyonu:** Doğal dil filtre isteği kuyruk öncesinde trim edilir ve trim sonrası 3–500 karakter sınırıyla doğrulanır. Yalnız boşluk içeren metin artık job oluşturmadan `422` döner. Kalıcı `filter-preview` zarfı yalnız normalize edilmiş `dataset_id + request_text` alanlarını kabul eder; başında/sonunda boşluk taşıyan veya beklenmeyen alan içeren zarf retry edilemez.
- **Scope ve sonuç erişimi:** Zarf workspace, proje, job türü ve workflow üzerindeki tek dataset referansıyla birebir doğrulanır. Sonuç endpoint'i URL'deki dataset kimliğini kalıcı zarfla karşılaştırır; aynı projedeki başka, mevcut bir dataset üzerinden sonuç okunamaz.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki `filter-preview-planning/matching` işi aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Girdi saklanamazsa runner başlatılmaz; doğrulama/HTTP hataları `TOOL_VALIDATION_ERROR`, beklenmeyen result-storage hataları `WORKFLOW_TIMEOUT` ile işi `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_filter_planning.py`, `PROGRESS.md`.
- **Doğrulama:** Normalize edilmiş metnin zarfta saklanması, geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; normalize edilmemiş metin ile değiştirilmiş dataset kapsamının retry sırasında `409`, iki dataset sonuç URL'sinin `404` ile reddi doğrulandı. İlgili retry paketi `78 passed`; tam backend regresyonu `382 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Proje seviyesindeki master dataset planı arka plan işini boş payload'lı, workspace/proje/job kapsamlı sürümlü zarfa almak; kalıcı sonuç ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Master dataset planı kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; dataset temizleme planı işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve scope:** Kullanıcı girdisi taşımayan master dataset planı işi, boş payload'lı sürümlü `master-dataset-plan` zarfında workspace/proje/job kapsamına bağlandı. Workflow dataset referanslarının boş olması ve adımın yalnız planlama işi için tanımlı `master-dataset-planning`, `master-dataset-plan-review` veya tamamlanmış durum olması zorunlu; benzer adlı kullanıcı-onay workflow'ları bu sözleşmeye giremez.
- **Sonuç erişimi:** Sonuç endpoint'i proje-job bağlantısına ek olarak geçerli, tam olarak boş payload'lı zarfı zorunlu kılar. Beklenmeyen tek bir payload alanı dahi sonucu `404` ile kapatır ve retry yetkisini iptal eder.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki planlama/review adımı ortak iki-deneme bütçesiyle aynı job kimliğinde yeniden çalışır. Girdi saklanamazsa runner başlatılmaz; doğrulama/HTTP hataları `TOOL_VALIDATION_ERROR`, beklenmeyen result-storage hataları `WORKFLOW_TIMEOUT` ile işi `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_master_dataset_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Boş payload zarfı, geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; beklenmeyen alan eklenen zarfın retry sırasında `409`, sonuç erişiminde `404` ile reddi doğrulandı. İlgili retry paketi `89 passed`; tam backend regresyonu `384 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Dataset temizleme planı arka plan işinin `dataset_id` girdisini sürümlü zarfa almak; dataset/job scope'unu, kalıcı sonucu ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Dataset temizleme planı kalıcı girdisi ve güvenli yeniden deneme

- **Durum:** Tamamlandı; düşük riskli temizleme uygulama işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve workflow ayrımı:** Temizleme planı işi `dataset_id` girdisini sürümlü `cleaning-plan` zarfında saklar. Yalnız plan üretiminin `cleaning-plan-planning`, `cleaning-plan-fields` ve tamamlanmış adımları kabul edilir; aynı ad ailesindeki kullanıcı-onay workflow'u zarfı bulunmadığı ve adım listesine uymadığı için retry kapsamına giremez.
- **Scope ve sonuç erişimi:** Zarf workspace, proje, job türü ve workflow üzerindeki tek dataset referansıyla birebir doğrulanır. Sonuç endpoint'i URL dataset kimliğini kalıcı zarfla karşılaştırır; aynı projedeki başka, mevcut dataset üzerinden sonuç okunamaz.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki planning/fields adımı aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Girdi saklanamazsa runner başlatılmaz; doğrulama/HTTP hataları `TOOL_VALIDATION_ERROR`, beklenmeyen result-storage hataları `WORKFLOW_TIMEOUT` ile işi `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_cleaning_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; değiştirilmiş dataset zarfının retry sırasında `409`, özgün ve aynı projedeki ikinci dataset sonuç URL'lerinin `404` ile reddi doğrulandı. İlgili retry paketi `96 passed`; tam backend regresyonu `386 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Düşük riskli temizleme uygulama arka plan işinin `dataset_id` girdisini sürümlü zarfa almak; temiz sürüm üretimini job-kimlikli idempotency ile güvenli hale getirip sonuç scope'u ve retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Düşük riskli temizleme uygulaması idempotent yeniden deneme

- **Durum:** Tamamlandı; agentic analiz işleri ayrı mikro adımlara bırakıldı.
- **Girdi ve scope:** Düşük riskli temizleme uygulama işi `dataset_id` girdisini sürümlü `cleaning-apply` zarfında saklar. Zarf workspace, proje, job türü ve workflow üzerindeki tek dataset referansıyla birebir doğrulanır. Sonuç endpoint'i URL dataset kimliğini bu kalıcı kapsamla karşılaştırır; aynı projedeki başka dataset üzerinden sonuç okunamaz.
- **Job-kimlikli idempotency:** Async temiz sürümün idempotency anahtarı `{job_id}:cleaning.v2`, artifact yolu `clean/{workspace}/{dataset}/jobs/{job}/approved-cleaning.csv` oldu. Sonuç JSON'u yazıldıktan önce kesinti oluşursa retry mevcut temiz sürümü bulur, ikinci dataset version veya artifact üretmeden aynı `clean_version_id` ile tamamlanır. Senkron temizleme yolunun mevcut varsayılan davranışı korunur.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki `cleaning-planning/apply/version` adımı aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Kalıcı depolama `RuntimeError` ve beklenmeyen hatalar artık `WORKFLOW_TIMEOUT`/`503` olarak sınıflandırılır; job `RUNNING` durumunda bırakılmaz. Veri/plan doğrulama hataları `TOOL_VALIDATION_ERROR` olarak kalır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_cleaning_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Kısmi result-storage hatası sonrası tek temiz sürüm, job-kimlikli idempotency anahtarı ve artifact yolu; `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; değiştirilmiş dataset zarfının retry sırasında `409`, iki dataset sonuç URL'sinin `404` ile reddi doğrulandı. İlgili temizleme/retry paketi `105 passed, 4 skipped`; tam backend regresyonu `388 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Tek-dataset agentic analiz arka plan işinin `dataset_id + filters + filter_plan + connection_id` girdisini sınırlandırılmış sürümlü zarfa almak; sonuç scope'u ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-16 — Tek-dataset agentic analiz güvenli ve idempotent yeniden deneme

- **Durum:** Tamamlandı; proje-geneli agentic orchestration ayrı mikro adım olarak bırakıldı.
- **Girdi normalizasyonu:** Async agentic analiz `dataset_id + filters + filter_plan + connection_id` girdisini sürümlü `single-agentic-analysis` zarfında saklar. Doğrudan filtreler seçili dataset alanlarıyla sınırlandırılır; değerler 500 karakter, filtre sayısı 50 ile sınırlıdır. Filtre planı yalnız `field/operator/value` ve opsiyonel `label` taşır, mevcut 1–3 adım doğrulamasından geçer. Doğrudan filtre ile filtre planı birlikte, bağlantı ile filtre planı birlikte kullanılamaz.
- **Bağlantı kapsamı:** `connection_id` trim edilir, seçili proje ve dataset için bulunup onaylanmış olması kuyruk öncesinde doğrulanır. Daha önce async agentic yürütmede göz ardı edilen bağlantı artık ilgili dataset yüklenerek güvenli join context ile gerçek query'ye ve evidence audit'ine girer.
- **Retry ve idempotency:** Yalnız `FAILED` durumundaki query/planning/tools/evidence adımı aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Tool result ref'leri zaten job-kimliklidir; bellek ve PostgreSQL tool-run repository'leri aynı `workspace + job + result_ref` kaydını yeniden kullanır. Geç sonuç-storage kesintisinden sonra retry metadata satırlarını çoğaltmaz.
- **Sonuç ve hata davranışı:** Async job girdisi mevcutsa genel analiz sonuç endpoint'i zarfın tamamını yeniden doğrular; değiştirilmiş bağlantı kapsamı sonucu `404`, retry'ı `409` ile kapatır. Skipped-intent kaydı ana hata bloğuna alındı; beklenmeyen hatalar job'u `WORKFLOW_TIMEOUT` ile `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/analysis.py}`, `backend/tests/test_agentic_analysis_execution.py`, `PROGRESS.md`.
- **Doğrulama:** Onaylı join ve filtrelerin zarf/audit'e taşınması; geç kesinti sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği, aynı tool-run sayısı ve `retry_count=1`; değiştirilmiş `connection_id` için `409/404` doğrulandı. İlgili agentic/lineage paketi `57 passed, 5 skipped`; tam backend regresyonu `390 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Proje-geneli agentic analiz orchestration job'unu boş payload'lı, proje-kapsamlı sürümlü zarfa almak; retry sırasında child job ve otomatik insight çoğalmasını engelleyerek kalıcı sonucu güvenli biçimde yeniden kullanmak.

### 2026-10-16 — Proje-geneli agentic analiz checkpoint'li yeniden deneme

- **Durum:** Tamamlandı; önerilen sorular işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve scope:** Proje-geneli agentic orchestration işi boş payload'lı sürümlü `project-agentic-analysis` zarfında workspace/proje/job kapsamına bağlandı. Başlangıçta seçilen dataset kimlikleri parent workflow üzerinde dondurulur; retry sırasında projeye sonradan eklenen kaynaklar çalışmaya dahil edilmez. Zarf yalnız tam olarak boş payload kabul eder; değiştirilmiş içerik retry'ı `409`, sonuç erişimini `404` ile kapatır.
- **Child checkpoint ve idempotency:** Alt dataset analizleri ve otomatik insight yayınları tamamlandığında parent sonuçtan bağımsız bir child manifest checkpoint'i yazılır. Parent sonuç kaydının geçici olarak başarısız olması halinde retry bu checkpoint'i kullanır; child job'ları, tool run'ları ve insight'ları yeniden üretmeden aynı kimliklerle parent sonucu tamamlar.
- **Hata davranışı:** Girdi zarfı saklanamazsa runner başlatılmaz. Doğrulama hataları `TOOL_VALIDATION_ERROR`, beklenmeyen checkpoint/result storage hataları `WORKFLOW_TIMEOUT` ile job'u `FAILED` durumuna taşır; ortak iki-deneme bütçesi ve aynı parent job kimliği korunur.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_agentic_analysis_execution.py`, `PROGRESS.md`.
- **Doğrulama:** Geçici parent result-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı parent job kimliği, aynı child job kimlikleri ve aynı insight kimlikleri; değiştirilmiş boş payload sözleşmesinin retry sırasında `409`, sonuç erişiminde `404` ile reddi doğrulandı. İlgili analiz paketi `70 passed, 5 skipped`; tam backend regresyonu `392 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Önerilen sorular arka plan işinin `analysis_job_id` girdisini sürümlü zarfa almak; kaynak analiz/job kapsamını, kalıcı sonucu ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-17 — Önerilen sorular işi kaynak-kapsamlı güvenli yeniden deneme

- **Durum:** Tamamlandı; doğal dil chart request işi ayrı mikro adım olarak bırakıldı.
- **Girdi ve kaynak kapsamı:** Async önerilen sorular işi `analysis_job_id` girdisini sürümlü `suggested-questions` zarfında saklar. Zarf workspace/proje/job kapsamına, workflow üzerindeki tek analiz referansına ve seçili projede gerçekten bulunan doğrulanmış analysis tool-run kanıtlarına birlikte bağlanır.
- **Sonuç erişimi:** Sonuç endpoint'i URL'deki `analysis_job_id` değerini kalıcı zarf ve workflow referansıyla birebir karşılaştırır. Aynı projedeki başka geçerli bir analiz kimliğiyle dahi sonuç okunamaz; değiştirilmiş veya eksik zarf her iki URL için `404` üretir.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki planning/generating adımı aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Girdi saklanamazsa runner başlatılmaz. Doğrulama hataları `TOOL_VALIDATION_ERROR`, beklenmeyen provider/result-storage hataları `WORKFLOW_TIMEOUT` ile işi `FAILED` durumuna taşır; geçici sonuç yazma kesintisi artık job'u `RUNNING` durumunda bırakmaz.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_suggested_questions.py`, `PROGRESS.md`.
- **Doğrulama:** Kalıcı `analysis_job_id` zarfı; geçici result-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; başka geçerli analiz kimliğiyle değiştirilen zarfın retry sırasında `409`, iki sonuç URL'sinde `404` ile reddi doğrulandı. İlgili retry/regresyon paketi `60 passed, 1 skipped`; tam backend regresyonu `394 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Doğal dil chart request arka plan işinin `analysis_job_id + request_text` girdisini normalize edilmiş sürümlü zarfa almak; kaynak analiz scope'unu, metin sınırlarını, kalıcı sonucu ve güvenli retry davranışını ayrı mikro adım olarak uygulamak.

### 2026-10-17 — Chart request işi normalize ve kaynak-kapsamlı yeniden deneme

- **Durum:** Tamamlandı; ortak retry dispatcher düzenlemesi ayrı mikro adım olarak bırakıldı.
- **Girdi normalizasyonu:** Async chart request işi `analysis_job_id + request_text` girdisini sürümlü `chart-request` zarfında saklar. İstek metni kuyruk öncesinde trim edilir ve trim sonrası 3–500 karakter aralığında doğrulanır; runner yalnız normalize edilmiş değeri kullanır.
- **Kaynak ve sonuç scope'u:** Zarf workspace/proje/job kapsamına, workflow üzerindeki tek analiz referansına ve seçili projedeki doğrulanmış analysis tool-run kanıtlarına bağlanır. Sonuç endpoint'i URL'deki analiz kimliğini zarfla birebir karşılaştırır; aynı projedeki başka geçerli analiz kimliği üzerinden dahi sonuç okunamaz. Normalize edilmemiş veya değiştirilmiş metin de sonuç erişimini kapatır.
- **Retry ve hata davranışı:** Yalnız `FAILED` durumundaki planning/rendering adımı aynı job kimliği ve ortak iki-deneme bütçesiyle yeniden çalışır. Girdi saklanamazsa runner başlatılmaz; doğrulama hataları `TOOL_VALIDATION_ERROR`, beklenmeyen provider/result-storage hataları `WORKFLOW_TIMEOUT` ile job'u `FAILED` durumuna taşır.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_chart_requests.py`, `PROGRESS.md`.
- **Doğrulama:** Trim edilmiş kalıcı metin; geçici result-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job kimliği ve `retry_count=1`; sonuna boşluk eklenmiş metnin ve başka geçerli analysis job kimliğinin retry sırasında `409`, sonuç erişiminde `404` ile reddi doğrulandı. İlgili paket `70 passed, 1 skipped`; tam backend regresyonu `397 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Ortak proje-job retry endpoint'indeki büyüyen doğrulama ve runner yönlendirme zincirini davranışı koruyan, açıkça test edilebilir bir dispatcher yapısına ayırmak.

### 2026-10-17 — Ortak retry planı ve doğrulanmış runner dispatcher'ı

- **Durum:** Tamamlandı; proje-geneli async kapsam denetimi ayrı mikro adım olarak bırakıldı.
- **Retry planı:** Yirmi proje-job türünün kalıcı girdi doğrulayıcıları sabit öncelikli `PROJECT_JOB_RETRY_RESOLVERS` registry'sinde toplandı. İlk geçerli doğrulama sonucu immutable `ProjectJobRetryPlan(kind, payload)` üretir; hem API'deki `retryable` hesabı hem gerçek retry endpoint'i artık aynı çözümleyiciyi kullanır.
- **Runner dispatcher:** Her plan türü açık `PROJECT_JOB_RETRY_RUNNER_NAMES` eşlemesine ve tek `project_job_retry_task` argüman kurucusuna bağlandı. Proje/dataset/tool repository bağlamı gereken agentic işler burada hazırlanır; import işlerinin ayrı Redis retry yolu ve ortak iki-deneme bütçesi korunur.
- **Bakım güvenliği:** Eski yirmi değişkenli uygunluk koşulu ve uzun runner `if/elif` zinciri endpoint'ten kaldırıldı. Registry ile runner anahtarlarının birebir eşleşmesi, çözümlemenin ilk geçerli girdide durması ve her türün doğru background runner ile doğru son job argümanını alması bağımsız testlerle sabitlendi.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_project_job_retry_dispatch.py`, `PROGRESS.md`.
- **Doğrulama:** Dispatcher sözleşmesi `2 passed`; tam backend regresyonu `399 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Tüm `background_tasks.add_task` ve worker enqueue yüzeylerini envanterleyerek kalıcı input, hata kapanışı, proje scope'u ve retry kapsamı dışında kalan işi tespit edip ayrı mikro adımda kapatmak.

### 2026-10-17 — Proje-geneli async kapsam denetimi ve import checkpoint'i

- **Durum:** Tamamlandı; son kullanıcı-akışı doğrulaması ayrı final mikro adımı olarak bırakıldı.
- **Envanter sonucu:** FastAPI üzerindeki 21 background job başlangıcının tamamı kalıcı input doğrulayıcısı ve runner dispatcher kapsamına alındı. Ayrı Redis worker yolu repository tabanlı dataset-version girdisi, idempotent clean-version üretimi ve terminal hata geçişiyle doğrulandı. Denetimde kapsam dışında kalan tek yüzey proje import wrapper işi oldu.
- **Import kalıcı girdisi:** Wrapper job artık `ImportRecord` alanlarını sürümlü `project-import` zarfında saklar. Retry öncesinde workspace, güvenli dosya adı, deterministic raw storage yolu, byte size ve SHA-256 değeri ham object-storage içeriğiyle doğrulanır; eksik, değiştirilmiş veya başka workspace'e yönlendirilmiş girdi retry yetkisini ve sonuç erişimini kapatır.
- **Checkpoint ve idempotency:** Import işleme tamamlandığında kompakt submission sonucu, dış sonuç kaydından ayrı deterministic checkpoint'e yazılır. Sonuç JSON'u yazılırken kesinti oluşursa retry checkpoint'i kullanır; aynı dataset'i ikinci kez oluşturmadan aynı job kimliğiyle tamamlanır.
- **Hata kapanışı:** Import sonucu veya hata detayı object storage'a yazılamasa bile job önce `FAILED` durumuna geçirilir. Beklenmeyen altyapı hataları `WORKFLOW_TIMEOUT`, alan doğrulama hataları kendi `TruvenError` koduyla kapanır; job artık `RUNNING` durumunda kalmaz.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/{test_import_background_retry.py,test_project_job_retry_dispatch.py}`, `PROGRESS.md`.
- **Doğrulama:** Geçici sonuç-storage hatası sonrası `FAILED → QUEUED → COMPLETED`, aynı job ve dataset kimliği, `retry_count=1`; değiştirilmiş raw storage kapsamının retry sırasında `409`, sonuç erişiminde `404` ile reddi doğrulandı. İlgili import/worker paketi `58 passed, 5 skipped`; tam backend regresyonu `401 passed, 15 skipped`; frontend regresyonu `138 passed`; Python compileall ve TypeScript/Vite production build başarılı.
- **Sonraki iş:** Kullanıcının importtan analiz, önerilen soru/chart, temizlik ve export sonuçlarına uzanan temel akışlarını son kez uçtan uca doğrulamak; frontend job durumları ve retry aksiyonlarında erişilemeyen veya yanlış temsil edilen durum kalmadığını kontrol ederek çalışmayı kapatmak.

### 2026-10-17 — Final kullanıcı akışı ve erişilebilir iş kurtarma denetimi

- **Durum:** Tamamlandı; planlanan mikro adımların tamamı kapatıldı.
- **Bağımsız veri yenileme:** Seçili projenin içgörü, karar ve arka plan işi sorguları `Promise.allSettled` ile birbirinden ayrıldı. Periyodik yenilemede tek bir uç nokta hatası artık diğer iki başarılı yüzeyi veya kullanıcının erişebildiği iş kurtarma durumunu silmiyor. Proje geçişinde önceki projenin verileri hemen temizlenerek bağlam sızıntısı önlendi.
- **İş seçimi ve kurtarma UX'i:** Çoklu iş çekmecesindeki proje, kaynak ve bağımsız iş satırları klavye/fare ile seçilebilir hale getirildi. Seçili işin aşaması, geçen süresi, checkpoint'i, hata kodu, iptal ve yeniden deneme komutları aynı bağlamda gösteriliyor; başarısız bir iş başka bir aktif işin arkasında kalsa da yeniden deneme eylemine ulaşılabiliyor. Satırlar `aria-pressed`, görünür odak ve seçili yüzey durumuyla renk dışı erişilebilir geri bildirim sağlıyor.
- **Responsive panel:** İş çekmecesi viewport'a sabitlendi, masaüstünde ekran sınırları içinde kaydırılabilir bir ayrıntı paneli; mobilde en fazla ekranın yüzde 80'ini kullanan alt panel olarak sınırlandı. Gerçek uygulama kabuğunda iki başarısız export işiyle satır seçimi, hata kodu ve retry onayı tarayıcıda doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.css,features/jobs/JobIndicator.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Yeni etkileşim testi dahil frontend `139 passed`; tam backend regresyonu `401 passed, 15 skipped`; Python compileall ve TypeScript/Vite production build başarılı. Yerel tarayıcı kontrolünde ikinci başarısız iş seçildi, seçili satır durumu güncellendi ve backend retry komutu “İş aynı girdilerle yeniden kuyruğa alındı” onayıyla tamamlandı.
- **Kalan planlı adım:** 0.

### 2026-10-17 — Proje yenileme izolasyonu regresyon sözleşmesi

- **Durum:** Tamamlandı; yeni dayanıklılık turunun ilk mikro adımı kapatıldı.
- **App-seviyesi doğrulama:** Kayıtlı şirket/proje bağlamını jsdom içinde gerçek React efektleriyle geri yükleyen bir regresyon testi eklendi. İçgörü endpoint'i bilinçli olarak `503` dönerken proje işleri endpoint'i başarılı sonuç veriyor; başarısız ve yeniden denenebilir işin global göstergede, hata kodunda ve retry eyleminde erişilebilir kaldığı doğrulanıyor.
- **Korunan sözleşme:** Proje içgörüleri, kararları ve arka plan işleri için kullanılan bağımsız `Promise.allSettled` yenilemesinin gelecekte yeniden tek hata alanına dönmesi test tarafından engelleniyor.
- **Etkilenen dosyalar:** `frontend/src/App.test.tsx`, `PROGRESS.md`.
- **Doğrulama:** App paketi `6 passed`; tam frontend regresyonu `140 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** `ProjectOverview` içindeki içgörü, dataset, karar ve kaynak envanteri yüklemelerini birbirinden ayırmak; tek endpoint hatasında başarılı özetleri koruyup yalnız eksik bölümü açıkça belirtmek.

### 2026-10-17 — Proje özetinde kısmi veri dayanıklılığı

- **Durum:** Tamamlandı; proje özetinin bağımsız veri yükleme mikro adımı kapatıldı.
- **Bağımsız sonuçlar:** İçgörü, veri seti, karar ve kaynak envanteri istekleri `Promise.allSettled` ile ayrı ayrı sonuçlandırılıyor. Başarılı bölümler gösterilmeye devam ediyor; yalnız dört isteğin tamamı başarısızsa tam sayfa proje özeti hatası kullanılıyor.
- **Doğru kısmi durum:** Eksik bölümler “Kısmi görünüm” etiketi ve isimlendirilmiş uyarıyla belirtiliyor. Alınamayan içgörü veya kaynak bilgisi artık “henüz yok” şeklinde temsil edilmiyor; ilgili akış adımları `Yüklenemedi`, kaynak alanı ise `Kaynak bilgisi yüklenemedi` durumunu gösteriyor. Güvenilir olmayan sonraki-adım önerisi kısmi veride gizleniyor; kesin olarak bekleyen karar varsa karar eylemi korunuyor.
- **Yeniden deneme ve responsive UX:** Tek `Eksik bilgileri yenile` komutu yalnız başarısız bölümleri yeniden sorgulayan yükleme turunu başlatıyor. Uyarı masaüstünde tek satır düzenini, mobilde tam genişlikte eylemi kullanıyor.
- **Etkilenen dosyalar:** `frontend/src/features/projects/{ProjectOverview.tsx,ProjectOverview.css,ProjectOverview.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** ProjectOverview paketi `5 passed`; tam frontend regresyonu `141 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Proje özeti ve App yenilemelerindeki başarısız bölümler için sessiz periyodik retry ile kullanıcı-tetikli retry davranışını ayırmak; eşzamanlı eski yanıtların yeni proje bağlamını ezmediğini yarış koşulu testiyle doğrulamak.

### 2026-10-17 — Proje işi yenilemelerinde yarış koşulu koruması

- **Durum:** Tamamlandı; eşzamanlı yenileme ve proje geçişi mikro adımı kapatıldı.
- **En yeni yanıt kazanır:** Global proje yenilemesindeki her tur artan bir sıra numarası taşıyor. Sekiz saniyelik periyodik sorgu ile `truven:jobs-updated` olayı üst üste bindiğinde daha eski turun geç dönen sonucu içgörü, karar veya iş durumunu artık ezemiyor.
- **Proje geçişi koruması:** İptal veya yeniden deneme komutu başlatıldığı anda proje kimliği donduruluyor. Komut sonrası iş listesi yalnız hâlâ aynı proje seçiliyse state'e uygulanıyor; kullanıcı arada başka projeye geçtiyse eski projenin cevabı sessizce bırakılıyor.
- **Davranış testleri:** İlk iş sorgusu bekletilip daha yeni event yenilemesi tamamlandıktan sonra çözüldü; yeni job görünümünün korunduğu doğrulandı. Ayrı testte eski projede retry başlatılıp yeni projeye geçildi, eski projenin sonradan dönen iş listesi yeni projenin göstergesini değiştirmedi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `8 passed`; tam frontend regresyonu `143 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** `ProjectOverview` kısmi hata uyarısındaki kullanıcı-tetikli yenilemeyi yalnız başarısız bölümlere yöneltmek; başarılı bölümlerin görünür verisini ve yükleme durumunu yeniden sorgu sırasında korumak.

### 2026-10-17 — Proje özetinde hedefli bölüm yenileme

- **Durum:** Tamamlandı; kısmi hata kurtarma mikro adımı kapatıldı.
- **İlk yükleme ve onarım ayrımı:** İlk proje özeti yüklemesi dört veri bölümünü birlikte başlatmaya devam ediyor. Kısmi hata uyarısındaki `Eksik bilgileri yenile` komutu ise yalnız `failedSections` içindeki endpoint'leri çağırıyor; başarılı veri seti, karar ve kaynak envanteri state'i korunuyor.
- **Kesintisiz görünüm:** Hedefli retry sırasında global skeleton gösterilmiyor ve başarılı tablolar temizlenmiyor. Komut işlem süresince devre dışı kalıp `Eksik bilgiler yenileniyor…` durumunu gösteriyor; başarılı dönen bölüm hata listesinden çıkarılıyor ve proje sağlık/akış bilgisi yeniden hesaplanıyor.
- **Proje kapsamı:** Retry isteği workspace ve proje kapsamıyla eşleniyor. Kullanıcı başka projeye geçerse eski kapsamın bölüm listesi yeni projede kullanılmıyor; yeni proje her zaman tam ilk yükleme yapıyor.
- **Davranış testi:** İlk `/insights` isteği `503`, diğer üç bölüm başarılı döndürüldü. Retry tıklamasından sonra yalnız `/insights` çağrısının yapıldığı, kaynak tablosu ile `24 kayıt` bilgisinin korunduğu ve başarılı yanıtla `Kısmi görünüm` durumunun `İçgörüler hazır` durumuna döndüğü doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/features/projects/{ProjectOverview.tsx,ProjectOverview.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** ProjectOverview paketi `5 passed`; tam frontend regresyonu `143 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Global App yenilemesinde içgörü/karar/iş sorgusu hatalarının şu anda sessiz kalmasını düzeltmek; son başarılı veriyi korurken kullanıcıya güncellik uyarısı ve manuel yeniden deneme sunmak.

### 2026-10-17 — Global proje verisinde güncellik uyarısı

- **Durum:** Tamamlandı; App seviyesindeki sessiz yenileme hatası görünür ve hedefli olarak kurtarılabilir hale getirildi.
- **Son başarılı veri korunuyor:** İçgörü, karar ve iş durumu isteklerinden biri başarısız olduğunda ilgili mevcut state temizlenmiyor. Başarılı bölümler yeni yanıtlarıyla güncellenirken yalnız hata veren bölüm güncelliğini kaybetmiş olarak işaretleniyor.
- **Kompakt üst çubuk uyarısı:** Seçili projede başarısız yenileme varsa üst çubukta bölüm adıyla erişilebilir bir güncellik uyarısı gösteriliyor. Birden fazla hata olduğunda sayı özetleniyor; tam bölüm listesi `title` ve `aria-label` üzerinden korunuyor. Mobilde komut sabit boyutlu ikon düğmesine dönüşüyor.
- **Hedefli manuel retry:** Uyarı komutu yalnız başarısız bölüm endpoint'lerini yeniden çağırıyor ve işlem boyunca `Yenileniyor…` durumuyla devre dışı kalıyor. Başarılı bölümler tekrar sorgulanmıyor; mevcut en-yeni-yanıt-kazanır sıra koruması manuel retry için de geçerli.
- **Davranış testi:** İçgörü isteği `503` dönerken iş listesi ve yeniden deneme arayüzünün görünür kaldığı doğrulandı. Uyarı tıklandığında yalnız `/insights` isteğinin üretildiği ve başarısızlık sürerse uyarının kaybolmadığı testle sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `8 passed`; tam frontend regresyonu `143 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Geçici tek istek hatalarında uyarı parlamasını önlemek için ilk hatayı kısa gecikmeli sessiz retry ile doğrulamak; yalnız tekrarlanan başarısızlıkta kullanıcı uyarısını yükseltmek ve bunu zaman kontrollü testle sabitlemek.

### 2026-10-17 — Geçici yenileme hatalarında sessiz doğrulama

- **Durum:** Tamamlandı; tek seferlik ağ hataları kullanıcı uyarısına dönüşmeden önce bağımsız ve gecikmeli olarak yeniden doğrulanıyor.
- **İki aşamalı hata eşiği:** Her içgörü, karar ve iş durumu bölümü kendi bekleyen hata durumunu taşıyor. İlk başarısızlık mevcut veriyi koruyor ancak uyarı göstermiyor; aynı bölümün ikinci başarısızlığı güncellik uyarısını görünür hale getiriyor.
- **Sessiz hedefli retry:** İlk hatadan `1200 ms` sonra yalnız başarısız bölümler yeniden sorgulanıyor. Aradaki başka bir yenileme başarılı olursa sıradaki retry iptal ediliyor; hata başka bir yenilemeyle zaten doğrulanırsa gereksiz gecikmeli istek üretilmiyor.
- **Yaşam döngüsü güvenliği:** Proje değiştiğinde bekleyen timer ve bütün bölüm hata hafızası temizleniyor. Kullanıcı-tetikli retry beklemeden çalışıyor; başarılı yanıt görünür ve bekleyen hata durumunu birlikte kaldırıyor.
- **Davranış testleri:** Kalıcı içgörü hatasının ilk istekte gizli kalıp ikinci istekte uyarıya yükseldiği doğrulandı. Ayrı zaman kontrollü testte ilk App ve ProjectOverview istekleri başarısız, sessiz App retry'ı başarılı döndürüldü; üçüncü isteğin `1200 ms` sonunda yapıldığı ve uyarının hiç görünmediği sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `9 passed`; tam frontend regresyonu `144 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Global yenileme sıra numarasını bölüm bazına ayırmak; hedefli içgörü retry'ının aynı anda süren başarılı karar veya iş yanıtını gereksizce geçersiz saymasını önlemek ve eşzamanlı istek testiyle doğrulamak.

### 2026-10-17 — Bölüm bazlı yenileme yarış koruması

- **Durum:** Tamamlandı; App yenilemesindeki tek global sıra sayacı içgörü, karar ve iş durumu için bağımsız sayaçlara ayrıldı.
- **Bağımsız en-yeni-yanıt kuralı:** Her istek başladığında yalnız talep ettiği bölümlerin sırası ilerliyor. Bir içgörü retry'ı eski içgörü yanıtını geçersiz kılıyor ancak aynı tam yenilemede başlayan ve hâlâ güncel olan karar veya iş yanıtlarına dokunmuyor.
- **Hata ve veri tutarlılığı:** Yalnız güncel bölümler başarı/hata hafızasını, sessiz retry kuyruğunu ve React state'ini değiştirebiliyor. Tamamı eskimiş bir turun sonucu hiçbir kullanıcı verisini veya uyarıyı güncellemiyor.
- **Manuel retry durumu:** Kullanıcı-tetikli komut kendi isteği tamamlandığında işlem durumunu kapatıyor; bölüm sonuçlarının uygulanıp uygulanmaması bağımsız sıra denetiminden geçmeye devam ediyor.
- **Davranış testi:** Tam proje yenilemesinin iş cevabı bekletildi, ardından yalnız içgörü için daha yeni manuel retry başlatıldı. Geç gelen tam yenilemede eski içgörü sonucu reddedilirken güncel iş cevabının `Takip soruları hazır` durumuyla arayüze uygulandığı doğrulandı. Mevcut aynı-bölüm eski yanıt testi de korunuyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `10 passed`; tam frontend regresyonu `145 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Proje ana sayfasında App ve `ProjectOverview` tarafından yinelenen içgörü/karar isteklerinin sahipliğini tek yere indirmek; global iş polling'ini korurken çift ağ çağrılarını kaldırmak ve istek sayısı testiyle sabitlemek.

### 2026-10-17 — Eşzamanlı proje sorgularında ağ isteği birleştirme

- **Durum:** Tamamlandı; App ve `ProjectOverview` aynı proje verisini eşzamanlı istediğinde yinelenen içgörü ve karar ağ çağrıları kaldırıldı.
- **Tek in-flight sahibi:** Fetcher kimliği ve tam endpoint anahtarıyla çalışan ortak `coalesceRequest` kayıt katmanı eklendi. Aynı GET sürerken sonraki tüketiciler yeni `fetch` başlatmak yerine mevcut Promise sonucunu veya hatasını paylaşıyor.
- **Tazelik korunuyor:** Kayıt hem başarı hem hata sonrasında `finally` içinde yalnız kendi Promise'i hâlâ aktifse siliniyor. Böylece yalnız eşzamanlı çağrılar birleşiyor; periyodik yenileme, kullanıcı retry'ı ve hata sonrası sessiz retry her zaman yeni ağ isteği başlatabiliyor.
- **Kapsam izolasyonu:** Registry fetcher fonksiyonuna göre `WeakMap` ile ayrılıyor. Test veya özel istemciyle verilen farklı fetcher'lar birbirinin isteklerini paylaşmıyor; workspace ve proje kapsamı zaten tam URL anahtarında korunuyor.
- **Davranış testi:** Seçili proje ana sayfası açıldığında App ile `ProjectOverview` birlikte çalışmasına rağmen ilk içgörü çağrısının `1`, ilk karar çağrısının `1` olduğu doğrulandı. Paylaşılan ilk içgörü hatasından sonra `1200 ms` sessiz retry'ın ikinci ve taze isteği oluşturduğu da aynı zaman kontrollü testte sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{apiRequestCoalescer.ts,features/insights/insightApi.ts,features/review/reviewApi.ts,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App + ProjectOverview paketleri `15 passed`; tam frontend regresyonu `145 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Paylaşılan ilk istek hata verip App'in sessiz retry'ı başarıyla tamamlandığında `ProjectOverview` içindeki eski kısmi-hata durumunu da otomatik temizlemek; ekranlar arası başarı bildirimini veri bölümü ve proje kapsamıyla eşleyip test etmek.

### 2026-10-17 — Proje verisi başarı durumunun tüketiciler arasında eşlenmesi

- **Durum:** Tamamlandı; App'in başarılı sessiz retry sonucu aynı projeyi gösteren `ProjectOverview` durumuna otomatik yansıyor.
- **Kapsamlı veri yayını:** Başarıyla tamamlanan proje içgörü ve karar sorguları workspace, proje, bölüm ve normalize edilmiş veriyle hafif bir yayın kanalına bildiriliyor. Yayın yalnız başarılı API sonuçlarında yapılıyor; hatalı yanıt mevcut görünür veriyi değiştirmiyor.
- **Özet senkronizasyonu:** `ProjectOverview` yalnız kendi workspace/proje kapsamındaki yayınları kabul ediyor. Güncellenen bölümün verisini değiştiriyor, o bölüme ait hata ve retry işaretini kaldırıyor ve tüm-bölüm hata ekranından erişilebilir kısmi görünüme geri dönebiliyor.
- **Yaşam döngüsü:** Abonelik proje değişiminde ve bileşen kaldırıldığında temizleniyor. Başka projeden gelen veri açık özetin state'ine uygulanmıyor.
- **Davranış testleri:** Paylaşılan ilk içgörü isteği başarısız olduğunda özetin `Kısmi görünüm` durumuna geçtiği, App'in `1200 ms` sonraki başarılı sessiz retry'ıyla bu durumun kullanıcı tıklaması olmadan kalktığı doğrulandı. Farklı proje kimliğiyle yayınlanan içgörünün mevcut özet uyarısını ve verisini değiştirmediği de sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{projectDataUpdates.ts,features/insights/insightApi.ts,features/review/reviewApi.ts,features/projects/ProjectOverview.tsx,features/projects/ProjectOverview.test.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App + ProjectOverview paketleri `15 passed`; tam frontend regresyonu `145 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Proje ana sayfasında aynı kalıcı içgörü/karar hatasının üst çubuk ve proje özeti içinde iki kez gösterilmesini önlemek; yüzeye göre tek hata sahibi seçip iş durumu uyarısını global tutmak.

### 2026-10-17 — Yüzeye göre tek güncellik uyarısı

- **Durum:** Tamamlandı; aynı kalıcı proje-verisi hatasının ana sayfada hem üst çubukta hem proje özetinde yinelenmesi kaldırıldı.
- **Ana sayfa sahipliği:** Seçili projenin ana sayfasında içgörü ve karar güncellik sorunlarını ayrıntılı, bölüm isimli ve hedefli retry sunan `ProjectOverview` gösteriyor. Üst çubuk bu iki bölümü aynı yüzeyde tekrar etmiyor.
- **Global görünürlük:** Kullanıcı Yeni analiz, Veri ve analiz, İçgörüler, Raporlar veya Karar bekleyenler ekranına geçtiğinde mevcut içgörü/karar hatası kompakt üst çubuk uyarısıyla yeniden görünür oluyor. Hata state'i ekran geçişinde kaybolmuyor.
- **İş durumu istisnası:** `ProjectOverview` arka plan işlerini temsil etmediği için iş sorgusu hatası ana sayfada da üst çubukta tutuluyor. Uyarı metni ve manuel retry kapsamı yalnız o anda görünür bölümlerden hesaplanıyor.
- **Davranış testleri:** Kalıcı içgörü hatasının ana sayfada yalnız özet uyarısıyla gösterildiği, Yeni analiz ekranına geçince `İçgörüler güncel değil` üst çubuk komutuna dönüştüğü ve retry'ın yalnız `/insights` çağırdığı doğrulandı. Ayrı testte kalıcı job sorgu hatasının ana sayfada `İş durumu güncel değil` uyarısı verdiği ve retry'ın yalnız `/jobs` çağırdığı sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `11 passed`; tam frontend regresyonu `146 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** İçgörüler ekranındaki içgörü ve veri seti yüklemelerini `Promise.all` bağımlılığından çıkarmak; tek endpoint hatasında başarılı bölümü koruyup yalnız eksik bölümü yeniden denemek.

### 2026-10-17 — İçgörüler ekranında bağımsız veri yükleme

- **Durum:** Tamamlandı; İçgörüler ekranındaki veri seti ve içgörü özeti istekleri birbirinden bağımsız sonuçlandırılıyor.
- **Kısmi başarı:** İlk yüklemede iki istek paralel başlıyor. Tek bölüm başarısız olduğunda başarılı bölümün state'i korunuyor; tüm ekran genel bir hata alanına düşmüyor ve mevcut seçili içgörü gereksiz yere silinmiyor.
- **Doğru hata anlamı:** İçgörü özeti alınamadığında sağlık metrikleri `Yüklenemedi` olarak işaretleniyor ve içerik alanı `İçgörü bilgisi yüklenemedi` mesajını gösteriyor. Ağ hatası artık yanlış biçimde `Henüz karar vermeye uygun bulgu yok` boş durumuna dönüşmüyor.
- **Hedefli retry:** Bölüm isimli uyarı yalnız `failedSections` kapsamını yeniden çağırıyor. Retry sırasında görünür başarılı veri korunuyor; komut `Eksik bilgiler yenileniyor…` durumuyla çift gönderime kapanıyor. Tam yenileme komutu iki bölümü birlikte yenilemeye devam ediyor.
- **İlk yükleme durumu:** Proje değişiminde eski proje verisi temizleniyor ve `İçgörüler hazırlanıyor` durumu gösteriliyor. Eski kapsamın geç tamamlanan isteği yeni proje state'ine uygulanmıyor.
- **Davranış testi:** `/datasets` başarılı, `/insights/overview` ilk istekte `503` olacak şekilde kuruldu. Yanlış boş durumun gösterilmediği, retry'ın yalnız overview endpoint'ini çağırdığı, başarılı yanıtla gerçek içgörünün göründüğü ve kısmi uyarının kalktığı doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{features/insights/InsightWorkspace.tsx,features/insights/InsightWorkspace.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** InsightWorkspace paketi `8 passed`; tam frontend regresyonu `147 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Karar bekleyenler ekranında yenileme başarısız olduğunda mevcut karar listesini ve seçimi korumak; hata durumunu yanlış boş listeye dönüştürmeden hedefli yeniden deneme sunmak.

### 2026-10-17 — Karar kuyruğunda kesintisiz yenileme

- **Durum:** Tamamlandı; Karar bekleyenler ekranı geçici yenileme hatasında son başarılı listeyi ve kullanıcının seçimini koruyor.
- **Yükleme ve yenileme ayrımı:** İlk açılış iskeleti yalnız veri henüz yokken gösteriliyor. Mevcut liste yenilenirken karar kartları ve detay alanı görünür kalıyor; başlık ve `aria-busy` durumu yenilemenin sürdüğünü bildiriyor.
- **Seçim sürekliliği:** Başarılı yenilemede seçili karar yeni sonuçta hâlâ varsa aynı karar seçili kalıyor. Karar artık yoksa ilk güncel öğeye kontrollü geçiliyor ve yalnız bu durumda düzenleme, kanıt ve ret onayı durumu sıfırlanıyor.
- **Doğru hata anlamı:** İlk yükleme hatası tam hata durumunu göstermeye devam ediyor. Son başarılı veri varken oluşan hata ise listeyi boş göstermiyor; `Son başarılı liste` etiketi ve kompakt uyarı bandıyla verinin güncel olmayabileceğini açıklıyor.
- **Hedefli retry:** Başlığa bağımsız `Yenile` komutu eklendi. Yenileme hatasında aynı kapsam için `Tekrar dene` sunuluyor; proje değiştikten sonra tamamlanan eski kapsam yanıtları yeni ekrana uygulanmıyor.
- **Davranış testi:** İki karar yüklendi, ikinci karar seçildi ve sonraki istek bekletilip hata verdi. Yenileme boyunca kartların ve seçimin korunduğu; hata uyarısından sonra retry'ın güncel sonucu getirirken aynı seçimi sürdürdüğü doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{features/review/DataHubReview.tsx,features/review/ReviewQueue.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** ReviewQueue + DataHubReview paketleri `29 passed`; tam frontend regresyonu `148 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Veri ve analiz ekranında bağımsız yüklenen kalıcı içgörü, önizleme ve temizleme özeti bölümlerini taramak; ağ hatasının gerçek boş durum gibi gösterildiği ilk yüzeyi ayırıp hedefli retry ve veri korumasıyla düzeltmek.

### 2026-10-17 — Temizleme özetinde doğru hata ve veri koruması

- **Durum:** Tamamlandı; Temizlenmiş veri ve Değişiklikler sekmeleri ağ hatasını artık “temizleme yapılmadı” veya “değişiklik yok” sonucu gibi göstermiyor.
- **Bağımsız durum modeli:** Temizleme özeti için `idle`, `loading`, `loaded`, `refreshing` ve `error` durumları ayrıldı. İlk yükleme ile mevcut verinin arka planda yenilenmesi aynı görsel duruma düşmüyor.
- **Son başarılı veri korunuyor:** Kullanıcı özeti yenilediğinde mevcut temiz sürüm ve değişiklik geçmişi görünür kalıyor. Yenileme başarısız olursa veri silinmiyor; bölüm son başarılı bilginin gösterildiğini açıkça belirtiyor.
- **Doğru boş durum:** İlk istek başarısızsa iki sekme de temizleme sonucuna dair varsayım üretmiyor. `Temizleme özeti yüklenemedi` / `Değişiklik özeti yüklenemedi` mesajı, bu durumun temizleme yapılmadığı anlamına gelmediğini açıklıyor.
- **Hedefli retry:** Her iki sekmeye yalnız temizleme özeti endpoint'ini çağıran `Özeti yenile` komutu eklendi. İstek sürerken komut kapanıyor; hata sonrasında aynı yerde `Tekrar dene` olarak çalışıyor.
- **Yarış koruması:** Her özet isteği veri seti kapsamı ve sıra kimliğiyle denetleniyor. Veri seti değiştikten veya daha yeni bir retry başladıktan sonra tamamlanan eski yanıt yeni sekmeye uygulanmıyor.
- **Davranış testi:** Tamamlanmış değişiklik geçmişi yüklendi, hedefli yenileme `503` verdi ve önceki değişiklik görünür kaldı. Ardından retry'ın yeni temizleme geçmişini getirdiği ve uyarıyı kaldırdığı doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{features/review/DataHubReview.tsx,features/review/DataHubReview.refresh.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** DataHubReview paketleri `30 passed`; tam frontend regresyonu `149 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Seçili veri seti önizlemesinde yükleme, hata ve gerçek boş veri durumlarını ayırmak; yenileme hatasında son başarılı satırları koruyup yalnız önizlemeyi yeniden denemek.

### 2026-10-17 — Veri önizlemesinde bağımsız yükleme ve kurtarma

- **Durum:** Tamamlandı; seçili veri setinin önizlemesi kaynak listesi ve diğer ekran verilerinden bağımsız bir yaşam döngüsüne taşındı.
- **Açık durumlar:** İlk yükleme, mevcut önizlemenin yenilenmesi, hata ve başarılı boş sonuç ayrı state'lerle temsil ediliyor. İlk istek sürerken artık yanlış `Önizleme yüklenemedi` mesajı gösterilmiyor.
- **Son başarılı satırlar korunuyor:** Hedefli yenileme sırasında mevcut tablo veya belge/görsel önizlemesi görünür kalıyor. Yenileme başarısızsa satırlar silinmiyor; bölüm son başarılı satırların gösterildiğini açıklıyor.
- **Doğru boş durum:** Endpoint başarıyla `0` satır döndürdüğünde `Görüntülenecek satır yok` durumu gösteriliyor. Bu durum ağ hatasından ve henüz seçili veri seti olmamasından ayrı tutuluyor.
- **Hedefli retry:** Önizleme alanına yalnız seçili veri setinin preview endpoint'ini çağıran `Önizlemeyi yenile` komutu eklendi. İlk hata tam kurtarma eylemi, sonraki hata ise korunmuş verinin üzerindeki kompakt uyarı üzerinden yeniden deneniyor.
- **Yarış ve sahiplik:** İstekler workspace, proje ve veri seti kapsamı ile sıra kimliğine bağlı. Daha yeni istek veya veri seti değişimi eski yanıtı geçersiz kılıyor. Kaynak listesinin genel yenilenmesi artık başarılı önizlemeyi yan etkili biçimde silmiyor.
- **Davranış testi:** İlk satır önizlemesi yüklendi, hedefli yenileme `503` verdi ve önceki satır görünür kaldı. Sonraki retry'ın başarılı `0` satır sonucunu hata yerine doğrulanmış boş durum olarak gösterdiği sabitlendi.
- **Etkilenen dosyalar:** `frontend/src/{features/review/DataHubReview.tsx,features/review/DataHubReview.refresh.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** DataHubReview paketleri `31 passed`; tam frontend regresyonu `150 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Veri seti listesi, kaynak envanteri ve kalıcı analiz sonucunu ortak başarısızlıktan ayırmak; tek endpoint hatasında başarılı bölümleri koruyan son DataHub dayanıklılık adımını tamamlamak.

### 2026-10-17 — DataHub proje verilerinde bağımsız bölüm sahipliği

- **Durum:** Tamamlandı; veri seti listesi, kaynak envanteri ve kalıcı analiz sonucu artık birbirinden bağımsız yükleniyor ve yenileniyor.
- **Bağımsız istekler:** Ortak `Promise.all` bağı kaldırıldı. Her bölüm kendi `loading`, `refreshing`, `loaded` ve `error` durumuna, veri hafızasına ve istek sıra numarasına sahip.
- **Kısmi başarı:** Tek endpoint hata verdiğinde başarılı veri seti veya kaynak bölümü görünür kalıyor. Yenileme sırasında listeler temizlenmiyor; hata sonrası mevcutsa son başarılı içerik gösterilmeye devam ediyor.
- **Doğru analiz anlamı:** Kalıcı içgörü isteği alınamadığında boş dizi artık “proje analiz edilmedi” sonucu gibi kullanılmıyor. Analiz komutu geçici olarak kapanıyor ve kullanıcıdan mevcut durumu doğrulamadan aynı analizi yeniden başlatması istenmiyor.
- **Bölüm isimli uyarı:** Kısmi hata bandı yalnız başarısız bölümleri `veri setleri`, `kaynak envanteri` ve `analiz durumu` adlarıyla gösteriyor. Hedefli retry yalnız hata durumundaki endpoint'leri çağırıyor.
- **Genel yenileme:** Kaynaklar başlığındaki komut doğru `RefreshCw` ikonu ve işlem kilidiyle üç bölümü veriyi koruyarak yeniliyor. Kaynak grubu önizlemesi kendi yenileme akışını sürdürüyor.
- **Yarış koruması:** Her bölüm workspace/proje kapsamı ve bağımsız sıra numarasıyla korunuyor. Proje değişimi veya daha yeni bölüm isteği, eski yanıtın güncel state'i değiştirmesini engelliyor.
- **Davranış testi:** Veri setleri başarılıyken kaynak envanteri ve analiz durumu ilk istekte `503` döndürüldü. Veri setinin görünür kaldığı, uyarının yalnız iki eksik bölümü adlandırdığı ve retry'ın envanter ile içgörü endpoint'lerini çağırıp veri setlerini çağırmadığı doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{features/review/DataHubReview.tsx,features/review/DataHubReview.refresh.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** DataHubReview paketleri `32 passed`; tam frontend regresyonu `151 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Dayanıklılık kapsamı tamamlandı. Gece modu mikro adımlarına tema tokenları, sistem tercihi ve kalıcı kullanıcı seçimi altyapısıyla başlamak.

### 2026-10-17 — Gece modu tema altyapısı

- **Durum:** Tamamlandı; açık/koyu tema seçimi uygulama kökünde çalışan kalıcı bir altyapıya bağlandı.
- **Sistem tercihi:** Kayıtlı kullanıcı seçimi yoksa ilk tema `prefers-color-scheme` üzerinden belirleniyor. Kullanıcı henüz açık bir seçim yapmadıysa işletim sistemi tema değişiklikleri uygulamaya canlı yansıyor.
- **Kalıcı seçim:** Kullanıcının seçimi `truven.theme` anahtarıyla saklanıyor ve sonraki açılışlarda sistem tercihinden önce uygulanıyor. Storage erişilemezse tema mevcut oturumda çalışmaya devam ediyor.
- **İlk boyama:** Tema uygulama render edilmeden önce `documentElement[data-theme]` üzerine yazılıyor; App aynı kaynağı kullanarak React state'ini başlatıyor.
- **Erişilebilir kontrol:** Üst çubuğa sabit `40×40` boyutlu, Moon/Sun ikonlu tema düğmesi eklendi. `aria-label`, `title` ve `aria-pressed` değerleri geçilecek temayı ve mevcut durumu doğru iletiyor.
- **Temel koyu tokenlar:** Sayfa, birincil/ikincil yüzey, metin, sınır, eylem ve durum renkleri için koyu semantik token seti tanımlandı. Uygulama kabuğu, proje seçici, aktif bağlam ve tema kontrolü ilk aşamada bu tokenlara bağlandı.
- **Davranış testi:** Sistem koyu tercihiyle açılışın `dark` temasını uyguladığı, kontrolün `Açık moda geç` olarak adlandırıldığı ve kullanıcı tıklamasının açık temayı hem DOM'a hem `localStorage` kaydına yazdığı doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{theme.ts,main.tsx,App.tsx,App.test.tsx,styles/tokens.css,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `12 passed`; tam frontend regresyonu `152 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Sabit açık renk kullanan tablolar, raporlar, içgörü panelleri, durum yüzeyleri, açılır paneller ve skeleton'ları semantik tema tokenlarına taşımak.

### Gece modu — kalan kapsam

- Gece modu kapsamı tamamlandı; yeni ekranlar eklenirken semantik tema tokenları kullanılmaya devam edilecek.

### 2026-10-17 — Gece modu yüzey sistemi

- **Durum:** Tamamlandı; ürünün ana çalışma alanları sabit açık renklerden ayrılarak ortak koyu tema yüzey sistemine bağlandı.
- **Semantik tokenlar:** Yükseltilmiş, yumuşak, vurgu ve seçim yüzeyleri; vurgu metni, vurgu sınırı, overlay, panel gölgesi ve skeleton renkleri açık/koyu tema çiftleriyle tanımlandı.
- **Ana iş akışları:** Proje özeti, veri hazırlığı, analiz çalışma alanı, içgörü panosu, rapor üretimi ve karar kuyruğu için başlık, panel, tablo, form, seçim ve ikincil eylem renkleri koyu temaya uyarlandı.
- **Ara durumlar:** Kısmi yükleme uyarıları, hata ve başarı yüzeyleri, boş durumlar, skeleton animasyonları, açılır paneller ve kalıcı silme diyaloğu karanlık ortamda bağımsız ve okunabilir yüzeylere taşındı.
- **Durum anlamı:** Başarı, uyarı, hata ve bilgi renkleri koyu zeminde kendi semantik tokenlarını kullanıyor; seçim ve hover durumları normal yüzeylerden görünür biçimde ayrılıyor.
- **Mimari:** Koyu temaya özel eşlemeler `styles/dark.css` içinde izole edildi ve temel tasarım tokenları `styles/tokens.css` içinde tutuldu. Tema katmanı ana stillerden sonra yükleniyor.
- **Etkilenen dosyalar:** `frontend/src/{main.tsx,styles/tokens.css,styles/dark.css}`, `PROGRESS.md`.
- **Doğrulama:** Tam frontend regresyonu `152 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Açık ve koyu temayı masaüstü ile mobil viewport'larda görsel olarak doğrulamak; kontrast, taşma ve etkileşim durumlarında bulunan son sorunları düzeltmek.

### 2026-10-17 — Gece modu görsel doğrulama ve kontrast

- **Durum:** Tamamlandı; gece modu açık/koyu tema, masaüstü/mobil ve beş ana ürün ekranı kapsamında gerçek tarayıcıda doğrulandı.
- **Ekran kapsamı:** Ana sayfa, Veri ve analiz, İçgörüler, Raporlar ve Karar bekleyenler ekranları `1440×900` masaüstü ile `390×844` mobil viewport'larda ayrı ayrı gezildi.
- **Kontrast düzeltmeleri:** Analiz adım numaraları ve açıklamaları, sonraki adım başlığı, rapor boş durumu, rapor akışı yardımcı metinleri ve mobil aktif navigasyon rengi semantik tokenlarla güçlendirildi.
- **Tema rolleri:** İçgörüler alanında metin vurgusu ile birincil düğme zemini ayrıldı; parlak vurgu rengi metinde, koyu ana eylem rengi düğme zemininde kullanılıyor.
- **Duyarlı düzen:** Taranan tüm ekranlarda masaüstü ve mobil yatay taşma `0px`; mobil alt navigasyonda aktif sekme iki temada da okunabilir.
- **Görsel yüzey kontrolü:** Koyu temada yanlışlıkla kalan opak açık panel bulunmadı. Bilinçli yarı saydam marka yüzeyleri korunarak uyarı, panel, seçim ve boş durum yüzeyleri kontrol edildi.
- **Tarayıcı sağlığı:** Görsel tur sonunda tarayıcı konsolunda hata veya uyarı bulunmadı. Kullanıcı tercihi yeniden koyu temaya getirildi ve geçici viewport override sıfırlandı.
- **Etkilenen dosyalar:** `frontend/src/{styles.css,styles/dark.css}`, `PROGRESS.md`.
- **Doğrulama:** Tam frontend regresyonu `152 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Gece modu için planlanan üç mikro adım tamamlandı. Yeni ürün geliştirme turunda sıradaki iş, güncel proje önceliklerinin yeniden taranmasıyla seçilebilir.

### 2026-10-17 — Mobil ilk kullanımda şirket seçimi

- **Durum:** Tamamlandı; mobil kullanıcı şirket seçme ve yeni şirket ekleme akışına artık görünür üst çubuk kontrolünden erişebiliyor.
- **Kök sorun:** `767px` altında masaüstü kenar çubuğu gizlenirken şirket seçici ve açık şirket paneli de gizleniyordu. Proje menüsündeki `Şirket seç veya ekle` komutu state'i değiştiriyor ancak görünür bir panel açmıyordu.
- **Ortak bileşen:** Şirket listesi, kalıcı silme eylemleri ve yeni şirket formu `CompanyPanel` bileşeninde toplandı. Masaüstü kenar çubuğu ve mobil üst çubuk aynı davranış ve state'i kullanıyor; form kimlikleri yüzeye göre benzersiz.
- **Mobil kontrol:** Üst çubuğa `Building2` ikonlu, `40×40` boyutlu ve erişilebilir adı `Şirket seç veya ekle` olan kontrol eklendi. Açık durum `aria-expanded` ile bildiriliyor.
- **Menü sahipliği:** Şirket paneli açılırken proje menüsü, proje menüsü açılırken şirket paneli kapanıyor. Proje menüsündeki alternatif şirket komutu mobil paneli görünür biçimde açıyor.
- **Duyarlı düzen:** Mobil panel `16px` kenar boşluğu, sınırlı yükseklik ve kendi kaydırmasıyla açılıyor. Proje seçici kalan alanı esnek kullanıyor; işlevsiz profil rozeti mobilde gizlenerek seçili projeli yoğun üst çubukta taşma önleniyor.
- **Davranış testi:** Mobil tetikleyicinin paneli açtığı, benzersiz form alanlarının bulunduğu, proje seçicinin paneli kapattığı ve alternatif komutun paneli yeniden açtığı sabitlendi.
- **Görsel doğrulama:** `320×844` koyu tema görünümünde panel `288px` genişlikle `x=16` konumunda açıldı; yatay taşma `0px`. Alternatif proje menüsü yolunda panel görünür, proje menüsü kapalı ve konsol hatasız.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** App paketi `13 passed`; tam frontend regresyonu `153 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Mobilde seçili şirket/proje değişiminin uzun isimler, seçili proje işleri ve veri ekleme komutuyla aynı üst çubukta oluşturduğu yoğunluğu gerçek dolu veriyle doğrulamak; yalnız taşma oluşan ilk kombinasyonu mikro adım olarak düzeltmek.

### 2026-10-17 — Dolu projede mobil üst çubuk yoğunluğu

- **Durum:** Tamamlandı; uzun şirket/proje adı, başarısız iş göstergesi, şirket seçici, veri ekleme ve tema kontrolü aynı `320px` mobil üst çubukta erişilebilir hale getirildi.
- **Kök sorun:** Gerçek proje verisiyle iş durum etiketi `155px` genişliğe ulaşıyor ve flex satırını sola doğru ekran dışına itiyordu. Sayfa scrollbar üretmediği için başarısız iş durumu görünmeden kırpılıyordu.
- **Kompakt iş kontrolü:** Mobilde iş göstergesi sabit `40×40` ikon düğmesine dönüştürüldü. Durum rengi korunuyor; tam durum ve aşama `Arka plan işleri: …` erişilebilir adıyla bildiriliyor. Masaüstündeki durum etiketi ve aşama metni değişmedi.
- **Sabit kontrol ölçüleri:** Mobil veri ekleme komutu `40px` sabit genişlik aldı. İş, şirket, proje, veri ekleme ve tema kontrolleri dar ekranda sırasıyla `40 + 40 + 100 + 40 + 40px` olarak yerleşiyor; proje adı kalan alanda ellipsis ile kısalıyor.
- **İş çekmecesi:** Kompakt ikon aynı ayrıntı çekmecesini açıyor. `320×844` kontrolde çekmece ekranın altına sabit, `320px` genişlikte ve yatay taşmasız kaldı.
- **Kod okunabilirliği:** `JobIndicator` ana JSX dönüşü çok satırlı yapıya ayrıldı; mevcut iptal, retry, grup ve hata davranışları korunurken yeni mobil sunum açıkça test edilebilir hale geldi.
- **Görsel doğrulama:** `Asenkron İş Durumları` projesi ve `Tamamlanamadı / ZIP paketi oluşturuluyor` işiyle tüm üst çubuk kontrolleri `x=12–304` sınırında kaldı; sayfa taşması `0px`, iş göstergesi `40px`.
- **Etkilenen dosyalar:** `frontend/src/{features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.css,features/jobs/JobIndicator.test.tsx,styles.css}`, `PROGRESS.md`.
- **Doğrulama:** JobIndicator + App paketleri `23 passed`; tam frontend regresyonu `153 passed`; TypeScript/Vite production build başarılı; taze tarayıcı oturumunda konsol hatasız.
- **Sonraki iş:** Mobil iş çekmecesinde çok sayıda proje ve kaynak işi olduğunda liste, hata ayrıntısı ve retry eyleminin aynı anda erişilebilir kaldığını gerçek yoğun iş verisi veya kontrollü fixture ile doğrulamak.

### 2026-10-18 — Yoğun mobil iş çekmecesinde kalıcı eylemler

- **Durum:** Tamamlandı; çok sayıda proje ve kaynak işi bulunan mobil çekmecede seçili iş ayrıntısı, kaydırılabilir geçmiş ve kritik eylemler birbirinden bağımsız yerleşim bölgelerine ayrıldı.
- **Kök sorun:** Çekmecenin tamamı tek kaydırma alanıydı. Uzun iş geçmişi seçili hatanın ayrıntısını ve yeniden deneme komutunu ekranın dışına itiyor, kullanıcıyı eyleme ulaşmak için listenin sonuna taşınmaya zorluyordu.
- **Üç bölgeli yapı:** Başlık sabit tutuldu; seçili iş meta verisi ile iş listesi kendi kaydırılabilir gövdesine alındı; iptal, retry ve sonuç mesajları ayrı bir alt eylem alanına taşındı.
- **Eylem erişimi:** Alt alan içerik listesinin dışında kaldığı için seçili başarısız işin `Başarısız adımı yeniden dene` komutu yoğun listede de görünür ve etkin. İptal isteği, retry başarı mesajı ve eylem hataları aynı kalıcı bölgede gösteriliyor.
- **Kaydırma davranışı:** İçerik gövdesi `min-height: 0`, dikey kaydırma ve kontrollü overscroll kullanıyor. Çekmece dış taşmayı gizliyor; mobil alt sayfa düzeni ve masaüstü açılır panel aynı DOM sözleşmesini paylaşıyor.
- **Yoğunluk testi:** Bir proje işi ve 10 kaynak işi içeren fixture'da başarısız kaynak seçildi. 11 satırın kaydırılabilir gövdede kaldığı, `SOURCE_PARSE_FAILED` ayrıntısının gösterildiği ve retry düğmesinin ayrı eylem alanında etkin olduğu sabitlendi.
- **Görsel doğrulama:** Gerçek `JobIndicator` bileşeni geçici Vite fixture'ında `320×844` görünümde kontrol edildi. Çekmece `675px`, kaydırılabilir gövde `580px`, sabit eylem alanı `57px`; yatay taşma yok.
- **Etkilenen dosyalar:** `frontend/src/{features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.css,features/jobs/JobIndicator.test.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** JobIndicator paketi `11 passed`; tam frontend regresyonu `154 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** İş çekmecesinin klavye ve odak yönetimini tamamlamak; açılışta odağı çekmeceye taşımak, `Escape` ile kapatmak ve kapanışta tetikleyiciye geri döndürmek.

### 2026-10-18 — İş çekmecesinde klavye ve odak yönetimi

- **Durum:** Tamamlandı; iş çekmecesi artık yalnız görsel olarak değil, klavye odağı açısından da gerçek bir modal gibi davranıyor.
- **Açılış odağı:** Tetikleyici çekmeceyi açtığında odak ilk anlamlı kontrole, başlıktaki `İş ayrıntılarını kapat` düğmesine taşınıyor. Çekmece gerektiğinde programatik odak alabilecek yedek hedef taşıyor.
- **Odak sınırı:** Açık çekmecedeki etkin kontroller her `Tab` olayında yeniden bulunuyor. İleri dolaşım son kontrolden kapatma düğmesine, geri dolaşım ilk kontrolden son eyleme dönüyor; dinamik iptal ve retry durumları aynı kurala dahil.
- **Klavye kapatma:** `Escape` varsayılan davranışı engelleyerek çekmeceyi kapatıyor. Dinleyici yalnız çekmece açıkken bağlı ve kapanışta kaldırılıyor.
- **Odak iadesi:** Kapatma düğmesi veya `Escape` sonrasında odak çekmeceyi açan iş tetikleyicisine geri dönüyor. Tetikleyici açık durumu `aria-expanded` ile bildiriyor.
- **Davranış testi:** Başarısız ve retry edilebilir bir işte açılış odağı, ileri/geri `Tab` sarımı, `Escape` ile kapanış, DOM'dan kaldırma, `aria-expanded` geçişi ve tetikleyiciye odak iadesi sabitlendi.
- **Gerçek tarayıcı doğrulaması:** Yerel Vite fixture'ında tarayıcının gerçek aktif elementi ölçüldü. Sıra `job-trigger → kapatma → retry → kapatma → retry → Escape → job-trigger` olarak doğrulandı.
- **Etkilenen dosyalar:** `frontend/src/{features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** JobIndicator paketi `12 passed`; tam frontend regresyonu `155 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Modal çekmecenin işaretçi ve sayfa davranışını tamamlamak; mobilde bir backdrop eklemek, dış tıkla kontrollü kapanmak ve açıkken arka sayfanın kaymasını engellemek.

### 2026-10-18 — Mobil iş çekmecesinde backdrop ve scroll kilidi

- **Durum:** Tamamlandı; mobil iş çekmecesi açıkken arka sayfa artık görsel ve etkileşimsel olarak ayrılıyor.
- **Mobil backdrop:** Çekmecenin altında tüm viewport'u kaplayan semantik overlay yüzeyi eklendi. Yalnız `767px` ve altında gösteriliyor; masaüstü iş göstergesi mevcut kompakt panel davranışını koruyor.
- **Katman sahipliği:** Backdrop z-index `4`, çekmece z-index `5` kullanıyor. Böylece arka içerik karartılırken çekmece, başlığı ve eylemleri tam kontrastla üst katmanda kalıyor.
- **Dış tık kapanışı:** Backdrop tıklaması çekmeceyi kapatıyor. Mevcut odak yaşam döngüsü devreye girerek odağı işi açan tetikleyiciye geri taşıyor.
- **Scroll kilidi:** Açık çekmecede mobil medya sorgusu izleniyor ve `body` overflow değeri geçici olarak `hidden` yapılıyor. Kapanışta, bileşen kaldırıldığında veya viewport masaüstüne geçtiğinde önceki inline overflow değeri aynen geri yükleniyor.
- **Davranış testi:** Mobil medya eşleşmesinde backdrop'ın oluştuğu, sayfa kaydırmasının kilitlendiği, dış tıkla çekmecenin kapandığı, overflow'un `auto` değerine döndüğü ve tetikleyicinin yeniden odaklandığı sabitlendi.
- **Görsel doğrulama:** `320×844` viewport ve `1181px` sayfa yüksekliğinde backdrop `0,0–320,844` alanını kapladı; çekmece `596–844px` aralığında üstte kaldı, yatay taşma oluşmadı. Dış tık sonrası backdrop ve çekmece DOM'dan kalktı, body kilidi temizlendi.
- **Etkilenen dosyalar:** `frontend/src/{features/jobs/JobIndicator.tsx,features/jobs/JobIndicator.css,features/jobs/JobIndicator.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** JobIndicator paketi `13 passed`; tam frontend regresyonu `156 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Kalıcı silme diyaloğunu aynı erişilebilir modal sözleşmesine taşımak; açılış odağı, `Tab` sınırı, `Escape`, scroll kilidi ve güvenli kapanış davranışlarını kritik silme akışında tamamlamak.

### 2026-10-18 — Kalıcı silme diyaloğunda güvenli modal davranışı

- **Durum:** Tamamlandı; şirket ve proje kalıcı silme diyaloğu klavye, odak, backdrop ve sayfa kaydırması açısından erişilebilir modal sözleşmesine taşındı.
- **Açılış odağı:** Diyalog açıldığında odak, silinecek adı birebir yazmak için kullanılan doğrulama input'una gidiyor. Diyalog programatik odak için yedek hedef taşıyor.
- **Erişilebilir açıklama:** `aria-labelledby` başlığa, `aria-describedby` ise silinecek kapsam ile geri alınamazlık notuna bağlandı. Ekran okuyucu açılışta işlemin etkisini ve gerekli doğrulamayı birlikte alıyor.
- **Odak sınırı:** Etkin kontroller her `Tab` olayında yeniden hesaplanıyor. İleri ve geri dolaşım modal içinde sarılıyor; silme başladığında devre dışı kalan kontroller odak listesinden otomatik çıkıyor.
- **Kapanış yolları:** Normal durumda kapatma düğmesi, `Vazgeç`, `Escape` ve yalnız backdrop'ın kendisine yapılan tıklama diyaloğu kapatıyor. İçerik tıklamaları backdrop kapanışını tetiklemiyor.
- **Silme güvenliği:** Backend silme isteği sürerken kapatma düğmesi, input ve eylemler devre dışı; `Escape` ile backdrop da `deleting` korumasını aşamıyor. Diyalog sonuç alınana kadar görünür ve body kilitli kalıyor.
- **Odak iadesi:** İptalde odak tam açan silme tetikleyicisine dönüyor. Başarılı silmede tetikleyici DOM'dan kalkmışsa şirket için görünür şirket seçiciye, proje için proje seçiciye güvenli fallback uygulanıyor.
- **Scroll kilidi:** Diyalog açıkken önceki body overflow değeri saklanıp sayfa kaydırması kilitleniyor; kapanış, başarı veya bileşen kaldırma sırasında eski değer aynen geri yükleniyor.
- **Davranış testi:** Açılış odağı, iki yönlü `Tab`, `Escape`, backdrop, scroll kilidi, bekleyen DELETE sırasında kapanış engeli, başarılı yanıt sonrası temizlik ve fallback odağı tek uçtan uca senaryoda sabitlendi.
- **Görsel doğrulama:** Gerçek App bileşeni `320×844` görünümde kontrollü şirket verisiyle test edildi. Bottom sheet `296×370px` olarak `12px` güvenli kenar boşluğunda kaldı, yatay taşma olmadı; `Escape` ve backdrop kapanışlarının ikisi de odağı doğru şirket silme tetikleyicisine döndürdü.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** App paketi kritik modal testi geçti; tam frontend regresyonu `157 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Şirket paneli ve proje seçici gibi modal olmayan açılır katmanların klavye sahipliğini tamamlamak; açılış odağı, `Escape`, dış tık ve tetikleyiciye odak dönüşünü tutarlı hale getirmek.

### 2026-10-18 — Proje seçicide klavye menüsü sahipliği

- **Durum:** Tamamlandı; proje seçici yalnız görsel bir açılır panel olmaktan çıkarılıp `role="menu"` beklentilerine uygun klavye ve kapanış davranışına bağlandı.
- **Açılış odağı:** Menü açıldığında ilk etkin `menuitem` otomatik odaklanıyor. Şirket seçilmemişse alternatif `Şirket seç veya ekle` komutu da gerçek menü öğesi rolü taşıyor ve ilk odak hedefi oluyor.
- **Ok tuşları:** `ArrowDown` ve `ArrowUp` etkin proje ve oluşturma komutları arasında sarımlı dolaşıyor. `Home` ilk, `End` son menü öğesine gidiyor; olaylar yalnız menü içinden geldiğinde yakalanıyor.
- **Kapanış:** `Escape` menüyü kapatıp odağı proje seçici tetikleyicisine döndürüyor. Menü ve tetikleyici dışındaki pointer etkileşimi seçim yapmadan menüyü kapatıyor; tetikleyicinin kendi tıklaması mevcut toggle davranışını koruyor.
- **ARIA bağı:** Tetikleyici açıkken `aria-controls="project-selector-menu"` ile görünür menüye bağlanıyor; `aria-expanded` açılma ve tüm kapanış yollarında doğru güncelleniyor.
- **Yaşam döngüsü:** Klavye ve pointer dinleyicileri yalnız menü açıkken belgeye ekleniyor, kapanışta temizleniyor. Proje seçme ve yeni proje oluşturma komutlarının mevcut state davranışı değişmedi.
- **Davranış testi:** İki proje ve oluşturma komutuyla ilk odak, ok sarımı, `Home/End`, `Escape`, tetikleyiciye odak dönüşü, ARIA bağı ve dış pointer kapanışı sabitlendi.
- **Gerçek tarayıcı doğrulaması:** `320×844` görünümde menü `288px` genişlikle `x=16–304` sınırında ve yatay taşmasız kaldı. Aktif element sırası `Birinci proje → İkinci proje → Yeni proje oluştur → Escape → proje tetikleyici` olarak doğrulandı; tema kontrolüne dış tık menüyü kapattı.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Hedef App testi geçti; tam frontend regresyonu `158 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Şirket panelinin masaüstü ve mobil tetikleyicilerden açılış odağını, `Escape`, dış tık ve doğru tetikleyiciye odak dönüşünü aynı açılır katman standardına taşımak.

### 2026-10-18 — Şirket panelinde viewport-aware odak sahipliği

- **Durum:** Tamamlandı; ortak state kullanan masaüstü ve mobil şirket panelleri görünür viewport'a göre doğru açılış odağına ve kapanış hedefine bağlandı.
- **Panel kimliği:** Her şirket paneli benzersiz id, `role="dialog"` ve kendi görünür `Şirketler` başlığına bağlı `aria-labelledby` taşıyor. Masaüstü ve mobil tetikleyiciler açıkken yalnız kendi panel id'lerini `aria-controls` ile bildiriyor.
- **Açılış odağı:** Mobil viewport'ta mobil panelin, masaüstünde kenar çubuğu panelinin ilk etkin kontrolü odaklanıyor. Şirket varsa ilk şirket seçimi, liste boşsa yeni şirket input'u doğal ilk hedef oluyor.
- **Doğru dönüş hedefi:** Panel hangi tetikleyiciden açıldıysa kaydediliyor. `Escape` paneli kapatıp odağı aynı masaüstü veya mobil tetikleyiciye döndürüyor; açan kontrol DOM'dan kalkmışsa viewport'a uygun şirket tetikleyicisi fallback oluyor.
- **Alternatif yol:** Proje menüsündeki `Şirket seç veya ekle` komutu menüyü kapatıp görünür şirket panelini açıyor ve ilk kontrolüne odaklıyor. Sonraki `Escape` mobil veya masaüstü şirket tetikleyicisine dönebiliyor.
- **Dış tık:** Görünür panel ile iki şirket tetikleyicisinin dışındaki pointer etkileşimi paneli seçim yapmadan kapatıyor. Tetikleyiciler kendi toggle davranışını koruyor.
- **İç içe modal güvenliği:** Şirket panelinden kalıcı silme diyaloğu açıldığında panelin klavye ve pointer dinleyicileri üst modalın `Escape` veya backdrop davranışına müdahale etmiyor.
- **Davranış testi:** Mobil boş liste input odağı, mobil `Escape`, alternatif proje menüsü yolu, mobil dış pointer, masaüstü ilk şirket odağı, panel rolü/ARIA bağı, masaüstü `Escape` ve dış pointer kapanışı sabitlendi.
- **Gerçek tarayıcı doğrulaması:** `320×844` mobil panel `x=16–304`, masaüstü panel `x=14–250` sınırında kaldı. İki viewport'ta da ilk şirket aktif element oldu; `Escape` sırasıyla `mobile-company-trigger` ve `workspace-switch` kontrollerine döndü, yatay taşma oluşmadı.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Şirket odak testleri `4 passed`; tam frontend regresyonu `159 passed`; TypeScript/Vite production build başarılı.
- **Sonraki iş:** Açılır katman erişilebilirlik turu tamamlandı. Projenin güncel frontend ve backend durumunu yeniden tarayıp kullanıcı akışını doğrudan etkileyen sıradaki en yüksek öncelikli, tek mikro adımı seçmek.

### 2026-10-18 — Kuyruk arızasında retry bütçesini koruma

- **Durum:** Tamamlandı; geçici kuyruk erişim hataları artık kullanıcının sınırlı manuel yeniden deneme hakkını tüketmiyor.
- **Kök sorun:** Dayanıklı import retry akışı sayacı artırıp işi `QUEUED` durumuna aldıktan sonra kuyruğa yazıyordu. Kuyruk yazımı başarısız olduğunda iş yeniden `FAILED` olsa da artan sayaç geri alınmadığı için altyapı arızası kullanıcı retry bütçesini azaltıyordu.
- **Geri alma sözleşmesi:** Bellek ve PostgreSQL workflow repository'lerine tabanı sıfır olan `decrement_retry` işlemi eklendi. Kalıcı adapter sayaç güncellemesini tek SQL ifadesiyle gerçekleştiriyor.
- **Hata davranışı:** Kuyruğa yazma başarısızlığında retry sayacı geri alınıyor, iş güvenli biçimde `WORKFLOW_TIMEOUT` koduyla tekrar `FAILED` durumuna getiriliyor ve mevcut hata üst katmana aktarılıyor.
- **Regresyon testi:** Tek retry hakkı olan bir işte ilk kuyruk çağrısı hata verdiğinde sayacın `0` kaldığı ve kuyruk düzeldikten sonra aynı işin başarıyla yeniden kuyruğa alınabildiği sabitlendi.
- **Etkilenen dosyalar:** `backend/app/{models/workflow.py,services/job_control.py}`, `backend/tests/test_job_control.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef workflow testleri `15 passed, 4 skipped`; tam backend regresyonu `401 passed, 15 skipped`.
- **Sonraki iş:** Redis kuyruğunda deduplikasyon işaretinin yazıldığı ancak listeye eklemenin başarısız olduğu yarım enqueue senaryosunu atomik hale getirerek retry edilebilir işin görünmez biçimde kuyruğun dışında kalmasını önlemek.

### 2026-10-18 — Redis enqueue atomikliği

- **Durum:** Tamamlandı; Redis deduplikasyon işareti ile kuyruk listesi artık ayrı istemci komutları yerine tek atomik sunucu işlemiyle güncelleniyor.
- **Kök sorun:** Eski `SADD` ardından `RPUSH` akışında iki komut arasındaki bağlantı veya süreç kaybı, işi listede bulunmadığı halde deduplikasyon setinde kayıtlı bırakabiliyordu. Sonraki enqueue çağrıları bu görünmez işi zaten kuyruktaymış gibi atlıyordu.
- **Atomik komut:** Enqueue, Redis `EVAL` içinde çalışan tek Lua betiğine taşındı. İş zaten işaretliyse eklenmiyor; yeni işaret ve liste kaydı başka istemciler araya girmeden birlikte tamamlanıyor.
- **Sunucu hata geri alması:** Listeye `RPUSH` sunucu içinde hata verirse `pcall` sonucu yakalanıyor, yeni deduplikasyon işareti aynı betikte `SREM` ile geri alınıyor ve Redis hatası çağırana aktarılıyor.
- **Test sözleşmesi:** Paylaşılan sahte Redis istemcisi gerçek queue sınırına uygun `eval` çağrısını modelliyor. Tek atomik çağrı, doğru iki anahtar, idempotent tekrar ve başarısız enqueue sonrasında iki veri yapısının da temiz kalması test edildi.
- **Etkilenen dosyalar:** `backend/app/worker/redis_queue.py`, `backend/tests/test_workflow_durability.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef workflow/job-control testleri `17 passed, 4 skipped`; tam backend regresyonu `403 passed, 15 skipped`. Yerel Docker daemon kapalı olduğundan ortam-koşullu gerçek Redis entegrasyon testi bu turda atlandı.
- **Sonraki iş:** `LPOP` ile deduplikasyon `SREM` işlemlerini atomik dequeue sözleşmesine taşıyarak worker'ın iki komut arasında durması halinde oluşan, yeniden kuyruğa alınamayan iş kilidini kapatmak.

### 2026-10-18 — Redis dequeue atomikliği

- **Durum:** Tamamlandı; Redis listesinden iş alma ile deduplikasyon işaretini temizleme artık tek atomik sunucu işleminde gerçekleşiyor.
- **Kök sorun:** Eski `LPOP` ardından `SREM` akışında worker iki komut arasında durursa iş kuyruk listesinden çıkıyor ancak deduplikasyon setinde kalıyordu. Başlangıç kurtarması aynı işi yeniden eklemeye çalıştığında set kaydı enqueue işlemini engelleyebiliyordu.
- **Atomik komut:** Dequeue, Redis `EVAL` içinde çalışan Lua betiğine taşındı. Betik boş kuyrukta yan etkisiz `nil` döndürüyor; iş bulunduğunda aynı blok içinde listeden alıp set işaretini temizliyor.
- **Kurtarma uyumu:** Worker dequeue sonrasında DB geçişinden önce durursa workflow hâlâ `QUEUED`, Redis deduplikasyon işareti ise temiz olduğu için sonraki worker başlangıcı işi yeniden kuyruğa ekleyebiliyor.
- **Test sözleşmesi:** Dolu kuyrukta dönen iş kimliği, liste ve set temizliği, doğru iki Redis anahtarı ve tek `eval` çağrısı doğrulandı. Boş kuyruğun `None` dönüp iki veri yapısını değiştirmediği ayrıca sabitlendi.
- **Etkilenen dosyalar:** `backend/app/worker/redis_queue.py`, `backend/tests/test_workflow_durability.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef workflow/job-control testleri `19 passed, 4 skipped`; tam backend regresyonu `405 passed, 15 skipped`. Yerel Docker daemon kapalı olduğundan ortam-koşullu gerçek Redis entegrasyon testi çalıştırılamadı.
- **Sonraki iş:** Worker işi `RUNNING` durumuna geçirdikten sonra süreç kaybı yaşanırsa başlangıçta yalnız `QUEUED` işleri tarayan kurtarma akışının işi süresiz bırakmasını önlemek; zaman veya lease temelli güvenli stale-job recovery sözleşmesini küçük bir adımda kurmak.

### 2026-10-18 — Lease tabanlı stale worker kurtarması

- **Durum:** Tamamlandı; worker süreç kaybından sonra `RUNNING` durumda kalan dayanıklı işler süreli sahiplik ve heartbeat ile güvenli biçimde kurtarılabiliyor.
- **Şema:** `018_workflow_job_leases.sql` migration'ı `analysis_jobs` tablosuna `lease_owner` ve `lease_expires_at` alanlarını, ayrıca çalışan işler için kısmi stale-lease indeksini ekledi.
- **Atomik sahiplenme:** Kalıcı workflow repository'si yalnız `QUEUED` işi tek SQL güncellemesiyle `RUNNING` yapıp worker kimliği ve lease süresini birlikte yazıyor. Başka bir worker'ın önceden sahiplendiği iş ikinci kez başlatılmıyor.
- **Heartbeat:** Worker runner, handler çalıştığı sürece lease süresinin üçte birinde daemon heartbeat gönderiyor. İş tamamlandığında veya hata verdiğinde thread duruyor; terminal geçişler lease alanlarını temizliyor.
- **Stale kurtarma:** Süresi dolmuş veya eski şemadan lease'siz kalmış `RUNNING` işler `FOR UPDATE SKIP LOCKED` ile taranıp tekrar `QUEUED` yapılıyor. Bekleyen iptal isteği varsa iş tekrar çalıştırılmadan doğrudan `CANCELLED` durumuna geçiriliyor.
- **Sürekli tarama:** Worker başlangıçta ve lease süresinin yarısı aralıklarla stale işleri kurtarıp mevcut Redis deduplikasyonlu kuyruğa yeniden ekliyor. Böylece kurtarma başka bir worker yeniden başlatılmasa da gerçekleşebiliyor.
- **Bellek eşleniği:** Test ve yerel çalışma repository'sine aynı `claim`, `renew_lease` ve `recover_stale_running` sözleşmesi eklendi; aktif lease, stale lease ve iptal bekleyen stale iş davranışları deterministik test edildi.
- **Etkilenen dosyalar:** `backend/migrations/018_workflow_job_leases.sql`, `backend/app/{models/workflow.py,worker/runner.py,worker/__main__.py}`, `backend/tests/{test_db.py,test_workflow_durability.py}`, `PROGRESS.md`.
- **Doğrulama:** Hedef workflow/migration/job-control testleri `28 passed, 4 skipped`; tam backend regresyonu `408 passed, 15 skipped`. Docker daemon kapalı olduğundan gerçek PostgreSQL ve Redis entegrasyon testleri ortam-koşullu olarak atlandı.
- **Sonraki iş:** Dayanıklı import worker'ın `list_queued()` ile tüm iş türlerini toplamasını sınırlandırmak; yalnız kendi desteklediği import işlerini sahiplenmesini sağlayarak API `BackgroundTasks` ile çalışan rapor, analiz ve export işlerini yanlış handler ile tüketmesini önlemek.

### 2026-10-18 — Import worker iş türü izolasyonu

- **Durum:** Tamamlandı; dayanıklı Redis worker artık yalnız desteklediği `current_step="import"` işlerini sahipleniyor.
- **Kök sorun:** Worker başlangıç ve periyodik kurtarmada filtresiz `list_queued()` kullanıyordu. Aynı `analysis_jobs` tablosunda API `BackgroundTasks` ile çalışan rapor, analiz, export ve `import-uploaded` işleri de bulunduğundan worker bunları `ImportProcessingHandler` ile yanlışlıkla çalıştırabilirdi.
- **Repository filtresi:** Bellek ve PostgreSQL workflow repository'lerinde `list_queued` ile `recover_stale_running` geriye uyumlu, isteğe bağlı `current_step` filtresi aldı. Genel orchestrator filtresiz çağrıldığında önceki tüm-iş davranışını koruyor.
- **Çift sınır:** Import worker hem normal `QUEUED` taramasında hem süresi dolmuş `RUNNING` lease kurtarmasında `import` filtresini kullanıyor. Böylece yalnız kuyruğa ekleme değil, stale recovery de başka iş türlerine dokunmuyor.
- **Tek giriş noktası:** Başlangıç ve periyodik tarama `enqueue_recoverable_import_jobs` yardımcısında toplandı; iki yolun zamanla farklı kapsam kullanması engellendi.
- **Regresyon testi:** Aynı repository'de import ve yönetici raporu işleri hem `QUEUED` hem stale `RUNNING` olarak oluşturuldu. Yalnız import işlerinin kurtarılıp listelendiği, rapor işlerinin durumunun değişmediği ve worker yardımcısının iki repository çağrısına da `import` filtresi gönderdiği sabitlendi.
- **Etkilenen dosyalar:** `backend/app/{models/workflow.py,worker/__main__.py}`, `backend/tests/test_workflow_durability.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef workflow/job-control/migration testleri `30 passed, 4 skipped`; tam backend regresyonu `410 passed, 15 skipped`.
- **Sonraki iş:** Kalıcı `project-import` girdisi saklandığı halde işi API sürecindeki `BackgroundTasks` ile çalıştıran `import-uploaded` akışını bağımsız worker tarafından tüketilebilir hale getirmek; API yeniden başlatıldığında yüklemenin `QUEUED/RUNNING` durumda sahipsiz kalmasını önlemek.

### 2026-10-18 — Project import bağımsız worker yürütmesi

- **Durum:** Tamamlandı; `import-uploaded` parent işi kalıcı ortamda artık FastAPI sürecinin `BackgroundTasks` yaşam döngüsüne bağlı değil, Redis üzerinden lease kullanan bağımsız worker tarafından çalıştırılıyor.
- **API dispatch:** Proje import endpoint'i input zarfı ve ham dosyayı kalıcı depoya yazdıktan sonra job id'yi Redis'e gönderiyor. Bellek tabanlı geliştirme/test çalışma modu mevcut `BackgroundTasks` davranışını koruyor.
- **Worker yönlendirmesi:** Worker `import`, `import-uploaded`, `import-validating` ve `import-processing` adımlarını başlangıç ve periyodik recovery taramasına dahil ediyor. `ImportWorkerHandler`, eski ham sürüm işlerini ve parent proje import işlerini ayrı handler'lara yönlendiriyor.
- **Kapsam çözümleme:** Kalıcı job→project bağı için repository'ye `project_id_for_job` eklendi. Worker proje kimliğini istemci girdisinden değil DB'deki `analysis_job_projects` kaydından alıyor.
- **Girdi güvenliği:** Project-import worker sürümlü/scoped job input zarfını mevcut doğrulayıcıyla okuyor; object storage içeriğinin hem byte boyutunu hem SHA-256 değerini kayıtlı `ImportRecord` ile karşılaştırmadan parser'ı çalıştırmıyor.
- **Ortak yürütme çekirdeği:** Mevcut import işi `execute_import_background` çekirdeğine ayrıldı. API fallback wrapper state geçişlerini kendi yaparken worker aynı çekirdeği `WorkerRunner` claim, heartbeat, hata sınıflandırması ve terminal geçişleri altında çalıştırıyor.
- **Dayanıklı retry:** Kalıcı project-import retry artık API içine yeni background task eklemek yerine aynı job id'yi Redis'e geri gönderiyor. Queue hatasında retry sayacı geri alınıp iş tekrar güvenli `FAILED` durumuna taşınıyor.
- **Regresyon kapsamı:** Worker aşama taraması, handler yönlendirmesi, geçerli kalıcı içeriğin yürütülmesi, bozulmuş içeriğin reddi, ilk dispatch'in API background task oluşturmaması ve kalıcı retry'nin Redis'e dönmesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/analysis.py,worker/__main__.py,worker/import_processing.py}`, `backend/tests/{test_import_processing.py,test_import_background_retry.py,test_workflow_durability.py}`, `PROGRESS.md`.
- **Doğrulama:** Hedef import/workflow/company paketleri `67 passed, 5 skipped`; tam backend regresyonu `415 passed, 15 skipped`. Docker daemon kapalı olduğundan gerçek PostgreSQL, Redis ve MinIO uçtan uca testi ortam-koşullu olarak atlandı.
- **Sonraki iş:** Aynı kalıcı input sözleşmesine sahip çekirdek analiz akışlarından ilkini (`data-understanding`) API `BackgroundTasks` bağımlılığından çıkarıp mevcut worker router'a tek bir yeni iş türü olarak eklemek.

### 2026-10-18 — Data Understanding bağımsız worker yürütmesi

- **Durum:** Tamamlandı; `data-understanding` işi kalıcı ortamda API `BackgroundTasks` yerine Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Tek iş türü kapsamı:** Bu tur yalnız `data-understanding-planning` ve `data-understanding-fields` adımlarını worker kapsamına aldı; diğer analiz, temizleme, rapor ve export işlerinin yürütme yolu değiştirilmedi.
- **Genel worker router:** İkinci iş türüyle birlikte import'a özel router, açık step→handler tablosu kullanan `DurableWorkerHandler` sözleşmesine dönüştürüldü. Desteklenmeyen adımlar fail-closed davranıyor.
- **Scoped input:** Worker job→project bağını kalıcı repository'den çözüyor, sürümlü `data-understanding` input zarfındaki `dataset_id` ile job dataset kapsamını karşılaştırıyor ve yalnız doğrulanmış girdiyi çalıştırıyor.
- **Hata sınıflandırması:** Eksik proje bağı, bozulmuş input veya artık erişilemeyen dataset genel timeout yerine `TOOL_VALIDATION_ERROR` olarak sınıflanıyor. Beklenmeyen altyapı hataları mevcut `WORKFLOW_TIMEOUT` davranışını koruyor.
- **Ortak yürütme çekirdeği:** Data-understanding hesaplama ve sonuç saklama adımları `perform_data_understanding_job` çekirdeğine ayrıldı. API fallback wrapper kendi state geçişlerini korurken worker aynı çekirdeği `WorkerRunner` sahipliği altında çağırıyor.
- **Başlangıç ve recovery:** Worker normal kuyruk taramasına ve stale lease kurtarmasına iki data-understanding adımını da ekledi. İş `fields` aşamasında süreç kaybederse aynı job id ve kalıcı input ile yeniden kuyruğa girebiliyor.
- **Dispatch ve retry:** İlk istek ile manuel retry kalıcı ortamda Redis'e gidiyor; bellek tabanlı test/geliştirme modu mevcut FastAPI background fallback'ini sürdürüyor. Queue hatasında mevcut retry sayacı geri alma koruması geçerli.
- **Regresyon kapsamı:** Scoped worker çağrısı, kalıcı dispatch'in API task oluşturmaması, kalıcı retry'nin Redis'e dönmesi ve tüm desteklenen step'lerin recovery taramasına dahil olması test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/import_processing.py,worker/job_processing.py}`, `backend/tests/{test_data_understanding.py,test_import_processing.py,test_workflow_durability.py}`, `PROGRESS.md`.
- **Doğrulama:** Hedef data-understanding/import/workflow/retry testleri `44 passed, 4 skipped`; tam backend regresyonu `418 passed, 15 skipped`. Docker daemon kapalı olduğundan gerçek PostgreSQL, Redis ve MinIO uçtan uca testi ortam-koşullu olarak atlandı.
- **Sonraki iş:** Aynı tek-iş yaklaşımıyla `analysis-plan` akışını kalıcı worker router'a eklemek; plan oluşturma başlangıç ve retry yollarını API sürecinden bağımsız hale getirmek.

### 2026-10-18 — Analysis Plan bağımsız worker yürütmesi

- **Durum:** Tamamlandı; `analysis-plan` işi kalıcı ortamda FastAPI `BackgroundTasks` yerine Redis kuyruğu ve lease kullanan bağımsız worker tarafından çalıştırılıyor.
- **Tek iş türü kapsamı:** Bu tur yalnız `analysis-plan-planning` ve `analysis-plan-profile` adımlarını worker kapsamına aldı; temizleme, rapor, filtre ve export işlerinin yürütme yolu değiştirilmedi.
- **Scoped input:** Worker job→project bağını kalıcı repository'den çözüyor, sürümlü `analysis-plan` input zarfındaki `dataset_id` ile job kapsamını doğruluyor ve bozulmuş ya da kayıp girdiyi `TOOL_VALIDATION_ERROR` olarak sınıflandırıyor.
- **Ortak yürütme çekirdeği:** Proje amacı ile dataset yükleme, plan üretme, sonuç saklama ve step güncellemeleri `perform_project_analysis_plan_job` çekirdeğine ayrıldı. Yerel API fallback'i mevcut state geçişlerini korurken worker aynı çekirdeği `WorkerRunner` sahipliği altında çağırıyor.
- **Dispatch ve retry:** İlk plan isteği ile manuel retry kalıcı ortamda Redis'e gidiyor; bellek tabanlı geliştirme/test modu mevcut background task davranışını sürdürüyor. Queue hatasında mevcut retry sayacı geri alma ve güvenli `FAILED` durumuna dönüş sözleşmesi geçerli.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale-job taramasına iki analysis-plan adımı da eklendi. Süreç plan profili aşamasında kaybolursa iş aynı kalıcı input ile yeniden kuyruğa alınabiliyor.
- **Regresyon kapsamı:** Scoped worker çözümlemesi, kalıcı dispatch'in API background task oluşturmaması, kalıcı retry'nin Redis'e dönmesi ve tüm desteklenen step'lerin recovery taramasında bulunması test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_analysis_planning.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef analysis/data-understanding/workflow/retry testleri `45 passed, 4 skipped`; tam backend regresyonu `421 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Veri temizleme akışının ilk dayanıklı halkası olan `cleaning-plan` işini tek mikro adım halinde worker router'a eklemek; başlangıç ve retry yollarını API prosesinden bağımsızlaştırmak.

### 2026-10-18 — Cleaning Plan bağımsız worker yürütmesi

- **Durum:** Tamamlandı; `cleaning-plan` işi kalıcı ortamda API prosesinin `BackgroundTasks` yaşam döngüsünden çıkarılıp Redis, lease ve heartbeat kullanan bağımsız worker'a taşındı.
- **Dar kapsam:** Yalnız `cleaning-plan-planning` ve `cleaning-plan-fields` adımları worker kapsamına alındı. Kullanıcı onayı gerektiren review ve veri sürümü oluşturan `cleaning-apply` akışları bu adımda değiştirilmedi.
- **Scoped input:** Worker job→project bağını kalıcı repository'den çözüyor, sürümlü `cleaning-plan` input zarfındaki `dataset_id` ile job dataset kapsamını karşılaştırıyor ve yalnız doğrulanmış girdiyi çalıştırıyor.
- **Ortak yürütme çekirdeği:** Proje amacı ve dataset yükleme, temizleme planı üretme, sonucu kalıcı depoya yazma ve step güncellemeleri `perform_project_cleaning_plan_job` çekirdeğinde toplandı. Yerel API fallback'i mevcut state geçişlerini koruyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e yönleniyor. Queue hatasında mevcut retry sayacı geri alma ve işi güvenli `FAILED` durumuna döndürme sözleşmesi devam ediyor.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale lease taramasına iki cleaning-plan adımı da eklendi; süreç kaybında aynı job id ve kalıcı input ile çalışma yeniden başlatılabiliyor.
- **Regresyon kapsamı:** Scoped worker çözümlemesi, kalıcı dispatch'in API background task oluşturmaması, kalıcı retry'nin Redis'e dönmesi ve genişletilmiş recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_cleaning_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Hedef cleaning-plan/analysis/workflow/retry testleri `57 passed, 4 skipped`; tam backend regresyonu `424 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Temizleme planını yeni ve izlenebilir bir veri sürümüne dönüştüren `cleaning-apply` işini, idempotency ve kalıcı çıktı sözleşmesini koruyarak bağımsız worker'a taşımak.

### 2026-10-18 — Cleaning Apply bağımsız worker yürütmesi

- **Durum:** Tamamlandı; düşük riskli temizleme planını yeni veri sürümüne dönüştüren `cleaning-apply` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `cleaning-planning`, `cleaning-apply` ve `cleaning-version` adımları worker kapsamına alındı. Kullanıcı onayı gerektiren cleaning review akışı değiştirilmedi.
- **Scoped input:** Worker job→project bağını kalıcı repository'den çözüyor, sürümlü `cleaning-apply` zarfındaki `dataset_id` ile job dataset kapsamını karşılaştırıyor ve yalnız doğrulanmış girdiyi çalıştırıyor.
- **Ortak yürütme çekirdeği:** Plan üretme, düşük risk kontrolü, temiz CSV'yi yazma, immutable clean-version kaydı oluşturma ve sonuç saklama `perform_low_risk_cleaning_plan_job` çekirdeğine ayrıldı. Yerel fallback wrapper mevcut HTTP ve state davranışını koruyor.
- **Idempotent replay:** Temiz sürüm anahtarı `{job_id}:cleaning.v2`, çıktı yolu ise job kimliğine bağlı sabit storage ref olarak korundu. Sürüm oluşturulduktan sonra sonuç kaydı düşse bile retry mevcut sürümü yeniden kullanıyor ve ikinci bir clean-version üretmiyor.
- **Hata sınıflandırması:** İnceleme gerektiren planlar ve geçersiz scoped girdiler `TOOL_VALIDATION_ERROR`; kalıcı depolama ve beklenmeyen altyapı hataları mevcut `WORKFLOW_TIMEOUT` davranışıyla sonuçlanıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e yönleniyor. API prosesi işi kendi background listesinde çalıştırmıyor; stale lease taraması üç aktif temizleme adımını da yeniden kuyruğa alabiliyor.
- **Regresyon kapsamı:** Scoped worker çözümlemesi, Redis dispatch, gerçek `WorkerRunner` tüketimi, başarısız sonuç kaydı sonrası aynı job retry'si, tek clean-version garantisi ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_cleaning_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `70 passed, 4 skipped`; tam backend regresyonu `426 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Doğal dil filtre isteğini planlayıp eşleşen satır önizlemesini üreten `filter-preview` işini, request metni içeren scoped input zarfını koruyarak bağımsız worker'a taşımak.

### 2026-10-18 — Filter Preview bağımsız worker yürütmesi

- **Durum:** Tamamlandı; doğal dil filtre isteğini güvenli filtre planına ve eşleşen satır önizlemesine dönüştüren `filter-preview` işi kalıcı ortamda bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `filter-preview-planning` ve `filter-preview-matching` adımları worker kapsamına alındı. Filtre yorumlama, PII reddi ve non-mutating önizleme davranışları değiştirilmedi.
- **İki parçalı scoped input:** Worker job→project bağını repository'den çözüyor; input zarfındaki `dataset_id` ve normalize edilmiş `request_text` değerlerini birlikte doğruluyor. Dataset kapsamı, 3–500 karakter sınırı veya canonical trim sözleşmesi bozulursa iş çalıştırılmıyor.
- **Ortak yürütme çekirdeği:** Dataset yükleme, güvenli filtre önizlemesi üretme, sonucu saklama ve step güncellemeleri `perform_project_filter_preview_job` çekirdeğine ayrıldı. Yerel API fallback'i mevcut HTTP/state davranışını koruyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry sayacı geri alma ve güvenli `FAILED` durumuna dönüş koruması geçerli.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale lease taramasına iki aktif filter-preview adımı eklendi; yarım kalan eşleştirme aynı kalıcı istek metniyle yeniden çalıştırılabiliyor.
- **Regresyon kapsamı:** Tuple input çözümlemesi, Redis dispatch, kalıcı retry, normalize metin doğrulaması ve genişletilmiş recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_filter_planning.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `81 passed, 4 skipped`; tam backend regresyonu `429 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Projedeki kaynakları tarayıp birleşim önerisi üreten `master-dataset-plan` işini boş ama proje kapsamlı input zarfını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Master Dataset Plan bağımsız worker yürütmesi

- **Durum:** Tamamlandı; proje içindeki kaynakları tarayıp güvenli birleşim önerisi üreten `master-dataset-plan` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `master-dataset-planning` ve `master-dataset-plan-review` adımları worker kapsamına alındı. Kullanıcı review kararı ve onay sonrası master dataset materialization akışları değiştirilmedi.
- **Proje kapsamlı input:** Worker job→project bağını kalıcı repository'den çözüyor; job'ın `dataset_version_ids` listesinin boş olduğunu ve sürümlü input zarfı payload'ının tam olarak `{}` olduğunu doğruluyor. Böylece istemci worker'a gizli bir dataset kapsamı enjekte edemiyor.
- **Ortak yürütme çekirdeği:** Proje kaynaklarını listeleme, erişilebilir datasetleri yükleme, güvenli katalog üzerinden plan üretme, sonucu saklama ve step güncellemeleri `perform_master_dataset_plan_job` çekirdeğine ayrıldı.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında mevcut retry sayacı geri alma ve güvenli `FAILED` durumuna dönüş sözleşmesi korunuyor.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale lease taramasına iki aktif master-plan adımı eklendi. Plan üretimi veya sonuç kaydı sırasında süreç kaybolursa aynı proje kapsamlı zarfla yeniden çalıştırılabiliyor.
- **Regresyon kapsamı:** Proje bağı çözümlemesi, boş payload/dataset sözleşmesi, Redis dispatch, kalıcı retry ve genişletilmiş recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_master_dataset_plan.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `95 passed, 4 skipped`; tam backend regresyonu `432 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Aktif dataset için güvenli analiz başlangıçları üreten `suggested-questions` işini scoped dataset input sözleşmesini koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Suggested Questions bağımsız worker yürütmesi

- **Durum:** Tamamlandı; doğrulanmış analiz kanıtlarından güvenli takip soruları üreten `suggested-questions` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `suggested-questions-planning` ve `suggested-questions-generating` adımları worker kapsamına alındı. Analiz üretimi, insight draft ve soru içerik kuralları değiştirilmedi.
- **Analiz kapsamlı input:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `analysis_job_id` değerini job dataset kapsamıyla karşılaştırıyor ve ilgili analiz kanıtlarının aynı workspace/projede erişilebilir olduğunu tekrar doğruluyor.
- **Ortak yürütme çekirdeği:** Doğrulanmış analizden insight draft oluşturma, güvenli soru üretme, sonucu saklama ve step güncellemeleri `perform_agentic_suggested_questions_job` çekirdeğine ayrıldı.
- **Hata sınıflandırması:** Eksik proje bağı, başka projeye ait analiz veya bulunamayan kanıt genel timeout yerine `TOOL_VALIDATION_ERROR` olarak sınıflandırılıyor. Beklenmeyen LLM/depolama altyapı hataları mevcut `WORKFLOW_TIMEOUT` davranışını koruyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry sayacı geri alma koruması geçerli.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale lease taramasına iki aktif suggested-questions adımı eklendi; yarım kalan üretim aynı doğrulanmış analiz kapsamıyla yeniden çalıştırılabiliyor.
- **Regresyon kapsamı:** Analiz kapsamı çözümlemesi, Redis dispatch, kalıcı retry, kanıt doğrulaması ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_suggested_questions.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `104 passed, 4 skipped`; tam backend regresyonu `435 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Doğrulanmış analiz kanıtı ile kullanıcı görsel isteğini birleştiren `chart-request` işini iki parçalı scoped input sözleşmesini koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Chart Request bağımsız worker yürütmesi

- **Durum:** Tamamlandı; doğrulanmış analiz kanıtını kullanıcı görsel isteğiyle birleştiren `chart-request` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `chart-request-planning` ve `chart-request-rendering` adımları worker kapsamına alındı. Grafik planlama, zaman serisi seçimi ve güvenli sunum kuralları değiştirilmedi.
- **İki parçalı scoped input:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `analysis_job_id` ile normalize edilmiş `request_text` değerlerini birlikte doğruluyor. İstek metni canonical değilse veya analiz kanıtları aynı projede bulunmuyorsa iş çalıştırılmıyor.
- **Ortak yürütme çekirdeği:** Doğrulanmış tool-run kanıtlarını yükleme, kaynak dataset ile mevcut chart planını birleştirme, görsel isteği yorumlama, sonucu saklama ve step güncellemeleri `perform_agentic_chart_request_job` çekirdeğine ayrıldı.
- **Hata sınıflandırması:** Eksik veya yabancı analiz kapsamı ve geçersiz görsel istekleri `TOOL_VALIDATION_ERROR`; beklenmeyen LLM/depolama altyapı hataları mevcut `WORKFLOW_TIMEOUT` davranışıyla sonuçlanıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry sayacı geri alma koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve periyodik stale lease taramasına iki aktif chart-request adımı eklendi; yarım kalan render planı aynı doğrulanmış analiz ve istek metniyle yeniden çalıştırılabiliyor.
- **Regresyon kapsamı:** Analiz+metin input çözümlemesi, Redis dispatch, kalıcı retry, canonical metin doğrulaması ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_chart_requests.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `117 passed, 4 skipped`; tam backend regresyonu `438 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Tek dataset üzerinde doğrulanmış tool-run kanıtları üreten `single-agentic-analysis` işini request ve dataset kapsamını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Single Agentic Analysis bağımsız worker yürütmesi

- **Durum:** Tamamlandı; tek dataset üzerinde planlama, doğrulanmış araç çalıştırma ve kanıt üretme akışı kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** `analysis-query`, `analysis-planning`, `analysis-tools` ve `analysis-evidence` adımları worker kapsamına alındı. Senkron analiz endpoint'i ve proje geneli orchestration bu adımda değiştirilmedi.
- **Scoped request:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `dataset_id`, doğrudan filtreler, doğrulanmış filtre planı ve bağlantı kimliğini mevcut canonical normalizer ile yeniden kontrol ediyor.
- **Ortak yürütme çekirdeği:** Query/join kapsamını kurma, güvenli plan üretme, allowlist içindeki deterministik araçları çalıştırma, tool-run kanıtlarını yazma ve skipped-intent sonucunu saklama `perform_project_agentic_analysis_job` çekirdeğine ayrıldı.
- **Idempotent replay:** Tool sonuç yolları job kimliği ve deterministik sıra üzerinden sabit kalıyor. Bellek ve PostgreSQL tool-run repository'leri aynı `result_ref` kaydını yeniden kullanıyor; sonuç kaydı sonrasında düşen retry ikinci kanıt satırları oluşturmuyor.
- **Hata sınıflandırması:** Geçersiz dataset/bağlantı/filtre kapsamı `TOOL_VALIDATION_ERROR`; araç ve depolama altyapısındaki beklenmeyen hatalar `WORKFLOW_TIMEOUT` olarak kalıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue arızasında retry bütçesi geri alma koruması devam ediyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına dört aktif analiz adımı eklendi; yarım kalan analiz aynı job kimliği, scoped request ve sabit kanıt yollarıyla yeniden çalıştırılabiliyor.
- **Regresyon kapsamı:** Worker input çözümlemesi, Redis dispatch, kalıcı retry, scoped join replay, tool-run deduplikasyonu ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_agentic_analysis_execution.py`, `PROGRESS.md`.
- **Doğrulama:** Geniş worker regresyonu `130 passed, 4 skipped`; tam backend regresyonu `441 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Projedeki uygun kaynakları ayrı ve yeniden kullanılabilir child analiz job'larına bölen `project-agentic-analysis` orchestration işini bağımsız worker'a taşımak.

### 2026-10-20 — Project Agentic Analysis bağımsız worker yürütmesi

- **Durum:** Tamamlandı; proje genelindeki analizleri planlayan ve child analiz sonuçlarını birleştiren `project-agentic-analysis` parent işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `project-analysis-planning`, `project-analysis-sources` ve `project-analysis-evidence` parent adımları worker kapsamına alındı. Child analizler ayrı workflow job kayıtları olarak korunuyor, ancak bu mikro adımda parent içinden bağımsız Redis mesajlarına ayrılmadı.
- **Proje kapsamlı input:** Worker job→project bağını kalıcı repository'den çözüyor; sürümlü input zarfının boş payload taşıdığını ve dondurulmuş dataset kimliklerinin aynı proje kapsamında hâlâ geçerli olduğunu mevcut `project_agentic_analysis_job_input` doğrulamasıyla kontrol ediyor.
- **Ortak yürütme çekirdeği:** Kaynak seçimi, child analizlerin yürütülmesi, kanıtların birleştirilmesi, checkpoint ve final sonuç saklama adımları `perform_all_project_agentic_analysis_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut state ve HTTP hata davranışını koruyor.
- **Checkpoint replay:** Child işler ve insight kayıtları üretildikten sonra final sonuç yazımı başarısız olsa bile retry kalıcı checkpoint'i yeniden yüklüyor. Aynı child job kimlikleri kullanılıyor ve ikinci insight kayıtları oluşturulmuyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında iş güvenli biçimde `FAILED` durumuna alınıyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına üç aktif parent adımı eklendi; süreç kaybında aynı parent job ve checkpoint üzerinden devam edilebiliyor.
- **Regresyon kapsamı:** Parent proje bağı ve input doğrulaması, Redis dispatch, kalıcı retry, checkpoint tekrar kullanımı, child job/insight deduplikasyonu ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_agentic_analysis_execution.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `45 passed, 4 skipped`; geniş worker regresyonu `133 passed, 4 skipped`; tam backend regresyonu `444 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Kullanıcıya analiz sonucunu açıklayan `ai-explanation` işini kaynak analiz kapsamını ve kalıcı input sözleşmesini koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — AI Explanation bağımsız worker yürütmesi

- **Durum:** Tamamlandı; doğrulanmış bir içgörüden kanıtla sınırlı açıklama üreten `ai-explanation` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `ai-explanation-planning` ve `ai-explanation-generating` adımları worker kapsamına alındı. Senkron açıklama endpoint'i ve açıklamanın güvenli içerik kuralları değiştirilmedi.
- **İçgörü kapsamlı input:** Worker job→project bağını kalıcı repository'den çözüyor; sürümlü input zarfındaki `insight_id` değerini job'ın dondurulmuş kapsamıyla karşılaştırıyor ve içgörü kanıtının aynı workspace/projede hâlâ çözülebildiğini doğruluyor.
- **Ortak yürütme çekirdeği:** Açıklama üretme, sonucu kalıcı depoya yazma ve step güncellemeleri `perform_ai_explanation_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Aynı job için sonuç objesi daha önce yazılmışsa worker bunu yeniden yükleyerek LLM çağrısını ve ikinci açıklama kaydını üretmeden işi tamamlıyor.
- **Hata sınıflandırması:** Kayıp veya geçersiz proje/içgörü kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk, LLM ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif açıklama adımı eklendi; süreç kaybında aynı job kimliği ve kalıcı içgörü kapsamıyla devam edilebiliyor.
- **Regresyon kapsamı:** Scoped worker çözümlemesi, Redis dispatch, kalıcı retry, kayıtlı sonuç replay'i ve genişletilmiş recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_ai_explanations_api.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `43 passed, 4 skipped`; geniş worker regresyonu `143 passed, 4 skipped`; tam backend regresyonu `448 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Kullanıcının içgörüye yönelttiği serbest metin sorusunu yanıtlayan `ask-ai` işini soru metni ve içgörü kapsamını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Ask AI bağımsız worker yürütmesi

- **Durum:** Tamamlandı; kullanıcının seçili içgörüye yönelttiği serbest metin sorusunu kanıtla sınırlı biçimde yanıtlayan `ask-ai` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `ask-ai-planning` ve `ask-ai-answering` adımları worker kapsamına alındı. Senkron `/ask-ai` endpoint'i, prompt ve güvenli cevap doğrulama kuralları değiştirilmedi.
- **İki parçalı scoped input:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `insight_id` ve canonical soru metnini job kapsamıyla karşılaştırıyor. İçgörü kanıtı aynı workspace/projede yeniden çözülüyor, boş/trim edilmemiş soru ve PII içeriği model çağrısından önce reddediliyor.
- **Ortak yürütme çekirdeği:** Kanıt kapsamlı cevap üretme, sonucu kalıcı depoya yazma ve step güncellemeleri `perform_ask_ai_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Aynı job için cevap objesi daha önce yazılmışsa worker bunu yeniden yükleyerek ikinci LLM çağrısı ve ikinci açıklama kaydı oluşturmadan işi tamamlıyor.
- **Hata sınıflandırması:** Kayıp veya değiştirilmiş proje/içgörü/soru kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk, LLM ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif Ask AI adımı eklendi; süreç kaybında aynı job kimliği, içgörü ve canonical soru metniyle devam edilebiliyor.
- **Regresyon kapsamı:** Scoped soru çözümlemesi, Redis dispatch, kalıcı retry, değiştirilmiş zarfın reddi, kayıtlı cevap replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_ask_ai_api.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `46 passed, 4 skipped`; geniş worker regresyonu `155 passed, 4 skipped`; tam backend regresyonu `452 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Birden fazla doğrulanmış içgörüyü yönetici raporu taslağına dönüştüren `manager-report-draft` işini çoklu içgörü kapsamını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Manager Report Draft bağımsız worker yürütmesi

- **Durum:** Tamamlandı; bir ile beş doğrulanmış içgörüyü birleşik yönetici raporu taslağına dönüştüren `manager-report-draft` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `manager-report-draft-planning` ve `manager-report-draft-writing` adımları worker kapsamına alındı. Senkron taslak endpoint'leri, rapor metni üretimi ve PDF oluşturma akışları değiştirilmedi.
- **Sıralı çoklu içgörü kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki bir ile beş benzersiz `insight_id` değerinin sırasını job'ın dondurulmuş kapsamıyla karşılaştırıyor. Her içgörünün aynı workspace/projede karar vermeye uygun kanıt olarak hâlâ çözülebildiği yeniden doğrulanıyor.
- **Ortak yürütme çekirdeği:** Proje adı ve seçili kanıtları yükleme, birleşik taslağı üretme, sonucu kalıcı depoya yazma ve step güncellemeleri `perform_combined_manager_report_draft_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Aynı job için taslak sonucu daha önce yazılmışsa worker bunu yeniden yükleyerek taslağı ikinci kez üretmeden işi tamamlıyor.
- **Hata sınıflandırması:** Kayıp, değiştirilmiş veya başka projeye ait içgörü kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif rapor taslağı adımı eklendi; süreç kaybında aynı job kimliği ve sıralı içgörü listesiyle devam edilebiliyor.
- **Regresyon kapsamı:** Sıralı çoklu içgörü çözümlemesi, Redis dispatch, kalıcı retry, değiştirilmiş zarfın reddi, kayıtlı taslak replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_manager_reports.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `50 passed, 4 skipped`; geniş worker regresyonu `178 passed, 4 skipped`; tam backend regresyonu `456 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Birleşik yönetici raporu taslağını indirilebilir PDF çıktısına dönüştüren `combined-manager-report-pdf` işini isim ve çoklu içgörü kapsamını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Combined Manager Report PDF bağımsız worker yürütmesi

- **Durum:** Tamamlandı; bir ile beş doğrulanmış içgörüden indirilebilir birleşik yönetici raporu PDF'i üreten `combined-manager-report-pdf` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Step ayrımı:** Birleşik ve tek içgörülü PDF işleri daha önce aynı `manager-report-*` adımlarını paylaşıyordu. Worker'ın yanlış job türünü seçmesini önlemek için birleşik akış `combined-manager-report-planning`, `combined-manager-report-rendering` ve `combined-manager-report-complete` adımlarına ayrıldı; frontend durum etiketleri buna göre genişletildi.
- **İsim ve çoklu içgörü kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki sıralı ve benzersiz `insight_ids` listesini job kapsamıyla karşılaştırıyor, her içgörüyü aynı projede yeniden doğruluyor ve 1–200 karakterlik canonical rapor adını kontrol ediyor.
- **Ortak yürütme çekirdeği:** Birleşik taslağı üretme, PDF render etme, sabit storage ref ile export kaydı oluşturma, sonucu saklama ve step güncellemeleri `perform_combined_manager_report_pdf_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** PDF artefaktı ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve PDF'yi yeniden render etmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp, değiştirilmiş veya başka projeye ait içgörü/isim kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk, render ve depolama hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif birleşik PDF adımı eklendi. Tek içgörülü PDF işlerinin mevcut `manager-report-*` adımları bu mikro adımda worker kapsamına alınmadı.
- **Regresyon kapsamı:** Scoped handler çözümlemesi, Redis dispatch, kalıcı retry, export metadata/PDF replay'i, tekli PDF izolasyonu, frontend durum dönüşümü ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_manager_reports.py`, `frontend/src/features/{jobs/jobPresentation.ts,reports/reportApi.test.ts}`, `PROGRESS.md`.
- **Doğrulama:** Odaklı backend testleri `53 passed, 4 skipped`; geniş worker regresyonu `181 passed, 4 skipped`; tam backend regresyonu `459 passed, 15 skipped`; frontend `159 passed`; production build başarılı. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Tek bir doğrulanmış içgörüyü PDF raporuna dönüştüren `manager-report-pdf` işini kalan `manager-report-*` adımlarıyla bağımsız worker'a taşımak.

### 2026-10-20 — Manager Report PDF bağımsız worker yürütmesi

- **Durum:** Tamamlandı; tek bir doğrulanmış içgörüyü indirilebilir yönetici raporu PDF'ine dönüştüren `manager-report-pdf` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız tekli PDF akışının `manager-report-planning` ve `manager-report-rendering` adımları worker kapsamına alındı. Birleşik PDF akışının ayrı `combined-manager-report-*` adımları ve senkron PDF endpoint'leri değiştirilmedi.
- **İçgörü ve isim kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki tek `insight_id` değerini job kapsamıyla karşılaştırıyor, içgörünün aynı projede karar vermeye uygun kanıt olduğunu yeniden doğruluyor ve 1–200 karakterlik canonical rapor adını kontrol ediyor.
- **Ortak yürütme çekirdeği:** İçgörü taslağını üretme, PDF render etme, sabit storage ref ile export kaydı oluşturma, sonucu saklama ve step güncellemeleri `perform_manager_report_pdf_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** PDF artefaktı ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve PDF'yi yeniden render etmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp, değiştirilmiş veya başka projeye ait içgörü/isim kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk, render ve depolama hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif tekli PDF adımı eklendi. Birleşik ve tekli raporlar artık farklı step kümeleriyle doğru handler'a yönlendiriliyor.
- **Regresyon kapsamı:** Scoped insight+isim çözümlemesi, Redis dispatch, kalıcı retry, export metadata/PDF replay'i, birleşik PDF izolasyonu ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_manager_reports.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `56 passed, 4 skipped`; geniş worker regresyonu `184 passed, 4 skipped`; tam backend regresyonu `462 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Kullanıcı tarafından girilen doğrulanmış kanıt alanlarını PDF'e dönüştüren `evidence-pdf` işini isim ve kanıt payload kapsamını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Evidence PDF bağımsız worker yürütmesi

- **Durum:** Tamamlandı; kullanıcı tarafından girilen doğrulanmış kanıt alanlarını indirilebilir PDF'e dönüştüren `evidence-pdf` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `evidence-pdf-planning` ve `evidence-pdf-rendering` adımları worker kapsamına alındı. Senkron export endpoint'leri ve diğer PDF akışları değiştirilmedi.
- **İsim ve kanıt kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; job'ın dataset kapsamının boş olduğunu, input zarfının yalnız `name` ve `evidence` alanlarını taşıdığını, canonical adın 1–200 karakter sınırında kaldığını ve kanıtın izin verilen `source`, `scope`, `confidence`, `limitations` alanlarıyla uzunluk sınırlarına uyduğunu yeniden doğruluyor.
- **Ortak yürütme çekirdeği:** PDF render etme, sabit storage ref ile export kaydı oluşturma, sonucu saklama ve step güncellemeleri `perform_evidence_pdf_export_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** PDF artefaktı ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve PDF'yi yeniden render etmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp veya değiştirilmiş proje, isim ya da kanıt kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk, render ve depolama hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif evidence PDF adımı eklendi; süreç kaybında aynı job kimliği ve doğrulanmış payload ile devam edilebiliyor.
- **Regresyon kapsamı:** Canonical payload çözümlemesi, Redis dispatch, kalıcı retry, export metadata/PDF replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `53 passed, 4 skipped`; geniş worker regresyonu `206 passed, 4 skipped`; tam backend regresyonu `465 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Projenin veri, içgörü ve rapor artefaktlarını ZIP paketinde birleştiren `project-export-package` işini kapsam ve idempotent export davranışını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Project Export Package bağımsız worker yürütmesi

- **Durum:** Tamamlandı; projenin tamamlanmış CSV, XLSX ve PDF artefaktlarını indirilebilir ZIP paketinde birleştiren `project-export-package` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `export-package-planning` ve `export-package-building` adımları worker kapsamına alındı. Senkron paket endpoint'i ve ZIP manifest formatı değiştirilmedi.
- **Proje ve isim kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; job'ın dataset kapsamının boş olduğunu, input zarfının yalnız `name` alanını taşıdığını, adın canonical ve 1–200 karakter sınırında olduğunu ve projenin aynı workspace altında hâlâ çözülebildiğini yeniden doğruluyor.
- **Ortak yürütme çekirdeği:** Proje export kayıtlarını seçme, ZIP oluşturma, sabit storage ref ile export kaydı üretme, sonucu saklama ve step güncellemeleri `perform_project_export_package_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** ZIP artefaktı ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve ZIP içeriğini yeniden üretmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp veya değiştirilmiş proje/isim kapsamı ile boş ya da okunamayan paket girdileri `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk ve depolama hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı ortamda Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif proje paketi adımı eklendi; süreç kaybında aynı job kimliği ve doğrulanmış paket adıyla devam edilebiliyor.
- **Regresyon kapsamı:** Canonical isim çözümlemesi, Redis dispatch, kalıcı retry, export metadata/ZIP replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_project_export_package.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `36 passed, 4 skipped`; geniş worker regresyonu `215 passed, 4 skipped`; tam backend regresyonu `468 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Tek bir doğrulanmış temiz veri sürümünü CSV veya XLSX artefaktına dönüştüren `clean-version-export` işini dataset kapsamı ve idempotent export davranışını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Clean Version Export bağımsız worker yürütmesi

- **Durum:** Tamamlandı; doğrulanmış bir clean dataset sürümünü CSV veya XLSX artefaktına dönüştüren `clean-version-export` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `clean-export-planning` ve `clean-export-rendering` adımları worker kapsamına alındı. Senkron export endpoint'i, CSV serileştirme ve XLSX içerik biçimi değiştirilmedi.
- **Dataset ve format kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `dataset_version_id` değerini job'ın dondurulmuş kapsamıyla karşılaştırıyor, formatı yalnız `CSV/XLSX` ile sınırlandırıyor, canonical adı doğruluyor ve sürümün aynı projede `cleaning.v1` çıktısı ile parent sürüm taşıdığını yeniden kontrol ediyor.
- **Ortak yürütme çekirdeği:** Clean sürümü yükleme, lineage bağlamını hazırlama, CSV/XLSX üretme, sabit storage ref ile export kaydı oluşturma, sonucu saklama ve step güncellemeleri `perform_clean_version_export_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Artefakt ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve CSV/XLSX içeriğini yeniden üretmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp, değiştirilmiş veya doğrulanmamış dataset sürümü kapsamı `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor. Kalıcı worker dispatch kararı dataset repository varlığı yerine kalıcı workflow varlığına bağlandı; in-memory fallback korunuyor.
- **Ek düzeltme:** Önceki `project-export-package` çekirdeğinde yalnız hata yolunda kullanılan yanlış `TruvenError` status alanı `status_code` olarak düzeltildi.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı workflow ortamında Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif clean export adımı eklendi; süreç kaybında aynı job kimliği, dataset sürümü, format ve canonical adla devam edilebiliyor.
- **Regresyon kapsamı:** Scoped handler çözümlemesi, Redis dispatch, kalıcı retry, değiştirilmiş kapsamın reddi, export metadata/CSV-XLSX replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `56 passed, 4 skipped`; geniş worker regresyonu `218 passed, 4 skipped`; tam backend regresyonu `471 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Tek bir proje kaynağının yapılandırılmış temiz çıktısını CSV veya XLSX artefaktına dönüştüren `source-clean-output-export` işini kaynak kapsamı ve idempotent export davranışını koruyarak bağımsız worker'a taşımak.

### 2026-10-20 — Source Clean Output Export bağımsız worker yürütmesi

- **Durum:** Tamamlandı; tek bir görsel veya belge kaynağının doğrulanmış yapılandırılmış temiz çıktısını CSV/XLSX artefaktına dönüştüren `source-clean-output-export` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `source-output-export-planning` ve `source-output-export-rendering` adımları worker kapsamına alındı. Senkron export endpoint'i, metin çıkarma kuralları ve CSV/XLSX biçimleri değiştirilmedi.
- **Kaynak ve format kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; input zarfındaki `dataset_id` değerini job'ın dondurulmuş kapsamıyla karşılaştırıyor, formatı yalnız `CSV/XLSX` ile sınırlandırıyor, canonical adı doğruluyor ve datasetin aynı projede hâlâ görsel ya da belge kaynak şemasına sahip olduğunu kontrol ediyor.
- **Ortak yürütme çekirdeği:** Dataseti yükleme, güvenli yapılandırılmış çıktıyı oluşturma, CSV/XLSX render etme, sabit storage ref ile export kaydı üretme, sonucu saklama ve step güncellemeleri `perform_source_clean_output_export_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Artefakt ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve kaynak metnini ya da çalışma kitabını yeniden üretmiyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp, değiştirilmiş, başka projeye ait veya desteklenmeyen kaynak şeması `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı workflow ortamında Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif kaynak çıktı adımı eklendi; süreç kaybında aynı job kimliği, dataset, format ve canonical adla devam edilebiliyor.
- **Regresyon kapsamı:** Scoped handler çözümlemesi, Redis dispatch, kalıcı retry, değiştirilmiş dataset/format kapsamının reddi, export metadata/CSV-XLSX replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `65 passed, 4 skipped`; geniş worker regresyonu `221 passed, 4 skipped`; tam backend regresyonu `474 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Aynı proje içindeki `IMAGE`, `TABLE` veya `DOCUMENT` kaynak grubunun birleşik yapılandırılmış çıktısını CSV/XLSX artefaktına dönüştüren `source-group-output-export` işini bağımsız worker'a taşımak.

### 2026-10-20 — Source Group Output Export bağımsız worker yürütmesi

- **Durum:** Tamamlandı; aynı projedeki `IMAGE`, `TABLE` veya `DOCUMENT` kaynak grubunun birleşik yapılandırılmış çıktısını CSV/XLSX artefaktına dönüştüren `source-group-output-export` işi kalıcı ortamda Redis, lease ve heartbeat kullanan bağımsız worker tarafından çalıştırılıyor.
- **Dar kapsam:** Yalnız `source-group-export-planning` ve `source-group-export-rendering` adımları worker kapsamına alındı. Senkron export endpoint'i, kaynak gruplama kuralları ve CSV/XLSX biçimleri değiştirilmedi.
- **Grup ve format kapsamı:** Worker job→project bağını kalıcı repository'den çözüyor; job'ın dataset kapsamının boş olduğunu, input zarfının yalnız canonical `source_type`, `export_type` ve `name` alanlarını taşıdığını, kaynak türünün `IMAGE/TABLE/DOCUMENT`, formatın `CSV/XLSX` olduğunu ve projenin aynı workspace altında hâlâ çözülebildiğini doğruluyor.
- **Ortak yürütme çekirdeği:** Proje kaynaklarını gruplama, boş grup koruması, CSV/XLSX render etme, sabit storage ref ile export kaydı üretme, sonucu saklama ve step güncellemeleri `perform_project_source_group_output_export_job` çekirdeğine ayrıldı. Yerel API fallback wrapper'ı mevcut HTTP ve state davranışını koruyor.
- **Idempotent recovery:** Artefakt ve export metadata'sı oluşturulduktan sonra sonuç kaydı düşerse retry sabit storage ref üzerinden mevcut export kaydını buluyor; ikinci metadata kaydı oluşturmuyor ve proje kaynak grubunu yeniden toplamıyor. Kayıtlı job sonucu varsa doğrudan yeniden kullanılıyor.
- **Hata sınıflandırması:** Kayıp veya değiştirilmiş proje/grup/format kapsamı ile boş yapılandırılmış grup `TOOL_VALIDATION_ERROR`; beklenmeyen kuyruk ve depolama altyapı hataları `WORKFLOW_TIMEOUT` olarak sınıflandırılıyor.
- **Dispatch ve retry:** İlk istek ve manuel retry kalıcı workflow ortamında Redis'e gidiyor; API prosesi kendi background task listesine iş eklemiyor. Queue hatasında retry bütçesi geri alma ve güvenli `FAILED` durumuna dönüş koruması sürüyor.
- **Recovery kapsamı:** Worker başlangıç ve stale lease taramasına iki aktif kaynak grubu export adımı eklendi; süreç kaybında aynı job kimliği, grup, format ve canonical adla devam edilebiliyor.
- **Asenkron envanter:** FastAPI üzerindeki 21 job başlangıcı yeniden tarandı. Kalıcı ortamda doğrudan `BackgroundTasks` üzerinde kalan job türü bulunmadı; mevcut `add_task` çağrıları yalnız yerel/in-memory fallback ve retry dallarında kaldı.
- **Regresyon kapsamı:** Scoped handler çözümlemesi, Redis dispatch, kalıcı retry, değiştirilmiş grup/format kapsamının reddi, boş grup koruması, export metadata/CSV-XLSX replay'i ve recovery step listesi test edildi.
- **Etkilenen dosyalar:** `backend/app/{main.py,worker/__main__.py,worker/job_processing.py}`, `backend/tests/test_export_artifacts.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `68 passed, 4 skipped`; geniş worker regresyonu `224 passed, 4 skipped`; tam backend regresyonu `477 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Tamamlanan asenkron göçü gelecekte eklenecek job'lara karşı korumak için worker step kümelerini merkezi bir registry altında toplamak; step çakışması, handler eksikliği ve recovery kapsamı için invariant testleri eklemek.

### 2026-10-20 — Durable worker registry ve kapsam invariantları

- **Durum:** Tamamlandı; bağımsız worker'a taşınan tüm job türleri ve sahip oldukları aktif workflow step'leri tek `DURABLE_STEP_GROUPS` registry'sinde toplandı.
- **Tek kaynak:** Recovery taraması için kullanılan `WORKFLOW_STEPS` ve runtime handler haritası artık aynı registry'den üretiliyor. Yeni bir job türünün yalnız bu yüzeylerden birine eklenip diğerinde unutulması engellendi.
- **Step sahipliği:** `registered_workflow_steps` boş step gruplarını, tekrarlanan job türlerini ve iki handler'ın aynı step'i sahiplenmesini worker başlatılmadan açık `ValueError` ile reddediyor. Ham import step'i de ayrı sahip olarak çakışma kontrolüne dahil edildi.
- **Handler bütünlüğü:** `build_durable_handler_map` registry'de karşılığı olmayan fazla handler'ları ve handler'ı eksik bırakılmış job türlerini fail-fast reddediyor; geçerli harita tüm `WORKFLOW_STEPS` değerlerini tam bir kez kapsıyor.
- **Recovery bütünlüğü:** Stale lease kurtarma ve queued job yeniden enqueue taraması registry'den türetilen aynı sıralı step listesiyle çalışmaya devam ediyor.
- **Regresyon kapsamı:** Gerçek registry'nin eksiksiz handler haritası üretmesi, sentetik duplicate step sahipliği, eksik/fazla handler reddi ve recovery listesinin registry ile birebir kullanımı test edildi.
- **Etkilenen dosyalar:** `backend/app/worker/__main__.py`, `backend/tests/test_workflow_durability.py`, `PROGRESS.md`.
- **Doğrulama:** Odaklı testler `35 passed, 4 skipped`; geniş worker regresyonu `227 passed, 4 skipped`; tam backend regresyonu `480 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Kapanış:** Backend asenkron dönüşümündeki 21 job başlangıcı Redis worker, lease/heartbeat, stale recovery, scoped input ve idempotent replay kapsamına alındı; merkezi registry ile bu kapsam gelecekteki değişikliklere karşı korunuyor.
- **Sonraki iş:** Backend worker step envanterini frontend job durum sunumuyla karşılaştırmak; kullanıcıya ham step kimliği gösteren eksik etiketleri tamamlamak ve kapsama testi eklemek.

### 2026-10-20 — Frontend job durum etiketi sözleşmesi

- **Durum:** Tamamlandı; backend durable worker registry'sindeki tüm aktif workflow step'lerinin kullanıcı dostu Türkçe frontend etiketi olduğu doğrulandı.
- **Tek kaynak:** Job durum etiketleri TypeScript içindeki dağınık nesneden yapılandırılmış `jobStageLabels.json` sözleşmesine taşındı; mevcut bilinen etiketlerin görünen metinleri korunuyor.
- **Kapsam koruması:** Backend invariant testi `WORKFLOW_STEPS` envanterini aynı JSON sözleşmesiyle karşılaştırıyor. Etiketsiz yeni bir durable step artık test aşamasında açıkça yakalanıyor.
- **Güvenli fallback:** Gelecekte sözleşme dışı bir step gelirse teknik worker kimliği kullanıcıya gösterilmiyor; arayüz bunun yerine genel `İşlem ilerliyor` metnini kullanıyor.
- **Frontend regresyonu:** Bilinmeyen step fallback'i ve temsilî uzun export/rapor etiketleri ayrı sunum testiyle güvenceye alındı.
- **Etkilenen dosyalar:** `frontend/src/features/jobs/{jobPresentation.ts,jobPresentation.test.ts,jobStageLabels.json}`, `backend/tests/test_workflow_durability.py`, `PROGRESS.md`.
- **Doğrulama:** Frontend `161 passed`; üretim derlemesi başarılı. Odaklı backend `23 passed, 4 skipped`; tam backend `481 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Backend `failure_code` ve `retryable` durumlarının frontend job göstergesindeki hata, yeniden deneme ve kurtarma metinleriyle kapsamını denetlemek; teknik hata kodu sızıntılarını kullanıcı dostu sunum sözleşmesiyle kapatmak.

### 2026-10-20 — Job hata ve kurtarma sunumu

- **Durum:** Tamamlandı; başarısız arka plan işlerinde teknik `failure_code` değerleri artık çekmece ayrıntısında veya iş listesinde kullanıcıya gösterilmiyor.
- **Hata sözleşmesi:** Backend'deki 15 `ErrorCode` değeri için kısa Türkçe başlık ve kurtarma adımı `jobFailureMessages.json` içinde tanımlandı. Bilinmeyen kodlar güvenli genel metne düşüyor.
- **Backend uyumu:** `RECOVERY_ACTIONS` tüm hata kodlarını kapsayacak şekilde tamamlandı; deployment gibi iç sistem terimleri kullanıcı eylemlerine çevrildi. Kapsam testi frontend eylem metinlerini backend `recovery_action` çıktısıyla birebir karşılaştırıyor.
- **Yeniden deneme açıklığı:** Hata alanı artık ne olduğunu, önerilen adımı ve aynı girdilerle yeniden denemenin uygun olup olmadığını görünür biçimde açıklıyor. Tooltip tek bilgi kaynağı olmaktan çıkarıldı.
- **Mobil erişim düzeltmesi:** Job çekmecesinin yeniden deneme butonunun alt mobil navigasyonun arkasında kalmasına neden olan katman sırası düzeltildi; drawer/backdrop navigasyonun üzerinde çalışıyor.
- **Görsel doğrulama:** Gerçek başarısız proje işiyle karanlık temada masaüstü ve `390×844` mobil görünüm kontrol edildi. Teknik kod sızıntısı, yatay taşma veya metin çakışması görülmedi; mobil eylem alanı görünür ve erişilebilir.
- **Etkilenen dosyalar:** `backend/app/core/errors.py`, `backend/tests/test_config_errors.py`, `frontend/src/App.test.tsx`, `frontend/src/features/jobs/{JobIndicator.tsx,JobIndicator.css,JobIndicator.test.tsx,jobPresentation.ts,jobPresentation.test.ts,jobFailureMessages.json}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `163 passed`; üretim derlemesi başarılı. Odaklı backend `3 passed`; tam backend `482 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Job çekmecesindeki ham checkpoint referanslarını ve süre sunumunu denetlemek; yalnız kullanıcıya anlamlı ilerleme ve kurtarma bağlamını gösterecek bir sunum sözleşmesi eklemek.

### 2026-10-20 — Job devam noktası ve zaman sunumu

- **Durum:** Tamamlandı; job çekmecesi artık iç checkpoint adreslerini veya gerçekte ölçülmeyen bir işlem süresini kullanıcıya göstermiyor.
- **Backend veri minimizasyonu:** Proje job API'sinden ham `checkpoint_ref` kaldırıldı; yalnız güvenli `has_checkpoint` boolean bilgisi döndürülüyor. Kalıcı worker'ın gerçek checkpoint referansı repository içinde recovery amacıyla korunuyor.
- **Devam bağlamı:** Checkpoint bulunan işlerde arayüz `Devam noktası · Son güvenli adım kaydedildi` mesajını gösteriyor. Checkpoint bulunmadığında satır hiç oluşturulmuyor.
- **Dürüst zaman dili:** Oluşturulma anı artık `Az önce`, `15 dk önce`, `3 sa önce`, `3 gün önce` veya eski kayıtlar için yerelleştirilmiş tarih biçiminde sunuluyor. `Geçen süre` etiketi `Oluşturuldu` olarak değiştirildi.
- **Güvenli fallback:** Eksik veya geçersiz `created_at` değeri teknik hata üretmeden `Yeni` metnine düşüyor; gelecekteki zaman damgaları negatif süre göstermiyor.
- **Görsel doğrulama:** Gerçek başarısız proje işiyle karanlık temada masaüstü çekmece kontrol edildi. `checkpoint://` veya başka iç referans görünmedi; yeni zaman başlığı ve iş satırları taşma olmadan görüntülendi.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_api.py`, `frontend/src/{App.tsx}`, `frontend/src/features/jobs/{JobIndicator.tsx,JobIndicator.test.tsx,jobApi.ts,jobApi.test.ts,jobPresentation.ts,jobPresentation.test.ts}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `164 passed`; üretim derlemesi başarılı. Odaklı backend `6 passed`; tam backend `482 passed, 15 skipped`. Ortam-koşullu PostgreSQL, Redis ve MinIO entegrasyon testleri bu turda atlandı.
- **Sonraki iş:** Job çekmecesindeki aktif iş sayısını, varsayılan seçimi ve tamamlanmış/başarısız/karar bekleyen işlerin sıralamasını denetlemek; kullanıcının önce müdahale gerektiren işi görmesini sağlamak.

### 2026-10-20 — Müdahale öncelikli job sıralaması

- **Durum:** Tamamlandı; job çekmecesinin varsayılan seçimi ve liste sırası artık backend dönüş sırasına değil kullanıcının yapması gereken eyleme göre belirleniyor.
- **Öncelik sırası:** Karar bekleyen veya duraklatılmış işler, yeniden denenebilir hatalar, diğer hatalar, çalışan işler, sıradaki işler, tamamlananlar ve iptal edilenler şeklinde sabit ve kararlı sıralama uygulanıyor.
- **Dürüst sayaçlar:** Başarısız ve karar bekleyen işler artık `aktif` veya `takipte` gibi belirsiz ifadelerle çalışan işlere karıştırılmıyor. Sayaçlar `müdahale bekliyor` ve `iş sürüyor` olarak ayrıldı.
- **Grup özeti:** Proje kaynak gruplarında müdahale bekleyen durumlar öne alındı; işlenen ve kapanmış kaynaklar ayrı anlamlarla özetleniyor. Aynı öncelikteki işlerin mevcut kronolojik sırası korunuyor.
- **Erişilebilirlik:** Çoklu iş sayacı yalnız görünür metinde kalmıyor; trigger'ın erişilebilir adı durum, müdahale sayısı ve seçili aşamayı birlikte iletiyor.
- **Görsel doğrulama:** Gerçek iki başarısız iş içeren proje karanlık temada kontrol edildi. Üst çubuk `2 iş müdahale bekliyor` metnini gösterdi; çekmece ilk hata işini seçili ve yeniden deneme eylemini erişilebilir tuttu.
- **Etkilenen dosyalar:** `frontend/src/features/jobs/{jobPresentation.ts,jobPresentation.test.ts,JobIndicator.tsx,JobIndicator.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `165 passed`; üretim derlemesi başarılı. Backend kodu değişmedi.
- **Sonraki iş:** Seçili proje job yenilemesini sabit sekiz saniyelik polling yerine iş durumu ve sekme görünürlüğüne duyarlı hale getirmek; gereksiz istekleri azaltırken aktif işlerin güncelliğini korumak.

### 2026-10-21 — Durum ve görünürlük duyarlı job yenilemesi

- **Durum:** Tamamlandı; seçili proje için tüm panelleri sekiz saniyede bir koşulsuz yenileyen sabit döngü kaldırıldı.
- **Aktif iş kapsamı:** Periyodik yenileme yalnız `QUEUED` veya `RUNNING` işi bulunan projelerde çalışıyor ve beş saniyede yalnız job listesini istiyor. Karar, hata veya terminal durumda gereksiz polling yapılmıyor.
- **Sekme görünürlüğü:** Sayfa gizlendiğinde zamanlayıcı kurulmadan bekliyor; kullanıcı sekmeye döndüğünde job durumu hemen yenileniyor ve aktif iş sürüyorsa döngü yeniden başlıyor.
- **Tamamlanma senkronu:** Aktif iş terminal duruma geçtiğinde içgörü ve karar panelleri bir kez yenileniyor; bu veriler her job kontrolünde tekrar istenmiyor.
- **Yarış güvenliği:** Mevcut bölüm bazlı request sequence koruması, sessiz ilk retry ve kullanıcı tetiklemeli yenileme davranışı korunuyor. Tek-seferlik `setTimeout` her job yanıtından sonra güncel duruma göre yeniden kuruluyor.
- **Regresyon kapsamı:** Aktif iş sürerken yalnız job endpoint'inin polling alması, tamamlanınca bağımlı panellerin tek sefer yenilenmesi, terminal durumda döngünün durması ve gizli sekmeden dönüşte anında yenileme test edildi.
- **Görsel doğrulama:** Gerçek iki başarısız işi bulunan proje karanlık temada kontrol edildi; müdahale öncelikli üst çubuk ve yenileme uyarısı korunuyor, tarayıcı konsolunda çalışma zamanı hatası bulunmuyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `167 passed`; üretim derlemesi başarılı. Backend kodu değişmedi.
- **Sonraki iş:** Job yenilemesinin ardışık ağ hatalarında sabit sessiz retry yerine kademeli backoff ve bağlantı geri geldiğinde kontrollü toparlanma davranışı eklemek.

### 2026-10-21 — Job yenileme backoff ve bağlantı toparlanması

- **Durum:** Tamamlandı; job durumu yenilemesi ardışık ağ hatalarında durmak veya sabit aralıkla yük bindirmek yerine kademeli geri çekiliyor.
- **Backoff basamakları:** İlk job yenileme hatası `1.2 sn`, devam eden hatalar sırasıyla `5 sn`, `10 sn`, `20 sn` ve en fazla `30 sn` bekleme kullanıyor. Başarılı yanıt hata sayacını sıfırlayıp normal beş saniyelik aktif iş ritmine dönüyor.
- **Uyarı davranışı:** İlk geçici hata sessiz tutuluyor; ikinci ardışık hatada mevcut `İş durumu güncel değil` kurtarma eylemi görünür oluyor. Başarılı toparlanma uyarıyı temizliyor.
- **Çevrimdışı koruması:** `navigator.onLine` çevrimdışı durumu bildirirken yeni job isteği planlanmıyor. `offline` olayı bekleyen zamanlayıcıyı iptal ediyor; `online` olayı yalnız görünür sekmede tek bir anlık yenileme başlatıyor.
- **Bölüm izolasyonu:** Job hataları kendi backoff akışına ayrıldı. İçgörü ve karar panellerinin mevcut tek seferlik sessiz retry davranışı değiştirilmedi.
- **Yarış güvenliği:** Yenileme sonuçları mevcut bölüm bazlı request sequence denetiminden geçmeye devam ediyor; eski yanıtlar backoff sayacını veya görünen işi değiştiremiyor.
- **Regresyon kapsamı:** Normal polling sonrası ilk/ikinci hata aralıkları, uyarının ikinci hatada görünmesi, çevrimdışı 30 saniyede sıfır ek istek, bağlantı dönüşünde tek yenileme, başarılı toparlanma ve normal ritme dönüş test edildi.
- **Görsel doğrulama:** Gerçek başarısız işleri bulunan proje karanlık temada kontrol edildi; müdahale sayacı ve yenileme kurtarma eylemi korunuyor, tarayıcı konsolunda çalışma zamanı hatası bulunmuyor.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `168 passed`; üretim derlemesi başarılı. Backend kodu değişmedi.
- **Sonraki iş:** Job iptal ve yeniden deneme eylemlerine çift tıklama, eşzamanlı istek ve proje değişimi sırasında güvenli işlem kilitleri eklemek.

### 2026-10-21 — Job eylemi eşzamanlılık kilitleri

- **Durum:** Tamamlandı; güvenli iptal ve yeniden deneme eylemleri hızlı çift tıklama, aynı job için eşzamanlı çağrı ve proje değişimi yarışlarına karşı korunuyor.
- **Anlık UI kilidi:** `JobIndicator`, React state yeniden çizimini beklemeden job kimliğini senkron bir `ref` kümesine alıyor. Aynı job için ikinci iptal veya retry çağrısı ilk Promise sonuçlanana kadar başlamıyor.
- **Erişilebilir bekleme durumu:** İstek sürerken ilgili buton devre dışı, eyleme özgü yükleniyor metni taşıyor ve `aria-busy=true` bildiriyor. Başarılı retry sonrasında aynı başarısız job için ikinci komut butonu tekrar sunulmıyor.
- **Hata ve yeni deneme:** Komut reddedilirse kilit `finally` içinde açılıyor, hata mesajı görünür kalıyor ve kullanıcı eylemi yeniden deneyebiliyor. Kabul edilen job `QUEUED/RUNNING` durumundan daha sonra yeniden `FAILED` olursa eski kabul durumu temizlenip retry tekrar erişilebilir oluyor.
- **Uygulama katmanı kilidi:** `App`, proje+job anahtarıyla in-flight komut Promise'ini paylaşıyor. Aynı eyleme ulaşan ikinci çağrı yeni backend isteği üretmeden mevcut sonucu bekliyor.
- **Proje değişimi:** Job göstergesi proje kimliğiyle yeniden kuruluyor; eski projenin yerel eylem durumu yeni projeye taşınmıyor. Eski komut tamamlandığında yeni projeye sonuç uygulanmıyor ve eski proje için gereksiz takip liste isteği gönderilmiyor.
- **Yenileme uyumu:** Başarılı komut yalnız seçili proje değişmediyse mevcut request-sequence korumalı job yenilemesini tetikliyor; doğrudan ve yarışa açık ikinci liste isteği kaldırıldı.
- **Regresyon kapsamı:** Pending retry/cancel için çift tıklama, `aria-busy` ve disabled durumu, hata sonrası kilit açılması, kabul sonrası butonun kaldırılması, aynı job'ın sonraki hata çevrimi ve proje değişiminde eski sonucun yalıtılması test edildi.
- **Görsel doğrulama:** Gerçek retryable hata çekmecesi karanlık temada açıldı; eylem normal durumda görünür ve etkin, bekleme niteliği kapalı, konsolda çalışma zamanı hatası yok. Kontrol sonrası çekmece önceki kapalı durumuna getirildi.
- **Etkilenen dosyalar:** `frontend/src/{App.tsx,App.test.tsx}`, `frontend/src/features/jobs/{JobIndicator.tsx,JobIndicator.test.tsx}`, `PROGRESS.md`.
- **Doğrulama:** Frontend `171 passed`; üretim derlemesi başarılı. Backend kodu değişmedi.
- **Sonraki iş:** Tam frontend/backend kapanış denetimini çalıştırmak; asenkron job akışları, karanlık tema, responsive yüzeyler ve ilerleme sözleşmelerindeki kalan tutarsızlıkları tarayıp son kapsam raporunu çıkarmak.

### 2026-10-21 — Frontend/backend kapanış denetimi

- **Durum:** Tamamlandı; planlanan asenkron altyapı, frontend dönüşümü ve koyu tema kapsamı uçtan uca denetlendi. Bu mikro adım davranış değiştirmedi; bulgular `AUDIT.md` içinde önceliklendirildi.
- **Sağlık skoru:** `15/20 — İyi`. Erişilebilirlik `2/4`, performans `4/4`, responsive `3/4`, tema `3/4`, uygulama bütünlüğü `3/4`.
- **Kritik durum:** P0 yayın engelleyici bulunmadı. Bir P1 kontrast sorunu, iki P2 erişilebilirlik açığı ve iki P3 bakım/polish maddesi kaydedildi.
- **Tarayıcı doğrulaması:** `1440×900` masaüstü ile `390×844` mobil görünüm açık ve koyu temada kontrol edildi. Yatay taşma, erişilemeyen drawer eylemi, adsız kontrol veya konsol hatası görülmedi.
- **Erişilebilirlik bulguları:** Proje özeti metinlerinden bazıları `4.5:1` kontrast eşiğinin altında; ana görünüm `h2` ile başlıyor; mobilde bazı eylem hedefleri `32-40 px` aralığında kalıyor.
- **Tasarım sistemi bulgusu:** Impeccable dedektörü üç yan vurgu çizgisini işaretledi. Yaklaşık `615` sabit hex renk kullanımı, tema tokenı dışına çıkılan yerlerde koyu tema sapması riskini büyütüyor.
- **Doğrulama:** Frontend `171 passed`; backend `482 passed, 15 skipped`; üretim derlemesi başarılı. PostgreSQL, Redis ve S3 servislerine bağlı 15 entegrasyon testi ortam koşulu nedeniyle atlandı; test hatası olarak değerlendirilmedi.
- **Rapor:** `AUDIT.md` skor kartını, kanıtları, güçlü noktaları ve önerilen mikro uygulama sırasını içeriyor.
- **Sonraki iş:** P1 proje özeti kontrastını semantik tema tokenlarıyla düzeltmek ve açık/koyu temada ölçerek doğrulamak; ardından `h1` hiyerarşisi ve `44×44 px` mobil hedefler için ayrı mikro adımlara geçmek.

### 2026-10-21 — Proje özeti tema kontrastı

- **Durum:** Tamamlandı; kapanış denetimindeki tek P1 bulgusu semantik tema tokenlarıyla giderildi.
- **Token sözleşmesi:** İş akışı ve komut açıklamaları `--color-text-secondary`, komut başlığı `--color-text-primary`, boş durum eylem başlığı `--color-action-text` rolüne taşındı. Yeni renk veya yüzeye özel alternatif palet eklenmedi.
- **Koyu tema uyumu:** `.project-command h2` seçici hatası gerçek başlık elemanı olan `h3` ile düzeltildi. Böylece tema değişimi eleman türüne bağlı yanlış eşleşmeye dayanmıyor.
- **Ölçüm:** Gerçek proje özeti üzerinde açık temada en düşük kontrast `5.36:1`, koyu temada `8.20:1` ölçüldü. Denetlenen tüm normal metinler WCAG AA `4.5:1` eşiğini geçti.
- **Görsel doğrulama:** Proje özeti iki temada kontrol edildi; hiyerarşi, renk anlamı ve düzen korundu. Tarayıcı konsolunda hata bulunmadı.
- **Geçici veri:** Görsel doğrulama için oluşturulan yerel şirket ve proje kontrol sonrasında silindi; uygulama verisinde test kaydı bırakılmadı.
- **Etkilenen dosyalar:** `frontend/src/features/projects/ProjectOverview.css`, `frontend/src/styles/dark.css`, `AUDIT.md`, `PROGRESS.md`.
- **Doğrulama:** Frontend `171 passed`; üretim derlemesi başarılı. Impeccable dedektöründe yalnız daha önce P3 olarak kaydedilen üç yan vurgu çizgisi kaldı.
- **Kalan kapsam:** `4` mikro adım. Sıra: `h1` başlık hiyerarşisi, mobil dokunma hedefleri, vurgu çizgileri ve pytest async loop scope yapılandırması.
- **Sonraki iş:** Seçili proje ana görünümünün başlık hiyerarşisini tek bir `h1` ile başlatmak ve alt bölüm seviyelerini bozmadan erişilebilirlik regresyon testi eklemek.

### 2026-10-21 — Proje özeti H1 hiyerarşisi

- **Durum:** Tamamlandı; seçili proje ana görünümü artık proje adıyla tek bir `h1` seviyesinde başlıyor.
- **Semantik yapı:** Proje özeti section'ının mevcut `aria-labelledby="project-overview-title"` bağı korundu. Ana başlık `h1`, sonraki eylem ve içerik bölümleri `h3` olarak sıralanıyor; görünümde arada anlamsız `h2` kalmadı.
- **Stil sürekliliği:** Başlığa özgü masaüstü, mobil ve koyu tema seçicileri `h1` ile güncellendi. Görsel boyut, renk ve boşluk davranışı değişmedi.
- **Regresyon testi:** Server-rendered proje özeti için tam bir `h1#project-overview-title`, toplam bir `h1` ve sıfır `h2` beklentisi eklendi.
- **Tarayıcı doğrulaması:** Gerçek proje görünümünde masaüstünde başlık `34/42 px`, `390×844` mobilde `29/37 px` ölçüldü. Her iki durumda `1 h1`, `0 h2` ve doğru label bağı bulundu; mobilde `390 px` viewport ile `390 px` document genişliği doğrulandı.
- **Geçici veri:** Görsel doğrulama için oluşturulan yerel şirket ve proje kontrol sonrasında silindi.
- **Etkilenen dosyalar:** `frontend/src/features/projects/{ProjectOverview.tsx,ProjectOverview.css,ProjectOverview.test.tsx}`, `frontend/src/styles/dark.css`, `AUDIT.md`, `PROGRESS.md`.
- **Doğrulama:** Frontend `171 passed`; üretim derlemesi başarılı; tarayıcı konsolunda hata yok. Dedektörde yalnız mevcut üç P3 vurgu çizgisi kaldı.
- **Kalan kapsam:** `3` mikro adım. Sıra: mobil dokunma hedefleri, vurgu çizgileri ve pytest async loop scope yapılandırması.
- **Sonraki iş:** Mobilde `32-40 px` kalan temel eylem hedeflerini görünür yoğunluğu bozmadan en az `44×44 px` rahatlık alanına çıkarmak.

### 2026-10-21 — Mobil dokunma hedefleri

- **Durum:** Tamamlandı; kapanış denetimindeki son P2 erişilebilirlik bulgusu mobil yüzeye özel kurallarla giderildi.
- **Üst çubuk:** Şirket seçici, proje seçici, job göstergesi, yenileme uyarısı, veri yükleme ve tema kontrolleri mobilde en az `44×44 px` hedef alanına çıkarıldı. Masaüstü ölçüleri değiştirilmedi.
- **Çekmece ve panel eylemleri:** Job çekmecesi kapatma ile iptal/retry eylemleri, şirket silme kontrolü ve mobil silme diyaloğu kapatma düğmesi `44×44 px` sözleşmesine alındı.
- **Proje özeti:** Ana `Kaynak ekle` eylemi ile `Tüm kaynakları` ve `Tüm etkinlikleri` metin eylemleri en az `44 px` yüksekliğe çıkarıldı.
- **Gerçek ölçüm:** `390×844` görünümde şirket, job, yükleme ve tema kontrolleri `44×44 px`; proje seçici `150×44 px`; proje ana eylemi ve metin eylemleri `44 px` yüksekliğinde ölçüldü. Job çekmecesi kapatma düğmesi de `44×44 px` doğrulandı.
- **Responsive güvence:** Tam dolu mobil üst çubukta belge ve viewport genişliği `390 px` kaldı; yatay taşma veya kontrol çakışması oluşmadı.
- **Geçici veri:** Gerçek job göstergesi dahil görsel doğrulama için oluşturulan yerel şirket, proje ve iş kontrol sonrasında silindi.
- **Etkilenen dosyalar:** `frontend/src/styles.css`, `frontend/src/features/jobs/JobIndicator.css`, `frontend/src/features/projects/ProjectOverview.css`, `AUDIT.md`, `PROGRESS.md`.
- **Doğrulama:** Frontend `171 passed`; üretim derlemesi başarılı; tarayıcı konsolunda hata yok. Dedektörde yalnız planlanan üç P3 vurgu çizgisi kaldı.
- **Kalan kapsam:** `2` mikro adım. Sıra: vurgu çizgileri ve pytest async loop scope yapılandırması.
- **Sonraki iş:** Üç kalın yan vurgu çizgisini durum bilgisini kaybetmeden ortak, sakin ve dedektör uyumlu bir tasarım sistemine taşımak.

### 2026-10-21 — Yan vurgu çizgileri tasarım sistemi polish'i

- **Durum:** Tamamlandı; Impeccable dedektörünün işaretlediği üç kalın sol kenar vurgusu, durum anlamını kaybetmeden daha sakin ve tutarlı yüzeylere dönüştürüldü.
- **Proje sonraki adımı:** `3-4 px` side-tab yerine bileşenin mevcut dört taraflı `1 px` kenarlığı kullanılıyor. İnceleme ve hazır durumlarının renkleri ile ikon/yüzey anlamı korunuyor.
- **Rapor bulgusu:** Sol kenar ve iç girinti kaldırıldı; bulgu başlığı önceki içerikten `1 px` semantik üst ayraçla ayrılıyor.
- **Karar seçimi:** Seçili kart artık kalın sol şerit yerine tam çevre `1 px` `--color-border-accent` outline ve `--color-surface-selection` yüzeyi kullanıyor.
- **Dedektör:** `node .agents/skills/impeccable/scripts/detect.mjs --json frontend/src` çıktısı tamamen temiz `[]` sonucu verdi.
- **Gerçek ölçüm:** Koyu temada proje komutu `1/1/1/1 px`, rapor bulgusu `1/0/0/0 px`, seçili karar kartı `1 px` tam outline olarak ölçüldü. `390x844` karar kuyruğunda belge genişliği `390 px` kaldı; yatay taşma veya konsol hatası görülmedi.
- **Geçici veri:** İki veri seti, bir doğrulanmış içgörü ve bir bekleyen karar içeren yerel doğrulama şirketi kontrol sonrasında silindi.
- **Etkilenen dosyalar:** `frontend/src/features/projects/ProjectOverview.css`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Doğrulama:** Frontend `171 passed`; üretim derlemesi başarılı (`437.90 kB` JS, gzip `119.29 kB`; `176.41 kB` CSS, gzip `27.44 kB`).
- **Kalan kapsam:** `1` mikro adım: pytest async fixture loop scope değerini açıkça sabitlemek.
- **Sonraki iş:** Backend pytest yapılandırmasına açık loop scope değeri eklemek, tam test paketini çalıştırmak ve deprecation uyarısının kalktığını doğrulamak.

### 2026-10-21 — Pytest async loop scope ve plan kapanışı

- **Durum:** Tamamlandı; kapanış denetimindeki son P3 test yapılandırması borcu giderildi ve planlanan mikro adımlar kapatıldı.
- **Açık sözleşme:** `backend/pyproject.toml` pytest ayarına `asyncio_default_fixture_loop_scope = "function"` eklendi. Böylece `pytest-asyncio` eklentisinin gelecekte değişecek varsayılanı test davranışını sessizce değiştiremiyor.
- **Kapsam seçimi:** Backend testlerinde özel event-loop kapsamı gerektiren async fixture veya test bulunmadı. En dar kapsam olan `function`, test izolasyonunu açık biçimde koruyor.
- **Doğrulama:** Repo kökünden tam backend paketi deprecation uyarısı olmadan `482 passed, 15 skipped` sonucu verdi. Atlanan 15 test PostgreSQL, Redis ve S3 servislerine bağlı koşullu entegrasyonlardır.
- **Etkilenen dosyalar:** `backend/pyproject.toml`, `AUDIT.md`, `PROGRESS.md`.
- **Kapanış skoru:** `20/20 — Tamamlandı`. Erişilebilirlik, performans, responsive, tema ve uygulama bütünlüğü alanlarının her biri `4/4`.
- **Kalan kapsam:** Planlanan mikro frontend, backend asenkron yapı ve gece modu dönüşümünde açık adım kalmadı.

### 2026-10-21 — Servisli entegrasyon profili ve imaj sözleşmesi

- **Durum:** Tamamlandı; host paketinde ortam koşulu nedeniyle atlanan PostgreSQL, Redis ve S3-compatible storage testleri gerçek Docker Compose servisleriyle çalıştırıldı.
- **İlk koşu bulgusu:** `db-test` profilinde worker aşama etiketi testi, frontend JSON sözleşmesi backend imajına alınmadığı için başarısız oldu. Aynı koşu, imajda `pytest-asyncio` bulunmadığından loop-scope ayarını bilinmeyen seçenek olarak uyardı.
- **İmaj sözleşmesi:** Backend Docker imajına yalnız `jobStageLabels.json` ortak sözleşmesi eklendi. Worker registry ile kullanıcıya gösterilen aşama etiketlerinin tamlığı artık gerçek container içinde de doğrulanıyor.
- **Test bağımlılığı:** `pytest-asyncio==1.2.0` container gereksinimlerine eklendi; host ve imaj pytest yapılandırması aynı eklentiyi kullanıyor.
- **Doğrulama:** Host backend regresyonu `482 passed, 15 skipped`; PostgreSQL 16, Redis 7 ve MinIO kullanan Compose `db-test` profili `83 passed` sonucu verdi. Pytest-asyncio yapılandırma uyarısı bulunmuyor.
- **Üçüncü taraf notu:** Compose çıktısında Starlette 0.41.3'ün AnyIO `BlockingPortal` alias'ına ilişkin tek deprecation uyarısı kaldı; uygulama davranışını veya test sonucunu etkilemiyor.
- **Temizlik:** Doğrulama sonrasında Compose container'ları ve proje ağı kapatıldı; kalıcı volume'lar silinmedi.
- **Etkilenen dosyalar:** `backend/Dockerfile`, `requirements.txt`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Açık uygulama veya entegrasyon mikro adımı kalmadı; servisli profil CI yayın kapısında korunmalı.

### 2026-10-23 — Starlette ve AnyIO test-runtime uyumu

- **Durum:** Tamamlandı; servisli test profilinde görülen Starlette `BlockingPortal` alias deprecation uyarısının serbest çözümlenen AnyIO sürümünden kaynaklandığı yalıtıldı.
- **Deterministik bağımlılık:** Container gereksinimlerine, Starlette 0.41.3'ün desteklediği `<5` aralığında ve yerel uyarısız ortamla aynı olan `anyio==4.12.1` eklendi.
- **Doğrulama:** Host backend paketi `482 passed, 15 skipped`; `pip check` sonucu kırık bağımlılık yok. `Starlette 0.41.3 + AnyIO 4.12.1` doğrudan importu `DeprecationWarning` hata modunda başarıyla tamamlandı.
- **Servisli kanıt:** Önceki Compose koşusu işlevsel olarak `83 passed` verdi. Sabitleme sonrası ikinci Compose koşusu Docker istemcisi açıkken daemon ayağa kalkmadığı için bu makinede tekrarlanamadı; uygulama veya test hatası oluşmadı.
- **Etkilenen dosyalar:** `requirements.txt`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** CI/daemon erişilebilir olduğunda aynı `db-test` komutu, uyarısız container çıktısını yeniden belgelemek için çalıştırılmalı.

### 2026-10-23 — Container paketleme sözleşmesi regresyonu

- **Durum:** Tamamlandı; Docker daemon kapalı olduğunda dahi kritik test-runtime ve çapraz frontend/backend paketleme sözleşmeleri host regresyonunda doğrulanıyor.
- **Bağımlılık koruması:** `pytest-asyncio==1.2.0` ve `anyio==4.12.1` pinlerinin `requirements.txt` içinde kalmasını zorunlu kılan test eklendi.
- **Ortak sözleşme koruması:** Backend Dockerfile'ın `jobStageLabels.json` dosyasını dayanıklılık testinin beklediği container yoluna kopyalaması testle güvenceye alındı.
- **Doğrulama:** Odaklı paketleme sözleşmesi `3 passed`; tam backend paketi `484 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Ortam notu:** Docker istemcisi erişilebilir olsa da daemon kapalı olduğu için servisli profil bu turda yeniden koşturulamadı. Son başarılı servisli kanıt `83 passed` olarak geçerli.
- **Kalan kapsam:** Daemon erişilebilir olduğunda uyarısız Compose tekrarını belgelemek dışında kod değişikliği gerektiren açık madde yok.

### 2026-10-23 — Üretim ve test Docker hedeflerinin ayrılması

- **Durum:** Tamamlandı; API, worker ve migrate imajlarından pytest araçları ile frontend test sözleşmesi çıkarıldı, yalnız `db-test` için ayrı Docker hedefinde tutuldu.
- **Çok aşamalı imaj:** `runtime-base` ortak uygulama bağımlılıklarını ve backend kodunu kuruyor. `test` hedefi pytest bağımlılıklarını ve `jobStageLabels.json` sözleşmesini ekliyor; varsayılan son `runtime` hedefi bunları içermiyor.
- **Bağımlılık ayrımı:** `pytest==8.3.4` ve `pytest-asyncio==1.2.0` yeni `backend/requirements-test.txt` dosyasına taşındı. `anyio==4.12.1` uygulamanın gerçek asenkron runtime bağımlılığı olarak ana gereksinimlerde kaldı.
- **Compose sözleşmesi:** Yalnız `db-test` servisi `target: test` kullanıyor. API, worker ve migrate varsayılan runtime hedefini kullanmaya devam ediyor.
- **Regresyon koruması:** Host testleri test bağımlılıklarının runtime listesinden çıkmış olmasını, iki Docker hedefini, ortak UI sözleşmesi kopyasını ve Compose test hedefini doğruluyor.
- **Dokümantasyon:** Yerel test kurulumu runtime ve test gereksinimlerini birlikte yükleyecek şekilde README'de açıklandı.
- **Doğrulama:** Paketleme sözleşmesi `3 passed`; tam backend `484 passed, 15 skipped`; `docker compose --profile test config --quiet` başarılı; çözümlenmiş Compose çıktısında `db-test.build.target=test`; `pip check` temiz.
- **Etkilenen dosyalar:** `backend/Dockerfile`, `backend/requirements-test.txt`, `requirements.txt`, `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda runtime ve test imajlarının gerçek build boyutu/içeriği ile servisli `83` test yeniden doğrulanmalı.

### 2026-10-23 — Üretim backend imajı içerik minimizasyonu

- **Durum:** Tamamlandı; ortak runtime katmanından testler, pytest yapılandırması, dokümantasyon ve altyapı denetim dosyaları çıkarıldı.
- **Üretim içeriği:** `runtime-base` artık yalnız `backend/app` ve migration keşfinin beklediği `backend/migrations` dizinlerini kopyalıyor. API, worker ve migrate aynı minimal `runtime` hedefini kullanıyor.
- **Test içeriği:** Test paketi, pytest ayarları, runbook/infra belgeleri, Docker/Compose sözleşmeleri ve `jobStageLabels.json` ile `jobFailureMessages.json` yalnız `test` hedefinde açıkça paketleniyor.
- **Regresyon koruması:** Paketleme testi üretim katmanında geniş `COPY backend /app` kullanımını reddediyor; runtime'ın uygulama ve migration dosyalarını, test hedefinin ihtiyaç duyduğu sözleşmeleri taşıdığını doğruluyor.
- **Doğrulama:** Odaklı paketleme testi `3 passed`; tam backend paketi `484 passed, 15 skipped`; `docker compose --env-file .env.example --profile test config --quiet` başarılı.
- **Ortam notu:** Docker daemon kapalı olduğu için gerçek runtime/test image build ve boyut karşılaştırması bu turda çalıştırılamadı. Daemon erişimi geldiğinde kod değişikliği olmadan yeniden doğrulanabilir.
- **Etkilenen dosyalar:** `backend/Dockerfile`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Gerçek image build/inspect ve servisli `83` testin yeniden çalıştırılması dışında kod değişikliği gerektiren açık madde yok.

### 2026-10-23 — Docker build context güvenliği ve küçültme

- **Durum:** Tamamlandı; ortak Docker build context için kök `.dockerignore` eklendi.
- **Gizli veri sınırı:** Kök ve alt dizinlerdeki `.env` ile `.env.*` dosyaları daemon'a gönderilmeden dışlanıyor.
- **Performans:** `frontend/node_modules`, frontend derleme çıktısı, Graphify çıktıları, pytest/Python önbellekleri, yerel test artefaktları ve araç klasörleri build context dışında. Mevcut çalışma alanında ölçülen dışlama `156.7 MiB`.
- **Geleceğe dayanıklılık:** `backend` veya `frontend` bütünüyle engellenmedi; yeni gerçek kaynak dosyaları build'e doğal olarak dahil olmaya devam edecek.
- **Regresyon koruması:** Paketleme testi kritik gizli dosya ve üretilmiş içerik desenlerini, ayrıca kaynak köklerinin yanlışlıkla dışlanmadığını doğruluyor.
- **Doğrulama:** Odaklı paketleme testi `4 passed`; tam backend paketi `485 passed, 15 skipped`; Compose profil çözümlemesi başarılı.
- **Etkilenen dosyalar:** `.dockerignore`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Import ikincil hata gözlemlenebilirliği

- **Durum:** Tamamlandı; import işinin hata sonucunu object storage'a yazma girişimi de başarısız olduğunda oluşan sessiz operasyonel kör nokta kaldırıldı.
- **İki yürütme yolu:** Yerel API `BackgroundTasks` fallback'i ve kalıcı worker aynı `import_result_persistence_failed` uyarısını üretiyor.
- **Gizlilik sınırı:** Log kaydı yalnız `workspace_id`, `job_id` ve exception sınıfını içeriyor. Asıl import hata metni ile ikincil depolama hata metni loglanmıyor.
- **Davranış sürekliliği:** Asıl import hatası worker'a yeniden fırlatılmaya ve job'ı `FAILED` durumuna taşımaya devam ediyor; retry/checkpoint akışı değişmedi.
- **Regresyon koruması:** Worker ve API fallback testleri yapılandırılmış alanları, asıl hatanın korunmasını ve hassas hata metinlerinin loga girmemesini doğruluyor.
- **Doğrulama:** Odaklı import testleri `16 passed`; tam backend paketi `486 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/worker/import_processing.py`, `backend/tests/test_import_processing.py`, `backend/tests/test_import_background_retry.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Ortak worker hata ve lease sinyalleri

- **Durum:** Tamamlandı; tüm dayanıklı job türlerini çalıştıran ortak runner'daki iki sessiz operasyonel hata yolu görünür hale getirildi.
- **Handler hatası:** Sınıflandırılmamış handler exception'ı job'ı mevcut `WORKFLOW_TIMEOUT` koduyla `FAILED` durumuna taşımaya devam ederken `workflow_handler_failed` uyarısı üretiyor.
- **Lease hatası:** Arka plan lease yenileme exception'ı handler'ı kesmeden `workflow_lease_renewal_failed` uyarısı üretiyor; stale recovery veya olası tekrar yürütme riski artık izlenebilir.
- **Gizlilik sınırı:** Loglar yalnız job kimliği, worker kimliği, sınıflandırılmış hata kodu ve exception türünü içeriyor. Ham exception mesajları kaydedilmiyor.
- **Regresyon koruması:** Testler state/failure-code davranışını, yapılandırılmış alanları ve örnek iç hata ile Redis bağlantı metinlerinin loglara sızmadığını doğruluyor.
- **Doğrulama:** Workflow dayanıklılık paketi `24 passed, 4 skipped`; tam backend paketi `487 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/worker/runner.py`, `backend/tests/test_workflow_durability.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Redis dequeue kesintisi dayanıklılığı

- **Durum:** Tamamlandı; geçici Redis `dequeue` exception'ı artık dayanıklı worker prosesini sonlandırmıyor.
- **Retry davranışı:** Runner kuyruk erişim hatasını o poll turu için boş sonuç olarak döndürüyor. Mevcut `TRUVEN_WORKER_POLL_SECONDS` uykusu kontrollü yeniden denemeyi sağlıyor.
- **Log sınırlama:** Aynı kesinti boyunca yalnız ilk `workflow_queue_dequeue_failed` uyarısı yazılıyor; başarılı ilk poll'da tek `workflow_queue_recovered` olayı üretiliyor.
- **Gizlilik sınırı:** Uyarıda yalnız exception türü bulunuyor; Redis URL'si, kimlik bilgisi veya ham bağlantı mesajı loglanmıyor.
- **Regresyon koruması:** Test iki ardışık kesintide prosesin yaşamaya devam ettiğini, tek uyarı üretildiğini, recovery olayını ve hassas bağlantı metninin loga girmediğini doğruluyor.
- **Doğrulama:** Workflow dayanıklılık paketi `25 passed, 4 skipped`; tam backend paketi `488 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/worker/runner.py`, `backend/tests/test_workflow_durability.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Dequeue/claim arası job kaybı telafisi

- **Durum:** Tamamlandı; Redis'ten job ID alındıktan sonra PostgreSQL lease claim işleminin hata verdiği kritik kayıp penceresi kapatıldı.
- **Telafi:** Claim exception'ında job ID Redis'in atomik dedup enqueue sözleşmesiyle yeniden kuyruğa veriliyor ve handler çalıştırılmıyor.
- **Çift yürütme koruması:** Claim veritabanında commit olmuş fakat yanıt kaybolmuşsa sonraki claim yalnız `None` döner; aynı job ikinci kez handler'a girmez. Commit olmamışsa job tekrar tüketilebilir durumda kalır.
- **İkincil arıza:** Yeniden enqueue da başarısız olursa worker prosesi sonlanmıyor. `QUEUED` job periyodik recovery tarafından yeniden keşfedilebilir durumda kalıyor.
- **Gözlemlenebilirlik:** Claim ve requeue hataları job/worker kimliği ile ayrı güvenli olaylar üretir; PostgreSQL veya Redis hata metinleri loglanmaz.
- **Doğrulama:** Workflow dayanıklılık paketi `27 passed, 4 skipped`; tam backend paketi `490 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/worker/runner.py`, `backend/tests/test_workflow_durability.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Worker recovery taraması dayanıklılığı

- **Durum:** Tamamlandı; başlangıçta veya periyodik çalışmada recovery taramasının PostgreSQL/Redis exception'ı nedeniyle worker prosesini sonlandırması engellendi.
- **Sonuç sözleşmesi:** `enqueue_recoverable_jobs` başarılı tam taramada `True`, yarıda kalan taramada `False` döndürüyor; exception proses sınırının dışına çıkmıyor.
- **Güvenli tekrar:** Stale-state recovery koşullu state geçişi, Redis enqueue ise atomik set tabanlı dedup kullanıyor. Yarıda kalan taramanın bir sonraki recovery aralığında baştan çalışması güvenli.
- **Gözlemlenebilirlik:** `workflow_recovery_sweep_failed` olayı başarısız workflow aşamasını ve exception türünü içeriyor; veritabanı veya Redis bağlantı metni loglanmıyor.
- **Regresyon koruması:** Testler başarılı tam taramayı, DB recovery hatasını ve Redis enqueue hatasını ayrı ayrı doğruluyor.
- **Doğrulama:** Workflow dayanıklılık paketi `29 passed, 4 skipped`; tam backend paketi `492 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/worker/__main__.py`, `backend/tests/test_workflow_durability.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Worker sonuç state'i kalıcılık sınırı

- **Durum:** Tamamlandı; handler sonrasında `COMPLETED` veya hata sonrasında `FAILED` state yazımının PostgreSQL exception'ıyla worker prosesini düşürmesi engellendi.
- **Başarı yolu:** Handler tamamlanır fakat completion transition yazılamazsa runner güvenli uyarı üretip `None` döndürüyor. Job `RUNNING` lease'i dolunca stale recovery tarafından yeniden ele alınıyor.
- **Hata yolu:** Sınıflandırılmış veya beklenmeyen handler hatasından sonra failure state yazılamazsa aynı lease recovery davranışı korunuyor.
- **Tekrar güvenliği:** İş akışlarının mevcut object-storage checkpoint'leri, job tabanlı idempotency anahtarları ve dedup kayıtları yeniden yürütmede kalıcı çıktının çoğaltılmasını önlüyor.
- **Gizlilik sınırı:** Completion/failure persistence olayları job kimliği, sınıflandırılmış hata kodu ve exception türüyle sınırlı; handler ve PostgreSQL hata metinleri loglanmıyor.
- **Doğrulama:** Workflow dayanıklılık paketi `31 passed, 4 skipped`; tam backend paketi `494 passed, 15 skipped`.
- **Etkilenen dosyalar:** `backend/app/worker/runner.py`, `backend/tests/test_workflow_durability.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** Docker daemon erişilebilir olduğunda gerçek image build/inspect ve servisli `83` test tekrar çalıştırılmalı.

### 2026-10-23 — Gerçek Docker imajı ve servisli entegrasyon kapanışı

- **Durum:** Tamamlandı; ortam erişimine bağlı kalan son iki doğrulama gerçek Docker daemon üzerinde başarıyla çalıştırıldı.
- **Runtime build:** `runtime` hedefi gerçek image olarak derlendi. Build context `344.11 kB`, image boyutu `160.6 MiB`. İmajda `/app/app` ve `/app/migrations` mevcut; pytest, testler, docs, infra ve frontend sözleşmeleri bulunmuyor.
- **Test build:** `test` hedefi gerçek image olarak derlendi. Build context `819.68 kB`, image boyutu `161.8 MiB`. Pytest, backend testleri, docs/infra ve iki frontend job sözleşmesi mevcut.
- **Bağımlılık bütünlüğü:** Runtime ve test imajlarının ikisinde de `python -m pip check` sonucu `No broken requirements found`.
- **Servisli entegrasyon:** PostgreSQL, Redis ve MinIO ile güncel Compose `db-test` seçkisi `92 passed` verdi. Starlette/AnyIO veya pytest-asyncio deprecation uyarısı oluşmadı.
- **Temizlik:** Test container'ları ve Compose ağı kapatıldı; doğrulama için oluşturulan geçici runtime/test image etiketleri silindi. Kalıcı volume'lar silinmedi.
- **Etkilenen dosyalar:** `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; planlanan frontend dönüşümü, koyu tema, asenkron worker dayanıklılığı, container paketleme ve servisli doğrulama tamamlandı.

### 2026-10-23 — Production backend non-root çalışma sınırı

- **Durum:** Tamamlandı; API, worker ve migrate için kullanılan varsayılan `runtime` hedefi artık sabit UID/GID `10001:10001` ile root olmadan çalışıyor.
- **Hedef ayrımı:** Kullanıcı ve grup ortak `runtime-base` katmanında oluşturuluyor; `USER 10001:10001` yalnız son production hedefinde etkinleştiriliyor. Pytest kurulumu yapan `test` hedefi root davranışını koruyor.
- **Dosya sistemi kanıtı:** Gerçek runtime container'ında UID/GID `10001`, sistem geçici dizini yazılabilir, `/app` uygulama kullanıcısına yazılamaz ve `/app/migrations` okunabilir bulundu. Uygulamanın yerel geçici PDF işlemleri sistem temp dizinini, kalıcı çıktıları object storage'ı kullanıyor.
- **Regresyon koruması:** Paketleme testi sabit kullanıcı/grup oluşturmayı, production hedefindeki `USER` direktifini ve test hedefinde erken kullanıcı geçişi yapılmamasını doğruluyor.
- **Doğrulama:** Hedef paketleme testleri `5 passed`; tam host backend paketi `495 passed, 15 skipped`. Gerçek runtime image build'i `160.6 MiB`, `pip check` temiz. Non-root migrate ile PostgreSQL, Redis ve MinIO kullanan Compose seçkisi uyarısız `92 passed` verdi.
- **Temizlik:** Compose container'ları ve ağı kapatıldı; geçici `truven-backend:nonroot-check` etiketi silindi. Kalıcı volume'lar korunuyor.
- **Etkilenen dosyalar:** `backend/Dockerfile`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; production container yetki sınırı gerçek servislerle doğrulandı.

### 2026-10-23 — Production backend ayrıcalık yükseltme engeli

- **Durum:** Tamamlandı; `migrate`, `api` ve `worker` Compose servislerine `no-new-privileges:true` güvenlik seçeneği eklendi.
- **Kapsam sınırı:** Değişiklik yalnız production backend proseslerine uygulandı. PostgreSQL, Redis, MinIO, web ve root test kurulumu bu bağımsız mikro adımda değiştirilmedi.
- **Regresyon koruması:** Host testi üç servis bloğunu üst seviye Compose sınırlarıyla ayrıştırıyor ve güvenlik seçeneğinin her birinde bulunduğunu doğruluyor. `docker compose ... config --quiet` yapılandırmayı geçerli kabul etti.
- **Canlı kanıt:** Docker metadata'sı migrate, API ve worker için `user=10001:10001` ve `security=["no-new-privileges:true"]` gösterdi. Migration `exit=0`; API healthy, worker running durumuna geldi. Container içi `/ready` isteği `{"status":"ready","service":"truven-api"}` döndürdü.
- **Doğrulama:** Hedef paketleme paketi `6 passed`; tam host backend paketi `496 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korunuyor.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu güvenlik mikro adımı tamamlandı.

### 2026-10-23 — Production backend Linux capability sınırı

- **Durum:** Tamamlandı; `migrate`, `api` ve `worker` Compose servislerinin varsayılan Linux capability seti `cap_drop: ALL` ile tamamen kaldırıldı.
- **Gereksinim denetimi:** API ayrıcalıksız `8000` portunu kullanıyor; migration ve worker kullanıcı/grup değiştirmiyor, ownership veya mount işlemi yapmıyor ve raw socket açmıyor. PDF/OCR alt prosesleri normal kullanıcıyla sistem geçici dizininde çalışıyor.
- **Regresyon koruması:** Mevcut production servis güvenlik testi üç servis bloğunda hem `cap_drop: ALL` hem `no-new-privileges:true` sözleşmesini doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Canlı kanıt:** Docker metadata'sı üç container için `cap_drop=["ALL"]`, `user=10001:10001` ve `security=["no-new-privileges:true"]` gösterdi. Migration `exit=0`; API healthy ve worker running durumuna geldi.
- **İşlev kanıtı:** Capability'siz worker içinde `pdftoppm -v` ve `tesseract --version` başarıyla çalıştı. API container'ı `/ready` isteğine `{"status":"ready","service":"truven-api"}` yanıtını verdi.
- **Doğrulama:** Hedef paketleme paketi `6 passed`; tam host backend paketi `496 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu capability sertleştirme mikro adımı tamamlandı.

### 2026-10-23 — Production backend salt okunur filesystem sınırı

- **Durum:** Tamamlandı; `migrate`, `api` ve `worker` Compose servisleri `read_only: true` ile salt okunur root filesystem üzerinde çalışıyor.
- **Yazılabilir alan:** Uygulamanın tek yerel yazma gereksinimi olan `/tmp`, `rw,noexec,nosuid,nodev` seçenekleriyle geçici tmpfs olarak bağlandı. Kalıcı veriler PostgreSQL ve S3-compatible object storage üzerinde kalıyor.
- **Kod denetimi:** Migration yalnız SQL dosyalarını okuyor; DuckDB `:memory:` kullanıyor; CSV/XLSX/export işlemleri bellekte byte üretiyor. Yerel dosya oluşturan tek production yolu PDF OCR için kullanılan `TemporaryDirectory`.
- **Regresyon koruması:** Production servis güvenlik testi üç servis bloğunda `read_only: true`, güvenli `/tmp` tmpfs, `cap_drop: ALL` ve `no-new-privileges:true` sözleşmelerinin tamamını doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Canlı kanıt:** Docker metadata'sı üç serviste `ReadonlyRootfs=true` ve `/tmp=rw,noexec,nosuid,nodev` gösterdi. Migration `exit=0`; API healthy ve worker running durumuna geldi. Worker'da `/tmp` yazımı başarılı, `/app` yazımı reddedildi.
- **İşlev kanıtı:** Worker içinde üretilen metinsiz tek sayfalı PDF, gerçek `pdftoppm` ve Tesseract geçici-dosya akışından geçerek bir sayfa sonucu verdi. API `/ready` yanıtı başarılıydı.
- **Doğrulama:** Hedef paketleme paketi `6 passed`; tam host backend paketi `496 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu filesystem sertleştirme mikro adımı tamamlandı.

### 2026-10-23 — Production container init ve sinyal iletimi

- **Durum:** Tamamlandı; `migrate`, `api` ve `worker` Compose servislerinde `init: true` etkinleştirildi.
- **Süreç sınırı:** Docker'ın minimal init prosesi container içinde PID 1 olarak sinyalleri uygulama prosesine iletiyor ve orphan child prosesleri topluyor. Bu özellikle `pdftoppm` ve Tesseract alt prosesleri çalıştıran worker için süreç tablosu dayanıklılığı sağlıyor.
- **Regresyon koruması:** Production servis güvenlik testi üç servis bloğunda `init: true` sözleşmesini önceki non-root, capability, privilege ve read-only filesystem sınırlarıyla birlikte doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Canlı kanıt:** Docker metadata'sı üç serviste `Init=true` gösterdi. Worker süreç ağacında `/sbin/docker-init -- python -m app.worker` PID 1 ve Python worker onun child'ı olarak gözlendi. Migration `exit=0`; API healthy ve worker running durumuna geldi.
- **Sinyal kanıtı:** Compose stop sinyali init üzerinden worker'a iletildi; worker OOM olmadan `exit=143` ile kapandı. Yarım kalan iş güvenliği mevcut lease süresi ve stale recovery mekanizmasıyla korunuyor.
- **Doğrulama:** API `/ready` yanıtı başarılıydı; hedef paketleme paketi `6 passed`; tam host backend paketi `496 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Worker'ın SIGTERM aldığında yeni iş çekmeyi bırakıp yürüyen işi belirli bir süre tamamlamasına izin veren cooperative shutdown davranışı.

### 2026-10-23 — Worker cooperative shutdown

- **Durum:** Tamamlandı; durable worker SIGTERM ve SIGINT sinyallerinde yeni iş çekmeyi bırakıyor, yürüyen senkron handler'ın dönmesini bekliyor ve sonra temiz biçimde kapanıyor.
- **Döngü ayrımı:** Polling davranışı test edilebilir `run_worker_loop` fonksiyonuna taşındı. Ortak stop event'i sinyal geldiğinde işaretleniyor; dequeue öncesi tekrar kontrol ediliyor ve boş bekleyiş `Event.wait()` ile anında kesilebiliyor.
- **Yürüyen iş güvenliği:** Sinyal handler yürüyen işi kesmiyor. Handler tamamlandıktan ve terminal state yazıldıktan sonra döngü yeni queue mesajı almadan çıkıyor. Süre aşımında mevcut lease heartbeat/stale recovery mekanizması güvenlik ağı olmaya devam ediyor.
- **Kapanış bütçesi:** Worker Compose servisine `stop_grace_period: 2m` eklendi. Gerçek container metadata'sı `stop_timeout=120` değerini doğruladı.
- **Regresyon koruması:** Testler SIGTERM/SIGINT handler kayıtlarını, aktif iş sırasında stop event'i gelince yalnız tek dequeue yapılmasını ve boş polling bekleyişinin kesilebilir olmasını ayrı ayrı doğruluyor. Runtime sözleşmesi worker grace süresini de denetliyor.
- **Canlı kanıt:** Gerçek worker `Truven durable worker started` sonrasında normal Compose stop ile `Truven durable worker stopped` kaydını yazdı; `OOMKilled=false` ve `exit=0` ile kapandı. API aynı sırada healthy kaldı, migration `exit=0` tamamlandı.
- **Doğrulama:** Workflow dayanıklılık paketi `34 passed, 4 skipped`; runtime paketi `6 passed`; tam host backend paketi `499 passed, 15 skipped`; PostgreSQL, Redis ve MinIO kullanan Compose seçkisi `95 passed`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `backend/app/worker/__main__.py`, `docker-compose.yml`, `backend/tests/test_workflow_durability.py`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; cooperative shutdown mikro adımı tamamlandı.

### 2026-10-23 — Production backend PID sınırı

- **Durum:** Tamamlandı; `migrate`, `api` ve `worker` container'larına process/thread exhaustion riskini sınırlayan cgroup PID bütçesi eklendi.
- **Varsayılan ve ayar:** `TRUVEN_BACKEND_PIDS_LIMIT` varsayılan olarak `256`; `.env.example` üzerinden görünür ve deployment ortamında değiştirilebilir. Compose üç production backend servisinde aynı değeri kullanıyor.
- **Kapasite gerekçesi:** API tek Uvicorn prosesi ve bounded threadpool kullanıyor. Worker aynı anda tek durable iş, bir lease-renewal thread'i ve sıralı PDF/OCR child prosesleri çalıştırıyor. Migration tek prosesli. `256`, mevcut eşzamanlılığın üstünde geniş pay bırakırken sınırsız process üretimini engelliyor.
- **Regresyon koruması:** Production servis güvenlik testi üç servis bloğunda yapılandırılabilir `pids_limit` sözleşmesini önceki init, capability, privilege ve filesystem sınırlarıyla birlikte doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Canlı kanıt:** Docker metadata'sı migrate, API ve worker için `pids_limit=256` gösterdi. Çalışan API ve worker içinde `/sys/fs/cgroup/pids.max` değeri doğrudan `256` okundu. Migration `exit=0`; API healthy ve worker running durumuna geldi.
- **İşlev kanıtı:** PID sınırı altındaki worker gerçek `pdftoppm` ve Tesseract akışıyla metinsiz tek sayfalı PDF'yi işledi; API `/ready` yanıtı başarılıydı.
- **Doğrulama:** Runtime paketi `6 passed`; tam host backend paketi `499 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `.env.example`, `backend/tests/test_runtime_dependencies.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu PID kaynak sınırı mikro adımı tamamlandı.

### 2026-10-23 — Local Compose loopback port sınırı

- **Durum:** Tamamlandı; API, web ve MinIO console host yayınları varsayılan olarak yalnız `127.0.0.1` arayüzüne bağlanıyor.
- **İç ağ ayrımı:** PostgreSQL ve Redis hosta port yayınlamıyor. Worker, migration ve API'nin PostgreSQL/Redis/MinIO API iletişimi Compose iç ağı üzerinden sürüyor; loopback değişikliği servisler arası trafiği etkilemiyor.
- **Yapılandırılabilirlik:** `TRUVEN_BIND_HOST` varsayılanı `127.0.0.1`. `TRUVEN_API_PORT`, `TRUVEN_WEB_PORT` ve `TRUVEN_MINIO_CONSOLE_PORT` mevcut `8000`, `5173`, `9001` değerlerini koruyor ve yerel port çakışmalarında değiştirilebiliyor.
- **Yakalanan ortam durumu:** İlk canlı başlangıçta kullanıcıya ait Python prosesi `127.0.0.1:8000` portunu kullanıyordu. Prosese dokunulmadı; port değişkenleri eklenerek doğrulama geçici `18000`, `15173`, `19001` portlarında tekrarlandı.
- **Canlı kanıt:** Docker metadata'sı API için `HostIp=127.0.0.1, HostPort=18000`, web için `127.0.0.1:15173`, MinIO console için `127.0.0.1:19001` gösterdi. PostgreSQL/Redis host portu yoktu. API `/ready` yanıtı başarılıydı; Nginx web kökü içerik sundu.
- **Regresyon koruması:** Runtime testi üç loopback port ifadesini, `.env.example` varsayılanlarını ve eski tüm-arayüz kısa port biçimlerinin bulunmadığını doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Doğrulama:** Runtime paketi `7 passed`; tam host backend paketi `500 passed, 15 skipped`.
- **Temizlik:** Başarısız ilk başlangıcın kısmi container'ları ve alternatif portlu doğrulama stack'i kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `.env.example`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu local ağ yüzeyi mikro adımı tamamlandı.

### 2026-10-23 — Compose edge/backend ağ izolasyonu

- **Durum:** Tamamlandı; local Compose tek paylaşımlı ağ yerine `edge` ve `backend` ağlarına ayrıldı.
- **En az yetki topolojisi:** Web yalnız `edge`; worker, migrate, db-test, PostgreSQL, Redis ve MinIO yalnız `backend`; API iki ağda yer alıyor. Böylece web proxy API'ye erişirken veri ve queue servislerine doğrudan ağ yolu taşımıyor.
- **Regresyon koruması:** Runtime testi her servisin beklenen ağ üyeliğini, web'in backend ağına katılmadığını ve veri servislerinin edge ağına katılmadığını doğruluyor. Compose yapılandırma doğrulaması geçti.
- **Canlı üyelik kanıtı:** Docker metadata'sında web yalnız `truven_edge`, API `truven_edge + truven_backend`, worker/migrate/PostgreSQL/Redis/MinIO yalnız `truven_backend` üzerinde görüldü.
- **Erişim kanıtı:** Web container'ı `api` adını çözebildi; `postgres`, `redis` ve `minio` adlarını çözemedi. Nginx üzerinden `/api/dashboard` isteği `{"datasets":[],"jobs":[]}` yanıtını verdi.
- **Servisli test:** `db-test` backend ağı üzerinden PostgreSQL, Redis ve MinIO'ya erişti; güncel Compose seçkisi `95 passed` verdi.
- **Doğrulama:** Runtime paketi `8 passed`; tam host backend paketi `501 passed, 15 skipped`; servisli profil `95 passed`.
- **Temizlik:** Doğrulama container'ları ile `truven_edge` ve `truven_backend` ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; bu servisler arası ağ izolasyonu mikro adımı tamamlandı.

### 2026-10-24 — Worker çöküşü sonrası otomatik yeniden başlatma

- **Durum:** Tamamlandı; yalnız durable worker servisine `restart: unless-stopped` politikası eklendi.
- **Beklenmeyen çıkış:** Container içindeki Python worker prosesine `SIGKILL` verildi. Docker aynı container'ı otomatik yeniden başlattı; metadata `RestartCount=1`, `status=running` ve `OOMKilled=false` gösterdi.
- **Bilinçli durdurma:** Ardından `docker compose stop worker` temiz cooperative shutdown kaydı üretti. Worker `exit=0` ile kapalı kaldı ve restart sayacı artmadı; bakım işlemleri restart döngüsü oluşturmuyor.
- **İş güvenliği:** Mevcut lease/heartbeat, Redis deduplication, idempotent handler ve startup stale-recovery sözleşmeleri yeniden başlayan worker'ın yarım kalan işi güvenli biçimde devralmasını sürdürüyor.
- **Kapsam sınırı:** Restart politikası API, migration ve db-test servislerine uygulanmadı; runtime testi worker'a özel sözleşmeyi doğruluyor.
- **Doğrulama:** Runtime paketi `8 passed`; Compose config doğrulaması başarılı; tam host backend paketi `501 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; worker crash-restart mikro adımı tamamlandı.

### 2026-10-24 — API çöküşü sonrası otomatik yeniden başlatma

- **Durum:** Tamamlandı; stateless API servisine `restart: unless-stopped` politikası eklendi. Worker politikası korundu; migration ve db-test tek seferlik kaldı.
- **Dayanıklı sınır:** Production Compose API'si şirket/proje, veri seti, job, queue ve artefakt erişimini PostgreSQL, Redis ve MinIO sağlayıcılarından kuruyor. Proses yeniden başladığında kalıcı durum bu kaynaklardan yeniden erişilebilir.
- **Beklenmeyen çıkış:** Container içindeki Uvicorn prosesine `SIGKILL` verildi. API otomatik yeniden başladı; metadata `RestartCount=1`, `status=running`, `health=healthy` ve `OOMKilled=false` gösterdi.
- **Readiness kanıtı:** Restart öncesi ve sonrası `/ready`, `{"status":"ready","service":"truven-api"}` gövdesiyle `200` verdi; loglarda iki ayrı uygulama başlangıcı görüldü.
- **Bilinçli durdurma:** `docker compose stop api` restart sayacını artırmadan API'yi kapalı bıraktı. Init container çıkışı `143` olsa da Uvicorn `Application shutdown complete` ve `Finished server process` kayıtlarını üretti.
- **Doğrulama:** Runtime ve health paketi `9 passed`; Compose config doğrulaması başarılı; tam host backend paketi `501 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; API crash-restart mikro adımı tamamlandı.

### 2026-10-24 — PostgreSQL çöküşü sonrası recovery

- **Durum:** Tamamlandı; yalnız PostgreSQL servisine `restart: unless-stopped` politikası eklendi. Redis ve MinIO bu mikro adımın dışında bırakıldı.
- **Kalıcılık sınırı:** PostgreSQL verisi mevcut `postgres_data` named volume'unda kalıyor. `pg_isready` healthcheck'i restart sırasında servisi hazır saymıyor; SQLAlchemy repository motorları eski havuz bağlantılarını `pool_pre_ping=True` ile doğruluyor.
- **Ani kapanış:** Postmaster'a PostgreSQL'in immediate-shutdown sinyali `SIGQUIT` gönderildi. Docker container'ı otomatik yeniden başlattı; metadata `RestartCount=1`, `status=running`, `health=healthy` ve `OOMKilled=false` gösterdi.
- **WAL recovery kanıtı:** Loglar `database system was not properly shut down`, `automatic recovery in progress`, redo/checkpoint ve ardından `ready to accept connections` sırasını gösterdi.
- **Veri kanıtı:** Restart öncesi geçici probe tablosuna yazılan kayıt restart sonrasında aynı named volume'dan okundu. Probe tablosu doğrulama sonunda kaldırıldı.
- **Bilinçli durdurma:** `docker compose stop postgres` restart sayacını artırmadan container'ı `exit=0`, `status=exited` durumunda bıraktı.
- **Doğrulama:** Runtime ve veritabanı paketi `15 passed`; Compose config doğrulaması başarılı; tam host backend paketi `502 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ı ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; PostgreSQL crash-recovery mikro adımı tamamlandı.

### 2026-10-24 — Redis kuyruğu restart ve AOF recovery

- **Durum:** Tamamlandı; yalnız Redis servisine `restart: unless-stopped` politikası eklendi. MinIO bu mikro adımın dışında bırakıldı.
- **Kalıcılık sınırı:** Compose Redis'i `appendonly=yes` ile ve `redis_data` named volume'uyla çalıştırıyor. Canlı config ayrıca `appendfsync=everysec` değerini doğruladı.
- **Queue bütünlüğü:** İzole bir test queue'suna gerçek yapıdaki list ve dedup seti aynı job kimliğiyle yazıldı. Redis kendi `SHUTDOWN SAVE` yolu ile sonlandı ve Docker container'ı otomatik yeniden başlattı.
- **Recovery kanıtı:** Metadata `RestartCount=1`, `status=running`, `health=healthy` ve `OOMKilled=false` gösterdi. Loglar AOF base/increment dosyalarının yüklenmesini ve yeniden `Ready to accept connections` durumunu kaydetti.
- **Veri kanıtı:** Restart sonrasında hem queue listesi hem dedup seti `job_redis_restart` değerini korudu. İki izole probe anahtarı doğrulama sonunda silindi.
- **Bilinçli durdurma:** `docker compose stop redis` restart sayacını artırmadan container'ı `exit=0`, `status=exited` durumunda bıraktı.
- **Doğrulama:** Queue/runtime seçkisi `43 passed, 4 skipped`; Compose config doğrulaması başarılı; tam host backend paketi `502 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ı ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; Redis restart/AOF recovery mikro adımı tamamlandı.

### 2026-10-24 — MinIO object storage restart ve volume recovery

- **Durum:** Tamamlandı; MinIO servisine `restart: unless-stopped` politikası eklendi. Böylece API, worker ve üç kalıcı altyapı servisi beklenmeyen proses çıkışlarında otomatik dönüyor.
- **Kalıcılık sınırı:** MinIO `/data` dizini `minio_data` named volume'una bağlı. `S3CompatibleObjectStorage` bucket oluşturmayı idempotent yapıyor ve S3 istemcisini çalışma zamanında kullanıyor.
- **Canlı nesne:** Yapılandırılmış `truven-local` bucket'ına `runtime-restart-probe.txt` nesnesi yazıldı. MinIO kendi `mc admin service stop` komutuyla server prosesini sonlandırdı.
- **Recovery kanıtı:** Docker metadata'sı `RestartCount=1`, `status=running`, `health=healthy` ve `OOMKilled=false` gösterdi. Restart sonrası probe nesnesi `minio-restart-proof` içeriğiyle volume'dan okundu.
- **Temizlik:** Probe nesnesi silindi; uygulama bucket'ı hazır bırakıldı. `docker compose stop minio`, restart sayacını artırmadan container'ı `exit=0`, `status=exited` durumunda bıraktı.
- **Doğrulama:** Object-storage/runtime seçkisi `15 passed, 1 skipped`; Compose config doğrulaması başarılı; tam host backend paketi `502 passed, 15 skipped`.
- **Kaynak temizliği:** Doğrulama container'ı ve Compose ağı kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; MinIO restart/volume recovery mikro adımı tamamlandı.

### 2026-10-24 — Nginx web proses restart dayanıklılığı

- **Durum:** Tamamlandı; stateless web servisine `restart: unless-stopped` politikası eklendi. Migration ve db-test tek seferlik servisler olarak kaldı.
- **Başlangıç tabanı:** Production Nginx container'ı Türkçe uygulama HTML'ini sundu; `/api/dashboard` proxy isteği API'den `{"datasets":[],"jobs":[]}` yanıtını aldı.
- **Proses çıkışı:** Nginx master kendi `nginx -s quit` komutuyla graceful olarak sonlandırıldı. Docker web container'ını otomatik yeniden başlattı; metadata `RestartCount=1`, `status=running` ve `OOMKilled=false` gösterdi.
- **İşlev kanıtı:** Restart sonrasında statik kök yeniden `200` ile production HTML'ini, `/api/dashboard` yeniden `200` ile API yanıtını sundu. Loglar worker'ların `0` ile kapanmasını ve ikinci Nginx başlangıcını gösterdi.
- **Bilinçli durdurma:** `docker compose stop web` restart sayacını artırmadan container'ı `exit=0`, `status=exited` durumunda bıraktı.
- **Doğrulama:** Runtime/deployment paketi `15 passed`; tam host backend paketi `503 passed, 15 skipped`; frontend paketi `171 passed`; production build başarılı; Compose config doğrulaması geçti.
- **Temizlik:** Doğrulama container'ları ile edge/backend ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `docker-compose.yml`, `backend/tests/test_runtime_dependencies.py`, `README.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; web proses restart mikro adımı tamamlandı.

### 2026-10-24 — PostgreSQL-aware API readiness

- **Durum:** Tamamlandı; `/health` proses liveness olarak kaldı, `/ready` kalıcı runtime'da PostgreSQL erişimini gerçek sorguyla doğruluyor.
- **Fail-closed yanıt:** Veritabanı kontrolü false döner veya exception üretirse API `503` ve yalnız `{"status":"not_ready","service":"truven-api"}` gövdesini döndürüyor. Bağlantı URL'si, secret veya exception metni istemciye taşınmıyor.
- **In-memory uyumu:** Kalıcı repository bulunmayan test/local fallback runtime'ında mevcut `200 ready` sözleşmesi korunuyor. Kalıcı runtime ortak repository engine'ini ve mevcut `pool_pre_ping=True` bağlantı doğrulamasını kullanıyor.
- **Canlı kesinti:** PostgreSQL bilinçli olarak durdurulduğünde API prosesi çalışmaya devam etti; `/health` `200`, `/ready` `503` verdi ve Compose healthcheck failure streak'i `1` oldu.
- **Recovery kanıtı:** PostgreSQL yeniden `healthy` olduğunda API yeniden başlatılmadan `/ready` `200 ready` durumuna döndü; API healthcheck `healthy` ve failure streak `0` oldu.
- **Doğrulama:** Health/veritabanı seçkisi `9 passed`; Compose config doğrulaması başarılı; tam host backend paketi `505 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ile edge/backend ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_health_endpoints.py`, `README.md`, `infra/runbooks/DEPLOYMENT.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; PostgreSQL-aware readiness mikro adımı tamamlandı.

### 2026-10-24 — Redis-aware API readiness

- **Durum:** Tamamlandı; `/health` proses liveness olarak kalırken `/ready` kalıcı runtime'da PostgreSQL'e ek olarak Redis queue erişimini de doğruluyor.
- **Adapter sınırı:** `RedisJobQueue.is_ready()` sağlayıcıya özgü `PING` çağrısını queue adaptöründe kapsüllüyor. API queue bağımlılığını açıkça tutuyor; workflow veya dispatcher'ın özel alanlarına erişmiyor.
- **Fail-closed yanıt:** Redis kontrolü false döner veya exception üretirse API `503` ve yalnız `{"status":"not_ready","service":"truven-api"}` gövdesini döndürüyor. Queue URL'si, secret veya exception metni istemciye taşınmıyor.
- **In-memory uyumu:** Kalıcı queue bulunmayan test/local fallback runtime'ında mevcut `200 ready` sözleşmesi korunuyor.
- **Canlı kesinti:** PostgreSQL healthy kalırken Redis bilinçli olarak durduruldu. API prosesi çalışmaya devam etti; `/health` `200`, `/ready` `503` verdi ve Compose healthcheck failure streak'i `2` oldu.
- **Recovery kanıtı:** Redis yeniden `healthy` olduğunda API yeniden başlatılmadan `/ready` `200 ready` durumuna döndü; API healthcheck `healthy` ve failure streak `0` oldu.
- **Doğrulama:** Health/queue seçkisi `40 passed, 4 skipped`; Compose config doğrulaması başarılı; tam host backend paketi `508 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/worker/redis_queue.py`, `backend/tests/test_health_endpoints.py`, `backend/tests/test_workflow_durability.py`, `README.md`, `infra/runbooks/DEPLOYMENT.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; Redis-aware readiness mikro adımı tamamlandı.

### 2026-10-24 — Object-storage-aware API readiness

- **Durum:** Tamamlandı; `/health` proses liveness olarak kalırken `/ready` kalıcı runtime'da PostgreSQL ve Redis'e ek olarak S3-compatible object storage erişimini de doğruluyor.
- **Adapter sınırı:** Provider-neutral `ObjectStorage` sözleşmesine `is_ready()` eklendi. In-memory adaptör hazır kabul ediliyor; S3-compatible adaptör mevcut idempotent bucket hazırlığını çalıştırıp `HEAD Bucket` ile endpoint, kimlik bilgisi ve bucket erişimini doğruluyor.
- **Süre sınırı:** İlk canlı kesinti denemesinde boto3 varsayılan retry davranışı readiness yanıtını yaklaşık `10s` geciktirdi. İstemci bağlantı ve okuma timeout'ları `2s`, retry sayısı `0` olarak sınırlandı; tekrar testinde bağlantısı reddedilen MinIO için `/ready` beklemeden `503` verdi ve Compose'un `5s` healthcheck bütçesi korundu.
- **Fail-closed yanıt:** Storage kontrolü false döner veya exception üretirse API `503` ve yalnız `{"status":"not_ready","service":"truven-api"}` gövdesini döndürüyor. Endpoint, access key, secret veya exception metni istemciye taşınmıyor.
- **Canlı kesinti:** PostgreSQL ve Redis healthy kalırken MinIO bilinçli olarak durduruldu. API prosesi çalışmayı sürdürdü; `/health` `200`, `/ready` hızlı `503` verdi ve Compose healthcheck failure streak'i `2` oldu.
- **Recovery kanıtı:** MinIO yeniden `healthy` olduğunda API yeniden başlatılmadan `/ready` `200 ready` durumuna döndü; API healthcheck `healthy` ve failure streak `0` oldu.
- **Doğrulama:** Health/storage seçkisi `14 passed, 1 skipped`; Compose config doğrulaması başarılı; tam host backend paketi `511 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/services/storage.py`, `backend/tests/test_health_endpoints.py`, `backend/tests/test_import_limits.py`, `README.md`, `infra/runbooks/DEPLOYMENT.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; object-storage-aware readiness mikro adımı tamamlandı.

### 2026-10-24 — Worker loop ve bağımlılık healthcheck'i

- **Durum:** Tamamlandı; private worker HTTP sunucusu eklenmeden `python -m app.worker.health` komutuyla Docker healthcheck kapsamına alındı.
- **Döngü sinyali:** Polling döngüsü ve recovery taramasının her adımı `/tmp/truven-worker-ready` heartbeat'ini tazeliyor. Uzun süren aktif işlerde yalnız başarılı lease yenilemesi aynı sinyali güncelliyor; böylece sağlıklı uzun işler yanlış negatif üretmiyor, durmuş idle/recovery döngüsü ise yalnız proses varlığıyla sağlıklı sayılmıyor.
- **Bağımlılık sinyali:** Prob taze heartbeat'e ek olarak PostgreSQL `SELECT 1`, Redis `PING` ve provider-neutral object storage readiness kontrollerini çalıştırıyor. Eksik yapılandırma, stale heartbeat, false sonuç veya exception güvenli `exit=1` üretiyor; secret ve exception metni stdout/stderr'e taşınmıyor.
- **Runtime sınırı:** Heartbeat mevcut `/tmp` tmpfs içinde tutuluyor; production root filesystem salt-okunur kalıyor. Varsayılan maksimum yaş `75s`, lease yenileme aralığı varsayılan `20s`; Compose healthcheck `10s` aralık, `5s` timeout, `6` retry ve `20s` başlangıç süresi kullanıyor.
- **Canlı stall kanıtı:** Test ortamında maksimum yaş `3s` yapıldı. Python worker prosesi `SIGSTOP` ile duraklatıldı; PostgreSQL, Redis ve MinIO healthy kalırken heartbeat probu `exit=1` verdi. `SIGCONT` sonrasında bir saniye içinde aynı prob `exit=0` oldu.
- **Canlı bağımlılık kanıtı:** Redis durdurulduğunda worker health probu `exit=1` verdi. Redis yeniden healthy olduğunda aynı worker yeniden `health=healthy`, `FailingStreak=0` durumuna geldi; `RestartCount=0` prosesin yeniden başlatılmadan toparlandığını gösterdi.
- **Doğrulama:** Worker health/workflow/runtime seçkisi `49 passed, 4 skipped`; Compose config doğrulaması başarılı; tam host backend paketi `515 passed, 15 skipped`.
- **Temizlik:** Doğrulama container'ları ve Compose ağları kapatıldı; kalıcı volume'lar korundu.
- **Etkilenen dosyalar:** `backend/app/worker/health.py`, `backend/app/worker/__main__.py`, `backend/app/worker/runner.py`, `backend/tests/test_worker_health.py`, `backend/tests/test_workflow_durability.py`, `backend/tests/test_runtime_dependencies.py`, `docker-compose.yml`, `.env.example`, `README.md`, `infra/runbooks/DEPLOYMENT.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; worker loop/dependency healthcheck mikro adımı tamamlandı.

### 2026-10-24 — Proje-kapsamlı kuyruk yükü görünürlüğü

- **Durum:** Tamamlandı; asenkron işlerin seçili projedeki bekleme ve çalışma yoğunluğu jobs endpoint'i ile JobIndicator çekmecesinde görünür hale geldi.
- **Backend sözleşmesi:** PostgreSQL repository'si workspace ve proje ilişkilerini koruyan ayrı bir aktif iş sorgusu kullanıyor. Endpoint `queued_count`, `running_count` ve `oldest_queued_at` alanlarını son 12 geçmiş kaydın limitinden bağımsız hesaplıyor. In-memory workflow kayıtları da gerçek UTC `created_at` değeri taşıyor.
- **İzolasyon:** Global Redis queue uzunluğu kullanıcıya açılmıyor; başka proje veya workspace işlerinin cardinality bilgisi sızmıyor. In-memory proje izolasyonu ayrı API testiyle korunuyor.
- **UI/UX:** JobIndicator yalnız bekleyen iş olduğunda “Kuyruk ilerliyor” bandını gösteriyor; üç ve üzeri iş veya iki dakikayı aşan en eski bekleme “İş yükü arttı” olarak sunuluyor. Kesin süre tahmini veya worker kapasitesi iddiası yapılmıyor; açık/koyu tema ve mobil drawer yapısı korunuyor.
- **Canlı doğrulama:** Worker durdurulup kalıcı PostgreSQL/Redis akışında bir import kuyruğa alındı. Endpoint `queued_count=1`, `running_count=0` ve işin gerçek oluşturulma zamanını döndürdü; worker yeniden başladığında iş tamamlandı ve özet `0/0/null` oldu. `390x844` koyu tema çekmecesi `390px` genişlikte, yatay taşmasız ve body scroll kilitli ölçüldü.
- **Doğrulama:** Hedef backend testleri `3 passed`; hedef frontend paketi `44 passed`; tam backend regresyonu `516 passed, 15 skipped`; tam frontend regresyonu `175 passed`; TypeScript/Vite production build başarılı.
- **Temizlik:** Geçici şirket/proje API üzerinden silindi; doğrulama container'ları volume silmeden kapatıldı.
- **Etkilenen dosyalar:** `backend/app/{main.py,models/workflow.py}`, `backend/tests/{test_api.py,test_company_projects.py}`, `frontend/src/{App.tsx,features/jobs/{JobIndicator.tsx,JobIndicator.css,jobApi.ts,jobApi.test.ts,JobIndicator.test.tsx}}`, `README.md`, `infra/runbooks/DEPLOYMENT.md`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; proje-kapsamlı kuyruk görünürlüğü mikro adımı tamamlandı.

### 2026-10-24 — Kuyruk özetine dayalı polling sürekliliği

- **Durum:** Tamamlandı; istemci polling kararı son 12 görünür iş satırına bağımlı olmaktan çıkarıldı.
- **Kök sorun:** Aktif bir iş geçmiş listesinin 12 kayıtlık penceresinin dışında kalırken proje kuyruğu özeti aktif iş bildirebilirdi. Bu durumda backend doğru sinyal üretmesine rağmen istemci polling'i durduruyor ve iş tamamlandığında içgörü/karar panellerini yenilemiyordu.
- **Düzeltme:** Ortak `hasActiveProjectWork` kontrolü önce proje-kapsamlı `queuedCount/runningCount` değerlerini, ardından eski API yanıtları için görünür `QUEUED/RUNNING` satırlarını değerlendiriyor. Hem timer effect'i hem işin aktiften terminal duruma geçtiğini izleyen tamamlanma yenilemesi aynı kurala bağlandı.
- **Regresyon koruması:** Yeni test görünür geçmişte yalnız `COMPLETED` iş varken queue özetinin iki polling turunu sürdürdüğünü, özet sıfıra inince içgörü ve kararların bir kez yenilendiğini ve ardından polling'in durduğunu doğruluyor. Mevcut testler `queue` alanı olmayan eski mock yanıtlarında aktif satır fallback'ini koruyor.
- **Doğrulama:** Hedef paket `26 passed`; tam frontend regresyonu `176 passed`; TypeScript/Vite production build başarılı.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; kuyruk özeti/polling sürekliliği mikro adımı tamamlandı.

### 2026-10-24 — Kuyruk özetiyle tutarlı üst iş göstergesi

- **Durum:** Tamamlandı; JobIndicator tetikleyicisi görünür son işin durumunu proje kuyruğunun toplam aktif yüküyle karıştırmıyor.
- **Kök sorun:** Son 12 geçmiş kaydı yalnız terminal işler içerirken proje özeti pencerenin dışında bekleyen veya çalışan iş bildirebiliyordu. Polling doğru biçimde sürse de kapalı üst gösterge son görünür işi temel alıp yanıltıcı biçimde `Tamamlandı` diyebiliyordu.
- **Durum ayrımı:** Tetikleyici proje özetindeki `queuedCount + runningCount` değerini kullanıyor; görünür aktif kayıt yoksa özetin baskın durumundan `Sırada` veya `İşleniyor` üretiyor. Çekmece açıldığında seçili geçmiş işin aşaması ve terminal durumu kendi kaydından gösterilmeye devam ediyor.
- **Erişilebilirlik:** Görsel durum, tetikleyici etiketi, `aria-label` ve canlı bölge aynı toplu durumu paylaşacak şekilde bağlandı. Kuyruk özeti olmayan eski yanıtlar görünür işlerden türetilen önceki davranışı koruyor.
- **Doğrulama:** Hedef frontend paketi `47 passed`; tam frontend regresyonu `178 passed`; TypeScript/Vite production build başarılı (`439.45 kB` JS, gzip `119.81 kB`; `177.19 kB` CSS, gzip `27.51 kB`). Yerel uygulama `1280x720` görünümünde görsel olarak incelendi; belge genişliği viewport ile aynı ve yatay taşma yoktu.
- **Etkilenen dosyalar:** `frontend/src/features/jobs/{JobIndicator.tsx,JobIndicator.test.tsx,jobPresentation.ts,jobPresentation.test.ts}`, `frontend/src/App.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; kuyruk özetiyle üst gösterge tutarlılığı mikro adımı tamamlandı.

### 2026-10-24 — Aktif işlerin ayrıntı penceresinde korunması

- **Durum:** Tamamlandı; proje jobs endpoint'inin 12 satırlık ayrıntı penceresi aktif işi yakın terminal geçmiş uğruna dışarı atmıyor.
- **Kök sorun:** Endpoint yalnız `created_at DESC` sıralayıp ilk 12 kaydı döndürüyordu. Uzun süren eski bir `RUNNING` işi sonradan tamamlanan 12 iş izlediğinde kuyruk özeti ve üst gösterge aktif işi doğru bildiriyor, fakat kullanıcı çekmecede iş ayrıntısına ve güvenli iptal eylemine ulaşamıyordu.
- **Sıralama sözleşmesi:** Bellek ve PostgreSQL yolları `RUNNING`, `QUEUED`, `WAITING_FOR_REVIEW`, `PAUSED`, `FAILED` durumlarını terminal geçmişten önce seçiyor; aynı durum grubunda yeni kayıt önce geliyor. Proje/workspace filtresi ve 12 satır limiti korunuyor.
- **Regresyon koruması:** Yeni API testi önce eski aktif işin listeden düşmesiyle kırmızı oldu; uygulama sonrasında aktif iş ilk satırda, kuyruk özeti `running_count=1` ve toplam ayrıntı sayısı 12 olarak doğrulandı.
- **Doğrulama:** İlgili backend paketi `76 passed, 5 skipped`; tam host backend regresyonu `517 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan Compose profili, kalıcı jobs endpoint testi eklendikten sonra `98 passed`.
- **Temizlik:** Geçici Compose servisleri volume'lar silinmeden kapatıldı.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/models/workflow.py`, `backend/tests/test_company_projects.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; aktif işlerin ayrıntı penceresinde korunması mikro adımı tamamlandı.

### 2026-10-24 — Kalıcı jobs sıralaması entegrasyon koruması

- **Durum:** Tamamlandı; proje jobs endpoint'inin PostgreSQL sıralama sorgusu standart servisli test paketine alındı.
- **Bulgu:** İlk servisli paket `PostgresWorkflowRepository.list_for_project` sorgusunu doğrudan çalıştırmıyordu. Hedefli endpoint testi, `SELECT DISTINCT` ile kullanılan `ORDER BY CASE` ifadesinin seçim listesinde bulunmaması nedeniyle PostgreSQL'in sorguyu reddettiğini gösterdi.
- **Düzeltme:** Durum önceliği aynı `CASE` ifadesiyle `visibility_priority` alias'ı olarak seçim listesine eklendi ve sıralama bu alias üzerinden yapıldı. Ek alan yalnız sorgu içi sıralama metadata'sıdır; API payload'ına taşınmıyor.
- **Kalıcı test kapsamı:** `tests/test_api.py::test_project_jobs_expose_import_workflow_state` varsayılan `db-test` komutuna eklendi. Böylece gerçek PostgreSQL üzerinde şirket → proje → import → jobs endpoint zinciri her servisli regresyonda çalışıyor.
- **Doğrulama:** Hatalı sorgu hedefli testte önce PostgreSQL `InvalidColumnReference` ile kırmızı oldu; düzeltme sonrası hedef test `1 passed`, varsayılan servisli paket `98 passed`, tam host backend paketi `517 passed, 15 skipped` ve Compose config doğrulaması başarılı.
- **Temizlik:** Geçici Compose servisleri volume'lar silinmeden kapatıldı.
- **Etkilenen dosyalar:** `backend/app/models/workflow.py`, `docker-compose.yml`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; kalıcı jobs sıralaması entegrasyon koruması mikro adımı tamamlandı.

### 2026-10-24 — Job komutlarını görünür liste limitinden ayırma

- **Durum:** Tamamlandı; iptal ve yeniden deneme endpoint'leri hedef işi 12 satırlık görünür job penceresi içinde aramıyor.
- **Kök sorun:** Kalıcı runtime'da `project_workflow_jobs` repository'nin `limit=12` listesini döndürüyordu. Bir iş bu görünür pencerenin dışındaysa geçerli workspace/proje kapsamında bulunmasına rağmen iptal veya retry isteği yanlış `404` alabiliyordu.
- **Doğrudan lookup:** `PostgresWorkflowRepository.get_for_project` job kimliğini workspace ve proje ilişkileriyle tek sorguda doğruluyor; hem doğrudan `analysis_job_projects` ilişkisini hem dataset version üzerinden proje ilişkisini destekliyor. Kapsam dışı veya eksik kayıt aynı güvenli `404` sonucunu koruyor.
- **Endpoint ayrımı:** `cancel_project_job` ve `retry_project_job` ortak `project_workflow_job` yardımcısını kullanıyor. Liste endpoint'inin sıralama/limit sözleşmesi değişmedi ve komut doğruluğundan ayrıldı.
- **Regresyon kanıtı:** Kalıcı endpoint testi aynı projede 13 import işi oluşturup ilk işin görünür 12 kayıt dışında kaldığını doğruladı. Değişiklik öncesi iptal `404` verdi; uygulama sonrasında aynı iş `202 CANCELLED` oldu. Mevcut kalıcı export retry test doubles yeni tekil lookup sınırına taşındı.
- **Doğrulama:** İlgili backend paketi `72 passed, 1 skipped`; tam host backend regresyonu `517 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan varsayılan Compose paketi `98 passed`.
- **Temizlik:** Geçici Compose servisleri volume'lar silinmeden kapatıldı.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/app/models/workflow.py`, `backend/tests/test_api.py`, `backend/tests/test_export_artifacts.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; job komutlarını görünür liste limitinden ayırma mikro adımı tamamlandı.

### 2026-10-24 — Pencere dışı kalıcı import retry koruması

- **Durum:** Tamamlandı; doğrudan proje-kapsamlı job lookup davranışı kalıcı import retry için gerçek PostgreSQL, Redis ve object storage akışında doğrulandı.
- **Regresyon senaryosu:** Aynı projede iki eski import ve bunların ardından 12 yeni import oluşturuldu. İkinci eski import gerçek dataset version girdisiyle `FAILED` durumuna geçirildi; hem bu işin hem iptal için tutulan ilk işin görünür 12 kayıtlık pencerenin dışında kaldığı doğrulandı.
- **Proje izolasyonu:** Pencere dışındaki başarısız işi başka bir proje üzerinden retry etme girişimi güvenli `404` döndürdü. Doğru proje üzerinden aynı komut `202` ile kabul edildi, iş `QUEUED` durumuna döndü ve kalıcı retry sayacı `1` oldu.
- **Doğrulama:** Hedef host testi `1 passed`; hedef servisli test `1 passed`; tam host backend regresyonu `517 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan varsayılan Compose paketi `98 passed`.
- **Etkilenen dosyalar:** `backend/tests/test_api.py`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; pencere dışı kalıcı import retry regresyonu tamamlandı.

### 2026-10-25 — Kalıcı import retry Redis teslim kanıtı

- **Durum:** Tamamlandı; pencere dışı retry regresyonu yalnız workflow state değişimini değil, aynı job kimliğinin Redis kuyruğuna gerçekten yeniden teslim edildiğini doğruluyor.
- **Gerçekçi worker sınırı:** İlk iki import mesajı public `RedisJobQueue.dequeue()` sözleşmesiyle tüketiliyor ve queue deduplikasyon kaydı atomik olarak temizleniyor. Retry adayı bundan sonra `RUNNING` ve `FAILED` durumlarından geçiriliyor; böylece ilk enqueue mesajının testte yanlış pozitif üretmesi engelleniyor.
- **Teslim sırası:** 12 yeni import mesajından sonra retry endpoint'i çağrılıyor. Redis kuyruğu 13 mesaj içeriyor ve yeniden denenen eski job kimliği listenin son mesajı olarak doğrulanıyor; ardından test kendi queue mesajlarını tüketerek ortamı temiz bırakıyor.
- **Doğrulama:** Hedef host testi `1 passed`; hedef servisli test `1 passed`; tam host backend regresyonu `517 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan varsayılan Compose paketi `98 passed`.
- **Etkilenen dosyalar:** `backend/tests/test_api.py`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; kalıcı retry Redis teslim regresyonu tamamlandı.

### 2026-10-25 — İptal edilen queue mesajını atomik temizleme

- **Durum:** Tamamlandı; henüz worker tarafından alınmamış kalıcı bir iş iptal edildiğinde Redis mesajı ve deduplikasyon kaydı kuyrukta tombstone olarak bırakılmıyor.
- **Atomik queue sözleşmesi:** `RedisJobQueue.discard()` tek Lua/EVAL çağrısında hedef job kimliğini listeden `LREM`, deduplikasyon setinden `SREM` ile kaldırıyor. Mesaj daha önce worker tarafından alınmışsa işlem idempotent biçimde `False` dönüyor.
- **Yarış ve hata davranışı:** Veritabanındaki iptal isteği ve `CANCELLED` geçişi doğruluk kaynağı olmaya devam ediyor. Redis temizliği başarısız olursa kullanıcı iptali geri alınmıyor; yalnız job kimliği ve exception türünü içeren güvenli yapılandırılmış uyarı üretiliyor. Worker mesajı daha önce almışsa mevcut claim/cancel kontrolü çalışmayı engelliyor.
- **Kalıcı regresyon:** Pencere dışı iptal testi hedef mesajı Redis'e yeniden koyuyor. İptal ve retry sonrasında kuyruk tam 13 mesaj içeriyor; iptal edilen kimlik yok, yeniden denenen kimlik son sırada bulunuyor.
- **Doğrulama:** Hedef host paketi `2 passed`; hedef servisli paket `2 passed`; tam host backend regresyonu `518 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan varsayılan Compose paketi `99 passed`.
- **Etkilenen dosyalar:** `backend/app/worker/redis_queue.py`, `backend/app/main.py`, `backend/tests/test_workflow_durability.py`, `backend/tests/test_api.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; atomik iptal queue temizliği mikro adımı tamamlandı.

### 2026-10-25 — İptal temizliği hata izolasyonu regresyonu

- **Durum:** Tamamlandı; Redis queue temizliği başarısız olduğunda kalıcı iptal kararının korunması endpoint seviyesinde doğrudan test ediliyor.
- **Hata senaryosu:** PostgreSQL workflow taklidi queued işi `CANCELLED` durumuna geçirirken queue adaptörü credential içeren bir `ConnectionError` üretiyor. Endpoint yine `202` ve `CANCELLED` döndürüyor; workflow durumu geri alınmıyor.
- **Güvenli gözlemlenebilirlik:** Tek yapılandırılmış uyarı job kimliği ile `ConnectionError` türünü taşıyor. Redis URL'si, kullanıcı adı, secret ve exception mesajı log metnine girmiyor.
- **Doğrulama:** Hedef test `1 passed`; tam host backend regresyonu `519 passed, 15 skipped`. Üretim kodu değişmediği için önceki gerçek PostgreSQL, Redis ve MinIO servisli doğrulaması `99 passed` olarak geçerliliğini koruyor.
- **Etkilenen dosyalar:** `backend/tests/test_company_projects.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; iptal temizliği hata izolasyonu regresyonu tamamlandı.

### 2026-10-25 — Aktif işler sırasında kalıcı silme koruması

- **Durum:** Tamamlandı; proje veya şirket kapsamı altında `QUEUED/RUNNING` iş varken kalıcı silme worker'ın bağımlı kayıtlarını ortadan kaldırmıyor.
- **Proje sınırı:** Proje önce workspace kapsamında doğrulanıyor, ardından görünür 12 satır limitinden bağımsız aktif-job sorgusu çalışıyor. Aktif iş varsa endpoint `409` ve kullanıcıya işi iptal etmesini veya tamamlanmasını beklemesini söyleyen eyleme dönük mesaj döndürüyor.
- **Şirket sınırı:** Şirkete bağlı tüm projeler silme öncesinde taranıyor. Projelerden herhangi birinde aktif iş varsa şirket ve altındaki hiçbir proje silinmiyor; kapsam ve veriler yerinde kalıyor.
- **Yaşam döngüsü:** In-memory regresyonu hem proje hem şirket silmenin engellendiğini, job iptal edildikten sonra iki silme işleminin yeniden başarıyla tamamlandığını doğruluyor. Terminal işler silmeyi engellemiyor.
- **Kalıcı kanıt:** Gerçek PostgreSQL/Redis senaryosunda 12 kayıtlık görünür pencerenin dışındaki aktif import işleri de proje silmeyi `409` ile durduruyor.
- **Doğrulama:** Hedef host paketi `2 passed`; hedef servisli test `1 passed`; tam host backend regresyonu `520 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan varsayılan Compose paketi `99 passed`.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_company_projects.py`, `backend/tests/test_api.py`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; aktif işler sırasında kalıcı silme koruması mikro adımı tamamlandı.

### 2026-10-25 — Aktif iş silme engelinde arayüz sürekliliği

- **Durum:** Tamamlandı; backend'in aktif işler için döndürdüğü `409` yanıtı kalıcı silme diyaloğunda kullanıcıyı çıkmaza sokmuyor.
- **Hata sunumu:** API'nin eyleme dönük Türkçe açıklaması diyalog içinde `role="alert"` ile gösteriliyor. Diyalog ve body scroll kilidi açık kalırken kullanıcının yazdığı şirket adı korunuyor.
- **Eylem sürekliliği:** İstek tamamlandıktan sonra kapatma ve kalıcı silme düğmeleri yeniden etkinleşiyor. Kullanıcı aynı işlemi tekrar deneyebiliyor veya diyaloğu kapattığında odak silme tetikleyicisine geri dönüyor.
- **Regresyon kanıtı:** Yeni uygulama testi şirket silme isteğini gerçek istemci API katmanından geçiriyor; iki ardışık `409` yanıtında hata mesajını, korunmuş onayı, yeniden denemeyi, scroll kilidini ve odak dönüşünü birlikte doğruluyor.
- **Doğrulama:** Hedef `App` paketi `21 passed`; tam frontend regresyonu `179 passed`; TypeScript/Vite production build başarılı (`439.45 kB` JS, gzip `119.81 kB`; `177.19 kB` CSS, gzip `27.51 kB`).
- **Etkilenen dosyalar:** `frontend/src/App.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; aktif iş silme engeli arayüz sürekliliği mikro adımı tamamlandı.

### 2026-10-25 — Açık workflow durumlarında erişilebilir iptal

- **Durum:** Tamamlandı; iş çekmecesindeki iptal eylemleri backend'in desteklediği devam ettirilebilir workflow durumlarıyla eşitlendi.
- **Eylem kapsamı:** `QUEUED` için “Kuyruktan çıkar”, `RUNNING` için “Güvenli noktada iptal et”, `WAITING_FOR_REVIEW` için “Bekleyen işi iptal et” ve `PAUSED` için “Duraklatılan işi iptal et” gösteriliyor. Terminal ve başarısız işler mevcut davranışını koruyor.
- **Durum geri bildirimi:** Çalışan iş güvenli noktada duracağını, kuyruktaki iş kuyruktan çıkarıldığını, inceleme bekleyen veya duraklatılmış iş ise kaydedilmiş verilerin korunacağını açıklayan duruma özel kabul mesajı veriyor.
- **Korunan sözleşmeler:** Aynı job için eşzamanlı komut kilidi, istek sırasında disabled/`aria-busy` durumu, hata sonrası yeniden kullanılabilirlik ve proje-kapsamlı backend komutu değişmedi.
- **Doğrulama:** Hedef JobIndicator paketi `22 passed`; tam frontend regresyonu `180 passed`; kuyruktaki işi iptal ederek silmeyi açan hedef backend testi `1 passed`; TypeScript/Vite production build başarılı (`439.86 kB` JS, gzip `119.94 kB`; `177.19 kB` CSS, gzip `27.51 kB`).
- **Etkilenen dosyalar:** `frontend/src/features/jobs/JobIndicator.tsx`, `frontend/src/features/jobs/JobIndicator.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; açık workflow iptal eylemleri mikro adımı tamamlandı.

### 2026-10-25 — Karar bekleyen ve duraklatılmış işlerde silme koruması

- **Durum:** Tamamlandı; kalıcı proje ve şirket silme koruması yalnız çalışan kuyruğa değil, kullanıcı kararı veya devam komutu bekleyen açık workflow'lara da uygulanıyor.
- **Açık workflow sınırı:** Yeni proje-kapsamlı sorgu `QUEUED`, `RUNNING`, `WAITING_FOR_REVIEW` ve `PAUSED` durumlarını workspace/proje ilişkileri üzerinden buluyor. `FAILED`, `CANCELLED` ve `COMPLETED` işler açık silme engeli sayılmıyor.
- **Sayaç ayrımı:** Jobs endpoint'inin kuyruk özeti mevcut `QUEUED/RUNNING` sorgusunu kullanmaya devam ediyor. Bu nedenle inceleme bekleyen veya duraklatılmış iş silmeyi güvenle durdururken `queued_count` ve `running_count` değerlerini yanlış artırmıyor.
- **Yaşam döngüsü kanıtı:** Bellek içi test karar bekleyen proje ve duraklatılmış proje için silmeyi engelliyor; ilk işi iptal etmek yalnız o projeyi açıyor, ikinci açık iş şirket silmeyi engellemeyi sürdürüyor. İki iş de iptal edilince şirket silinebiliyor.
- **Kalıcı kanıt:** Gerçek PostgreSQL/Redis/MinIO senaryosunda import işi `WAITING_FOR_REVIEW` durumuna geçirildi. Proje silme `409`, kuyruk özeti `0/0/null` döndü; proje-kapsamlı iptalden sonra proje ve şirket silme başarılı oldu.
- **Doğrulama:** Hedef host testleri `3 passed`; tam host backend regresyonu `522 passed, 15 skipped`; güncel Compose yapılandırması geçerli; gerçek servisli paket `100 passed`.
- **Temizlik:** Doğrulama container'ları ve Compose ağı volume'lar silinmeden kapatıldı.
- **Etkilenen dosyalar:** `backend/app/models/workflow.py`, `backend/app/main.py`, `backend/tests/test_company_projects.py`, `backend/tests/test_api.py`, `docker-compose.yml`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; açık workflow silme koruması mikro adımı tamamlandı.

### 2026-10-25 — Şirket silme engelinde proje yönlendirmesi

- **Durum:** Tamamlandı; şirket silmeyi engelleyen açık işlerin hangi projelerde bulunduğu hata mesajında görünür hale geldi.
- **Eyleme dönük kapsam:** Endpoint şirket altındaki açık workflow taşıyan projeleri topluyor ve silme diyaloğuna “Açık işi olan projeler” listesiyle birlikte iptal veya tamamlama yönlendirmesi gönderiyor. Kullanıcı artık genel bir engel mesajından proje aramak zorunda kalmıyor.
- **Taşma sınırı:** Mesaj en fazla üç proje adı gösteriyor; daha fazla engelleyici varsa kalan sayı belirtiliyor. Proje adlarındaki satır sonları ve fazla boşluklar temizleniyor, her ad `64` karakterle sınırlandırılıyor.
- **Regresyon koruması:** Tek proje mesajı, iki farklı açık durumdaki proje adı, uzun ad kısaltması, tek satır garantisi ve dördüncü adın mesajdan çıkarılması test edildi. Frontend hata diyaloğu yeni gerçek mesajla onay metni, yeniden deneme ve odak sürekliliğini koruyor.
- **Doğrulama:** Hedef backend testleri `3 passed`; tam backend regresyonu `523 passed, 15 skipped`; hedef App paketi `21 passed`; tam frontend regresyonu `180 passed`; TypeScript/Vite production build başarılı. Kalıcı sorgu değişmediği için önceki gerçek PostgreSQL/Redis/MinIO paketi `100 passed` olarak geçerliliğini koruyor.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_company_projects.py`, `frontend/src/App.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; şirket silme engeli proje yönlendirmesi mikro adımı tamamlandı.

### 2026-10-25 — Şirket silme engeli yapılandırılmış proje sözleşmesi

- **Durum:** Tamamlandı; şirket silme `409` yanıtı kullanıcı mesajına ek olarak frontend'in güvenli yönlendirme kurabilmesi için engelleyici proje metadata'sı taşıyor.
- **Backend sözleşmesi:** Yanıt geriye uyumlu `detail` alanını koruyor; ayrıca `OPEN_PROJECT_JOBS` kodu, `blocking_project_count` toplamı ve en fazla 20 `{id, name}` kaydı içeriyor. Metadata adları da aynı tek satır ve `64` karakter sınırından geçiyor.
- **Frontend tipi:** `CompanyDeletionBlockedError`, kullanıcı mesajını standart `Error.message` alanında tutarken engelleyici proje kimliklerini ve toplam sayıyı tipli alanlarda koruyor. Bilinmeyen veya eski hata payload'ları genel hata davranışına düşmeye devam ediyor.
- **Regresyon koruması:** Backend tek ve çoklu engelleyici proje payload'ını doğruluyor. İstemci testi `409` yanıtının özel hata tipine, koduna, proje listesine ve sayısına kayıpsız dönüştüğünü kanıtlıyor; mevcut App diyaloğu yeni hata tipiyle aynı mesaj ve yeniden deneme akışını sürdürüyor.
- **Doğrulama:** Hedef backend paketi `3 passed`; hedef frontend paketleri `28 passed`; tam backend regresyonu `523 passed, 15 skipped`; tam frontend regresyonu `181 passed`; TypeScript/Vite production build başarılı (`440.43 kB` JS, gzip `120.17 kB`; `177.19 kB` CSS, gzip `27.51 kB`). Kalıcı sorgu değişmediği için önceki gerçek PostgreSQL/Redis/MinIO paketi `100 passed` olarak geçerliliğini koruyor.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_company_projects.py`, `frontend/src/features/projects/companyApi.ts`, `frontend/src/features/projects/companyApi.test.ts`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; yapılandırılmış şirket silme engeli sözleşmesi mikro adımı tamamlandı.

### 2026-10-25 — Silme engelinden açık proje işlerine doğrudan geçiş

- **Durum:** Tamamlandı; şirket silme diyaloğundaki yapılandırılmış engelleyici proje metadata'sı kullanıcıya doğrudan iş yönetimi eylemi sunuyor.
- **Yönlendirme akışı:** Diyalog en fazla üç engelleyici projeyi ayrı “İşleri aç” kontrolüyle gösteriyor ve daha fazla proje varsa kalan sayıyı bildiriyor. Seçilen proje güncel şirket proje listesinden yeniden doğrulanıyor; ardından şirket/proje bağlamı değişiyor, silme diyaloğu kapanıyor ve iş verisi geldikten sonra ilgili iş çekmecesi otomatik açılıyor.
- **Asenkron güvenlik:** Proje yüklenirken silme, kapatma, alan ve diğer proje eylemleri kilitleniyor. Proje bulunamaz veya istek başarısız olursa diyalog açık kalıyor ve kullanıcı eyleme dönük hata ile tekrar deneyebiliyor. Eski, yalnız `detail` taşıyan `409` yanıtlarının mevcut mesaj ve yeniden deneme davranışı korunuyor.
- **Erişilebilirlik ve görünüm:** İş çekmecesi ancak seçilen projenin iş listesi geldikten sonra açılıyor ve odağı kendi kapatma kontrolüne alıyor. Uzun proje adları taşmaya karşı sarılıyor; diyalog küçük viewport'larda kendi içinde kaydırılabiliyor ve yeni yüzey semantik tema tokenlarını kullanıyor.
- **Regresyon koruması:** Uygulama entegrasyon testi yapılandırılmış `409` yanıtından proje seçimine, güncel proje listesinin alınmasına, kuyruktaki işin yüklenmesine, çekmecenin açılmasına ve odak devrine kadar tüm akışı doğruluyor.
- **Doğrulama:** Hedef frontend paketleri `44 passed`; tam frontend regresyonu `182 passed`; TypeScript/Vite production build başarılı (`442.06 kB` JS, gzip `120.65 kB`; `178.03 kB` CSS, gzip `27.63 kB`). Backend değişmediği için güncel `523 passed, 15 skipped` host ve `100 passed` servisli paket tabanı geçerliliğini koruyor.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/features/jobs/JobIndicator.tsx`, `frontend/src/App.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Kalan kapsam:** `0`; silme engelinden proje işlerine doğrudan geçiş mikro adımı tamamlandı.

### 2026-10-25 — Proje analizi için kalıcı kaynak seçimi sözleşmesi

- **Durum:** Tamamlandı; proje-kapsamlı asenkron analiz artık istemcinin açıkça onayladığı kaynak kimlikleriyle başlatılabiliyor.
- **API sözleşmesi:** Senkron ve job tabanlı proje analizi endpoint'leri isteğe bağlı `dataset_ids` listesi kabul ediyor. Alan gönderilmezse mevcut “tüm proje kaynakları” davranışı korunuyor; gönderilirse en az bir, en fazla 100 benzersiz ve seçili projeye ait kaynak zorunlu.
- **Fail-closed kapsam:** Boş, tekrarlı, boşluklu/geçersiz veya başka projeye ait kimlikler job oluşturulmadan `422` ile reddediliyor. Proje dışı hata mesajı kaynak varlığını açığa çıkarmadan genel kapsam ihlali bildiriyor.
- **Asenkron dayanıklılık:** Onaylanan kaynak sırası hem workflow job kapsamına hem sürümlü object-storage input zarfına yazılıyor. Worker/get/retry doğrulaması iki kaydın birebir eşleşmesini gerektiriyor; eski `{}` payload'lı devam eden işler geriye uyumlu kalıyor. Retry yeni eklenen kaynakları sessizce kapsama almıyor.
- **Sonuç semantiği:** Yalnız seçilen kaynaklar çalıştırılıyor. Kullanıcının seçmediği proje kaynakları “uygun değil” veya “hariç tutuldu” sonucu üretmiyor.
- **Doğrulama:** Hedef backend paketi `18 passed`; tam host backend regresyonu `525 passed, 15 skipped`; gerçek PostgreSQL, Redis ve MinIO kullanan seçili-kapsam testi `1 passed`. Doğrulama container'ları ve ağ volume'lar silinmeden kapatıldı. Güncel tam servisli paket tabanı `100 passed` olarak geçerliliğini koruyor.
- **Etkilenen dosyalar:** `backend/app/main.py`, `backend/tests/test_agentic_analysis_execution.py`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında uygun kaynakları açıkça seçip bu yeni `dataset_ids` sözleşmesine gönderen kullanıcı onayı arayüzünü eklemek.

### 2026-10-25 — Veri ve Analiz ekranında kullanıcı onaylı analiz kapsamı

- **Durum:** Tamamlandı; uygun proje kaynakları asenkron analiz başlatılmadan önce ayrı ayrı seçilebiliyor.
- **Seçim davranışı:** Henüz analiz edilmemiş uygun kaynaklar ilk yüklemede seçili geliyor. Kullanıcı tek tek seçim yapabiliyor veya tüm bekleyen kaynakları seçip temizleyebiliyor; yenileme seçimleri koruyor, proje değişimi kapsamı sıfırlıyor ve tamamlanan kaynaklar yeniden kuyruğa eklenmiyor.
- **Asenkron bağlantı:** Eylem metni gerçek seçim sayısını gösteriyor ve boş seçimde devre dışı kalıyor. Job isteği yalnız seçili kimlikleri sıralı `dataset_ids` gövdesiyle gönderiyor. Kısmi çalışma yalnız tamamlanan kaynakları bitmiş sayıyor; kalan uygun kaynaklar sonraki ayrı çalışma için açık kalıyor.
- **Durum doğruluğu:** Global analiz aşaması yalnız tüm uygun kaynaklar gerçekten analiz edildiğinde tamamlanıyor. Kaynak türü satırları da kendi uygun üyelerinin durumuna göre tamamlandı/hazır ayrımını yapıyor; kayıtlı içgörüler geç yüklense bile daha önce analiz edilmiş kaynaklar seçimden düşürülüyor.
- **Tema ve erişilebilirlik:** Native checkbox, görünür klavye odağı, `aria-live` seçim özeti, uzun ad taşma koruması, dar ekran tek sütun düzeni ve açık/koyu tema karşılıkları eklendi.
- **Doğrulama:** Hedef frontend paketleri `58 passed`; tam frontend regresyonu `183 passed`; TypeScript/Vite production build başarılı (`444.04 kB` JS, gzip `121.22 kB`; `180.42 kB` CSS, gzip `27.96 kB`). Etkileşim testi ikinci kaynağı kaldırıp job isteğinin yalnız `dataset_sales` kimliğini taşıdığını doğruluyor. Gece modu uygulama kabuğu canlı tarayıcıda incelendi. Docker Desktop kapalı ve masaüstü otomasyon izni bulunmadığı için seçim şeridinin gerçek backend verisiyle ekran görüntüsü alınamadı.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/styles.css`, `frontend/src/styles/dark.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz kapsamı seçim şeridini çalışan yerel servislerle masaüstü/mobil açık-koyu tema görsel QA turunda doğrulamak; ardından sonuç ekranında seçili kapsamı kanıt zinciriyle görünür kılmak.

### 2026-10-25 — Analiz sonucunda kapsam ve kanıt zinciri görünürlüğü

- **Durum:** Tamamlandı; kullanıcının onayladığı kaynak kapsamı analiz boyunca ve sonuç yüzeyinde görünür kalıyor.
- **Kalıcı kapsam bağlantısı:** Frontend job istemcisi backend'in mevcut `dataset_version_ids` alanını `datasetIds` olarak koruyor. Veri ve Analiz ekranı istek anındaki sırayı saklıyor, job yanıtındaki kalıcı kapsam geldikten sonra onu doğruluk kaynağı olarak kullanıyor ve proje değişiminde eski kapsamı temizliyor.
- **Sonuç özeti:** Sonuç paneli ilk altı seçili kaynağı ad, kaynak ikonu ve gerçek durumuyla gösteriyor; daha büyük kapsamlarda kalan sayı belirtiliyor ve tam liste kaynak sonuçlarında korunuyor. Tamamlanan kaynak için kanıt paketi/içgörü, hariç kalan kaynak için backend'in gerçek nedeni, devam eden veya başarısız kaynak için uygun durum metni gösteriliyor.
- **Kanıt izi:** Her kaynak sonucu `Kaynak → N kontrol → Kanıt paketi → İçgörü` zincirini görünür kılıyor. İçgörü üretilemediyse zincir kanıt paketinde biter; kapsamdan çıkarılan kaynaklar yanlış bir doğrulama iddiası yerine `Kontrol gerekli` durumuna gider.
- **Hata doğruluğu:** Hariç kalan her kaynak artık varsayılan olarak “doğrulama gerekli” sayılmıyor. Silinen, okunamayan veya başka nedenle çalıştırılamayan kaynağın gerçek backend açıklaması korunuyor.
- **Doğrulama:** Hedef frontend paketleri `59 passed`; tam frontend regresyonu `184 passed`; TypeScript/Vite production build başarılı (`446.17 kB` JS, gzip `121.73 kB`; `182.75 kB` CSS, gzip `28.23 kB`). Yeni testler kalıcı kaynak sırasını, çalışan/tamamlanan/hariç kapsam durumlarını ve kanıt zinciri adımlarını doğruluyor.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Çalışan yerel servisler hazır olduğunda seçim ve sonuç yüzeyini gerçek proje verisiyle masaüstü/mobil açık-koyu tema görsel QA turunda doğrulamak; ardından tamamlanmış proje analizini sayfa yenilemesinden sonra yeniden açma akışını ele almak.

### 2026-10-25 — Tamamlanan proje analizini yenileme sonrası geri açma

- **Durum:** Tamamlandı; Veri ve Analiz ekranı sayfa yenilendiğinde seçili projenin son tamamlanan toplu analizini yeniden açıyor.
- **Kalıcı okuma sözleşmesi:** Yeni `GET /analysis/agentic/jobs/latest` ucu yalnız proje ilişkisi kalıcı olarak kaydedilmiş, `project-analysis-complete` adımındaki son `COMPLETED` işi döndürüyor. Hiç sonuç yoksa `{item: null}`, tamamlanmış işin sonuç nesnesi geçici olarak okunamıyorsa `503` üretiyor; boş bir sonucu tamamlanmış gibi göstermiyor.
- **Liste sınırından bağımsızlık:** Geri yükleme genel proje işleri endpoint'inin 12 kayıt sınırına bağlı değil. Çok kaynaklı analizde alt işler ana kaydı iş çekmecesi görünümünün dışına itse bile PostgreSQL sorgusu doğrudan proje-job ilişkisinden son ana işi buluyor.
- **Frontend sürekliliği:** Ekran açılışında kalıcı kaynak sırası, üst iş kimliği, tamamlanan/hariç kaynaklar ve kanıt zinciri yeniden kuruluyor. Proje değişimi veya unmount sırasında geciken yanıtlar istek sayacı ve proje kapsamı kontrolüyle yok sayılıyor; sessiz geri yükleme hatası mevcut proje verisini silmiyor.
- **İzolasyon kanıtı:** Backend testi analizli projede son işi ve kapsamı döndürürken aynı workspace içindeki analizsiz ikinci projede `{item: null}` döndüğünü doğruluyor. Frontend mount testi tam sayfa yenilemesi sonrasında sonuç başlığını, üst iş referansını ve `Kaynak → kontroller → Kanıt paketi → İçgörü` zincirini yeniden görünür kılıyor.
- **Doğrulama:** Hedef backend testi `1 passed`; hedef frontend paketleri `61 passed`; tam backend regresyonu `525 passed, 15 skipped`; tam frontend regresyonu `186 passed`; TypeScript/Vite production build başarılı (`447.11 kB` JS, gzip `121.97 kB`; `182.75 kB` CSS, gzip `28.23 kB`).
- **Etkilenen dosyalar:** `backend/app/models/workflow.py`, `backend/app/main.py`, `backend/tests/test_agentic_analysis_execution.py`, `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Son tamamlanan analiz geri yüklenirken kullanıcıya geçmiş çalışmanın zamanı ve kapsam değişikliği bilgisini göstermek; yeni veya kaldırılmış kaynakların eski sonuçla karışmasını engelleyen görünür “son çalışma” ayrımını eklemek.

### 2026-10-25 — Geçmiş analiz ile güncel kaynak kapsamını ayırma

- **Durum:** Tamamlandı; yenileme sonrası geri açılan analiz artık güncel sonuç gibi görünmüyor ve proje kaynaklarındaki değişiklikler eski kanıt paketine karıştırılmıyor.
- **Çalışma kimliği:** Kalıcı workflow `created_at` alanı frontend job sözleşmesine `createdAt` olarak taşındı. Sonuç paneli geri yüklenen kaydı “Son tamamlanan çalışma” etiketi, yerelleştirilmiş başlangıç zamanı ve üst iş kimliğiyle gösteriyor.
- **Kapsam karşılaştırması:** Güncel envanter ile geçmiş `dataset_version_ids` sırası karşılaştırılıyor. Sonradan eklenen analize uygun kaynaklar, artık projede bulunmayan eski kaynaklar ve analize uygunluğu değişen eski kaynaklar ayrı kategorilerde sayılıyor.
- **Yanlış durum koruması:** Envanter yüklenirken “karşılaştırılıyor”, yüklenemezse “karşılaştırılamadı” durumu gösteriliyor; boş geçici envanter yanlışlıkla tüm eski kaynakları kaldırılmış saymıyor. Geçmiş sonuç listesi yalnız kendi kalıcı kapsamını göstermeye devam ediyor, yeni kaynaklar ayrı bir sonraki analiz seçimi olarak kalıyor.
- **Tema ve responsive:** Son çalışma şeridi semantik bilgi/uyarı tokenlarıyla açık ve koyu temaya bağlandı; mobilde zaman ve kapsam açıklaması tek sütuna geçiyor, uzun metin taşmıyor.
- **Doğrulama:** Hedef frontend paketleri `62 passed`; tam frontend regresyonu `187 passed`; TypeScript/Vite production build başarılı (`449.00 kB` JS, gzip `122.57 kB`; `183.88 kB` CSS, gzip `28.38 kB`). Saf kapsam testi yeni, kaldırılmış ve uygunluğu değişmiş kaynakları; mount testi zaman damgasını ve görünür kapsam değişikliği uyarısını doğruluyor.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Geçmiş analiz paneline “güncel olmayan kapsamı yeniden analiz et” eylemi eklemek; yalnız yeni veya uygunluğu yeniden kazanmış kaynakları seçerek yeni bir asenkron çalışma başlatmak.

### 2026-10-25 — Değişen kapsamı ayrı asenkron işte analiz etme

- **Durum:** Tamamlandı; son çalışma panelindeki kapsam farkı doğrudan dar kapsamlı yeni bir analize dönüştürülebiliyor.
- **Kesin seçim kuralı:** Hızlı eylem yalnız geçmiş `dataset_version_ids` içinde bulunmayan güncel uygun kaynakları ve geçmiş sonuçta `excluded` olup şimdi `ELIGIBLE` olan kaynakları seçiyor. Önceden tamamlanan kaynaklar, halen doğrulama bekleyenler ve geçmiş kapsamda sonucu değişmeyen kaynaklar dışarıda kalıyor.
- **Bekleyen kaynak koruması:** Hesaplanan fark ayrıca ekranın güncel `pendingAnalysisSources` kümesiyle kesiştiriliyor. Böylece kayıtlı bir içgörü üzerinden zaten tamamlanmış sayılan kaynak veya başka bir kullanıcı seçimi hızlı eylemin job gövdesine sızmıyor.
- **Asenkron bağlantı:** “N değişen kaynağı analiz et” eylemi mevcut proje analizi job endpoint'ini sıralı `dataset_ids` gövdesiyle kullanıyor. Başlatıldığı anda geçmiş panel çalışma durumuna geçiyor; polling, iş çekmecesi güncellemesi, kapsam görünürlüğü ve tamamlanma davranışı mevcut güvenli akışta kalıyor.
- **UI/UX:** Yeniden uygun hale gelen kaynak sayısı kapsam değişikliği metninde ayrıca gösteriliyor. Eylem masaüstünde kompakt, mobilde tam genişlikte; ikonu ve renkleri açık/koyu tema tokenlarını kullanıyor.
- **Doğrulama:** Hedef frontend paketleri `62 passed`; tam frontend regresyonu `187 passed`; TypeScript/Vite production build başarılı (`449.89 kB` JS, gzip `122.80 kB`; `184.27 kB` CSS, gzip `28.43 kB`). Etkileşim testi tamamlanmış `dataset_sales` kaynağını dışarıda bırakıp POST gövdesinin yalnız yeniden uygun `dataset_review` ve yeni `dataset_comments` kimliklerini taşıdığını doğruluyor.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Arka arkaya yapılan kısmi analizleri tek bir “analiz geçmişi” görünümünde göstermek; her çalışmanın zamanını, kapsamını ve önceki çalışmayla farkını ayrı tutmak.

### 2026-10-25 — Proje analiz geçmişi ve çalışma karşılaştırması

- **Durum:** Tamamlandı; arka arkaya yapılan tam veya kısmi proje analizleri tek bir geçmiş görünümünde, sonuçları birbirine karıştırılmadan gösteriliyor.
- **Backend sözleşmesi:** Yeni `GET /analysis/agentic/jobs/history` ucu proje ilişkili, `project-analysis-complete` adımındaki tamamlanmış ana işleri yeni tarihten eskiye ve en fazla sekiz kayıtla döndürüyor. Sorgu workspace/proje kapsamını koruyor. Tek bir işin sonuç nesnesi okunamazsa o kayıt kullanılamaz olarak işaretleniyor, diğer geçmiş kayıtları engellemiyor.
- **Frontend sürekliliği:** Geçmiş listesi proje değişimi ve geç yanıt yarışlarına karşı ayrı istek sayacıyla yükleniyor. Yeni analiz tamamlandığında liste arka planda yenileniyor; yükleme hatası mevcut sonuç panelini silmiyor ve ayrı yeniden deneme yolu sunuyor.
- **Karşılaştırma:** Her satır çalışma zamanını, tamamlanan/hariç kaynak sayılarını ve kalıcı kaynak kapsamını gösteriyor. En eski kayıt “İlk kayıtlı proje analizi” olarak; sonraki kayıtlar ise bir önceki çalışmaya göre eklenen ve çıkarılan kaynak sayısıyla açıklanıyor.
- **Yeniden açma:** Kullanıcı geçmişteki kullanılabilir bir çalışmayı açtığında üst iş kimliği, kalıcı kapsam, sonuç ve kanıt zinciri o çalışmaya dönüyor; seçili satır “Açık” olarak işaretleniyor ve sonuç bölümü klavye odağı alıyor.
- **Canlı görsel QA:** Yerel bellek içi API üzerinde bir kaynaklı ilk ve iki kaynaklı ikinci analiz oluşturuldu. Koyu temada masaüstü görünüm `1280 px` genişlikte, mobil görünüm `390x844` boyutunda doğrulandı; mobil belge genişliği `390 px`, geçmiş bölümü `358 px` kaldı ve yatay taşma oluşmadı. Eski çalışma canlı arayüzden yeniden açıldı, üst iş kimliği doğru kayda geçti ve konsolda hata/uyarı görülmedi.
- **Doğrulama:** Hedef backend testi `1 passed`; hedef frontend paketleri `64 passed`; tam backend regresyonu `525 passed, 15 skipped`; tam frontend regresyonu `189 passed`; TypeScript kontrolü ve Vite production build başarılı (`454.41 kB` JS, gzip `123.74 kB`; `187.32 kB` CSS, gzip `28.83 kB`).
- **Etkilenen dosyalar:** `backend/app/models/workflow.py`, `backend/app/main.py`, `backend/tests/test_agentic_analysis_execution.py`, `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Geçmiş çalışmaların proje kaynaklarını toplamda ne kadar kapsadığını, hangi güncel kaynakların hiç analiz edilmediğini ve hangilerinin yalnız eski bir kanıt paketine sahip olduğunu ayrı bir kapsam özetiyle göstermek.

### 2026-10-25 — Güncel proje kapsamı ve geçmiş kanıt kapsaması

- **Durum:** Tamamlandı; analiz geçmişi güncel proje kaynaklarının kanıt durumunu ayrı ve doğrulanabilir bir kapsam özetiyle gösteriyor.
- **Sınıflandırma:** Analize uygun güncel kaynaklar “Son çalışmada”, “Yalnız önceki çalışmalarda” ve “Son 8 çalışmada yok” gruplarına ayrılıyor. Sınıflandırma yalnız başarıyla tamamlanan kaynak sonuçlarını kanıt kabul ediyor; seçilmiş fakat hariç kalmış bir kaynak analiz edilmiş sayılmıyor.
- **Kapsam doğruluğu:** Özet her zaman yeni tarihten eskiye sıralı geçmişin ilk kaydını son çalışma olarak kullanıyor. Kullanıcı ekranda daha eski bir çalışmayı açsa bile güncel kapsama ilişkin oran sessizce o eski kayda göre değişmiyor. Son işin sonuç nesnesi okunamıyorsa oran üretilmiyor ve karşılaştırmanın güvenle yapılamadığı açıklanıyor.
- **UI/UX:** Güncel kanıt oranı native `progress` semantiğiyle, üç durum ise sayı ve en fazla iki kaynak adıyla kompakt bir şerit halinde gösteriliyor. Daha fazla kaynak adı sayıyla özetleniyor; analize uygun olmayan kaynaklar oranın dışında tutulup ayrıca açıklanıyor. Yükleme ve hata durumları geçmiş listesini silmeden kendi metinleriyle gösteriliyor.
- **Tasarım bütünlüğü:** Yeni yüzey mevcut tema tokenlarını kullanıyor, kart içinde kart oluşturmuyor ve mobilde üç durum satıra dönüyor. Impeccable taramasının aynı yüzeyde bulduğu eski `3 px` tek taraflı vurgu sınırı `1 px` değerine indirildi; son tarama `[]` sonucu verdi.
- **Canlı görsel QA:** Yerel iki çalışmalı örnekte son çalışma iki güncel kaynağı da kapsarken özet `2/2` ve `%100` gösterdi. Daha eski çalışma açıkken aynı güncel oran korundu. Masaüstü `1280 px` görünümde özet genişliği `1062 px`; mobil `390x844` görünümde belge `390 px`, özet `358 px` ve üç durum satırı oldu. Yatay taşma ve konsol hata/uyarısı görülmedi.
- **Doğrulama:** Hedef frontend paketleri `38 passed`; tam frontend regresyonu `190 passed`; TypeScript kontrolü ve Vite production build başarılı (`457.79 kB` JS, gzip `124.46 kB`; `190.34 kB` CSS, gzip `29.29 kB`). Backend değişmediği için güncel `525 passed, 15 skipped` tabanı korunuyor.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** “Son 8 çalışmada yok” grubundaki uygun kaynakları tek eylemle seçip yalnız bu eksik kapsam için yeni bir asenkron analiz başlatmak; eski kanıtı olan kaynakları kullanıcı istemeden yeniden çalıştırmamak.

### 2026-10-25 — Eksik geçmiş kapsamını tek asenkron işte tamamlama

- **Durum:** Tamamlandı; “Son 8 çalışmada yok” grubundaki uygun kaynaklar kapsam özetinden doğrudan dar bir proje analizine gönderilebiliyor.
- **Kesin seçim kuralı:** Eylem, görünür sekiz çalışmada başarıyla tamamlanmış sonucu olmayan kaynakları ekranın güncel `pendingAnalysisSources` kümesiyle kesiştiriyor. Son çalışmada veya yalnız eski bir çalışmada kanıtı olan kaynaklar, kayıtlı içgörüyle daha önce tamamlanmış kaynaklar ve şu anda uygun olmayan kaynaklar job gövdesine girmiyor.
- **Çift koruma:** Kapsam özeti yalnız hesaplanan eksik kimlikleri ana analiz fonksiyonuna aktarıyor; ana fonksiyon bu kimlikleri POST öncesinde yeniden güncel bekleyen kaynak listesiyle süzüyor. Çalışan analiz sırasında eylem kilitleniyor ve aynı polling/geçmiş yenileme akışı kullanılıyor.
- **UI/UX:** Eylem yüzde göstergesinin yanında kompakt bir ikincil kontrol olarak yer alıyor; gerçek eksik kaynak sayısını yazıyor ve mobilde sarılabilen tam genişlikli düzene geçiyor. Son sekiz çalışmanın dışında kalmasına rağmen kayıtlı analizi bulunan kaynaklarda yeniden çalıştırma yerine açıklayıcı koruma notu gösteriliyor.
- **Regresyon kanıtı:** Entegrasyon testi son çalışmada `dataset_sales`, yalnız eski çalışmada `dataset_review` ve hiç çalışılmamış `dataset_comments` varken POST gövdesinin yalnız `dataset_comments` kimliğini taşıdığını doğruluyor.
- **Canlı doğrulama:** Yerel projeye sentetik `yeni-kanal` kaynağı eklendiğinde özet `2/3`, `%67` ve “1 eksik kaynağı analiz et” gösterdi. Eylemden doğan `job_68fba5dbc3cf` işi yalnız `ds_20971a343500` kapsamıyla tamamlandı; özet ardından 1 son çalışma, 2 eski kanıt ve 0 eksik kaynak gösterdi. `390x844` mobil görünümde belge ve viewport genişliği `390 px`, özet genişliği `358 px` kaldı; yatay taşma ve konsol hata/uyarısı görülmedi.
- **Doğrulama:** Tam frontend regresyonu `190 passed`; TypeScript kontrolü ve Vite production build başarılı (`458.70 kB` JS, gzip `124.66 kB`; `190.74 kB` CSS, gzip `29.34 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmedi; güncel `525 passed, 15 skipped` tabanı ve canlı dar kapsamlı API sonucu korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kısmi bir çalışma tamamlandığında son çalışma oranı düşse bile toplam görünür geçmiş kapsamasını ayrı bir ölçü olarak korumak; “son çalışma tazeliği” ile “son sekiz çalışmada en az bir kanıt” oranlarını birbirine karıştırmadan göstermek.

### 2026-10-25 — Toplam kanıt kapsamı ile son çalışma tazeliğini ayırma

- **Durum:** Tamamlandı; kısmi bir analiz işi artık projenin toplam kanıt kapsamasını gerilemiş gibi göstermiyor.
- **İki ayrı ölçü:** “Toplam kanıt kapsaması” son sekiz görünür çalışmada en az bir başarılı sonucu bulunan güncel uygun kaynakları sayıyor. “Son çalışma tazeliği” yalnız en yeni tamamlanmış işte başarılı sonucu bulunan kaynakları sayıyor. İki oran ayrı native `progress` öğeleri, açık etiketler ve `N/toplam` metinleriyle sunuluyor.
- **Semantik doğruluk:** Hariç sonuçlar iki ölçüde de kanıt sayılmıyor. Yalnız eski bir çalışmada bulunan kaynak toplam kapsamada kalırken son çalışma tazeliğine eklenmiyor; hiç görünür kanıtı olmayan kaynak iki ölçünün dışında kalıp mevcut eksik kapsam eyleminde görünmeye devam ediyor.
- **UI/UX:** Masaüstünde iki ölçer ortak bir hizaya sahip yan yana sütunlarda, mobilde aralarında ince ayırıcı bulunan iki satırda gösteriliyor. Üç kaynak sınıfı aşağıda kaynak adlarıyla korunuyor; yüzde artık tek ve belirsiz bir üst rozet yerine ait olduğu ölçünün yanında bulunuyor.
- **Regresyon kanıtı:** Yenileme entegrasyon testi toplam geçmiş için `2/3 (%67)`, son çalışma için `1/3 (%33)` değerlerini ve her iki progress öğesinin gerçek `value/max` sözleşmesini doğruluyor.
- **Canlı görsel QA:** Üç kaynaklı yerel projede son tek kaynaklı iş açıkken toplam kapsam `3/3 (%100)`, son çalışma tazeliği `1/3 (%33)` gösterildi. Masaüstünde her ölçer `531 px`; `390x844` mobil görünümde özet `358 px`, iki ölçer `358 px` kaldı ve alt alta yerleşti. Belge genişliği `390 px`, konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `38 passed`; tam frontend regresyonu `190 passed`; TypeScript kontrolü ve Vite production build başarılı (`459.50 kB` JS, gzip `124.79 kB`; `191.69 kB` CSS, gzip `29.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend değişmediği için güncel `525 passed, 15 skipped` tabanı korunuyor.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** “Yalnız önceki çalışmalarda” grubundaki kaynaklara son başarılı kanıt zamanını eklemek ve kullanıcı isterse bu eski kanıtları açık bir seçimle ayrı asenkron işte yenilemek; otomatik yeniden çalıştırmamak.

### 2026-10-25 — Eski kanıtları seçerek ayrı işte yenileme

- **Durum:** Tamamlandı; yalnız önceki çalışmalarda kanıtı bulunan kaynakların zamanı görülebiliyor ve kullanıcı seçimiyle dar kapsamlı ayrı bir analiz işi başlatılabiliyor.
- **Kanıt zamanı:** Her eski kaynak, görünür geçmişte kendisini başarıyla tamamlayan en yeni çalışmanın `created_at` zamanı ile eşleştiriliyor. Zaman bulunamaz veya okunamazsa mevcut güvenli tarih fallback metni kullanılıyor; bir kaynağın zamanı diğerine kopyalanmıyor.
- **Açık seçim:** Eski kaynaklar native checkbox kontrolleriyle listeleniyor. Kullanıcı tek tek seçim yapabiliyor, tümünü seçebiliyor veya seçimi temizleyebiliyor; eylem gerçek seçim sayısını gösteriyor ve boş seçimde ya da çalışan iş sırasında kilitleniyor.
- **Filtre izolasyonu:** Normal, eksik-kapsam ve değişen-kapsam analizleri daha önce analiz edilmiş kaynakları dışarıda bırakan mevcut `pendingAnalysisSources` filtresini koruyor. Yalnız eski-kanıt yenileme eylemi açık biçimde ikinci moda geçiyor; bu mod da gönderilecek kimlikleri güncel `eligibleAnalysisSources` listesiyle yeniden süzüyor. Böylece uygun olmayan veya proje dışı bir kimlik gönderilemiyor.
- **Canlı uçtan uca doğrulama:** İki eski kaynaktan `bolgesel-satislar` seçimi kaldırıldı ve yalnız `musteri-geri-bildirimleri` yenilendi. Tamamlanan `job_0c6bc3ea0718` işinin kalıcı kapsamı yalnız `ds_3423fae043b2` kimliğini taşıdı. Yeni son çalışma bir kaynak gösterirken diğer iki kaynak eski kanıt grubunda kaldı.
- **CSS dayanıklılığı:** Canlı QA sırasında analiz geçmişinin genel `li` seçicisinin iç içe seçim listesini üç kolonlu timeline satırına çevirdiği görüldü. Yeni liste satırları yerel olarak sıfırlandı; masaüstünde iki `429 px` seçim satırı, mobilde iki `358 px` satır elde edildi. `390x844` mobil belgede yatay taşma, konsol hata veya uyarısı oluşmadı.
- **Doğrulama:** Hedef frontend paketleri `38 passed`; tam frontend regresyonu `190 passed`; TypeScript kontrolü ve Vite production build başarılı (`461.42 kB` JS, gzip `125.23 kB`; `193.86 kB` CSS, gzip `29.82 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmedi; canlı API mevcut seçili-kapsam sözleşmesiyle tek kaynaklı işi tamamladı ve güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Yenilenen kaynak için yeni çalışma ile önceki başarılı kanıt paketini karşılaştırıp içgörünün değişip değişmediğini görünür kılmak; aynı `insight_id` yeniden kullanıldıysa “yeniden doğrulandı”, değiştiyse “yeni içgörü” olarak göstermek.

### 2026-10-25 — Yenilenen kanıtın önceki içgörüyle karşılaştırılması

- **Durum:** Tamamlandı; her tamamlanan kaynak sonucu aynı kaynağın kendisinden önceki en yakın başarılı kanıtıyla karşılaştırılıyor.
- **Karşılaştırma durumları:** İki kalıcı `insight_id` aynıysa “Yeniden doğrulandı”, farklıysa “Yeni içgörü”, önceki başarılı sonuç yoksa “İlk kanıt paketi”, iki sonuçtan en az biri kalıcı içgörü kimliği taşımıyorsa “Karşılaştırma sınırlı” gösteriliyor. Kimlik bulunmadığında benzerlik hakkında tahmin üretilmiyor.
- **Zaman sırası:** Açık çalışma geçmiş listesinde bulunuyorsa yalnız ondan daha eski kayıtlar karşılaştırmaya alınır. Böylece kullanıcı eski bir çalışmayı açtığında daha yeni bir sonuç yanlışlıkla “önceki kanıt” sayılmaz. Yeni tamamlanan iş henüz yenilenen geçmiş listesine girmediyse mevcut geçmişin en yeni uygun kaydı güvenli biçimde önceki sonuç olur.
- **Görünür kanıt:** Sonuç satırında durum etiketi, kararın dayandığı açıklama ve varsa önceki kanıt zamanı gösteriliyor. Ham kimlikler kullanıcı metnine taşınmıyor; iş kimliği ve mevcut kanıt zinciri ayrı kalmaya devam ediyor.
- **Regresyon koruması:** Saf karşılaştırma testi aynı kimlik, farklı kimlik, eksik kimlik ve ilk kanıt durumlarını tek pakette doğruluyor. Ayrıca araya daha yeni bir çalışma koyarak eski çalışma açıldığında yalnız daha eski kayıtların kullanıldığını kanıtlıyor. Yenileme entegrasyonu gerçek aynı kimlik örneğinde “Yeniden doğrulandı” metnini doğruluyor.
- **Canlı görsel QA:** Son `musteri-geri-bildirimleri` yenilemesi önceki çalışmayla aynı içgörü kimliğini taşıdığı için “Yeniden doğrulandı” ve `25 Eki 2026 18:35` önceki kanıt zamanını gösterdi. Daha eski iki kaynaklı çalışma açıldığında satış kaynağı yeniden doğrulanırken geri bildirim kaynağı “İlk kanıt paketi” kaldı; daha yeni yenileme sonucu geçmişe sızmadı. Masaüstünde karşılaştırma satırı `992 px`; mobil `390x844` görünümde iki satır `288 px` ve belge `390 px` kaldı. Konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`463.29 kB` JS, gzip `125.74 kB`; `194.82 kB` CSS, gzip `29.95 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz geçmişi satırlarında her çalışmanın yeniden doğrulanan, yeni içgörü üreten, ilk kez kanıtlanan ve karşılaştırılamayan kaynak sayılarını özetlemek; sonucu açmadan değişim olan çalışmaları taranabilir kılmak.

### 2026-10-25 — Analiz geçmişinde kanıt değişimi özeti

- **Durum:** Tamamlandı; her analiz çalışmasının kanıt karşılaştırma sonucu artık çalışma açılmadan timeline satırında taranabiliyor.
- **Özet sözleşmesi:** Her tamamlanan çalışma kendi kaynak sonuçlarını yalnız kendisinden daha eski başarılı kanıtlarla karşılaştırıyor. Satırda sıfır olmayan “Yeni içgörü”, “Yeniden doğrulandı”, “İlk kanıt” ve “Karşılaştırılamadı” sayıları gösteriliyor; boş kategoriler görsel gürültü oluşturmuyor.
- **Kronoloji güvenliği:** Sayısal özet mevcut kaynak karşılaştırma yardımcısını kullanıyor. Böylece eski bir çalışma açıkken daha yeni işler geçmiş kanıt sayılmıyor ve timeline ile açılan sonuç paneli aynı sınıflandırmayı üretiyor.
- **UI/UX:** Özetler rozet kalabalığı yerine küçük semantik renk noktaları ve kısa metinlerle çalışma kapsamının altında yer alıyor. Masaüstünde dört satırın özet genişliği `905–921 px`; `390x844` mobil görünümde her satır `326 px`, belge genişliği `390 px` kaldı ve yatay taşma oluşmadı.
- **Canlı doğrulama:** Yerel dört çalışmalı geçmiş sırasıyla `1 yeniden doğrulandı`, `1 ilk kanıt`, `1 yeniden doğrulandı + 1 ilk kanıt` ve `1 ilk kanıt` gösterdi. Tarayıcı konsolunda hata veya uyarı görülmedi.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`464.25 kB` JS, gzip `125.98 kB`; `195.59 kB` CSS, gzip `30.05 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz geçmişine “Değişiklik olanlar” görünümü ekleyerek yeni içgörü veya sınırlı karşılaştırma içeren çalışmaları tek seçimle süzmek; varsayılan görünümde tüm kronolojiyi korumak.

### 2026-10-25 — Analiz geçmişinde değişiklik filtresi

- **Durum:** Tamamlandı; kullanıcı tüm kronoloji ile yalnız dikkat gerektiren çalışmalar arasında tek seçimle geçiş yapabiliyor.
- **Filtre sözleşmesi:** “Değişiklik olanlar” görünümü yalnız en az bir yeni içgörü veya kalıcı kimlik eksikliği nedeniyle sınırlı karşılaştırma içeren çalışmaları gösteriyor. Yeniden doğrulanan ve ilk kanıt üreten çalışmalar tam geçmişte kalıyor; varsayılan görünüm “Tüm çalışmalar”.
- **Kronoloji koruması:** Filtrelenmiş satırın kapsam farkı görünür komşuya göre değil, tam geçmişteki gerçek önceki çalışmaya göre hesaplanıyor. Sonuç paneli, açık çalışma ve mevcut backend geçmiş sözleşmesi değişmedi.
- **Erişilebilirlik ve boş durum:** İki seçenek `aria-pressed` kullanan isimlendirilmiş bir kontrol grubu olarak sunuluyor. Her seçenek gerçek çalışma sayısını gösteriyor; eşleşme yoksa “yeni içgörü veya sınırlı karşılaştırma içeren çalışma yok” açıklaması çıkıyor ve tüm geçmişe dönüş görünür kalıyor.
- **Canlı görsel QA:** Yerel dört çalışmalı geçmişte “Tüm çalışmalar 4” ve “Değişiklik olanlar 0” gösterildi. Filtre sıfır satıra ve açıklayıcı boş duruma geçti; tüm görünüm yeniden seçildiğinde dört satır geri geldi. `390x844` mobil görünümde kontrol `358 px`, iki hedef `176x44 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Masaüstü notu:** Yeni filtre kendi `1062 px` sınırında taşmıyor. Canlı `1280 px` görünümde uygulama kabuğunun daha önceki içerik minimum genişliğinden kaynaklanan `27 px` genel yatay taşma ayrıca tespit edildi; bu filtre adımına karıştırılmadan sıradaki mikro düzeltmeye ayrıldı.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`465.24 kB` JS, gzip `126.24 kB`; `197.06 kB` CSS, gzip `30.21 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** `1280 px` masaüstünde ana içerik flex öğesinin minimum genişliğini ve taşmaya neden olan alt yüzeyi izole edip uygulama kabuğundaki `27 px` yatay taşmayı davranış değişikliği oluşturmadan kaldırmak.

### 2026-10-25 — Uygulama kabuğu ve analiz konsolu yatay taşma düzeltmesi

- **Durum:** Tamamlandı; masaüstü ve tablet kırılımlarında uygulama belgesi artık viewport dışına taşmıyor.
- **Kök neden:** Ana flex içerik varsayılan `min-width:auto` nedeniyle içeriğin minimum genişliğine tutunuyor, sol menüyü daraltıyor ve kabuğu `27 px` büyütüyordu. Ana içeriğe `min-width:0` verilerek kullanılabilir alana güvenle küçülmesi sağlandı.
- **Analiz konsolu eşikleri:** Üç kolonlu konsolun gerçek minimum genişliği sol menü ve sayfa dolgusu hesaba katıldığında `1280 px` ekrana sığmıyordu. Konsol `1400 px` altında iki, `900 px` altında tek kolona geçiyor; sonraki adım paneli iki kolonlu düzende tam satır kullanıyor.
- **Tablet üst çubuğu:** `768–900 px` aralığında üst çubuk dikey yerleşiyor ve eylemler kendi satırında sarılıyor. Böylece proje seçici, veri ekleme, tema ve profil kontrolleri ana içerik sınırının dışına çıkmıyor.
- **Canlı ölçüm:** `1440`, `1280`, `1024`, `768` ve `390 px` viewport’ların tamamında `documentWidth === viewportWidth` doğrulandı. `1280 px` görünümde sol menü `264 px`, ana içerik `1016 px`, analiz konsolu iki kolon; `768 px` görünümde sol menü `76 px`, ana içerik `692 px`, konsol tek kolon kaldı.
- **Görsel QA:** `768x800` koyu tema ekranında üst çubuk, aşama göstergesi, kaynak grubu, veri önizleme tablosu ve eylemler örtüşmeden görüntülendi. Tablo kendi panelinde kaldı; tarayıcı konsolu hata/uyarı listesi boştu.
- **Doğrulama:** Tam frontend regresyonu `191 passed`; TypeScript/Vite production build başarılı (`465.24 kB` JS, gzip `126.24 kB`; `197.47 kB` CSS, gzip `30.29 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Değişiklik içeren bir geçmiş çalışma açıldığında yeni içgörü ve sınırlı karşılaştırma kaynaklarını sonuç listesinin üzerinde kısa bir odak özetiyle göstermek; kaynak sırasını ve kanıt zincirini değiştirmemek.

### 2026-10-26 — Analiz sonucunda değişiklik odağı

- **Durum:** Tamamlandı; yeni içgörü veya sınırlı karşılaştırma içeren kaynaklar sonuç listesinden önce kısa bir odak özetinde görülebiliyor.
- **Kesin kapsam:** Odak yalnız `new_insight` ve `not_comparable` durumlarını içeriyor. Yeniden doğrulanan ve ilk kez kanıtlanan kaynaklar olağan sonuç akışında kalıyor; bandın dikkat anlamı sulandırılmıyor.
- **Kaynak eşleştirmesi:** Karşılaştırma sonucu kalıcı `dataset_id` üzerinden aynı çalışmanın kaynak adına bağlanıyor. Özet kaynakları yeniden sıralamıyor; aşağıdaki sonuç listesi, kanıt zinciri ve iş kimlikleri mevcut sırada korunuyor.
- **UI/UX:** Kart içinde kart oluşturmayan ince bir bant, toplam yeni içgörü/sınırlı karşılaştırma sayısını ve ilgili kaynak adlarını gösteriyor. Bilgi ve uyarı durumları küçük semantik renk noktalarıyla ayrılıyor; ayrıntıların kaynak satırlarında bulunduğu açıkça belirtiliyor.
- **Regresyon kanıtı:** Saf yardımcı testi aynı paketteki “Değişen” kaynağını yeni içgörü, “Sınırlı” kaynağını karşılaştırma sınırlaması olarak doğru sırada döndürüyor. Yenileme entegrasyonu gerçek kimlik değişimi fixture’ında “Değişiklik odağı · 1 yeni içgörü · Satışlar” yüzeyini, timeline filtresindeki `1` sayısını ve kaynak satırındaki “Yeni içgörü” durumunu birlikte doğruluyor.
- **Canlı QA:** Yerel mevcut çalışma yalnız yeniden doğrulama içerdiği için odak bandı görünmedi; bu durum yanlış pozitif koruması olarak doğrulandı. Masaüstünde sonuç listesi `902 px` ve belge `1280 px`; `390x844` mobil görünümde liste `324 px`, belge `390 px` kaldı. Konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`466.37 kB` JS, gzip `126.46 kB`; `198.74 kB` CSS, gzip `30.42 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Odak özetindeki her kaynak adını klavye erişilebilir bir atlama kontrolüne dönüştürmek; seçildiğinde kaynak sırasını değiştirmeden ilgili sonuç satırına kaydırıp odağı taşımak.

### 2026-10-26 — Değişiklik odağından kaynak sonucuna erişilebilir atlama

- **Durum:** Tamamlandı; değişiklik odağındaki her kaynak, kendi ayrıntılı sonuç satırına doğrudan geçiş sağlayan klavye erişilebilir bir komut taşıyor.
- **Etkileşim sözleşmesi:** Kaynak özeti native `button` olarak çalışıyor; tıklama, Enter ve Space aynı davranışı üretir. Komut kalıcı `dataset_id` ile oluşturulan hedef kimliğini bulur, satırı görünür alanın merkezine getirir ve odağı satıra taşır.
- **Odak görünürlüğü:** Sonuç satırları doğal sekme sırasına eklenmeden `tabIndex=-1` ile programatik odak alıyor. Hedef satır odaklandığında semantik bilgi rengiyle görünür çerçeve gösteriliyor; kullanıcı hangi ayrıntıya geldiğini kaybetmiyor.
- **Sıra koruması:** Atlama işlemi DOM veya kaynak sırasını değiştirmiyor. Sonuç listesi, kanıt zinciri, karşılaştırma açıklaması ve iş kimliği aynı yerde kalıyor.
- **UI/UX:** Her atlama kontrolü kaynak adı, karşılaştırma durumu ve aşağı yönlü Lucide ikonu taşıyor. Mobilde kontrol en az `44 px` yüksekliğe ve tam satır genişliğine çıkıyor; masaüstünde kompakt kalıyor.
- **Regresyon kanıtı:** Yenileme entegrasyon testi “Satışlar sonucuna git: Yeni içgörü” komutunu çalıştırıyor, hedef satırın `tabIndex=-1` olduğunu ve `document.activeElement` değerinin doğru kaynak satırına geçtiğini doğruluyor.
- **Canlı QA:** Yerel çalışma değişiklik üretmediği için atlama komutu doğru biçimde görünmedi. Buna rağmen mevcut sonuç satırının kalıcı kaynak kimliği, benzersiz hedef `id` değeri ve `tabIndex=-1` sözleşmesi doğrulandı. Masaüstünde hedef `902 px`, belge `1280 px`; `390x844` mobil görünümde hedef `324 px`, belge `390 px` kaldı. Konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`466.87 kB` JS, gzip `126.61 kB`; `199.28 kB` CSS, gzip `30.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kaynak karşılaştırmasındaki “Önceki kanıt” zamanını, ilgili eski analiz çalışmasını açan güvenli bir yerel komuta dönüştürmek; yeni çalışma ile eski kanıt arasında iş kimliği tahmini yapmadan geçiş sağlamak.

### 2026-10-26 — Önceki kanıt çalışmasına doğrudan geçiş

- **Durum:** Tamamlandı; kaynak karşılaştırmasındaki önceki kanıt zamanı artık kanıtı üreten geçmiş çalışmayı doğrudan açıyor.
- **Kimlik güvenliği:** Geçiş tarih veya liste konumundan çalışma tahmin etmiyor. Karşılaştırma yardımcısının ürettiği kalıcı `previousJobId`, görünür geçmişte aynı kimliği ve kullanılabilir sonucu taşıyan kayıtla birebir eşleştiriliyor; eşleşme yoksa komut gösterilmiyor.
- **Etkileşim ve odak:** Zaman native `button` olarak çalışıyor, tarih semantiği `<time>` ile korunuyor ve Lucide yön ikonu taşıyor. Mobilde dokunma hedefi `44 px`, masaüstünde kompakt. Açılan çalışma mevcut geçmiş açma akışını kullanıyor; iş kimliği, kapsam, sonuçlar ve timeline aktif durumu birlikte yenilenip odak sonuç paneline geçiyor.
- **Regresyon kanıtı:** Yenileme entegrasyonu en yeni çalışmadaki “Satışlar” karşılaştırmasından `job_project_old` çalışmasını açıyor, tam ISO zamanını, aktif timeline kaydını ve sonuç paneli odağını doğruluyor. Aynı test timeline komutuyla en yeni çalışmaya dönüşü de kapsıyor.
- **Canlı QA:** Yerel en yeni `job_0c6bc3ea0718` çalışmasındaki bağlantı doğrudan önceki `job_f677f44be4f3` çalışmasını açtı; timeline aktif satırı ve sonuç paneli odağı eşleşti. `390x844` görünümde sonuç paneli `358 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef entegrasyon paketi `6 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`467.34 kB` JS, gzip `126.73 kB`; `199.86 kB` CSS, gzip `30.57 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Önceki kanıta geçişten sonra kullanıcının geldiği yeni çalışmaya ve aynı kaynak karşılaştırmasına tek komutla dönebilmesini sağlayan geçici, erişilebilir bir “Karşılaştırmaya dön” yolu eklemek.

### 2026-10-26 — Kanıt karşılaştırmasına bağlamlı geri dönüş

- **Durum:** Tamamlandı; önceki kanıt çalışmasına geçen kullanıcı geldiği çalışma ve aynı kaynak karşılaştırmasına tek komutla dönebiliyor.
- **Geçici bağlam:** Geri dönüş hedefi yalnız istemci oturumunda çalışma kimliği, kapsam, sonuç anlık görüntüsü ve kalıcı `dataset_id` ile tutuluyor. Proje değişimi, yeni analiz başlangıcı veya timeline üzerinden normal çalışma seçimi bu geçici bağlamı temizliyor.
- **Etkileşim:** Eski çalışmanın sonuç başlığında kart oluşturmayan ince bir gezinme satırı “Karşılaştırmaya dön”, kaynak adı ve hedef çalışma zamanını gösteriyor. Native düğme masaüstü ve mobilde en az `44 px` hedef, görünür klavye odağı ve Lucide geri ikonu taşıyor.
- **Kesin dönüş:** Komut geldiği çalışmanın kaydedilmiş iş kimliği, kapsamı ve sonucunu açıyor; ardından genel panel yerine aynı kaynak satırını kaydırıp programatik olarak odaklıyor. Dönüş tamamlanınca kontrol kendini kaldırıyor.
- **Regresyon kanıtı:** Yenileme entegrasyonu `job_project_latest → job_project_old → job_project_latest` akışını, iki timeline aktif durumunu, geri dönüş kontrolünün metnini, doğru kaynak odağını ve dönüş sonrası kontrolün temizlenmesini doğruluyor. Timeline ile bağımsız gezinmenin eski dönüş bağlamını taşımadığı da aynı testte kapsanıyor.
- **Canlı QA:** Yerel akış `job_0c6bc3ea0718 → job_f677f44be4f3 → job_0c6bc3ea0718` olarak doğrulandı; dönüş odağı `analysis-result-ds_3423fae043b2` oldu. `390x844` görünümde komut `324x45 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef entegrasyon paketi `6 passed`; tam frontend regresyonu `191 passed`; TypeScript kontrolü ve Vite production build başarılı (`468.32 kB` JS, gzip `126.98 kB`; `200.63 kB` CSS, gzip `30.63 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Bir kaynakta art arda birden fazla eski kanıta gidildiğinde en yeni karşılaştırma bağlamını kaybetmemek için tek hedefi küçük ve sınırlı bir geri dönüş zincirine dönüştürmek.

### 2026-10-26 — Sınırlı çok adımlı kanıt dönüş zinciri

- **Durum:** Tamamlandı; art arda açılan eski kanıt çalışmalarının dönüş bağlamları tek hedef yerine küçük bir yığında korunuyor.
- **Sınır sözleşmesi:** Zincir en fazla dört dönüş hedefi taşıyor. Sınır aşılırsa en yeni karşılaştırmanın başlangıç hedefi korunuyor; yalnız aradaki en eski basamak düşüyor. Böylece bellek büyümesi sınırlı kalırken başlangıca dönüş yolu kaybolmuyor.
- **Adım davranışı:** Her “Önceki kanıt” geçişi o an açık çalışma, kapsam, sonuç ve kaynak kimliğini zincire ekliyor. “Karşılaştırmaya dön” yalnız son basamağı tüketiyor, ilgili kaynak satırına odaklanıyor ve daha eski hedefler kaldıysa kontrolü görünür tutuyor.
- **UI/UX:** Tek basamakta mevcut sade görünüm korunuyor. Birden fazla hedef olduğunda komut, anlık hedefin kaynak/zaman bilgisinin yanında “2 dönüş adımı” gibi toplam zincir derinliğini hem görünür metinde hem erişilebilir adında bildiriyor.
- **Regresyon kanıtı:** Yeni saf test altı hedefi varsayılan dört sınırına indirip başlangıç `job_1` ile son üç hedefin korunduğunu ve tek hedef sınırının başlangıcı tuttuğunu doğruluyor. Mevcut iki yönlü entegrasyon geçiş ve temizlik davranışını koruyor.
- **Canlı QA:** Yerel zincir `job_0c6bc3ea0718 → job_f677f44be4f3 → job_ea473832066d` olarak ilerledi; arayüz `2 dönüş adımı` gösterdi. İki geri dönüş sırasıyla `ds_c429dd1404eb` ve `ds_3423fae043b2` satırlarını odakladı. `390x844` görünümde komut `324x45 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`468.64 kB` JS, gzip `127.11 kB`; `200.63 kB` CSS, gzip `30.63 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Zincirde birden fazla basamak varken tek-adım geri dönüşü koruyup başlangıçtaki karşılaştırmaya doğrudan dönen ayrı, erişilebilir bir komut eklemek.

### 2026-10-26 — Karşılaştırma zincirinin başlangıcına doğrudan dönüş

- **Durum:** Tamamlandı; birden fazla dönüş basamağı olduğunda kullanıcı ara çalışmaları tek tek açmadan ilk karşılaştırmaya dönebiliyor.
- **Koşullu komut:** “Başlangıca dön” yalnız zincir derinliği ikiden büyük veya eşit olduğunda gösteriliyor. Tek basamaklı karşılaştırmada ikinci kontrol oluşmuyor ve mevcut sade geri dönüş davranışı değişmiyor.
- **Hedef güvenliği:** Başlangıç hedefi sınırlı zincirin ilk elemanından seçiliyor; çalışma zamanı veya liste sırası üzerinden tahmin edilmiyor. Komut ilk çalışma/kaynak bağlamını açıyor, tüm zinciri temizliyor ve başlangıçtaki kaynak satırını programatik olarak odaklıyor.
- **UI/UX:** Masaüstünde tek-adım ve başlangıç komutları aynı ince gezinme bandında yan yana; mobilde iki ayrı tam genişlikli `44 px+` satıra dönüşüyor. Komut kaynak adı, çalışma zamanı, Lucide geçmiş ikonu ve kaynak özelindeki erişilebilir adını koruyor.
- **Regresyon kanıtı:** Saf hedef seçimi testi çok adımlı zincirde “previous” için son, “origin” için ilk işi ve boş zincirde güvenli `undefined` sonucunu doğruluyor. Yenileme entegrasyonu tek basamakta başlangıç komutunun oluşmadığını doğruluyor.
- **Canlı QA:** `job_0c6bc3ea0718 → job_f677f44be4f3 → job_ea473832066d` zincirinde başlangıç komutu doğrudan `job_0c6bc3ea0718` çalışmasına ve `analysis-result-ds_3423fae043b2` satırına döndü; ara çalışma açılmadı ve gezinme bandı temizlendi. `390x844` görünümde iki komut `324x45 px` ve `324x46 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`469.46 kB` JS, gzip `127.25 kB`; `201.08 kB` CSS, gzip `30.69 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kaynak karşılaştırması satırında, açık kanıtın o kaynağın görünür başarılı kanıt geçmişindeki konumunu ve toplam paket sayısını kısa biçimde göstermek; kullanıcı eskiye gitmeden zincirin derinliğini anlayabilsin.

### 2026-10-26 — Kaynak kanıt paketinin görünür geçmiş konumu

- **Durum:** Tamamlandı; açık kaynak sonucu kendi başarılı kanıt zincirindeki sırasını ve görünür toplam paket sayısını gösteriyor.
- **Kronoloji sözleşmesi:** Konum hesabı yalnız aynı `dataset_id` için başarılı sonuç taşıyan görünür çalışmaları yeni tarihten eskiye sayıyor. Hariç bırakılan veya sonuç üretmeyen çalışmalar toplamı büyütmüyor.
- **Açık çalışma güvenliği:** Açık iş görünür geçmiş dizisinde henüz yer almıyorsa mevcut kanıt ilk sıraya güvenle ekleniyor. Böylece yenileme yarışı sırasında konum kaybolmuyor veya `0/N` üretilmiyor.
- **UI/UX:** Kaynak karşılaştırmasının hemen altında `Görünür geçmiş: 1/2 kanıt paketi · en yeniden eskiye` biçiminde kısa bir sıra açıklaması yer alıyor. Sayılar sekmeli rakamlarla hizalanıyor ve mevcut semantik eylem rengi kullanılıyor.
- **Regresyon kanıtı:** Saf yardımcı testleri en yeni, ara, geçmişte bulunmayan ve iş kimliği olmayan durumları kapsıyor. Yenileme entegrasyonu en yeni kaynak sonucunda `1/2`, doğrudan açılan eski çalışmada `2/2` değerini doğruluyor.
- **Canlı QA:** Yerel `job_0c6bc3ea0718` çalışmasında `1/2`, önceki `job_f677f44be4f3` çalışmasında `2/2` göründü. `390x844` mobil görünümde etiket `260 px`, kaynak satırı `324 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`469.86 kB` JS, gzip `127.38 kB`; `201.33 kB` CSS, gzip `30.73 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Konum bilgisini, yalnız aynı kaynağın görünür başarılı kanıt çalışmalarını zamanlarıyla açıp kapatan erişilebilir ve kompakt bir kronoloji özetine dönüştürmek.

### 2026-10-26 — Kaynak özelinde açılabilir kanıt kronolojisi

- **Durum:** Tamamlandı; birden fazla başarılı kanıt paketi olan kaynaklar kendi tarih sıralarını sonuç satırından açıp kapatabiliyor.
- **Kesin kaynak kapsamı:** Kronoloji yalnız aynı kalıcı `dataset_id` için sonuç üreten görünür çalışmaları yeni tarihten eskiye listeliyor. Projedeki diğer kaynaklar, hariç sonuçlar ve sonuç nesnesi olmayan işler listeye karışmıyor.
- **Kimlik ve zaman güvenliği:** Her tarih kalıcı üst iş kimliğiyle eşleşiyor; seçim tarih veya sıra tahmini yapmadan mevcut geçmiş açma akışını kullanıyor. Açık iş geçmişe henüz yansımadıysa kendi başlangıç zamanı ile ilk sıraya ekleniyor; eksik veya okunamayan zaman mevcut güvenli metinle gösteriliyor.
- **UI/UX:** Birden fazla paket varsa native `details/summary` kontrolü kapalı başlıyor; `1/2` konumu, yön oku ve erişilebilir aç/kapa adı taşıyor. Açılan çizgisel listede sıra numarası, yerelleştirilmiş zaman ve mevcut paket için “Şu an açık” durumu gösteriliyor. Tek paketli kaynak gereksiz bir açılabilirlik sinyali almadan kısa konum metnini koruyor.
- **Etkileşim:** Eski veya yeni bir tarih native düğme olarak tam çalışma kimliğini açıyor ve mevcut sınırlı geri dönüş zincirine katılıyor. Önceki kanıt kısa yolu korunarak iki yüzey aynı güvenli gezinme fonksiyonunu kullanıyor.
- **Regresyon kanıtı:** Saf testler tarih sırasını, açık iş işaretini, eksik geçmişe yeni iş eklemeyi ve iş kimliği olmayan durumu kapsıyor. Yenileme entegrasyonu kapalı başlangıcı, iki satırlı açılmış listeyi, mevcut paket etiketini, ISO zamanı ve kronoloji düğmesiyle eski işe geçişi doğruluyor.
- **Canlı QA:** `job_0c6bc3ea0718` çalışmasında kronoloji `25 Eki 2026 18:49 · Şu an açık` ve `25 Eki 2026 18:35` satırlarını gösterdi; eski tarih `job_f677f44be4f3` çalışmasını açtı ve konum `2/2` oldu. Koyu temada semantik metin/sınır renkleri doğrulandı. `390x844` mobil görünümde özet ve tarih eylemi `44 px`, liste `260 px`, kaynak satırı `324 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`471.20 kB` JS, gzip `127.65 kB`; `204.00 kB` CSS, gzip `31.06 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kaynak kronolojisindeki her kanıt zamanına, bir önceki başarılı pakete göre “İlk kanıt”, “Yeniden doğrulandı”, “Yeni içgörü” veya “Karşılaştırma sınırlı” durumunu eklemek; tarih listesini karar vermeye daha elverişli hale getirmek.

### 2026-10-26 — Kanıt kronolojisinde paket değişim durumları

- **Durum:** Tamamlandı; kaynak kronolojisindeki her tarih artık kendisinden önceki başarılı pakete göre kanıt değişim durumunu gösteriyor.
- **Tek sınıflandırma kaynağı:** Kronoloji ayrı bir karşılaştırma kuralı üretmiyor. Her tarih için mevcut `projectAnalysisEvidenceComparisons` yardımcısı kullanılıyor; ana kaynak sonucu, proje geçmişi özeti ve kronoloji aynı “İlk kanıt paketi”, “Yeniden doğrulandı”, “Yeni içgörü” ve “Karşılaştırma sınırlı” sözleşmesini paylaşıyor.
- **Kronolojik doğruluk:** En eski başarılı paket “İlk kanıt paketi” olarak işaretleniyor. Sonraki paketler yalnız kendilerinden daha eski ilk başarılı paketle karşılaştırılıyor; daha yeni çalışmalar geçmişteki bir satırın durumunu değiştirmiyor.
- **UI/UX:** Yerelleştirilmiş zamanın altında küçük semantik nokta ve durum etiketi gösteriliyor. Yeni içgörü bilgi, yeniden doğrulama ve ilk kanıt başarı, sınırlı karşılaştırma uyarı tokenını kullanıyor. Açık paket için ayrı “Şu an açık” durumu korunuyor; tarih düğmesinin erişilebilir adı karşılaştırma sonucunu da içeriyor.
- **Regresyon kanıtı:** Saf timeline testi üç çalışmayı sırasıyla `Yeni içgörü → Yeniden doğrulandı → İlk kanıt paketi`, kimliği eksik zinciri `Karşılaştırma sınırlı → İlk kanıt paketi` olarak doğruluyor. Yenileme entegrasyonu en yeni ve eski çalışma görünümlerinde aynı tarih/durum çiftlerini ve güncellenmiş erişilebilir düğme adını kapsıyor.
- **Canlı QA:** `musteri-geri-bildirimleri` kronolojisi en yeni paketi “Yeniden doğrulandı”, eski paketi “İlk kanıt paketi” olarak gösterdi. `job_f677f44be4f3` açıldığında etiketler değişmeden kaldı ve “Şu an açık” işareti eski pakete taşındı. `390x844` koyu tema görünümünde liste `260 px`, kaynak satırı `324 px`, belge `390 px`, tarih eylemi `44 px` kaldı; etiketler sağ eylemlerle çakışmadı ve konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`471.78 kB` JS, gzip `127.81 kB`; `204.79 kB` CSS, gzip `31.12 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kronolojiden başka bir kanıt paketine geçildiğinde genel sonuç paneli yerine aynı kaynak satırını odaklamak ve açık paketi `aria-current` ile yardımcı teknolojilere bildirmek; kaynak bağlamını geçiş boyunca korumak.

### 2026-10-26 — Kronoloji geçişinde kaynak odağı ve açık paket semantiği

- **Durum:** Tamamlandı; kaynak kronolojisinden seçilen kanıt paketi açıldığında kullanıcı aynı kaynak satırında kalıyor ve açık tarih yardımcı teknolojilere bildiriliyor.
- **Dar etkileşim kapsamı:** Kronoloji tarihleri mevcut geçmiş açma fonksiyonuna yalnız `focusSource` niyeti iletiyor. Kaynak satırı kalıcı `dataset_id` ile bulunup kaydırılıyor ve programatik odak alıyor. “Önceki kanıt” kısa yolunun mevcut genel sonuç paneli odağı değiştirilmedi.
- **Erişilebilirlik:** Açık tarih satırı `aria-current="true"` taşıyor; diğer tarihler bu niteliği taşımıyor. Çalışma değiştiğinde işaret yeni açık pakete taşınıyor, görünür “Şu an açık” metniyle aynı kaynaktan besleniyor.
- **Odak görünürlüğü:** Kaynak sonucu mevcut `tabIndex=-1` ve görünür odak çerçevesini kullanıyor; doğal sekme sırasına yeni bir durak eklenmiyor. Geri dönüş zinciri yine geldiği çalışma ve aynı kaynağa odaklanıyor.
- **Regresyon kanıtı:** Yenileme entegrasyonu en yeni çalışmada ilk kronoloji satırının current olduğunu, eski tarih düğmesinden sonra ikinci satırın current olduğunu ve `document.activeElement` değerinin `dataset_sales` sonuç satırına taşındığını doğruluyor.
- **Canlı QA:** `job_0c6bc3ea0718 → job_f677f44be4f3` kronoloji geçişinde `aria-current` ilk tarihten ikinci tarihe taşındı; aktif eleman `analysis-result-ds_3423fae043b2` oldu. “Karşılaştırmaya dön” güncel işi yeniden açtı. Tarayıcı konsolunda hata veya uyarı görülmedi.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`471.84 kB` JS, gzip `127.84 kB`; `204.79 kB` CSS, gzip `31.12 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Açık kaynak kronolojisinde daha yeni ve daha eski komşu paketleri belirleyip yalnız mevcut olduğunda kompakt önceki/sonraki kanıt komutları sunmak; tarih listesini taramadan ardışık incelemeyi hızlandırmak.

### 2026-10-26 — Komşu kanıt paketleri arasında hızlı gezinme

- **Durum:** Tamamlandı; açık kaynak kronolojisi, yalnız mevcut olan daha yeni ve daha eski komşu kanıt paketlerine doğrudan geçiş sunuyor.
- **Komşuluk sözleşmesi:** Görünür başarılı paketler yeni tarihten eskiye sıralı kalıyor. Açık satırın bir üstü “Daha yeni kanıt”, bir altı “Daha eski kanıt” olarak çözülüyor; uçlarda bulunmayan komut oluşturulmuyor. Açık satır yoksa iki hedef de güvenli biçimde boş kalıyor.
- **Kimlik güvenliği:** Komşu komutları tarih veya sıra değerinden iş tahmin etmiyor; timeline girdisinin kalıcı `jobId` değerini mevcut geçmiş açma fonksiyonuna iletiyor. Kaynak odağı, `aria-current` ve sınırlı dönüş zinciri önceki adımlarla aynı sözleşmeyi kullanıyor.
- **UI/UX:** Açılmış kronolojinin altında kart oluşturmayan çizgisel bir gezinme alanı yer alıyor. Yön oku, “Daha yeni/Daha eski kanıt” komutu ve hedef zaman birlikte gösteriliyor. Komutlar yalnız gerektiğinde oluşuyor, klavye odağı taşıyor ve mobilde `44 px` hedefi koruyor.
- **Regresyon kanıtı:** Saf yardımcı testi üçlü zincirin orta paketinde iki komşuyu, tek paket ve current olmayan dizilerde boş sonucu doğruluyor. Yenileme entegrasyonu en yeni pakette yalnız daha eski, eski pakette yalnız daha yeni komutu; hedef zamanları ve kaynak odağını kapsıyor.
- **Canlı QA:** `job_0c6bc3ea0718` görünümündeki “Daha eski kanıt” `job_f677f44be4f3` çalışmasını açtı; komut “Daha yeni kanıt” olarak değişti ve tekrar güncel işe döndü. İki yönde aktif eleman `analysis-result-ds_3423fae043b2` kaldı. `390x844` görünümde komut `260x44 px`, kaynak satırı `324 px`, belge `390 px` kaldı; başlangıca dönüş zinciri temizledi ve konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`472.85 kB` JS, gzip `128.04 kB`; `206.12 kB` CSS, gzip `31.26 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Komşu kanıt komutlarında hedef paketin karşılaştırma durumunu da tarih yanında göstermek; kullanıcı “Yeni içgörü” veya “Yeniden doğrulandı” sonucunu görerek geçiş kararı verebilsin.

### 2026-10-26 — Komşu kanıt hedeflerinde paket durumu

- **Durum:** Tamamlandı; daha yeni ve daha eski kanıt komutları hedef paketin tarihine ek olarak karşılaştırma sonucunu da gösteriyor.
- **Tek durum kaynağı:** Komşu hedef için yeni bir karşılaştırma hesabı yapılmıyor. Komut, kaynak kronolojisinin mevcut `state` ve `label` değerlerini kullanıyor; timeline satırı ile gezinme komutu ayrışmıyor.
- **UI/UX:** Hedef tarihin yanında semantik renkli küçük bir nokta ile “Yeni içgörü”, “Yeniden doğrulandı”, “İlk kanıt paketi” veya “Karşılaştırma sınırlı” etiketi bulunuyor. Çizgisel komut yapısı korunuyor; yeni kart veya rozet katmanı eklenmedi.
- **Erişilebilirlik:** Düğmenin erişilebilir adı yön, hedef tarih ve paket durumunu birlikte bildiriyor. Böylece yardımcı teknoloji kullanan kişi hedefi açmadan değişim niteliğini anlayabiliyor.
- **Regresyon kanıtı:** Yenileme entegrasyonu en yeni paketteki eski hedefin “İlk kanıt paketi”, eski paketteki yeni hedefin “Yeni içgörü” durumunu ve güncellenmiş erişilebilir adlarını iki yönlü geçişte doğruluyor.
- **Canlı QA:** Yerel `musteri-geri-bildirimleri` zincirinde son paketten eski pakete geçiş hedefi “İlk kanıt paketi”, geri dönüş hedefi “Yeniden doğrulandı” olarak göründü. `390x844` koyu tema görünümünde komut `260x44 px`, kaynak satırı `324 px`, belge `390 px` kaldı; metin çakışması ve konsol hata/uyarısı oluşmadı.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`473.22 kB` JS, gzip `128.10 kB`; `206.91 kB` CSS, gzip `31.35 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kapalı kronoloji özetinde toplam paket sayısının yanında yalnız dikkat gerektiren “Yeni içgörü” ve “Karşılaştırma sınırlı” paketlerin sayısını göstermek; kullanıcı kronolojiyi açmadan inceleme ihtiyacını görebilsin.

### 2026-10-26 — Kapalı kronolojide dikkat özeti

- **Durum:** Tamamlandı; kapalı kaynak kronolojisi yeni içgörü veya sınırlı karşılaştırma taşıyan paketlerin toplamını ayrıntı açılmadan gösteriyor.
- **Tek sayım kaynağı:** Dikkat toplamı mevcut timeline girdilerindeki `new_insight` ve `not_comparable` durumlarından hesaplanıyor. Yeni bir karşılaştırma kuralı veya ikinci bir geçmiş taraması eklenmedi.
- **Gürültü kontrolü:** Toplam sıfırsa ek metin ve işaret gösterilmiyor. En az bir dikkat paketi varsa mevcut `N/N` konum bilgisinin yanında küçük semantik nokta ile `1 dikkat gerektiren` biçiminde yer alıyor.
- **Erişilebilirlik:** Native özet kontrolünün erişilebilir adı, dikkat toplamı varsa `1 dikkat gerektiren paket` bilgisini içeriyor; sıfır durumunda aynı ifade ada eklenmiyor.
- **Regresyon kanıtı:** Saf yardımcı testi `Yeni içgörü + Karşılaştırma sınırlı` için `2`, yalnız yeniden doğrulama ve ilk kanıt için `0` sonucunu doğruluyor. Yenileme entegrasyonu kapalı özette görünür `1 dikkat gerektiren` metnini ve güncellenmiş erişilebilir adı kapsıyor.
- **Canlı QA:** Yerel `musteri-geri-bildirimleri` zinciri yalnız “Yeniden doğrulandı” ve “İlk kanıt paketi” taşıdığı için sıfır dikkat durumunda ek metin göstermedi. `390x844` koyu tema görünümünde kapalı özet `260x44 px`, kaynak satırı `324 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`473.53 kB` JS, gzip `128.17 kB`; `207.21 kB` CSS, gzip `31.37 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Dikkat özeti bulunan kapalı kronolojinin tek komutla açılıp ilk dikkat gerektiren pakete odaklanmasını sağlamak; kullanıcı tarih listesini taramadan ilgili değişime ulaşabilsin.

### 2026-10-26 — Kronoloji açılışında ilk dikkat paketine odak

- **Durum:** Tamamlandı; dikkat özeti taşıyan kaynak kronolojisi açıldığında odak otomatik olarak ilk yeni içgörü veya sınırlı karşılaştırma paketine gidiyor.
- **Native davranış:** Yeni bir atlama düğmesi eklenmedi. Mevcut `details/summary` kontrolü açılma anında timeline sırasındaki ilk dikkat satırını buluyor; kapanış davranışı ve native klavye etkileşimi korunuyor.
- **Hedef ayrımı:** Dikkat paketi açık çalışmaysa programatik odaklanabilen “Şu an açık” satırı; geçmiş çalışmaysa zaten eylem olan tarih düğmesi hedefleniyor. Her iki hedef de tarih ve karşılaştırma durumunu erişilebilir adında taşıyor.
- **Gürültü kontrolü:** Timeline yalnız yeniden doğrulama ve ilk kanıt paketlerinden oluşuyorsa hiçbir satır geçici odak hedefi almıyor; kronoloji açıldığında odak özet kontrolünde kalıyor.
- **Regresyon kanıtı:** Yenileme entegrasyonu açık yeni içgörü satırının ve geçmişteki yeni içgörü düğmesinin ayrı ayrı odaklandığını doğruluyor. Native `toggle` olayının görev kuyruğu zamanlaması testte gerçek tarayıcı davranışıyla eşitlendi.
- **Canlı QA:** Yerel `musteri-geri-bildirimleri` zincirinde dikkat paketi bulunmadığı için aç/kapa sonrasında odak özet kontrolünde kaldı; açık satıra gereksiz `tabindex` eklenmedi. `390x844` koyu tema görünümünde özet `260x44 px`, belge `390 px` kaldı ve konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `40 passed`; tam frontend regresyonu `192 passed`; TypeScript kontrolü ve Vite production build başarılı (`473.98 kB` JS, gzip `128.35 kB`; `207.25 kB` CSS, gzip `31.38 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Bir kaynakta birden fazla dikkat paketi varsa odaklanan satırdan yalnız dikkat paketleri arasında ileri ve geri hareket sağlayan kompakt komutlar eklemek; normal kronoloji sırası ve komşu kanıt gezinmesini değiştirmemek.

### 2026-10-26 — Dikkat paketleri arasında döngüsel odak gezinmesi

- **Durum:** Tamamlandı; aynı kaynak kronolojisinde birden fazla yeni içgörü veya sınırlı karşılaştırma varsa yalnız bu dikkat paketleri arasında odak hareketi yapılabiliyor.
- **Koşullu araç:** Kompakt odak gezinmesi yalnız dikkat paketi sayısı ikiden büyük veya eşitse oluşuyor. Sıfır ve tek dikkat paketinde ek kontrol gösterilmiyor; kronoloji ve komşu kanıt komutları önceki sadeliğini koruyor.
- **Odak sözleşmesi:** Açılışta odaklanan dikkat indeksi native `details` üzerinde tutuluyor. Sol ve sağ ok komutları çalışma açmadan yalnız işaretli dikkat hedeflerine odaklanıyor; ilk satırdan geriye gidildiğinde son, son satırdan ileri gidildiğinde ilk dikkat paketine dönülüyor.
- **UI/UX:** İnce çizgisel araçta yalnız “Dikkat paketleri N” bilgisi ile iki `44x44 px` ikon düğmesi bulunuyor. Düğmeler Lucide yön oklarını, görünür native tooltip'i ve kaynak özelindeki erişilebilir adları kullanıyor.
- **Regresyon kanıtı:** Yeni JSDOM testi iki dikkat hedefinde ilk odak, ileri hareket, ileri uçtan başa sarma ve geri uçtan sona sarma davranışını doğruluyor. Mevcut yenileme entegrasyonu tek dikkat paketinde araç çubuğunun oluşmadığını koruyor.
- **Canlı QA:** Yerel zincirde dikkat paketi bulunmadığı için araç çubuğu ve geçici dikkat hedefleri oluşmadı; mevcut komşu gezinme değişmedi. `390x844` koyu tema görünümünde kronoloji `260 px`, komşu komut `260x44 px`, belge `390 px` kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.19 kB` JS, gzip `128.66 kB`; `208.28 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Dikkat hedeflerinin erişilebilir adında yalnız dikkat paketleri içindeki `1/2` konumunu da bildirmek; odak hareketinde tarih ve durumun yanında zincir içindeki yeri de anlaşılabilsin.

### 2026-10-26 — Dikkat hedeflerinde erişilebilir sıra bilgisi

- **Durum:** Tamamlandı; çoklu dikkat zincirindeki odak hedefleri tarih ve karşılaştırma durumunun yanında yalnız dikkat paketleri içindeki konumunu da bildiriyor.
- **Ortak etiket sözleşmesi:** Açık paket satırı ve geçmiş paket düğmesi aynı saf konum yardımcısını kullanıyor. İlk hedef `dikkat sırası 1/2`, ikinci hedef `dikkat sırası 2/2` biçiminde adlandırılıyor.
- **Sınır güvenliği:** Negatif indeks konum metni üretmiyor; taşan indeks son geçerli sıraya sınırlandırılıyor. Dikkat paketi sayısı bir veya daha azsa gereksiz `1/1` ifadesi eklenmiyor.
- **UI/UX:** Değişiklik yalnız erişilebilir ad katmanında; görünür timeline, odak araç çubuğu, komşu kanıt gezinmesi ve paket açma davranışı değişmedi.
- **Regresyon kanıtı:** Saf testler `1/2`, `2/2`, taşan indeks, tek paket ve dikkat olmayan hedef sınırlarını doğruluyor. Mevcut odak döngüsü testleri ileri/geri sarma davranışını koruyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde hiçbir hedef geçici dikkat niteliği almadı ve `dikkat sırası 1/1` gürültüsü oluşmadı. Mevcut kronoloji ve komşu kanıt erişilebilir adları değişmeden kaldı; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.29 kB` JS, gzip `128.71 kB`; `208.28 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Çoklu dikkat araç çubuğundaki sabit toplamı, odak değiştikçe `Dikkat paketi 1/2` biçiminde görünür ve `aria-live` güncellenen konuma dönüştürmek.

### 2026-10-26 — Dikkat araç çubuğunda canlı odak konumu

- **Durum:** Tamamlandı; çoklu dikkat araç çubuğu artık sabit toplam yerine odaklanan paketin `Dikkat paketi 1/2` biçimindeki canlı konumunu gösteriyor.
- **Tek durum akışı:** Kronoloji açılışındaki ilk odak, doğrudan timeline hedefi odağı ve ileri/geri ok komutları aynı kaynak özelindeki konum durumunu güncelliyor. Paket sayısı değişirse eski konum son geçerli sıraya güvenle sınırlandırılıyor.
- **Erişilebilirlik:** Görünür konum `aria-live="polite"` ve `aria-atomic="true"` taşıyor; odak değişimi ekran okuyucuda bütün ifade olarak duyuruluyor. Tek veya sıfır dikkat paketinde araç çubuğu zaten oluşmadığı için gereksiz canlı bölge üretilmiyor.
- **UI/UX:** Sayılar sekmeli rakamlarla sabit genişlikte kalıyor; ikon düğmeleri, kronoloji sırası ve komşu kanıt gezinmesi değişmedi.
- **Regresyon kanıtı:** Saf yardımcı testleri ilk/ikinci konumu, negatif ve taşan indeks sınırlarını, tek pakette boş metni doğruluyor. Mevcut JSDOM odak döngüsü ve yenileme entegrasyonu aynı davranışı koruyor.
- **Canlı QA:** Yerel zincirde dikkat paketi bulunmadığı için kronoloji açıldığında araç çubuğu, geçici dikkat hedefi ve canlı bölge oluşmadı. Aç/kapa ile mevcut tarih ve komşu kanıt kontrolleri korundu; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.49 kB` JS, gzip `128.83 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Önceki ve sonraki dikkat ikonlarının erişilebilir adlarına gidilecek konumu eklemek; örneğin `Sonraki dikkat paketine odaklan: 2/2` diyerek komut sonucunu tıklamadan anlaşılır kılmak.

### 2026-10-26 — Dikkat oklarında hedef sıra bilgisi

- **Durum:** Tamamlandı; önceki ve sonraki dikkat ikonları artık erişilebilir adlarında gidilecek paketin zincir içindeki konumunu bildiriyor.
- **Döngüsel hedef hesabı:** Hedef sıra mevcut odak konumu ve dikkat paketi toplamından türetiliyor. Üçlü zincirin ilk paketinde önceki hedef `3/3`, sonraki hedef `2/3`; son paketten sonraki hedef yeniden `1/3` oluyor.
- **Sınır güvenliği:** Negatif mevcut indeks ilk pakete, taşan indeks son pakete sınırlandırılıyor. Tek veya sıfır dikkat paketinde hedef metni üretilmiyor; zaten koşullu olan araç çubuğunun davranışı değişmiyor.
- **Erişilebilirlik:** Kaynağa özel düğme adları `önceki dikkat paketine odaklan: 3/3` ve `sonraki dikkat paketine odaklan: 2/3` biçiminde güncelleniyor. Görünür ikonlar ve kısa native tooltip metinleri aynı kalıyor.
- **Regresyon kanıtı:** Saf yardımcı testleri ileri, geri, iki yönde uçtan sarma, negatif/taşan indeks ve tek paket sınırlarını doğruluyor. Mevcut odak döngüsü ve canlı konum testleri korunuyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde araç çubuğu, dikkat hedefi ve hedef sıra içeren erişilebilir düğme adı oluşmadı. Kronoloji aç/kapa davranışı korundu; konsol hata/uyarı listesi boştu ve başlangıçtaki İçgörüler görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.66 kB` JS, gzip `128.88 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Dikkat oklarının erişilebilir adlarına hedef sıranın yanında hedef paketin tarihini ve `Yeni içgörü` veya `Karşılaştırma sınırlı` durumunu eklemek.

### 2026-10-26 — Dikkat oklarında hedef tarih ve durum bağlamı

- **Durum:** Tamamlandı; önceki ve sonraki dikkat ikonları erişilebilir adlarında hedef sıra, tarih ve karşılaştırma durumunu birlikte bildiriyor.
- **Tek hedef kaydı:** Dikkat timeline'ı mevcut `new_insight` ve `not_comparable` girdilerinden bir kez süzülüyor. Hedef sıra, tarih ve etiket aynı döngüsel hedef indeksinden üretildiği için farklı paketleri tarif etme riski oluşmuyor.
- **Erişilebilirlik:** Düğme adı `sonraki dikkat paketine odaklan: 2/3, 23 Eki 2026 11:00, Karşılaştırma sınırlı` biçimini kullanıyor. Kullanıcı odağı taşımadan hedefin hem yerini hem zamanını hem de neden dikkat gerektirdiğini anlayabiliyor.
- **Sınır güvenliği:** İki yöndeki uçtan sarma korunuyor. Tek veya sıfır dikkat paketinde açıklama boş kalıyor ve koşullu araç çubuğu oluşturulmuyor.
- **Regresyon kanıtı:** Saf yardımcı testleri önceki hedefte son pakete sarılan tarih/durumu, sonraki hedefte ikinci paketin tarih/durumunu ve tek paket boş sonucunu doğruluyor. Mevcut hedef sıra testleri değişmeden geçiyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde araç çubuğu, dikkat hedefi ve tarihli hedef düğme adı oluşmadı. Kronoloji aç/kapa davranışı korundu; konsol hata/uyarı listesi boştu ve başlangıçtaki İçgörüler görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.76 kB` JS, gzip `128.92 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** İkonların kısa native tooltip metinlerini de hedef sıra, tarih ve durumla eşitlemek; fare kullanan kişinin aynı bağlamı odağı taşımadan görebilmesini sağlamak.

### 2026-10-26 — Dikkat oklarında bağlamsal tooltip

- **Durum:** Tamamlandı; dikkat oklarının native tooltip metni hedef sıra, tarih ve karşılaştırma durumunu gösteriyor.
- **Ortak açıklama kaynağı:** Tooltip ve erişilebilir düğme adı aynı `1/3, tarih, durum` açıklamasını kullanıyor. Yön başlığı ayrı bir saf yardımcıyla ekleniyor; görünür ve yardımcı teknoloji bağlamı farklı hedefleri tarif edemiyor.
- **UI/UX:** Fareyle beklemede `Önceki dikkat paketi: 3/3, 22 Eki 2026 11:00, Yeni içgörü` veya karşı yönün eşdeğeri gösteriliyor. İkon boyutu, `44x44 px` hedef alanı ve araç çubuğu yerleşimi değişmedi.
- **Sınır güvenliği:** Hedef açıklaması bulunmazsa tooltip kısa yön adına güvenle geri dönüyor. Sıfır ve tek dikkat paketinde koşullu araç çubuğu yine hiç oluşturulmuyor.
- **Regresyon kanıtı:** Saf testler önceki ve sonraki bağlamsal tooltip metnini ve boş açıklamadaki kısa fallback'i doğruluyor. Mevcut hedef sıra/tarih/durum testleri korunuyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde araç çubuğu veya bağlamsal tooltip düğmesi oluşmadı. Kronoloji aç/kapa davranışı korundu; konsol hata/uyarı listesi boştu ve başlangıçtaki İçgörüler görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`475.85 kB` JS, gzip `128.96 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Araç çubuğu odağındayken `Sol Ok` ve `Sağ Ok` tuşlarını görsel yönlerle aynı döngüsel dikkat gezinmesine bağlamak.

### 2026-10-26 — Dikkat paketlerinde yön tuşu gezinmesi

- **Durum:** Tamamlandı; dikkat araç çubuğu odağındayken `Sol Ok` önceki, `Sağ Ok` sonraki dikkat paketine odaklanıyor.
- **Ortak odak motoru:** Klavye kısayolları yeni bir gezinme yolu oluşturmuyor; ikon düğmeleriyle aynı döngüsel odak yardımcısını çağırıyor. Çalışma açılmıyor ve normal kronoloji sırası değişmiyor.
- **Native tuş davranışı:** Yalnız `ArrowLeft` ve `ArrowRight` ele alınıp sayfa kayması engelleniyor. `Enter`, `Space` ve diğer tuşlar native düğme davranışına bırakılıyor.
- **Erişilebilirlik:** Önceki ve sonraki ikon düğmeleri sırasıyla `aria-keyshortcuts="ArrowLeft"` ve `aria-keyshortcuts="ArrowRight"` taşıyor. Böylece görsel yön ile bildirilen klavye komutu eşleşiyor.
- **Regresyon kanıtı:** JSDOM testi sağ okla ileri, sol okla geri hareketi, iki yönde döngüsel sarma ve `Enter` tuşunun odağı değiştirmediğini doğruluyor. Mevcut tıklama odak testleri korunuyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde araç çubuğu veya `aria-keyshortcuts` taşıyan düğme oluşmadı. Kronoloji aç/kapa davranışı korundu; konsol hata/uyarı listesi boştu ve başlangıçtaki İçgörüler görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.14 kB` JS, gzip `129.08 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Araç çubuğu odağındayken `Home` ile ilk, `End` ile son dikkat paketine doğrudan odaklanmayı eklemek.

### 2026-10-26 — İlk ve son dikkat paketine klavye atlaması

- **Durum:** Tamamlandı; dikkat araç çubuğu odağındayken `Home` ilk, `End` son dikkat paketine doğrudan odaklanıyor.
- **Ortak odak motoru:** Mevcut odak yardımcısı `last` hedefini de destekliyor. `Home/End`, ok tuşları ve ikon tıklamaları aynı `details` içindeki işaretli dikkat hedeflerini kullanıyor; çalışma açılmıyor.
- **Klavye kapsamı:** Araç çubuğu yalnız `ArrowLeft`, `ArrowRight`, `Home` ve `End` tuşlarını ele alıyor. Bu tuşlarda sayfa kayması engelleniyor; diğer tuşlar native kalıyor.
- **Erişilebilirlik:** Önceki ikon `ArrowLeft Home`, sonraki ikon `ArrowRight End` değerlerini `aria-keyshortcuts` ile bildiriyor. Görünür ikonlar ve tooltip bağlamı değişmedi.
- **Regresyon kanıtı:** Üç hedefli JSDOM testi ilk/son doğrudan atlamayı, ileri/geri döngüsel sarma davranışını ve `Enter` tuşunun odağı değiştirmediğini birlikte doğruluyor.
- **Canlı QA:** Yerel sıfır-dikkat zincirinde araç çubuğu, `Home` veya `End` kısayolu taşıyan düğme oluşmadı. Kronoloji aç/kapa davranışı korundu; konsol hata/uyarı listesi boştu ve başlangıçtaki İçgörüler görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.25 kB` JS, gzip `129.12 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Açık kronolojide `Escape` tuşuyla ayrıntıyı kapatıp odağı kaynak kronolojisi özet düğmesine geri vermek.

### 2026-10-26 — Escape ile kronolojiden güvenli çıkış

- **Durum:** Tamamlandı; açık kaynak kronolojisinde `Escape` ayrıntıyı kapatıyor ve odağı aynı kronolojinin özet kontrolüne geri veriyor.
- **Kapsamlı çıkış yolu:** Olay `details` seviyesinde ele alındığı için odak tarih satırında, açık paket satırında veya dikkat araç çubuğunda olduğunda aynı davranış çalışıyor.
- **Native davranış:** Yalnız açık kronolojide işlem yapılıyor. Başarılı kapanışta varsayılan `Escape` davranışı ve üst kapsayıcılara yayılım durduruluyor; kapalı kronolojide yardımcı güvenle `false` döndürüyor.
- **Odak güvenliği:** Ayrıntı kapatıldıktan sonra native `summary` programatik olarak odaklanıyor. Kullanıcı gizlenen bir kontrol üzerinde veya belirsiz bir sayfa konumunda bırakılmıyor.
- **Regresyon kanıtı:** JSDOM testi açık ayrıntının kapanmasını, `open=false` durumunu, odağın `summary` öğesine dönüşünü ve ikinci kapanış çağrısının etkisiz kalmasını doğruluyor. Önceki yön/Home/End testleri korunuyor.
- **Canlı QA:** Yerel kronoloji açıldı, geçmiş tarih düğmesine odak verilip `Escape` gönderildi. Açık kronoloji sayısı `0`, aktif eleman `SUMMARY` oldu; konsol hata/uyarı listesi boş kaldı ve başlangıçtaki Ana sayfa görünümü geri yüklendi.
- **Doğrulama:** Hedef frontend paketleri `41 passed`; tam frontend regresyonu `193 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.43 kB` JS, gzip `129.17 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Çoklu dikkat zincirini render seviyesinde ayrı bir entegrasyon fixture'ıyla doğrulamak; araç çubuğu, canlı konum, hedef adları ve klavye komutlarını gerçek React olay akışında birlikte test etmek.

### 2026-10-26 — Çoklu dikkat zinciri React entegrasyon güvencesi

- **Durum:** Tamamlandı; üç çalışma ve iki ardışık içgörü değişimi üreten gerçek DataHub fixture'ı çoklu dikkat araç çubuğunu render seviyesinde doğruluyor.
- **Gerçek veri sözleşmesi:** Fixture sahte HTML oluşturmuyor; proje analiz geçmişi, son tamamlanan iş, kaynak envanteri ve veri önizleme API yanıtlarını kullanıyor. Üretim bileşeni bu girdilerden iki dikkat hedefi ve bir ilk kanıt paketi çıkarıyor.
- **Kapsanan davranış:** Kronoloji açılışında ilk hedef odağı, `Dikkat paketi 1/2` canlı metni, iki hedefin sıra/tarih/durum adları, bağlamsal ok adları, `aria-keyshortcuts`, tıklamayla `2/2` güncellemesi, `Home` dönüşü ve `Escape` kapanışı tek React akışında doğrulanıyor.
- **Zamanlama sağlamlığı:** Mevcut karşılaştırmaya dönüş testi ürün kodunun kullandığı `requestAnimationFrame` odağını artık gerçek animasyon karesini bekleyerek doğruluyor. Daha önce sıra tesadüfüne bağlı olan assertion deterministik hale geldi.
- **Regresyon kanıtı:** Yenileme/entegrasyon dosyası `8 passed`; tam frontend paketi yeni testle `194 passed` oldu. Üretim kodu ve paket boyutu değişmedi.
- **Canlı QA:** Adım test kapsamı değişikliği olduğu için uygulama durumu değiştirilmedi. Ana sayfa görünümü korundu ve canlı konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Tam frontend regresyonu `194 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.43 kB` JS, gzip `129.17 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Canlı dikkat konumunu `Dikkat paketi 1/2 · Yeni içgörü` biçiminde mevcut paketin durumuyla zenginleştirmek; görünür ve duyurulan konum neden dikkat gerektiğini de taşısın.

### 2026-10-26 — Canlı dikkat konumunda aktif paket durumu

- **Durum:** Tamamlandı; çoklu dikkat araç çubuğunun canlı konumu aktif paketin karşılaştırma durumunu da gösteriyor.
- **Tek veri kaynağı:** Görünür `Dikkat paketi 1/2 · Yeni içgörü` metni, hedef sırası ve gezinme düğmeleriyle aynı süzülmüş dikkat girdisinden üretiliyor. Odak değiştiğinde indeks ve durum etiketi birlikte güncelleniyor.
- **Erişilebilirlik:** Mevcut `aria-live="polite"` ve `aria-atomic="true"` sözleşmesi korunduğu için yardımcı teknoloji konum ile dikkat nedenini tek bir atomik cümle olarak duyuruyor.
- **Sınır güvenliği:** İsteğe bağlı etiket bulunmazsa eski `Dikkat paketi 1/2` metni korunuyor. Tek veya sıfır dikkat paketinde canlı bölge yine oluşturulmuyor.
- **Regresyon kanıtı:** Saf yardımcı testleri yeni içgörü ve sınırlı karşılaştırma etiketlerini, etiketsiz fallback'i ve tek paket sessizliğini doğruluyor. Gerçek React fixture'ı açılış, ileri odak ve `Home` dönüşünde durumlu canlı metni kontrol ediyor.
- **Canlı QA:** Yerel sıfır-dikkat verisinde yeni metin veya gereksiz canlı bölge görünmedi. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı ve Ana sayfa görünümü korundu.
- **Doğrulama:** Hedef frontend paketleri `42 passed`; tam frontend regresyonu `194 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.48 kB` JS, gzip `129.19 kB`; `208.22 kB` CSS, gzip `31.47 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.test.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Canlı dikkat konumunun nokta işaretçisini aktif paketin durumuyla eşlemek; `Yeni içgörü` ve `Karşılaştırma sınırlı` durumlarını mevcut semantik tema tokenlarıyla görsel olarak ayırmak.

### 2026-10-26 — Aktif dikkat durumunda semantik renk

- **Durum:** Tamamlandı; canlı dikkat göstergesinin nokta işaretçisi aktif paketin karşılaştırma durumuna göre değişiyor.
- **Tasarım sistemi uyumu:** Yeni bir renk üretilmedi. `Yeni içgörü` mevcut `--color-status-info`, `Karşılaştırma sınırlı` mevcut `--color-status-warning` tokenını kullanıyor; fallback noktası nötr sınır rengiyle korunuyor.
- **Tek aktif durum:** Görünür metin, canlı duyuru ve durum sınıfı aynı süzülmüş dikkat girdisinden geliyor. Odak ileri taşındığında `is-not_comparable → is-new_insight`, `Home` ile dönüşte ters yönde birlikte güncelleniyor.
- **Erişilebilirlik:** Anlam yalnız renge bırakılmadı; `Karşılaştırma sınırlı` ve `Yeni içgörü` metinleri canlı bölgede görünür ve duyurulur kalıyor. Nokta ikincil görsel tarama sinyali olarak çalışıyor.
- **Regresyon kanıtı:** React fixture'ı ilk paketi kalıcı kimliği eksik sınırlı karşılaştırma, ikinci paketi yeni içgörü olarak üretiyor. Metin ve sınıf başlangıç, ileri gezinme ve `Home` dönüşünde birlikte doğrulanıyor.
- **Canlı QA:** Yerel sıfır-dikkat Ana sayfasında koşullu araç sayısı `0` kaldı. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boştu.
- **Doğrulama:** Hedef frontend paketleri `42 passed`; tam frontend regresyonu `194 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.52 kB` JS, gzip `129.21 kB`; `208.42 kB` CSS, gzip `31.48 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Uzun canlı durum metninin dar genişlikte güvenle sarılmasını ve yanındaki iki `44 px` gezinme hedefinin ölçü değiştirmemesini CSS ile sabitleyip mobil fixture ölçümüyle doğrulamak.

### 2026-10-27 — Dar ekranda dikkat araç çubuğu geometrisi

- **Durum:** Tamamlandı; uzun canlı durum metni dar alanda sarılırken gezinme hedefleri sabit kalıyor.
- **Esnek metin alanı:** Durum etiketi kalan genişliği alan `flex: 1 1 auto` sözleşmesine ve uzun içerik için `overflow-wrap: anywhere` korumasına sahip. Paket sayısı veya yerelleştirilmiş durum metni büyüdüğünde yatay taşma üretmiyor.
- **Sabit kontroller:** Önceki ve sonraki düğmeler `flex: 0 0 44px` ile açıkça sabitlendi; mevcut `44 × 44 px` erişilebilir hedef ölçüsü dar kapsayıcıda küçülmüyor.
- **Gerçek tarayıcı ölçümü:** Koyu temalı geçici fixture `180 px` araç çubuğu genişliğinde ölçüldü. Etiket `84 × 56 px` alanda dört satıra sarıldı; kendi `clientWidth` ve `scrollWidth` değerleri `84 px`, araç çubuğunun değerleri `180 px` olarak eşleşti. İki düğmenin her biri `44 × 44 px` kaldı.
- **Temiz doğrulama ortamı:** Ölçüm için oluşturulan geçici HTML dosyası ve tarayıcı sekmesi doğrulama sonrası kaldırıldı; ürün paketine test artığı eklenmedi.
- **Canlı QA:** Normal Ana sayfa görünümünde belge ve viewport genişliği `425 px` ile eşleşti. Mevcut sıfır-dikkat verisinde koşullu araç oluşmadı; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Tam frontend regresyonu `194 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.52 kB` JS, gzip `129.21 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/styles.css`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Asenkron veri katmanına dönüp şirket hızlı değiştirildiğinde önceki proje listesi isteğini yalnız state seviyesinde yok saymak yerine `AbortController` ile ağ seviyesinde de iptal etmek.

### 2026-10-27 — Şirket değişiminde proje isteği iptali

- **Durum:** Tamamlandı; seçili şirket değiştiğinde önceki şirketin proje listeleme isteği ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `listProjects` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor ve yalnız sinyal verildiğinde bunu `fetch` seçeneklerine ekliyor. Diğer çağrıların imzası ve davranışı değişmedi.
- **Effect yaşam döngüsü:** Her şirket seçimi kendi `AbortController` örneğini oluşturuyor. Şirket değişimi, seçimin temizlenmesi veya bileşenin kapanması önceki controller'ı abort ediyor; iptal edilmiş bir test fetch'i sonradan çözülse bile state güncellenmiyor.
- **Hata ayrımı:** Abort edilen istek normal yükleme hatası gibi ele alınmıyor ve proje listesini ikinci kez temizlemiyor. Gerçek başarısızlıkta mevcut güvenli boş liste davranışı korunuyor.
- **Regresyon kanıtı:** API testi sinyalin gerçek `fetch` çağrısına iletildiğini doğruluyor. App entegrasyon testi hızlı `cmp_1 → cmp_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu; unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Mevcut `Nova Perakende / 2026 Büyüme Analizi` bağlamı korundu. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `30 passed`; tam frontend regresyonu `195 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.61 kB` JS, gzip `129.26 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/src/features/projects/companyApi.ts`, `frontend/src/features/projects/companyApi.test.ts`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Seçili proje değişiminde eski proje `jobs` liste isteğine aynı ağ seviyesi iptal sözleşmesini eklemek; içgörü ve inceleme isteklerini sonraki ayrı mikro adımlara bırakmak.

### 2026-10-27 — Proje değişiminde jobs isteği iptali

- **Durum:** Tamamlandı; seçili proje değiştiğinde önceki projenin açık `jobs` liste istekleri ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `listProjectJobs` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor ve sinyali gerçek `fetch` çağrısına iletiyor. İptal ve yeniden deneme komutları değişmedi.
- **Yenileme yaşam döngüsü:** Proje refresh effect'i seçili proje başına tek controller oluşturuyor. İlk yükleme, polling, kullanıcı yenilemesi ve `truven:jobs-updated` tetikleri aynı sinyali kullanıyor; proje değişimi veya unmount bütün eski `jobs` isteklerini birlikte abort ediyor.
- **Çift yarış koruması:** Mevcut bölüm sıra numarası ve `cancelled` korumaları kaldırılmadı. Abort isteğin ağ kaynağını bırakıyor; sıra kontrolü abort davranışını uygulamayan özel fetch/mock yanıtlarının eski state'i ezmesini önlemeye devam ediyor.
- **Regresyon kanıtı:** Job API testi sinyal iletimini doğruluyor. App entegrasyon testi `prj_1 → prj_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu; unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor. Manuel yenileme beklentileri sinyalli çağrı sözleşmesine güncellendi.
- **Canlı QA:** `Nova Perakende / 2026 Büyüme Analizi` bağlamı ve “Onay bekliyor, Kalite kontrolü bekliyor” iş göstergesi korundu. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `31 passed`; tam frontend regresyonu `197 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.69 kB` JS, gzip `129.27 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/src/features/jobs/jobApi.ts`, `frontend/src/features/jobs/jobApi.test.ts`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Seçili proje değişiminde eski proje içgörü liste isteğine aynı ağ seviyesi iptal sözleşmesini eklemek; inceleme isteğini sonraki ayrı mikro adıma bırakmak.

### 2026-10-27 — Proje değişiminde içgörü isteği iptali

- **Durum:** Tamamlandı; seçili proje değiştiğinde önceki projenin açık içgörü liste isteği ağ seviyesinde iptal ediliyor.
- **Ortak yaşam döngüsü:** App ve Ana sayfadaki Proje Özeti aynı proje özelindeki `AbortSignal` değerini kullanıyor. Proje değişimi veya unmount controller'ı abort ediyor; iki yüzey aynı isteği ayrı ayrı başlatmıyor.
- **Kapsamlı coalescing:** Ortak istek birleştirici isteğe bağlı nesne kapsamı kabul ediyor. Aynı fetcher, URL ve sinyali paylaşan çağrılar tek promise kullanıyor; yeni controller aynı URL için ayrı kapsam oluşturuyor. Böylece hızlı geri seçim abort edilmiş eski promise'e bağlanmıyor.
- **Geriye uyum:** Sinyalsiz `listProjectInsights` çağrıları tek argümanlı fetch biçimini koruyor. İçgörü çalışma alanı ve diğer bağımsız tüketiciler mevcut davranışlarını sürdürüyor.
- **Regresyon yakalama:** İlk effect-özel fetcher yaklaşımı Proje Özeti ile coalescing kimliğini ayırıp testlerde çift istek üretti; bu yaklaşım bırakıldı. Son çözüm mevcut istek sayısı beklentilerini korurken ağ iptalini ekledi.
- **Regresyon kanıtı:** App testi `prj_1 → prj_2` geçişi ve unmount iptalini doğruluyor. Insight API testi aynı sinyalde iki çağrının birleştiğini, farklı sinyalin ayrı ağ kapsamı oluşturduğunu ve doğru sinyalin `fetch` çağrısına iletildiğini kanıtlıyor.
- **Canlı QA:** `Nova Perakende / 2026 Büyüme Analizi` bağlamı, Proje Özeti başlığı ve `İçgörüler hazır` durumu korundu. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `33 passed`; tam frontend regresyonu `199 passed`; TypeScript kontrolü ve Vite production build başarılı (`476.98 kB` JS, gzip `129.39 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/src/apiRequestCoalescer.ts`, `frontend/src/features/insights/insightApi.ts`, `frontend/src/features/insights/insightApi.test.ts`, `frontend/src/features/projects/ProjectOverview.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Seçili proje değişiminde eski bekleyen inceleme/karar liste isteğine aynı ortak sinyal ve kapsamlı coalescing sözleşmesini eklemek.

### 2026-10-27 — Proje değişiminde inceleme isteği iptali

- **Durum:** Tamamlandı; seçili proje değiştiğinde önceki projenin açık bekleyen inceleme/karar liste isteği ağ seviyesinde iptal ediliyor.
- **Ortak yaşam döngüsü:** App ve Ana sayfadaki Proje Özeti aynı proje özelindeki `AbortSignal` değerini kullanıyor. Proje değişimi veya unmount controller'ı abort ediyor; iki yüzey aynı inceleme isteğini ayrı ayrı başlatmıyor.
- **Kapsamlı coalescing:** `listProjectPendingReviews`, sinyali hem gerçek `fetch` çağrısına hem ortak istek birleştiricinin kapsamına iletiyor. Aynı sinyalli çağrılar tek promise kullanıyor; yeni controller aynı URL için temiz bir istek kapsamı oluşturuyor.
- **Geriye uyum:** Sinyalsiz proje ve çalışma alanı inceleme çağrıları tek argümanlı fetch biçimini koruyor. Karar gönderme sözleşmesi ve bağımsız inceleme ekranları değişmedi.
- **Regresyon kanıtı:** App testi `prj_1 → prj_2` geçişi ve unmount iptalini doğruluyor. Review API testi aynı sinyalde iki çağrının birleştiğini, farklı sinyalin ayrı ağ kapsamı oluşturduğunu ve doğru sinyalin `fetch` çağrısına iletildiğini kanıtlıyor.
- **Canlı QA:** `Nova Perakende / 2026 Büyüme Analizi` bağlamı, Proje Özeti başlığı ve `İçgörüler hazır` durumu korundu. Koyu temada belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `35 passed`; tam frontend regresyonu `201 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.15 kB` JS, gzip `129.42 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/src/features/review/reviewApi.ts`, `frontend/src/features/review/reviewApi.test.ts`, `frontend/src/features/projects/ProjectOverview.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Karar bekleyenler ekranının kendi proje özelindeki liste effect'ine `AbortController` bağlayarak ekran değişimi, proje değişimi ve unmount sırasında bağımsız isteği ağ seviyesinde iptal etmek.

### 2026-10-27 — Karar kuyruğu istek yaşam döngüsü

- **Durum:** Tamamlandı; Karar Bekleyenler ekranının proje özelindeki liste isteği proje değişimi, ekran kapanışı ve yeni yenileme başladığında ağ seviyesinde iptal ediliyor.
- **Tek yükleme yolu:** İlk açılıştaki yinelenen listeleme kodu kaldırıldı ve başlangıç yüklemesi mevcut `loadReviews` akışına bağlandı. İlk yükleme, kullanıcı yenilemesi ve hata sonrası tekrar deneme aynı seçim koruma ve durum yönetimini kullanıyor.
- **Controller sahipliği:** Ekran aktif isteğin controller'ını bir ref içinde tutuyor. Yeni istek önceki isteği abort ediyor; effect temizliği proje değişiminde ve unmount sırasında kalan isteği kapatıyor.
- **Abort ayrımı:** İptal edilen istek hata durumuna çevrilmiyor. Gerçek yenileme hatasında son başarılı liste ve seçili karar korunmaya devam ediyor; mevcut yenileme uyarısı değişmedi.
- **Regresyon kanıtı:** Yeni React testi `project_1 → project_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini doğruluyor. Mevcut başarısız yenileme/kurtarma testi aynı pakette geçiyor.
- **Canlı QA:** Koyu temalı Karar Bekleyenler ekranında `0 karar bekliyor` ve `Bu proje için bekleyen karar yok` durumları doğru gösterildi. Belge ve viewport genişliği `425 px` ile eşleşti; konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `32 passed`; tam frontend regresyonu `202 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.23 kB` JS, gzip `129.47 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/ReviewQueue.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje Özeti'nin proje değişiminde eski veri seti liste isteğini ağ seviyesinde iptal etmek; kaynak envanteri isteğini ayrı sonraki mikro adımda ele almak.

### 2026-10-27 — Proje özeti veri seti isteği iptali

- **Durum:** Tamamlandı; Proje Özeti'nin açık veri seti liste isteği proje değişimi, bölüm yenilemesi ve unmount sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `listProjectDatasets` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyal verildiğinde gerçek `fetch` çağrısına aktarılıyor; Veri Merkezi gibi mevcut sinyalsiz tüketiciler tek argümanlı fetch davranışını koruyor.
- **Effect yaşam döngüsü:** Proje Özeti'nin bölüm yükleme effect'i her çalışmada veri setleri için yerel controller oluşturuyor. Effect temizliği mevcut `cancelled` state korumasını sürdürürken açık veri seti isteğini de abort ediyor.
- **Mikro kapsam:** İçgörü ve inceleme bölümlerinin daha önce eklenen ortak sinyalleri değişmedi. Kaynak envanteri isteği bu adımda özellikle ayrıştırıldı ve sonraki mikro adıma bırakıldı.
- **Regresyon kanıtı:** API testi sinyal iletimini doğruluyor. React testi `project_1 → project_2` geçişinde ilk veri seti sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Ana sayfada `2026 Büyüme Analizi`, `İçgörüler hazır` ve üç kaynak doğru gösterildi; yükleme iskeleti kalmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `42 passed`; tam frontend regresyonu `204 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.31 kB` JS, gzip `129.50 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/projects/ProjectOverview.tsx`, `frontend/src/features/projects/ProjectOverview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje Özeti'nin proje değişiminde eski kaynak envanteri isteğini ağ seviyesinde iptal etmek ve veri setlerinden bağımsız hata davranışını korumak.

### 2026-10-27 — Proje özeti kaynak envanteri isteği iptali

- **Durum:** Tamamlandı; Proje Özeti'nin açık kaynak envanteri isteği proje değişimi, bölüm yenilemesi ve unmount sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `listProjectSourceInventory` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyal verildiğinde gerçek `fetch` çağrısına aktarılıyor; Veri Merkezi'nin mevcut sinyalsiz çağrıları aynı biçimde çalışıyor.
- **Bağımsız controller:** Kaynak envanteri veri seti listesinden ayrı controller kullanıyor. Böylece bölüm özelindeki yeniden deneme ve ilerideki hata yönetimi iki isteğin sahipliğini karıştırmıyor; effect temizliği ikisini de kapatıyor.
- **Kısmi sonuç davranışı:** Promise sonuçlarının bölüm bazlı değerlendirilmesi değişmedi. Gerçek kaynak hatası yalnız `sources` bölümünü başarısız işaretlemeye, başarılı veri seti sonucu ise güvenli geri dönüş kaynak listesini beslemeye devam ediyor.
- **Regresyon kanıtı:** API testi kaynak sinyalinin `fetch` katmanına iletimini doğruluyor. React testi `project_1 → project_2` geçişinde ilk envanter sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Ana sayfada üç kaynak adı ve üç `Hazır` durumu eksiksiz gösterildi; yükleme iskeleti ve kısmi uyarı bulunmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `44 passed`; tam frontend regresyonu `206 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.39 kB` JS, gzip `129.52 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/projects/ProjectOverview.tsx`, `frontend/src/features/projects/ProjectOverview.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranının proje değişiminde eski veri seti liste isteğini ağ seviyesinde iptal etmek; kaynak envanteri yenilemesini sonraki ayrı mikro adımda ele almak.

### 2026-10-27 — Veri merkezi veri seti isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık proje veri seti liste isteği proje değişimi, ekran kapanışı ve yeni dataset yenilemesi başladığında ağ seviyesinde iptal ediliyor.
- **Controller sahipliği:** DataHub aktif dataset controller'ını ref içinde tutuyor. İlk yükleme, proje verisi tekrar denemesi ve sonraki yenilemeler aynı sahiplik kuralını kullanıyor; yeni çağrı önceki dataset isteğini abort ediyor.
- **Çift yarış koruması:** Mevcut proje kapsamı ve istek sıra numarası kontrolleri korunuyor. Abort ağ kaynağını bırakırken sıra kontrolü sinyali uygulamayan özel fetch/mock yanıtlarının eski state'i ezmesini önlemeye devam ediyor.
- **Abort ayrımı:** İptal edilen dataset isteği `error` durumuna çevrilmiyor. Gerçek hata mevcut kısmi veri uyarısını üretmeye ve son başarılı listeyi korumaya devam ediyor.
- **Regresyon kanıtı:** Yeni DataHub testi `project_1 → project_2` geçişinde ilk dataset sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini doğruluyor. Mevcut yenileme, analiz geçmişi ve önizleme testleri aynı pakette geçti.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında üç kaynak yüklendi; yükleme metni ve kısmi hata uyarısı görünmedi. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `38 passed`; tam frontend regresyonu `207 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.62 kB` JS, gzip `129.61 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranının proje değişiminde eski kaynak envanteri isteğini ağ seviyesinde iptal etmek; dataset controller'ından bağımsız yenileme ve hata davranışını korumak.

### 2026-10-27 — Veri merkezi kaynak envanteri isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık kaynak envanteri isteği proje değişimi, ekran kapanışı ve yeni envanter yenilemesi başladığında ağ seviyesinde iptal ediliyor.
- **Bağımsız sahiplik:** DataHub kaynak envanteri için dataset isteğinden ayrı controller ref'i kullanıyor. Yeni envanter çağrısı yalnız önceki envanter isteğini abort ediyor; dataset yükleme yaşam döngüsü etkilenmiyor.
- **Seçim koruması:** Başarılı yanıttaki uygun kaynak kimliklerini analiz kapsamına taşıyan mevcut proje kapsamı kontrolü değişmedi. Abort edilmiş eski proje yanıtı kaynak listesini veya kullanıcının yeni projedeki seçimlerini değiştiremiyor.
- **Abort ve hata ayrımı:** İptal edilen envanter isteği `error` durumuna çevrilmiyor. Gerçek envanter hatası mevcut kısmi uyarıyı üretmeye ve yalnız başarısız bölümü yeniden denemeye devam ediyor.
- **Regresyon kanıtı:** Yeni DataHub testi `project_1 → project_2` geçişinde ilk envanter sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini doğruluyor. Bölüm özelindeki retry testi aynı pakette geçti.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında üç kaynak ve `3 kaynak analiz edildi` durumu doğru gösterildi; kısmi hata uyarısı görünmedi. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `39 passed`; tam frontend regresyonu `208 passed`; TypeScript kontrolü ve Vite production build başarılı (`477.85 kB` JS, gzip `129.67 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranının proje değişiminde eski kalıcı içgörü liste isteğini ağ seviyesinde iptal etmek; mevcut içgörü coalescing kapsamını DataHub yenilemeleri için korumak.

### 2026-10-27 — Veri merkezi kalıcı içgörü isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık kalıcı içgörü liste isteği proje değişimi, ekran kapanışı ve yeni içgörü yenilemesi başladığında ağ seviyesinde iptal ediliyor.
- **Controller sahipliği:** DataHub içgörü listesi için dataset ve kaynak envanterinden ayrı controller ref'i kullanıyor. Yeni içgörü çağrısı önceki açık çağrıyı abort ediyor; diğer proje veri bölümleri etkilenmiyor.
- **Coalescing kapsamı:** `listProjectInsights` çağrısına aynı controller sinyali hem `fetch` hem ortak request coalescer kapsamı olarak iletiliyor. Yeni controller aynı URL için eski abort edilmiş promise'i devralmıyor.
- **Çift yarış koruması:** Mevcut proje kapsamı ve request id kontrolleri korundu. Abort edilmiş istek `error` durumuna çevrilmiyor; gerçek hata son başarılı içgörü listesini koruyan bölüm bazlı uyarıyı üretmeye devam ediyor.
- **Regresyon kanıtı:** Yeni DataHub testi `project_1 → project_2` geçişinde ilk içgörü sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini doğruluyor. Insight API'nin aynı sinyalde coalescing testi aynı hedef pakette geçti.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında `3 kaynak analiz edildi` durumu ve `İçgörüleri aç` eylemi doğru gösterildi; kısmi uyarı görünmedi. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `14 passed`; tam frontend regresyonu `209 passed`; TypeScript kontrolü ve Vite production build başarılı (`478.09 kB` JS, gzip `129.71 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranının proje değişiminde eski analiz geçmişi liste isteğini ağ seviyesinde iptal etmek; geçmiş yenileme ve son başarılı liste davranışını korumak.

### 2026-10-27 — Veri merkezi analiz geçmişi isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık analiz geçmişi liste isteği proje değişimi, ekran kapanışı ve yeni geçmiş yenilemesi başladığında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `listProjectAllSourceAnalysisHistory` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz çağrı mevcut tek argümanlı fetch biçimini koruyor; DataHub sinyali gerçek isteğe iletiyor.
- **Controller sahipliği:** DataHub analiz geçmişi için diğer proje veri bölümlerinden ayrı controller ref'i kullanıyor. Yeni geçmiş yüklemesi önceki geçmiş isteğini abort ediyor; dataset, kaynak ve içgörü istekleri etkilenmiyor.
- **Durum koruması:** Mevcut proje kapsamı ve request id kontrolleri sürdürüldü. Abort edilmiş istek `error` durumuna çevrilmiyor; gerçek yenileme hatasında son başarılı geçmiş ve tekrar deneme eylemi korunuyor.
- **Regresyon kanıtı:** API testi sinyal iletimini doğruluyor. DataHub testi `project_1 → project_2` geçişinde ilk geçmiş sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor. Mevcut geçmişi yeniden açma beklentisi sinyalli çağrı sözleşmesine güncellendi.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında analiz geçmişi `6` kayıtla ve son tamamlanan çalışma bağlamıyla yüklendi; `İçgörüleri aç` eylemi korundu. Belge ve viewport genişliği `425 px` ile eşleşti, kısmi uyarı ve konsol hata/uyarısı görülmedi.
- **Doğrulama:** Hedef frontend paketleri `42 passed`; tam frontend regresyonu `211 passed`; TypeScript kontrolü ve Vite production build başarılı (`478.36 kB` JS, gzip `129.74 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranının proje değişiminde eski “son tamamlanan analiz” geri yükleme isteğini ağ seviyesinde iptal etmek; restore request id korumasını sürdürmek.

### 2026-10-27 — Son tamamlanan analiz isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının “son tamamlanan analiz” geri yükleme isteği proje değişimi ve unmount sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getLatestProjectAllSourceAnalysisResult` geriye uyumlu dördüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz çağrılar tek argümanlı fetch biçimini korurken DataHub gerçek isteğe sinyal iletiyor.
- **Effect yaşam döngüsü:** Her proje kapsamı kendi yerel controller'ını oluşturuyor. Effect cleanup controller'ı abort edip mevcut `allSourceAnalysisRestoreRequestRef` sayacını ilerletiyor; ağ iptali ve eski yanıt koruması birlikte çalışıyor.
- **Restore güvenliği:** Abort edilen istek sessizce bırakılıyor ve eski projenin son işi yeni proje bağlamına yazılmıyor. Başarılı restore mevcut iş kimliği, tarih, kapsam ve sonuç durumunu aynı biçimde geri yüklüyor.
- **Regresyon kanıtı:** API testi sinyal iletimini doğruluyor. DataHub testi `project_1 → project_2` geçişinde ilk restore sinyalinin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor. Mevcut son analiz/geçmiş entegrasyon beklentisi sinyalli çağrıya güncellendi.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında `Son tamamlanan çalışma`, `25 Eki 2026 18:49` bağlamı ve `İçgörüleri aç` eylemi doğru gösterildi. Belge ve viewport genişliği `425 px` ile eşleşti; kısmi uyarı ve konsol hata/uyarısı görülmedi.
- **Doğrulama:** Hedef frontend paketleri `44 passed`; tam frontend regresyonu `213 passed`; TypeScript kontrolü ve Vite production build başarılı (`478.44 kB` JS, gzip `129.72 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında proje veya aktif kaynak değiştiğinde eski veri önizleme isteğini ağ seviyesinde iptal etmek; son başarılı önizleme ve gerçek boş sonuç ayrımını korumak.

### 2026-10-27 — Veri önizleme isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık veri önizleme isteği proje, aktif veri seti veya manuel yenileme değiştiğinde ve ekran kapanırken ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectDatasetPreview` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub sinyali gerçek isteğe iletiyor.
- **Controller sahipliği:** DataHub veri önizlemesi için diğer proje veri bölümlerinden ayrı controller ref'i kullanıyor. Yeni önizleme çağrısı önceki açık isteği abort ediyor; effect temizliği controller ile mevcut request id korumasını birlikte kapatıyor.
- **Durum koruması:** Abort edilen istek hata durumuna çevrilmiyor. Gerçek yenileme hatasında son başarılı satırlar görünür kalıyor; başarıyla dönen boş veri seti ise ayrı `Görüntülenecek satır yok` durumu üretmeye devam ediyor.
- **Regresyon kanıtı:** API testi önizleme sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/dataset_1 → project_2/dataset_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında önizleme yenileme kontrolü, `customer_id` ve `sales` sütunları ile iki satır doğru gösterildi. Yükleme veya hata durumu takılı kalmadı; belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `46 passed`; tam frontend regresyonu `215 passed`; TypeScript kontrolü ve Vite production build başarılı (`478.69 kB` JS, gzip `129.79 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında proje veya aktif veri seti değiştiğinde eski temizleme özeti isteğini ağ seviyesinde iptal etmek; son başarılı özet ile gerçek hata durumunu korumak.

### 2026-10-27 — Temizleme özeti isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık temizleme özeti isteği proje, aktif veri seti veya manuel yenileme değiştiğinde ve ekran kapanırken ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectCleaningSummary` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub sinyali gerçek isteğe iletiyor.
- **Controller sahipliği:** DataHub temizleme özeti için önizleme ve diğer proje veri bölümlerinden ayrı controller ref'i kullanıyor. Yeni özet çağrısı önceki açık isteği abort ediyor; effect temizliği controller ile mevcut request id korumasını birlikte kapatıyor.
- **Durum koruması:** Abort edilen istek hata durumuna çevrilmiyor. Gerçek yenileme hatasında son başarılı değişiklik özeti ve tekrar deneme eylemi görünür kalmaya devam ediyor.
- **Regresyon kanıtı:** API testi özet sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/dataset_1 → project_2/dataset_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor. Mevcut başarısız yenilemede son geçmişi koruma testi aynı pakette geçti.
- **Canlı QA:** Koyu temalı Veri ve Analiz kabuğunda analiz hazır durumu doğru gösterildi; temizleme özeti yükleme veya hata durumu takılı kalmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı. Yeni çalışma alanı düzeni sekme şeridini gizlediği için bu görünümde özet paneline doğrudan geçiş yapılmıyor.
- **Doğrulama:** Hedef frontend paketleri `48 passed`; tam frontend regresyonu `217 passed`; TypeScript kontrolü ve Vite production build başarılı (`478.95 kB` JS, gzip `129.80 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında proje veya seçili görsel kaynak değiştiğinde eski kaynak temiz çıktı önizleme isteğini ağ seviyesinde iptal etmek; kaynak türü değişimindeki boşaltma davranışını korumak.

### 2026-10-27 — Görsel kaynak temiz çıktı önizleme isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının otomatik görsel kaynak temiz çıktı önizleme isteği proje, seçili kaynak veya kaynak türü değiştiğinde ve ekran kapanırken ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `previewProjectSourceCleanOutput` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz kullanıcı eylemi çağrıları mevcut tek argümanlı `fetch` biçimini korurken otomatik effect sinyali gerçek isteğe iletiyor.
- **Effect sahipliği:** Her otomatik önizleme kapsamı kendi yerel controller'ını oluşturuyor. Cleanup hem controller'ı abort ediyor hem mevcut `cancelled` korumasını sürdürüyor; böylece sinyali uygulamayan özel fetch yanıtları da eski kaynağın state'ini yazamıyor.
- **Kaynak türü davranışı:** Görsel olmayan veya eksik kaynağa geçildiğinde önizleme aynı şekilde boşaltılıyor. Abort edilmiş istek hata görünümüne dönüşmüyor ve yeni kaynağın önizlemesini ezemiyor.
- **Regresyon kanıtı:** API testi sinyalin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/source_1 → project_2/source_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında yapılandırılmış veri önizlemesi ile `3 kaynak analiz edildi` durumu doğru gösterildi; bekleyen önizleme veya hata metni bulunmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `50 passed`; tam frontend regresyonu `219 passed`; TypeScript kontrolü ve Vite production build başarılı (`479.05 kB` JS, gzip `129.83 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında proje veya aktif kaynak grubu değiştiğinde eski yapılandırılmış kaynak grubu çıktı önizleme isteğini ağ seviyesinde iptal etmek; yeniden yükleme anahtarı ve genişletilmiş görünüm sıfırlamasını korumak.

### 2026-10-27 — Kaynak grubu yapılandırılmış çıktı önizleme isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık kaynak grubu yapılandırılmış çıktı önizleme isteği proje, aktif kaynak grubu, yeniden yükleme anahtarı değiştiğinde ve ekran kapanırken ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `previewProjectSourceGroupOutput` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken otomatik effect sinyali gerçek isteğe iletiyor.
- **Effect sahipliği:** Her grup önizleme kapsamı kendi yerel controller'ını oluşturuyor. Cleanup controller'ı abort ederken mevcut `cancelled` state koruması sinyali uygulamayan özel fetch yanıtlarının eski grup verisini yazmasını önlemeye devam ediyor.
- **Görünüm davranışı:** Yeni grup veya manuel kaynak yenilemesi başladığında önceki grup çıktısı temizleniyor ve genişletilmiş yapılandırılmış veri görünümü kapanıyor. Abort edilmiş istek hata görünümüne dönüşmüyor.
- **Regresyon kanıtı:** API testi sinyalin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/TABLE → project_2/IMAGE` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında `Yapılandırılmış veri önizleme`, iki tablo ve yedi görünür satır doğru yüklendi; bekleyen yükleme veya hata metni bulunmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `52 passed`; tam frontend regresyonu `221 passed`; TypeScript kontrolü ve Vite production build başarılı (`479.15 kB` JS, gzip `129.82 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında aktif veri sürümü veya kaynak türü değiştiğinde eski satır kalite profili isteğini ağ seviyesinde iptal etmek; uygulanamaz kaynak ve gerçek hata durumlarını korumak.

### 2026-10-27 — Satır kalite profili isteği iptali

- **Durum:** Tamamlandı; Veri ve Analiz ekranının açık satır kalite profili isteği aktif veri sürümü, kaynak türü, manuel yeniden deneme değiştiğinde ve ekran kapanırken ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `fetchQuality` geriye uyumlu üçüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub sinyali gerçek isteğe iletiyor.
- **Controller sahipliği:** DataHub kalite profili için ref sahipli controller ve request id kullanıyor. Yeni yükleme önceki isteği abort ediyor; sıra numarası sinyali uygulamayan özel fetch yanıtlarının güncel kalite durumunu ezmesini önlüyor.
- **Durum koruması:** Abort edilen istek hata mesajı üretmiyor. Tablo olmayan kaynaklarda mevcut `not_applicable` durumu, gerçek hatalarda kullanıcı mesajı ve yeniden deneme eylemi korunuyor.
- **Regresyon kanıtı:** API testi kalite sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `version_1 → version_2` geçişinde ilk sinyalin abort, ikinci sinyalin aktif olduğunu ve unmount sonrasında ikinci sinyalin de abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında kalite hazırlık durumu ve `3 kaynak analiz edildi` bilgisi doğru gösterildi; kalite yükleme veya hata metni takılı kalmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `20 passed`; tam frontend regresyonu `223 passed`; TypeScript kontrolü ve Vite production build başarılı (`479.51 kB` JS, gzip `129.91 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/qualityApi.ts`, `frontend/src/features/review/qualityApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri ve Analiz ekranında proje veya doğrulama bekleyen kaynak değiştiğinde eski tablo adayı önizleme isteğini ağ seviyesinde iptal etmek; aday seçimi ve gerçek hata mesajını korumak.

### 2026-10-27 — Tablo adayı önizleme isteği iptali

- **Durum:** Tamamlandı; kullanıcı tarafından başlatılan tablo adayı önizleme isteği yeni aday önizlemesi, proje veya aktif kaynak değişimi ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectTableCandidatePreview` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub sinyali gerçek isteğe iletiyor.
- **Controller sahipliği:** DataHub aday önizlemesi için ref sahipli controller ve request id kullanıyor. Yeni önizleme önceki isteği abort ediyor; sıra numarası sinyali uygulamayan özel fetch yanıtlarının yeni kaynak durumunu ezmesini önlüyor.
- **Kapsam temizliği:** Proje veya aktif kaynak değiştiğinde önceki aday tablosu, durum ve mesaj temizleniyor. Abort edilmiş istek hata mesajı üretmiyor; gerçek API hatası mevcut uyarıyı göstermeye devam ediyor. Aday numarası sözlüğü ve incelemeye gönderme akışı değiştirilmedi.
- **Regresyon kanıtı:** API testi seçili aday numarasıyla sinyalin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/source_1 → project_2/source_2` geçişinde ilk sinyalin abort, ikinci önizleme sinyalinin aktif olduğunu ve unmount sonrasında onun da abort edildiğini kanıtlıyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranındaki mevcut projede doğrulama bekleyen tablo adayı olmadığı için aday eylemi gösterilmedi; eski yükleme veya hata metni kalmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `55 passed`; tam frontend regresyonu `225 passed`; TypeScript kontrolü ve Vite production build başarılı (`479.91 kB` JS, gzip `130.03 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kullanıcı yeni bir kaynak temiz çıktı önizlemesi başlattığında veya proje/kaynak değiştiğinde önceki manuel önizleme isteğini iptal etmek; otomatik önizleme effect'i ile state yarışını kapatmak.

### 2026-10-27 — Erişilemeyen manuel temiz çıktı önizleme yolunun kaldırılması

- **Durum:** Tamamlandı; arayüzde hiçbir kontrol tarafından çağrılmayan eski `previewSourceOutput` async fonksiyonu kaldırıldı.
- **Kullanım doğrulaması:** Proje genelindeki referans taraması manuel fonksiyonun yalnız tanımlandığını, hiçbir düğme veya akış tarafından çağrılmadığını gösterdi. Canlı temiz çıktı önizlemesi yalnız otomatik effect üzerinden çalışıyor.
- **Yarış koşulu kararı:** Kullanılmayan akışa yeni controller ve state sahipliği eklenmedi. Böylece hayali ikinci bir istek yaşam döngüsü yaratılmadı; önceki mikro adımda sinyalli hale getirilen otomatik `previewProjectSourceCleanOutput` çağrısı tek canlı yol olarak kaldı.
- **Kapsam:** API sözleşmesi, otomatik önizleme, kaynak çıktı oluşturma işleri ve kullanıcı metinleri değişmedi. Bu adım yalnız erişilemeyen frontend kodunu temizledi.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında yapılandırılmış veri önizlemesi ile `3 kaynak analiz edildi` durumu doğru gösterildi; bekleyen temiz çıktı yükleme veya hata metni bulunmadı. Belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Tam frontend regresyonu `225 passed`; TypeScript kontrolü ve Vite production build başarılı (`479.91 kB` JS, gzip `130.03 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Referans taramasında DataHub içinde yalnız sinyalli otomatik temiz çıktı çağrısı kaldı. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tablo adayını incelemeye gönderme yanıtını proje ve kaynak kapsamına bağlamak; eski kapsamda tamamlanan isteğin yeni ekranda başarı veya hata mesajı göstermesini önlemek.

### 2026-10-27 — Tablo adayı gönderim yanıtı kapsam izolasyonu

- **Durum:** Tamamlandı; tablo adayını incelemeye gönderme yanıtı artık başlatıldığı proje ve kaynak kapsamından ayrıldıktan sonra yeni ekrana durum yazamıyor.
- **Mutasyon kararı:** Sunucu işlemi başlamış olabileceği için gönderim isteği istemci tarafından zorla abort edilmedi. Bunun yerine ayrı request id, güncel proje kapsamı ve kaynak envanteri üyeliği birlikte doğrulanıyor; sunucu sonucu belirsizleştirilmeden UI yarışı kapatılıyor.
- **Kapsam temizliği:** Proje veya aktif kaynak değişiminde mevcut aday önizleme durumu temizlenirken açık gönderim kimliği de geçersizleştiriliyor. Eski başarı ya da hata yanıtı yeni projenin mesaj ve düğme durumunu değiştiremiyor.
- **Regresyon kanıtı:** DataHub testi `project_1/source_1` gönderimini beklemede bırakıp `project_2/source_2` kapsamına geçiyor. İlk başarılı yanıtın görünmediğini, ikinci kapsamın başarılı yanıtının normal mesajı ürettiğini doğruluyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında eski gönderim başarı/hata mesajı ve takılı `Gönderiliyor…` durumu bulunmadı. `3 kaynak analiz edildi` bilgisi korundu; belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef DataHub paketi `20 passed`; tam frontend regresyonu `226 passed`; TypeScript kontrolü ve Vite production build başarılı (`480.12 kB` JS, gzip `130.07 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Başarısız veri içe aktarma yeniden deneme yanıtını proje ve veri seti kapsamına bağlamak; eski kapsamın yükleme, hata veya başarı durumunu yeni ekrana taşımamasını sağlamak.

### 2026-10-27 — İçe aktarma yeniden deneme yanıtı kapsam izolasyonu

- **Durum:** Tamamlandı; başarısız veri içe aktarma yeniden deneme yanıtı artık başlatıldığı proje ve veri seti kapsamından ayrıldıktan sonra yeni ekrana durum yazamıyor.
- **Mutasyon kararı:** Sunucu yeniden denemeyi kuyruğa almış olabileceği için istek istemci tarafından zorla abort edilmedi. Ayrı request id, güncel proje kapsamı ve veri setinin mevcut liste üyeliği birlikte doğrulanıyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde `retryState` tekrar `idle` oluyor ve açık istek kimliği geçersizleşiyor. Eski başarı sonucu yeni veri setinin import durumunu değiştiremiyor; eski hata da yeni ekranda uyarı üretmiyor.
- **Regresyon kanıtı:** DataHub testi `project_1/dataset_1` yeniden denemesini beklemede bırakıp `project_2/dataset_2` kapsamına geçiyor. İlk başarılı yanıtın ikinci veri setinin hata panelini kapatmadığını, ikinci kapsamın kendi başarılı yanıtının yalnız kendi panelini kaldırdığını doğruluyor.
- **Canlı QA:** Koyu temalı Veri ve Analiz ekranında başarısız içe aktarma paneli, eski yeniden deneme hatası veya takılı `Yeniden başlatılıyor…` durumu bulunmadı. `3 kaynak analiz edildi` bilgisi korundu; belge ve viewport genişliği `425 px` ile eşleşti, konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef DataHub paketi `21 passed`; tam frontend regresyonu `227 passed`; TypeScript kontrolü ve Vite production build başarılı (`480.37 kB` JS, gzip `130.14 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Doğal dil filtre önizleme işinin polling döngüsünü proje ve veri seti kapsamına bağlamak; kapsam değişiminde eski polling sonucunun yeni ekranda filtre veya hata durumu üretmesini önlemek.

### 2026-10-27 — Doğal dil filtre önizleme polling kapsam izolasyonu

- **Durum:** Tamamlandı; doğal dil filtre önizlemesinin sonuç bekleme döngüsü proje, aktif veri seti, yeni filtre isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getNaturalLanguageFilterPreviewJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Filtre işini kuyruğa alan `POST` isteği, sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı güncel request id, proje kapsamı ve aktif veri setiyle doğrulandıktan sonra polling başlıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde eski filtre sonucu ve durum temizleniyor, açık polling kimliği geçersizleşiyor. Abort edilmiş veya geç dönen eski sonuç yeni ekranda filtre, başarı ya da hata durumu üretmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/dataset_1 → project_2/dataset_2` geçişinde ilk polling sinyalinin abort edildiğini, iptalin hata metni üretmediğini, ikinci kapsamın kendi polling isteğini başlatabildiğini ve unmount sonrasında onun da abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş filtre formu `393 px` dış genişlik ve `391 px` içerik genişliğiyle taşmasız göründü. Eski `Kontrol ediliyor…` veya filtre hata metni bulunmadı; belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `58 passed`; tam frontend regresyonu `228 passed`; TypeScript kontrolü ve Vite production build başarılı (`481.18 kB` JS, gzip `130.34 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Veri anlama işinin polling döngüsünü proje ve veri seti kapsamına bağlamak; kapsam değişiminde eski alan semantiği sonucunun veya hatasının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Veri anlama polling kapsam izolasyonu

- **Durum:** Tamamlandı; “Alanları anla” işinin sonuç bekleme döngüsü proje, aktif veri seti, yeni alan analizi isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getDataUnderstandingJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Alan analizi işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id, güncel proje kapsamı ve aktif veri setiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde önceki alan anlama sonucu ve durum temizleniyor, açık polling kimliği geçersizleşiyor. Abort edilmiş veya geç dönen eski sonuç yeni ekranda alan önerisi ya da hata paneli üretmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/dataset_1 → project_2/dataset_2` geçişinde ilk polling sinyalinin abort edildiğini, iptalin hata paneli üretmediğini, ikinci kapsamın kendi polling isteğini başlatabildiğini ve unmount sonrasında onun da abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında “Alanları anla” kontrolü mevcut ve etkin kaldı; eski `Alan anlama sonucu` veya `Alan analizi tamamlanamadı` durumu bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `59 passed`; tam frontend regresyonu `229 passed`; TypeScript kontrolü ve Vite production build başarılı (`481.95 kB` JS, gzip `130.43 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Temizleme planı işinin polling döngüsünü proje ve veri seti kapsamına bağlamak; kapsam değişiminde eski planın veya hata durumunun yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Temizleme planı polling kapsam izolasyonu

- **Durum:** Tamamlandı; temizleme planı işinin sonuç bekleme döngüsü proje, aktif veri seti, yeni plan isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectCleaningPlanJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Plan işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id, güncel proje kapsamı ve aktif veri setiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde önceki temizleme planı, plan durumu ve mevcut inceleme işareti sıfırlanıyor; açık polling kimliği geçersizleşiyor. Abort edilmiş veya geç dönen eski polling sonucu yeni ekranda plan ya da hata paneli üretmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1/dataset_1 → project_2/dataset_2` geçişinde ilk polling sinyalinin abort edildiğini, iptalin hata paneli üretmediğini, ikinci kapsamın kendi plan polling isteğini başlatabildiğini ve unmount sonrasında onun da abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında “Temizleme planı” kontrolü mevcut ve etkin kaldı; eski plan sonucu veya `Temizleme planı oluşturulamadı` paneli bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `60 passed`; tam frontend regresyonu `230 passed`; TypeScript kontrolü ve Vite production build başarılı (`482.70 kB` JS, gzip `130.51 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Temizleme planını incelemeye gönderme yanıtını proje ve veri seti kapsamına bağlamak; eski kapsamda tamamlanan mutasyonun yeni ekranda gönderildi veya hata durumu üretmesini önlemek.

### 2026-10-27 — Temizleme planı inceleme gönderimi kapsam izolasyonu

- **Durum:** Tamamlandı; temizleme planını incelemeye gönderme yanıtı artık başlatıldığı proje ve veri seti kapsamından ayrıldıktan sonra yeni ekrana durum yazamıyor.
- **Mutasyon kararı:** İnceleme kaydı sunucuda oluşturulmuş olabileceği için `POST` isteği istemci tarafından zorla abort edilmiyor. Ayrı request id, güncel proje kapsamı ve aktif veri seti birlikte doğrulanıyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde plan state effect'i mevcut inceleme işaretini sıfırlarken açık gönderim kimliğini de geçersizleştiriyor. Eski başarı yeni ekranda `İnceleme kaydı oluşturuldu` metni üretmiyor; eski hata da yeni planı hata durumuna geçirmiyor.
- **Regresyon kanıtı:** DataHub testi `project_1/dataset_1` gönderimini beklemede bırakıp `project_2/dataset_2` kapsamına geçiyor. İlk başarılı yanıtın görünmediğini, ikinci kapsamın kendi planını oluşturup gönderdiğinde yalnız kendi başarı metnini ürettiğini doğruluyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında “Temizleme planı” kontrolü mevcut ve etkin kaldı; eski inceleme başarı metni, takılı gönderim durumu veya plan hata paneli bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef DataHub paketi `25 passed`; tam frontend regresyonu `231 passed`; TypeScript kontrolü ve Vite production build başarılı (`482.87 kB` JS, gzip `130.56 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Temizlenmiş sürüm oluşturma işinin polling döngüsünü proje ve veri seti kapsamına bağlamak; eski işin sonuç, geçmiş özeti veya hata mesajını yeni ekrana yazmasını önlemek.

### 2026-10-27 — Temizlenmiş sürüm oluşturma polling kapsam izolasyonu

- **Durum:** Tamamlandı; temizlenmiş sürüm oluşturma işinin sonuç bekleme döngüsü proje, aktif veri seti, yeni apply isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectCleaningPlanApplyJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Apply işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id, güncel proje kapsamı ve aktif veri setiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde apply durumu ve kullanıcı mesajı sıfırlanıyor, açık polling kimliği geçersizleşiyor. Eski polling sonucu yeni ekranda tamamlandı/hata mesajı ya da temizleme geçmişi üretmiyor; başarılı sonuç yalnız güncel kapsamın `cleaningSummaryRef` değeri üzerine yazılıyor.
- **Regresyon kanıtı:** API testi apply polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi her iki kapsamta düşük riskli planı oluşturup apply işini başlatıyor; proje geçişinde ilk polling sinyalinin, unmount sırasında ikinci sinyalin abort edildiğini ve eski başlangıç/hata mesajının taşınmadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında plan kontrolü mevcut ve etkin kaldı; eski apply başlangıç, başarı veya hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `62 passed`; tam frontend regresyonu `232 passed`; TypeScript kontrolü ve Vite production build başarılı (`483.66 kB` JS, gzip `130.63 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje genelindeki bağlantı planı işinin polling döngüsünü proje kapsamına bağlamak; eski planın, inceleme durumunun veya hata panelinin yeni projeye yazılmasını önlemek.

### 2026-10-27 — Proje bağlantı planı polling kapsam izolasyonu

- **Durum:** Tamamlandı; proje genelindeki bağlantı planı işinin sonuç bekleme döngüsü proje değişimi, yeni plan isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectMasterDatasetPlanJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Plan işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id ve güncel proje kapsamıyla doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje değişiminde önceki bağlantı planı, plan durumu ve inceleme durumu sıfırlanıyor; açık polling kimliği geçersizleşiyor. Abort edilmiş veya geç dönen eski polling sonucu yeni projede plan ya da hata paneli üretmiyor. Aktif veri seti değişimi proje kapsamlı işi gereksiz yere kesmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `project_1 → project_2` geçişinde ilk polling sinyalinin abort edildiğini, iptalin hata paneli üretmediğini, ikinci projenin kendi polling isteğini başlatabildiğini ve unmount sonrasında onun da abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında “Bağlantıları planla” kontrolü mevcut ve etkin kaldı; eski plan sonucu veya `Ana veri planı oluşturulamadı` paneli bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `63 passed`; tam frontend regresyonu `233 passed`; TypeScript kontrolü ve Vite production build başarılı (`484.36 kB` JS, gzip `130.81 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması `[]` sonucu verdi. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje bağlantı planını incelemeye gönderme yanıtını proje kapsamına bağlamak; eski projenin mutasyon yanıtının yeni projede gönderildi veya hata durumu üretmesini önlemek.

### 2026-10-27 — Proje bağlantı planı inceleme yanıtı kapsam izolasyonu

- **Durum:** Tamamlandı; bağlantı planını incelemeye gönderme mutasyonunun geç başarı veya hata yanıtı yalnızca isteğin başladığı proje kapsamında durum güncelleyebiliyor.
- **Mutasyon yaşam döngüsü:** İnceleme `POST` isteği sunucudaki sonucu belirsiz bırakmamak için zorla abort edilmiyor. Her gönderim ayrı request id, proje kapsamı ve plan anlık görüntüsüyle izleniyor; proje değişiminde bekleyen kimlik geçersizleştiriliyor.
- **Kapsam temizliği:** Eski projenin yanıtı yeni projenin görünür planında `submitted` veya `error` durumu üretmiyor. Yeni projenin kendi gönderimi normal biçimde tamamlanıp onay kuyruğu mesajını gösterebiliyor.
- **Regresyon kanıtı:** İki projeli DataHub testi ilk projenin inceleme isteğini bekletiyor, ikinci projenin planını oluşturduktan sonra eski başarı yanıtını çözüyor ve yeni planda gönderildi mesajı oluşmadığını doğruluyor; ikinci projenin kendi yanıtı ise başarı durumunu görünür kılıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler açıldığında “Bağlantıları planla” kontrolü mevcut ve etkin kaldı. Eski inceleme başarı/hata mesajı bulunmadı, belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef DataHub yenileme paketi `28 passed`; tam frontend regresyonu `234 passed`; TypeScript kontrolü ve Vite production build başarılı (`484.49 kB` JS, gzip `130.81 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tekil kaynak çıktısı oluşturma işinin polling döngüsünü proje ve kaynak kapsamına bağlamak; eski çıktı sonucunun yeni ekranda indirme bağlantısı veya hata mesajı üretmesini önlemek.

### 2026-10-27 — Tekil kaynak çıktısı polling kapsam izolasyonu

- **Durum:** Tamamlandı; tekil görsel/belge kaynağından çıktı oluşturma işinin sonuç bekleme döngüsü proje değişimi, kaynak değişimi, yeni çıktı isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectSourceCleanOutputExportJob` geriye uyumlu yedinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Çıktı işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id, güncel proje kapsamı ve aktif kaynakla doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif kaynak değişiminde çıktı durumu, kullanıcı mesajı ve indirme bağlantısı sıfırlanıyor; açık polling kimliği geçersizleşiyor. Abort edilmiş veya geç dönen eski sonuç yeni ekranda başarı/hata mesajı, indirme bağlantısı ya da otomatik indirme üretmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. İki projeli DataHub testi ilk kaynağın polling isteğinin proje geçişinde, ikinci kaynağın isteğinin unmount sırasında abort edildiğini ve iptalin kullanıcıya hata/indirme mesajı taşımadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranı görünür kaldı; eski indirme veya temiz çıktı hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `65 passed`; tam frontend regresyonu `235 passed`; TypeScript kontrolü ve Vite production build başarılı (`485.26 kB` JS, gzip `131.03 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kaynak grubu çıktısı oluşturma işinin polling döngüsünü proje ve kaynak türü kapsamına bağlamak; eski grup çıktısının yeni ekranda indirme bağlantısı veya hata mesajı üretmesini önlemek.

### 2026-10-27 — Kaynak grubu çıktısı polling kapsam izolasyonu

- **Durum:** Tamamlandı; kaynak grubu çıktısı oluşturma işinin sonuç bekleme döngüsü proje değişimi, kaynak türü değişimi, yeni grup çıktısı isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectSourceGroupOutputExportJob` geriye uyumlu yedinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Grup çıktısını kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id ile güncel proje/kaynak türü kapsamına karşı doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Paylaşılan durum güvenliği:** Tekil ve grup çıktı eylemleri aynı kullanıcı mesajı ile indirme bağlantısını kullandığı için yeni başlayan akış diğer türdeki eski polling kimliğini de geçersizleştiriyor. Böylece iki çıktı türü birbirinin başarı, hata veya otomatik indirme sonucunu ezemiyor.
- **Kapsam temizliği:** Proje veya aktif kaynak türü değişiminde çıktı durumu, mesaj ve indirme bağlantısı sıfırlanıyor. Abort edilmiş ya da geç dönen eski grup sonucu yeni ekranda mesaj, bağlantı veya otomatik indirme üretmiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. DataHub testi `TABLE → IMAGE` kapsam geçişinde ilk polling sinyalinin, unmount sırasında ikinci sinyalin abort edildiğini ve iptalin hata/indirme mesajı üretmediğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında “Excel çıktısı oluştur” kontrolü mevcut ve etkin kaldı; eski indirme veya grup çıktı hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `66 passed`; tam frontend regresyonu `236 passed`; TypeScript kontrolü ve Vite production build başarılı (`486.13 kB` JS, gzip `131.13 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tekil veri seti analiz işinin polling döngüsünü proje ve aktif veri seti kapsamına bağlamak; eski analiz sonucu veya hata durumunun yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Tekil veri seti analiz polling kapsam izolasyonu

- **Durum:** Tamamlandı; tekil veri seti analiz işinin sonuç bekleme döngüsü proje değişimi, aktif veri seti değişimi, yeni analiz isteği ve ekran kapanışı sırasında ağ seviyesinde iptal ediliyor.
- **API sözleşmesi:** `getProjectAnalysisResult` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken DataHub polling çağrısı sinyali gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Analiz işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Kuyruğa alma yanıtı request id, güncel proje kapsamı ve aktif veri setiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Proje veya aktif veri seti değişiminde analiz durumu, kullanıcı mesajları, iş kimliği, görünür sonuç ve analiz sonrası taslak/grafik/tahmin state’i temizleniyor. Abort edilmiş veya geç dönen eski sonuç yeni ekranda tamamlandı/hata paneli üretmiyor.
- **Analiz sonrası koruma:** Analiz tamamlandıktan sonra başlayan taslak, soru, grafik ve tahmin hazırlıklarının sonuçları aynı request kimliği ve kapsam kontrolünden geçmeden state’e yazılmıyor. Bu yardımcı isteklerin ağ seviyesinde iptali ayrı mikro adımlara bırakıldı.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. Gerçek filtre önizleme kullanıcı yolunu kullanan iki projeli DataHub testi ilk analiz polling sinyalinin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini ve iptalin eski başlangıç/hata mesajı üretmediğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler açıldığında filtre alanı ve “Filtreyi önizle” eylemi görünür kaldı; boş istek nedeniyle eylem beklenen şekilde pasifti. Eski analiz başlangıç/hata mesajı bulunmadı, yatay taşma oluşmadı ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `67 passed`; tam frontend regresyonu `237 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.36 kB` JS, gzip `131.28 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tekil analiz sonrası soru önerisi işinin polling döngüsünü aynı analiz request kimliği, proje ve veri seti kapsamına bağlamak; kapsam değişiminde yardımcı GET isteğini ağ seviyesinde iptal etmek.

### 2026-10-27 — Analiz sonrası soru önerisi polling kapsam izolasyonu

- **Durum:** Tamamlandı; tekil analiz tamamlandıktan sonra başlayan soru önerisi işinin sonuç bekleme döngüsü aynı analiz controller’ı, request kimliği, proje ve aktif veri seti kapsamına bağlandı.
- **API sözleşmesi:** `getAgenticSuggestedQuestionsJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken DataHub polling çağrısı analiz sinyalini gerçek isteğe iletiyor.
- **Mutasyon ve polling ayrımı:** Soru önerisi işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Başlangıç yanıtı güncel analiz kapsamıyla doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Her polling turu öncesi ve sonrası analiz request kimliği, proje kapsamı ve aktif veri seti doğrulanıyor. Proje/veri seti değişimi veya unmount açık soru isteğini abort ediyor; iptal analiz tamamlandıktan sonra eski soru ya da yardımcı hata mesajı üretmiyor.
- **Regresyon kanıtı:** API testi sinyalin soru önerisi `fetch` çağrısına iletimini doğruluyor. İki projeli DataHub testi ana analizi tamamlayıp taslak/grafik/tahmin çağrılarını geçerli yanıtlarla sürdürüyor, yalnız soru polling’ini bekletiyor; ilk sinyalin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında filtre alanı görünür kaldı; eski soru önerisi veya içgörü taslağı fallback mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `68 passed`; tam frontend regresyonu `238 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.63 kB` JS, gzip `131.30 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz sonrası içgörü taslağı oluşturma isteğini aynı analiz sinyaline bağlamak; kapsam değişiminde tek seferlik taslak `POST` isteğini ağ seviyesinde iptal etmek.

### 2026-10-27 — Analiz sonrası içgörü taslağı istek izolasyonu

- **Durum:** Tamamlandı; tekil analiz tamamlandıktan sonra başlayan içgörü taslağı oluşturma isteği ana analiz controller’ı, request kimliği, proje ve aktif veri seti kapsamına bağlandı.
- **API sözleşmesi:** `createAgenticInsightDraft` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut `{ method: "POST" }` çağrı biçimini korurken DataHub taslak isteği sinyali gerçek `fetch` çağrısına iletiyor.
- **İptal güvenliği:** Bu `POST` kalıcı bir içgörü yayımlamıyor; yalnız ekranda kullanılacak doğrulanmış taslağı oluşturuyor. Bu nedenle kapsam değişiminde isteği abort etmek kullanıcı verisi veya yayın durumu açısından yarım kalmış kalıcı mutasyon üretmiyor.
- **Kapsam temizliği:** Proje/veri seti değişimi veya unmount açık taslak isteğini ağ seviyesinde iptal ediyor. Abort edilmiş ya da geç dönen taslak yeni ekranda içerik veya “yeterli kanıt oluşmadı” fallback mesajı üretmiyor.
- **Regresyon kanıtı:** API testi sinyalin taslak `POST` çağrısına iletimini doğruluyor. İki projeli DataHub testi ana analiz ile soru önerisini tamamlayıp yalnız taslak isteğini bekletiyor; ilk sinyalin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında filtre alanı görünür kaldı; eski taslak fallback veya analiz hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `69 passed`; tam frontend regresyonu `239 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.68 kB` JS, gzip `131.34 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz sonrası grafik planı oluşturma isteğini aynı analiz sinyaline bağlamak; kapsam değişiminde paralel grafik `POST` isteğini ağ seviyesinde iptal etmek.

### 2026-10-27 — Analiz sonrası grafik planı istek izolasyonu

- **Durum:** Tamamlandı; tekil analiz tamamlandıktan sonra başlayan grafik planı oluşturma isteği ana analiz controller'ı, request kimliği, proje ve aktif veri seti kapsamına bağlandı.
- **API sözleşmesi:** `getAgenticChartPlan` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut `{ method: "POST" }` çağrı biçimini korurken DataHub grafik isteği sinyali gerçek `fetch` çağrısına iletiyor.
- **İptal güvenliği:** Bu `POST` kalıcı bir rapor veya içgörü yayımlamıyor; yalnız ekranda kullanılacak türetilmiş grafik planını oluşturuyor. Bu nedenle kapsam değişiminde isteği abort etmek yarım kalmış kalıcı kullanıcı verisi üretmiyor.
- **Kapsam temizliği:** Proje/veri seti değişimi veya unmount açık grafik isteğini ağ seviyesinde iptal ediyor. Abort edilmiş ya da geç dönen plan yeni ekranda grafik veya yardımcı fallback mesajı üretmiyor.
- **Regresyon kanıtı:** API testi sinyalin grafik planı `POST` çağrısına iletimini doğruluyor. İki projeli DataHub testi ana analiz, soru önerisi, taslak ve tahmin zincirini tamamlayıp yalnız grafik isteğini bekletiyor; ilk sinyalin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler ile filtre alanı görünür kaldı; eski taslak fallback veya analiz hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `70 passed`; tam frontend regresyonu `240 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.72 kB` JS, gzip `131.34 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Analiz sonrası tahmin isteğini aynı analiz sinyaline bağlamak; kapsam değişiminde paralel tahmin `GET` isteğini ağ seviyesinde iptal etmek.

### 2026-10-27 — Analiz sonrası tahmin isteği kapsam izolasyonu

- **Durum:** Tamamlandı; tekil analiz tamamlandıktan sonra başlayan tahmin yükleme isteği ana analiz controller'ı, request kimliği, proje ve aktif veri seti kapsamına bağlandı.
- **API sözleşmesi:** `getProjectForecast` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut tek argümanlı `fetch` biçimini korurken DataHub tahmin isteği sinyali gerçek `GET` çağrısına iletiyor.
- **İptal güvenliği:** Tahmin isteği salt okunur, türetilmiş bir sonuç yüklüyor ve kalıcı kayıt oluşturmuyor. Proje/veri seti değişimi veya unmount açık isteği ağ seviyesinde sonlandırıyor.
- **Kapsam temizliği:** Abort edilmiş ya da geç dönen tahmin yeni ekranda tahmin paneli, yönlendirme metni veya ortak içgörü fallback mesajı üretmiyor. Ana analiz, soru, taslak ve grafik sonuçları mevcut request/scope korumalarını sürdürüyor.
- **Regresyon kanıtı:** API testi sinyalin tahmin `GET` çağrısına iletimini doğruluyor. İki projeli DataHub testi ana analiz, soru önerisi, taslak ve grafik zincirini tamamlayıp yalnız tahmin isteğini bekletiyor; ilk sinyalin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler ile filtre alanı görünür kaldı; eski fallback veya analiz hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `71 passed`; tam frontend regresyonu `241 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.77 kB` JS, gzip `131.35 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tahmin hazır olduğunda başlayan tahmin içgörüsü taslağı isteğini aynı analiz sinyaline bağlamak; kapsam değişiminde yardımcı `POST` isteğini ağ seviyesinde iptal etmek.

### 2026-10-27 — Tahmin içgörüsü taslağı istek izolasyonu

- **Durum:** Tamamlandı; hazır tahminden otomatik üretilen içgörü taslağı isteği ana analiz controller'ı, request kimliği, proje ve aktif veri seti kapsamına bağlandı.
- **API sözleşmesi:** `createForecastInsightDraft` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut `{ method: "POST" }` çağrı biçimini korurken DataHub isteği sinyali gerçek `fetch` çağrısına iletiyor.
- **İptal güvenliği:** Taslak `POST` isteği kalıcı içgörü yayımlamıyor; yalnız kaydetme eyleminden önce ekranda kullanılan doğrulanmış taslağı oluşturuyor. Bu nedenle proje/veri seti değişiminde veya unmount sırasında ağ seviyesinde iptal ediliyor.
- **Yaşam döngüsü düzeltmesi:** Önceki fire-and-forget çağrı analiz fonksiyonunun erken tamamlanmasına ve controller referansının taslak sürerken temizlenmesine izin veriyordu. Taslak artık aynı async zincirde bekleniyor; tahmin paneli state'e önce yazılırken controller taslak sonuçlanana ya da abort edilene kadar canlı kalıyor.
- **Kapsam temizliği:** Abort edilmiş veya geç dönen taslak yeni ekranda kaydetme eylemi, taslak içeriği ya da “doğrulanmış kanıt paketi hazırlanamadı” mesajı üretmiyor.
- **Regresyon kanıtı:** API testi sinyalin tahmin taslağı `POST` çağrısına iletimini doğruluyor. İki projeli DataHub testi analiz, soru, ana taslak, grafik ve hazır tahmini tamamlayıp yalnız tahmin taslağını bekletiyor; ilk sinyalin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler ile filtre alanı görünür kaldı; tahmin taslağı fallback veya analiz hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `72 passed`; tam frontend regresyonu `242 passed`; TypeScript kontrolü ve Vite production build başarılı (`487.82 kB` JS, gzip `131.33 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Tahmin içgörüsünü kaydetme mutasyonunun geç başarı veya hata yanıtını proje, analiz işi ve aktif veri seti kapsamına bağlamak; kalıcı `POST` isteğini zorla abort etmeden yeni ekrana durum sızmasını önlemek.

### 2026-10-27 — Tahmin içgörüsü kaydetme yanıtı kapsam izolasyonu

- **Durum:** Tamamlandı; tahmin içgörüsünü kalıcı olarak kaydeden mutasyonun geç başarı veya hata yanıtı başladığı proje, aktif veri seti ve analiz işi dışında görünür durum güncelleyemiyor.
- **Mutasyon yaşam döngüsü:** Kalıcı `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Her kaydetme ayrı request kimliği, analiz request nesli, proje kapsamı, veri seti ve analiz iş kimliğiyle izleniyor.
- **Kapsam temizliği:** Proje/veri seti değişimi, yeni analiz başlangıcı veya ekran kapanışı bekleyen görünür kimliği geçersizleştiriyor ve yayın durumunu sıfırlıyor. Eski başarı ya da hata yeni projede `published`/`error` durumu ve kullanıcı mesajı üretmiyor.
- **Regresyon kanıtı:** İki projeli DataHub testi ilk projenin kaydetme yanıtını bekletiyor, proje geçişinden sonra eski başarıyı çözüyor ve mesaj sızıntısı olmadığını doğruluyor. İkinci projenin kendi analiz ve kaydetme akışı normal başarı durumunu görünür kılıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler ile filtre alanı açılabildi; eski tahmin kaydetme başarı/hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `73 passed`; tam frontend regresyonu `243 passed`; TypeScript kontrolü ve Vite production build başarılı (`488.14 kB` JS, gzip `131.43 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Ana analiz içgörüsünü yayınlama mutasyonunun geç başarı veya hata yanıtını proje, analiz işi ve aktif veri seti kapsamına bağlamak; kalıcı `POST` isteğini zorla abort etmeden yeni ekrana durum sızmasını önlemek.

### 2026-10-27 — Ana analiz içgörüsü yayın yanıtı kapsam izolasyonu

- **Durum:** Tamamlandı; ana analiz içgörüsünü kalıcı olarak yayınlayan mutasyonun geç başarı veya hata yanıtı başladığı proje, aktif veri seti ve analiz işi dışında görünür durum güncelleyemiyor.
- **Mutasyon yaşam döngüsü:** Kalıcı `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Her yayın ayrı request kimliği, analiz request nesli, proje kapsamı, veri seti ve analiz iş kimliğiyle izleniyor.
- **Kapsam temizliği:** Proje/veri seti değişimi, yeni analiz başlangıcı veya ekran kapanışı bekleyen görünür kimliği geçersizleştiriyor ve ana içgörü yayın durumunu sıfırlıyor. Eski başarı ya da hata yeni projede `published`/`error` durumu veya kullanıcı mesajı üretmiyor.
- **Regresyon kanıtı:** İki projeli DataHub testi ilk projenin yayın yanıtını bekletiyor, proje geçişinden sonra eski başarıyı çözüyor ve mesaj sızıntısı olmadığını doğruluyor. İkinci projenin kendi analiz ve yayın akışı normal başarı durumunu görünür kılıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler ile filtre alanı açılabildi; eski ana içgörü yayın başarı/hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `74 passed`; tam frontend regresyonu `244 passed`; TypeScript kontrolü ve Vite production build başarılı (`488.40 kB` JS, gzip `131.48 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Doğal dil grafik görünümü işinin polling döngüsünü proje, analiz işi ve aktif veri seti kapsamına bağlamak; eski grafik sonucunun veya hata mesajının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Doğal dil grafik görünümü polling kapsam izolasyonu

- **Durum:** Tamamlandı; doğal dil grafik görünümü işinin sonuç bekleme döngüsü ayrı controller ve request kimliğiyle proje, aktif veri seti, analiz işi ve analiz request nesline bağlandı.
- **API sözleşmesi:** `getAgenticChartViewRequestJob` geriye uyumlu altıncı parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken DataHub polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** Grafik görünümü işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Başlangıç yanıtı güncel kapsamla doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Her polling turu öncesi ve sonrası request kimliği, proje, aktif veri seti, analiz işi ve analiz request nesli doğrulanıyor. Yeni grafik isteği, proje/veri seti değişimi, yeni analiz başlangıcı veya unmount açık polling isteğini abort ediyor; eski sonuç ya da hata yeni ekrana yazılmıyor.
- **Regresyon kanıtı:** API testi sinyalin grafik görünümü sonuç `fetch` çağrısına iletimini doğruluyor. Gerçek filtre önizleme ve analiz yolunu kullanan iki projeli DataHub testi ilk polling sinyalinin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini ve eski hata mesajı oluşmadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler kontrolü erişilebilir ve kapalı durumda kaldı; eski grafik hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `75 passed`; tam frontend regresyonu `245 passed`; TypeScript kontrolü ve Vite production build başarılı (`489.36 kB` JS, gzip `131.57 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje genelindeki tüm kaynak analizinin polling döngüsünü proje kapsamına bağlamak; proje değişiminde veya unmount sırasında açık sonuç isteğini ağ seviyesinde iptal edip eski sonuç ya da hata mesajının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Proje geneli tüm kaynak analizi polling kapsam izolasyonu

- **Durum:** Tamamlandı; proje genelindeki tüm kaynak analizinin sonuç bekleme döngüsü ayrı controller ve request kimliğiyle proje yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getProjectAllSourceAnalysisResult` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken DataHub polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** Analiz işini kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Başlangıç yanıtı güncel proje ve request kimliğiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği controller ile kesiliyor.
- **Kapsam temizliği:** Her polling turu öncesi ve sonrası request kimliği ile proje kapsamı doğrulanıyor. Yeni analiz başlangıcı, proje değişimi veya unmount açık polling isteğini abort ediyor; eski sonuç, seçili kaynak güncellemesi ya da hata mesajı yeni projeye yazılmıyor.
- **Regresyon kanıtı:** API testi sinyalin proje analizi sonuç `fetch` çağrısına iletimini doğruluyor. İki projeli DataHub testi ilk polling sinyalinin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini ve iptalin kullanıcıya hata veya eski başlangıç mesajı olarak yansımadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Veri ve Analiz ekranında gelişmiş işlemler kapalı ve erişilebilir kaldı; eski proje analizi hata mesajı bulunmadı. Belge genişliği viewport ile `425 px` eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `76 passed`; tam frontend regresyonu `246 passed`; TypeScript kontrolü ve Vite production build başarılı (`490.00 kB` JS, gzip `131.67 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/projects/projectDatasetApi.ts`, `frontend/src/features/projects/projectDatasetApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** İnceleme kuyruğundaki karar mutasyonunun geç başarı veya hata yanıtını proje kapsamı ve seçili inceleme kaydıyla sınırlandırmak; kalıcı `POST` isteğini zorla abort etmeden eski yanıtın yeni öğeye durum ya da mesaj yazmasını önlemek.

### 2026-10-27 — İnceleme kararı yanıt kapsam izolasyonu

- **Durum:** Tamamlandı; inceleme kuyruğundaki kalıcı karar mutasyonunun geç başarı veya hata yanıtı başladığı proje ve seçili inceleme kaydı dışında görünür durum güncelleyemiyor.
- **Mutasyon yaşam döngüsü:** Karar `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Her gönderim ayrı request kimliği, proje kapsamı ve inceleme kaydı kimliğiyle izleniyor.
- **Seçim ve kapsam temizliği:** Kullanıcı başka bir inceleme kartına geçtiğinde, liste yenilemesi seçimi değiştirdiğinde, proje değiştiğinde veya ekran kapandığında bekleyen görünür kimlik geçersizleşiyor; eylem durumu ve eski mesaj temizleniyor.
- **Başarı sürekliliği:** Güncel karar başarıyla tamamlandığında kuyruk yeniden yükleniyor. Karar son bekleyen öğeyi kaldırırsa başarı mesajı boş durum ekranında korunuyor; böylece güvenli yanıt izolasyonu mevcut geri bildirimi kaybettirmiyor.
- **Regresyon kanıtı:** İnceleme kuyruğu testi aynı projede kart değişiminden sonra çözülen eski başarıyı, proje değişiminden sonra dönen eski hatayı ve yeni projenin normal başarı akışını tek senaryoda doğruluyor.
- **Canlı QA:** `425 px` koyu tema İnceleme kuyruğu ekranında sıfır karar boş durumu, yenileme ve geri dönüş eylemleri görünür kaldı. Eski karar hata mesajı bulunmadı, belge genişliği viewport ile eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `37 passed`; tam frontend regresyonu `247 passed`; TypeScript kontrolü ve Vite production build başarılı (`490.28 kB` JS, gzip `131.78 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/ReviewQueue.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** İnceleme kuyruğundaki aynı kapsamlı ardışık liste yenilemelerini request kimliğiyle sıralamak; abort çağrısından sonra geç dönebilen eski yanıtın daha yeni listeyi veya seçimi ezmesini önlemek ve proje belirtilmeyen workspace liste yoluna da iptal sinyali taşımak.

### 2026-10-27 — İnceleme listesi yenileme sıra izolasyonu

- **Durum:** Tamamlandı; inceleme kuyruğundaki liste yüklemeleri controller yanında bağımsız request kimliğiyle sıralandı.
- **API sözleşmesi:** `listPendingReviews` geriye uyumlu üçüncü parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Proje belirtilmeyen workspace liste yolu da artık sinyali gerçek `fetch` çağrısına iletiyor.
- **Aynı kapsam koruması:** Her yeni liste yüklemesi önceki controller'ı abort ediyor. Yanıt geldiğinde sinyal, proje/workspace kapsamı ve en güncel request kimliği doğrulanmadan liste, seçim veya hata durumu güncellenmiyor.
- **Gerçek yarış senaryosu:** Manuel yenileme sürerken güncel bir karar tamamlanıp yeni liste yüklediğinde, abort'u önemsemeyerek geç dönen eski yenileme yanıtı daha yeni listeyi ve seçimi ezemiyor.
- **Regresyon kanıtı:** API testi workspace liste sinyalinin `fetch` katmanına iletimini doğruluyor. İnceleme kuyruğu testi eski isteği bekletip karar sonrası daha yeni listeyi yüklüyor, eski sinyalin abort edildiğini ve geç çözümün güncel “Müşteri tablosu” seçimini değiştirmediğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema İnceleme kuyruğu boş durumunda yenileme eylemi aktif kaldı; eski liste içeriği görünmedi. Belge genişliği viewport ile eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `8 passed`; tam frontend regresyonu `248 passed`; TypeScript kontrolü ve Vite production build başarılı (`490.40 kB` JS, gzip `131.81 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/review/reviewApi.ts`, `frontend/src/features/review/reviewApi.test.ts`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/ReviewQueue.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Yeni Analiz ekranındaki içe aktarma işi polling döngüsünü proje, dosya kuyruğu öğesi ve ekran yaşam döngüsüne bağlamak; proje değişiminde veya unmount sırasında açık `GET` isteğini iptal edip eski ilerleme ya da hata sonucunun görünür kuyruğa yazılmasını önlemek.

### 2026-10-27 — Yeni Analiz içe aktarma polling kapsam izolasyonu

- **Durum:** Tamamlandı; Yeni Analiz ekranındaki her dosyanın içe aktarma sonuç döngüsü kendi controller'ı ve kuyruk öğesi kimliğiyle proje yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getImportJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** Dosyayı kuyruğa alan `POST` isteği sunucu işlemini belirsiz bırakmamak için zorla abort edilmiyor. Başlangıç yanıtı güncel proje, kuyruk öğesi ve controller kimliğiyle doğrulanıyor; yalnız sonuç bekleme `GET` isteği ağ seviyesinde kesiliyor.
- **Çoklu dosya güvenliği:** Controller'lar kuyruk öğesi kimliğiyle ayrı tutuluyor; aynı anda eklenen dosyalar birbirini iptal etmiyor. Proje değişimi veya unmount tüm açık controller'ları abort edip haritayı temizliyor.
- **Kapsam temizliği:** Proje değişiminde eski dosya kuyruğu başlangıç durumuna dönüyor. Abort edilmiş ya da geç dönen ilerleme, başarı, `onImported` bildirimi veya hata yeni proje ekranına yazılmıyor.
- **Regresyon kanıtı:** API testi sinyalin import sonucu `fetch` çağrısına iletimini doğruluyor. İki projeli NewAnalysis testi ilk polling sinyalinin proje geçişinde, ikinci sinyalin unmount sırasında abort edildiğini; eski dosya adı ve hata mesajının görünür kalmadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Yeni Analiz ekranında boş dosya kuyruğu, kaynak seçme eylemi ve güvenlik bilgisi görünür kaldı. Eski import hata mesajı bulunmadı, belge genişliği viewport ile eşleşti ve konsol hata/uyarı listesi boş kaldı.
- **Doğrulama:** Hedef frontend paketleri `14 passed`; tam frontend regresyonu `249 passed`; TypeScript kontrolü ve Vite production build başarılı (`491.07 kB` JS, gzip `132.03 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/import/importApi.ts`, `frontend/src/features/import/importApi.test.ts`, `frontend/src/features/import/NewAnalysis.tsx`, `frontend/src/features/import/NewAnalysis.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Raporlar ekranının başlangıç veri paketini oluşturan dışa aktarımlar, temiz sürümler ve içgörü listesi isteklerini proje kapsamı, request kimliği ve ekran yaşam döngüsüne bağlamak; proje değişiminde veya unmount sırasında açık `GET` çağrılarını iptal edip eski proje verisinin yeni rapor ekranına yazılmasını önlemek.

### 2026-10-27 — Raporlar başlangıç veri paketi kapsam izolasyonu

- **Durum:** Tamamlandı; dışa aktarımlar, temiz veri sürümleri ve doğrulanmış içgörüler tek bir proje veri paketi yaşam döngüsünde toplandı.
- **API sözleşmesi:** `listProjectExports`, `listProjectCleanVersions` ve `listProjectReportInsights` geriye uyumlu isteğe bağlı `AbortSignal` kabul ediyor. Sinyalli çağrılar gerçek `GET` isteklerine aynı controller'ı iletiyor; mevcut sinyalsiz tüketiciler korunuyor.
- **Kapsam ve sıra koruması:** Her paket yüklemesi proje/workspace kapsamı ve artan request kimliğiyle doğrulanıyor. Yeni proje önceki controller'ı abort ediyor; abort'u önemsemeyip geç tamamlanan eski yanıtlar yeni rapor ekranındaki kayıtları, içgörüleri veya temiz sürüm seçimini değiştiremiyor.
- **Bölümsel hata dayanımı:** Üç istek `Promise.allSettled` ile birlikte bekleniyor. Bir bölüm başarısız olduğunda diğer başarılı rapor bölümleri gösterilmeye devam ediyor; başarısız bölüm güvenli boş durumuna dönüyor.
- **Kapsam temizliği:** Proje değişimi arama/format filtrelerini, yönetici raporu seçimini ve önizlemesini, temiz sürüm seçimini ve son temiz dışa aktarımı sıfırlıyor. Ekran kapanışı kalan üç isteği de ağ seviyesinde iptal ediyor.
- **Regresyon kanıtı:** API testleri üç liste çağrısının sinyali `fetch` katmanına ilettiğini doğruluyor. İki projeli yaşam döngüsü testi ilk paketin üç isteğini proje geçişinde, üçüncü projenin üç isteğini unmount sırasında abort ediyor; ilk projenin geç çözülen üç yanıtının ikinci proje içeriğini ezmediğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında yönetici raporu, temiz veri ve proje paketi yüzeyleri görünür kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski proje verisi, görünür hata ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `25 passed`; tam frontend regresyonu `251 passed`; TypeScript kontrolü ve Vite production build başarılı (`491.50 kB` JS, gzip `132.17 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Temiz veri dışa aktarım işinin polling döngüsünü proje ve seçili temiz sürüm kapsamına bağlamak; proje/sürüm değişiminde veya unmount sırasında açık sonuç isteğini iptal edip eski indirme bağlantısı ya da hata mesajının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Temiz veri dışa aktarım polling kapsam izolasyonu

- **Durum:** Tamamlandı; CSV/Excel temiz veri dışa aktarım işinin sonuç bekleme döngüsü proje, seçili temiz sürüm ve ekran yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getCleanVersionExportJob` geriye uyumlu yedinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken Raporlar polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** İşi kuyruğa alan `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Başlatma yanıtı proje+sürüm kapsamı, request kimliği ve controller sahipliğiyle doğrulanmadan polling başlamıyor.
- **Kapsam ve sıra koruması:** Her dışa aktarım ayrı request kimliği ve controller ile izleniyor. Proje veya temiz sürüm değişimi, yeni export başlangıcı ya da unmount açık polling isteğini abort ediyor; her polling turu öncesi ve sonrası güncel kapsam yeniden doğrulanıyor.
- **Sonuç yenileme güvenliği:** Tamamlanan işin indirme kaydı ve ardından yüklenen export listesi aynı controller ve kapsam doğrulamasını paylaşıyor. Eski sonuç yeni projede indirme bağlantısı, kayıt listesi, başarı durumu veya hata mesajı üretemiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. İki projeli Raporlar testi ilk projenin açık isteğini proje geçişinde abort ediyor, abort'u önemsemeyip geç dönen sonucu yoksayıyor ve ikinci projenin isteğinin unmount sırasında iptal edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında temiz veri boş durumu ve diğer rapor yüzeyleri kararlı kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski indirme sonucu, görünür export hatası ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `26 passed`; tam frontend regresyonu `252 passed`; TypeScript kontrolü ve Vite production build başarılı (`492.11 kB` JS, gzip `132.44 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Proje ZIP paketi oluşturma işinin polling döngüsünü proje kapsamına bağlamak; proje değişiminde veya unmount sırasında açık sonuç isteğini iptal edip eski paket kaydı, başarı ya da hata mesajının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Proje ZIP paketi polling kapsam izolasyonu

- **Durum:** Tamamlandı; proje çıktı paketinin sonuç bekleme döngüsü proje kapsamı, request kimliği ve ekran yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getProjectExportPackageJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken Raporlar polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** ZIP işini kuyruğa alan `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Başlatma yanıtı güncel proje kapsamı, request kimliği ve controller sahipliğiyle doğrulanmadan polling başlamıyor.
- **Kapsam ve sıra koruması:** Her paket üretimi ayrı request kimliği ve controller ile izleniyor. Yeni paket başlangıcı, proje değişimi veya unmount açık polling isteğini abort ediyor; her polling turu öncesi ve sonrası güncel kapsam doğrulanıyor.
- **Sonuç yenileme güvenliği:** Tamamlanan paketten sonra yüklenen export listesi aynı controller ve proje doğrulamasını paylaşıyor. Eski paket yeni projede ZIP kaydı, hazır mesajı, yükleme durumu veya hata üretemiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. İki projeli Raporlar testi ilk projenin açık isteğini proje geçişinde abort ediyor, geç çözülen eski paket sonucunu yoksayıyor ve ikinci projenin isteğinin unmount sırasında iptal edildiğini kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında proje paketi yüzeyi ve diğer rapor bölümleri kararlı kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski paket kaydı, görünür paket mesajı/hatası ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `27 passed`; tam frontend regresyonu `253 passed`; TypeScript kontrolü ve Vite production build başarılı (`492.67 kB` JS, gzip `132.66 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Kanıt PDF oluşturma işinin polling döngüsünü proje ve seçili doğrulanmış içgörü kapsamına bağlamak; proje/içgörü seçimi değişiminde veya unmount sırasında açık sonuç isteğini iptal edip eski rapor kaydı ya da hata mesajının yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Kanıt PDF polling kapsam izolasyonu

- **Durum:** Tamamlandı; kanıt PDF işinin sonuç bekleme döngüsü proje, tek seçili doğrulanmış içgörü ve ekran yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getEvidencePdfExportJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken Raporlar polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** Kanıt PDF işini kuyruğa alan `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Başlatma yanıtı güncel proje+içgörü kapsamı, request kimliği ve controller sahipliğiyle doğrulanmadan polling başlamıyor.
- **Seçim kapsamı:** Tek seçili içgörü kaldırıldığında, ikinci bir içgörü seçildiğinde veya başka bir tekil içgörüye geçildiğinde mevcut controller abort ediliyor; kanıt yükleme ve hata durumu yeni seçime temiz başlıyor.
- **Sonuç yenileme güvenliği:** Tamamlanan PDF ardından yüklenen export listesi aynı controller ve kapsam doğrulamasını paylaşıyor. Eski seçim/proje sonucu yeni ekranda rapor kaydı, başarı durumu veya hata mesajı üretemiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. Raporlar yaşam döngüsü testi içgörü seçimi değişimi, proje geçişi ve unmount sırasında açık istekleri abort ediyor; abort'u önemsemeyip geç dönen eski PDF sonucunun görünür duruma sızmadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında kanıt raporu eylemi boş seçimde doğru şekilde pasif kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski kanıt raporu, görünür hata ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `28 passed`; tam frontend regresyonu `254 passed`; TypeScript kontrolü ve Vite production build başarılı (`493.31 kB` JS, gzip `132.76 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Birleşik yönetici raporu önizleme işinin polling döngüsünü proje ve seçili içgörü kümesi kapsamına bağlamak; proje/seçim değişiminde veya unmount sırasında açık sonuç isteğini iptal edip eski önizleme ya da hata durumunun yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Birleşik yönetici önizleme polling kapsam izolasyonu

- **Durum:** Tamamlandı; birleşik yönetici raporu önizleme işinin sonuç bekleme döngüsü proje, seçili içgörü kümesi ve ekran yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getCombinedManagerReportDraftJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken Raporlar polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Mutasyon ve polling ayrımı:** Taslak işini kuyruğa alan `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Başlatma yanıtı güncel proje+seçim kapsamı, request kimliği ve controller sahipliğiyle doğrulanmadan polling başlamıyor.
- **Seçim kapsamı:** Seçili içgörü kimlikleri sıralanmış sabit bir kapsam anahtarında tutuluyor. İçgörü ekleme/çıkarma, proje değişimi, yeni önizleme isteği veya unmount açık controller'ı abort ediyor; önizleme, yönetici durumları ve hata temizleniyor.
- **Geç yanıt güvenliği:** Her polling turu öncesi ve sonrası güncel kapsam doğrulanıyor. Eski seçim/proje için tamamlanan taslak yeni ekranda önizleme içeriği, tamamlanmış akış durumu veya hata mesajı üretemiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. Raporlar yaşam döngüsü testi seçim kümesi değişimi, proje geçişi ve unmount sırasında açık istekleri abort ediyor; abort'u önemsemeyip geç dönen eski taslağın görünür duruma sızmadığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında yönetici önizlemesi doğru “Bekliyor” durumunda kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski önizleme, görünür alarm ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `29 passed`; tam frontend regresyonu `255 passed`; TypeScript kontrolü ve Vite production build başarılı (`493.94 kB` JS, gzip `132.93 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Birleşik yönetici PDF işinin polling döngüsünü proje, seçili içgörü kümesi ve bu seçim için hazırlanmış önizleme kapsamına bağlamak; kapsam değişiminde veya unmount sırasında açık sonuç isteğini iptal edip eski PDF kaydı ya da hata durumunun yeni ekrana yazılmasını önlemek.

### 2026-10-27 — Birleşik yönetici PDF polling kapsam izolasyonu

- **Durum:** Tamamlandı; birleşik yönetici PDF işinin sonuç bekleme döngüsü proje, seçili içgörü kümesi, güncel önizleme ve ekran yaşam döngüsüne bağlandı.
- **API sözleşmesi:** `getCombinedManagerReportPdfJob` geriye uyumlu beşinci parametre olarak isteğe bağlı `AbortSignal` kabul ediyor. Sinyalsiz tüketiciler mevcut çağrı biçimini korurken Raporlar polling çağrısı sinyali gerçek `GET` isteğine iletiyor.
- **Önizleme kapsamı:** PDF kapsam anahtarı proje ve sıralanmış içgörü kümesine ek olarak güncel önizlemenin içerik imzasını içeriyor. Aynı seçimle önizleme yenilendiğinde dahi eski PDF işi geçersizleşiyor.
- **Mutasyon ve polling ayrımı:** PDF işini kuyruğa alan `POST` isteği sunucu sonucunu belirsiz bırakmamak için zorla abort edilmiyor. Başlatma yanıtı request kimliği, controller sahipliği ve güncel kapsamla doğrulanmadan polling başlamıyor.
- **Sonuç yenileme güvenliği:** Seçim/önizleme/proje değişimi, yeni PDF isteği veya unmount açık polling isteğini abort ediyor. Tamamlanan işten sonraki export listesi yenilemesi aynı sinyali paylaşıyor; eski iş PDF kaydı, “Kütüphaneye eklendi” durumu veya hata üretemiyor.
- **Regresyon kanıtı:** API testi polling sinyalinin `fetch` katmanına iletimini doğruluyor. Raporlar testi gerçek önizleme polling'ini tamamlayıp PDF isteğini bekletiyor; seçim değişimi, proje geçişi ve unmount iptallerini ve geç PDF sonucunun yoksayıldığını kanıtlıyor.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında PDF aşaması doğru başlangıç durumunda kaldı. Belge genişliği viewport ile `425 px` eşleşti; eski PDF, yanlış tamamlandı durumu, görünür alarm ve konsol uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `30 passed`; tam frontend regresyonu `256 passed`; TypeScript kontrolü ve Vite production build başarılı (`494.55 kB` JS, gzip `132.95 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/reports/Reports.refresh.test.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Raporlar bileşeninde artık çağrılmayan kapsam dışı `loadExports` yardımcı yolunu kaldırmak ve tüm aktif rapor yenilemelerinin yalnız controller/request kimliği korumalı yollar üzerinden geçtiğini doğrulamak.

### 2026-10-27 — Raporlar kapsam dışı yenileme yolunun kaldırılması

- **Durum:** Tamamlandı; artık hiçbir üretim akışı tarafından çağrılmayan ve `AbortSignal` taşımayan `loadExports` yardımcı yolu Raporlar bileşeninden kaldırıldı.
- **Aktif yol denetimi:** `listProjectExports` artık bileşende yalnız beş aktif noktadan çağrılıyor: başlangıç veri paketi ile temiz veri, proje ZIP, kanıt PDF ve birleşik yönetici PDF tamamlanma yenilemeleri. Beş çağrının tamamı kendi controller sinyalini gerçek `GET` isteğine iletiyor.
- **Kapsam garantisi:** Export listesini proje/request kimliği korumalarını atlayarak yenileyebilecek bağımsız bir yardımcı yol kalmadı. Statik taramada `loadExports` eşleşmesi bulunmadı ve üretim dışı testler hariç tüm çağrı noktaları tek tek doğrulandı.
- **Canlı QA:** `425 px` koyu tema Raporlar ekranında belge ve gövde genişliği viewport ile eşleşti. Başlık ve rapor oluşturma yüzeyleri görünür kaldı; eski içerik, alarm, konsol hatası veya uyarısı bulunmadı.
- **Doğrulama:** Hedef Raporlar paketleri `30 passed`; tam frontend regresyonu `256 passed`; TypeScript kontrolü ve Vite production build başarılı (`494.55 kB` JS, gzip `132.95 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Impeccable hedef taraması temiz geçti. Backend kodu değişmediği için güncel `525 passed, 15 skipped` tabanı korundu.
- **Etkilenen dosyalar:** `frontend/src/features/reports/Reports.tsx`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki mikro adım:** Üretim arayüzünde artık tüketilmeyen eski senkron Raporlar API oluşturma sözleşmelerini test ve geçmiş uyumluluk etkisiyle birlikte sınıflandırmak; ilk güvenle kaldırılabilir legacy uç kümesini ayrı bir değişiklikte temizlemek.


### 2026-10-28 — Raporlar eski istemci API temizliği ve faz kapanışı

- **Durum:** Mevcut Raporlar/frontend asenkron sağlamlaştırma fazındaki altı kapanış adımı tamamlandı; bu fazda kalan adım yok.
- **Temizlenen istemci yolları:** Temiz veri, proje ZIP, kanıt PDF, tekil/birleşik yönetici taslağı ve tekil/birleşik yönetici PDF üretimi için kullanılmayan yedi senkron fonksiyon; kullanılmayan tekil yönetici PDF job başlatma/sorgulama fonksiyonları ve `ManagerReportDraft` tipi kaldırıldı.
- **Kapsam/uyumluluk:** Değişiklik yalnız frontend istemci modülü ile ilgili testleri kapsar. Backend endpoint'leri korunur. Aktif asenkron API fonksiyonlarının gövdeleri, AbortSignal iletimi ve Reports bileşeni değişmedi; kaldırılan sembollerin kaynakta kalan referansı yok.
- **Test bakımı:** Yalnız kaldırılan yollara ait altı eski test çıkarıldı. Aktif API sözleşmesi, proje/seçim yaşam döngüsü ve geç yanıt izolasyonu testleri korundu; test sayısının 256'dan 250'ye inmesi bu temizliğin sonucudur.
- **Doğrulama:** Hedef Raporlar paketleri `24 passed`; tam frontend `250 passed`; TypeScript/Vite production build başarılı (`494.55 kB` JS, gzip `132.95 kB`; `208.47 kB` CSS, gzip `31.49 kB`). Backend host regresyonu `525 passed, 15 skipped`; PostgreSQL/Redis/MinIO destekli Compose entegrasyonu `100 passed`.
- **Canlı QA:** Güncel web image'ı derlenip API/worker ve yerel bağımlılıklar başlatıldı. Raporlar ekranı gerçek projedeki 10 çıktıyı yükledi; içgörü seçimi önizleme/kanıt eylemlerini etkinleştirdi, seçim geri alındı. Rapor kütüphanesinde 10 indirme bağlantısı görünür. `425 px` koyu tema ekranında belge/gövde genişliği `425 px`; görünür alarm ve konsol hatası/uyarısı yok. Geçici viewport ayarı geri alındı.
- **Etkilenen dosyalar:** `frontend/src/features/reports/reportApi.ts`, `frontend/src/features/reports/reportApi.test.ts`, `AUDIT.md`, `PROGRESS.md`.
- **Sonraki adım:** Bu faz kapalıdır. Yeni ürün geliştirmeleri veya backend API kaldırmaları ayrı kapsam olarak ele alınmalıdır.


### 2026-10-28 — İzole yerel uçtan uca doğrulama ve yayın hazırlığı

- **Durum:** Yerel kapsam tamamlandı. Önceki Raporlar fazı kapanışından sonra kullanıcı yerel uçtan uca doğrulama/yayın hazırlığını seçti; bu yeni operasyonel kapsam, production deploy içermez.
- **Yeni araç:** `infra/scripts/local_release_check.py`; her çalıştırmada ayrı rastgele Compose projesi, boş volume'lar, loopback portları ve sentetik veriler kullanır. Gerçek DB/S3/AI bağlantı değişkenleri devralınmaz; AI anahtarı/modeli boş tutulur. Araç hata veya başarı sonrasında yalnız kendi servis/volume'larını temizler ve içeriği/secret'ları içermeyen JSON kanıtı yazar.
- **Bulunan ve düzeltilen hata 1:** `.env.example` içinde belgelenen `TRUVEN_AUTH_TOKEN_SUBJECTS_JSON`, API Compose environment'ına aktarılmıyordu; geçerli test tokenı `401` alıyordu. API environment aktarımı eklendi; boş ve dolu yapılandırma testleri önce başarısız, düzeltme sonrası başarılı oldu.
- **Bulunan ve düzeltilen hata 2:** Kalıcı export repository'si eksik/kapsam dışı kayıtta `NoResultFound` üretiyor ve indirme `500` dönüyordu. In-memory repository ile aynı `KeyError` sözleşmesine geçirildi; kayıt yok/başka proje/başka workspace durumlarında storage okunmadan `404` döndüğünü kanıtlayan üç regresyon testi eklendi.
- **Gerçek HTTP kanıtı:** İki 30 satırlık CSV import job'ı ve clean sürümler, raw export reddi (`422`), tokensız review kararı reddi (`401`), üyelik doğrulamalı karar, kayıtlı tool analizi, teknik bağlantı, doğrulanmış içgörü, CSV/XLSX/kanıt PDF/birleşik yönetici önizlemesi ve PDF/proje ZIP işleri tamamlandı. Beş çıktı indirildi; farklı projeden indirme `404` döndü. API/worker restart sonrası kayıtlar ve dosya SHA-256 özetleri korundu.
- **Restore kanıtı:** Worker durdurulduktan sonra PostgreSQL custom dump ayrı veritabanına yüklendi; 29 public tablonun sıralanmış tüm satır özetleri eşleşti. 32 MinIO nesnesi ayrı bucket'a okunup yazıldı ve tüm içerik özetleri eşleşti. 62 correlation ID kaydedildi; geçici servis/volume temizliği başarılı.
- **Doğrulama:** Backend ve altyapı koruma testleri birlikte `537 passed, 15 skipped` (backend `528`, infra `9`). Frontend kodu değişmedi; aynı kaynak için önceki `250 passed` ve production build kanıtı geçerli. Gerçek HTTP/worker/restore provasında 10 kontrol geçti. Güncel kodla yeniden derlenen Compose servisli paketinde `100 passed`; düzeltmeler mevcut yerel API/worker servislerine de uygulandı.
- **Belgeler:** `README.md`, `docs/RELEASE_GATE.md`, `infra/runbooks/{DEPLOYMENT,LOCAL_RELEASE_CHECK}.md`, `AUDIT.md`; makinece okunabilir kanıt `test-artifacts/local-release-check.json`.
- **Sınır/sonraki iş:** Dış staging UAT, production point-in-time recovery ve şifreli backup/retention politikaları, object metadata/policy restore ve rollback sorumlusu kararı halen açık. Yerel logical restore sonucu bunların yerine geçmez.


### 2026-10-28 — Ayrı web/API staging uyumluluğu

- **Durum:** Yerel yayın hazırlığının devamı olarak tamamlandı. Dış altyapı veya ücretli kaynak oluşturulmadı.
- **Bulgu 1 ve kırmızı kanıt:** `VITE_API_ORIGIN` dolu staging web image'ı, ağsız bağımsız `nginx -t` kontrolünde yerel `api` DNS adını çözemediği için açılmıyordu. API origin'i dolu build artık proxy gerektirmeyen ayrı Nginx include dosyasını seçer; boş origin ile Local Compose `/api/` proxy modu korunur. Ayrı API modunda web `/api/` yolu `404` döner.
- **Bulgu 2 ve düzeltme:** API CORS origin'i sabit localhost değeriydi. `TRUVEN_CORS_ORIGINS_JSON` doğrulanan explicit origin listesi olarak Settings ve Compose/API environment'ına bağlandı. Varsayılanlar localhost ve 127.0.0.1:5173; wildcard, URL içindeki kullanıcı bilgisi, path/query/fragment, yanlış JSON ve port reddedilir. `[]` cross-origin erişimi kapatır. İzinli tarayıcı origin'i `X-Correlation-ID` başlığını okuyabilir.
- **Test kanıtı:** Yeni 14 CORS yapılandırma testi önce eksik davranış nedeniyle başarısız oldu, sonra geçti. Tam backend+altyapı regresyonu `551 passed, 15 skipped` (backend `542`, infra `9`).
- **Gerçek HTTP kanıtı:** Yerel prova CORS preflight/izin dışı origin ve web static/proxy kontrolleriyle 12 kontrole genişletildi; tümü geçti. Önceki import/review/analiz/beş çıktı/restart/proje izolasyonu ve restore kanıtları da tekrar geçti; 29 tablo ve 32 nesne eşleşti, geçici ortam temizlendi.
- **Bağımsız image kanıtı:** Staging API origin'iyle derlenen web image'ı, `--network none` koşulunda Nginx yapılandırma kontrolünü geçti; doğru API origin'i static bundle'da doğrulandı. Nginx gerçekten başlatılıp HTTP root HTML ve `/api/` için 404 davranışı da ağsız container'da geçti (üç standalone kontrol). Makinece okunabilir sonuç `test-artifacts/staging-web-smoke.json`.
- **Belgeler ve runtime:** README, Railway/local release runbook'ları, `.env.example`, release gate ve audit güncellendi. Aynı-origin yerel kurulumun davranışını koruyan güncel API/worker/web image'ları uygulandı.
- **Sıradaki dış bağımlılık:** Gerçek staging domain/altyapı ve production auth/OAuth/sandbox/backup politikası kararları ile dış UAT. Yerel image/CORS kanıtı production yayın onayı değildir.


### 2026-10-28 — Kullanım kapsamı: yalnız yerel

- Kullanıcı uygulamayı şu anda yerelde çalıştıracağını belirtti; dış staging ve canlıya alma aktif iş kapsamından çıkarıldı.
- Mevcut API, worker, PostgreSQL, Redis ve MinIO healthy; web çalışıyor. API readiness `200`, worker health ve yerel web HTTP kontrolleri başarılı.
- Kullanım adresi: `http://localhost:5173`. Yeni dış servis veya domain gerekmiyor.


### 2026-10-28 — Yerelde kullanılabilir örnek proje

- **Durum:** Tamamlandı; kullanıcı yerel kullanımda devam etmek istediği için mevcut projelerden ayrı bir örnek şirket/proje hazırlandı.
- **Örnek:** `Yerel Deneme — Ekim 2026` → `24 Aylık Örnek Satış Analizi`; tamamen sentetik 24 aylık, üç bölgeli 72 satış kaydı.
- **Gerçek UI doğrulaması:** Şirket/proje oluşturma, CSV dosya seçimi ve import, proje analizi, üç karar odaklı bulgunun gösterilmesi, üç bulgudan yönetici önizlemesi, PDF rapor ve temiz CSV üretimi tamamlandı. Rapor kütüphanesinde iki hazır çıktı ve indirme bağlantıları doğrulandı; konsol hatası/uyarısı yok.
- **Kalıcı çıktı:** Proje yerel veritabanında bırakıldı. Uygulama kodu değişmedi; örnek veri, kullanım yönergesi, sonuç kimlikleri ve ekran kanıtı `test-artifacts/local-demo/` altında bulunuyor.
- **Kapsam:** Yalnız yerel kullanım; mevcut projeler korunur. Sonraki çalışma kullanıcının yerel kullanımda ihtiyaç duyduğu geliştirme veya düzeltmedir.


### 2026-10-28 — Boş Veri ve analiz ekranı: uygulama özeti

- **Kapsam:** Yalnız boş projede veri hazırlık durumunun doğru seçilmesi; mevcut görsel düzen ve metinler korunur.
- **Gerekçe:** Kaynak envanteri boşken tablo olmayan kaynak varsayımı, “Kaynak yapılandırıldı” mesajını gösteriyor. Seçili kaynak yokluğu mevcut `idle` durumuna ayrılacak; gerçek belge/görsel kaynağının `not_applicable` mesajı korunacak.
- **Tasarım:** DESIGN §2.4 doğru durum görünürlüğü, §5.3 Data Hub kaynak bağlamı ve semantik durum rolleri. Impeccable clarify yönergeleri uygulanır; yeni görsel yüzey veya ürün iddiası eklenmez.
- **Doğrulama:** Boş proje → belge projesi → boş proje geçişini gerçek effect'lerle çalıştıran regresyon testi; hedef/tam frontend paketi, build ve masaüstü/mobil canlı kontrol.


### 2026-10-28 — Boş projede veri hazırlık durumu düzeltildi

- **Durum:** Tamamlandı. Kaynak seçili değilken kalite durumu `idle` olarak kalıyor; yalnız gerçek belge/görsel kaynağı seçildiğinde `not_applicable` kullanılıyor. Görsel düzen ve mevcut metinler değişmedi.
- **Regresyon:** Gerçek effect yaşam döngüsüyle boş proje → belge projesi → boş proje geçişi test edildi. Önce boş projede “Kaynak yapılandırıldı” bulunduğu için test başarısız oldu; düzeltmeyle “Veri kontrolü bekliyor” ve belge mesajının korunması doğrulandı.
- **Doğrulama:** İlgili Data Hub paketlerinde `75 passed`; tam frontend `251 passed`; TypeScript/Vite production build başarılı (`494.58 kB` JS, gzip `132.97 kB`). Impeccable hedef taraması temiz. Backend değişmedi.
- **Canlı kontrol:** `Yerel Deneme — Ekim 2026` şirketine `Boş Proje Örneği` eklendi. Veri hazırlık durumunda bekleme mesajı doğrulandı. Masaüstü `1280 px` ve mobil `425 px` belge genişliği viewport ile eşleşti; konsol hatası/uyarısı yok. Mobil ve masaüstü kanıtları `test-artifacts/local-demo/bos-proje-{mobil,desktop}.jpg`; viewport override temizlendi. Yalnız yerel web image'ı yeniden derlendi ve çalıştırıldı.
- **Dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `PROGRESS.md`, `AUDIT.md`.


### 2026-10-28 — Boş proje kaynak alanı: uygulama özeti

- **Kapsam:** Yerel Veri ve analiz ekranında veri olmadığı doğrulandığında kaynak önizlemesi ve sonraki adım doğru boş duruma ayrılır; mevcut yerleşim/tokenlar korunur.
- **Tasarım:** DESIGN §2.4 ve §5.3; Impeccable clarify. Henüz yüklenmeyen veya hata veren envanter boş proje gibi sunulmaz. Boş projede sonraki eylem “Veri ekle” olur; yüklü projelerin analiz davranışı korunur.
- **Doğrulama:** Boş → belge → boş proje geçişi ve çalışan ekleme eylemi; loading/error negatif senaryoları; frontend test/build ve masaüstü/mobil canlı kontrol.


### 2026-10-28 — Boş projede kaynak önizlemesi ve sonraki eylem

- **Durum:** Tamamlandı. Kaynak ve veri seti listeleri başarıyla yüklenip gerçekten boşsa önizlemede “Henüz kaynak eklenmedi” gösterilir. Sahte hazırlık mesajı, analiz etiketi ve sıfır kaynaklı lineage kaldırıldı; başlık durum özeti de boşluğu doğru anlatır.
- **Eylem:** Sonraki adım “İlk veri kaynağını ekleyin”; çalışan “Veri ekle” eylemi mevcut onAddDataset akışını kullanır. Dolu projelerin analiz/inceleme davranışı ve mevcut görsel tokenlar korunur.
- **Regresyon:** Boş → belge → boş proje geçişinde mesajlar ve çalışan eylem; envanter yükleniyor/hatalı durumlarında boş proje iddiasının gösterilmemesi test edildi. Hedef paket `77 passed`; tam frontend `253 passed`; TypeScript/Vite build başarılı (`495.42 kB` JS, gzip `133.19 kB`; CSS değişmedi). Impeccable hedef taraması temiz. Backend değişmedi.
- **Canlı QA:** Mevcut `Boş Proje Örneği` kullanıldı; yeni veri veya proje eklenmedi. 1280 px masaüstü ve 425 px mobilde belge genişliği viewport ile eşleşti. Sonraki adım düğmesi gerçek Yeni analiz/dosya yükleme ekranını açtı; konsol hatası/uyarısı yok. Ekran kanıtları `test-artifacts/local-demo/bos-kaynak-{desktop,mobil}.jpg`; geçici viewport ayarı temizlendi. Yalnız yerel web image'ı güncellendi.
- **Dosyalar:** `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/review/DataHubReview.refresh.test.tsx`, `PROGRESS.md`, `AUDIT.md`.


### 2026-10-28 — Servisli testlerin yerel uygulama verilerinden ayrılması

- **Durum:** Tamamlandı. Yerel kullanımda test şirketleri birikmesinin nedeni, `db-test` profilinin gerçek uygulamanın PostgreSQL/Redis/MinIO servislerini kullanmasıydı. Mevcut kayıtlar silinmedi.
- **Değişiklik:** Ayrı test ağına bağlı `postgres-test`, `redis-test`, `minio-test` ve `migrate-test` eklendi. Depolar tmpfs kullanır; uygulama ağına bağlı değildir ve host portu açmaz. Test bağlantı adresleri/kimlikleri uygulama ortamından devralınmaz; harici AI anahtarı boş kalır.
- **Tekrar çalıştırma:** `python3 infra/scripts/service_tests.py`; her seferinde `truven-tests-<rastgele>` projesi oluşturur, örnek ayarla çalışır ve `finally` içinde yalnız bu projeyi temizler. Test başarısızlığı ve temizlik başarısızlığı çıkış koduna yansır. Eski doğrudan `db-test` komutu da artık uygulama depolarına bağlanmaz; otomatik temizlik için yeni komut önerilir.
- **Regresyon:** 16 yeni koruma testi eklendi; ilk 13 test mevcut paylaşılan bağlantılar ve eksik runner nedeniyle kırmızıydı. Ağ/bağımlılık/port ayrılığı, geçici depolama, bağlantı ayarlarının devralınmaması, proje adı sınırı, başarı/hata sonrasında temizlik ve çıkış kodları doğrulandı. Mevcut ağ testi yeni ayrımı yansıtacak biçimde güncellendi.
- **Doğrulama:** Tam host backend+infra `567 passed, 15 skipped` (backend `542`, infra `25`). Gerçek, boş ve geçici servislerde `100 passed`; ardından container ve test ağı temizlendi. Frontend değişmedi; önceki `253 passed` ve build kanıtı geçerli.
- **Veri koruma kanıtı:** Çalışan yerel uygulamanın 29 public tablosundaki tüm satırların sıralanmış özetleri, Redis içerik özeti ve MinIO nesne envanteri önce/sonra birebir eşleşti. `test-artifacts/service-isolation/{before,after,result}.json` ve `run.log`.
- **Belgeler:** README, release gate, acceptance matrix, deployment runbook ve audit yeni komuta geçirildi. Dış staging/deploy yapılmadı.


### 2026-10-28 — Eksik ve kapsam dışı kalıcı veri seti okumaları

- **Kapsam/gerekçe:** Yerel incelemede veri hazırlık özeti ve asenkron CSV export isteğinin bulunmayan sürüm/veri setinde gerçek HTTP `500` döndürdüğü doğrulandı. PostgreSQL adaptörünün `.one()` hatası, route katmanının beklediği `KeyError` sözleşmesini karşılamıyordu. Sonraki iş, üç dataset okumasının bu sözleşmeyle uyumlu hale getirilmesi ve boş/kapsam dışı kayıtta dosya/iş yan etkilerinin engellenmesidir.
- **Kırmızı kanıt:** Gerçek SQL adaptörü kullanan 14 regresyon testi, `500` yanıtları ve `NoResultFound` nedeniyle başarısız oldu.

- **Tamamlandı:** `PostgresDatasetRepository.get_version`, `get_version_for_project` ve `get_raw_version_for_project` eksik satırı açıkça kontrol edip `KeyError` üretir. Beklenmeyen SQL hataları yakalanmaz. Route katmanının mevcut `404` sözleşmesi çalışır; dosya ve iş yaratma işlemlerine geçilmez.
- **Testler:** 14 yeni regresyon testi, gerçek SQL sorgularıyla eksik kayıt/başka proje/başka workspace için temizlik özeti, import retry ve senkron/asenkron export isteklerini kapsar. Ham sürümü bulunmayan veri seti ve eksik doğrudan sürüm okuması da kontrol edildi. Mevcut PostgreSQL lineage testi başarılı okumalar ve negatif kapsam sorgularıyla genişletildi. Yeni dosya servisli profile eklendi.
- **Sonuç:** Hedef paket `48 passed`; tam backend+infra `581 passed, 15 skipped` (backend `556`, infra `25`); izole PostgreSQL/Redis/MinIO paketi `114 passed`. Geçici test ağı/servisleri temizlendi. Frontend değişmedi.
- **Canlı kanıt:** Güncel API ve worker yerelde yeniden derlendi. Sekiz eksik/kapsam dışı istek `404` döndü; 72 satırlık örneğin temizlik özeti çalıştı. Hazırlık ve listeleme dahil 14 HTTP kontrolü correlation ID ile kaydedildi. Tüm servisler sağlıklı; 29 tablo/Redis/MinIO envanteri önce/sonra eşleşti. `test-artifacts/dataset-scope/` altında test logları, HTTP ve özet kanıtı bulunur.


### 2026-10-28 — Şirket/proje adı doğrulaması

- **Kapsam/gerekçe:** Yerel kullanım kontrolünde şirket ve proje isteğinin yalnız whitespace içeren adları kabul ettiği, route `.strip()` uyguladıktan sonra boş ad kaydedebildiği doğrulandı. Ayrıca geçerli 200 karakterlik adın çevresindeki boşluklar nedeniyle reddedildiği görüldü. API adı trim ettikten sonra 1–200 karakter aralığını doğrulayacak; iç boşluklar ve proje amacı korunacak.
- **Kırmızı kanıt:** 18 senaryonun 8’i mevcut davranış nedeniyle başarısız oldu: altı boşluk adı `422` yerine `201`, iki çevresi boşluklu 200 karakterlik ad `201` yerine `422` aldı. Çalışan container’daki modeller de kayıt oluşturmadan aynı hatayı doğruladı.

- **Tamamlandı:** Ortak `CompanyProjectName` Pydantic türü her iki istek modelinde önce whitespace temizliği, ardından 1–200 karakter sınırı uygular. Adın iç boşlukları ve diğer alanlar korunur. Frontend değişmedi.
- **Regresyon:** 18 API senaryosu; boş/yalnız whitespace/Unicode boşluk/201 karakterlik adlar, Türkçe ad, baş/son boşluklu 200 karakter sınırı ve iç boşlukların korunması. Geçersiz adlarda workspace ve repository yazma çağrılarının hiç yapılmadığı doğrulandı. Yeni dosya izole servisli test profiline de eklendi.
- **Doğrulama:** İlgili şirket/proje paketi `57 passed, 1 skipped`; tam backend+infra `599 passed, 15 skipped` (backend `574`, infra `25`); gerçek izole servis paketi `132 passed`. Geçici test servisleri ve ağı temizlendi.
- **Canlı kanıt:** Yerel API/worker yeniden derlendi; tüm bağımlılıklar healthy. 12 hatalı ad isteği gerçek HTTP üzerinden kayıt oluşturmadan `422` aldı. Altı geçerli model kontrolü, 200 karakter ve Unicode adlar dahil geçti; readiness/listeleme ile toplam 17 HTTP kontrolü correlation ID taşıdı. Uygulamanın 29 tablosu, Redis içeriği ve MinIO nesne envanteri önce/sonra değişmedi. `test-artifacts/name-validation/{result,http}.json` ile test ve runtime logları kaydedildi.


### 2026-10-28 — Proje oluşturma hata durumu: uygulama özeti

- **Kapsam:** Mevcut Ana sayfa/proje oluşturma formunda başarısız API isteği görünür ve erişilebilir hata üretmeli; ad/amaç korunmalı, yeniden deneme çalışmalı. Gönderim sırasında form kontrolleri kilitlenmeli, çift gönderim önlenmeli ve şirket/proje bağlamı değiştirilmişse eski yanıt yeni bağlamı seçmemeli.
- **Tasarım:** DESIGN §14 semantik hata ilişkileri ve odak; §18 hata/yükleme durumları. Impeccable harden yönergeleri. Mevcut form yerleşimi, renk tokenları ve başarılı oluşturmanın davranışı korunur; yeni ekran veya tasarım yönü eklenmez.
- **Doğrulama:** Başarısız istekten yeniden deneme, gönderim kilidi, bağlam değişimi negatif senaryoları; tam frontend test/build, Impeccable hedef taraması ve sınırlı masaüstü/mobil tarayıcı kontrolü.

- **Tamamlandı:** `addProject` hata yakalayıp alanları koruyan Türkçe kurtarma mesajı gösterir. Hata programatik odak, `role=alert` ve form `aria-describedby` ilişkisi taşır. `aria-busy`, disabled kontroller ve senkron ref kilidi gönderim durumunu yönetir. Şirket/form bağlamı değişince eski yanıt geçerli seçimi değiştirmez; yeniden açılış ve yeni deneme eski hatayı temizler. Alanlar mevcut 200/2000 karakter sınırlarını taşır.
- **Kırmızı/yeşil test:** Yedi yeni senaryonun altısı eski davranışta başarısızdı; beş unhandled rejection görüldü. Düzeltmeyle hedef App paketi `33 passed`, tüm frontend `260 passed`, TypeScript/Vite production build başarılı. JS `496.23 kB`/gzip `133.37 kB`, CSS `208.66 kB`/gzip `31.52 kB`. Impeccable taraması temiz. Backend değişmedi; önceki `599 passed, 15 skipped` host ve `132 passed` servis kanıtı geçerli.
- **Tarayıcı QA:** Üretim bundle’ı kullanıcı verilerinden ayrı sentetik API fixture’ıyla çalıştırıldı; gerçek HTTP `503` sonrası aynı formdan `201` retry görüldü. 1280 px masaüstü ve 425 px mobilde yatay taşma yok, ad/amaç korundu, hata odağı ve form ilişkisi doğru. Konsol temiz. Koyu tema hata kontrastı `6.92:1`, açık tema token hesabı `5.81:1`; mobil form düğmeleri 40 px yüksek. Tek masaüstü/mobil inceleme ve retry doğrulaması yapıldı.
- **Runtime/temizlik:** Yalnız yerel web image’ı yeniden derlendi. Gerçek uygulama mevcut `Boş Proje Örneği` bağlamıyla konsol hatasız açıldı. Geçici fixture sunucusu ve tabı kapatıldı, viewport override sıfırlandı; mevcut şirket/proje verisi kullanılmadı. `test-artifacts/project-creation/` test/build logları, ekran görüntüleri ve makinece okunabilir kanıtları içerir.


### 2026-10-28 — Proje listesi yükleme/hata durumu: uygulama özeti

- **Kapsam/gerekçe:** Şirketin projeleri yüklenemezse mevcut effect listeyi sessizce boşaltıyor; Ana sayfa ve proje seçici bunu proje yok gibi gösteriyor. Başlangıç yüklemesi, başarısız yükleme ve doğrulanmış boş liste ayrı sunulacak; aynı iki yüzeyden yeniden yükleme sağlanacak. Şirket değişiminde eski isteğin iptal/yanıt koruması korunacak.
- **Tasarım:** DESIGN §14 semantik durum/klavye erişimi ve §18 loading/error/empty ayrımı; Impeccable harden. Mevcut yerleşim, tipografi ve semantic tokenlar korunur; yeni ekran eklenmez.
- **Doğrulama:** HTTP/ağ/JSON hatası → bekleyen retry → gerçek liste, boş liste, menüden retry, eski şirket yanıtı ve iptal sınırları; tam frontend test/build ve sınırlı masaüstü/mobil tarayıcı kontrolü.

- **Tamamlandı:** Şirket projeleri artık loading/error/loaded olarak ayrılır. Ana sayfa ve proje seçici ortak `ProjectListNotice` ile hata/yeniden yükleme sunar; gerçek boş liste yalnız loaded durumunda belirtilir. Retry sırasında odak ana başlıkta veya menü kökünde kalır; menüde Home/ok tuşları yeni sonuçlara ulaşır. Tek canlı duyuru ve eski şirket istekleri için iptal/yanıt koruması vardır.
- **Regresyon:** Yedi yeni senaryonun beşi mevcut sessiz boş liste davranışında kırmızıydı. HTTP/ağ/JSON hatası → retry loading → veri, ilk yükleme → doğrulanmış boş liste, menü retry/Home ve iptal edilmiş şirketin geç başarı/hata yanıtı kapsandı. Hedef App paketi `40 passed`, tam frontend `267 passed`; TypeScript/Vite build başarılı; Impeccable taraması `[]`. Backend değişmedi; önceki `599 passed, 15 skipped` ve `132 passed` servis kanıtı geçerli.
- **Görsel QA:** Üretim bundle’ı ayrı sentetik salt-okunur API fixture’ıyla ilk GET `503`/retry GET `200` üzerinden çalıştırıldı. 1280 px masaüstü ve 425 px mobilde yatay taşma yok; proje yok iddiası görünmedi; menü retry sonucu ve Home odağı doğru. İlk kontroldeki ana retry düğmesi `3.18:1` kontrastı semantic token düzeltmesiyle `9.20:1` oldu; açık tema token hesabı `5.98:1`. Bir inceleme ve bir toplu düzeltme/doğrulama turu tamamlandı.
- **Runtime ve kanıt:** Yerel web image’ı güncellendi. Gerçek uygulama mevcut demo şirketinin projelerini yükledi. Geçici fixture/tab kapatıldı ve viewport override sıfırlandı; kullanıcı verileri bu testte kullanılmadı. `test-artifacts/project-list/` test/build logları, hata/başarı ekranları ve makinece okunabilir sonuçları içerir. JS `497.17 kB`/gzip `133.64 kB`; CSS `209.37 kB`/gzip `31.61 kB`.


### 2026-10-28 — Şirket oluşturma hata durumu: uygulama özeti

- **Kapsam/gerekçe:** Şirket oluşturma hatası ortak `companiesError` alanına yazıldığı için mobil/masaüstü şirket formunda görünmüyor; Ana sayfa dışındaki bir görünümde mesaj erişilemiyor. Form içi erişilebilir hata, değer korunumu, retry ve çift gönderim koruması eklenecek. Panel kapalıyken geç gelen yanıt açık proje bağlamını değiştirmeyecek.
- **Tasarım:** DESIGN §14 semantik form/hata ilişkileri ve klavye odağı, §18 loading/error durumları. Impeccable harden. Mevcut şirket paneli/yerleşim ve semantic tokenlar korunur; yeni ekran eklenmez.
- **Doğrulama:** Mobil/masaüstü HTTP/ağ/JSON hatası ve retry; pending kontrol kilidi/çift istek, panel kapatıldıktan sonra geç başarı/hata ve tekrar açma. Tam frontend test/build, hedef stil taraması ve sınırlı tarayıcı QA.

- **Tamamlandı:** Şirket oluşturma hatası ayrı state ile her görünümde şirket paneline taşındı. Desktop/mobile benzersiz hata kimliği, form `aria-describedby`, hata odağı ve `aria-busy` eklendi; ad korunur, retry/yeniden açılış eski hatayı temizler. 200 karakter sınırı ve boş ad/gönderim kilidi var; paneller arasında senkron ref çift gönderimi engeller.
- **Bağlam:** Gönderim sırasında şirket seçme/silme ve form kontrolleri kilitlidir; panel Escape/dış tık ile kapatılabilir. Kapalı panelin geç yanıtı açık ekran/proje bağlamını değiştirmez. Başarılı oluşturma şirket listesine eklenir; panel aktifse yeni şirketin proje listesine geçilir ve eski proje formu kapanır.
- **Regresyon:** Sekiz yeni senaryonun tamamı başlangıçta kırmızıydı; HTTP/ağ/JSON hataları Raporlar görünümünden test edildi. Mobil odak, retry başarısı, ortak çift gönderim kilidi, panel kapatıldıktan sonra geç başarı/hata ve yeniden açma kapsandı. Hedef App paketi `48 passed`, tüm frontend `275 passed`; TypeScript/Vite build ve Impeccable taraması başarılı. Backend değişmedi; önceki host `599 passed, 15 skipped` ve servis `132 passed` kanıtı geçerli.
- **Tarayıcı QA:** Üretim bundle’ı kullanıcı verilerinden ayrı sentetik API fixture’ında çalıştırıldı. Raporlar görünümünde desktop/mobile hata `503`, retry `201`; ad korunumu, aktif panelde hata odağı, yeni şirketin proje listesine geçiş ve temiz konsol doğrulandı. 1280/425 px yatay taşmasız, mobil gönderim düğmesi 40 px; koyu hata kontrastı `7.89:1`, açık token hesabı `6.47:1`. Tek masaüstü/mobil inceleme ve başarı doğrulaması yapıldı.
- **Runtime/kanıt:** Yerel web image’ı güncellendi. Geçici fixture/tab kapatıldı ve viewport sıfırlandı; kullanıcı verileri kullanılmadı. `test-artifacts/company-creation/` test/build logları, ekranlar ve JSON kanıtlarını içerir. JS `498.09 kB`/gzip `133.82 kB`; CSS `209.65 kB`/gzip `31.65 kB`.


### 2026-10-28 — Proje arşivleme hata/özet koruması: uygulama özeti

- **Kapsam/gerekçe:** Arşivleme/geri alma promise hatası yakalanmıyor. İşlem kilidi yok ve PATCH yanıtı yalnız temel proje alanlarını taşıdığı için frontend özet sayıları sıfırlanıyor. Hata satırda görünür olacak, proje başına çift istek/çakışan satır işlemleri kilitlenecek; geç yanıtlar yeni şirket veya seçili proje bağlamını bozmayacak. PATCH, listeyle aynı proje özetini döndürecek.
- **Tasarım:** DESIGN §14 erişilebilir durum/hata ilişkisi ve §18 loading/error/success; Impeccable harden. Mevcut proje satırı ve semantic tokenlar korunur. Arşivleme kalıcı silme değildir; yeni onay akışı eklenmez.
- **Doğrulama:** Arşivle/geri al için HTTP/ağ/JSON hata ve retry, proje bazlı pending kilidi, şirket değişiminde geç yanıt, API özet sayıları/etkinlik/inceleme durumunun korunması; backend+frontend test/build, servisli test ve sınırlı browser QA.

- **Tamamlandı:** PATCH artık listeyle aynı proje özetini döndürür; arşivleme/geri alma sırasında veri seti, içgörü, rapor sayıları ve son etkinlik korunur. Frontend satırda erişilebilir Türkçe hata/retry sunar; proje başına senkron kilit çakışan işlemleri önler. Şirket değişiminden sonra gelen yanıt yeni bağlamı değiştirmez; seçili proje kontrolü güncel ref üzerinden yapılır.
- **Regresyon:** İki bellek testi başlangıçta yedi eksik özet alanı nedeniyle kırmızıydı; gerçek PostgreSQL arşivle/geri al testi de eklendi. Dokuz frontend testi HTTP/ağ/JSON hata → retry, satır bazlı pending/çift istek ve şirket değişimindeki geç yanıtları kapsar. Başlangıçta yedi test başarısız ve yedi unhandled rejection vardı; düzeltmeyle hedef frontend `57 passed`, tam frontend `284 passed`. Tam backend+infra `601 passed, 16 skipped` (backend `576`, infra `25`); izole gerçek servis paketi `135 passed`.
- **Görsel/işlevsel QA:** Sentetik loopback fixture üzerinde `503` sonrası retry, arşivleme ve geri alma başarılı. 1280/425 px taşmasız; özet `2 veri seti · 3 içgörü · 4 rapor` ve etkinlik bilgisi korundu, geri alma sonunda alert yok. İlk incelemedeki küçük eylem hedefleri ve silme metni kontrastı tek düzeltmeyle giderildi: her iki kontrol en az 44×44 px; koyu hata/silme kontrastı `7.89:1`, arşivleme `9.20:1`; açık tema token hesapları `6.47:1`/`5.98:1`. Tek inceleme ve tek düzeltme/doğrulama turu yapıldı. Impeccable taraması `[]`.
- **Runtime/temizlik:** API, worker ve web güncellendi; veri servisleri/API/worker healthy, web çalışıyor ve mevcut proje tarayıcıda konsol hatası olmadan açılıyor. 29 PostgreSQL tablosu, Redis içeriği ve MinIO envanteri önce/sonra eşleşti. İzole servis testi container/ağı ve UI fixture sunucusu/tabı kapatıldı; viewport sıfırlandı. Kullanıcının kayıtları silinmedi. Kanıt: `test-artifacts/project-status/`.
- **Paket:** TypeScript/Vite build başarılı; JS `499.12 kB`/gzip `134.07 kB`, CSS `210.42 kB`/gzip `31.77 kB`.
- **Kapanış:** Mobil geri alma, veri/servis kontrolü ve geçici ortam temizliği olmak üzere kalan üç adım tamamlandı. Yerel kullanım kapsamı kapandı; ek geliştirme başlatılmadı.


### 2026-10-28 — Günlük yerel kullanım rehberi

- **Durum/kapsam:** Kullanıcının devam isteği üzerine yerel operasyon belgeleri tamamlandı. Yeni ürün geliştirmesi veya dış staging başlatılmadı.
- **Yapılan:** `infra/runbooks/LOCAL_USAGE.md` mevcut kurulumda başlatma/durdurma, güncelleme, ilk analiz, arşivden geri alma, saklanan volume'lar ve belirtiye göre sorun giderme adımlarını toplar. Gerçek proje yedeğiyle sentetik restore provasının farkı açıklandı. İlk kurulumda `.env` kopyalama yalnız dosya henüz yoksa yapılır; README'nin yerel `.env` için yanlış “gerçek secret içermez” ifadesi düzeltildi.
- **Güncellik:** Tarihsel `docs/HANDOFF.md` başına güncel rehber/ilerleme/denetim bağlantıları eklendi. AUDIT güncel koşullu atlama sayısı `16` ile uyumlu hale getirildi; tarihsel sonuçlar değiştirilmedi.
- **Doğrulama:** Yeni rehber ve README/HANDOFF içindeki 11 bağlantı kontrol edildi; yerel hedeflerin tamamı mevcut, kod blokları dengeli. Compose ayarları, UI dosya türleri ve backend 15 XLSX sayfa sınırıyla karşılaştırıldı. Salt okunur canlı kontrolde API/worker/veri servisleri healthy, web running ve migration exited; API `/ready` HTTP `200`, Nginx IPv4 root HTTP `200`. Container içinde `localhost` ile yapılan ilk web probu IPv6 dinleyicisi olmadığı için bağlantı reddi verdi; yapılandırılmış IPv4 adresiyle kontrol geçti. Uygulama durdurulmadı, veri/ayar dosyaları değiştirilmedi.
- **Test kapsamı:** Yalnız Markdown belgeleri değişti; uygulama testleri yeniden çalıştırılmadı. Son kod doğrulaması frontend `284`, backend+infra `601 passed, 16 skipped`, izole servis `135 passed` olarak geçerli.


### 2026-10-28 — Gerçek yerel proje yedeği: uygulama kapsamı

- **Gerekçe/kapsam:** Yerel kullanım rehberinde mevcut restore provasının gerçek kullanıcı projelerini yedeklemediği açıklandı. Kullanıcının devam isteğiyle tek yeni görev, tüm yerel depoları koruyan çalıştırılabilir backup komutudur. Bulut veya kalıcı veriye restore yapılmaz.
- **Tasarım:** Compose yapılandırması ve çalışan container mount'ları doğrulanır; yalnız yerel PostgreSQL/Redis/MinIO kabul edilir. Uygulama yazmaları ve üç depo kısa bakım aralığında durdurulur; üç named volume salt okunur mount ile arşivlenir. Başarısızlık/interrupt dahil servisler yeniden açılır. Yedek özel izinli klasörde, SHA-256 envanteri ve geri kurulum için çözümlenmiş Compose ayarıyla tutulur; config hassas değer içerebilir ve stdout'a yazılmaz. Eksik yedek tamamlandı sayılmaz.
- **Doğrulama planı:** Önce güvenlik/lifecycle/hata testleri kırmızı; ardından uygulama ve ilgili infra paketi. Sentetik ayrı Compose ortamında üç volume yeni izole volume'lara yüklenir, tüm tablo/Redis/nesne hash'leri karşılaştırılır. Kullanıcının mevcut uygulaması durdurulmaz ve verileri kopyalanmaz. Eşzamanlı yedek için tek süreç kilidi ve mevcut dosyanın üzerine yazmama korunur.

- **Tamamlandı:** `infra/scripts/local_backup.py` ön kontrolde çalışan altı servisin durumunu, mevcut Compose/container ayarlarını, yerel store bağlantılarını ve gerçek mount eşleşmelerini doğrular. Servisleri durdurup depoların temiz kapandığını kontrol eder; aynı bakım aralığında üç volume’u read-only, ağsız ve mevcut image ile gzip/tar olarak alır. Stop/arşivleme/interrupt hatası dahil store ve uygulama servislerini yeniden açmayı dener. Kesilmiş arşiv komutunun yalnız ürettiği yardımcı container’ı temizlenir.
- **Yedek sözleşmesi:** Özel `700` klasör, `600` dosyalar, exclusive/no-follow yazma, tek süreç kilidi, UUID’li hedef ve SHA-256 manifesti; dosyalar fsync edilir. Çözümlenmiş Compose ayarı hassas olabilir ve stdout’a yazılmaz. Eksik veya toparlanmamış yedek `INCOMPLETE` kalır; manifest yalnız veri alma ve servis toparlanması sonrasında yazılır. Bu şifrelenmemiş fiziksel volume yedeğidir; image/source arşivlemez ve mevcut volume üstüne otomatik restore sunmaz.
- **Test kanıtı:** Uygulama öncesi 22 test dosya henüz bulunmadığı için kırmızıydı. Son durumda 28 yeni negatif/lifecycle testi; tam infra `53 passed`. Uzak store, bind/external/yanlış volume, eski env, eksik/sağlıksız/tekrarlı container, hatalı stop, arşiv hatası, interrupt/timeout yardımcı temizliği, restart hatası, kilit, izinler ve kontrollü hata çıktıları kapsanır. Backend/frontend uygulama kodu değişmedi; bu paketler yeniden çalıştırılmadı.
- **Gerçek yedek/restore provası:** `infra/scripts/local_backup_check.py` iki üretilmiş sentetik Compose ortamında mevcut HTTP/import/review/analiz/beş çıktı akışını kurar. İlk prova yeniden başlatılan worker henüz healthy olmadığı için preflight’ta güvenli biçimde durdu ve ortam temizlendi; test sağlık bekleme adımıyla düzeltildi. Son sürümde üç arşiv yeni volume’lara açıldı; 29 tablonun satır hash’leri, 32 MinIO nesnesinin içerik hash’leri ve iki Redis key/value kaydı birebir eşleşti. Kaynak ortam da yedek sonrası aynı kaldı.
- **Mevcut uygulama/temizlik:** Kullanıcının uygulamasında yalnız preflight ve salt okunur özet kontrolü yapıldı; ön kontrol geçerli, servisler sağlıklı, 29 tablo/Redis/MinIO önce/sonra aynı. Kullanıcı depoları durdurulmadı veya kopyalanmadı. Üç prova çalıştırmasının altı geçici projesine ait container/volume/ağ kalmadığı ayrıca Docker üzerinden kontrol edildi; sentetik yedekler temizlendi. Kanıt: `test-artifacts/local-backup/{restore-check,application-preflight,application-before,application-after,cleanup,result}.json` ve test logları.
- **Belgeler:** `infra/runbooks/LOCAL_BACKUP.md` kullanım, bakım duruşu, gizlilik, fiziksel format/aynı image gereksinimi, hata sonrası açma ve ayrı ortamda restore adımlarını açıklar. README ve günlük rehber bağlandı. `.gitignore` gerçek `.env`/backups/kilit dosyasını, `.dockerignore` backups/kilidi hariç tutar. Bağlantılar ve kod blokları doğrulandı.


### 2026-10-28 — Mevcut yerel projelerin gerçek yedeği

- **Durum/kapsam:** Kullanıcının devam isteğiyle hazırlanan komut mevcut `truven` ortamında çalıştırıldı. Ön kontrol sonrası kısa bakım aralığında web/API/worker ve depolar durduruldu, üç fiziksel volume yedeklendi ve tüm servisler yeniden açıldı. Yeni ürün kodu veya dış ortam oluşturulmadı.
- **Ön kontrol:** Aktif `QUEUED`/`RUNNING` iş bulunmadı; karar bekleyen işler korundu. 29 tablo, Redis ve MinIO nesne içerik hash'leri yedek öncesinde kaydedildi.
- **Yedek:** `backups/truven-20261028T152201Z-dd9f1fe9/`; PostgreSQL/Redis/MinIO gzip-tar arşivleri, özel çözümlenmiş Compose ayarı ve tamamlanmış manifest içerir. Dört manifest dosyasının toplamı `60.068.005` byte (yaklaşık 60 MB). Bu gerçek yedek saklandı; sentetik test temizliği kapsamına alınmadı.
- **Bütünlük:** Dört dosyanın SHA-256 ve boyutu manifestle eşleşti. Üç arşiv tam gzip CRC okumasından ve tar üye taramasından geçti. Yedek klasörü `700`, beş dosya `600`; `INCOMPLETE` yok. Ayar/anahtar içerikleri stdout veya doğrulama raporuna yazılmadı. Yedek şifrelenmemiş fiziksel formatta, yerel ve kaynak/build dışında tutulur.
- **Veri/sağlık:** Yeniden açılış sonrası 29 tablonun satır içerikleri, 4.906 MinIO nesnesinin byte hash'leri ve Redis içeriği önce/sonra birebir aynı. Altı servis running; API/worker/PostgreSQL/Redis/MinIO healthy. API readiness ve Nginx root gerçek HTTP `200` döndü. Gerçek kullanıcı depolarına restore yapılmadı; önceki izole restore provası geçerli.
- **Kanıt:** `test-artifacts/local-backup-live/{result,archive-verification,stores-before,stores-after,runtime}.json` ve `backup.log`. Uygulama kodu değişmedi; test paketleri yeniden çalıştırılmadı. Bu operasyon tamamlandı.
