# NVIDIA Tabanlı Kanıt-Odaklı Agent Katmanı Tasarımı

## Amaç

Truven'in mevcut deterministik analiz, doğrulama ve proje-bağlamlı veri akışına NVIDIA API Catalog üzerinden erişilen bir LLM yorumlama katmanı eklemek. LLM hesap yapmaz, ham veri görmez ve keyfi kod çalıştırmaz. Görevi, yalnızca doğrulanmış kanıtı kullanıcıya açıklamaktır.

İlk kullanıcı değeri, seçili projedeki doğrulanmış içgörünün doğal dilde açıklamasıdır. Serbest metinli Ask AI, aynı güvenlik sınırlarını kullanarak ikinci teslim diliminde eklenir.

## Kapsam ve Sınırlar

### Kapsamda

- NVIDIA API Catalog için backend-only, OpenAI-uyumlu provider adapter.
- `.env` üzerinden sağlayıcı, API anahtarı, endpoint, model, timeout ve çıktı token sınırı yapılandırması.
- Mantıksal `Data`, `Analysis` ve `Insight` agent rolleri ile kalıcı Orchestrator akışına uyumlu rol sözleşmeleri.
- Doğrulanmış içgörüden türetilen, proje-scope'lu ve PII'siz Evidence Package.
- Insight Agent metninin şema, kanıt ve politika doğrulaması.
- Prompt, model, girdi kanıt özeti, yanıt durumu, hata kodu ve zaman bilgisini taşıyan kalıcı AI açıklama kaydı.
- Provider stub'ı, politika, proje izolasyonu, timeout ve hata senaryoları için birim/entegrasyon testleri.

### Kapsam Dışı

- Ham dosya, satır seviyesi veri veya PII'ın LLM'e gönderilmesi.
- Modelin serbest SQL, Python, shell veya ağ erişimi elde etmesi.
- Model çıktısından yeni sayı, güven skoru veya nedensellik sonucu üretmek.
- İlk dilimde otomatik aksiyon alma, dış sisteme yazma veya serbest tool-call.
- Gerçek API anahtarının kaynak koda, test fixture'ına, Docker image'a veya frontend bundle'ına yazılması.

## Yapılandırma Sözleşmesi

Uygulama anahtarsızken deterministik deneyim normal çalışmaya devam eder. AI özellikleri güvenli biçimde `unavailable` olur. Gerçek sağlayıcı yalnızca aşağıdaki ortam değişkenleri eksiksiz olduğunda etkinleşir:

```env
TRUVEN_LLM_PROVIDER=nvidia
TRUVEN_LLM_API_KEY=
TRUVEN_LLM_BASE_URL=https://integrate.api.nvidia.com/v1
TRUVEN_LLM_MODEL=
TRUVEN_LLM_TIMEOUT_SECONDS=45
TRUVEN_LLM_MAX_OUTPUT_TOKENS=900
```

`TRUVEN_LLM_API_KEY` yalnız API ve worker container'larına geçirilir. Frontend hiçbir AI sırrını okumaz. Sağlayıcı/model değeri eksik veya destek dışıysa startup bozulmaz; yalnızca AI çağrısı yapılandırılmış, açıklanabilir bir `LLM_NOT_CONFIGURED` sonucu döndürür.

## Mantıksal Agent Rolleri

Roller ayrı mikroservis değildir. Her biri ayrı bir input/output şeması, prompt ve izin kümesi olan stateless görevdir; durable Orchestrator bunları kalıcı job/checkpoint bağlamında çağırır.

| Rol | Girdi | Yetki | Çıktı |
| --- | --- | --- | --- |
| Data Agent | profil/kalite sonuçları | yalnız deterministic veri araçları | kalite ve review önerileri |
| Analysis Agent | onaylı dataset/connection bağlamı | yalnız allowlist analiz araçları | hipotez ve ölçülmüş sonuç |
| Verifier | araç çıktıları | deterministik kurallar | yayınlanabilir Evidence Package veya ret |
| Insight Agent | yalnız doğrulanmış Evidence Package | NVIDIA LLM'e metin isteği | yapılandırılmış açıklama taslağı |

İlk teslimde Data, Analysis ve Verifier mevcut deterministic akışları temsil eden rol sözleşmeleri olarak korunur. Canlı LLM çağrısı yalnız Insight Agent'ta başlar. Böylece modelin yorum katmanı bağımsız, test edilebilir ve geri alınabilir olur.

## Veri Akışı ve Güvenlik Kapıları

1. Kullanıcı seçili projede doğrulanmış bir içgörüyü açar ve “AI ile açıkla” eylemini başlatır.
2. Backend, insight'ın proje/workspace sahipliğini doğrular.
3. Evidence builder; sayı allowlist'i, kapsam, dönem, güven, sınırlılıklar, önerilen ek veri ve trace referanslarından PII'siz bir paket oluşturur.
4. PII bulgusu veya eksik kanıt varsa süreç fail-closed durur; modele istek gönderilmez.
5. Insight Agent, sabit sistem talimatı ve şemalı kullanıcı içeriğiyle NVIDIA adapter'ına istek yapar.
6. Yanıt JSON şemasına, sayı allowlist'ine, kapsam/sınırlılık zorunluluğuna ve nedensellik politikasına göre doğrulanır.
7. Başarılı yanıt, insight ve project kimliğiyle kalıcı kayda yazılır; kullanıcıya kaynak içgörü/kanıt bağlantısıyla gösterilir.
8. Sağlayıcı hatası, timeout veya doğrulama reddi; ham veri ya da gizli anahtar içermeyen kodla kaydedilir ve kullanıcıya tekrar deneme seçeneği sunulur.

## API ve Kalıcılık

İlk dilim, tek bir proje-scope'lu işlem sunar:

`POST /api/projects/{project_id}/insights/{insight_id}/ai-explanations`

Yanıt `pending`, `completed`, `rejected` veya `unavailable` durumlarından birini döndürür. Completed sonuç; kısa açıklama, sınırlılıklar, önerilen sonraki kontrol, kaynak evidence referansı ve oluşturulma zamanını içerir.

Yeni kalıcı kayıt, en az şunları taşır: kimlik, workspace/project/insight kimlikleri, provider/model, prompt sürümü, evidence hash'i, durum, güvenli yanıt JSON'u, hata kodu, istek ve tamamlanma zamanları. API anahtarı, ham prompt ve ham satır verisi saklanmaz.

Ask AI ikinci dilimde aynı kayıt modelini `question`, `answer` ve kaynak insight/evidence referanslarıyla genişletir. Yanıt sadece mevcut seçili projeden kaynak kullanabilir.

## Kullanıcı Deneyimi

İçgörü detayında `AI ile açıkla` eylemi görünür. AI yapılandırılmamışsa buton gizli bilgi vermeden devre dışı görünür ve tooltip'te “Yapay zekâ bağlantısı henüz yapılandırılmadı” yazar. İstek sırasında eylem yüklenir; sonuç kısa bir özet olarak açılır. Kanıt, güven ve sınırlılık alanları AI metninden ayrı ve her zaman görünür kalır.

Modelin ürettiği metin “Doğrulanmış kanıttan üretilen açıklama” etiketiyle belirtilir. Bu metin yeni bir bulgu veya doğrulanmış içgörü yerine geçmez.

## Hata ve Geri Dönüş Davranışı

- Eksik yapılandırma: `LLM_NOT_CONFIGURED`; deterministik ekranlar çalışır.
- Sağlayıcı 429/5xx veya timeout: `LLM_TEMPORARILY_UNAVAILABLE`; güvenli retry eylemi sunulur.
- Geçersiz model/anahtar: `LLM_CONFIGURATION_ERROR`; yalnız sunucu logunda teşhis detayı tutulur.
- PII, kanıt veya politika ihlali: `LLM_OUTPUT_REJECTED`; cevap yayınlanmaz.
- Proje ya da insight scope uyuşmazlığı: 404/izin hatası; diğer projenin verisine erişim imkânsızdır.

## Test Stratejisi ve Kabul Kriterleri

- Anahtar yokken backend başlar, AI API'si `unavailable` döner ve mevcut analiz/insight testleri bozulmaz.
- Fake NVIDIA provider, yalnız maskelenmiş Evidence Package aldığını kanıtlar.
- PII, allowlist dışı sayı ve nedensel iddia içeren yanıtlar kaydedilmez.
- Farklı şirket/projeye ait insight için AI açıklaması okunamaz veya oluşturulamaz.
- Timeout, 429 ve 5xx cevapları kullanıcıya güvenli hata verir; anahtar/log içeriği sızmaz.
- Gerçek anahtar eklendiğinde, seçilen endpoint'e düşük maliyetli bir readiness smoke testi başarılı olur; gerçek test verisi ya da PII gönderilmez.

## Teslim Sırası

1. Config + NVIDIA adapter + fake provider + testler.
2. Evidence builder + output validator + kalıcı AI açıklama modeli/migration.
3. Orchestrator role contract + açıklama job'ı + API.
4. Insight UI eylemi ve proje-scope'lu sonuç gösterimi.
5. Ask AI soru/cevap dilimi.
6. Anahtar eklenmeden tüm sahte-provider kontrolleri; anahtar eklendikten sonra tek güvenli smoke test.
