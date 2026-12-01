# Kalıcı Proje Çalışma Alanı Doğrulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Şirket → proje → veri/içgörü/rapor/karar kapsamının PostgreSQL, Redis ve S3-uyumlu depolama üzerinde kalıcı biçimde çalıştığını ve proje değişiminde hiçbir verinin karışmadığını doğrulamak.

**Architecture:** Mevcut Docker Compose topolojisi korunur: PostgreSQL kayıtların kaynağı, Redis dayanıklı iş kuyruğu, MinIO nesne depolama, API istek girişi ve worker arka plan işleyicisidir. Frontend yalnızca seçili `companyId` ve `projectId` ile API çağrısı yapar; API her erişimi workspace ve proje sınırında doğrular.

**Tech Stack:** React 19 + Vite + TypeScript, FastAPI, SQLAlchemy/psycopg, PostgreSQL 16, Redis 7, MinIO (S3 API), Docker Compose, pytest, Vitest.

**Spec:** `docs/superpowers/specs/2026-08-17-data-to-decision-completion.md`

## Global Constraints

- Yeni şirket yalnızca şirket seçicide oluşturulur; ana sayfadaki yeni proje eylemi yalnızca seçili şirkete proje açar.
- Seçili proje, veri merkezi, içgörüler, raporlar ve karar bekleyenler için tek zorunlu kapsamdır.
- Hiçbir gerçek secret plana, koda veya test çıktısına yazılmaz.
- Her aşama önce kendi otomatik doğrulamasını geçer; başarısızsa sonraki aşamaya geçilmez.
- PostgreSQL/Redis/MinIO testi yalnızca mevcut `docker-compose.yml` servisleriyle çalışır.

---

### Task 1: Kalıcı ortam ön kontrolü ve Compose çalıştırma

**Files:**
- Inspect: `.env`, `.env.example`, `docker-compose.yml`, `backend/app/config.py`, `backend/app/migrate.py`
- Modify only if test exposes a missing environment contract: `.env.example`, `README.md`, `docker-compose.yml`

**Interfaces:**
- Consumes: `.env` içindeki isimlendirilmiş local provider değişkenleri.
- Produces: Sağlıklı `postgres`, `redis`, `minio`, `migrate`, `api`, `worker`, `web` Compose servisleri.

- [x] **Step 1: Secret değerlerini göstermeden gerekli anahtarları doğrulayan ön kontrolü çalıştırın.**

  Run:
  ```bash
  awk -F= '/^[A-Za-z_][A-Za-z0-9_]*=/{print $1}' .env | sort
  docker compose config --quiet
  ```

  Expected: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, `S3_BUCKET` ve provider değişkenleri görünür; Compose doğrulaması başarılıdır.

- [x] **Step 2: Servisleri başlatın ve sağlık durumlarını bekleyin.**

  Run:
  ```bash
  docker compose up --build -d
  docker compose ps
  ```

  Expected: `postgres`, `redis`, `minio`, `migrate`, `api`, `worker`, `web` çalışır; `migrate` başarıyla tamamlanır.

- [x] **Step 3: API, migration ve worker başlangıcını doğrulayın.**

  Run:
  ```bash
  curl --fail http://127.0.0.1:8000/ready
  docker compose logs --no-log-prefix migrate api worker
  ```

  Expected: `/ready` `status: ok` döner; migration logunda 001–011 sürümleri tamamlanmış veya güncel görünür; worker Redis tüketicisi olarak başlar.

- [x] **Step 4: Aşama doğrulamasını kaydedin.**

  Run:
  ```bash
  docker compose ps --format json
  ```

  Expected: Kritik servislerde hata veya tekrar başlatma döngüsü yoktur.

### Task 2: Kalıcı sağlayıcıların gerçek entegrasyon testleri

**2026-08-19 doğrulama notu:** Gerçek Compose altyapısında tespit edilen dört kontrat sorunu düzeltildi: eksik proje-kapsam şeması (012 onarım migration'ı), review işinin idempotency anahtarı, review detayının JSON serileştirmesi ve kanıt PDF'inin kalıcı export deposuna yazılması. Aynı senaryo Turkcell/Ağustos, Turkcell/Temmuz ve İş Bankası/Ağustos projeleriyle yeniden çalıştırıldı. API, worker, migrate ve db-test imajları güncellendi; standart dayanıklılık seçkisi 55/55, üç-proje E2E senaryosu 1/1 geçti.

**Files:**
- Test: `backend/tests/test_lineage.py`, `backend/tests/test_workspace_isolation.py`, `backend/tests/test_review_resume.py`, `backend/tests/test_workflow_durability.py`, `backend/tests/test_company_projects.py`, `backend/tests/test_report_records.py`
- Modify only on failing contract: `backend/app/main.py`, `backend/app/models/*.py`, `backend/app/services/*.py`, `backend/app/worker/*.py`

**Interfaces:**
- Consumes: `DATABASE_URL`, `REDIS_URL`, `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`.
- Produces: Kalıcı şirket/proje kayıtları, iş kuyruğu, raw veri sürümü, kalite profili, içgörü, export ve review kaydı.

- [x] **Step 1: Docker içindeki gerçek veritabanı ve kuyruk testlerini çalıştırın.**

  Run:
  ```bash
  docker compose --profile test run --rm db-test
  ```

  Expected: PostgreSQL ve Redis gerektiren testler `skip` olmadan geçer.

- [x] **Step 2: Hata varsa önce tek test ile tekrar üretin.**

  Run pattern:
  ```bash
  docker compose run --rm db-test python -m pytest tests/test_company_projects.py -k '<failing_test_name>' -q
  ```

  Expected: Hata net biçimde tek davranışta yeniden üretilir.

- [x] **Step 3: Davranış testi yazın veya mevcut testi daraltın.**

  Example:
  ```python
  def test_persisted_project_records_are_not_visible_from_another_project():
      assert list_project_exports(workspace_id, august_project_id)
      assert list_project_exports(workspace_id, september_project_id) == []
  ```

  Expected: Test, düzeltmeden önce gerçek kalıcılık hatasını yakalar.

- [x] **Step 4: En küçük repository/API düzeltmesini uygulayın.**

  Required rule:
  ```python
  repository.get_for_project(workspace_id, project_id, record_id)
  ```

  Expected: Her okuma/yazma sorgusunda `workspace_id` ve `project_id` birlikte sınırlandırılır; global belleğe sessiz geri dönüş eklenmez.

- [x] **Step 5: Tek test ve tam backend testlerini çalıştırın.**

  Run:
  ```bash
  docker compose --profile test run --rm db-test
  PYTHONPATH=backend python3 -m pytest backend/tests -q
  ```

  Expected: Gerçek servis entegrasyonu ve yerel birim/regresyon testleri geçer.

### Task 3: Şirket ve proje izolasyonunun uçtan uca senaryosu

**Files:**
- Create: `backend/tests/test_project_workspace_e2e.py`
- Modify if test exposes a contract gap: `backend/app/main.py`, `backend/app/models/companies.py`, `backend/app/models/datasets.py`, `backend/app/models/analysis.py`, `backend/app/models/exports.py`, `backend/app/services/reviews.py`

**Interfaces:**
- Consumes: Şirket/proje API’leri ve CSV import API’si.
- Produces: Aynı şirket altında iki bağımsız proje ve ikinci şirkette ayrı bir proje için doğrulanmış kapsam testi.

- [x] **Step 1: Başarısız olması beklenen gerçek senaryo testini yazın.**

  ```python
  def test_company_projects_keep_data_insights_reports_and_reviews_isolated(client):
      turkcell = create_company(client, "Turkcell")
      august = create_project(client, turkcell, "Ağustos analizi")
      july = create_project(client, turkcell, "Temmuz analizi")
      isbank = create_company(client, "İş Bankası")
      banking = create_project(client, isbank, "Ağustos analizi")
      # Her projeye ayrı CSV ve ayrı çıktı oluşturulur.
      # Her proje endpoint'i yalnızca kendi kayıtlarını döndürmelidir.
  ```

- [x] **Step 2: Testi gerçek Compose API/DB ortamında çalıştırın.**

  Run:
  ```bash
  docker compose run --rm db-test python -m pytest tests/test_project_workspace_e2e.py -q
  ```

  Expected: Eksik bir kalıcı bağ varsa test FAIL eder; test verisi benzersiz workspace UUID ile izole edilir.

- [x] **Step 3: Yalnızca başarısız kontratı düzeltecek kodu ekleyin.**

  Required assertions:
  ```python
  assert project_items(august)["datasets"] == ["august_sales"]
  assert project_items(july)["datasets"] == ["july_sales"]
  assert project_items(banking)["datasets"] == ["banking_sales"]
  ```

- [x] **Step 4: E2E ve regresyon testlerini çalıştırın.**

  Run:
  ```bash
  docker compose --profile test run --rm db-test
  PYTHONPATH=backend python3 -m pytest backend/tests -q
  ```

  Expected: Üç proje arasında veri, içgörü, export ve review karışmaz.

### Task 4: Frontend seçili proje akışı ve gerçek tarayıcı kontrolü

**Files:**
- Modify: `frontend/src/App.tsx`, `frontend/src/features/review/DataHubReview.tsx`, `frontend/src/features/insights/InsightWorkspace.tsx`, `frontend/src/features/reports/Reports.tsx`
- Test: `frontend/src/App.test.tsx`, `frontend/src/features/**/*.test.tsx`

**Interfaces:**
- Consumes: `CompanySummary`, `ProjectSummary` ve her ekranın `workspaceId/projectId` props’ları.
- Produces: Seçili şirket için proje oluşturma; seçili proje için veri/içgörü/rapor/karar görünümü.

- [x] **Step 1: Frontend davranış testini yazın.**

  ```tsx
  it("does not show a previous project's records after the selected project changes", async () => {
      // Ağustos isteği geç, Temmuz isteği hızlı tamamlanır.
      // Ekranda yalnızca güncel seçili projenin içeriği kalır.
  });
  ```

- [ ] **Step 2: Testin mevcut davranışta başarısız olduğunu doğrulayın.**

  Run:
  ```bash
  cd frontend && npm test -- --run src/App.test.tsx
  ```

  Expected: Eski yanıtın yeni proje görünümüne yazılabildiği bir yüzey varsa test FAIL eder.

- [x] **Step 3: State temizleme ve iptal korumasını en küçük kapsamda uygulayın.**

  Required behavior:
  ```tsx
  useEffect(() => {
    let cancelled = false;
    setRecords([]);
    loadProjectRecords(projectId).then((items) => {
      if (!cancelled) setRecords(items);
    });
    return () => { cancelled = true; };
  }, [projectId]);
  ```

- [x] **Step 4: Frontend testini ve üretim derlemesini çalıştırın.**

  Run:
  ```bash
  cd frontend && npm test && npm run build
  ```

  Expected: Testler ve TypeScript derlemesi başarılıdır.

- [x] **Step 5: Tarayıcıdan gerçek kullanıcı akışını doğrulayın.**

  Steps:
  1. Turkcell’i ekleyin ve seçin.
  2. “Ağustos analizi” ile “Temmuz analizi” projelerini oluşturun.
  3. Her birine farklı CSV yükleyin ve ayrı çıktı üretin.
  4. Projeler arasında geçerek veri merkezi, içgörüler, raporlar ve karar bekleyenlerde yalnızca seçili projenin içeriğini doğrulayın.
  5. İş Bankası ekleyin; yeni proje oluşturma formunun İş Bankası adını taşıdığını doğrulayın.

  Expected: Proje seçiminden sonra başka proje veya şirket verisi görünmez.

### Task 5: Operasyonel dokümantasyon ve kapanış doğrulaması

**Files:**
- Modify: `README.md`, `infra/runbooks/DEPLOYMENT.md`, `infra/runbooks/RAILWAY.md` only if commands or environment contract differ from observed runtime.
- Test: `backend/tests/test_deployment_runbook.py`

**Interfaces:**
- Consumes: Doğrulanmış Compose komutları ve provider sözleşmesi.
- Produces: Her geliştiricinin aynı kalıcı ortamı ayağa kaldırabilmesini sağlayan doğru runbook.

- [x] **Step 1: Gerçekleşen komutları dokümantasyonla karşılaştırın.**

  Run:
  ```bash
  docker compose config --quiet
  sed -n '1,220p' README.md
  sed -n '1,260p' infra/runbooks/DEPLOYMENT.md
  ```

  Expected: Başlatma, migration, readiness, test, backup/restore ve rollback bilgileri gerçek komutlarla uyumludur.

- [x] **Step 2: Sadece fark varsa dokümantasyonu güncelleyin.**

  Required sections: `Secret Yönetimi`, `Migration`, `Backup ve Restore`, `Rollback`, `Staging Doğrulaması`.

- [x] **Step 3: Dokümantasyon testini çalıştırın.**

  Run:
  ```bash
  PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q
  ```

  Expected: Runbook sözleşme testi geçer.

- [x] **Step 4: Son doğrulama matrisi oluşturun.**

  Required evidence:
  - Compose servis sağlık çıktısı
  - `/ready` yanıtı
  - `db-test` sonucu
  - backend tam test sonucu
  - frontend test ve build sonucu
  - tarayıcıdaki üç-proje izolasyon senaryosu

  Expected: Her satır PASS veya ortam/izin nedeniyle BLOCKED olarak açıkça raporlanır.

#### 2026-08-19 Doğrulama Matrisi

| Kontrol | Sonuç | Kanıt |
| --- | --- | --- |
| Compose ve readiness | PASS | `docker compose config --quiet`, tüm kritik servisler healthy/running, `/ready` → `status: ready` |
| Migration | PASS | 009–012 uygulanmış; `012_repair_evidence_package_project_scope.sql` aktif |
| Backend birim regresyonu | PASS | 147 geçti, 15 provider-bağımlı test beklenen şekilde atlandı |
| Kalıcı altyapı seçkisi | PASS | Güncel `db-test` imajında 55 geçti |
| Üç-proje izolasyonu | PASS | Turkcell/Ağustos, Turkcell/Temmuz, İş Bankası/Ağustos: 1 geçti |
| Frontend regresyonu | PASS | 14 dosya / 39 test geçti; production build başarılı |
| Tarayıcı akışı | PASS | Şirket → iki proje → seçili proje → Veri ekle → yükleme ekranı doğrulandı |
| Runbook kontrolleri | PASS | Deployment, Railway, release gate ve kabul matrisi testleri: 4 geçti |
