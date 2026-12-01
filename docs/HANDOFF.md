# Truven — Çalışma Devri Notu

Güncel yerel kullanım için [LOCAL_USAGE.md](../infra/runbooks/LOCAL_USAGE.md), görev durumu için [PROGRESS.md](../PROGRESS.md), doğrulama sonuçları için [AUDIT.md](../AUDIT.md) kullanılır. Aşağıdaki kayıtlar tarihsel çalışma devrini anlatır; eski test sayıları ve komutları güncel doğrulama yerine geçmez.

Son güncelleme: 2026-08-21 (Europe/Istanbul)

## Şu anki durum

Uygulama localde Docker Compose ile çalışır durumdadır. Web arayüzü `http://127.0.0.1:5173/` adresinden Nginx üzerinden sunulur; API, worker, PostgreSQL, Redis ve MinIO servisleri aynı local stack içindedir.

Şirket → proje bağlamı uygulamanın temel sınırıdır. Veri setleri, analizler, içgörüler, raporlar ve inceleme kararları seçili projeye göre ayrılır.

## Bu turda tamamlananlar

### Veri analizi görünürlüğü

- Veri merkezi ekranına seçili veri seti için `Verileri analiz et` eylemi eklendi.
- Eylem, `Analiz ediliyor…`, `Analiz tamamlandı` ve hata/tekrar dene durumlarını gösterir.
- Analiz API yanıtı artık `state: COMPLETED` döner.
- Sayısal araç uygulanamazsa kullanıcıya bunun hata olmadığı, kaynak kapsam analizinin tamamlandığı açıklanır.

İlgili dosyalar:

- `frontend/src/features/review/DataHubReview.tsx`
- `frontend/src/features/projects/projectDatasetApi.ts`
- `backend/app/main.py`

### Sayısal olmayan kaynaklardan içgörü

- Sayısal metrik bulunmayan CSV/JSON/Excel/PDF/görsel-OCR kaynaklar artık 422 ile reddedilmez.
- Sistem `Nitel kaynak kapsam özeti` üretir. Kanıt yalnız kayıt sayısı, içerik bulunan alan sayısı ve dolu hücre kapsamıdır.
- Bu yol ticari sonuç, eğilim veya nedensellik uydurmaz.
- AI açıklama ve `Kanıta sor` akışları nitel kanıt paketiyle de çalışır; yalnız kanıt paketindeki sayılar kullanılabilir.

İlgili dosyalar:

- `backend/app/services/insights.py`
- `backend/app/ai/evidence.py`
- `backend/app/main.py`

### Kalıcı veri seti bağlantısı

Canlı testte bulunan ve giderilen hata: uygulama yeniden başladıktan sonra veri listesi/önizlemesi PostgreSQL ve MinIO’dan görünürken analiz/insight endpointleri yalnız geçici `DATASETS` belleğine baktığı için `Dataset not found in selected project` dönüyordu.

- `load_project_dataset(...)` eklendi.
- Önce geçici önbelleği kullanır; yoksa proje kapsamını PostgreSQL ile doğrular, ham/derive edilmiş kaynağı nesne depolamadan yükler ve tekrar ayrıştırır.
- Önizleme, proje bağlantısı, analiz ve proje içgörüsü bu yükleyiciyi kullanır.

İlgili dosya:

- `backend/app/main.py`

## Taze doğrulama kanıtı

2026-08-20 tarihinde aşağıdakiler başarıyla çalıştı:

```bash
PYTHONPATH=backend python3 -m pytest backend/tests -q
# 179 passed, 15 skipped

cd frontend && npm test -- --run && npm run build
# 15 test dosyası / 51 test passed; production build başarılı

docker compose --profile test run --build --rm db-test
# 60 passed
```

Canlı tarayıcı testleri:

1. Kalıcı sayısal veri setinde `Verileri analiz et` → `Analiz tamamlandı · 2 analiz adımı tamamlandı`.
2. `NVIDIA Arayüz Testi / Nitel kaynak UI testi` adlı sentetik projede iki satırlı metin CSV’si yüklendi.
3. Bu kaynakta analiz → `Kaynak kapsam analizi tamamlandı`.
4. İçgörü oluştur → `Nitel kaynak kapsam özeti` (`2 kayıt`, `2 alan`).
5. `AI ile açıkla` ve `Kanıta sor` çalıştı; tarayıcı konsolunda hata yoktu.

Geçici test CSV dosyası silindi. Sentetik test projesi ve üretilen kayıtlar local veritabanında inceleme amacıyla bırakıldı.

## İlerleme günlüğü

### 2026-08-20 — Kanıt raporu arayüzü (tamamlandı)

- Kullanıcı, rapor oluşturma arayüzünün uygulanmasına onay verdi.
- İnceleme: `POST /api/workspaces/{workspace_id}/projects/{project_id}/exports/evidence-pdf` endpointi ve proje-kapsamlı export listesi mevcut.
- Planlanan değişiklik: Raporlar ekranında seçili projenin doğrulanmış içgörüsünü seçip PDF kanıt raporu oluşturmak; oluşturma/hata durumunu göstermek ve sonucu aynı proje listesini yenileyerek göstermek.
- Bir sonraki kayıt: frontend red testinin sonucu, ardından minimal implementasyon ve taze doğrulama sonuçları eklenecek.
- Red test sonucu: rapor API testi ile Raporlar bileşeninde üç beklenen davranış başarısız oldu (PDF istemcisi, içgörü seçimi ve içgörü yok açıklaması henüz yoktu).
- Minimal frontend implementasyonu eklendi: proje-kapsamlı içgörü listesi, `evidence-pdf` istemcisi ve PDF oluşturma durumu. Doğrulama sonucu bir sonraki kayıtta eklenecek.
- Hedef frontend testleri: `reportApi.test.ts` ve `Reports.test.tsx` → 9/9 geçti.
- Tüm frontend testi ve production derlemesi: 15 test dosyası / 54 test geçti; Vite build başarılı.
- Canlı tarayıcı doğrulaması beklemede: 2026-08-20 tarihinde Docker daemon kapalıydı (`~/.docker/run/docker.sock` bulunamadı). Docker Desktop açıldıktan sonra `docker compose up -d --build web` ile yeni arayüzü başlatıp `Nitel kaynak UI testi` projesinde `Kanıt raporu oluştur` akışını deneyin.
- Docker Desktop daha sonra açıldı; `docker compose up -d` ile local stack tekrar sağlıklı başlatıldı. Web imajı ayrıca `docker compose build web` ve `docker compose up -d --force-recreate web` ile güncellendi.
- Canlı PDF rapor doğrulaması: `NVIDIA Arayüz Testi / Nitel kaynak UI testi` projesinde `Nitel kaynak kapsam özeti` seçildi. `Kanıt raporu oluştur` eylemi `Nitel kaynak UI testi kanıt raporu` adlı, `PDF · COMPLETED` kaydını yalnız bu proje listesine ekledi. `İndir` bağlantısı gerçek bir PDF indirme olayı başlattı; tarayıcı konsolunda hata yoktu.

### 2026-08-21 — Karar bekleyenler akışı denetimi (tamamlandı)

- Arayüz kontrolü: inceleme kuyruğu seçili `projectId` varsa yalnız `GET /workspaces/{workspace_id}/projects/{project_id}/reviews` endpointini çağırır. Onay, ret ve düzenleme eylemleri yalnız seçilmiş review kaydına uygulanır; işlemden sonra liste tekrar yüklenir.
- Hedef frontend doğrulaması: `reviewApi.test.ts` ve `DataHubReview.test.tsx` → **2 test dosyası / 13 test geçti**.
- API/iş akışı doğrulaması (çalışan Docker API konteyneri): proje bazlı bekleyen karar ayrışması, connection review onayıyla kanıt durumunun güncellenmesi ve karar verilmiş kaydın pending listesinden düşmesi → **3/3 geçti**.
- Tam review test modülü: **9 geçti, 2 PostgreSQL-odaklı test seçili dışı bırakıldı**. Karar akışında yeni bir uygulama hatası bulunmadı.

### 2026-08-21 — Regresyon düzeltmeleri (devam ediyor)

- Geniş API testi sırasında iki uygulama/test uyumsuzluğu bulundu ve düzeltildi:
  - PostgreSQL’de aynı an içinde yazılan analiz araç kayıtları UUID’ye göre farklı sırada dönebiliyordu. `PostgresToolRunRepository` artık `result_ref` içindeki plan sırasını kullanıyor; sonuçlar API’de deterministik sırada gelir.
  - Export liste endpointi doğrudan yeni bir repository örneği kuruyordu. Artık ortak `project_export_records(...)` seçicisinden geçerek kalıcı/geçici çalışma modunda aynı proje-kapsamı kuralını kullanır.
- Bu regresyonların hedef kapsamı güncel API imajında **39/39 geçti**.
- Tam pakette eski AI testlerinin, kalıcı veritabanı modunda geçersiz sahte `dataset_id` kullanması tespit edildi. Testler gerçek proje içe aktarmasıyla oluşturulan veri seti kimliklerine taşındı; bu üretim davranışını değiştirmedi, test akışını gerçek veri modeline uyarladı.
- AI açıklama, Kanıta sor ve NVIDIA sahte sağlayıcı akışı için güncellenen hedef testler: **5/5 geçti**.
- Tam paket yeniden çalıştırılırken iki eski import beklentisi daha güncellendi: kalıcı içe aktarma worker için önce `QUEUED` durumuna alınır ve veri seti kimliği ile ham sürüm kimliği ayrı kayıtlardır. Bunlar uygulama hatası değil, kalıcı/worker mimarisinden önceki test varsayımlarıydı.
- Deployment runbook denetimi de API runtime imajında frontend kaynak klasörünün bilerek bulunmadığını algılayacak şekilde güvenli olarak atlanır; kaynak checkout'ta aynı denetim çalışmaya devam eder.
- Tam backend paketi güncellenen haliyle hatasız olarak en az %37 noktasına ilerledi. Kalan testler dış LLM yapılandırmasını kullanabilecek uzun kontroller içerdiğinden gerçek kullanıcı NVIDIA anahtarıyla gereksiz istek göndermemek için, dış sağlayıcı içermeyen hedef akışlar ayrı testlerle denetlenmeye devam edilecek.
- Son local durum kontrolü: `api`, `postgres`, `redis` ve `minio` sağlıklı; `web` ve `worker` çalışıyor. `/health` → `200 {"status":"ok"}`.
- Son hedef frontend doğrulaması: Raporlar + Veri ve analiz + Karar bekleyenler testleri → **3 test dosyası / 18 test geçti**.
- Kaynak checkout'ta tam backend regresyon paketi: **179 geçti, 15 ortam-koşullu test atlandı**. İçe aktarma testleri hem bellek içi geliştirme hem de kalıcı worker modunun beklenen durum/kimlik farklarını açıkça doğrulayacak şekilde güncellendi.
- Kalıcı test paketi başlangıçta worker yeniden başlatma yolunda gerçek bir hata buldu: veritabanındaki iptal isteği, yeni worker'ın yerel setinde olmadığında `remove(...)` ile `KeyError` oluşabiliyordu. `DurableOrchestrator` güvenli `discard(...)` kullanacak şekilde düzeltildi.
- Düzeltme sonrası PostgreSQL/Redis/MinIO içeren kalıcı test paketi: **60/60 geçti**.
- Güncel kod local stack'e dağıtıldı: API sağlıklı, worker çalışıyor; `/health` tekrar **200** döndü.
- Frontend tam regresyon ve production derlemesi: **15 test dosyası / 54 test geçti**; TypeScript ve Vite production build başarılı.
- Son servis durumu: `api`, `postgres`, `redis`, `minio` sağlıklı; `web` ve `worker` çalışıyor.
- Canlı local arayüz denetimi (2026-08-21): `NVIDIA Arayüz Testi / Nitel kaynak UI testi` seçili bağlamında ana sayfa, veri ve analiz, içgörüler, raporlar ve karar ekranları doğrulandı. Nitel kaynakta `Verileri analiz et` eylemi `Analiz tamamlandı` durumuna ulaştı; aynı projede `Nitel kaynak kapsam özeti` ile tamamlanmış PDF kanıt raporu göründü. Karar ekranı doğru boş durumu gösterdi; tarayıcı konsolunda hata yoktu.
- Sonraki responsive denetimi sırasında local web konteynerinin kapalı olduğu tespit edildi; `docker compose up -d --build` ile API, worker ve web dahil local stack yeniden başlatıldı. `http://127.0.0.1:5173/` HTTP yanıtı doğrulandı. Mobil tarayıcı oturumu önceki bağlantı hatasından sonra yenilenemediği için görsel mobil denetim sonraki turda yeniden başlatılmalı; geçici viewport ayarı sıfırlandı.
- Local süreklilik denetimi (2026-08-21): `web`, `api`, `worker`, `postgres`, `redis` ve `minio` çalışır durumda; API, `/health` ve `/ready` üç ardışık kontrol dahil başarılı yanıt verdi. API/worker son günlüklerinde hata bulunmadı.
- Kalıcılık ve yeniden başlatma denetimi: PostgreSQL/Redis ile `test_workflow_durability.py` + `test_review_resume.py` → **24/24 geçti**. Bu testler worker yeniden başlatma sonrası kuyruk kurtarma, iptal checkpoint'i ve review devamlılığını kapsar.
- Dayanıklılık testinden sonra ana local stack tekrar erişim kontrolünden geçti: **local-continuity: ok**.

### 2026-08-21 — Aktif proje bağlamının görünürleştirilmesi (tamamlandı)

- Kullanıcının temel çalışma kuralı uygulama arayüzünde açıklaştırıldı: şirket üst bağlamdır; seçili proje aktif çalışma bağlamıdır. Ana sayfa, veri ve analiz, içgörüler, raporlar ve karar bekleyenler zaten `projectId` ile ayrı çağrılar yapar; yeni kalıcı bağlam alanı bunu her ekranda görünür hale getirir.
- Üst içerik alanına şirket adı ile seçili proje adını gösteren bir bağlam yüzeyi eklendi. Proje seçiliyken tüm içeriğin yalnız bu projeye ait olduğunu; proje seçilmemişken sonraki adımı açıklar.
- Şirket değiştirildiğinde veya seçili proje arşivlendiğinde eski proje bağlamı local storage'dan temizlenir. Böylece sayfa yenilenince önceki şirkete ait proje yanlışlıkla geri yüklenmez.
- Ana sayfadaki doğrulanmış içgörü boş durumu seçili proje adını kullanır; proje seçilmediyse gerekli sonraki adımı açıklar.
- `Kanıta soru sorun` alanı artık seçili proje ve seçili kaynak içgörüyü açıkça belirtir; başka şirket/proje verisinin kullanılmadığını söyler. Kaynak içgörü değiştirildiğinde önceki yanıt temizlenir; böylece eski kanıta ait yanıt yeni seçimle karışmaz.
- Doğrulama: hedef testler **11/11**, tam frontend regresyonu **15 test dosyası / 55 test** geçti; TypeScript + Vite production build başarılı.
- Local dağıtım ve canlı denetim: güncel web imajı çalıştırıldı; `web`, `api`, `worker`, PostgreSQL, Redis ve MinIO çalışıyor. `http://127.0.0.1:5173/` ve API `/health` başarılı yanıt verdi. Tarayıcıda `NVIDIA Arayüz Testi / Nitel kaynak UI testi` seçiliyken kalıcı bağlam metni göründü. İçgörüler ekranında Kanıta Sor alanı yalnız aynı projenin `Nitel kaynak kapsam özeti` içgörüsünü kaynak olarak sundu ve kapsam metni başka şirket/proje verisinin kullanılmadığını doğruladı.

### 2026-08-21 — Anlamlı içgörü motoru (aşama 1 tamamlandı)

- Kullanıcının canlı CSV'sinde (`500 kayıt`; satış, maliyet, net kâr, sipariş, bölge, kanal ve ürün alanları) motorun yalnız İngilizce sütun adlarını tanıdığı görüldü. Bu nedenle mevcut `Nitel kaynak kapsam özeti` sonucu iş içgörüsü değildi.
- `parse_numeric_value(...)` eklendi: Türkçe/uluslararası para ve yüzde biçimlerini güvenli ayrıştırır; tarih ve serbest metni metrik saymaz. Sütun profili artık değerlerin en az %85'i sayıysa metrik olarak işaretler.
- İçgörü üretimi Türkçe satış/kâr/maliyet/sipariş alanlarını önceliklendirir; toplam, ortalama ve uygun bölge/kanal/ürün kırılımındaki en yüksek katkıyı kanıt paketiyle üretir. Sayısal ölçüm yoksa kaynak sayımı yerine doğrulanabilir kategorik dağılım üretilir.
- Hedef doğrulama: yeni içgörü motoru + proje API testleri **29 geçti, 1 ortam koşullu test atlandı**. İkinci aşama, metriklerin arayüzde taranabilir sunumu ve çok-kaynaklı proje envanteridir.
- Arayüz tamamlandı: İçgörüler ekranındaki eylem artık `Bu veriden içgörü üret`; sonuç kartı toplam, kayıt başına ortalama, örneklem ve en yüksek katkı yapan kırılımı ayrı alanlarda gösteriyor. Kaynak profilini iş sonucu gibi sunan eski kopya kaldırıldı.
- Canlı API doğrulaması: `Turkcell / Ağustos ayı satış analizi` altındaki 500 satırlık CSV için `Satış performans özeti` üretildi. Kanıt paketi `satis_tl` için toplam `234.994.586`, ortalama `469.989,17`, en yüksek bölge katkısını ve `metric_breakdown.v2` hesap izini içeriyor. Sonuç yalnız ilgili proje/dataset kimliğiyle kaydedildi.
- Tam regresyon: backend **183 geçti, 15 ortam koşullu test atlandı**; frontend **15 test dosyası / 55 test geçti**; TypeScript + Vite production build başarılı. API ve web local Docker imajları güncel kodla yeniden başlatıldı.
- Açık sonraki aşama: kullanıcının iki görsel kaynağı, seçili CSV ile aynı proje altında değil; aynı isimli ayrı projede duruyor. Kapsam ihlal etmeden çok-kaynaklı analiz için kaynak envanteri ve kullanıcı tarafından seçilen/kopyalanan aynı-proje kaynakları akışı uygulanmalı.

### 2026-08-21 — Veri profiline göre içgörü seçimi (tamamlandı)

- Statik `toplam + ortalama + en yüksek kırılım` çıktısı, veri profiline göre aday seçen deterministik katmanla değiştirildi. Satış ve net kâr birlikte varsa `Kârlılık performansı`; yalnız risk oranı varsa ilgili risk görünümü; diğer sayısal verilerde katkı dağılımı; sayısal ölçüm yoksa kategorik dağılım seçilir.
- Her aday, kendi kanıt türünü ve araç sürümünü taşır (`profitability_breakdown.v1`, `rate_profile.v1`, `metric_breakdown.v2`, `categorical_distribution.v2`); AI yalnız seçilmiş kanıt paketini açıklar.
- Canlı doğrulama: kullanıcının 500 kayıtlı CSV'si yeniden çalıştırıldı ve motor artık `Kârlılık performansı` seçti. Sonuç toplam satış, net kâr, ağırlıklı marj ve en düşük marjlı bölgeyi yalnız seçili proje/dataset bağlamında hesapladı.
- Hedef test: profil-odaklı içgörü + şirket/proje API kapsamı **30 geçti, 1 ortam koşullu test atlandı**. Local API/web imajları güncellendi ve sağlıklı başladı.

### 2026-08-21 — Agent/sub-agent mimarisi için yeni yön (planlandı)

- Kullanıcı, sistemin sektör/alan adı ezberlerine veya sabit içgörü şablonlarına dayanmamasını; veri türüne göre AI agent ve sub-agent’ların analiz stratejisi kurmasını istedi.
- Mevcut durum: NVIDIA bağlantısı ve Insight/Ask agent’ı kanıt-odaklı AI çağrısı yapıyor; Data ve Analysis agent’ları ise henüz deterministic rol sözleşmeleri. Bu nedenle uygulama planı gerçek orchestrasyon katmanına genişletildi.
- Yeni plan: `docs/superpowers/plans/2026-08-21-agentic-analysis-orchestration.md`. Güvenlik sınırı korunur: AI planlar/açıklar, allowlist sub-agent’lar hesaplar, verifier doğrular; ham veri/PII ve serbest kod modele geçmez.

### 2026-08-21 — Aşamalı veri temizleme uygulama kuralı (planlandı)

- Kullanıcı, agentic veri temizleme/analiz dönüşümünün tek seferde yapılmamasını istedi. Her aşama dar kapsamda uygulanacak; hedef test, regresyon, local servis ve gerekli tarayıcı denetimi geçmeden sonraki aşamaya ilerlenmeyecek.
- Sıralı yürütme planı eklendi: `docs/superpowers/plans/2026-08-21-agentic-data-cleaning-execution.md`.
- İlk sıradaki çalışma Aşama 1’dir: aktif proje kaynak envanteri ve PII’siz güvenli profil sözleşmesi. Aşama 2–6, önceki aşama doğrulanmadan başlatılmayacak.

### 2026-08-21 — Agentic veri temizleme Aşama 1: kaynak envanteri (tamamlandı)

- Yeni proje-kapsamlı endpoint eklendi: `GET /api/workspaces/{workspace_id}/projects/{project_id}/source-inventory`. Her kaynak için yalnız güvenli yapısal özet döner: `TABLE` / `DOCUMENT` / `IMAGE`, hazırlık durumu, kayıt/sayfa/alan sayısı, kalite notu sayısı ve görsel için OCR güveni.
- Envanter API'si ham satırları, belge metnini veya OCR metnini dönmez. Bu, kaynak profilinin sonraki Data Understanding Agent aşamasına güvenli giriş olmasını sağlar; mevcut önizleme ekranı ise kullanıcı isterse ham kaynağı ayrı olarak göstermeye devam eder.
- Tablo kaynakları kayıt ve alan sayısıyla `Analize hazır`; belge/görsel kaynakları otomatik tabloya dönüştürülmez ve `İnceleme gerekli` olarak işaretlenir. Böylece düşük güvenli OCR veya belge metni sessizce analize karışmaz.
- Veri ve analiz ekranına seçili proje ile sınırlı kompakt `Kaynak envanteri` bölümü eklendi. CSV/XLSX/JSON kaynakları, belgeler ve görseller türüne özgü kısa açıklamayla gösterilir; proje dışı kaynaklar burada görünmez.
- Hedef backend doğrulaması: çok-biçimli import + şirket/proje sınırı testleri **27 geçti, 1 ortam-koşullu test atlandı**. Yeni test, ikinci projedeki kaynağın envantere girmediğini ve OCR metninin cevapta hiç bulunmadığını doğruluyor.
- Hedef frontend doğrulaması: API eşleme + Veri ve analiz bileşeni **2 dosya / 13 test geçti**. TypeScript/Vite production build başarılı.
- Local dağıtım: `docker compose up -d --build api web` tamamlandı; API sağlık kontrolü başarılı, web/API konteynerleri çalışıyor. Aşama 2 (deterministik temizleme çekirdeği) henüz başlatılmadı.

### 2026-08-21 — Agentic veri temizleme Aşama 2: temiz sürüm zinciri (tamamlandı)

- Ham `Dataset` nesnesini yerinde değiştiren eski `clean_dataset(...)` davranışı düzeltildi. Temizleme artık ayrı bir kopya üretir; ham satırlar, ham sürüm ve kaynak artefakt değişmeden kalır.
- Mevcut güvenli kurallar temiz sürüme taşındı: yinelenen kayıtların çıkarılması ve metrik alanlardaki Türkçe/uluslararası para-yüzde biçimlerinin hesaplanabilir standart metne çevrilmesi. Her otomatik dönüşüm `reason_code` ile (`DUPLICATE_RECORD`, `METRIC_NORMALIZED`) kaydedilir.
- Seçili proje/dataset için `cleaning-summary` API'si eklendi. Arayüzde Temizlenmiş veri sekmesi gerçek ham/temiz kayıt sayısını, Değişiklikler sekmesi ise yalnız kaydedilmiş dönüşümleri gösterir; temiz sürüm henüz yoksa açık bekleme durumu sunar.
- Hedef test: import worker, temiz sürüm lineage ve şirket/proje API kapsamı **36 geçti, 5 ortam-koşullu test atlandı**. Yeni test, para biçiminin temiz sürümde normalize edildiğini ve ham kaynak değerinin korunmaya devam ettiğini doğrular.
- Frontend hedef testleri **13 geçti**; TypeScript/Vite build başarılı. API, web ve worker güncel kodla Docker'da yeniden başlatıldı; API sağlık kontrolü başarılı.
- Tamamlanan güvenli ek kurallar: baştaki/sondaki boşluklar standartlaştırılır; boş/eksik değerler uydurulmaz ve boş olarak kalır; açık tarih alanları yaygın TR/uluslararası biçimlerden ISO `YYYY-MM-DD` biçimine alınır. Her biri ayrı neden koduyla günlüğe girer (`WHITESPACE_NORMALIZED`, `DATE_NORMALIZED`).
- Worker, kalıcı `parse_metadata` içine ham/temiz kayıt sayılarını ve dönüşüm listesini de kaydeder. `cleaning-summary` API'si bu günlüğü okur; eski kaynaklarda metadata yoksa kayıt sayısı farkından güvenli duplicate fallback'i üretir.
- Son doğrulama: import worker, sürüm lineage, proje kapsamı ve çok-biçimli kaynak testleri **39 geçti, 5 ortam-koşullu test atlandı**. Frontend hedef testleri **13 geçti**; production build başarılı. API/web/worker local Docker’da yeniden dağıtıldı ve API health **200**.
- Alan adlarını otomatik değiştirmek, kaynak anlamını ve downstream analizi etkileyebileceği için bu aşamada bilinçli olarak yapılmadı. Bu işlem Aşama 3–4'te Data Understanding Agent önerisi ve kullanıcı onayı ile ele alınacak; böylece kullanıcı verisi sessizce yeniden adlandırılmayacak.

### 2026-08-21 — Agentic veri temizleme Aşama 3: Data Understanding Agent (devam ediyor)

- PII'siz `safe_profile` sözleşmesi eklendi: yalnız kayıt sayısı, alan adı, gözlenen tür, eksik sayısı ve PII risk işareti içerir. Ham satır, hücre değeri, OCR/PDF metni bu sözleşmeye dahil edilmez.
- `POST /api/workspaces/{workspace_id}/projects/{project_id}/datasets/{dataset_id}/data-understanding` endpointi, yalnız seçili proje/dataset'i yükleyerek alanların `identifier`, `metric`, `date`, `category` veya `text` olma önerisini döner.
- NVIDIA yapılandırılmışsa Agent bu güvenli profilden JSON önerisi üretir; çıktı yalnız mevcut alan adlarını kullanmak, izinli türlerden birini seçmek ve 0–100 güven açıklaması taşımak zorundadır. Geçersiz AI çıktısı fail-closed reddedilir ve deterministik fallback kullanılır.
- Hedef test: fallback'in ham değer sızdırmadığı ve şema dışı AI alanını reddettiği doğrulandı; ilgili import/proje testleriyle **35 geçti, 1 ortam-koşullu test atlandı**.
- Açık iş: Agent sonucunu Veri ve analiz ekranında çağrılabilir/görülebilir yapmak, ardından gerçek/fake NVIDIA ile endpoint + UI uçtan uca doğrulamak.
- Veri ve analiz ekranına seçili veri setine bağlı `Alanları anla` eylemi ve sonuç paneli eklendi. Panel alan adı, önerilen anlam, güven, neden ve PII koruma bilgisini gösterir; model yoksa bunu açıkça `Güvenli fallback` olarak etiketler.
- Hedef doğrulama: Data Understanding servis testleri **2/2**, frontend API/Veri ve analiz hedef testleri **13/13** geçti; TypeScript/Vite production build başarılı. Local Docker dağıtımı ve gerçek/fake NVIDIA uçtan uca kontrolü bir sonraki kayıt öncesinde yapılacak.
- Fake sağlayıcıyla geçerli şemalı AI yanıtının `COMPLETED` olarak kabul edildiği; şema dışı yanıtın reddedildiği; LLM'siz çalışma modunun `Güvenli fallback`e düştüğü doğrulandı (**3/3 backend testi**). Gerçek NVIDIA çağrısı bu denetimde bilinçli olarak tetiklenmedi; kullanıcı kotası gereksiz tüketilmedi.
- API, web ve worker güncel kodla local Docker ortamına dağıtıldı; API health **200** ve üç servis çalışır durumda. Aşama 3 tamamlandı; bir sonraki aşama kullanıcı onaylı temizleme planı ve düşük güvenli öneriler için inceleme akışıdır.

### 2026-08-22 — Agentic veri temizleme Aşama 4: temizlik planı (devam ediyor)

- Seçili proje/dataset için `POST .../cleaning-plan` endpointi eklendi. Plan, Data Understanding sonucunu kullanır; ancak hiçbir veri dönüşümü yapmaz.
- Düşük riskli tarih/metrik normalizasyonları öneri olarak işaretlenir. PII riskli veya düşük güvenli alan yorumları `approval_required` ile `READY_FOR_REVIEW` durumuna düşer; otomatik uygulanmaz.
- Hedef test: planın PII ve belirsiz alanlar için onay istediği, tarih önerisini düşük riskli tuttuğu doğrulandı. Cleaning plan + Data Understanding testleri **4/4 geçti**.
- Açık iş: planı Veri ve analiz ekranında önizleme olarak göstermek; onay gerektiren adımları proje-kapsamlı İnceleme kuyruğuna kalıcı review kaydı olarak göndermek. Bu tamamlanmadan Aşama 5'e geçilmeyecek.
- Veri ve analiz ekranına `Temizleme planı` eylemi ve önizleme paneli eklendi. Her adımın ilgili alanı, işlemi, risk durumu ve gerekçesi görünür; `İnceleme gerekli` durumu ham verinin değişmediğini açıklar.
- Hedef doğrulama: frontend hedef testleri **13/13**, TypeScript/Vite production build başarılı; cleaning plan + Data Understanding backend testleri **4/4 geçti**.
- Açık iş: approval-required plan adımlarını kalıcı review öğesine dönüştürüp onay/red kararını uygulama zincirine bağlamak. Bu, Aşama 4'ün son alt işidir.

### 2026-08-22 — Agentic veri temizleme Aşama 5: OCR/PDF tablo doğrulaması (devam ediyor)

- Görsel/PDF kaynaklar otomatik eşleştirmeden çıkarıldı. Tutarlı ayraçlı OCR/PDF satırları yalnız `REVIEW_REQUIRED` tablo adayı olarak işaretlenir.
- OCR adapter artık satır yapısını korur; bounded tablo taslağı en fazla ilk 20 satırı gösterir. Tablo yapısı olmayan metin kesin olarak reddedilir.
- Tablo adayı ve taslağı proje-kapsamlı review kaydına eklenir; İnceleme kuyruğu aday sütunları/örnek satır sayısını gösterir. Onay öncesinde yeni dataset veya birleşim oluşmaz.
- Doğrulama: OCR parser, tablo taslağı, çok-formatlı/proje kapsamı ve review UI hedef testleri geçti; frontend build başarılı.
- Sıradaki iş: APPROVE kararı yalnız `:table-candidate` review kaydında türetilmiş dataset + ayrı sürüm/lineage üretecek; REJECT hiçbir artefakt üretmeyecek. Bu henüz uygulanmadı.
- `:table-candidate` review kaydı APPROVE edilirse taslak UTF-8 CSV artefaktına dönüştürülür; yalnız ilgili proje altında yeni `doğrulanmış tablo` dataset'i ve ayrı ham sürüm kaydedilir. Kaynak görsel/PDF değiştirilmez; REJECT yeni artefakt oluşturmaz. Hedef saf artefakt/tablo testleri **6/6 geçti**.
- Local Docker dağıtımı sonrası türetilmiş tablo, çok-formatlı import, şirket/proje izolasyonu kapsamındaki regresyonlar **34 geçti, 1 ortam-koşullu test atlandı**. Aşama 5 tamamlandı; Aşama 6 uçtan uca agentic analiz/kabul denetimine geçildi.

### 2026-08-22 — Aşama 6: uçtan uca kabul ve tam regresyon (tamamlandı)

- Proje-kapsamlı veri → analiz → içgörü → rapor → Kanıta Sor → karar akışları hedef backend/frontend paketleriyle doğrulandı. AI testi gerçek NVIDIA çağrısını zorlamaz; şema geçerliliği, fail-closed davranış ve güvenli fallback'i kapsar.
- Tam backend regresyon: **199 geçti, 15 ortam-koşullu test atlandı**.
- Tam frontend regresyon: **15 test dosyası / 58 test geçti**; TypeScript ve Vite production build başarılı.
- Tam frontend koşusunda bulunan tek uyumsuzluk düzeltildi: veri merkezi yenileme testi, eklenen proje-kapsamlı kaynak envanteri ve temizleme özeti isteklerini mock'lamıyordu. Test güncel API sözleşmesine uyarlandı; üretim davranışı değiştirilmedi.
- Local süreklilik: API `/health` başarılı, local web `HTTP 200`; API/web/worker güncel Docker imajlarıyla çalışır durumda.
- Aşamalı veri temizleme planındaki Aşama 1–6 tamamlandı. Sonraki çalışma yeni ürün ihtiyacına göre ele alınmalı; mevcut akışta düşük güvenli OCR/PDF kaynaklar hiçbir zaman otomatik tabloya veya birleşime dönüşmez.

### 2026-08-22 — Canlı uçtan uca kabul denetimi ve AI kanıt düzeltmesi (tamamlandı)

- Local Docker servisleri denetlendi: API `/health` başarılı, web `HTTP 200`, PostgreSQL/Redis/MinIO sağlıklı. Arayüz gerçek browser akışıyla açıldı.
- Şirket `NVIDIA Arayüz Testi` altında `Nitel kaynak UI testi`nden `Ekim AI arayüz analizi`ne geçiş yapıldı. Ana sayfa doğrulanmış içgörüsü, Veri ve analiz dataset'i, İçgörüler, Raporlar ve Karar bekleyenler ekranlarının tamamının yalnız Ekim projesi bağlamını gösterdiği canlı olarak doğrulandı.
- Veri ve analiz ekranında `live-nvidia-smoke` veri seti için `Verileri analiz et` eylemi çalıştırıldı; arayüz `Analiz tamamlandı — 2 analiz adımı tamamlandı` durumunu gösterdi. Raporlar ekranında Ekim kapsamındaki clean CSV raporu, Karar bekleyenlerde de Ekim için boş durum doğrulandı.
- `Kanıta soru sorun` akışı gerçek NVIDIA sağlayıcısıyla denetlendi. İlk deneme modelin sınırlılık alanını string vermesi ve kanıtta görünür güven puanının sayı allowlist'inde olmaması nedeniyle fail-closed reddedildi. Doğrulama katmanı güvenliği gevşetmeden düzeltildi: tek string sınırlılık güvenli listeye normalize edilir; Türkçe virgüllü sayılar kanıttaki eşdeğer noktalı sayı ile eşleştirilir; kanıt paketinin prompt'ta açıkça bulunan sayıları (güven puanı dahil) allowlist'e alınır. Kanıt dışı sayı, PII ve nedensellik iddiası hâlâ reddedilir.
- Son canlı denemede `Bu bulgunun veri kapsamı nedir?` sorusu Ekim projesinin seçili `sales için doğrulanmış özet` kanıtından başarıyla yanıtlandı; 10 kayıt, veri sürümü, sınırlılık ve sonraki kontrol sunuldu. Başka proje/şirket verisi kullanılmadı.
- AI arayüz geri bildirimleri de düzeltildi: yapılandırma eksikliği, geçici sağlayıcı erişim sorunu, kanıt dışı sayı, nedensellik ve PII reddi kullanıcıya doğru ve ayrışmış mesajla gösterilir.
- Son regresyon: backend **201 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 58 test geçti**; TypeScript/Vite production build başarılı. Güncel API/web Docker imajları localde yeniden dağıtıldı.

### 2026-08-22 — Manuel demo şirket/proje doğrulaması (tamamlandı)

- Kullanıcının görsel kontrolü için local uygulama üzerinden `Eylül Demo Teknoloji` şirketi ve altında `Eylül 2026 satış analizi` projesi oluşturuldu.
- `tmp/eylul_2026_satis_demo.csv` adlı PII içermeyen 15 satırlık satış/bölge/kanal/kategori test verisi, arayüzdeki dosya seçme akışıyla yüklendi. Kaynak envanteri bunu `Tablo · 15 kayıt · 7 alan · Analize hazır` olarak sınıflandırdı.
- `Verileri analiz et` eylemi başarıyla tamamlandı (5 analiz adımı). Ardından içgörü üretildi: gelir toplamı **1.685.500**, kayıt başına ortalama **112.366,67**, en yüksek bölgesel katkı **Marmara / 532.000 / %31,56**. İçgörü ve Kanıta Sor bölümü, Eylül projesi kapsamıyla görünür bırakıldı.

### 2026-08-22 — Kanıta Sor: sade kullanıcı dili (tamamlandı)

- Kullanıcı geri bildirimiyle AI yanıtları sadeleştirildi. NVIDIA istemi artık teknik veri sürümü/araç/metodoloji terimlerini yasaklıyor; kullanıcı sayısal değer istemedikçe sayı kullanmıyor; kısa yanıt, tek sınırlılık ve tek uygulanabilir sonraki adım istiyor.
- AI sağlayıcısına gönderilen kanıt paketinden teknik dataset sürümü ve tool kimliği çıkarıldı. Bu bilgiler kanıt izi ekranında korunur fakat iş kullanıcısına yönelik yanıta taşınmaz.
- Arayüzde AI yanıtları önce `Önerilen adım`, ardından `Kısa cevap` olarak sunulur; eski/uzun detaylar kapalı `Ayrıntıları göster` alanına alındı. Böylece karar önerisi ilk bakışta görünür, kanıt ayrıntısı kaybolmaz.
- Canlı demo denemesi: `Benim ne yapmam lazım?` sorusuna `Marmara bölgesindeki gelir kaynağını ayrıntılı olarak incele` önerisi ve iki kısa cümlelik yanıt döndü.
- Doğrulama: ilgili backend testleri **7 geçti**; frontend **58 test geçti**; TypeScript/Vite build başarılı. API ve web local Docker’da güncel kodla yeniden dağıtıldı.

### 2026-08-22 — Kanıta Sor: öğretici yanıt yapısı (tamamlandı)

- AI yanıt sözleşmesi kullanıcıyı veri analizinde başlangıç seviyesinde kabul edecek şekilde genişletildi. Yeni cevaplar `Ne gördük?`, `Bunu neden söylüyoruz?`, `Ne yapmalısınız?`, `Neden?` ve isteğe bağlı dikkat notu bilgisini ayrı alanlarda üretir.
- Sade yanıt istemi teknik terim, veri sürümü ve araç bilgilerini yasaklamaya devam eder; ancak artık önerinin gerekçesini de doğal, kanıta dayalı bir cümleyle açıklar. Böylece kullanıcı öneriyi ezbere değil, hangi gözlemden çıktığını anlayarak alır.
- Arayüzde eylem önerisi ilk sırada, önerinin nedeni hemen altında; bulgu ve kanıt gerekçesi ayrı okunabilir bölümlerde gösterilir. Eski kayıtlar için güvenli fallback metni korunur.
- Tam regresyon: backend **202 geçti, 15 ortam-koşullu test atlandı**; frontend **58 test geçti**; production build başarılı. API/web local Docker’da yeniden dağıtıldı.

### 2026-08-22 — Veri kalitesi: başlangıç seviyesi için anlaşılır kontrol ve geçmiş (tamamlandı)

- Veri kalite denetimi artık yalnız eksik ve yinelenen kayıtları değil, sayısal olması beklenen alandaki okunamayan değerleri ve aynı alandaki olağandışı değerleri de bulur. Bu tespitler kaynak veriyi değiştirmez; kullanıcı incelemeden hiçbir değer silinmez veya düzeltilmez.
- Veri ve analiz ekranındaki kalite alanı teknik kodları (`DUPLICATE_RECORD` vb.) göstermeyi bıraktı. Bunun yerine `Tekrarlanan kayıt`, `Eksik bilgi`, `Beklenmeyen değer` ve `Alışılmadık değer` başlıkları; neden önemli olduğu ve etkilenmiş satır/alan bilgisiyle görünür. Karar gereken kayıtlarda eylem `İncele ve karar ver` olarak açıkça adlandırıldı.
- `Değişiklikler` sekmesi kullanıcı diliyle `Veride neler değişti?` geçmişine dönüştürüldü. Tekrar çıkarma, sayı/tarih yazımını eşitleme ve gereksiz boşluk temizliği; kaç kaydın neden etkilendiğini anlatır. Orijinal dosyanın korunduğu da her zaman belirtilir.
- Doğrulama: yeni kalite kontrol testleri ve ilgili import testleri **10 geçti**; tam backend regresyon **204 geçti, 15 ortam-koşullu test atlandı**. Veri merkezi hedef frontend testleri **13 geçti**; TypeScript/Vite production build başarılı.
- Local dağıtım: API ve web güncel Docker imajlarıyla yeniden başlatıldı; API health **200** döndü. Arayüz ana akışı açıldı ve tarayıcı konsolunda hata görülmedi.
- Sonraki ürün aşaması: veri yüklenir yüklenmez açıklayıcı başlangıç içgörüleri ve kullanıcıya özel soru/analiz önerileri. Bu aşama henüz başlatılmadı.

### 2026-08-22 — Çok kaynaklı tabloya dönüştürme: planlama (tamamlandı)

- Kullanıcı ihtiyacı doğrultusunda CSV/XLSX/JSON, PDF ve görsel kaynakların yalnız OCR/metin önizlemesi değil, doğrulanabilir sütunlu tablo çıktısı vermesi için aşamalı plan oluşturuldu: `docs/superpowers/plans/2026-08-22-multisource-tabularization.md`.
- Temel ürün kararı: farklı yapıları körlemesine tek tabloda birleştirmek yerine, her kaynağı önce izlenebilir ayrı tabloya dönüştürmek; tek Excel proje paketi içinde sekmeler halinde vermek ve yalnız güçlü/insan onaylı ilişkilerden yeni birleşik tablo üretmek. Bu, yanlış eşleşme ve yanıltıcı içgörü riskini önler.
- Sıradaki uygulama işi: Aşama 1 ortak `ExtractedTableCandidate` sözleşmesi ve proje-kapsamlı API testi. Sonraki aşamalara ancak bu temel doğrulanınca geçilecek.
- Aşama 1 uygulandı: `extracted_table` servisi, sütunlu kaynakları doğrudan tablo; PDF/görsel kaynakları ise aynı sözleşmede `REVIEW_REQUIRED` tablo adayı olarak döndürüyor. Sözleşme tablo sütunları, sınırlı satır önizlemesi, kaynak türü, yerel çıkarım yöntemi ve varsa OCR güvenini taşır. Kaynak envanteri bu ortak servisi kullanır.
- Doğrulama: yeni sözleşme, mevcut tablo doğrulama ve çok-biçimli uçtan uca hedef testleri **9 geçti**; tam backend regresyon **206 geçti, 15 ortam-koşullu test atlandı**. Aşama 2 (görsel yerleşiminden satır/sütun çıkarma) henüz başlatılmadı.
- Local dağıtım: API güncel kodla yeniden oluşturuldu; servis sağlık uç noktası **200** döndü.

### 2026-08-22 — Agentic ana veri ve analiz entegrasyon ana planı (hazır)

- Kullanıcının isteğiyle, AI'ın veri çıkarma, ana tablo planlama, temizleme önerisi, analiz planlama, içgörü, grafik ve raporlamada aktif rol alacağı; araçların ise her hesaplama/dönüşümü denetlenebilir biçimde uygulayacağı ana plan oluşturuldu: `docs/superpowers/plans/2026-08-22-agentic-master-data-integration.md`.
- Plan 0–8 aşamasına bölünür; her aşama backend/veritabanı/API/UI/test/local Docker kapısından geçmeden sonraki aşama başlatılmaz.
- İlk uygulama sırası: Aşama 0 regresyon tabanı, sonra Aşama 1 tablo adayı API/UI bağlantısı. Mevcut AI kanıt güvenlik sınırları korunur.
- Aşama 0 tamamlandı: tam backend regresyon **206 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 59 test geçti**; production build başarılı. Local API health ve web erişimi **200**; API, worker, PostgreSQL, Redis, MinIO servisleri sağlıklı. Aşama 1 başlatıldı.
- Aşama 1 tamamlandı: kaynak envanterindeki PDF/JPG tablo adayları için `Tablo önizlemesini gör` ve `İncelemeye gönder` eylemleri gerçek proje-kapsamlı API uçlarına bağlandı. Önizleme kullanıcıya sütunları ve örnek satırları gösterir; incelemeye gönderme, onay gelmeden adayın ana veriye eklenmeyeceğini açıklar. Hedef API/UI testleri **15 geçti**, tam backend regresyon **206 geçti/15 atlandı**, tam frontend **59 geçti**, build başarılı. Sıradaki Aşama 2: OCR yerleşiminden gerçek satır/sütun çıkarma.
- Aşama 2.1 tamamlandı: görsel OCR adapter'ı artık kelime konumlarını kullanarak belirgin yatay boşlukları tablo hücresi ayracı olarak korur. Düzenli görsel satırları `Ürün → Tutar` gibi gerçek sütun önizlemesine dönüşebilir; normal paragraf satırları tek metin olarak kalır. Yeni parser testi ve tablo sözleşme hedefleri geçti; tam backend regresyon **207 geçti/15 atlandı**, frontend **59 geçti**, build başarılı. API local Docker'da yeniden dağıtıldı ve health **200**. Aşama 2'nin PDF tablo blokları alt işi henüz başlanmadı.
- Aşama 2.2 tamamlandı: PDF/OCR metnindeki birbirinden bağımsız, tutarlı tablo blokları ayrı adaylar olarak tespit edilir; aradaki açıklama/not metni veya farklı sütun yapısı tabloları tek geniş tabloda birleştirmez. Ortak tablo adayı sözleşmesi aday sayısını taşır; mevcut UI/API ilk güvenli önizlemeyi korur. Hedef testler geçti; tam backend regresyon **208 geçti/15 atlandı**, frontend **59 geçti**, production build başarılı. Sıradaki iş: birden fazla adayın kullanıcı tarafından seçilmesi ve onaylanan adayın ayrı proje dataset sürümüne dönüşmesi.
- Local dağıtım: API güncel PDF tablo blokları koduyla yeniden dağıtıldı; health **200**.
- Aşama 2.3 tamamlandı: Bir PDF/OCR kaynağında birden fazla tablo adayı varsa kullanıcı `Tablo 1`, `Tablo 2` seçimiyle hangi önizlemeyi inceleyeceğini belirler. Seçilen adayın sıra numarası API/review kaydında korunur; yalnız o adayın satırları onay akışına gider. Hedef testler/build, tam backend regresyon **208 geçti/15 atlandı** ve frontend **59 geçti**. Sıradaki iş: seçilen adayın onaylandığında kullanıcı-dostu isimle veri setine dönüşmesi ve Ana Veri planına geçiş.
- Aşama 2 tamamlandı: Onaylanan tablo artık teknik kimlik yerine kaynak adı ve seçilen sıra ile oluşturulur; örneğin `kampanya raporu · tablo 2 (doğrulandı)`. Bu yeni dataset yalnız aynı projede görünür; kaynak PDF/JPG değişmez. Odaklı review/derived-table testleri geçti; tam backend regresyon **209 geçti/15 atlandı**, frontend **59 geçti**, build başarılı. Sıradaki Aşama 3: AI destekli tek ana veri planı.
- Local dağıtım: API Aşama 2 tamamlanmış kodla yeniden dağıtıldı; health **200**.

### 2026-08-23 — Agentic ana veri Aşama 3.1: güvenli planlayıcı (tamamlandı)

- `MasterDatasetPlanningService`, aktif proje içindeki tablo kaynaklarını kullanarak ana çalışma tablosu ve olası sütun zenginleştirmeleri için plan üretir. Bu işlem **yalnız öneridir**: hiçbir satırı birleştirmez, kaynak dosyayı değiştirmez ve yeni veri sürümü oluşturmaz.
- NVIDIA modeline yalnız dataset adı, satır sayısı ve PII'siz sütun profili gönderilir; ham satır/değerler ve e-posta/telefon gibi PII alanları dışarı çıkmaz. Modelin proje dışı dataset, olmayan sütun veya PII alanı önermesi validator tarafından reddedilir ve güvenli deterministik plana dönülür.
- Deterministik plan, anahtar uyumu/örtüşme/cardinality ölçümünü mevcut bağlantı aracıyla yapar. Teknik eşleşme güçlü olsa bile kullanıcı onayı olmadan uygulanamayacağı kısa açıklamada belirtilir.
- Yeni proje-kapsamlı API: `POST /api/workspaces/{workspace_id}/projects/{project_id}/master-dataset-plan`. Bu uç henüz yalnız plan döndürür; UI/onay/yürütme Aşama 3.2–3.3'te eklenecek.
- Doğrulama: planlayıcı odak testleri **4/4 geçti** (PII/ham değer sızıntısı, güvenli fallback, geçerli/geçersiz AI planı). Tam backend regresyon **213 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 59 test geçti**; TypeScript/Vite production build başarılı.
- Sıradaki iş: Aşama 3.2 — Veri ve analiz ekranında planı basit dille göstermek ve kullanıcının hangi kaynak/sütunların ekleneceğini onaylamasına imkan vermek. Onaylı gerçek birleştirme henüz yapılmamalı.
- Local dağıtım: API Aşama 3.1 koduyla yeniden oluşturuldu; başlangıçtan sonra `/health` **200** döndü.

### 2026-08-23 — Agentic ana veri Aşama 3.2: planın kullanıcıya açıklanması (tamamlandı)

- Veri ve analiz ekranına `Ana veri planı` eylemi eklendi. Kullanıcı planı istediğinde yalnız aktif projenin API sonucu gösterilir: önerilen başlangıç tablosu, her satırın neyi temsil ettiği ve diğer tablolardan eklenebilecek alanlar açıklanır.
- Panel başlangıç seviyesindeki kullanıcılar için sadeleştirildi. Teknik ilişki sonucu varsa kapsam yüzdesi ve `bire bir` / `birden çoğa` ifadesi görünür; en alttaki açık not, bu aşamada hiçbir tablonun birleştirilmediğini ve hiçbir verinin değiştirilmediğini belirtir.
- Boş, yükleme, hata ve fallback durumları ayrı ele alındı. Uygun tablo yoksa kullanıcıya önce doğrulanmış CSV/Excel ya da OCR/PDF tablosu eklemesi söylenir; hata durumunda verinin korunmuş olduğu yazılır.
- Doğrulama: frontend **15 dosya / 60 test geçti**; TypeScript/Vite production build başarılı. Planlayıcı hedef testleri **4/4**, tam backend regresyon **213 geçti, 15 ortam-koşullu test atlandı**. Local Docker API/web yeniden oluşturuldu; API `/health` ve web **HTTP 200**. Tarayıcı smoke denetiminde konsol hata/uyarısı görülmedi.
- Sıradaki iş: Aşama 3.3 — kullanıcı onayıyla planı uygulamak, her birleşim için kapsama/cardinality riskini tekrar doğrulamak ve sonuçta ayrı, izlenebilir bir ana veri sürümü üretmek. Bu yürütme henüz eklenmedi.

### 2026-08-23 — Agentic ana veri Aşama 3.3: onaylı ve izlenebilir birleştirme (tamamlandı)

- `Birleştirme onayına gönder` eylemi, kullanıcıya gösterilen planı proje-kapsamlı İnceleme kuyruğuna taşır. Plan kuyrukta beklerken henüz hiçbir dataset oluşturulmaz.
- Onay sırasında plan tekrar doğrulanır. Anahtarlar yeniden ölçülür; yalnız yeterli kapsamlı, tür uyumlu **bire-bir** eşleşme ana veriye eklenebilir. Birden çoğa ilişki, zayıf kapsama, değişmiş anahtar veya sütun adı çakışması fail-closed reddedilir.
- Başarılı onay, `ana veri (onaylandı)` adlı yeni CSV dataset'i ve ayrı ham sürümü üretir. Kaynak datasetler/sürümler değişmez. Lineage; ana kaynak, eklenen alanlar, eşleşen satır sayısı, kapsama, cardinality ve ölçüm açıklamasını taşır.
- Doğrulama: materializasyon, kaynak değişmezliği, satır çoğalması reddi ve proje-kapsamlı review endpoint testleri **7/7 geçti**. Tam backend regresyon **216 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 60 test geçti**; TypeScript/Vite production build başarılı. Local Docker API/web yeniden oluşturuldu; API `/health` ve web **HTTP 200**.
- Aşama 3 geçiş kapısı güvenli birleştirme yönünden tamamlandı. Sıradaki iş: Aşama 4 — bu ana veride AI destekli kalite/temizleme önerilerini sürüm geçmişi ve kullanıcı onayıyla uygulamak.

### 2026-08-23 — Ana veri temizleme Aşama 4.1: kalıcı sürüm ve geçmiş (tamamlandı)

- Onaylanan `:cleaning-plan` review kaydı artık gerçekten uygulanır: seçili proje dataset'i ham kaynak korunarak temizlenir ve yeni `cleaning.v1` sürümü oluşturulur. Bu, onaylı ana veri datasetleri için de çalışır.
- Her temiz sürümün satır sayısı, gerçek dönüşümleri (ör. yinelenen kayıt çıkarma, sayı/tarih/boşluk standardizasyonu) ve onaylanan plan adımları mevcut `transformations` tablosunda kalıcı olarak saklanır. `cleaning-summary` bu geçmişi öncelikli olarak okur; eski import sürümleri için mevcut metadata fallback'i korunur.
- Temizleme yürütücüsü yalnız izinli alan/işlemleri kabul eder; kaynak tabloyu değiştirmez. Geçersiz alan veya işlem fail-closed reddedilir. Yetersiz kayıtta mevcut güvenli durdurma kuralı aynen korunur.
- Doğrulama: temiz çıktı/geçmiş/kaynak değişmezliği ve geçersiz plan testleri **2/2**, ilgili temizleme plan testleri **2/2 geçti**. Tam backend regresyon **218 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 60 test geçti**; production build başarılı. Local API yeniden oluşturuldu; başlangıç sonrası `/health` **200** döndü.
- Sıradaki iş: Aşama 4.2 — düşük riskli planları da kullanıcıya açık bir `Temizlenmiş sürüm oluştur` eylemiyle çalıştırmak ve değişiklik geçmişini ana veri bağlamında daha görünür kılmak.

### 2026-08-23 — Ana veri temizleme Aşama 4.2: açık düşük-risk eylemi (tamamlandı)

- Veri ve analiz ekranındaki düşük riskli `Temizleme planı` artık kendiliğinden çalışmaz. Kullanıcının açıkça `Temizlenmiş sürüm oluştur` eylemini seçmesi gerekir; işlem bittiğinde kaynak dosyanın korunmuş olduğu ve temiz sürümün oluştuğu belirtilir.
- Yeni proje-kapsamlı API, yalnız `READY` durumundaki planı uygular. Plan inceleme gerektiriyorsa fail-closed `409` döner ve kullanıcı İnceleme kuyruğuna yönlendirilir. Böylece PII, düşük güven veya anlamı belirsiz alanlar istemsiz dönüşemez.
- Oluşturma sonucu varsa Veri ve analiz ekranındaki temiz sürüm/değişiklik görünümünü anında günceller; aynı plan yeniden istenirse mevcut temiz sürüm güvenle tekrar kullanılır.
- Doğrulama: ilgili backend testleri **4/4 geçti**; tam backend regresyon **218 geçti, 15 ortam-koşullu test atlandı**; frontend **15 dosya / 61 test geçti**; TypeScript/Vite production build başarılı. Local Docker API/web yeniden oluşturuldu; API `/health` ve web **HTTP 200**.
- Sıradaki iş: Aşama 4.3 — temizleme geçmişini ana veri ve seçili sürüm bağlamında daha ayrıntılı sunmak; ardındansa Aşama 5 agentic analiz planlamasına geçmek.

### 2026-08-23 — Ana veri temizleme Aşama 4.3: anlaşılır sürüm geçmişi (tamamlandı)

- `cleaning-summary` sözleşmesi, ham sürüm, temiz sürüm ve kalıcı `transformations` kaydındaki onaylı plan adımlarını birlikte taşır. Önceki datasetler için eski metadata fallback'i bozulmadan korunur.
- `Temizlenmiş veri` sekmesi artık kullanıcıya kaynak sürümün korunduğunu ve kaç ham kaydın kaç temiz kayda dönüştüğünü iki açık satırda anlatır. Teknik sürüm kimlikleri gösterilmez.
- `Değişiklikler` sekmesi gerçek dönüşümlerin yanında `Uygulanan plan` alanını da gösterir: hangi sütunda tarih/sayı standardizasyonu veya hassas bilgi koruması kullanıldığı kullanıcı diline çevrilir.
- Uygulama sırasında kaynak envanteri stillerinin istemsiz kaybı tespit edilip geri yüklendi; mevcut PDF/JPG/CSV kaynak görünümü korunur.
- Doğrulama: ilgili backend testleri **4/4 geçti**; frontend **15 dosya / 62 test geçti**; TypeScript/Vite production build başarılı. Tam backend regresyon **218 geçti, 15 ortam-koşullu test atlandı**. Local Docker API/web yeniden oluşturuldu; API `/health` ve web **HTTP 200**.
- Aşama 4 tamamlandı. Sıradaki iş: Aşama 5 — AI'ın aktif proje ana verisi ve güvenli araç kataloğuna göre analiz planı oluşturması; araç sub-agent'larının doğrulanabilir sonuç üretmesi.

### 2026-08-23 — Agentic analiz Aşama 5.1: güvenli analiz planlayıcı (tamamlandı)

- `AnalysisPlanningService`, aktif proje veri setinin yalnız güvenli şema profilini, kalite bulgularının sayısal özetini ve proje amacını kullanarak analiz niyetleri önerir. Ham satırlar, hücre değerleri ve PII alanları LLM istemine gönderilmez.
- İzinli niyetler `trend`, `distribution`, `comparison`, `relationship`, `qualitative`, `quality` ve `forecast_eligibility` ile sınırlıdır. Modelin mevcut olmayan veya PII alanını seçmesi, geçersiz niyet üretmesi ya da yanıt şemasını bozması fail-closed şekilde şema-bağımlı fallback plana döner.
- Yeni proje-kapsamlı `POST .../datasets/{dataset_id}/analysis-plan` uç noktası yalnız plan döndürür; bu aşamada hesap çalıştırmaz ve kaynak/temiz veri sürümünü değiştirmez.
- Doğrulama: planlayıcının odak testleri (**5 geçti**), tam backend regresyonu (**223 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**62 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker API/web sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: plan niyetlerini sonraki Aşama 5.2'de kayıtlı araç sub-agent'larına bağlamak, her hesap sonucunu kanıt paketi/verifier zincirinden geçirerek analiz çalıştırma akışına katmak.

### 2026-08-23 — Agentic analiz Aşama 5.2: kayıtlı araç sub-agent'ları ve verifier (tamamlandı)

- Yeni `agentic_execution` katmanı Analysis Planner planını yalnız kayıtlı araçlara bağlar: trend, sıra dışı değer kontrolü, kırılım karşılaştırması, ilişki, kalite özeti ve tahmin uygunluğu. Araçlar Sandbox/allowlist dışında kod veya ağ çalıştıramaz.
- Her kalıcı tool run, seçili proje sorgu kapsamını, `VERIFIED` durumunu, `NOT_INFERRED` nedensellik sınırını ve PII kontrolünü taşır. Planın mevcut olmayan/PII alanına erişmesi fail-closed reddedilir.
- Nitel metin incelemesi için doğrulanabilir araç henüz bağlı olmadığından sonuç uydurulmaz; API bunu `skipped_intents` altında kullanıcıya açık biçimde bildirir.
- Yeni `POST .../datasets/{dataset_id}/analysis/agentic` uç noktası, planı ve izinli araç çalıştırmasını aktive eder. Eski deterministik `/analysis` uç noktası geriye dönük uyum için değişmeden kaldı.
- Doğrulama: yürütücü/API odak testleri (**3 yeni test; odak pakette 16 geçti**), tam backend regresyonu (**226 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**62 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 5.3'te agentic analizi UI’daki gerçek “Verileri analiz et” eylemine bağlamak; ardından kanıt paketinden kullanıcı dostu içgörü üretimine geçmek.

### 2026-08-23 — Agentic analiz Aşama 5.3: kullanıcı eylemi bağlantısı (tamamlandı)

- Veri ve analiz ekranındaki `AI ile analiz et` eylemi, eski sabit analiz endpoint'i yerine seçili proje/dataset için `/analysis/agentic` akışını çağırır. Eylemin tooltip'i de yalnız seçili proje verisinin kullanıldığını açıklar.
- Sonuç alanı teknik araç adları ya da hata kodları göstermez: “AI bu veri yapısına uygun adımları seçti”, tamamlanan kontrol sayısı ve henüz doğrulanabilir araç bağlanmadığı için sonuç üretilemeyen incelemeler sade dille sunulur. Başarı, işlem devamı ve hata durumları canlı bildirim içerir.
- Doğrulama: frontend odak/regresyon testleri (**63 geçti**), production build başarılı; agentic backend odak paketi (**8 geçti**) ve tam backend regresyonu (**226 geçti, 15 ortam-koşullu atlandı**) başarılı. Yeniden derlenen lokal Docker ortamında API healthy, web HTTP 200.
- Açık iş: Aşama 5'in son alt adımında bu doğrulanmış araç sonuçlarından kanıt paketi ve beginner-friendly içgörü taslağı üretmek; ardından Aşama 6 otomatik içgörü/öneri/grafik akışına geçmek.

### 2026-08-23 — Agentic analiz Aşama 5.4: doğrulanmış kanıt ve içgörü taslağı (tamamlandı)

- Yeni `agentic_insights` servisi, yalnız `VERIFIED`, PII kontrolü geçmiş ve nedensellik sınırı olan araç sonuçlarından sade dilli bir içgörü taslağı üretir. Taslak `Ne gördük?`, `Neden önemli?` ve `Sonraki adım` alanlarını; kanıt paketi ise kapsam, seçili dataset, analiz işi, filtre, araç izi ve sınırlılıkları taşır.
- Yeni `POST .../analysis/{job_id}/insight-draft` endpoint'i bu taslağı yalnız ilgili proje analiz işi için döndürür. Taslak kalıcı içgörü olarak henüz yayınlanmaz; yanlış projeden çağrı 404, doğrulanmamış sonuç ise 422 ile kapanır.
- Doğrulama: kanıt/endpoint odak testleri (**8 geçti**), tam backend regresyonu (**229 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**63 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.1 — analiz bittiğinde bu taslağı kullanıcıya gösterme ve tercih edildiğinde doğrulanmış proje içgörüsü olarak yayınlama; ardından önerilen sorular/grafik/filtre akışları.

### 2026-08-23 — Otomatik içgörü Aşama 6.1: taslağı gösterme ve proje yayını (tamamlandı)

- Agentic analiz tamamlanınca Veri ve analiz ekranı doğrulanmış taslağı üç sade başlıkla gösterir: `Ne gördük?`, `Neden önemli?` ve `Sonraki adım`. Sınır ve güven bilgisi görünür kalır; teknik tool/kimlik ayrıntıları kullanıcıya gösterilmez.
- `İçgörü olarak kaydet` eylemi taslağın birebir doğrulanmış kanıt paketini yalnız aktif projeye yayınlar. Yeni `/analysis/{job_id}/insights` endpoint'i aynı analiz işi için idempotenttir: ikinci istek mevcut içgörüyü döndürür, yeni kayıt yaratmaz.
- Doğrulama: yayın/taslak backend odak testleri (**7 geçti**), tam backend regresyonu (**230 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**65 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.2 — veri yapısı ve doğrulanmış bulgulara göre önerilen kullanıcı soruları; sonra güvenli doğal dil filtresi/grafik planı.

### 2026-08-23 — Otomatik içgörü Aşama 6.2: güvenli takip soruları (tamamlandı)

- `suggested_questions` ajanı, yalnız içgörü başlığı, doğrulanmış araç türü ve örneklem kapsamından kısa, yeni başlayan dostu takip soruları üretir. Model yanıtı geçersizse aynı analiz odağı için deterministic fallback sorular döner; ham satır, hücre değeri, PII ve başka proje verisi modele gönderilmez.
- Yeni `POST .../analysis/{job_id}/suggested-questions` endpoint'i taslakla aynı proje/analiz kapsamını zorunlu kılar. Veri ve analiz ekranında sorular `Şunları da inceleyebilirsiniz` altında gösterilir.
- Doğrulama: öneri odak/API testleri (**3 geçti**), tam backend regresyonu (**233 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**65 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.3 — doğal dilde filtre isteğini kullanıcıya önizlemeli, proje-kapsamlı güvenli filtre planına dönüştürmek; ardından grafik planı.

### 2026-08-23 — Otomatik içgörü Aşama 6.3: doğal dil filtre önizlemesi (tamamlandı)

- `filter_planning` yalnız seçili datasetin PII'siz şema profilinde geçen alan adlarını kabul eder; eşit, üzeri ve altı koşullarından non-mutating filtre planı ve etkilenecek kayıt sayısı üretir. PII alanı/belirsiz talep açıklama ister ve kaynak satırlar değişmeden kalır.
- Veri ve analiz ekranına `Veriyi sözle filtreleyin` alanı eklendi. Kullanıcı alan ve değeri yazar, `Filtreyi önizle` ile koşulu ve kapsamı görür; ekranda filtre henüz uygulanmadığı açıkça belirtilir.
- Doğrulama: filtre odak testleri (**2 geçti**), tam backend regresyonu (**235 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**65 test geçti; production build başarılı**) ve yeniden derlenen lokal Docker sağlık kontrolleri (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.4 — kullanıcı onayından sonra filtre planını yalnız analiz kapsamına uygulamak ve ardından grafik planı/tablolu doğrulama akışına geçmek.

### 2026-08-23 — Otomatik içgörü Aşama 6.4: onaylı filtreyle analiz (tamamlandı)

- Kullanıcının önizlemede `READY` olan filtre planı yalnız `Bu kapsamla analiz et` eyleminden sonra agentic analiz endpoint’ine aktarılır. `apply_filter_plan` PII'siz alan allowlist'ini ve `EQ/GT/LT` koşullarını yeniden doğrular, kaynak satırları değiştirmeden analiz kopyasını üretir.
- Filtre planı ve filtrelenen satır sayısı analysis query audit'e/kanıt izine kaydedilir. Genel `AI ile analiz et` eylemi aynı veri setini filtresiz analiz etmeye devam eder.
- Doğrulama: filtre/agentic odak testleri (**6 geçti**), tam backend regresyonu (**236 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**66 test geçti; production build başarılı**) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.5 — doğrulanmış filtreli analizden kullanıcının seçebileceği grafik planı ve tablo alternatifli doğrulama.

### 2026-08-23 — Otomatik içgörü Aşama 6.5: grafik planı ve tablo doğrulaması (tamamlandı)

- Yeni `chart_planning` katmanı yalnız `VERIFIED`, PII denetiminden geçmiş ve neden-sonuç sınırı taşıyan araç kayıtlarını kullanır. Kırılım karşılaştırmasında birden fazla doğrulanmış değer varsa çubuk grafik planı oluşturur; trend, ilişki, kalite veya tek özet değerlerde uydurma grafik yerine açık tablo görünümüne düşer.
- Yeni `POST .../analysis/{job_id}/chart-plan` endpoint'i analiz işinin seçili projeye ait olduğunu zorunlu kılar. Veri ve analiz ekranı analiz sonrasında grafik varsa sade çubuk görünümünü, her zaman aynı doğrulanmış sayıların tablo alternatifini ve seçimin nedenini gösterir.
- Doğrulama: grafik/agentic/filtre odak testleri (**10 geçti**), tam backend regresyonu (**240 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**67 test geçti; production build başarılı**) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 6.6 — kullanıcının doğal dil sorusuna göre güvenli grafik niyeti seçmek; mevcut doğrulanmış grafik/table planını yalnız seçili proje kanıtıyla sunmak.

### 2026-08-23 — Otomatik içgörü Aşama 6.6: doğal dil grafik isteği (tamamlandı)

- `chart_requests` ajanı, kullanıcının “Bölgelere göre gelirleri grafikle göster” gibi isteğini yalnız mevcut doğrulanmış grafik planının türü, başlığı, sütunları ve örneklem kapsamıyla yorumlar. Ham satırlar, değerler ve PII model istemine dahil edilmez; hassas bilgi içeren istekler açıklama ister.
- Yeni `POST .../analysis/{job_id}/chart-request` endpoint'i yalnız aynı seçili proje analizine ait mevcut planı döndürür; AI yeni sayı, alan veya grafik türü üretemez. Veri ve analiz ekranında grafik kartına kısa bir “Başka nasıl görmek istersiniz?” alanı eklendi.
- Doğrulama: grafik isteği/grafik planı/agentic analiz odak testleri (**11 geçti**), tam backend regresyonu (**244 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**68 test geçti; production build başarılı**) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 7 — doğrulanmış proje kanıtı, içgörü ve grafik/tablo görünümünden AI destekli PDF/XLSX yönetici raporu üretimi.

### 2026-08-23 — AI raporlama Aşama 7.1: yönetici özeti taslağı (tamamlandı)

- Yeni `manager_reports` servisi, yalnız aktif projedeki `VERIFIED` içgörünün mevcut sade açıklamalarından yönetici özeti taslağı üretir. AI sağlayıcısı yalnız bu güvenli metni yeniden ifade edebilir; sayı, kişi, kişisel veri, yeni alan veya neden-sonuç iddiası ekleyen yanıtlar reddedilir ve doğrulanmış fallback özet kullanılır.
- `POST .../insights/{insight_id}/manager-report-draft` endpoint'i içgörü/proje sınırını zorunlu kılar. Raporlar ekranındaki `Yönetici özetini hazırla` eylemi kısa özet, üç temel açıklama ve sınırı doğrudan kullanıcıya gösterir; henüz yeni bir dosya oluşturmuyor.
- Doğrulama: yönetici raporu/export odak testleri (**9 geçti**), tam backend regresyonu (**247 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**69 test geçti; production build başarılı**) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 7.2 — bu doğrulanmış taslağı PDF artefaktına dönüştürmek; ardından temiz veri, veri sözlüğü ve dönüşüm geçmişi içeren XLSX proje paketi.

### 2026-08-23 — AI raporlama Aşama 7.2: yönetici PDF raporu (tamamlandı)

- Seçili doğrulanmış içgörüden türetilen yönetici özeti artık `manager-report-pdf` dışa aktarmasıyla kalıcı PDF artefaktına dönüştürülür. Sunucu PDF'i üretmeden hemen önce taslağı tekrar oluşturur; istemciden gelen serbest metni, başka proje içgörüsünü veya ham veriyi kullanmaz.
- PDF; kısa yönetici özeti, `Ne gördük? / Neden önemli? / Önerilen ilk adım` bölümleri, sınırlar ve kapsam-güven tablosunu içerir. ReportLab Platypus ve gömülü Unicode font kullanılır; Docker imajına eklenen `fonts-dejavu-core` Türkçe karakterlerin container içinde de doğru görünmesini sağlar.
- Raporlar ekranında taslak hazırlandıktan sonra `PDF raporu oluştur` eylemi görünür; artefakt seçili projenin dışa aktarma listesine kaydedilir ve liste yenilenir.
- Doğrulama: PDF/export odak testleri (**11 geçti**), tam backend regresyonu (**249 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**70 test geçti; production build başarılı**), PDF görsel render kontrolü (tek A4 sayfa; Türkçe karakterler, hiyerarşi ve taşma sorunu yok) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 7.3 — temiz veri, veri sözlüğü ve dönüşüm geçmişi içeren XLSX proje paketi.

### 2026-08-23 — AI raporlama Aşama 7.3: Excel veri paketi (tamamlandı)

- Seçili clean veri sürümünün Excel dışa aktarımı artık tek bir kullanıcı dostu pakettir: `Temiz Veri` sayfası temiz satırları, `Veri Sözlüğü` sayfası alanın gözlenen türünü/eksik değerini/PII riskini, `Temizleme Geçmişi` sayfası ise kaydedilen dönüşüm ve nedenini içerir.
- Paket ham kaydı dışa aktarmaz. Excel metadata'sı yalnız seçili proje içindeki clean sürümün ham-kaynak metadata'sı ve aynı clean sürümün dönüşüm kaydından okunur; metadata bulunmuyorsa uydurmak yerine açık "bilgi yok" durumu gösterilir.
- Raporlar ekranında eylem `Excel paketi oluştur` olarak açıklaştırıldı; CSV seçeneği yalnız temiz tablo olarak korunur.
- Doğrulama: Excel/export odak testleri (**11 geçti**), tam backend regresyonu (**251 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**70 test geçti; production build başarılı**), üç sayfanın elektronik tablo görsel render kontrolü (başlıklar, Türkçe karakterler, satır taşmaları ve düzen) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Aşama 8 — tahmin uygunluğu ve tahmin; yalnız yeterli zaman serisi olduğunda güvenli tahmin sunulması.

### 2026-08-23 — Tahmin Aşama 8: uygunluk ve basit tahmin (tamamlandı)

- `forecast.eligibility.v1` artık tarih ve sayısal ölçüm alanını gerçek veriden kontrol eder: en az 12 ayrı okunabilir dönem ve yeterli kullanılabilir kayıt oranı yoksa tahmin üretmez. Kullanıcı bunun yerine eksik geçmiş veriyi söyleyen sade yönlendirme görür.
- AI planlayıcı tarih ve ölçüm alanı gördüğünde uygunluk kontrolünü atlayamaz; model başka analizleri seçse bile `forecast_eligibility` adımı plana eklenir. Böylece tahmin davranışı model yanıtına bağlı olarak kaybolmaz.
- Uygun seride ikinci, kayıtlı araç `forecast.moving_average.v1` son üç dönemin hareketli ortalamasını, belirsizlik aralığını ve geçmişe dönük MAPE hata oranını üretir. Bu sonuç yalnız seçili proje/analizden okunur; dış etken veya neden-sonuç iddiası içermez.
- Veri ve analiz ekranında tahmin durumu açık biçimde gösterilir: hazırsa tahmini değer, olası aralık, geçmiş kontrol hatası ve yöntem; hazır değilse neden ve okunabilen dönem sayısı yer alır.
- Doğrulama: tahmin/agentic analiz odak testleri (**11 geçti**), tam backend regresyonu (**254 geçti, 15 ortam-koşullu atlandı**), frontend test/derleme (**71 test geçti; production build başarılı**) ve Docker (**API healthy, web HTTP 200**) başarılı.
- Açık iş: Planlanan ana akıştaki sonraki ürün genişletmesi, tahmin sonucunu doğrulanmış içgörü/rapor karar akışına uygun şekilde yayınlama ve zaman serisi dışı veriler için açıklayıcı uygunluk yönlendirmelerinin kapsamını genişletme.

### 2026-08-23 — Tahmin Aşama 9: içgörü ve rapor akışına bağlama (tamamlandı)

- Tahmin, genel analiz içgörüsünü ezmeden ayrı bir doğrulanmış kanıt paketi olarak yayınlanabilir. Yeni `forecast_insights` servisi yalnız `VERIFIED`, PII denetimli `forecast.eligibility.v1` ve `forecast.moving_average.v1` sonuçlarını kullanır; yeni hesap, yeni sayı veya neden-sonuç iddiası üretmez.
- Tahmin içgörüsü; tahmini değer, olası aralık, geçmiş kontrol hatası ve sade `Ne gördük? / Neden önemli? / Sonraki adım` metnini içerir. Sınırı açık kalır: geçmiş dönemlere dayanır, dış etkenleri açıklamaz ve kesin sonuç değildir.
- Yeni proje-kapsamlı taslak/yayın uçları `POST .../forecast-insight-draft` ve `POST .../forecast-insight` eklendi. `FORECAST` kanıt izi sayesinde aynı analizde genel bulgu ve tahmin bulgusu ayrı ayrı, idempotent biçimde saklanır; mevcut İçgörüler ve Raporlar ekranı bunları aynı proje kaynağından doğal olarak kullanır.
- Veri ve analiz ekranındaki tahmin kartına `Tahmini içgörü olarak kaydet` eylemi eklendi. Başarılı kayıtta yalnız aktif projeye kaydedildiği ve Raporlar'da kullanılabileceği kullanıcı dilinde açıklanır.
- Doğrulama: tahmin içgörüsü/API odak testleri (**12 geçti**), frontend API odak testleri (**8 geçti**) ve production build başarılı; tam backend regresyonu (**256 geçti, 15 ortam-koşullu atlandı**) ve tam frontend regresyonu (**72 test geçti**) başarılı. Güncel kodla yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`; izole sahte projede 12 dönemlik veriyle ana içgörü + tahmin içgörüsü ayrı kaydedildi ve tahmin ikinci istekte tekrar oluşturulmadı.
- Açık iş: zaman serisi dışı veriler için tahmin uygunluğunu daha ayrıntılı yönlendirme ile açıklamak; ardından daha gelişmiş, fakat aynı doğrulanabilirlik sınırlarını koruyan tahmin yöntemlerini değerlendirmek.

### 2026-08-23 — Tahmin Aşama 10: zaman serisi olmayan veriye yönlendirme (tamamlandı)

- Agentic analiz kaydına yalnız güvenli şema profili eklendi; ham satır, hücre değeri veya PII bu bağlama dahil edilmedi. Tahmin endpoint'i zaman serisi kontrolü hiç çalışmamışsa bu yapıdan tarih alanı ve/veya sayısal ölçüm eksiğini belirliyor.
- `forecast_guidance` teknik bir “uygun değil” sonucu yerine sade açıklama döndürüyor: kullanıcının eklemesi gereken tarih/dönem veya ölçüm alanını örnekliyor ve mevcut yapıya göre kırılım, dağılım, metin ya da kalite incelemesi öneriyor.
- Veri ve analiz ekranındaki tahmin durumu kartı, yönlendirmeyi `Ne yapabilirsiniz?` listesinde gösteriyor. Tahmin yalnız yeterli zaman serisi olduğunda görünmeye devam ediyor; başka proje verisi kullanılmıyor.
- Doğrulama: uygunluk yönlendirmesi/tahmin/içgörü odak testleri (**10 geçti**), frontend API odak testleri (**9 geçti**) ve production build başarılı; tam backend regresyonu (**258 geçti, 15 ortam-koşullu atlandı**) ve tam frontend regresyonu (**73 test geçti**) başarılı. Yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`; zaman serisi olmayan izole sahte veride `NOT_AVAILABLE`, eksik `DATE` bilgisi ve somut sonraki adımlar uçtan uca doğrulandı.
- Açık iş: Daha gelişmiş tahmin yöntemlerini yalnız açıklanabilirlik, geçmişe dönük ölçüm ve aynı proje-kapsamlı kanıt paketi şartları sağlanırsa değerlendirmek. Önce, gerçek kullanıcı senaryolarında yeni zaman serisi yönlendirmesi ve mevcut tahmin deneyimi gözlemlenebilir.

### 2026-08-23 — Tahmin Aşama 11: düzenli dönem denetimi (tamamlandı)

- Tahmin uygunluğu artık yalnız 12 dönem eşiğini değil, ardışık tarih aralıklarının düzenini de denetliyor. Medyan dönem aralığından belirgin biçimde sapan çok sayıda boşluk varsa tahmin duruyor; kullanıcıya verileri günlük, haftalık veya aylık gibi aynı düzende toplaması söyleniyor.
- Hareketli ortalamanın sonraki tahmin tarihi, aralıkların ortalaması yerine sıra dışı boşluklardan daha az etkilenen medyan aralıkla hesaplanıyor. Hazır tahmin kartı, geçmiş dönemlerin yaklaşık sıklığını sade dille gösteriyor.
- Doğrulama: tahmin/agentic içgörü odak testleri (**13 geçti**), frontend API odak testleri (**9 geçti**) ve production build başarılı; tam backend regresyonu (**259 geçti, 15 ortam-koşullu atlandı**) ve tam frontend regresyonu (**73 test geçti**) başarılı. Yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`; düzensiz aralıklı 12 dönemlik sahte veri `NOT_READY` oldu ve tahmin üretmedi.
- Açık iş: Daha gelişmiş tahmin yöntemleri ancak açıklanabilirlik, geçmişe dönük ölçüm, yeterli veri ve aynı proje-kapsamlı kanıt paketi sınırları korunarak değerlendirilmelidir. Önce mevcut tahmin deneyiminin gerçek kullanıcı senaryolarında gözlemlenmesi önerilir.

### 2026-08-23 — Tahmin Aşama 12: aylık dönem biçimleri (tamamlandı)

- Tahmin için tarih ayrıştırma, günlük tarihlerin yanına aylık rapor biçimlerini de ekledi: `YYYY-MM`, `MM/YYYY` ve `Eylül 2026` gibi Türkçe ay adı + yıl. Türkçe karakterli ve karaktersiz ay adları aynı güvenli eşlemeyle çözülür.
- Dönem etiketi yalnız hesap sırasında ayın ilk gününe normalize edilir; kaynak dosya/satır değişmez. Geçersiz dönem metni önceki gibi okunamayan kayıt kabul edilir; uydurma tarih üretilmez.
- Doğrulama: aylık dönem/tahmin/agentic uygunluk odak testleri (**10 geçti**), tam backend regresyonu (**260 geçti, 15 ortam-koşullu atlandı**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı. Yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`; Türkçe ay adı, ay/yıl ve yıl/ay biçimlerini karıştıran 12 aylık sahte veri `READY` tahmin üretti.
- Açık iş: Daha gelişmiş tahmin yöntemleri ancak açıklanabilirlik, geçmişe dönük ölçüm, yeterli veri ve aynı proje-kapsamlı kanıt paketi sınırları korunarak değerlendirilmelidir. Önce mevcut tahmin deneyiminin gerçek kullanıcı senaryolarında gözlemlenmesi önerilir.

### 2026-08-23 — Tahmin Aşama 13: geçmiş hataya göre yöntem seçimi (tamamlandı)

- Uygun zaman serilerinde tahmin artık tek yönteme sabit değil: kayıtlı `forecast.selection.v1` sub-agent'ı yalnız iki basit, denetlenebilir adayı (son değer ve üç dönemlik hareketli ortalama) geçmişe dönük MAPE hata oranıyla karşılaştırıp daha düşük hatalı sonucu seçiyor.
- Aday hata oranları araç sonucunda kanıt olarak saklanıyor; kullanıcı yalnız seçilmiş yöntemin sade açıklamasını, tahmin aralığını ve hata oranını görüyor. Sistem hâlâ dış etken/nedensellik iddiası üretmiyor.
- Eski `forecast.moving_average.v1` kayıtları geriye dönük okunabilir; yeni endpoint ve tahmin içgörüsü hem eski hem yeni güvenli kayıt türünü destekliyor.
- Doğrulama: yöntem seçimi/tahmin/agentic içgörü odak testleri (**15 geçti**), tam backend regresyonu (**261 geçti, 15 ortam-koşullu atlandı**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı. Yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`; izole zaman serisinde seçilmiş yöntemle `READY` tahmin uçtan uca doğrulandı.
- Açık iş: Mevsimsel ya da daha gelişmiş yöntemler yalnız yeterli dönem, belirgin tekrar eden yapı, geriye dönük değerlendirme ve aynı kanıt/rapor sınırları sağlanırsa ayrıca planlanmalıdır. Önce mevcut iki yöntemli deneyimin kullanıcı geri bildirimiyle izlenmesi önerilir.

### 2026-08-23 — Tahmin Aşama 14: yöntem seçimini kullanıcıya açıklama (tamamlandı)

- `forecast.selection.v1` aracının doğrulanmış aday hata oranları artık hazır tahmin API sonucunda arayüze taşınıyor. Tahmin kartı `Neden bu yöntem?` altında, seçilen adayın geçmişte daha düşük hata verdiğini ve iki adayın hata yüzdelerini sade dille açıklar.
- Teknik araç adı, ham satır ve ek model detayı kullanıcıya gösterilmez; açıklama yalnız zaten kaydedilmiş doğrulanmış MAPE değerlerini kullanır.
- Doğrulama: frontend API odak testleri (**9 geçti**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı; backend tam regresyonu (**261 geçti, 15 ortam-koşullu atlandı**) başarılı. Yeniden derlenen local Docker ortamında API health `ok`, web HTTP `200`.
- Açık iş: Mevsimsel ya da daha gelişmiş yöntemler yalnız yeterli dönem, belirgin tekrar eden yapı, geriye dönük değerlendirme ve aynı kanıt/rapor sınırları sağlanırsa ayrıca planlanmalıdır. Önce mevcut iki yöntemli deneyimin kullanıcı geri bildirimiyle izlenmesi önerilir.

### 2026-08-23 — Tahmin Aşama 15: iki yıllık aylık seride mevsimsel aday (tamamlandı)

- Seçici tahmin sub-agent'ına üçüncü, açıklanabilir aday eklendi: `Geçen yılın aynı dönemi`. Bu aday yalnız en az 24 dönemlik ve yaklaşık aylık düzenli serilerde hesaplanır; kısa, günlük veya düzensiz serilerde hiç çalışmaz.
- Mevsimsel aday diğer iki adayla aynı geçmişe dönük MAPE hesabında yarışır; yalnız en düşük hataya sahipse seçilir. Aday hata oranı mevcut kanıt paketine ve kullanıcıdaki yöntem gerekçesine doğal olarak dahil edilir.
- Doğrulama: mevsimsel aday/tahmin/insight odak testleri (**12 geçti**), tam backend regresyonu (**262 geçti, 15 ortam-koşullu atlandı**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı. Güncel Docker ortamında API health `ok`, web HTTP `200`.
- Açık iş: Bu tahmin genişletmeleri tamamlandı. Yeni tahmin yöntemi eklemek için önce gerçek kullanıcı verisinde hata/uygunluk gözlemi ve ayrı bir plan gerekir; mevcut akışta tahmin, içgörü ve rapor yayımlama zinciri tamamdır.

### 2026-08-23 — Raporlar Aşama 16: seçili kanıt bağlamını görünür kılma (tamamlandı)

- Kanıt raporu oluşturmadan önce Raporlar ekranı artık seçili içgörünün kısa özetini, güven düzeyini ve ilk sınırını `Bu raporun kaynağı` alanında gösteriyor. Böylece kullanıcı yanlış içgörüden PDF üretmeden önce kararının bağlamını açıkça doğrulayabiliyor.
- Bu yalnız mevcut, seçili proje içgörüsünün API’den gelen verisini gösterir; yeni veri, yeni AI iddiası veya proje dışı içerik eklemez.
- Doğrulama: tam frontend regresyonu (**73 test geçti**) ve production build başarılı; backend tam regresyonu (**262 geçti, 15 ortam-koşullu atlandı**) başarılı. Güncel Docker ortamında API health `ok`, web HTTP `200`.
- Açık iş: Rapor kapsamını genişletmek istenirse birden fazla doğrulanmış içgörüyü tek yönetici raporunda birleştirme ayrı plan, içerik sıralaması ve PDF görsel doğrulaması gerektirir.

### 2026-08-23 — Raporlar Aşama 17: çoklu içgörü raporu (planlandı)

- Ayrıntılı uygulama planı `docs/superpowers/plans/2026-08-22-agentic-master-data-integration.md` dosyasına eklendi. Sıra: aktif proje içgörülerinin sınırlandırılmış seçimi, yalnız kanıt metninden birleşik taslak, izlenebilir PDF ve uçtan uca kapsam kontrolleri.
- Henüz çalışma davranışı değiştirilmedi; bu not sonraki uygulama devrinin başlangıç noktasıdır.

### 2026-08-23 — Raporlar Aşama 17.1: kaynak seçimi (tamamlandı)

- Raporlar ekranında aktif projenin doğrulanmış içgörüleri için en fazla beş kaynak seçilebilen bir alan eklendi. Her seçimde başlık ve sade özet görünür; beş kaynak dolunca yeni seçim engellenir.
- Seçim şu aşamada kalıcı rapor üretimini değiştirmez: kullanıcıya seçilen kaynak sayısı ve sonraki aşamada bunların birleşik rapora aktarılacağı açıkça bildirilir. Mevcut tek içgörülü yönetici özeti/PDF akışı korunur.
- Doğrulama: önceki eylem metnini korumayan UI değişikliği frontend regresyon testi tarafından yakalandı ve düzeltildi. Sonrasında tam frontend regresyonu (**73 test geçti**) ve production build başarılı; backend tam regresyonu (**262 geçti, 15 ortam-koşullu atlandı**) başarılı.
- Açık iş: Aşama 17.2'de bu seçimi API'ye gönderip yalnız seçili doğrulanmış içgörülerden birleşik taslak üretmek; ardından PDF ve kapsam testleri.

### 2026-08-23 — Raporlar Aşama 17.2: birleşik taslak API'si (devam ediyor)

- `build_combined_manager_report_draft` yalnız bir ile beş arası doğrulanmış içgörünün mevcut sade açıklamalarını bir araya getiriyor; yeni sayı, yeni sonuç veya neden-sonuç iddiası üretmiyor. Yeni `POST .../manager-report-draft` endpoint'i tekrar eden kimliği 422, seçili proje dışında kalan içgörüyü 404 ile reddediyor.
- Mevcut tek içgörülü rapor akışı değişmeden kaldı. Bu devrin backend odak regresyonu (`test_manager_reports.py`) **5 geçti**. Sonraki adım: UI'nın seçimini yeni endpoint'e bağlamak, kapsam testlerini eklemek ve ardından tam regresyon/Docker/PDF doğrulaması.

### 2026-08-23 — Raporlar Aşama 17.2: UI bağlantısı (devam ediyor)

- Raporlar ekranındaki en fazla beş içgörü seçimi artık yeni proje-kapsamlı birleşik taslak endpoint'ine gönderiliyor. Başarılı yanıtta kaynak sayısı, birleşik özet, kaynak bazlı bölümler ve ortak sınır kullanıcıya gösteriliyor.
- Bu aşamada birleşik PDF henüz üretilmiyor; tek içgörülü PDF akışı korunuyor. Böylece önce birleşik taslağın kapsamı güvenle kontrol edilecek.
- Doğrulama: `reportApi` odak testi (**6 geçti**), frontend production build ve manager report backend odak testi (**5 geçti**) başarılı. Tam regresyon/Docker/PDF ve proje dışı/tekrar eden seçim testleri sonraki devrin zorunlu kapısıdır.

### 2026-08-23 — Raporlar Aşama 17.2: birleşik taslak kapsam testleri (tamamlandı)

- Birleşik taslak servisinin yalnız seçili doğrulanmış içgörülerin mevcut açıklamalarını kullandığı, bir ile beş kaynak sınırını zorunlu tuttuğu test edildi. İki kaynaklı taslakta iki ayrı bölüm ve kaynak sayısı kanıtı doğrulandı.
- Doğrulama: manager reports odak paketi (**7 geçti**), report API odak testi (**6 geçti**) ve frontend production build başarılı. Bu devrin sonraki zorunlu işi: endpoint'in farklı proje/tekrarlı seçim sözleşme testleri, ardından birleşik PDF ve tam regresyon/Docker görsel kontrolü.

### 2026-08-23 — Raporlar Aşama 17.2: endpoint kapsam sözleşmesi (tamamlandı)

- Gerçek API testi; geçerli seçimin birleşik taslak ürettiğini, aynı içgörünün iki kez seçilmesinin `422` ile, başka proje yolunda kullanılan içgörünün `404` ile reddedildiğini doğruladı.
- Manager reports odak paketi artık **8 geçti**. Sonraki adım birleşik taslağı PDF artefaktına dönüştürmek; bunu yapmadan önce PDF'nin birden fazla bölüm ve ortak sınırlılığı nasıl taşıyacağını ayrı testlerle ele almak gerekir.

### 2026-08-23 — Raporlar Aşama 17.3: birleşik PDF bağlantısı (devam ediyor)

- Yeni proje-kapsamlı `POST .../manager-report-pdf` yolu, birleşik taslağı sunucuda yeniden üreterek mevcut doğrulanmış PDF oluşturucuya gönderiyor; istemcinin serbest taslak metnini kabul etmiyor.
- Raporlar ekranında birleşik taslak gösterildiğinde `Birleşik PDF raporu oluştur` eylemi seçili kaynak kimlikleriyle bu endpoint'i çağırıyor ve export listesini yeniliyor. Tek içgörülü PDF akışı değişmeden kaldı.
- Doğrulama: frontend production build başarılı; manager reports odak paketi **8 geçti**. Sonraki zorunlu adım: birleşik PDF'nin çoklu bölümlerini ve kapsam retlerini test etmek, ardından tam regresyon/Docker/PDF render kontrolü.

### 2026-08-23 — Raporlar Aşama 17.3: birleşik PDF doğrulaması (tamamlandı)

- Birleşik taslak iki seçili doğrulanmış kaynakla PDF'ye render edildi; PDF imzası ve çoklu bölüm üretimi doğrulandı. Endpoint kapsam testleri önceki aşamada proje dışı/tekrarlı seçimi kapatmıştı; PDF endpoint'i taslağı sunucuda yeniden üretmeye devam ediyor.
- Doğrulama: tam backend regresyonu (**266 geçti, 15 ortam-koşullu atlandı**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı. Güncel Docker ortamında API health `ok`, web HTTP `200`.
- PDF görsel QA: iki kaynaklı örnek birleşik rapor Poppler ile PNG'ye render edilerek incelendi; Türkçe karakterler, başlıklar, çoklu bölümler, tablo, boşluklar ve sayfa taşmaları düzgün bulundu.

### 2026-08-23 — Raporlar bağlam metni düzeltmesi (tamamlandı)

- Rapor listesindeki kaynak açıklaması rapor türüne göre düzeltildi: PDF kayıtları artık temiz veri değil, seçili projenin doğrulanmış içgörü ve kanıtlarından üretildiğini söylüyor. CSV/XLSX kayıtları temiz veri sürümü açıklamasını koruyor.
- Doğrulama: Reports UI odak testi (**5 geçti**) ve production build başarılı.

### 2026-08-23 — Son regresyon ve lokal çalışma kontrolü (tamamlandı)

- Raporlar, birleşik rapor, tahmin ve proje kapsamı değişikliklerinin tamamı birlikte yeniden denetlendi.
- Doğrulama: tam backend regresyonu (**266 geçti, 15 ortam-koşullu atlandı**), tam frontend regresyonu (**73 test geçti**) ve production build başarılı. Güncel Docker ortamında API health `ok`, web HTTP `200`.
- Açık iş: Mevcut planın fonksiyonel maddeleri tamamlandı. Yeni özellik veya davranış değişikliği geldiğinde ayrı, küçük ve test kapılı aşama açılmalı.
- Açık iş: Çoklu içgörü yönetici raporu akışı tamamlandı. Yeni rapor türü veya PDF düzeni genişletmesi için ayrı tasarım/PDF görsel QA planı gerekir.

### 2026-08-23 — Sahte veriyle uçtan uca canlı denetim (tamamlandı)

- Local PostgreSQL/MinIO üzerinde `E2E Atlas Teknoloji / Eylül 2026 büyüme analizi` adlı sahte şirket/proje oluşturuldu. 24 aylık gelir, reklam harcaması, sipariş, bölge, kategori ve not içeren CSV içe aktarıldı; ardından PDF ve görsel kaynak da aynı projeye eklendi. Bu test kayıtları yerel inceleme için bırakıldı.
- Başarılı canlı akış: kaynak önizleme (24 kayıt/7 sütun), veri anlama, kalite/temizlik planı, düşük riskli temiz sürüm, temiz veri Excel paketi, AI planlı analiz (5 doğrulanmış araç çıktısı), 24 dönemli tahmin, ana içgörü + tahmin içgörüsü, önerilen sorular, kanıta soru-cevap, tekli ve birleşik PDF rapor, kaynak envanteri ve ana veri planı.
- Proje izolasyonu canlı olarak kontrol edildi: başka projeden veri önizleme ve içgörüyle soru sorma `404`; ana proje 2 içgörü içerirken ikinci proje 0 içgörü gösterdi.
- Canlı testte bulunan ve düzeltilenler:
  - Günlük dildeki `2025 yılında Marmara bölgesindeki satışları getir` filtresi artık alan adını zorunlu kılmadan yıl + görünür kategori değerini iki güvenli filtreye dönüştürüyor (6 eşleşen kayıt).
  - `Aylara göre gelirleri grafikle göster` isteği artık ilgisiz korelasyon tablosuna düşmüyor; seçili projenin 24 kaydından `LINE` görünümü hazırlanıyor. Arayüzde erişilebilir tablo alternatifi olan çizgi grafik render edilir.
  - Birleşik yönetici raporunda tekrar eden proje başlıkları yerine her bölüm kendi kaynak içgörüsünün başlığını gösteriyor.
  - Proje dışı veri önizlemesindeki `500` hata `404 Dataset not found in selected project` olacak şekilde düzeltildi.
  - LLM yanıtında beklenmeyen alfabe/karakter karışımını yakalayan doğrulama eklendi; bozuk cevap yayımlanmaz.
  - Ana sayfadaki içgörü başlığı ve güven etiketi için görsel aralık düzeltildi.
- Doğrulama: backend tam regresyon **269 geçti, 15 atlandı**; frontend tam regresyon **15 dosya / 73 test geçti**; production build başarılı. Local API `/health` `200`, web `http://127.0.0.1:5173/` `200`. Yerel tarayıcıda aktif proje bağlamı, proje kartı ve içgörü kartı görsel olarak yeniden denetlendi.

### 2026-08-23 — Yeni CSV + PDF + görsel ile tekrarlı uçtan uca denetim (tamamlandı)

- Tamamen yeni `E2E Çoklu Kaynak <timestamp> / Ekim 2026 çoklu kaynak analizi` şirket/projesi oluşturuldu. Yeni 24 aylık CSV (`ay`, `bolge`, `kanal`, `kategori`, `gelir_tl`, `siparis_adedi`, `not`), yeni OCR tablo görseli ve yeni tablo/metin PDF'i aynı projeye yüklendi. Test kaynakları `test-artifacts/`, sonuç özeti ise `test-artifacts/fresh-multiformat-*-result.json` altında yer alır; yeni proje/veriler local inceleme için saklandı.
- Canlı sonuç: üç kaynak envanterde ayrı kaldı; CSV 24 satır/7 sütun, PDF 1 metin kaydı, görsel 1 OCR kaydı (%84,26 güven) olarak okunabildi. Doğal dil filtresi `2025 yılında Marmara bölgesindeki satışları getir` 4 doğru kayıt döndürdü; AI planlı analiz 7 doğrulanmış araç çıktısı üretti; tahmin `READY`; önerilen soru sayısı 3; "Aylara göre gelirleri grafikle göster" isteği 24 noktalı `LINE` grafik döndürdü; kanıta soru-cevap `completed`; yönetici raporu ve indirilen PDF `%PDF` imzasıyla doğrulandı.
- Bu denetimde bulunan ve giderilenler:
  - ISO tarih değerleri (`2026-10-01`) artık kategori değil `date` olarak sınıflanır; model farklı etiket döndürse bile gözlemlenmiş tarih kanıtı korunur.
  - AI planının araç şemasına uymayan fazla/yanlış sıralı alanları, AI'nın analiz niyetini koruyarak güvenli tarih/ölçüm/kırılım biçimine normalize edilir. Böylece trend, karşılaştırma ve tahmin kontrolleri atlanmaz.
  - Birim ekli alanlar için doğal ifade eşleme eklendi: `gelir_tl` alanı kullanıcı "gelirleri" dediğinde bulunur; zaman isteği çizgi grafiğe bağlanır.
  - Sağlayıcı geçersiz AI şeması döndürürse bozuk metin gösterilmez; aynı doğrulanmış içgörünün mevcut sade açıklamasından güvenli, proje-kapsamlı cevap üretilir.
  - Birleşik raporun geri dönüş metni daha okunur hale getirildi; "Bu önemlidir çünkü Bu..." tekrarı kaldırıldı ve her bölüm `Ne gördük? / Neden önemli? / İlk adım:` yapısıyla render edilir.
- Doğrulama: tam backend regresyon **273 geçti, 15 atlandı**; güncel frontend regresyon **15 dosya / 73 test geçti**; production build başarılı. Yeni PDF Poppler ile PNG'ye render edilip başlık, metin, tablo ve sayfa taşması görsel olarak kontrol edildi. Local API health `ok`, web HTTP `200`; ana sayfa tarayıcıda proje bağlamı ve içgörü kartıyla tekrar görüntülendi.
- Son canlı tekrar denetiminde modelin şema açıklamasına karışan beklenmeyen alfabe karakteri güvenli geri dönüşe alındı; bu geri dönüşte Türkçe `ay` alanının kesin olarak `date` kalması da düzeltildi. Nihai tekrar çalıştırmada `ay=date`, filtre 4 kayıt, 7 analiz aracı, tahmin `READY`, 24 noktalı çizgi grafik, AI yanıtı `completed` ve PDF `%PDF` doğrulandı. Nihai tam regresyon: backend **275 geçti, 15 atlandı**; frontend **15 dosya / 73 test geçti**; production build başarılı.
- Kullanıcının arayüzden inceleyebilmesi için aynı tamamlanmış çoklu-kaynak analizi sabit local çalışma alanına da kaydedildi: şirket `E2E Çoklu Kaynak 20260823104508` (`08fed753-f1d9-4203-85b4-3aa02051f172`), proje `Ekim 2026 çoklu kaynak analizi` (`efacf59d-9f41-4277-8c4e-9583e4afc26c`). Bu proje 3 kaynak, yayınlanmış içgörü, tahmin, AI yanıtı ve PDF raporu içerir.

### 2026-08-25 — Yerel onay ve görsel tablo çıkarımı düzeltmesi (tamamlandı)

- İnceleme kuyruğundaki **Onayla** eyleminin hiçbir şey yapmamasının nedeni, localhost arayüzünün karar endpoint'ine token göndermemesiydi. Geliştirme ortamı ve sabit yerel çalışma alanıyla sınırlı `truven-local-review-token` eklendi; üretimde gerçek token + workspace üyeliği zorunluluğu aynen korunuyor.
- Ana veri planı inceleme kaydı artık kullanıcıya UUID/teknik referans yerine `Ana veri setini oluştur`, etkisi ve önerilen adımı gösteriyor. Teknik referans davranışta korunuyor, yalnızca karar ekranından gizleniyor.
- Görsel OCR öncesinde bellek içindeki görüntü kontrastlanıp büyütülüyor; kaynak dosya değiştirilmez. Sıkışık e-tablo görsellerindeki sütun aralıklarını koruyan eşik düzeltildi; böylece tablo adayı daha sık doğru sütunlara ayrılıp incelemeye gönderilebiliyor.
- Doğrulama: backend odak paketi **25 geçti, 2 atlandı** (`test_parsers`, `test_extracted_table`, `test_table_reconstruction`, `test_review_resume`); Review API/Data Hub frontend testleri **21 geçti**; production frontend build başarılı. Docker stack güncel kodla tekrar kuruldu; API healthy, web ayakta.

### 2026-08-25 — Başlangıç düzeyi kullanıcı için açıklama düzeltmesi (tamamlandı)

- AI sağlayıcısı geçersiz/uygunsuz format döndürdüğünde kullanılan güvenli geri dönüş artık genel “ilgili kırılımları kontrol edin” metni vermiyor. Kategorik bulguda hangi değer/grubun açılıp neyle karşılaştırılacağını, bunun neden yapılacağını somut olarak söylüyor; ölçümsel bulguda da öne çıkan grup için aynı yaklaşım uygulanıyor.
- Açıklama kartında aynı gözlemin iki kez görünmesi engellendi. Başlıklar günlük dile çekildi: `İlk olarak ne yapmalısınız?`, `Ne gördük?`, `Bunu neye dayanarak söylüyoruz?` ve `Bu sonucu kullanırken dikkat edin`.
- Kanıt sınırı korunuyor: sistem yeni sayı, neden-sonuç iddiası veya veri dışı öneri üretmiyor; yalnızca mevcut doğrulanmış dağılımı kullanıcı için eyleme çevriliyor.
- Doğrulama: AI açıklama/Ask AI API paketi **10 geçti**; Insight Workspace UI **6 geçti**; production frontend build başarılı. Docker API/web/worker güncel kodla yeniden kuruldu ve API healthy.

### 2026-08-25 — Çok biçimli AI veri ürünü revizyonu (planlandı)

- Kaynak dosyaların, temiz çıktılarının ve proje düzeyindeki analizlerin birbirine karışmaması için ayrıntılı, test kapılı revizyon planı oluşturuldu: `docs/superpowers/plans/2026-08-25-multiformat-ai-data-product-revision.md`.
- Plan; görsel/PDF/CSV/XLSX kaynaklarının eksiksiz kapsama alınmasını, kaynak başına indirilebilir temiz çıktıları, yalnızca uygun olduğunda oluşturulan ana tabloyu, nitel + nicel ortak içgörüleri ve sadeleştirilmiş kullanıcı akışını aşamalara böler.
- Bu kayıt yalnızca planlama çalışmasıdır; bu aşamada çalışan uygulamanın davranışı değiştirilmedi. Her sonraki aşama test, derleme ve uçtan uca kontrol kapısından geçecektir.

### 2026-08-25 — Revizyon Aşama 1: kaynak sınıflandırması ve katılım görünürlüğü (tamamlandı)

- Proje kaynak envanterine, her dosyanın gerçek işlevini açıklayan güvenli sınıflandırma eklendi: `TABLE`, `IMAGE_TABLE`, `FEEDBACK_IMAGE`, `DOCUMENT_TABLE`, `DOCUMENT_TEXT` ve `UNREADABLE`.
- Her kaynak artık üç açık katılım durumundan birini taşır: `Analize alınacak`, `Doğrulama bekliyor` veya `Şu an kullanılamıyor`. Buna ek olarak kullanıcıya neden ve tek sonraki adım günlük dille gösterilir; OCR/PDF metni bu envantere sızdırılmaz.
- Örnek olarak yorum içeren görsel “görsel” diye belirsiz kalmaz, “yorum ve serbest metin kaynağı” olarak görünür. Görsel/PDF’de olası tablo varsa otomatik birleştirilmez; önce önizleme ve doğrulama istenir. Boş/okunamayan dosyalar için yeniden yükleme yönlendirmesi verilir.
- Doğrulama: Docker içindeki çok biçimli backend paketi **4 geçti**; odak frontend paketleri **28 geçti**; production frontend build başarılı. API health `ok`, web HTTP `200`; API, web ve worker güncel imajlarla yeniden kuruldu.
- Sonraki aşama: görsel/PDF’den tablo ve yorum verisini ayrı, indirilebilir temiz çıktılara dönüştürmek; kaynak dosyalarını değiştirmeden kaynak izi ve güven bilgisini korumak.

### 2026-08-25 — Revizyon Aşama 2: görsel/PDF temiz çıktıları (ilk dilim tamamlandı)

- Görseldeki yorum/serbest metin ve tablo olmayan PDF metni için ham dosyayı değiştirmeyen ayrı temiz çıktı üretimi eklendi. Çıktıda `kaynak_dosyası`, görsel/sayfa sırası, metin sırası, temizlenmiş metin ve görselde OCR güveni korunur.
- Tablo olabilecek görsel/PDF otomatik olarak metin tablosuna çevrilmez; mevcut önizleme + inceleme akışında kalır. Böylece OCR'ın hatalı sütun üretmesi engellenir.
- Veri merkezinde, seçili yorum görseli veya belge metni için `Temiz metin CSV oluştur` ve `Excel paketi oluştur` eylemleri eklendi. Excel paketinde ayrıca kullanıcıya dosyanın hangi kaynaktan nasıl oluşturulduğunu anlatan sayfa bulunur; oluşturulan dosya yalnız ilgili projenin Raporlar ekranından indirilebilir.
- Doğrulama: kaynak-çıktı birim paketi ve çok biçimli API/E2E paketi **7 geçti**; frontend API/UI odak paketi **29 geçti**; production frontend build başarılı. Gerçek E2E testi, görsel kaynağın temiz metin önizlemesini oluşturup proje kapsamlı XLSX export'unu indirdi ve dosya imzasını doğruladı. API health `ok`, web HTTP `200`.
- Açık iş: taranmış PDF sayfalarını aynı güvenli OCR yoluna yönlendirmek ve AI'ın yalnızca güvenli özet üzerinden alan/tema önerisini görünür kılmak. Bu tamamlanmadan Aşama 2 kapatılmayacak.

### 2026-08-25 — Revizyon Aşama 2: taranmış PDF ve güvenli AI alan önerileri (tamamlandı)

- Metin katmanı olmayan PDF sayfaları artık API imajındaki yerel Poppler + Tesseract hattına yönlenir. Metin katmanı bulunan sayfalar doğrudan okunmaya devam eder; OCR başarısız olursa sistem uydurma metin üretmez ve o sayfanın boş kaldığını korur.
- Görsel yorumlar ve metin PDF'leri için oluşturulan temiz çıktı önizlemesi, yalnızca alan adları, türleri, eksik değer sayıları ve PII riskinden oluşan güvenli şemayı AI'a göndererek alan anlamı önerileri verir. Ham yorum/PDF metni bu AI çağrısına gönderilmez.
- Kullanıcı; temiz çıktının satır sayısını, kaynak izini, alan önerisini ve CSV/XLSX indirme seçeneklerini aynı proje kapsamında görebilir. Olası tablo içeren görsel/PDF için otomatik dönüşüm hâlâ yasaktır; önce inceleme gerekir.
- Doğrulama: PDF ayrıştırma, temiz çıktı, çok biçimli proje E2E ve veri anlama paketi Docker içinde **21 geçti**. API imajında `pdftoppm` doğrulandı; API health `ok`, web ve worker ayakta. Önceki dilimin frontend API/UI paketi **29 geçti** ve production build başarılıydı.
- Sonraki aşama: temizleme geçmişini ve kullanıcı dostu çıktı adlandırmasını veri seti türlerinin tamamında birleştirmek; kullanıcıya hangi çıktıyı indirdiğini açıkça göstermek.

### 2026-08-25 — Revizyon Aşama 3: anlaşılır çıktı adı (ilk küçük dilim tamamlandı)

- Görsel/PDF metninden oluşturulan indirilebilir çıktı artık dosya uzantısını teknik adın içinde bırakmadan `Kaynak adı — temiz metin` biçiminde adlandırılır. Bu önerilen isim kullanıcıya oluşturma düğmelerinin yanında da gösterilir; kişi hangi çıktıyı indireceğini önceden görür.
- Bu yalnız adlandırma değişikliğidir: kaynak dosya, kaynak izi, proje kapsamı ve CSV/XLSX içerikleri değişmedi.
- Doğrulama: Data Hub + proje veri API odak testleri **30 geçti**; production frontend build başarılı.
- Açık iş: aynı anlaşılır sözlüğü tüm türetilmiş çıktı listesine uygulamak ve proje paketi/manifest için ayrı, test kapılı dilim açmak.

### 2026-08-25 — Revizyon Aşama 3: temiz tablo kaynağını görünür kılma (tamamlandı)

- Raporlar ekranındaki temiz veri dışa aktarma alanı artık teknik `clean sürüm` yerine `Temizlenecek kaynak` ifadesini kullanır. Seçim listesinde kaynak veri setinin adı, kayıt sayısı ve oluşturulma tarihi görünür.
- Kullanıcı dosya oluşturmadan önce “hangi kaynağın temizlenmiş halini” indireceğini ve kayıt sayısını görür. CSV/XLSX dosya adı da proje adı yerine kaynak adıyla `Kaynak adı — temiz veri` biçiminde oluşturulur.
- Temiz sürüm listesi API'si kaynak veri setinin kullanıcı adıyla döner; proje kapsamı kontrolü korunur. Test doubles içinde dönüşüm geçmişi sorgusunu gereksiz yere gerçek veritabanına bağlayan izolasyon sorunu düzeltildi.
- Doğrulama: backend dışa aktarma + kaynak temiz çıktı paketi **9 geçti**; Reports/Data Hub frontend paketi **31 geçti**; production frontend build başarılı. API imajı güncellendi ve health durumunda.
- Sonraki küçük dilim: proje içindeki bütün indirilebilir dosyaları tek bir sade listede türü, kaynağı ve içeriğiyle göstermek; ZIP/manifest tasarımını ardından eklemek.

### 2026-08-25 — Revizyon Aşama 3: indirilebilir çıktı listesi sadeleştirmesi (tamamlandı)

- Raporlar ekranındaki tek proje-kapsamlı çıktı listesi artık yalnız `PDF/XLSX/CSV` teknik türünü göstermiyor. Her satır, kullanıcı dilinde dosyanın ne olduğunu açıklar: `Kanıt ve yönetici raporu`, `Görsel veya belgeden okunan metin` veya `Temizlenmiş tablo verisi`.
- Açıklama, dosyanın ne içerdiğini ve kaynak dosyanın korunup korunmadığını belirtir. Bu sınıflandırma yalnız kayıtlı çıktı adına/türüne dayanır; başka projenin kaynağıyla ilgili bir varsayım yapılmaz.
- Boş durum da “rapor yok” yerine “indirilebilir çıktı yok” olacak şekilde düzeltildi; temiz veri dosyaları ile raporların aynı proje altında listelendiği açıkça söyleniyor.
- Doğrulama: Reports/API/Data Hub frontend paketi **32 geçti**; production frontend build başarılı. API, web ve worker yerel ortamda ayakta; API healthy.
- Sonraki küçük dilim: kullanıcı seçtiğinde bütün proje çıktılarının ZIP paketi ve manifest özeti. Bu, mevcut dosyaları değiştirmeyen yeni, ayrı bir çıktı türü olarak tasarlanacak.

### 2026-08-25 — Revizyon Aşama 3: proje çıktı paketi ve manifest (tamamlandı)

- Raporlar ekranına `Tüm çıktıları tek dosyada indirin` alanı eklendi. Kullanıcı isterse, seçili projedeki mevcut CSV/XLSX/PDF çıktılarını tek bir ZIP dosyası olarak hazırlayabilir.
- ZIP içindeki `manifest.json`; her dosyanın adı, paketteki yolu, türü, oluşturulma zamanı, boyutu ve SHA-256 doğrulama özetini taşır. Böylece kullanıcı veya başka bir araç paketin ne içerdiğini doğrulayabilir.
- Paket yalnız seçili projenin tamamlanmış çıktılarından oluşur. Eski ZIP paketleri yeniden pakete alınmaz; paket boşsa oluşturulmaz; eksik dosya varsa sessizce atlanmaz ve kullanıcıya hata verilir.
- ZIP indirme MIME türü eklendi. Arayüzde ZIP dosyası `Proje paketi` olarak açıklanır ve paket oluşturulduktan sonra aynı proje listesinden indirilebilir.
- Doğrulama: proje paketi servis + API/indirme/izolasyon + dışa aktarma paketi Docker içinde **10 geçti**; frontend Reports API/UI paketi **14 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki aşama: Aşama 4 için yalnız uyumlu tablolarda çoklu kaynak bağlantı önerisini tekrar gözden geçirmek. Mevcut ana veri planı/inceleme akışı korunacak, nitel görsel/PDF kaynaklar ana tabloya zorlanmayacak.

### 2026-08-25 — Revizyon Aşama 4: doğrulanmış bağlantı olmadan birleştirmeyi engelleme (ilk dilim tamamlandı)

- Ana veri planında bir tutarsızlık düzeltildi: AI veya güvenli geri dönüş bir bağlantıyı önerebilse bile, mevcut satırlarda yeterli eşleşme kapsamı, bire bir kayıt ilişkisi ve alan uyumu tekrar doğrulanmadan bu kaynak artık “eklenebilir” olarak gösterilmiyor.
- Zayıf/eksik eşleşme görüldüğünde kaynak ana tabloya katılmaz; plan özetinde önce bağlantının incelenmesi gerektiği açıkça yazılır. Böylece kullanıcı onaya bastıktan sonra beklenmedik hata almak yerine, neden henüz birleşim yapılamadığını baştan görür.
- Güvenli bağlantılar için kapsam oranı, ilişki türü ve teknik kanıt plan verisinde korunur. Görsel/PDF yorum ve metin kaynakları uygun tablo olmadıkça bu akışa giremez; nitel analiz kapsamlarında kalır.
- Doğrulama: ana veri planı, düşük kapsamlı AI önerisi, bağlantı güvenliği ve çoklu biçim izolasyon paketi Docker içinde **18 geçti**; Data Hub frontend testi **20 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki küçük dilim: ana veri planı kartında “neden eklenmedi / neyi doğrulamalısınız” bilgisini yapılandırılmış ve daha görünür hale getirmek.

### 2026-08-26 — Revizyon Aşama 4: ayrı tutulan kaynakların açıklanması (tamamlandı)

- Ana veri planı artık yalnız güvenli biçimde eklenebilecek tabloları göstermiyor; henüz eklenmeyen kaynakları da ayrı bir bölümde görünür kılıyor. Kullanıcı bu kaynakların analizden kaybolmadığını, yalnızca ana tabloya katılmalarının güvenli bulunmadığını açıkça görür.
- Her ayrı tutulan kaynak için kullanıcı dilinde somut gerekçe üretildi: ortak kimlik alanı bulunmaması, düşük eşleşme oranı, satırları çoğaltabilecek tekrarlar, uyumsuz veri biçimi veya dönem uyumsuzluğu. Açıklama, teknik kimlik/ham değer göstermeden sonraki kontrolü de anlatır.
- AI önerisi artık zayıf bir bağlantıyı eklenebilir gibi gösteremez; frontend'e gönderilen `deferred_connections` kaydı, gerekçe ve güvenli bağlantı ölçüleriyle birlikte proje kapsamını korur. Kaynaklar ana tabloya katılmasa da sonraki nitel/nicel analiz aşamasında projede kalır.
- Doğrulama: Data Hub frontend testi **20 geçti**; production frontend build başarılı. Ana veri planı, düşük kapsamlı AI önerisi, bağlantı güvenliği ve çok biçimli proje E2E paketi Docker içinde **18 geçti**; API health `ok`.
- Sonraki aşama: Aşama 5'te yorum görselleri/PDF metni gibi nitel kaynakları PII korumasıyla inceleyen ajanları, sayısal tablo bulgularıyla yalnız kanıt olduğunda ilişkilendirmek.

### 2026-08-26 — Revizyon Aşama 5: nitel kaynakların doğrulanmış ilk incelemesi (ilk dilim tamamlandı)

- AI analiz planlayıcısı artık okunabilir metin alanı bulunan bir kaynakta nitel incelemeyi atlayamıyor. Görselden OCR ile gelen yorumlar ve PDF metinleri de aynı `text` alanı yolundan geçtiği için, proje içinde bu kaynaklar sayısal tablo analizinden bağımsız olarak incelenebiliyor.
- Yeni `qualitative.review.v1` doğrulayıcısı; okunabilir metin sayısını, kişisel bilgi maskelenen kayıt sayısını ve tekrar eden ifadeleri hesaplıyor. PII e-posta/telefon bilgisi hem tek hücrede hem metin içindeyken maskeleniyor; ham yorum veya kişi bilgisi analiz kanıtına yazılmıyor.
- Nitel içgörü taslağı, “hangi ifade kaç yorumda tekrar etti” bilgisini açıkça anlatır; bu sonuçtan memnuniyet, satış etkisi veya neden-sonuç çıkarmaz. Kullanıcıya kaynak yorumları açıp bağlamı kontrol etmesi gerektiği söylenir.
- Eşit sıklıktaki ifadelerin sıralaması deterministik hale getirildi; aynı proje/veri aynı nitel özeti üretir.
- Doğrulama: nitel inceleme, PII maskeleme, agentic execution, içgörü ve planlama test paketi Docker içinde **18 geçti**; API health `ok`.
- Sonraki küçük dilim: aynı projedeki nitel kaynak sonuçlarını, sayısal bulgularla yalnız ortak kapsam/kanıt olduğunda ilişkilendiren bir kaynak kapsam kaydı ve kullanıcı görünümü eklemek.

### 2026-08-26 — Revizyon Aşama 5: kaynak kapsamı ve kanıtsız ilişkiyi engelleme (tamamlandı)

- Her agentic analiz çalışmasına `source_scope` eklendi. Kayıt; bu bulguda gerçekten kullanılan kaynağı ve aynı projede olup bu bulguya bağlanmayan diğer kaynakları ayrı tutar.
- İçgörü taslağının kanıtında ve iz bilgisinde aynı kaynak kapsamı korunur. Arayüz, “Bu bulguda kullanılan kaynak” satırında dosyayı görünür kılar; başka proje kaynağı varsa bu bulguya bağlanmadığını açıklar.
- Bu, örneğin satış tablosundan çıkan bir bulgunun müşteri yorumlarıyla doğrulanmış ilişki varmış gibi görünmesini engeller. İleride nitel–nicel ilişki ancak ortak tarih/ürün/kategori gibi kanıtlanmış bir kapsam bulunduğunda kurulabilir.
- Doğrulama: iki kaynaklı proje üzerinden kaynak kapsamı ve izolasyon testi, nitel inceleme, agentic içgörü ve planlama paketi Docker içinde **19 geçti**; frontend API/Data Hub paketi **30 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki küçük dilim: nitel ve sayısal bulgular arasında yalnız uyumlu, doğrulanabilir ortak kırılım varsa ilişki öneren güvenli bağlam denetimi.

### 2026-08-26 — Revizyon Aşama 5: doğrulanmış ortak bağlam önerisi (tamamlandı)

- Aynı proje içindeki iki kaynak için yeni ortak bağlam denetimi eklendi. Yalnız aynı adla bulunan zaman/kategori türü bir alanın iki tarafta da yüksek kapsama oranıyla örtüşmesi durumunda ilişki önerisi gösterilir.
- Bu denetim satırları birleştirmez, yorumlardan satış etkisi çıkarmaz ve nedensellik iddiası üretmez. Kullanıcıya yalnız “bu iki kaynak aynı dönem veya kırılım üzerinden birlikte incelenebilir” bilgisini verir.
- Düşük kapsama, farklı alan adı veya genel metin benzerliği bağ sayılmaz. Bu nedenle yorum görselleri, gerçek ortak tarih/kategori alanı yoksa sayısal tablo bulgusuna iliştirilmez.
- İçgörü taslağında bulunan ortak bağlam, kaynak adı, ortak alan ve örtüşme oranı ile görünür; yanında bunun neden-sonuç anlamına gelmediği açıkça yazılır.
- Doğrulama: ortak bağlam servisinin yüksek/düşük kapsam testleri ve iki kaynaklı proje izolasyon paketi Docker içinde **15 geçti**; frontend API/Data Hub paketi **30 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki küçük dilim: proje düzeyinde tüm uygun kaynakları ayrı ayrı çalıştırıp, hangi kaynağın tamamlandığını/beklediğini kullanıcıya tek “Tüm kaynakları analiz et” akışında göstermek.

### 2026-08-26 — Revizyon Aşama 5: tüm kaynakları ayrı analiz et akışı (tamamlandı)

- Proje düzeyinde yeni `Tüm kaynakları analiz et` eylemi eklendi. CSV/Excel tablosu, okunabilir yorum görseli ve metin PDF gibi analize uygun her kaynak kendi agentic işi ve kanıt paketiyle ayrı ayrı çalışır; sistem bu eylemde kaynakları birleştirmez.
- Veri merkezindeki sonuç paneli, hangi kaynaklarda doğrulanmış kontrollerin tamamlandığını ve hangi kaynakların önce doğrulanması gerektiğini aynı yerde, anlaşılır gerekçelerle gösterir. Seçili kaynak eylemi de netleştirilerek `Seçili kaynağı analiz et` oldu.
- Tablo adayı, okunamayan veya boş dosyalar sessizce atlanmaz: toplu akışın “Önce doğrulanması gereken kaynaklar” bölümünde nedenleriyle görünür.
- Doğrulama: toplu kaynak analizini içeren backend dosyası **5 geçti**; ilgili nitel içgörü/kaynak bağlam paketi **11 geçti**; frontend API/Data Hub paketi **31 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki küçük dilim: her kaynak işinin ürettiği doğrulanmış içgörüleri proje İçgörüler ekranında kaynak adı ve kapsamıyla birlikte listelemek; nitel/nicel bulguları yalnız kanıtlanmış ortak bağlam varsa yan yana sunmak.

### 2026-08-26 — Revizyon Aşama 5: kaynak-bazlı otomatik içgörüler (tamamlandı)

- `Tüm kaynakları analiz et` akışında başarılı biçimde incelenen her kaynak artık yalnız kendi doğrulanmış hesap/kanıt paketinden kalıcı bir içgörü oluşturur. Satış tablosu ile yorum görseli veya PDF metni tek içgörüde karıştırılmaz.
- Aynı kaynak için toplu analiz yeniden çalıştırılırsa daha önce bu akışın oluşturduğu içgörü yeniden kullanılır; gereksiz kopya içgörü oluşturulmaz. Yeni bir veri sürümü/kaynağı ise ayrı bir kanıt ve içgörü olarak korunur.
- İçgörüler ekranındaki her kart, hangi dosyadan üretildiğini `Kaynak` satırında açıkça gösterir. Kanıt görünümünde kaynak kapsamı kullanıcı dilinde görünür; uygulama içi otomasyon etiketi gösterilmez.
- Bir kaynak teknik olarak incelenebilse bile tek başına anlamlı/doğrulanmış içgörü üretmeye yetecek kanıt yoksa proje analizi başarısız olmaz; kaynak tamamlandı görünür, içgörü eklenmez. Bu durum başka kaynaklarla yapay biçimde doldurulmaz.
- Doğrulama: toplu analizde iki kaynak için kalıcı içgörü üretimi, tekrar çalıştırmada aynı içgörü kimliğinin kullanılması ve proje izolasyonu dahil backend paketi **16 geçti**; frontend API/İçgörüler paketi **17 geçti**; production frontend build başarılı; API health `ok`.
- Sonraki küçük dilim: bu kaynak-bazlı içgörüleri ana sayfada proje özeti olarak yan yana göstermek ve yalnız doğrulanmış ortak bağlam olduğunda iki kaynaklı karşılaştırmayı isteğe bağlı bir görünüm olarak sunmak.

### 2026-08-26 — Revizyon Aşama 5: ana sayfada proje kaynak özeti (tamamlandı)

- Seçili bir proje varken ana sayfaya `Proje özeti` eklendi. Özet, doğrulanmış bulguları kaynak dosya adıyla birlikte listeler; kullanıcı böylece bir sonucun satış tablosundan mı, yorum dosyasından mı veya başka bir kaynaktan mı geldiğini ilk bakışta görür.
- Özet, kaynakları tek bir yapay sonuçta birleştirmez. Her bulgunun yalnız kendi doğrulanmış kanıtına dayandığı açıkça belirtilir; sadece kanıtlanmış ortak bağlam sonraki bir karşılaştırma görünümünde ele alınabilir.
- Sağdaki `Sıradaki iş` bölümü gerçek proje durumuna göre değişir: onay bekleyen karar varsa incelemeye yönlendirir; içgörü varsa kanıtlı bulgulara; hiç bulgu yoksa veri ekleme ve analize yönlendirir.
- Seçili proje görünümündeki eski, yinelenen içgörü ve karar kartları gizlendi. Proje listesi korunarak kullanıcı farklı projeye hızlıca geçebilir.
- Doğrulama: yeni proje özeti ve ana sayfa testleri **6 geçti**; production frontend build başarılı. Yerel uygulamada `Eylül 2026 satış analizi` seçiliyken kaynak/bulgu görünümü doğrulandı; `İncele` eylemi İçgörüler sayfasına doğru yönlendi.
- Sonraki küçük dilim: yalnız ortak zaman/kategori bağlamı doğrulanmış iki kaynak için isteğe bağlı karşılaştırma görünümü; doğrulanmamış kaynaklar için ise karşılaştırma önerisi hiç gösterilmeyecek.

### 2026-08-26 — Revizyon Aşama 5: doğrulanmış ortak bağlamı ana sayfada gösterme (tamamlandı)

- Ana sayfa proje özetine `Aynı kırılımda incelenebilecek kaynaklar` bölümü eklendi. Bu bölüm yalnız içgörünün kanıt izinde `CONTEXT_CONFIRMED` durumunda ve ortak alan/kapsam bilgisi bulunduğunda görünür.
- Öneri iki kaynak adını, ortak alanı ve kapsama oranını kullanıcı dilinde gösterir. Açık metin, bu işlemin kaynakları birleştirmediğini ve neden-sonuç iddiası taşımadığını belirtir.
- Ortak alan doğrulanmamışsa, düşük kapsama varsa veya kaynaklar yalnız genel metin benzerliği taşıyorsa kullanıcıya karşılaştırma önerisi gösterilmez.
- Doğrulama: proje özeti, ana sayfa ve İçgörüler testleri **13 geçti**; production frontend build başarılı. Test, doğrulanmış ortak bağlamda önerinin göründüğünü; bağlam yokken görünmediğini kapsar.
- Sonraki aşama: Aşama 6 kapsamında Kanıta Sor yanıtlarını seçili içgörünün kaynağı, kapsamı, sınırlılıkları ve kullanıcı dostu önerisiyle daha anlaşılır hale getirmek.

### 2026-08-26 — Revizyon Aşama 6: Kanıta Sor için sade, kaynak-bağlamlı yanıt deneyimi (tamamlandı)

- Kanıta Sor ekranı artık yanıt üretilmeden önce hangi kaynak dosyanın ve hangi doğrulanmış bulgunun kullanılacağını açıkça gösterir. Aynı metin, başka proje, şirket veya ham verinin kullanılmayacağını da belirtir.
- Veri analizi deneyimi olmayan kullanıcılar için üç sade örnek soru eklendi. Bir örneğe tıklamak soru alanını doldurur; kullanıcı isterse metni değiştirebilir.
- Model istemi, kullanıcının sorusuna ilk cümlede doğrudan cevap verilmesini; kanıtın cevaplayamadığı sorularda tahmin yerine sınırın açıkça belirtilmesini ister. Kanıt dışı sayı, kişisel veri ve nedensellik engelleri korunur.
- Yanıt alanında kaynak ve bulgu tekrar görünür; ardından kullanıcı dilindeki “ne yapmalısınız / ne gördük / neye dayanıyor / dikkat edilmesi gerekenler” yapısı sunulur.
- Doğrulama: Insights/Project overview frontend paketi **9 geçti**; production frontend build başarılı. Prompt, AI açıklama servisi ve proje/PII izolasyon API paketi Docker içinde **9 geçti**; API health `ok`. Yerel arayüzde seçili kaynak bağlamı ve örnek soru tıklaması doğrulandı.
- Sonraki aşama: çok biçimli kaynak, temiz çıktı, proje bağlamı, içgörü, rapor ve karar akışlarının tek bir uçtan uca senaryoda yeniden doğrulanması; hata varsa düzeltme.

### 2026-08-26 — Son uçtan uca doğrulama turu (tamamlandı)

- Docker içindeki geniş senaryo paketi; CSV, Excel, JSON, PDF ve görsel kaynakların projeye alınmasını, güvenli önizlemeyi, temiz çıktı indirmeyi, ana veri planını, proje izolasyonunu, agentic analizi, nitel incelemeyi, içgörüyü, rapor/çıktıyı, karar akışını ve Kanıta Sor API'sini birlikte çalıştırdı. Tüm testler geçti; servis sağlık kontrolü `ok` döndü.
- Frontend'in tamamı yeniden çalıştırıldı: **16 test dosyası / 84 test geçti**. TypeScript üretim derlemesi de başarıyla tamamlandı.
- Canlı yerel arayüzde `Eylül Demo Teknoloji / Eylül 2026 satış analizi` seçiliyken proje bağlamı, kaynak-bazlı bulgu, İçgörüler geçişi ve Kanıta Sor ekranı kontrol edildi. Örnek soru, seçilen doğrulanmış bulguya göre etkinleşti ve yanıt yalnız `eylul_2026_satis_demo` kaynağı ile `Gelir performans özeti` kanıtını kullanarak üretildi.
- Bu turda işlevsel hata bulunmadı; bu nedenle kod değişikliği gerekmedi. Kullanıcıya ait kaynaklar veya `.env` içeriği okunmadı ya da dışarı aktarılmadı.
- Sonraki çalışma: yeni bir ürün talebi veya gerçek kullanıcı verisiyle gözlemlenen somut hata gelirse, aynı proje kapsamı ve kaynak kanıtı kuralları korunarak ilgili bileşen üzerinde ilerlenir.

### 2026-08-27 — Kanıt ayrıntısında teknik otomasyon etiketini gizleme (tamamlandı)

- İçgörülerin `Kanıtı ve hesabı göster` ayrıntısında kullanıcıya anlam ifade etmeyen `auto_generated_by` otomasyon izinin görünmesi engellendi. Kullanıcı artık yalnız veri sürümü, filtreler, hesaplama ve kaynak kapsamı gibi sonucu değerlendirmesine yardım eden bilgileri görür.
- Bu değişiklik, doğrulama kaydını veya kaynak kapsamını silmez; yalnız iç teknik çalışma etiketini kullanıcı yüzeyinden kaldırır.
- Doğrulama: İçgörüler bileşen testi **6 geçti**; production frontend build başarılı.

## Operasyonel notlar

- `.env` içeriğini okumayın veya kaydetmeyin; API anahtarları yalnız environment üzerinden kullanılmalı.
- Repo bu ortamda Git deposu olarak algılanmıyor; commit/branch varsaymayın.
- Local servisleri güncel kodla başlatmak için:

```bash
docker compose up -d --build api web worker
```

- Dış staging/Railway kurulumu yapılmadı. Local geliştirme ve staging yapılandırması hazırdır; gerçek cloud kaynakları için kullanıcı hesabı/hedef altyapı erişimi gerekir.
