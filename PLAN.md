# Truven MVP Uygulama Planı

> **Uygulayıcı ajanlar için:** Bu plan görev görev uygulanır. Her görevde önce ilgili test yazılır, testin eksik davranış nedeniyle başarısız olduğu görülür, en küçük doğru uygulama yapılır ve tüm ilgili testler tekrar çalıştırılır.

**Amaç:** Dağınık iş verisini güvenli biçimde içe alan, temizleyen, kullanıcı onayıyla sürümleyen, veri setleri arasında güvenilir bağlantıları test eden ve yalnızca doğrulanmış kanıt üzerinden içgörü sunan Truven MVP’sini geliştirmek.

**Mimari:** React/TypeScript istemcisi, FastAPI API’si ile konuşur. Kalıcı PostgreSQL metadata/state kaydı ve S3-uyumlu object storage dosya/çıktı deposu olarak kullanılır; durable queue worker uzun işleri checkpoint’lerle yürütür. DuckDB/Polars tabanlı deterministik araçlar analiz üretir; LLM yalnızca maskelenmiş Evidence Package’ı yorumlar.

**Teknoloji yönü:** Python 3.11+, FastAPI, PostgreSQL, Redis tabanlı queue, S3-compatible storage, DuckDB, Polars Lazy, OpenPyXL, React, TypeScript, Vite, Playwright/Vitest.

## Global Kısıtlar

- PRD ana kaynaktır: [Agentic_Data_Intelligence_Platform_PRD_v1.1 (1) (1).md](Agentic_Data_Intelligence_Platform_PRD_v1.1%20(1)%20(1).md).
- Görsel ve UX kabul kaynağı [DESIGN.md](DESIGN.md)’dir; frontend geliştirmesi başlamadan ilgili ekranın tasarım özeti alınır ve onaylanır.
- Varsayılan dosya sınırları: 50 MB, 1.000.000 satır, `.xlsx` başına en fazla 15 sheet.
- Ham veri değiştirilemez; tüm temiz çıktılar yeni `dataset_version` olarak kaydedilir.
- Belirsiz PII, parse, tool argümanı ve sandbox ihlallerinde fail-closed davranılır.
- LLM ham veri, ham PII, serbest SQL veya Python almaz/çalıştırmaz; sayısal iddia yalnızca deterministic tool sonucundan gelir.
- Confidence formülü sabittir: `0.15*DQ + 0.15*Sample + 0.15*Join + 0.15*Effect + 0.15*Consistency + 0.10*Completeness + 0.05*Outlier + 0.10*Coverage`.
- UI semantic token kullanır; bileşenlerde doğrudan hex değer bulunmaz. WCAG 2.2 AA ve `prefers-reduced-motion` zorunludur.

---

## 1. Projenin Amacı

Truven, SQL/Python bilmeyen karar vericilerin dosyalarını anlayıp temiz, izlenebilir veri setlerine dönüştürmesini; güvenilir cross-dataset ilişkileri test etmesini ve kanıt, güven, sınırlılık, öneriyle birlikte içgörü üretmesini sağlar.

## 2. Hedef Kullanıcılar

- Satış, pazarlama, operasyon, İK, müşteri deneyimi, stok/satın alma yöneticileri.
- Ekip liderleri ve veriye dayalı karar veren, ancak veri ekibine bağımlılığı azaltmak isteyen kullanıcılar.
- Çoklu veri setinden kanıtlı yönetim özeti isteyen yöneticiler.

## 3. Kapsam

### Kapsama Dahil

- Cihazdan `.xlsx`, UTF-8/UTF-8-BOM CSV, PDF ve görsel alımı; kullanıcı tetiklemeli Google Drive import/export.
- Şema/kalite profili, sürümlü temizlik, merkezi Review Queue, workspace memory.
- Deterministik bağlantı keşfi, analiz, verifier, Evidence Package, kanıtlı insight, Show Your Work.
- Temel workspace yetkilendirmesi, PII koruması, audit/lineage, durable background workflow ve güvenli tool registry.

### Kapsam Dışı

- Sürekli Drive izleme, Google Sheets/DB/API/MCP kaynakları, dashboard builder, forecasting/what-if, ileri RBAC, semantic layer/knowledge graph, Slack/Teams ve otomatik eşik uyarıları.
- Deneysel kanıt olmadan nedensellik iddiası.

## 4. Temel Kullanıcı Akışları

1. İlk kullanımda kullanıcı yalnızca şirket adıyla ilk şirketini oluşturur; daha sonra aynı ana ekrandan başka şirket ekleyebilir veya mevcut şirketini seçebilir.
2. Kullanıcı seçilen şirket altında bir proje açar; proje, dosyalar ve analiz çıktıları için kalıcı bağlamdır.
3. Kullanıcı seçili proje için analiz amacıyla dosya seçer veya Google Drive’dan dosya alır. Import isteği `project_id` taşır ve başka workspace projesi fail-closed reddedilir.
4. Import güvenlik/doğrulama katmanından geçer; metadata kaydedilir ve güvenli parse yapılır.
5. Data Agent profil/kalite önerileri üretir; yüksek güvenli dönüşümler uygulanır, belirsizler Review Queue’ya gider.
6. Onay sonrası clean dataset version oluşturulur; workflow checkpoint’ten sürer. Connections, Analysis, Verifier ve Insight katmanları seçili projenin verisi üzerinde ilerler.
7. Kullanıcı önceki şirket ve projelerine ana ekrandan tekrar döner; kanıt/hesap detayına iner ve clean dataset veya raporu dışa aktarır.

## 5. Fonksiyonel Gereksinim Özeti

- Güvenli import/parse ve kaydedilmiş `import_id`, hash, boyut, satır, encoding, delimiter, sheet, parse sonucu (FR-1–FR-5e).
- Anlama, standardizasyon, quality issue, review, immutable raw data, data-loss hard-stop, Data Hub (FR-6–FR-16).
- Workspace memory, atomik job state, durable review/resume, retry/idempotency (FR-17–FR-19d).
- Deterministik join, hypothesis/test, verifier, evidence, trace, confidence (FR-20–FR-38).
- Design.md ile uyumlu navigasyon, Review Queue ve Ask AI (FR-39–FR-41c).
- PII fail-closed, workspace erişimi, audit, typed tool calling, sandbox quota (FR-42–FR-45b).

## 6. Fonksiyonel Olmayan Gereksinimler

- 10.000 satıra kadar ilk verified insight p50 ≤4 dakika ve p90 ≤10 dakika.
- UI bağlantısı kesilse de workflow devam eder; timeout/retry/cancel idempotenttir.
- Büyük veri DuckDB/Polars Lazy ile işlenir; tüm veri varsayılan olarak RAM’e alınmaz.
- Her insight dataset version, run, step, tool, filtre, join, örneklem ve timestamp ile izlenebilir.

## 7. Mevcut Durum ve Teknik Altyapı

Çalışma alanı başlangıçta kodsuzdu. Şu anda başlangıç FastAPI/React iskeleti, in-memory demo akışı ve temel testler vardır; bunlar kalıcı altyapı yerine Aşama 1–5’in prototip başlangıcı sayılır. Planın ilerleyen aşamalarında in-memory kayıtlar PostgreSQL/object storage/queue ile değiştirilir; `PROGRESS.md` her değişiklikte güncellenir.

## 8. Önerilen Sistem Mimarisi

```text
React UI → FastAPI → PostgreSQL (metadata, state, lineage)
                    ↘ S3 storage (raw, versions, exports, checkpoints)
                    ↘ Queue/worker → deterministic tool registry → sandbox worker
                                              ↘ DuckDB/Polars/statistics
                    ↘ PII gateway → LLM adapter (Evidence Package only)
```

## 9. Veri Modeli

| Alan | Ana varlıklar | Zorunlu ilişki |
|---|---|---|
| Kimlik/erişim | `users`, `workspaces`, `workspace_members` | Her erişilen kaynak workspace’e bağlıdır. |
| İş bağlamı | `companies`, `projects` | Şirket workspace’e; proje hem workspace’e hem şirkete bağlıdır. Kullanıcı çoklu şirkete ve şirket başına çoklu projeye sahip olabilir. |
| Veri | `imports`, `source_files`, `datasets`, `dataset_sheets`, `dataset_versions` | Dataset opsiyonel `project_id` ile seçili projeye bağlanır; version `parent_version_id` ile zincirlenir. |
| Kalite/review | `data_profiles`, `quality_issues`, `transformations`, `review_items`, `review_decisions` | Review kararı version/lineage’a yazılır. |
| Workflow | `analysis_jobs`, `workflow_checkpoints`, `job_events` | Atomik state transition ve idempotency key. |
| Analiz | `connection_candidates`, `analysis_runs`, `analysis_steps`, `tool_runs`, `evidence_packages`, `insights` | Insight `evidence_ref[]` olmadan yayınlanmaz. |
| Yönetişim | `audit_events`, `lineage_edges`, `pii_findings`, `exports`, `product_events` | Kim/ne/neyi/ne zaman kaydı zorunludur. |

## 10. Geliştirme Aşamaları

### Aşama 1 — Çalışma Ortamı, Sözleşmeler ve Tasarım Sistemi

#### T01.1 Monorepo ve yerel servis geliştirme ortamı
**Amaç:** Backend, frontend ve infrastructure’ın tek komutla çalışabildiği temel kurulum.

**Dosyalar:** Oluştur `docker-compose.yml`, `backend/pyproject.toml`, `frontend/package.json`, `.env.example`, `README.md`.

**İşlemler:** PostgreSQL, Redis, MinIO, API, worker ve UI servislerini local compose ile tanımla; health/readiness endpoint’lerini ekle.

**Beklenen çıktı:** Yeni geliştirici `docker compose up` ile bağımlılıkları çalıştırabilir.

**Kabul/doğrulama:** Servis healthcheck’leri yeşildir; eksik kritik env değişkeni API’yi başlamadan durdurur.

**Bağımlılık/Priorite/PRD:** Yok / P0 / §8, FR-5a, §16.4.

#### T01.2 Backend hata, config ve API sözleşmesi
**Amaç:** PRD hata kodlarını ve güvenli API hatalarını merkezileştirmek.

**Dosyalar:** Oluştur `backend/app/config.py`, `backend/app/errors.py`, `backend/app/api/schemas.py`; test `backend/tests/test_config_errors.py`.

**İşlemler:** `ErrorCode` enumunu PRD §16.4 ile eşle; `{error:{code,message,action}}` response modeli, request correlation ID ve typed settings ekle.

**Kabul/doğrulama:** Hata mesajı PII/stack trace içermez; `FILE_TOO_LARGE`, `CSV_PARSE_ERROR`, `PII_DETECTION_UNCERTAIN` testleri doğru status/gövde döndürür.

**Bağımlılık/Priorite/PRD:** T01.1 / P0 / FR-5a, §16.4–16.5.

#### T01.3 Semantic token ve ortak UI bileşenleri
**Amaç:** DESIGN.md §6, §8–§10 ve §17’ye uygun merkezi tasarım sistemi.

**Dosyalar:** Oluştur `frontend/src/styles/tokens.css`, `frontend/src/components/ui/{Button,Status,EmptyState,DataTable,Tabs}.tsx`; test `frontend/src/components/ui/*.test.tsx`.

**İşlemler:** Color/type/space/radius/shadow/motion CSS değişkenlerini tanımla; button status/table/tab states, 2px focus ring ve reduced-motion davranışı ekle.

**Kabul/doğrulama:** Bileşenlerde hex kullanılmaz; klavyeyle focus görünür; status ikon+metin içerir; 200% zoom smoke testi geçer.

**Bağımlılık/Priorite/PRD:** T01.1 / P0 / DESIGN §6, §8–§10, §14–§17; FR-39.

**Aşama çıkışı:** Çalışan servis iskeleti, merkezi hata/config ve token tabanlı UI.

### Aşama 2 — Kalıcı Veri, Kimlik ve Workspace İzolasyonu

#### T02.1 PostgreSQL migration ve workspace veri modeli
**Amaç:** User/workspace/membership/audit kayıtlarıyla tenant izolasyonu kurmak.

**Dosyalar:** Oluştur migration’lar, `backend/app/models/{identity,audit}.py`, repository’ler; test `backend/tests/test_workspace_isolation.py`.

**İşlemler:** `users`, `workspaces`, `workspace_members`, `audit_events` tablolarını oluştur; foreign key ve workspace scope sorgularını zorunlu kıl.

**Kabul/doğrulama:** Başka workspace kaynağı 404/403 döner; audit event actor/workspace/action/timestamp içerir.

**Bağımlılık/Priorite/PRD:** T01.1 / P0 / FR-43–44.

#### T02.2 Dataset/version, workflow ve lineage modeli
**Amaç:** Immutable raw data, version zinciri ve persistent workflow state.

**Dosyalar:** Oluştur `backend/app/models/{datasets,workflow,analysis}.py`, migration’lar; test `backend/tests/test_lineage.py`.

**İşlemler:** Dataset, version, import, review, job, checkpoint, tool run, evidence ve insight tablolarını; izinli state geçişlerini transaction içinde tanımla.

**Kabul/doğrulama:** Retry aynı idempotency key ile ikinci version oluşturmaz; insight evidence olmadan insert edilemez; `WAITING_FOR_REVIEW → RUNNING` checkpoint ile sürer.

**Bağımlılık/Priorite/PRD:** T02.1 / P0 / FR-13, FR-19a–d, FR-35a–b, §16.1–16.3.

#### T02.3 Kimlik doğrulama ve workspace authorization
**Amaç:** API erişimlerinde doğrulanmış kullanıcı ve workspace guard uygulamak.

**Dosyalar:** Oluştur `backend/app/security/{auth,authorization}.py`; test `backend/tests/test_authorization.py`.

**İşlemler:** Seçilen auth provider için JWT/session doğrulama adapter’i; current user ve workspace membership dependency’leri ekle.

**Kabul/doğrulama:** Geçersiz oturum 401; erişimi olmayan workspace/dataset/insight/export 403; authorization kararları audit’e yazılır.

**Bağımlılık/Priorite/PRD:** T02.1–T02.2 / P0 / FR-38, FR-43–44.

**Aşama çıkışı:** Kalıcı, yetkili ve izlenebilir workspace/data/workflow modeli.

### Aşama 3 — Güvenli Import, Parse ve PII Koruma

#### T03.1 Upload gateway ve object storage
**Amaç:** Ham dosyayı çalıştırmadan güvenli biçimde saklamak ve metadata üretmek.

**Dosyalar:** Oluştur `backend/app/services/{storage,imports}.py`, `backend/app/api/imports.py`; test `backend/tests/test_import_limits.py`.

**İşlemler:** Streaming upload, SHA-256 hash, 50MB/1M satır limiti, safe content type/extension denetimi, import metadata kaydı uygula.

**Kabul/doğrulama:** Limit, `.xlsm`, şifre korumalı Excel ve bozuk içerik PRD hata kodu ile reddedilir; makro çalışmaz.

**Bağımlılık/Priorite/PRD:** T02.2–T02.3 / P0 / FR-1, FR-5a–e, §13.1.

#### T03.2 CSV/XLSX parser ve partial import sözleşmesi
**Amaç:** Güvenilir CSV parser seçimi ve Excel sheet adaylarının keşfi.

**Dosyalar:** Oluştur `backend/app/parsers/{csv_parser,xlsx_parser}.py`; test `backend/tests/test_parsers.py`.

**İşlemler:** UTF-8/UTF-8-BOM, delimiter/quote/header güven skoru; desteklenen encoding; xlsx 15 sheet kontrolü, boş/uygunsuz sheet raporu uygula.

**Kabul/doğrulama:** Belirsiz encoding Data Understanding’a geçmez; Shift-JIS fixture doğru okunur; partial import yalnızca açık kullanıcı kararıyla yeni version üretir.

**Bağımlılık/Priorite/PRD:** T03.1 / P0 / FR-5b–e, §8.2a.

#### T03.3 PDF/görsel extraction ve PII gateway
**Amaç:** Yapılandırılabilir içerik çıkarmak, tüm harici çağrıların önünde PII fail-closed kapısı kurmak.

**Dosyalar:** Oluştur `backend/app/services/{extraction,pii}.py`; test `backend/tests/test_pii_gateway.py`.

**İşlemler:** OCR/multimodal adapter interface’i, extraction confidence; email/telefon/kimlik tespiti, tokenization ve uncertainty policy tanımla.

**Kabul/doğrulama:** Raw PII dış sağlayıcı payload’ında bulunmaz; belirsiz PII `WAITING_FOR_REVIEW` veya `PII_DETECTION_UNCERTAIN` üretir.

**Bağımlılık/Priorite/PRD:** T03.1 / P0 / FR-9, FR-42–42a.

#### T03.4 New Analysis import UI
**Amaç:** Hedef, source seçimi ve tüm import durumlarını DESIGN.md’e uygun göstermek.

**Dosyalar:** Oluştur `frontend/src/features/import/*`; test `frontend/src/features/import/*.test.tsx`.

**İşlemler:** Goal input, device/Drive source, file queue, validation/reject/duplicate/loading/partial state’leri, safe error/action copy uygula.

**Kabul/doğrulama:** Tek primary action; destek format/limit görünür; warning/error sadece toast değildir; mobil/tablet/desktop state testleri geçer.

**Bağımlılık/Priorite/PRD:** T01.3, T03.1–T03.3 / P0 / FR-1–5e; DESIGN §4.2, §5.2, §11, §13–§18.

**Aşama çıkışı:** Güvenli dosya girişinden parse/PII kararına kadar izlenebilir import akışı.

### Aşama 4 — Data Understanding, Temizleme, Review ve Data Hub

#### T04.1 Profil, semantic mapping ve workspace memory
**Amaç:** Kolon türü/anlamı, olası key/time granularity ve tekrar kullanılabilir onaylı mapping çıkarmak.

**Dosyalar:** Oluştur `backend/app/services/{profiling,memory}.py`; test `backend/tests/test_profiling_memory.py`.

**İşlemler:** Deterministic type/profile, key/time granularity signal’ları; workspace kapsamlı memory save/reuse/audit ekle.

**Kabul/doğrulama:** “Müş. No → customer_id” onayı aynı workspace’te tekrar kullanılır; başka workspace’e görünmez; önerinin confidence/rationale’ı vardır.

**Bağımlılık/Priorite/PRD:** T02.3, T03.2 / P0 / FR-6–8, FR-17–19.

#### T04.2 Kalite, temizleme planı ve data-loss hard-stop
**Amaç:** Missing/duplicate/inconsistent/invalid kayıtları görünür nedenlerle yönetmek.

**Dosyalar:** Oluştur `backend/app/services/{quality,cleaning}.py`; test `backend/tests/test_cleaning.py`.

**İşlemler:** Quality issue reason code, transformation proposal, auto/review confidence, projected valid rows ve `max(100,%10)` hard-stop uygula.

**Kabul/doğrulama:** Silinen/ayrıştırılan her kayıt sayısı/nedeni kaydedilir; eşik ihlali immutable raw veriyi değiştirmez ve `INSUFFICIENT_DATA` üretir.

**Bağımlılık/Priorite/PRD:** T04.1 / P0 / FR-10–13c, §14.9.

#### T04.3 Review Queue karar ve resume API’si
**Amaç:** Merkezi review object ile Approve/Reject/Edit kararını version/checkpoint’e güvenli yazmak.

**Dosyalar:** Oluştur `backend/app/api/reviews.py`, `backend/app/services/reviews.py`; test `backend/tests/test_review_resume.py`.

**İşlemler:** Homojen olmayan bulk approval’ı engelle; structured edit; decision audit; job resume ve return context ekle.

**Kabul/doğrulama:** Review Queue ile Data Hub aynı review id/state’i gösterir; onay sonrası yeni version/checkpoint oluşur; retry duplicate decision yaratmaz.

**Bağımlılık/Priorite/PRD:** T02.2, T04.2 / P0 / FR-12, FR-19b, FR-41a–c.

#### T04.4 Data Hub ve Review Queue UI
**Amaç:** Original/Cleaned/Changes/Quality/Analysis tab’ları ve split-view review deneyimi.

**Dosyalar:** Oluştur `frontend/src/features/data-hub/*`, `frontend/src/features/reviews/*`; test `frontend/src/features/{data-hub,reviews}/*.test.tsx`.

**İşlemler:** Dataset/version selector, URL-backed tabs, paginated table, sticky header, read-only original state; proposal/impact/before-after split view, sticky decision bar uygula.

**Kabul/doğrulama:** Tablo kartlara dönüşmez; action sonucu başlangıç Data Hub context’ine döner; Empty/loading/error/offline/waiting/permission states vardır.

**Bağımlılık/Priorite/PRD:** T01.3, T04.2–T04.3 / P0 / FR-14–16, FR-40–41c; DESIGN §5.3–§5.4, §10–§18.

**Aşama çıkışı:** Kullanıcı güvenli import sonrası versionlı clean dataset ve açık review kararını tamamlar.

### Aşama 5 — Durable Workflow, Tool Registry ve Sandbox

#### T05.1 Queue worker, checkpoint, cancel/retry/idempotency
**Amaç:** Bağlantıdan bağımsız, yeniden başlatılabilir workflow çalıştırmak.

**Dosyalar:** Oluştur `backend/app/worker/{runner,orchestrator}.py`; test `backend/tests/test_workflow_durability.py`.

**İşlemler:** Job state machine, durable queue, per-tool/workflow timeout, retry policy, cancel checkpoint ve event log uygula.

**Kabul/doğrulama:** Browser disconnect işi iptal etmez; worker restart checkpoint’ten devam eder; job state atomik geçer; user cancel güvenli noktada durur.

**Bağımlılık/Priorite/PRD:** T02.2, T04.3 / P0 / FR-19a–d, §8.1.

#### T05.2 Typed tool registry ve sandbox executor
**Amaç:** LLM’nin yalnızca allowlist ve schema-validated deterministic tool çağırmasını sağlamak.

**Dosyalar:** Oluştur `backend/app/tools/{registry,schemas,sandbox}.py`; test `backend/tests/test_tool_security.py`.

**İşlemler:** `name/version/input_schema/output_schema/timeout/resource_limit/error_codes` registry’i; network-disabled process/container executor; max 2 correction policy ekle.

**Kabul/doğrulama:** Keyfi shell/Python/SQL inputu çalışmaz; schema dışı argüman `TOOL_VALIDATION_ERROR`; CPU/RAM/time aşımı güvenli hata üretir.

**Bağımlılık/Priorite/PRD:** T05.1 / P0 / FR-45–45b, §8.2.

#### T05.3 Global job indicator UI
**Amaç:** DESIGN §4.3/§11’e uygun background workflow görünürlüğü.

**Dosyalar:** Oluştur `frontend/src/features/jobs/*`; test `frontend/src/features/jobs/*.test.tsx`.

**İşlemler:** Topbar indicator, job drawer, gerçek stage/elapsed time, cancel confirmation, failed-step retry, aria-live bildirimi uygula.

**Kabul/doğrulama:** Sahte yüzde/ETA yoktur; kullanıcı gezinince “Analiz arka planda devam ediyor” görülür; status renk+ikon+metin içerir.

**Bağımlılık/Priorite/PRD:** T01.3, T05.1 / P0 / FR-19a–d; DESIGN §4.3, §11, §14–§15.

**Aşama çıkışı:** Güvenli araç çağrıları ve durable workflow, kullanıcıya anlaşılır state ile görünür.

### Aşama 6 — Connections, Deterministik Analiz, Verifier ve Insight

#### T06.1 Connection Discovery
**Amaç:** Aynı adlı kolon varsayımına düşmeden join güvenini test etmek.

**Dosyalar:** Oluştur `backend/app/services/connections.py`, `backend/app/api/connections.py`; test `backend/tests/test_connections.py`.

**İşlemler:** Semantik/type/value overlap/cardinality/time granularity/coverage ölçüleri ve review threshold uygula.

**Kabul/doğrulama:** Düşük coverage/uyumsuz cardinality auto-join olmaz; response nedensellik iddiası içermez; tüm measure’lar açıklanır.

**Bağımlılık/Priorite/PRD:** T04.1–T04.3, T05.2 / P0 / FR-20–23.

**İlerleme (2026-08-16):** Identifier alanları artık yalnız tam aynı adla değil, `customer_id` / `customer_no` gibi aynı semantik köke sahip adlarla da eşleştirilir. Sonuçta semantic uyum, inferred value type uyumu ve ortak zaman çözünürlüğü ölçüleri açıklanır; günlük–aylık zaman uyuşmazlığı yüksek coverage olsa bile `REVIEW_REQUIRED` döndürür. Connections ekranı bu ölçüleri kanıt kartında gösterir.

**İlerleme (2026-08-17):** Birden fazla aday varsa en yüksek coverage, sonra alan adlarıyla kararlı sıralama uygulanır. `REVIEW_REQUIRED` bağlantısı kalıcı candidate kaydından sonra seçili projede checkpoint'li bir `PENDING` review item üretir; böylece belirsiz birleştirme kullanıcı kararına görünür biçimde taşınır.

#### T06.2 Analysis plan ve deterministic tool’lar
**Amaç:** Discover → Hypothesis → Test akışını trend, correlation, lag, group comparison ve outlier ile çalıştırmak.

**Dosyalar:** Oluştur `backend/app/analysis/{planner,tools,statistics}.py`; test `backend/tests/test_analysis_determinism.py`.

**İşlemler:** Hipotez schema’sı, DuckDB/Polars Lazy query oluşturucuları, run/step/tool/input/filter/join/result audit log ekle.

**Kabul/doğrulama:** Aynı input aynı output verir; ham sayı LLM’den gelmez; tool logs satır kapsamı/filtre/join koşulunu taşır.

**İlerleme (2026-08-17):** Trend, outlier, correlation, lag correlation ve grup ortalaması allowlist’li deterministic tool’lar üzerinden çalışır; sonuçlar workspace/job-scope’lu storage referanslarıyla kalıcı tool-run kayıtlarına yazılır. Her plan adımı iddia (`claim`) ve ölçüm (`measure`) içeren deterministic hipotez şemasını taşır. Analiz isteği artık eşitlik tabanlı filtre kabul eder; filtrelenmiş satırlar hesaplamaya girer ve filtre/hipotez bağlamı her tool-run argümanında audit olarak saklanır. Onaylı ve proje-scope’lu connection candidate seçilirse dataset/key koşulları `join` audit bağlamına eklenir; doğrulama job oluşturulmadan önce yapılır. Fiziksel join ile DuckDB/Polars Lazy sorgu oluşturucusu henüz eklenmedi.

**İlerleme (2026-08-17, devam):** DuckDB tabanlı kısıtlı query builder eklendi. Parametreli eşitlik filtresi ve yalnız kaydedilmiş/onaylı key'lerle inner join yürütülür; query version, satır sayısı, filtre ve join bağlamı her tool-run'a yazılır. Keyfi SQL, key veya join türü kabul edilmez.

**Durum (2026-08-17):** Tamamlandı.

**Bağımlılık/Priorite/PRD:** T05.2, T06.1 / P0 / FR-24–26, FR-35a.

#### T06.3 Verifier, confidence ve Evidence Package
**Amaç:** Yetersiz/veri kalitesi zayıf sonucu insight olmadan durdurmak ve kanıtı bütçeli hazırlamak.

**Dosyalar:** Oluştur `backend/app/analysis/{verifier,evidence}.py`; test `backend/tests/test_verifier.py`.

**İşlemler:** PRD confidence formülü, class/hard-stop, summary/evidence slices/trace modelini uygula.

**Kabul/doğrulama:** Score backend’de tekrarlanabilir; insufficient data score/class üretmez; context limitte trace backend UI’da kalır ve kanıt kaybında insight yayınlanmaz.

**İlerleme (2026-08-17):** Confidence formülü backend'de tekrar üretilebilir; on kaydın altı `INSUFFICIENT_DATA` hard-stop'tır. Evidence builder zorunlu özet/scope/limitations/trace alanlarını kırpmadan bütçeler, sığan optional slice'ları kararlı sırada tutar. Zorunlu kanıt sığmazsa `EVIDENCE_UNAVAILABLE` confidence/class üretmez; insight repository yalnız `VERIFIED` ve evidence içeren sonucu yayınlar.

**Durum (2026-08-17):** Tamamlandı.

**Bağımlılık/Priorite/PRD:** T06.2 / P0 / FR-27, FR-36–38, §8.2b.

#### T06.4 Insight/Ask AI policy ve output validator
**Amaç:** Yalnızca verified evidence üzerinden güvenli, ihtiyatlı açıklama üretmek.

**Dosyalar:** Oluştur `backend/app/ai/{provider,prompts,validator}.py`; test `backend/tests/test_insight_policy.py`.

**İşlemler:** Provider-agnostic adapter, masked evidence-only payload, invented-number/cause claim/coverage/limitations validator ve feedback kaydı ekle.

**Kabul/doğrulama:** Metin sample/period/scope/limitations/alternatives/extra-data içerir; “neden oldu” deneysel kanıt yoksa reddedilir; prompt injection tool policy’yi aşmaz.

**Bağımlılık/Priorite/PRD:** T03.3, T05.2, T06.3 / P0 / FR-28–35, FR-41.

**Durum (2026-08-17):** Tamamlandı; evidence-only validator ve verified-only yayın sınırı zaten uygulanmış ve test edilmiştir.

#### T06.5 Connections, Insights, Ask AI ve Show Your Work UI
**Amaç:** Kanıtı bir etkileşim uzağında, confidence ve trace’i açık sunmak.

**Dosyalar:** Oluştur `frontend/src/features/{connections,insights,ask-ai,lineage}/*`; test ilgili feature testleri.

**İşlemler:** Dataset pair comparison table, evidence panel, segmented confidence meter, scope/exception/limitation fields, wide trace drawer/page uygula.

**Kabul/doğrulama:** Gauge yoktur; confidence score+class+explanation görünür; insufficient data ayrı hard-stop view’dur; her insight “Kanıtı ve hesabı göster” erişimine sahiptir.

**Bağımlılık/Priorite/PRD:** T01.3, T06.1–T06.4 / P0 / FR-20–41; DESIGN §5.5–§5.8, §6.4, §7, §12–§18.

**Aşama çıkışı:** Kullanıcı iki clean dataset arasındaki doğrulanmış ilişkiyi ve izlenebilir insight’ı görür.

### Aşama 7 — Export, Google Drive ve Raporlar

#### T07.1 Google Drive OAuth ve user-triggered import/export
**Amaç:** Drive’da seçilmiş dosyayı içe almak ve açıkça seçilmiş hedefe export etmek.

**Dosyalar:** Oluştur `backend/app/integrations/google_drive.py`, API routes; test `backend/tests/test_drive_adapter.py`.

**İşlemler:** Minimum scope OAuth, picker callback, file download/upload, token encryption/reference ve audit ekle.

**Kabul/doğrulama:** Sürekli klasör tarama yoktur; yalnızca user-selected file aktarılır; bağlantı kesilmesi safe retry sunar.

**Bağımlılık/Priorite/PRD:** T03.1, T02.3 / P0 / FR-2–4.

#### T07.2 Clean dataset ve evidence report export
**Amaç:** CSV/XLSX/PDF export’unu access/lineage ile üretmek.

**Dosyalar:** Oluştur `backend/app/services/exports.py`, report template; test `backend/tests/test_exports.py`.

**İşlemler:** Clean version CSV/XLSX renderer, PDF evidence report, Drive destination selection, export job/audit/permission kontrolü ekle.

**Kabul/doğrulama:** PDF source/scope/confidence/limitations taşır; raw version export edilmez; export status navigation sonrası bulunur.

**Bağımlılık/Priorite/PRD:** T06.4, T07.1 / P1 / FR-3, FR-15, DESIGN §5.9.

#### T07.3 Reports UI
**Amaç:** Evidence koruyan rapor listesi/preview ve export state’i.

**Dosyalar:** Oluştur `frontend/src/features/reports/*`; test feature testleri.

**İşlemler:** Table/list, report preview, format/destination action, processing/failed/completed states ve accessible status ekle.

**Kabul/doğrulama:** Rapor satırı workspace/dataset/period/author/status/updated taşır; export hata ve retry görünürdür.

**Bağımlılık/Priorite/PRD:** T01.3, T07.2 / P1 / FR-3, FR-15; DESIGN §5.9.

**Aşama çıkışı:** Kullanıcı clean data ve kanıtlı raporu güvenli dışa aktarır.

### Aşama 8 — Ürün Gözlemlenebilirliği ve Operasyonel Dayanıklılık

#### T08.1 Product event instrumentation
**Amaç:** PRD §9 hedeflerini ölçülebilir yapmak.

**Dosyalar:** Oluştur `backend/app/telemetry/events.py`, dashboard queries; test `backend/tests/test_events.py`.

**İşlemler:** workspace/import/review/export/insight/feedback/verifier-rejection event sözleşmesi ve actor/workspace correlation ekle.

**Kabul/doğrulama:** §9’daki her metrik için event-to-query haritası vardır; duplicate event idempotenttir.

**Bağımlılık/Priorite/PRD:** T04–T07 / P1 / §9.

#### T08.2 Structured logs, metrics ve trace
**Amaç:** İş, tool, import, verifier ve export hatasını production’da takip etmek.

**Dosyalar:** Oluştur `infra/observability/*`, `backend/app/telemetry/logging.py`; test `backend/tests/test_correlation.py`.

**İşlemler:** Correlation ID, structured safe logs, queue depth/latency/error metrics, dashboard/alert ve incident runbook ekle.

**Kabul/doğrulama:** Insight run ID ile job/tool loglarına ulaşılır; logs PII/secret içermez.

**Bağımlılık/Priorite/PRD:** T05–T07 / P0 / FR-35a, §9.

**Aşama çıkışı:** Ürün ve operasyon sinyalleri ölçülebilir, güvenli ve izlenebilir.

### Aşama 9 — Test, Güvenlik, Performans ve Design QA

#### T09.1 PRD acceptance ve security test matrisi
**Amaç:** PRD §13.1’deki her done kriterini regresyon testiyle korumak.

**Dosyalar:** Oluştur `docs/ACCEPTANCE_MATRIX.md`, `backend/tests/acceptance/*`, CI config.

**İşlemler:** encrypted/macro/bad CSV/encoding/PII/RCE/quota/context/lineage/review/confidence senaryolarını maddelerle eşle.

**Kabul/doğrulama:** Her §13.1 maddesinin test ID’si, fixture’ı ve CI komutu vardır; raw PII/RCE negatif testleri zorunlu geçer.

**Bağımlılık/Priorite/PRD:** T03–T08 / P0 / §13.1, FR-42–45b.

#### T09.2 Performans ve resilience testleri
**Amaç:** p50/p90, quota, timeout ve recovery hedeflerini ölçmek.

**Dosyalar:** Oluştur `tests/performance/*`, `docs/BENCHMARKS.md`.

**İşlemler:** 10k-row import-to-insight, 1M row reject, queue recovery, worker restart, concurrent job, context-limit benchmark ekle.

**Kabul/doğrulama:** 10k benchmark p50/p90 raporlanır; quota hata döner ancak process çökmez; retry duplicate version üretmez.

**Bağımlılık/Priorite/PRD:** T05–T08 / P0 / §8.2, §9, §13.1.

#### T09.3 Ekran bazlı Design QA ve E2E
**Amaç:** DESIGN.md’in state/accessibility/responsive kabulünü kanıtlamak.

**Dosyalar:** Oluştur `frontend/e2e/*`, `docs/DESIGN_QA.md`.

**İşlemler:** Desktop/tablet/mobile screenshots, keyboard/focus/200% zoom/reduced-motion/long Turkish content ve Data Hub horizontal-scroll testlerini ekle.

**Kabul/doğrulama:** Home/New Analysis/Data Hub/Review/Connections/Insights/Ask AI/Reports için default/loading/empty/partial/success/warning/error/offline/permission ve ilgili job states kontrol edilir.

**Bağımlılık/Priorite/PRD:** T03.4, T04.4, T05.3, T06.5, T07.3 / P0 / DESIGN §11–§20.

**Aşama çıkışı:** MVP işlev, güvenlik, performans ve tasarım kabulü otomatik/tekrarlanabilir kanıtlarla doğrulanır.

### Aşama 10 — Deployment, Runbook ve Go-Live Doğrulaması

#### T10.1 Staging/production deployment
**Amaç:** API, worker, storage, migration ve secrets’i güvenli dağıtmak.

**Dosyalar:** Oluştur `infra/{staging,production}/*`, `docs/runbooks/{deploy,rollback,backup}.md`.

**İşlemler:** Secret manager references, migration job, storage retention/backup/restore, service health ve staged rollout tanımla.

**Kabul/doğrulama:** Secret source control’da yoktur; staging smoke geçer; rollback/restore runbook test edilir.

**Bağımlılık/Priorite/PRD:** T09.1–T09.3 / P0 / §8, §13.1.

#### T10.2 UAT demo ve release gate
**Amaç:** PRD §12 satış/marketing/stok senaryosunu uçtan uca kanıtlamak.

**Dosyalar:** Oluştur `docs/release/{UAT_CHECKLIST,ACCEPTANCE_REPORT}.md`, `fixtures/demo/*`.

**İşlemler:** Drive import → review → clean versions → iki connection → deterministic analysis → verifier → insight → XLSX/PDF export akışını staging’de çalıştır.

**Kabul/doğrulama:** §13.1 ve DESIGN §20 checklist’i tamamlanır; açık riskler release report’ta görünür; launch kararı bunlara dayanır.

**Bağımlılık/Priorite/PRD:** T10.1 / P0 / §12–§13.1.

**Aşama çıkışı:** İzlenebilir, test edilmiş, geri alınabilir MVP release adayı.

#### T10.3 Local-first deployment taşınabilirliği
**Amaç:** MVP’yi local Docker Compose üzerinde doğrulamayı sürdürürken, dışarıdan erişilebilir ilk staging gerektiğinde Railway’e uygulama kodu değiştirilmeden taşınabilecek bir environment/provider sözleşmesi kurmak.

**Dosyalar:** Güncelle `docker-compose.yml`, `.env.example`, `backend/app/config.py`, `README.md`; oluştur `backend/app/providers.py`, `infra/runbooks/RAILWAY.md`; test `backend/tests/test_runtime_providers.py`.

**İşlemler:** PostgreSQL, Redis, S3-compatible object storage ve secret çözümlemesi için provider adı + environment değişkeni sözleşmesini tanımla. Local Compose’ta PostgreSQL/Redis/MinIO varsayılanlarını koru. Railway için API, worker, PostgreSQL ve Redis’i ayrı servis olarak tarif eden, ancak hiçbir hesap/ücretli kaynak oluşturmayan runbook ekle.

**Kabul/doğrulama:** Provider yapılandırması local Compose değerleriyle test edilir; `docker compose config` geçer; gerçek secret kaynak koda yazılmaz; AWS/ECS/RDS/ElastiCache/Terraform kaynağı oluşturulmaz.

**Bağımlılık/Priorite/PRD:** T10.1–T10.2 / P1 / §8, §13.1, §16.4.

#### T10.4 Local MinIO object storage entegrasyonu
**Amaç:** Local Compose’taki MinIO’yu yalnızca altyapı manifesti değil, upload edilen ham verinin gerçekten saklandığı S3-compatible object storage olarak kullanmak.

**Dosyalar:** Güncelle `backend/app/{main.py,services/storage.py}`, `requirements.txt`, `backend/pyproject.toml`, `docker-compose.yml`; test `backend/tests/test_import_limits.py`.

**İşlemler:** `ObjectStorage` sözleşmesi altında S3-compatible adapter ekle; environment ile endpoint/bucket/credential alındığında API’nin bu adapterı seçmesini sağla. MinIO bucket’ını gerektiğinde oluştur; raw object için put/get davranışını Compose ağı içindeki MinIO’ya karşı test et.

**Kabul/doğrulama:** Env değerleri olmadan in-memory test adapterı korunur. Compose içindeki MinIO’da yazılan raw object aynı byte’larla okunur. API ve worker için cloud sağlayıcısına özgü import yapılmaz.

**Bağımlılık/Priorite/PRD:** T10.3 / P0 / FR-5e, §8, §13.1.

#### T10.5 Local Redis queue adapterı
**Amaç:** API ve worker process’lerinin ortak job kimliği kuyruğunu local Redis üzerinden paylaşabilmesini sağlamak.

**Dosyalar:** Oluştur `backend/app/worker/redis_queue.py`; güncelle `requirements.txt`, `backend/pyproject.toml`, `docker-compose.yml`; test `backend/tests/test_workflow_durability.py`.

**İşlemler:** `enqueue`, `dequeue` ve queue size işlemleri olan küçük Redis adapterı ekle. Unit testte sahte Redis client ile API/worker paylaşımını, Compose ağında gerçek Redis ile kalıcılığı doğrula.

**Kabul/doğrulama:** Aynı Redis listesine yazılan job kimliği başka adapter instance’ı tarafından alınır; Redis yokken mevcut in-memory orchestration testleri bozulmaz.

**Bağımlılık/Priorite/PRD:** T10.4 / P0 / FR-19a–d, §8.1.

#### T10.6 Kalıcı import workflow ve Redis worker tüketimi
**Amaç:** Local Compose’ta import endpoint’inin kalıcı PostgreSQL job kaydı açmasını, Redis’e idempotent job mesajı yazmasını ve ayrı worker’ın bu işi consume etmesini sağlamak.

**Dosyalar:** Oluştur `backend/app/{migrate.py,services/import_dispatch.py}`; güncelle `backend/app/{db.py,main.py,models/identity.py,worker/{__main__,runner,redis_queue}.py}`, `docker-compose.yml`; test `backend/tests/{test_db,test_import_dispatch,test_workspace_isolation,test_workflow_durability}.py`.

**İşlemler:** Sıralı SQL migration runner ve legacy local schema ledger bootstrap ekle. Local varsayılan workspace’i idempotent oluştur. Import kaydını PostgreSQL `analysis_jobs` tablosunda `QUEUED` durumuyla oluşturup job ID’sini Redis’e yaz. Worker başlangıcında kuyruktaki/veritabanındaki işleri alıp izinli state geçişleriyle tamamla veya hata durumunda `FAILED`a geçir.

**Kabul/doğrulama:** `postgresql://` URL’si yüklü `psycopg` sürücüsüne normalize edilir. API upload sonrası PostgreSQL’de `QUEUED`, Redis’te bir job mesajı görülür; worker ardından job’u `COMPLETED`a geçirir ve queue uzunluğu sıfırlanır. Migration yeniden çalışınca tekrarlı DDL çalışmaz.

**Bağımlılık/Priorite/PRD:** T10.4–T10.5 / P0 / FR-19a–d, §8.1, §13.1.

#### T10.7 Kalıcı raw dataset/version lineage kaydı
**Amaç:** Import edilen dosyanın MinIO raw object referansını PostgreSQL’de immutable dataset ve raw version zincirine bağlamak.

**Dosyalar:** Güncelle `backend/app/{main.py,services/import_dispatch.py}`; test `backend/tests/test_import_dispatch.py`.

**İşlemler:** Kalıcı import workflow’a dataset repository ekle. Workspace doğrulamasından sonra dataset, raw version ve ardından raw version ID’sini taşıyan analysis job oluştur. API’nin public dataset yanıtında persistent dataset ID’sini kullan; bellek içi data satırlarını mevcut local kullanıcı akışı için geçici olarak koru.

**Kabul/doğrulama:** Import sonrası PostgreSQL’de dataset, raw dataset version, doğru `storage_ref`/satır sayısı ve bu version ID’yi taşıyan job bulunur. Raw version parent’sızdır ve sonraki clean version için immutable lineage kökü olur.

**Bağımlılık/Priorite/PRD:** T10.6 / P0 / FR-5e, FR-13, §16.3.

#### T10.8 Kalıcı import/source-file metadata kaydı
**Amaç:** Her raw dataset version’ın hangi import, hash, byte size ve parse metadata kaynağından oluştuğunu PostgreSQL’de izlenebilir kılmak.

**Dosyalar:** Oluştur `backend/app/models/imports.py`; güncelle `backend/app/{services/import_dispatch.py,models/datasets.py,services/imports.py,main.py}`; test `backend/tests/test_import_dispatch.py`.

**İşlemler:** UUID tabanlı import kimliği üret. `imports` ve `source_files` kayıtlarını, parse metadata ile ekle. Raw dataset version eklenirken `source_file_id` foreign key’ini yaz.

**Kabul/doğrulama:** PostgreSQL’de source file SHA-256, byte size ve `row_count` parse metadata’sını korur; raw version’ın `source_file_id`si bu kayda bağlanır.

**Bağımlılık/Priorite/PRD:** T10.7 / P0 / FR-5e, FR-13, §16.3.

#### T10.9 Worker tabanlı parse/profil/quality metadata
**Amaç:** API process belleğinden bağımsız olarak worker’ın raw MinIO CSV object’ini okuyup parse/profil/quality çıktısını kalıcı source metadata’ya yazması.

**Dosyalar:** Oluştur `backend/app/worker/import_processing.py`; güncelle `backend/app/{models/imports.py,worker/__main__.py}`; test `backend/tests/test_import_processing.py`.

**İşlemler:** Dataset version’dan source ref’i çöz, object storage’dan ham CSV’yi oku, deterministic parser/profile/quality işlevlerini çalıştır ve sonuçları `source_files.parse_metadata` alanına yaz.

**Kabul/doğrulama:** Worker sonrası source metadata profile kolonlarını, satır sayısını, PII profilini ve quality issue listesini içerir. İşleme hatası workflow’u `FAILED` yapar.

**Bağımlılık/Priorite/PRD:** T10.8 / P0 / FR-5b–e, FR-6–8, FR-11, §8.1.

#### T10.10 Kalıcı data profile ve quality issue domain kayıtları
**Amaç:** Worker çıktılarının yalnızca source metadata JSON’unda değil, Review Queue ve Data Hub tarafından sorgulanabilir domain tablolarında tutulması.

**Dosyalar:** Oluştur `backend/migrations/004_profiles_quality.sql`; güncelle `backend/app/{models/imports.py,worker/import_processing.py}`, `backend/tests/{test_db,test_import_processing}.py`.

**İşlemler:** `data_profiles` ve reason-code’lu `quality_issues` tablolarını ekle. Worker profilini upsert eder; mevcut issue’ları aynı version için atomik olarak yeniler ve sonra yeni issue listesini ekler.

**Kabul/doğrulama:** Duplicate CSV işlendikten sonra data profile kaydı oluşur ve `quality_issues.reason_code = DUPLICATE_RECORD` sorgulanabilir. Migration ledger yeni migration’ı doğru sırayla uygular.

**Bağımlılık/Priorite/PRD:** T10.9 / P0 / FR-7–8, FR-11, FR-14–16, §16.3.

## 11. Test ve Kalite Planı

- Birim: parser, profile, cleaning, confidence, state machine, PII, tool schema, authorization.
- Entegrasyon: PostgreSQL, object storage, queue, Drive adapter, sandbox, API sözleşmesi.
- E2E: import → review → clean version → connection → verified insight → Show Your Work → export.
- Güvenlik negatif: PII egress, RCE, prompt injection, invalid tool argümanı, cross-workspace access.
- Görsel/Erişilebilirlik: DESIGN.md §18 checklist, WCAG AA, responsive screenshots, keyboard and reduced motion.

## 12. Güvenlik ve Veri Gizliliği

- Workspace isolation, minimum yetki ve audit zorunludur.
- PII dış LLM/API öncesi maskelenir; belirsizlik fail-closed’tur.
- Tool registry allowlist/schema kontrolü olmadan çalışmaz; sandbox ağsız/kotalıdır.
- Log/audit/analytics PII, raw payload veya secret içermez.

## 13. Deployment ve İzleme

- API ve worker ayrı deploy/scale edilir; MVP’de autoscaling zorunlu değildir.
- Staging → production promotion release gate’leri acceptance/security/performance/design QA’dan beslenir.
- İzlenen metrikler: job latency/state, queue depth, retry/timeout, tool error, sandbox quota, import/Drive fail rate, verifier rejection, time-to-first-insight, review wait time.
- Mevcut doğrulama ortamı yalnızca local Docker Compose’tur: PostgreSQL, Redis ve MinIO burada çalışır. Dışarıya açık ilk staging gerektiğinde düşük maliyetli ilk aday Railway’dir; API, worker, PostgreSQL ve Redis ayrı servislerdir.
- AWS/ECS Fargate, RDS, ElastiCache, Secrets Manager, Route 53 veya production Terraform kaynakları bu aşamada oluşturulmaz. Taşınabilirlik yalnızca environment ve provider sözleşmesiyle korunur.

## 14. Riskler ve Uç Durumlar

- Yetersiz/noisy veri → distinct `INSUFFICIENT_DATA`, normal low confidence değil.
- Aşırı temizlik → `max(100,%10)` hard-stop; veri kaybı ve reason code görünür.
- Parse/PII belirsizliği → dur/review; tahmin ederek devam etme.
- Low confidence join → auto join yok; teknik ölçülerle review.
- Worker/bağlantı kesintisi → durable checkpoint/resume; duplicate output yok.
- LLM/context kesintisi → safe error; evidence korunamıyorsa insight yok.
- Uzun Türkçe metin/file/column/ID → overflow testleri ve table horizontal scroll.

## 15. Açık Sorular ve Karar Bekleyen Konular

1. Auth sağlayıcısı ve oturum modeli.
2. PostgreSQL/Redis/S3/deployment’in yönetilen veya self-hosted seçimi.
3. Durable orchestration kütüphanesi: LangGraph, eşdeğer veya özel state engine.
4. LLM/OCR sağlayıcısı, veri bölgesi, model fallback ve sözleşme fiyatlandırması.
5. PII sözlüğü, token retention ve kullanıcı görünürlüğü politikası.
6. Mapping/transformation/join confidence eşikleri ve kalibrasyon seti.
7. PDF rapor şablonu, sharing yetkileri, data retention/deletion/backup süresi.
8. Production kapasite/eşzamanlı job limiti ve review notification politikası.

## 16. Opsiyonel İyileştirmeler

- Workspace memory kalite skoru ve undo ekranı.
- Kullanıcı tanımlı, versioned transformation rules.
- Read-only insight paylaşım bağlantıları.
- Çoklu LLM/OCR provider routing.
- Faz 2 advanced RBAC, retention manager ve maliyet gözlemi.

## 17. Definition of Done

- Tüm P0 görevleri ve PRD §13.1 kabul kriterleri test/UAT kanıtıyla geçer.
- Her insight evidence/ref, dataset version/run/step/filter/join/sample bilgisine ulaşır.
- Raw PII egress ve arbitrary code negative testleri geçer.
- 10k benchmark, design QA, security scan ve staging smoke raporlanmıştır.
- `PROGRESS.md` tamamlanan görev, test kanıtı, açık risk ve sonraki görevi doğru gösterir.

## Görev Kontrol Listesi

- [x] T01.1 Monorepo ve yerel servis geliştirme ortamı
- [x] T01.2 Backend hata, config ve API sözleşmesi
- [x] T01.3 Semantic token ve ortak UI bileşenleri
- [x] T02.1 PostgreSQL migration ve workspace veri modeli
- [x] T02.2 Dataset/version, workflow ve lineage modeli
- [x] T02.3 Kimlik doğrulama ve workspace authorization
- [x] T03.1 Upload gateway ve object storage
- [x] T03.2 CSV/XLSX parser ve partial import sözleşmesi
- [x] T03.3 PDF/görsel extraction ve PII gateway
- [x] T03.4 New Analysis import UI
- [x] T04.1 Profil, semantic mapping ve workspace memory
- [x] T04.2 Kalite, temizleme planı ve data-loss hard-stop
- [x] T04.3 Review Queue karar ve resume API’si
- [x] T04.4 Data Hub ve Review Queue UI
- [x] T05.1 Queue worker, checkpoint, cancel/retry/idempotency
- [x] T05.2 Typed tool registry ve sandbox executor
- [x] T05.3 Global job indicator UI
- [x] T06.1 Connection Discovery
- [x] T06.2 Analysis plan ve deterministic tool’lar
- [x] T06.3 Verifier, confidence ve Evidence Package
- [x] T06.4 Insight/Ask AI policy ve output validator
- [x] T06.5 Connections, Insights, Ask AI ve Show Your Work UI
- [x] T07.1 Google Drive OAuth ve user-triggered import/export
- [x] T07.2 Clean dataset ve evidence report export
- [x] T07.3 Reports UI
- [x] T08.1 Product event instrumentation
- [x] T08.2 Structured logs, metrics ve trace
- [x] T09.1 PRD acceptance ve security test matrisi
- [x] T09.2 Performans ve resilience testleri
- [x] T09.3 Ekran bazlı Design QA ve E2E
- [x] T10.1 Staging/production deployment
- [x] T10.2 UAT demo ve release gate
- [x] T10.3 Local-first deployment taşınabilirliği
- [x] T10.4 Local MinIO object storage entegrasyonu
- [x] T10.5 Local Redis queue adapterı
- [x] T10.6 Kalıcı import workflow ve Redis worker tüketimi
- [x] T10.7 Kalıcı raw dataset/version lineage kaydı
- [x] T10.8 Kalıcı import/source-file metadata kaydı
- [x] T10.9 Worker tabanlı parse/profil/quality metadata
- [x] T10.10 Kalıcı data profile ve quality issue domain kayıtları
- [x] T10.11 Kalıcı kalite profili ve sorun sorgu API'si
- [x] T10.12 Import yanıtında dataset-version referansı
- [x] T10.13 Data Hub kalıcı kalite veri bağlama
- [x] T10.14 Bekleyen review listesi API'si
- [x] T10.15 Şirket-proje odaklı Türkçe navigasyon ve yönlendirme
- [x] T10.16 Kalıcı şirket ve proje veri modeli
- [x] T10.17 Frontend şirket/proje API bağlama ve seçili proje bağlamı
- [x] T10.18 Kalıcı Review Queue frontend bağlama
- [x] T10.19 Proje kapsamlı kaynak/çıktı sorguları

### T10.11 — Kalıcı kalite profili ve sorun sorgu API'si

- **Amaç:** Data Hub ve Review Queue'nun process belleği yerine PostgreSQL'deki veri sürümü profili ve reason-code'lu kalite sorunlarını okuyabilmesi için kararlı bir okuma sözleşmesi sağlamak.
- **Çıktı:** `GET /api/dataset-versions/{dataset_version_id}/quality`; profil ve sorunları kaynak dataset version'a bağlı olarak döndürür, kayıt yoksa 404 verir.
- **Kabul kriterleri:** Dönen sorunlarda `row`, `column`, `type`, `action` ve `reason_code` alanları bulunur; persistent runtime kapalıysa endpoint 503 döndürür; db-test önce migration servisini bekler.
- **Bağımlılıklar:** T10.6, T10.9, T10.10.
- **Doğrulama:** Quality query unit/API testleri, tam backend regresyonu ve gerçek local Compose import → worker → API smoke akışı.

### T10.12 — Import yanıtında dataset-version referansı

- **Amaç:** İstemcinin import sonrasında kalıcı kalite, lineage ve review sorgularında kullanılacak veri sürümünü tahmin etmeden almasını sağlamak.
- **Çıktı:** `POST /api/imports` yanıtında `dataset_version_id` alanı; persistent çalışma zamanında immutable raw version UUID'sini, bellek fallback'inde dataset ID'sini döndürür.
- **Kabul kriterleri:** Mevcut import sözleşmesi korunur ve UI, kalite endpoint'inin yol parametresini yanıt içinden oluşturabilir.
- **Bağımlılıklar:** T10.7, T10.11.
- **Doğrulama:** API sözleşme testi ve local Compose import smoke testi.

### T10.13 — Data Hub kalıcı kalite veri bağlama

- **Amaç:** Yeni importtan gelen immutable dataset-version referansını Data Hub'a taşıyıp kalite sekmesini PostgreSQL-backed API ile göstermek.
- **Çıktı:** Quality API istemcisi, yüklenme/boş/hata/yeniden deneme durumları, reason-code ve etkilenen satır gösterimi; Data Hub'da kaynağın clean sürüm gibi etiketlenmesini engelleyen sürüm durumu kuralı.
- **Kabul kriterleri:** `DUPLICATE_RECORD` gibi backend reason code'ları UI'da görünür; yalnızca `review` eylemli sorunlar Review Queue'ya yönlendirilir; kaynak/clean sürüm etiketi aktif sekmeyle tutarlıdır.
- **Bağımlılıklar:** T10.11, T10.12.
- **Doğrulama:** Frontend unit/contract testleri, production build ve local Compose üzerinden fixture import → Data Hub kalite görünümü.

### T10.14 — Bekleyen review listesi API'si

- **Amaç:** Merkezi Review Queue'nun workspace kapsamındaki yalnızca karar bekleyen review öğelerini kalıcı kaynaktan okuyabilmesi için liste sözleşmesi sağlamak.
- **Çıktı:** `GET /api/workspaces/{workspace_id}/reviews`; yalnızca `PENDING` öğelerin kimliği, subject reference'ı ve durumu döner.
- **Kabul kriterleri:** Karara bağlanmış öğeler listede görünmez; workspace sınırı korunur; local geçiş katmanında aynı istek kapsamındaki in-memory test review'ları PostgreSQL sorgusunu gölgelemeksizin desteklenir.
- **Bağımlılıklar:** T04.3, T10.6.
- **Doğrulama:** API sözleşme testi, host backend regresyonu ve local Compose db-test.

### T10.15 — Şirket-proje odaklı Türkçe navigasyon ve yönlendirme

- **Amaç:** Uygulamaya ilk kez gelen bir kullanıcının iş akışını doğrudan anlayabilmesi: şirket seçilir, şirket altında proje açılır, projeye veri eklenir ve çıktıların aynı bağlamda takip edildiği anlatılır.
- **Çıktı:** Ana ekranda şirket/proje rehberliği, şirket kartları, “Yeni proje oluştur” ana çağrısı; sol menüde hover/focus ile görünen araç açıklama kartları; Data Hub, Review Queue, bağlantılar, içgörüler, raporlar ve kanıt sorgusu içeriklerinde Türkçe kullanıcı dili.
- **Kabul kriterleri:** Navigasyon maddeleri kullanıcıya ne yapacağını açıklar; ana panel “şirket → proje → veri” hiyerarşisini görünür kılar; tooltip klavye odağında da erişilebilir olur; teknik içgörü metinleri nedensellik iddiasını güçlendirmez.
- **Bağımlılıklar:** T03.4, T04.4, T06.5, T07.3.
- **Doğrulama:** Frontend render sözleşme testleri, tam Vitest paketi, TypeScript/Vite production build ve local Compose görsel doğrulaması.

### T10.16 — Kalıcı şirket ve proje veri modeli

- **Amaç:** T10.15'te açıklanan kullanıcı hiyerarşisini statik örnek yerine kalıcı backend varlıklarına bağlamak.
- **Çıktı:** Workspace altında şirket ve şirket altında proje kayıtları; seçili proje bağlamında import, veri sürümü, review, insight ve rapor sorguları.
- **Kabul kriterleri:** Bir kullanıcı farklı şirketler oluşturabilir; aynı şirket altında birden çok proje açabilir; her proje kendi verilerini ve analiz çıktılarını izole eder; önceki projeler şirket listesinden tekrar açılabilir.
- **Bağımlılıklar:** T10.15, T10.14.
- **Doğrulama:** Migration, tenant/project isolation API testleri ve şirket → proje → import → Data Hub uçtan uca akışı.

### T10.17 — Frontend şirket/proje API bağlama ve seçili proje bağlamı

- **Amaç:** Statik ana ekran kartlarını kalıcı şirket/proje kayıtlarıyla değiştirmek ve yeni importu seçilen projenin altında başlatmak.
- **Çıktı:** Şirket liste/oluşturma ve proje liste istemcisi, seçili şirket/proje state'i ve `project_id` ile çalışan import isteği.
- **Tamamlanan davranış:** Boş workspace ilk şirket adı formunu gösterir; kullanıcı ana ekrandan başka şirket ekler ve şirket kartlarından şirket değiştirir. Seçilen şirketin projeleri yüklenir; proje seçimi import ekranına şirket/proje adı ile `project_id` taşır.
- **Tamamlanan kabul kriterleri:** Arayüzden proje adı ve isteğe bağlı amaç ile proje oluşturulur; seçili şirket yokken kullanıcı şirket seçmeye yönlendirilir; seçili proje olmadan import ekranı açılmaz; Data Hub breadcrumb'ı seçili şirket/projeyi gösterir.
- **Bağımlılıklar:** T10.16, T10.13.
- **Doğrulama:** Frontend sözleşme testleri, API mock/E2E akışı ve production build.

### T10.18 — Kalıcı Review Queue frontend bağlama

- **Amaç:** Statik review prototipini workspace kapsamlı kalıcı pending-review API'sinden okunan listeyle değiştirmek.
- **Çıktı:** Review liste istemcisi, yükleniyor/boş/hata durumları ve seçili review öğesinin detay görünümü.
- **Tamamlanan davranış:** Sadece `PENDING` öğeler workspace API'sinden görünür; yükleniyor, boş ve hata durumları gösterilir; kullanıcı bir öğe seçmeden karar butonları pasiftir ve seçilen öğenin subject reference/durumu detayda görünür.
- **Tamamlanan davranış:** Onay/Reddet/Düzenle kararları yalnız Bearer token’dan doğrulanan actor ile gönderilir; actor ID istek gövdesinden kabul edilmez. Workspace üyeliği bellek çalışma modunda policy’den, PostgreSQL modunda `workspace_members` kaydından denetlenir. Başarılı karar sonrası Review Queue pending listeyi yeniden yükler; token yoksa arayüz fail-closed mesaj gösterir.
- **Bağımlılıklar:** T10.14, T10.17.
- **Doğrulama:** Frontend API sözleşme testleri, mevcut backend review API testleri ve production build.

### T10.19 — Proje kapsamlı kaynak/çıktı sorguları

- **Amaç:** Şu an ekranda taşınan seçili proje bağlamını Data Hub, Connections, Insights ve Reports kaynak sorgularına da kalıcı filtre olarak geçirmek.
- **Çıktı:** Project-scoped dataset, review, connection, insight ve report API sözleşmeleri; boş proje durumları.
- **Kabul kriterleri:** Bir projenin veri/analiz çıktıları başka proje ekranında görünmez; boş proje kullanıcıya açıklanır; breadcrumb yalnızca görsel değil sorgu kapsamıyla da tutarlıdır.
- **Bağımlılıklar:** T10.16, T10.17, T10.18.
- **Doğrulama:** PostgreSQL isolation testleri, API contract testleri ve frontend empty-state testleri.
- **İlerleme (2026-08-12):** Project-scoped dataset sorgusu tamamlandı. `GET /api/workspaces/{workspace_id}/projects/{project_id}/datasets` proje sahipliğini doğrular ve yalnızca o projenin dataset kayıtlarını döndürür. Veri Merkezi bu kaynağı yükleyerek mevcut proje içindeki veri setlerini, yükleniyor/boş/hata durumlarıyla gösterir. Review, connection, insight ve report kayıtlarının aynı kalıcı proje filtresine taşınması bu görevin kalan kısmıdır.
- **İlerleme (2026-08-12, inceleme dilimi):** Review kayıtlarına opsiyonel `project_id` ilişkisi eklendi. Proje-kapsamlı pending review endpoint'i ve frontend istemcisi seçili proje varsa aynı filtreyi kullanır. Connection, insight ve report sorguları kalan kapsamdır.
- **İlerleme (2026-08-12, bağlantı/içgörü dilimi):** Connection isteği ve dataset insight endpoint'i opsiyonel `project_id` kabul eder; seçili proje dışındaki dataset için fail-closed 404 döner. Raporların kalıcı project-scoped kaynağı kalan kapsamdır.
- **İlerleme (2026-08-12, rapor görünümü):** Statik ve bağlamsız demo raporları kaldırıldı. Raporlar ekranı artık seçili projenin boş durumunu açıkça gösterir; gerçek export/evidence kayıtları için kalıcı rapor kaynağı oluşturulmadan başka bir proje veya örnek rapor görüntülenmez.
- **İlerleme (2026-08-12, rapor veri temeli):** `exports` tablosu ve proje-kapsamlı export metadata repository'si eklendi. Kayıt listeleme API'si ve export worker'ın artifact metadata yazması sonraki alt adımdır.
- **İlerleme (2026-08-16, clean version worker):** Worker artık raw dataset version'ı object storage'dan okuyup mevcut deterministic cleaning kurallarıyla temizler, sonucu `clean/{workspace_id}/{dataset_id}/{job_id}.csv` altında saklar ve `parent_version_id` ile raw sürüme bağlı, `cleaning.v1` operasyonlu immutable clean version oluşturur. Aynı job tekrarlandığında `{job_id}:cleaning.v1` anahtarıyla mevcut clean version bulunur; ikinci artifact veya version üretilmez. Sonraki alt adım clean version'dan CSV/XLSX export artifact üretimi ve kalıcı export metadata yazımıdır.
- **İlerleme (2026-08-16, clean export artifact):** Clean version CSV/XLSX artifact servisi eklendi. Yalnız `parent_version_id` taşıyan ve `cleaning.v1` işlemiyle üretilmiş version’lar object storage’dan okunarak project-scoped export artifact ve `COMPLETED` metadata kaydına dönüştürülür. `POST /api/workspaces/{workspace_id}/projects/{project_id}/dataset-versions/{dataset_version_id}/exports/{export_type}` endpoint'i dataset version’ın seçili workspace/projeye aitliğini doğrular; indirme endpoint'i CSV/XLSX/PDF MIME türünü doğru döndürür. Raporlar ekranı mevcut export kayıtlarını listeler/indirir, ancak güvenilir clean-version kimliğini henüz taşımadığı için üretim eylemi arayüzde sunulmaz.
- **İlerleme (2026-08-16, Reports clean export eylemi):** `GET /api/workspaces/{workspace_id}/projects/{project_id}/clean-versions` yalnız export edilebilir clean version’ları proje kapsamında döndürür. Raporlar ekranı bu listeyi kullanarak clean sürüm seçimi ile açıkça ayrılmış `CSV oluştur` ve `Excel oluştur` eylemlerini sunar; istek sürerken durum görünür, hata kullanıcıya açıklanır ve başarı sonrası proje export listesi yenilenir. Böylece raw version arayüzden export isteğine hiç gönderilmez.
- **İlerleme (2026-08-16, Connections ve Insights):** `009_project_analysis_records.sql`, teknik bağlantı sonucunu `connection_candidates` içinde; doğrulanmış içgörünün tüm kanıt paketini `evidence_packages` ve `insights` içinde proje kimliğiyle saklar. Yeni proje-kapsamlı Connections/Insights create/list API'leri seçilen veri setlerinin workspace ve project aidiyetini fail-closed doğrular. Arayüz statik örnek içeriği kaldırır; seçili projenin veri setleri ve kalıcı kayıtlarıyla çalışır, yükleme/hata/boş durumlarını gösterir. Yetersiz verili içgörü yayınlanmaz.
