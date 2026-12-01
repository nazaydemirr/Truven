# Ürün Gereksinimleri Dokümanı (PRD)
## Truven
### Karmaşık veriden, kanıtlanmış içgörüye.

| Alan | Değer |
|---|---|
| Doküman durumu | Taslak v1.1 — Teknik riskler giderilmiş, inceleme için hazır |
| Hazırlayan | Ürün Yönetimi |
| Kaynak | Nazlıcan Aydemir — "Nihai Ürün Tanımı", Ağustos 2026 |
| Son güncelleme | Ağustos 2026 |
| Ürün adı | Truven |
| Slogan | Karmaşık veriden, kanıtlanmış içgörüye. |
| Hedef sürüm | MVP (Faz 1) |

---

## 1. Yönetici Özeti

Kurum içi birimler (satış, pazarlama, İK, müşteri deneyimi, stok/satın alma vb.) verilerini analiz etmek için ya veri ekibine bağımlı kalıyor ya da Excel'de manuel, tekrarlanabilir olmayan analizler üretiyor. Bu bağımlılık zinciri; satış müdürünün "neden düştük" sorusuna cevabı 3-5 iş günü sonra, çoğunlukla tek bir grafik ve sınırlı açıklamayla almasına yol açıyor.

Truven, kullanıcının yüklediği ham veriyi (Excel, CSV, PDF, görsel) otonom biçimde anlayan, temizleyen, kalite kontrolünden geçiren, veri setleri arasındaki anlamlı bağlantıları deterministik yöntemlerle test eden ve sonucu kanıt, güven skoru, sınırlılık ve öneriyle birlikte sunan self-service bir agentic data intelligence platformudur. Ürün tek bir departmana kilitlenmez; merkezde veri ve kullanıcının hedefi vardır.

MVP'nin başarı kriteri nettir: bir kullanıcı gerçek bir Excel/CSV veya Google Drive dosyasıyla başlayıp, verisini temizlenmiş ve izlenebilir hale getirebiliyor, en az iki veri seti arasında güvenilir bağlantı kurabiliyor ve hesapla doğrulanmış kanıtlı bir içgörü alabiliyorsa çekirdek ürün çalışıyor demektir.

---

## 2. Problem Tanımı

**Bugünkü durum:**
- Birim yöneticilerinin çoğu SQL/Python bilmiyor; her analiz talebi veri/BI ekibine bilet açmayı gerektiriyor.
- Mevcut BI araçları (sabit dashboard'lar) önceden tanımlanmış sorulara cevap veriyor; kullanıcının o an aklındaki spesifik soruya ("stok düşüşü satışı mı sınırladı?") cevap vermiyor.
- Genel amaçlı LLM/chatbot çözümleri ham veriyi doğrudan modele veriyor; bu hem hesaplama hatası hem de uydurma (hallucination) riski taşıyor — özellikle sayısal iddialarda.
- Farklı birimlerin verileri (satış, pazarlama, stok) birbirinden izole duruyor; aralarındaki ilişki elle, ad-hoc şekilde kuruluyor ve genellikle hiç kurulmuyor.

**Sonuç:** Karar vericiler ya geç ve pahalı (veri ekibi üzerinden) ya da hızlı ama güvenilmez (serbest metin chatbot) iki seçenek arasında sıkışıyor.

**Fırsat:** Deterministik hesaplama katmanı ile LLM'in doğal dil yorumlama gücünü birleştiren, "kanıt zorunlu" bir mimari kurarak hem hız hem güvenilirlik sağlamak.

---

## 3. Ürün Vizyonu ve Değer Önerisi

**Tek cümlede ürün:** Kullanıcı verisini verir; sistem verinin ne olduğunu anlar, yapılandırır, temizler, kalite kontrolünden geçirir, veriler arasındaki anlamlı bağlantıları test eder ve sonuçları kanıt, güven, sınırlılık ve önerilerle birlikte sunar.

**Değer zinciri:**

```
Messy Data → Trusted Data → Analysis → Evidence-backed Insight
```

**Ürün ne değildir (konumlandırma sınırları):**
- Genel amaçlı bir BI aracının tüm özelliklerini ilk sürümde kopyalayan bir platform değildir.
- LLM'e Excel verip serbest metin cevap alınan basit bir chatbot değildir.
- Her departman için ayrı sabit analiz ekranları olan dikey bir ürün değildir.
- Veri yetersizken neden-sonuç uyduran otomatik bir karar motoru değildir.

---

## 4. Hedef Kullanıcı ve Personalar

**Ana persona:** Kendi biriminin verisiyle karar veren, ancak her analiz için veri ekibine bağımlı kalmak istemeyen birim yöneticisi / ekip lideri / operasyonel karar verici. SQL veya Python bilgisi gerektirmez.

| Birim | Örnek girdi | Beklenen çıktı |
|---|---|---|
| Satış | Satış, ürün, müşteri, bölge verileri | Trend, ürün performansı, düşüş ve anomaliler |
| Pazarlama | Kampanya, kanal, reklam, dönüşüm verileri | Kanal performansı, reklam↔satış ilişkileri |
| İK / Operasyon | Giriş-çıkış, vardiya, süreç kayıtları | Süre, eksik kayıt, yoğunluk, operasyon eğilimi |
| Müşteri Deneyimi | Yorum, anket, ekran görüntüsü | Duygu, konu, tekrar eden şikayet, tema |
| Stok / Satın Alma | Stok, fiyat, tedarikçi, sipariş | Stok-satış ilişkisi, fiyat değişimi, risk |
| Yönetim | Birden fazla birim verisi | Özet bulgular, çapraz ilişkiler, karar desteği |

**Konumlandırma notu:** Ürün "şirket içindeki herkes için" belirsiz bir genel AI aracı değildir; veriyle karar alan iş birimlerine yönelik self-service veri zekası katmanıdır.

---

## 5. Kullanıcı Hikayeleri (Temsili Örnekler)

1. Satış müdürü olarak, elimdeki Excel dosyasını yüklediğimde sistemin kolonları otomatik tanımasını istiyorum ki manuel şema eşleme yapmak zorunda kalmayayım.
2. Operasyon lideri olarak, sistemin düşük güvenli veri dönüşümlerini bana onaya sunmasını istiyorum ki hatalı otomatik düzeltmeler veri kalitesini bozmasın.
3. Pazarlama yöneticisi olarak, reklam harcaması ile satış arasında gerçek bir ilişki olup olmadığını, kaç kayıt ve hangi dönem üzerinden hesaplandığını görerek öğrenmek istiyorum ki yönetime güvenilir bir sunum yapabileyim.
4. Birim yöneticisi olarak, temizlenmiş veri setini Excel/CSV olarak indirebilmek veya Google Drive'a geri kaydedebilmek istiyorum ki analiz dışı ekip arkadaşlarımla da paylaşabileyim.
5. Kullanıcı olarak, "Müş. No = customer_id" gibi bir eşlemeyi bir kez onayladığımda sistemin bunu hatırlamasını istiyorum ki her yeni dosyada aynı soruyu tekrar cevaplamayayım.
6. Yönetici olarak, bir bulgunun hangi veri, hangi hesaplama ve hangi örneklem üzerinden üretildiğini ("show your work") görebilmek istiyorum ki sonuca güvenip güvenmeyeceğime kendim karar verebileyim.

---

## 6. Uçtan Uca Kullanıcı Akışı

**Temel kural:** Kullanıcı her adımı değil, yalnızca belirsiz noktaları doğrular.

```
Kaynak Seç → Veriyi Anla → Yapılandır → Temizle → Kalite Kontrolü
    → Human Review → Clean Dataset → Analiz Planı → Analiz
    → İçgörü Üretimi → Doğrulama (Verifier) → Kanıt → Sınırlılık
    → Öneri → Rapor / Export
```

| Adım | Açıklama |
|---|---|
| 1. Yeni çalışma | Kullanıcı isterse amacını yazar (örn. "Satışların neden düştüğünü anlamak istiyorum"). Boş bırakırsa sistem analiz önerir. |
| 2. Veri içe aktarma | Dosyalar cihazdan veya Google Drive'dan gelir. Bir çalışma içinde birden fazla veri seti olabilir. |
| 3. Data Understanding | Sistem dosya türünü, kolon/alan anlamlarını, veri tiplerini ve olası anahtar alanları keşfeder. |
| 4. Structuring & Cleaning | Görsel/PDF içeriği tabloya çevrilir; tarih, tip, kolon ve kategori alanları standardize edilir. |
| 5. Data Quality | Eksik, yinelenen, tutarsız, mantıksız ve düşük güvenli kayıtlar ayrıştırılır. |
| 6. Human-in-the-loop | Yüksek güvenli işlemler otomatik uygulanır; belirsiz işlemler onay kuyruğuna (Review Queue) gider. |
| 7. Clean Dataset | Ham veri korunur; temizlenmiş veri ayrı bir sürüm olarak oluşturulur, tüm sonraki analiz bu sürüm üzerinden ilerler. |
| 8. Analiz & Insight | Sistem analiz planını çıkarır, deterministik araçlarla test eder, sonucu doğrular ve açıklanabilir içgörüye çevirir. |

---

## 7. Fonksiyonel Gereksinimler

### 7.1 Veri Kaynakları ve İçe Aktarma

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-1 | Sistem, cihazdan yüklenen .xlsx, .csv, .pdf, görsel ve ekran görüntüsü dosyalarını kabul etmelidir. | Zorunlu (MVP) |
| FR-2 | Sistem, kullanıcının Google Drive hesabından dosya seçip doğrudan çalışma alanına aktarmasına izin vermelidir. | Zorunlu (MVP) |
| FR-3 | Sistem, temizlenmiş veri setini ve PDF analiz raporunu kullanıcının Google Drive'ına geri kaydedebilmelidir. | Zorunlu (MVP) |
| FR-4 | Sistem, MVP kapsamında sürekli Drive klasör tarama veya gerçek zamanlı senkronizasyon **yapmaz**; içe aktarma kullanıcı tetiklemelidir. | Zorunlu (MVP sınırı) |
| FR-5 | Bir çalışma (workspace) içinde birden fazla veri seti eş zamanlı olarak barındırılabilmelidir. | Zorunlu (MVP) |
| FR-5a | Dosya yükleme katmanı, varsayılan olarak dosya başına 50 MB ve 1.000.000 satır limitini uygulamalı; limit aşıldığında işlem başlamadan kullanıcıya açık hata ve çözüm seçenekleri göstermelidir. Limitler konfigürasyonla değiştirilebilir olmalıdır. | Zorunlu (MVP) |
| FR-5b | MVP'de desteklenen Excel biçimleri `.xlsx`, CSV biçimleri ise UTF-8/UTF-8-BOM olmalıdır. `.xlsm`, şifre korumalı/şifreli Excel, bozuk veya parse edilemeyen CSV dosyaları desteklenmeyen ya da hatalı girdi olarak güvenli biçimde reddedilmelidir; makro çalıştırılmamalıdır. | Zorunlu (MVP) |
| FR-5c | Excel çalışma kitaplarında maksimum 15 sekme desteklenmeli; sekmeler ayrı dataset adayları olarak keşfedilmeli ve boş/uygunsuz sekmeler kullanıcıya raporlanmalıdır. | Zorunlu (MVP) |
| FR-5d | CSV içe aktarmada delimiter, quote, encoding ve header yapısı otomatik algılanmalı; güven skoru eşik altında ise sistem tahminde bulunmak yerine kullanıcıdan seçim istemelidir. | Zorunlu (MVP) |
| FR-5e | Her import için `import_id`, dosya hash'i, dosya boyutu, satır sayısı, encoding, delimiter, sheet bilgisi ve parse sonucu kaydedilmelidir. | Zorunlu (MVP) |


### 7.2 Veri Anlama (Data Understanding)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-6 | Sistem, yüklenen dosyanın türünü ve olası iş bağlamını (örn. "bu bir satış dosyası") otomatik keşfetmelidir. | Zorunlu (MVP) |
| FR-7 | Sistem, her kolonun semantik anlamını (kimlik, tarih, kategori, metrik, metin) ve veri tipini çıkarmalıdır. | Zorunlu (MVP) |
| FR-8 | Sistem, olası primary key / join key alanlarını ve zaman granülerliğini (saatlik/günlük/haftalık) tespit etmelidir. | Zorunlu (MVP) |

### 7.3 Yapılandırma ve Temizleme

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-9 | Sistem, PDF ve görsel/ekran görüntüsü içeriğini yapılandırılmış tabloya dönüştürebilmelidir (OCR/multimodal model fallback ile). | Zorunlu (MVP) |
| FR-10 | Sistem, tarih, sayısal tip, kategori ve kolon adı standardizasyonu uygulamalıdır (örn. "Iphone15" → "iPhone 15", "8/11/26" → "2026-11-08"). | Zorunlu (MVP) |
| FR-11 | Sistem, eksik değer, yinelenen kayıt, tutarsız ve mantık dışı kayıtları tespit edip ayrı bir "Quality Issues" listesinde göstermelidir. | Zorunlu (MVP) |
| FR-12 | Sistem, güven düzeyi yüksek dönüşümleri otomatik uygularken, düşük güvenli/belirsiz dönüşümleri kullanıcı onayına (Review Queue) sunmalıdır. | Zorunlu (MVP) |
| FR-13 | Sistem, ham veriyi hiçbir zaman değiştirmemeli; temizlenmiş veri ayrı, izlenebilir bir sürüm olarak saklanmalıdır. | Zorunlu (MVP) |
| FR-13a | Temizleme başlamadan önce veri kalite profili çıkarılmalı ve tahmini temizleme sonrası geçerli satır sayısı hesaplanmalıdır. Geçerli satır sayısı 100'ün veya orijinal satırların %10'unun altına düşüyorsa (hangisi daha yüksekse), otomatik temizleme durdurulmalı ve kullanıcıya "yetersiz veri" durumu sunulmalıdır. | Zorunlu (MVP) |
| FR-13b | Sistem, veri kaybını sessizce gerçekleştirmemeli; silinen/ayrıştırılan her kayıt için neden kodu ve sayı tutulmalı, kullanıcıya toplam veri kaybı oranı gösterilmelidir. | Zorunlu (MVP) |
| FR-13c | Kullanıcı, kalite sorunlarını "exclude", "keep as-is" veya "review" olarak yönetebilmeli; bu kararlar dataset sürümüne ve lineage kaydına yazılmalıdır. | Zorunlu (MVP) |


### 7.4 Temizlenmiş Veri Deneyimi (Data Hub)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-14 | Her veri seti için Original Data, Cleaned Data, Changes, Quality Issues ve Analysis olmak üzere ayrı görünüm sekmeleri bulunmalıdır. | Zorunlu (MVP) |
| FR-15 | Kullanıcı, Cleaned Data'yı uygulama içinde tablo olarak görüntüleyebilmeli, .xlsx ve .csv formatında indirebilmeli ve Google Drive'a kaydedebilmelidir. | Zorunlu (MVP) |
| FR-16 | Sistem, yapılan değişikliklerin özetini (örn. "184 tarih standardize edildi, 73 kategori eşleştirildi, 21 yinelenen kayıt bulundu, 6 kullanıcı onayı uygulandı") göstermelidir. | Zorunlu (MVP) |

### 7.5 Organizasyon Hafızası (Workspace Memory)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-17 | Kullanıcının onayladığı kolon eşlemeleri (örn. "Müş. No = customer_id"), kategori eşlemeleri ve kurumsal terim tanımları workspace hafızasına kaydedilmelidir. | Zorunlu (MVP) |
| FR-18 | Sistem, sonraki analizlerde kayıtlı eşlemeleri yeniden sormadan, güvenli şekilde tekrar kullanmalıdır. | Zorunlu (MVP) |
| FR-19 | Sistem, kullanıcının "bu içgörü yanlış/yanıltıcı" geri bildirimlerini kaydedip, ileride referans olarak kullanabilmelidir. | Zorunlu (MVP) |
| FR-19a | Her çalışma, `QUEUED`, `RUNNING`, `WAITING_FOR_REVIEW`, `PAUSED`, `FAILED`, `CANCELLED`, `COMPLETED` durumlarından birinde bulunmalı; state geçişleri backend tarafından atomik olarak kaydedilmelidir. | Zorunlu (MVP) |
| FR-19b | Human-in-the-loop onayı gerektiğinde workflow kalıcı biçimde `WAITING_FOR_REVIEW` durumuna geçmeli; ajan süreci bellek üzerinde açık tutulmamalı, kaldığı yer checkpoint ile yeniden başlatılabilmelidir. | Zorunlu (MVP) |
| FR-19c | Kullanıcı sekmeyi kapatsa veya bağlantısı kesilse bile devam edebilen işler backend worker/queue üzerinde sürmeli; kullanıcı "Cancel" seçmedikçe workflow iptal edilmemelidir. | Zorunlu (MVP) |
| FR-19d | Her uzun süren iş için timeout, retry ve idempotency politikası tanımlanmalı; aynı adım tekrar çalıştığında veri iki kez yazılmamalıdır. | Zorunlu (MVP) |


### 7.6 Bağlantı Keşfi (Connection Discovery)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-20 | Sistem, iki veri seti arasında anlamlı ve teknik olarak güvenilir bir ilişkilendirme yapılıp yapılamayacağını test etmelidir (semantik anlam, değer örtüşmesi, veri tipi uyumu, cardinality, zaman granülerliği, coverage). | Zorunlu (MVP) |
| FR-21 | Ortak kolon adı bulunması tek başına bağlantı kurmak için yeterli kabul edilmemelidir; teknik uygunluk deterministik olarak test edilmelidir. | Zorunlu (MVP) |
| FR-22 | Join güveni düşük olduğunda sistem kullanıcı onayı istemelidir. | Zorunlu (MVP) |
| FR-23 | Sistem hiçbir koşulda "bağlantı kurulabilir olmak = nedensellik" varsayımını kullanıcıya sunulan metne yansıtmamalıdır. | Zorunlu (MVP) |

### 7.7 İçgörü Motoru (Discover → Hypothesis → Test → Verify → Explain)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-24 | Sistem, veri setlerinin anlamına dayanarak iş açısından anlamlı analiz adayları (Discover) üretmelidir. | Zorunlu (MVP) |
| FR-25 | Her analiz adayı, serbest yorum yerine test edilebilir açık bir hipoteze dönüştürülmelidir. | Zorunlu (MVP) |
| FR-26 | Korelasyon, trend, lag, gruplama, karşılaştırma gibi tüm sayısal hesaplamalar yalnızca deterministik Python/SQL/istatistik araçlarıyla yapılmalıdır; LLM matematiksel hesaplama yapmamalıdır. | Zorunlu (MVP) |
| FR-27 | Verifier bileşeni; veri miktarını, eksik veri oranını, join kalitesini, outlier etkisini ve dönem tutarlılığını kontrol etmeden hiçbir sonuç kullanıcıya sunulmamalıdır. | Zorunlu (MVP) |
| FR-28 | LLM'e ham veri değil, yalnızca doğrulanmış "Evidence Package" verilmeli; nihai açıklayıcı metin bu paket üzerinden üretilmelidir. | Zorunlu (MVP) |

### 7.8 LLM Yorumlama Politikası

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-29 | LLM, deterministik analiz motorundan gelmeyen hiçbir sayıyı üretememelidir (sayı uydurma yasağı). | Zorunlu (MVP) |
| FR-30 | Deneysel/nedensel kanıt yoksa LLM "neden oldu" değil, "ilişkili görünüyor" dilini kullanmalıdır. | Zorunlu (MVP) |
| FR-31 | Üretilen her içgörü metni; kaç kayıt ve hangi dönem üzerinden hesaplandığını (kapsam) açıkça belirtmelidir. | Zorunlu (MVP) |
| FR-32 | Sistem, genel trendin dışında kalan istisnaları (örn. anomali gösteren ürün/dönem) metinden çıkarmamalıdır. | Zorunlu (MVP) |
| FR-33 | Sistem, bulguyu açıklayabilecek alternatif faktörleri (fiyat, promosyon, stok vb.) belirtmelidir. | Zorunlu (MVP) |
| FR-34 | Sistem, nedenselliği doğrulamak için hangi ek verinin gerekli olduğunu önermelidir. | Zorunlu (MVP) |
| FR-35 | Her bulgu; kaynak veri seti, satır grubu veya hesaplamaya geri izlenebilir olmalıdır ("show your work"). | Zorunlu (MVP) |
| FR-35a | Her deterministik analiz işlemi `run_id`, `step_id`, tool adı/sürümü, input dataset version, filtreler, join koşulları, kullanılan satır kapsamı, çıktı özeti ve timestamp ile audit log'a yazılmalıdır. | Zorunlu (MVP) |
| FR-35b | Satır seviyesinde lineage gerektiğinde fiziksel satır kopyalamak yerine stabil `row_id`/dataset-version kimlikleri kullanılmalı; korelasyon gibi agregat sonuçlarda kullanıcıya "kullanılan filtre + örneklem + dataset version" gösterilmelidir. | Zorunlu (MVP) |


### 7.9 Güven Skoru (Confidence) ve Doğrulama

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-36 | Güven skoru backend tarafından deterministik olarak hesaplanmalı; LLM skor üretememelidir. MVP başlangıç formülü: `S = clamp(0,100, 0.15*DQ + 0.15*Sample + 0.15*Join + 0.15*Effect + 0.15*Consistency + 0.10*Completeness + 0.05*Outlier + 0.10*Coverage)`. Her bileşen 0–100 normalize edilmelidir. | Zorunlu (MVP) |
| FR-36a | Her alt skorun hesaplanma yöntemi backend teknik dokümanında sabitlenmelidir: DQ=kalite profili, Sample=örneklem yeterliliği, Join=join coverage/cardinality, Effect=etki büyüklüğünün istatistiksel/iş bağlamına göre normalize edilmesi, Consistency=dönem/segment tutarlılığı, Completeness=eksik veri cezası, Outlier=outlier duyarlılığı, Coverage=analizin kapsadığı veri oranı. | Zorunlu (MVP) |
| FR-37 | Güven sınıfları skor aralıklarıyla tanımlanmalıdır: `Low <50`, `Medium 50–69`, `Strong 70–84`, `Very Strong 85–100`. Ayrıca "insufficient data" hard-stop durumu bulunmalı; bu durumda sınıf üretilmemelidir. | Zorunlu (MVP) |
| FR-38 | Kullanılan verinin kullanıcı yetkisi kapsamında olup olmadığı Verifier kontrol listesine dahil edilmelidir. | Zorunlu (MVP) |

### 7.10 Ekranlar ve Navigasyon

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-39 | Navigasyon; Home, New Analysis, Data Hub, Insights, Reports, Connections, Ask AI, Review Queue ekranlarını içermelidir. Navigasyon yapısı departman bazlı değil, veri ve analiz bazlı olmalıdır. | Zorunlu (MVP) |
| FR-40 | Review Queue ekranı yalnızca düşük güvenli dönüşümlerin onaya sunulduğu ekran olmalıdır — yüksek güvenli dönüşümler bu ekrana düşmemelidir. | Zorunlu (MVP) |
| FR-41 | "Ask AI" ekranı kullanıcının serbest metinle soru sormasına izin vermeli ("Bu veride dikkat çekici ne var?"), ancak yanıt yine Evidence Package ve Verifier kuralları üzerinden üretilmelidir. | Zorunlu (MVP) |
| FR-41a | Review Queue, Data Hub içindeki Changes/Quality Issues görünümlerinden gelen aynı review nesnelerini kullanmalıdır; ayrı bir veri modeli değil, merkezi review state'in görünümüdür. | Zorunlu (MVP) |
| FR-41b | Review Queue satırları split-view düzeninde gösterilmelidir: sol tarafta önerilen dönüşüm ve gerekçe, sağ tarafta before/after örneği ve etkilenen kayıt özeti; kullanıcı Approve/Reject/Edit işlemi yapabilmelidir. | Zorunlu (MVP) |
| FR-41c | Onay sonrası ilgili dataset version ve workflow checkpoint güncellenmeli; kullanıcı kaldığı Data Hub ekranına geri dönebilmelidir. | Zorunlu (MVP) |


### 7.11 Güvenlik ve Yönetişim

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-42 | Sistem, e-posta, telefon, kimlik numarası gibi hassas alanları PII sınıflandırmasıyla tespit etmelidir. Harici LLM/API çağrısından önce PII tokenizasyonu/maskelemesi zorunludur; ham PII üçüncü taraf modele gönderilemez. Kullanıcıya gösterilen veri politikaya göre kontrollü biçimde açılabilir. | Zorunlu (MVP) |
| FR-42a | PII tespitinin belirsiz olduğu durumlarda veri harici LLM'e gönderilmemeli; işlem `WAITING_FOR_REVIEW` veya güvenli hata durumuna alınmalıdır. | Zorunlu (MVP) |
| FR-43 | Workspace/veri seti seviyesinde temel kullanıcı yetkilendirmesi bulunmalıdır (ileri RBAC sonraki faz). | Zorunlu (MVP) |
| FR-44 | Kim ne yükledi, ne değişti, hangi temiz sürüm üretildi bilgisi audit/lineage olarak izlenebilir olmalıdır. | Zorunlu (MVP) |
| FR-45 | Agent tarafından oluşturulan kod doğrudan çalıştırılmamalıdır. LLM yalnızca tanımlı tool şemalarını çağırabilir; tool argümanları schema validation ve allowlist kontrolünden geçmelidir. | Zorunlu (MVP) |
| FR-45a | SQL/Python yürütme gerekiyorsa ayrı, ağ erişimi kapalı, CPU/RAM/disk/time quota'ları olan sandbox worker kullanılmalıdır. Ana backend process'inde `exec`, shell veya keyfi Python çalıştırılması yasaktır. | Zorunlu (MVP) |
| FR-45b | Tool çağrıları typed function-calling arayüzüyle yapılmalı; tool hataları yapılandırılmış hata kodları olarak geri dönmeli. Ajan en fazla 2 otomatik self-correction denemesi yapmalı; tekrar başarısızsa kullanıcıya açıklanabilir hata sunulmalıdır. | Zorunlu (MVP) |


---

## 8. Sistem Mimarisi

### 8.1 Agent Yapısı

MVP'deki agent'lar **fiziksel mikroservis değil, mantıksal roller** olarak tanımlanır. Tek bir Orchestrator workflow'u içinde çalışan ayrı prompt/policy/tool yetki kümeleridir. İhtiyaç halinde ileride ayrı servislere ayrılabilecek şekilde stateless task sınırları korunur.

| Bileşen | MVP fiziksel karşılığı | Sorumluluk |
|---|---|---|
| Orchestrator | Workflow service + persistent state store | Kullanıcı hedefini, state/checkpoint'i ve agent/tool sırasını yönetir. |
| Data Agent | Agent role + data tools | Veri anlama, yapılandırma, şema eşleme, kalite kontrolü ve review hazırlığı. |
| Analysis Agent | Agent role + analysis tools | Analiz planı, hipotez, bağlantı keşfi ve deterministik tool çağrıları. |
| Insight Agent | Agent role | Evidence Package üzerinden açıklama, sınırlılık ve öneri üretir. |
| Verifier | Deterministik validation service + gerektiğinde kural tabanlı agent role | Sayısal iddiaları, veri yeterliliğini, join kalitesini ve güven kurallarını kontrol eder. |

**State ve çalışma modeli:** Uzun süren workflow'lar bir durable job queue üzerinden worker'lara verilir. Her adım tamamlandığında checkpoint DB/object storage'a yazılır. Human review'da yalnızca state ve gerekli küçük metadata tutulur; Python process'i açık bırakılmaz. Bu yapı LangGraph benzeri durable graph/orchestration kütüphanesiyle veya eşdeğer bir kendi workflow motoruyla uygulanabilir; MVP'de teknoloji seçimi implementation karar dokümanında kesinleştirilmelidir.

**Timeout:** UI request timeout ile workflow timeout birbirinden ayrıdır. Tarayıcı bağlantısı kesilse bile backend job devam eder. Her tool için ayrı timeout ve toplam workflow için maksimum çalışma süresi bulunur. Kullanıcı "Cancel" dediğinde güvenli checkpoint'te iptal edilir.

### 8.2 Deterministik Araç Katmanı

- **DuckDB** — ana analitik sorgu, join ve agregasyon motoru; mümkün olduğunca disk tabanlı çalışma.
- **Polars Lazy** — büyük tablo temizleme/dönüşüm pipeline'ları için tercih edilen dataframe katmanı.
- **Pandas** — yalnızca küçük örnekler veya desteklenmeyen özel operasyonlar için; kullanıcı datasının tamamını varsayılan olarak RAM'e alma politikası yoktur.
- **OpenPyXL** — `.xlsx` okuma/yazma; makro içeren dosyalarda makro çalıştırılmaz.
- **RapidFuzz / embedding** — kolon ve entity eşleme desteği.
- **İstatistik araçları** — korelasyon, trend, lag, outlier ve segment karşılaştırma.
- **Multimodal model / OCR fallback** — PDF ve görselden alan çıkarma.
- Her tool, `name`, `version`, `input_schema`, `output_schema`, `timeout`, `resource_limit` ve `error_codes` ile kayıtlı bir tool registry üzerinden çağrılır.

**Tool calling akışı:**

`LLM planı → typed tool call → schema/allowlist validation → sandbox worker → deterministic result → structured error/result → LLM interpretation`

LLM'in SQL/Python metnini doğrudan çalıştırma yetkisi yoktur. Bir tool hata döndürürse hata kodu ve güvenli hata mesajı modele verilir; model yalnızca izin verilen tool parametrelerini düzelterek en fazla iki kez tekrar deneyebilir.

**Kaynak ve RAM politikası:** MVP performans hedefleri 10 bin satıra kadar tanımlansa da dosya import limiti daha yüksek olabilir. Büyük veri setlerinde önce DuckDB/Polars Lazy kullanılmalı; aynı anda çalışan job sayısı ve worker başına RAM/CPU kotası uygulanmalıdır. Kaynak yetersizliğinde iş kuyruğa alınmalı veya kullanıcıya açıkça "kaynak limiti" hatası verilmelidir; sistem process'i çökertmemelidir.

### 8.2a Veri İçe Aktarma ve Encoding Hata Politikası

1. Dosya önce güvenli parser ile taranır; makro çalıştırılmaz.
2. Format, boyut, satır ve sheet limitleri doğrulanır.
3. CSV için encoding/delimiter/quote/header adayları deterministik parser testleriyle karşılaştırılır.
4. UTF-8 dışında bir encoding (örn. Shift-JIS) güvenilir biçimde tespit edilirse sistem bunu desteklenen parser ile okuyabilir; güven düşükse Data Understanding aşamasına geçilmez.
5. Bozuk karakterler, parse hataları veya anlamsız kolon isimleri görüldüğünde sistem veri uydurmaz; `ENCODING_ERROR`, `CSV_PARSE_ERROR` veya `UNSUPPORTED_FILE` gibi kodlarla durur ve kullanıcıya yeniden yükleme/düzeltme seçeneği verir.
6. Parse edilebilen kısmi veri ile devam etmek varsayılan değildir; ancak kullanıcı açıkça "partial import" seçerse ayrı bir dataset version olarak işaretlenir.

### 8.2b Evidence Package ve Context Window Politikası

Evidence Package doğrudan sınırsız boyutta LLM'e gönderilmez. Paket üç katmanlıdır:
- **Summary:** metrikler, güven sınıfı, örneklem, dönem, sınırlılıklar.
- **Evidence slices:** yalnızca bulguyu destekleyen top-N segment/örnek ve ilgili row_id aralıkları.
- **Trace:** tam lineage ve ham hesap çıktısı LLM'e değil, backend'deki kullanıcıya açılan "Show Your Work" ekranına gider.

LLM context bütçesi aşılırsa deterministik özetleme ve önceliklendirme uygulanır; kanıt kayboluyorsa içgörü üretilmez. Büyük outlier/join listeleri sayısal özetlere indirgenir ve tam liste UI'da sayfalanır.

### 8.3 Evidence Package (Örnek Yapı)

```
Analysis: Marketing Spend vs Revenue
Correlation: 0.74
Lag: 2 gün
Sample: 4.218 işlem
Coverage: 6 hafta
Join Quality: %94
Missing: %1,8
Consistency: 5/6 hafta
Limitations: fiyat/indirim/rakip verisi yok
```

---

## 9. Success Metrics (Başarı Metrikleri)

Aşağıdaki metrikler MVP lansmanından sonraki ilk 90 gün için hedeflenmektedir.

| Metrik | Tanım | Hedef |
|---|---|---|
| Uçtan uca tamamlanma oranı | Dosya yükleyip en az bir doğrulanmış içgörü çıktısı alan kullanıcı oranı | ≥ %60 |
| Time-to-first-insight | Dosya yüklemeden ilk doğrulanmış içgörünün üretilmesine kadar geçen süre (10 bin satıra kadar veri setleri için) | ≤ 4 dakika (p50), ≤ 10 dakika (p90) |
| Otomatik temizleme oranı | Toplam tespit edilen dönüşümler içinde kullanıcı onayı gerektirmeden uygulanan (yüksek güvenli) dönüşüm oranı | ≥ %80 |
| Review Queue doğruluğu | Kullanıcının onayına sunulan dönüşümlerden kullanıcı tarafından onaylanan (sistemin doğru tahmin ettiği) oran | ≥ %85 |
| Bağlantı keşfi kesinliği | Sistemin "HIGH confidence" olarak işaretlediği join önerilerinden kullanıcı tarafından geçerli kabul edilenlerin oranı | ≥ %90 |
| İçgörü güven dağılımı | Üretilen içgörülerin en az "Medium" ve üzeri güven sınıfında olma oranı | ≥ %70 |
| Haftalık aktif çalışma (WAW) | Aktif kullanıcı başına haftada başlatılan ortalama çalışma (analysis run) sayısı | ≥ 2 |
| Clean Dataset indirme/kaydetme oranı | En az bir temizlenmiş veri setini indiren veya Drive'a kaydeden kullanıcı oranı | ≥ %50 |
| Workspace memory tekrar kullanım oranı | İkinci ve sonraki dosya yüklemelerinde otomatik uygulanan (yeniden sorulmayan) eşleme oranı | ≥ %40 (3. yüklemeden itibaren) |
| Verifier reddi oranı | Insight Agent tarafından üretilip Verifier tarafından reddedilen/düşürülen bulgu oranı | İzlenir, üst sınır tanımlanmaz (kalite sinyali olarak takip edilir) |
| Destek talebi oranı | 100 çalışma başına açılan "yanlış sonuç" destek talebi sayısı | ≤ 3 |

**Ölçüm notu:** Bu metrikler event-tracking (workspace oluşturma, dosya yükleme, review queue etkileşimi, export, feedback butonu) üzerinden toplanacaktır. Instrumentation planı ayrı bir teknik doküman olarak hazırlanmalıdır.

---

## 10. Non-Goals / Kapsam Dışı (MVP)

Aşağıdaki maddeler MVP kapsamında **bilinçli olarak** yapılmayacaktır. Bu liste kapsam kaymasını önlemek için bağlayıcıdır; değişiklik ancak ürün yönetimi onayıyla mümkündür.

1. **Sürekli/canlı veri bağlantısı** — Kafka veya benzeri sürekli event streaming entegrasyonu yapılmayacaktır.
2. **Gelişmiş semantik ontoloji / Knowledge Graph** — Veri setleri arası ilişkiler graph tabanlı bir yapıda modellenmeyecektir; MVP'de ilişkiler dataset-çifti bazlı test edilir.
3. **What-if simülasyon / forecasting stüdyosu** — Senaryo bazlı tahminleme veya simülasyon özellikleri bu sürümde yoktur.
4. **Kubernetes tabanlı otomatik ölçekleme** — Altyapı ölçekleme MVP'de manuel/temel düzeyde tutulacaktır.
5. **Tam kapsamlı BI platformu olma iddiası** — Serbest form dashboard oluşturucu, geniş görselleştirme kütüphanesi veya BI aracı entegrasyonları (Tableau, Power BI vb.) MVP kapsamında değildir.
6. **Sürekli Google Drive klasör izleme** — Drive içindeki klasörler otomatik taranmaz; içe aktarma her zaman kullanıcı tetiklemelidir.
7. **Google Sheets, veritabanı, API ve MCP bağlantıları** — Bu kaynaklar yalnızca Drive dışındaki ileri entegrasyonlardır ve Faz 3'e ertelenmiştir.
8. **Gelişmiş RBAC, tam KVKK/GDPR süreç otomasyonu, VPC/on-prem seçenekleri** — Faz 2'ye ertelenmiştir. Ancak MVP'de harici LLM'e ham PII gönderilmemesi, temel erişim kontrolü, veri minimizasyonu, audit log ve silme/retention için teknik altyapı zorunludur; bu maddeler hukuki uyum garantisi olarak yorumlanmamalıdır.
9. **Row/column-level security ve gelişmiş semantic layer** — MVP'de yoktur.
10. **Proaktif izleme, eşik tabanlı uyarılar (threshold alerts), Slack/Teams entegrasyonu** — Faz 3'e ertelenmiştir.
11. **Nedensellik iddiası üreten otomatik karar motoru** — Sistem hiçbir zaman deneysel kanıt olmadan "X, Y'ye neden oldu" ifadesi üretmeyecek şekilde tasarlanmıştır; bu MVP sonrası da geçerli, kalıcı bir tasarım sınırıdır (özellik eksikliği değil, ilke).

---

## 11. Yol Haritası

| Faz | Kapsam |
|---|---|
| **Faz 1 — Çalışan MVP** | Upload/Drive → Understand → Clean → Review → Clean Dataset → Analyze → Cross-Dataset → Verify → Insight → Export |
| **Faz 2 — Kurumsal Hazırlık** | RBAC, audit, retention politikaları, paylaşılan workspace, gelişmiş business glossary, Sheets/DB bağlantıları, maliyet gözlemi |
| **Faz 3 — Entegrasyon ve Otomasyon** | MCP, canlı veri kaynakları, zamanlanmış analiz, eşik tabanlı uyarılar, Slack/Teams, proaktif izleme |
| **Faz 4 — İleri Zeka** | Semantic layer, what-if analizi, forecasting, gelişmiş root-cause analizi, gerektiğinde knowledge graph |

**Kapsam kuralı:** "Tüm şirket birimleri kullanabilir" ifadesi "dünyadaki her analizi yapacağız" anlamına gelmez. Ürünün uzmanlık alanı, dağınık veriyi güvenilir veriye ve açıklanabilir içgörüye dönüştürmektir.

---

## 12. Örnek Uçtan Uca Senaryo (Demo)

1. Kullanıcı Google Drive'dan üç dosya seçer: `sales.xlsx`, `marketing.xlsx`, `stock.xlsx`.
2. Sistem dosyaları tanır, kolonları standardize eder ve 11 belirsiz eşlemeyi Review Queue'ya gönderir.
3. Kullanıcı Cleaned Data'yı açar; yapılan 184 dönüşümü ve gerekçelerini inceler.
4. Sistem `sales↔marketing` için `product_id + date`, `sales↔stock` için `product + date` bağlantılarını test eder.
5. Analysis Agent iki hipotez üretir: "Reklam harcaması artışı satışla ilişkili mi?" ve "Stok yetersizliği satış artışını sınırlıyor mu?"
6. Python/SQL araçları korelasyon, lag, coverage ve dönem karşılaştırmalarını hesaplar; Verifier sonuçları kontrol eder.
7. Sistem, kanıt, veri kapsamı, güven sınıfı, sınırlılıklar ve önerilen ek veriyi aynı kartta gösterir.
8. Kullanıcı Clean Dataset'i Excel olarak indirir veya Drive'a kaydeder; analiz raporunu PDF olarak dışa aktarır.

---

## 13.1 MVP Teknik Kabul Kriterleri

Aşağıdaki durumlar "done" kabul edilmeden MVP tamamlanmış sayılmaz:

- Şifreli Excel, bozuk CSV, desteklenmeyen `.xlsm` ve limit aşımı güvenli biçimde reddedilir; sistem ham dosyayı çalıştırmaz.
- Shift-JIS gibi desteklenen encoding'ler doğru parser ile okunur; belirsiz encoding'de sistem halüsinasyon yapmadan durur.
- Temizleme sonrası veri kaybı eşiği aşılırsa otomatik temizlik hard-stop olur.
- Tarayıcı kapatıldığında çalışan job backend'de devam eder; human review'da state kalıcı olarak bekler ve kullanıcı geri geldiğinde resume edilir.
- Aynı workflow adımının retry edilmesi duplicate dataset/version üretmez.
- Harici LLM çağrısından önce ham PII bulunmadığı otomatik testlerle doğrulanır.
- Agent'ın keyfi shell/Python çalıştırabildiğini gösteren güvenlik testi başarısız olmalıdır; yalnızca tool registry üzerinden işlem yapılmalıdır.
- Worker CPU/RAM/time quota'sını aşan job kontrollü biçimde sonlandırılır ve kullanıcıya açıklanabilir hata döner.
- Evidence Package context limitini aşan testlerde LLM'e tam ham liste gönderilmez.
- Her insight, dataset version + run_id + analysis step + filtre/join kapsamı ile "Show Your Work" ekranına bağlanabilir.
- Review Queue ile Data Hub Changes/Quality Issues aynı review object/state kaynağını kullanır.
- Confidence hesaplaması aynı input için deterministik ve tekrar üretilebilir olmalıdır.

## 13. Riskler ve Bağımlılıklar

| Risk | Etki | Azaltma |
|---|---|---|
| Tek LLM sağlayıcısına bağımlılık | Sağlayıcı kesintisi tüm agent zincirini durdurabilir | Provider-agnostic prompt/tool arayüzü tasarlanmalı; ileride routing eklenebilir mimari |
| Agent'ların dinamik kod üretimi | RCE, veri sızıntısı veya sınırsız kaynak tüketimi riski | MVP'de typed/whitelisted tool calling + ağsız sandbox + CPU/RAM/time quota; ana backend'de keyfi kod çalıştırma yasak |
| Düşük kaliteli/çok gürültülü kaynak veri | Otomatik temizleme veri setini anlamsız ölçüde küçültebilir | Temizleme öncesi veri kaybı simülasyonu; %10/100 satır minimum eşiği; aşımda hard-stop + kullanıcı seçimi |
| Kullanıcının "nedensellik" beklentisi | İlişkisel bulguyu nedensel sonuç sanıp yanlış karar verme | LLM Insight Policy zorunlu dil kuralları (FR-29–FR-35) ve UI'da açık sınırlılık gösterimi |
| PII sızıntısı | Yasal ve itibar riski | Harici LLM çağrısından önce zorunlu tokenizasyon/maskeleme; belirsiz PII tespitinde fail-closed; audit log |

---

## 14. Teknik Kararların Kapatılması

1. **Güven sınıfları:** MVP başlangıç eşikleri `Low <50`, `Medium 50–69`, `Strong 70–84`, `Very Strong 85–100`; ayrıca "insufficient data" hard-stop vardır. İlk 90 günlük gerçek kullanım verisiyle kalibrasyon yapılır.
2. **OCR/parse hatası:** Güvenilir parse mümkün değilse fail-closed hata gösterilir; sistem bozuk veriyi tahmin ederek tamamlamaz.
3. **Workspace memory:** MVP'de workspace kapsamındadır; kullanıcı yalnızca erişim yetkisi olan workspace hafızasını kullanabilir. Organizasyon-geneli paylaşım Faz 2'de RBAC ile ele alınır.
4. **Review SLA:** MVP'de workflow SLA'sı ürün zorunluluğu değildir. Kuyrukta bekleyen işler kalıcı state olarak tutulur; UI'da bekleyen süre gösterilir. Bildirim/hatırlatma mekanizması Faz 2'ye bırakılabilir.
5. **State orchestration:** MVP'de durable job queue + persistent checkpoint yaklaşımı zorunludur. LangGraph veya eşdeğeri teknik tasarım aşamasında seçilecektir.
6. **Tool execution:** Typed function calling + tool registry + sandbox worker zorunludur.
7. **Context window:** Evidence Package katmanlı ve bütçeli olacaktır; bütçe aşılıyorsa deterministik özetleme yapılacak, kanıt korunamıyorsa sonuç üretilmeyecektir.
8. **Dosya sınırları:** MVP varsayılanları dosya başına 50 MB, 1.000.000 satır ve workbook başına 15 sheet'tir; deployment konfigürasyonundan değiştirilebilir.
9. **Aşırı temizleme:** Tahmini temizleme sonrası veri %10'un altına veya 100 satırın altına düşüyorsa otomatik işlem durur ve kullanıcı onayı ister.

---

## 15. En Zayıf 3 Varsayım

Bu PRD'nin dayandığı, bir yöneticinin veya mühendisin ilk itiraz edeceği üç varsayım:

1. **"Verifier her zaman yeterli sinyale sahip olacak" varsayımı.** Küçük örneklem (örn. 50 satırlık bir stok dosyası) veya tek dönemlik veri setlerinde Verifier'ın "Low confidence" dışında anlamlı bir sınıflandırma yapabilecek yeterli istatistiksel güce sahip olup olmayacağı test edilmemiştir. Gerçek dünyadaki birçok birim verisi (özellikle İK, küçük ölçekli stok) bu eşiklerin altında kalabilir ve ürün sürekli "Low confidence" veya "yetersiz veri" sonucu üretirse, kullanıcı ilk birkaç denemeden sonra ürünü terk edebilir.

2. **"Kullanıcı, belirsiz noktalarda onay vermeye vakit ayıracak ve bu onaylar tutarlı olacak" varsayımı.** Human-in-the-loop mekanizması, kullanıcının Review Queue'ya düzenli olarak dönüp doğru kararlar vereceğini varsayıyor. Ancak zaman baskısı altındaki bir operasyonel yönetici, onay kuyruğunu hızlıca ve dikkatsizce geçebilir ya da hiç geri dönmeyebilir — bu durumda "temiz" olarak işaretlenen veri seti aslında düşük kaliteli kalır ve bu durum sistemin genel güvenilirlik iddiasını (ürünün temel değer önerisini) zayıflatır. Kuyruk birikmesi/SLA sorusu (bkz. Açık Sorular #4) bu varsayımla doğrudan bağlantılıdır.

3. **"Tek multimodal LLM + deterministik araç katmanı, farklı birimlerin (satış, İK, müşteri deneyimi, stok) çok farklı veri yapılarını yeterli genellik ve doğrulukla anlayabilecek" varsayımı.** Ürün, sektöre/departmana özel kilitlenmeme iddiasını taşıyor; ancak "Data Understanding" adımının satış verisinde iyi çalışması, aynı başarıyı serbest metin ağırlıklı müşteri deneyimi yorumlarında veya düzensiz vardiya kayıtlarında göstereceği anlamına gelmez. Bu varsayım doğrulanmadan MVP'nin "tek platform, çoklu birim" iddiası riskli kalır; farklı veri tiplerinde ayrı ayrı doğruluk/kalite testleri (özellikle Cleaning ve Connection Discovery adımlarında) MVP öncesi netleştirilmelidir.


## 16. Uygulama Sözleşmeleri (MVP)

### 16.1 Job / State sözleşmesi
Her workflow için minimum alanlar: `job_id`, `workspace_id`, `dataset_version_ids`, `current_step`, `state`, `checkpoint_ref`, `created_at`, `updated_at`, `retry_count`, `cancel_requested`.

### 16.2 Tool sözleşmesi
Her tool çağrısı: `tool_name`, `tool_version`, `input_schema_version`, `arguments`, `run_id`, `step_id`, `timeout_ms`, `resource_profile`. Çıktı: `status`, `result_ref`, `metrics`, `error_code`, `error_message_safe`.

### 16.3 Lineage sözleşmesi
Her dataset version bir önceki version'a `parent_version_id` ile bağlanır. Her dönüşüm `operation_id` ile kayıtlıdır. Her insight `evidence_ref[]` üzerinden analiz run'ına ve ilgili dataset version'larına bağlanır. Böylece "Show Your Work" fiziksel satırların tamamını tekrar depolamadan yeniden üretilebilir.

### 16.4 Hata sınıfları
Minimum hata kodları: `UNSUPPORTED_FILE`, `FILE_TOO_LARGE`, `ROW_LIMIT_EXCEEDED`, `SHEET_LIMIT_EXCEEDED`, `PASSWORD_PROTECTED`, `MACRO_FILE_UNSUPPORTED`, `CSV_PARSE_ERROR`, `ENCODING_ERROR`, `INSUFFICIENT_DATA`, `PII_DETECTION_UNCERTAIN`, `TOOL_VALIDATION_ERROR`, `TOOL_TIMEOUT`, `SANDBOX_RESOURCE_LIMIT`, `WORKFLOW_TIMEOUT`, `USER_CANCELLED`.

### 16.5 Güvenlik ilkesi
MVP'nin güvenlik varsayılanı **fail-closed**'dur: parse edilemeyen veri, belirsiz PII, doğrulanamayan tool argümanı veya sandbox ihlali olduğunda sistem sonucu tahmin ederek devam etmez.
