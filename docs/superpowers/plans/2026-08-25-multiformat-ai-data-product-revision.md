# Çok Biçimli, AI Destekli Veri Ürünü Revizyon Planı

## 1. Amaç ve değişmez kurallar

Truven'da şirket üst bağlam, proje ise aktif çalışma bağlamıdır. Bu revizyon;
mevcut şirket → proje → kaynak → içgörü → rapor → karar akışını değiştirmez.
Yalnızca her proje kaynağının gerçekten incelenmesini, uygun şekilde
temizlenmesini ve yeni başlayan kullanıcı için anlaşılır çıktılar üretmesini
sağlar.

Değişmez kurallar:

- Bir kaynağın başka proje veya şirkete ait veriye erişmesi yasaktır.
- Orijinal dosya değiştirilemez; tüm temiz/çıkarılmış çıktılar ayrı sürümdür.
- Yüklenen hiçbir dosya sessizce dışarıda kalmaz. Durumu `analize katıldı`,
  `doğrulama bekliyor` veya `kullanılamadı` olarak görünür.
- AI; anlamlandırma, planlama ve yorumlamada aktiftir. Kalıcı dosya yazımı,
  hesap doğrulaması, erişim sınırı ve dönüşüm geçmişi denetlenebilir kalır.
- AI, kanıt olmayan satış artışı, neden-sonuç veya yeni sayı iddiası üretmez.

## 2. Hedef kullanıcı deneyimi

Kullanıcı yalnız şu akışı görür:

```text
Dosyaları ekle → Sistem ne bulduğunu anlatır → Tüm kaynakları analiz et
→ Önemli bulguları ve iş fırsatlarını gör → Temiz veriyi / raporu indir
```

Veri merkezinin ana bölümleri:

1. **Kaynaklar:** Yüklenen dosyalar, türü, okuma kalitesi ve analiz katılımı.
2. **Temiz çıktılar:** Her kaynağın insan okunabilir adlı temiz sürümü.
3. **Ana tablo:** Yalnız uygun yapılandırılmış kaynaklardan, onayla oluşan
   isteğe bağlı birleşik tablo.
4. **Analiz özeti:** Hangi kaynakların hangi ajan tarafından incelendiği,
   tamamlanan/bekleyen adımlar ve tek `Tüm kaynakları analiz et` eylemi.

Teknik kimlikler, araç sürümleri ve ham hesap izi varsayılan görünümde yer
almaz; `Nasıl oluşturuldu?` ayrıntısında saklanır.

## 3. Hedef veri modeli

### 3.1 Kaynak dosya

Her yükleme immutable `source_file` olarak korunur.

Alanlar: `id`, `project_id`, `filename`, `mime_type`, `sha256`, `created_at`,
`source_kind`, `read_state`, `read_reason`, `ocr_confidence`.

`source_kind`: `TABLE`, `IMAGE_TABLE`, `FEEDBACK_IMAGE`, `DOCUMENT_TABLE`,
`DOCUMENT_TEXT`, `UNREADABLE`.

### 3.2 Türetilmiş çıktı

Her kaynak sıfır veya daha fazla immutable çıktı üretir.

Alanlar: `id`, `project_id`, `source_file_ids`, `name`, `output_kind`,
`format`, `row_count`, `schema`, `storage_ref`, `lineage`, `status`.

Örnek adlar:

- `Satışlar — temiz veri`
- `Müşteri yorumları — görsel 1 (okunan yorumlar)`
- `Müşteri yorumları — birleşik tema verisi`
- `Eylül analizi — ana tablo`

### 3.3 Analiz kapsam kaydı

Her içgörü/rapor, hangi türetilmiş çıktıların kullanıldığını tutar:
`used_source_ids`, `used_output_ids`, `excluded_source_ids`, `exclusion_reasons`.
Bu kayıt UI'da “Bu sonuçta 2 tablo, 3 yorum görseli ve 1 PDF kullanıldı” olarak
gösterilir.

## 4. Uygulama aşamaları

Her aşama, önce odak testleri ve build; sonra ilgili E2E senaryo geçmeden
sonraki aşamaya geçmez.

### Aşama 0 — Mevcut davranışın sabitlenmesi

**Amaç:** Çalışan proje izolasyonu, mevcut CSV/XLSX analizi, raporlar ve karar
kuyruğu kırılmasın.

- Mevcut API sözleşmelerini ve kullanıcı akışlarını regresyon testlerinde
  sabitle.
- Çoklu kaynaklı referans proje için mevcut sonuçları kaydet.
- Başarı kapısı: tam backend/frontend regresyon, production build, Docker
  health kontrolü.

### Aşama 1 — Kaynak sınıflandırma ve katılım görünürlüğü

**Amaç:** Sistem her yüklemenin ne olduğunu ve nerede kullanılacağını anlar.

- CSV/XLSX/JSON'u yapılandırılmış tablo; PDF/görseli tablo, metin veya müşteri
  geri bildirimi adayı olarak AI + güvenli yerel ipuçlarıyla sınıflandır.
- Kaynak envanterine `analiz katılımı`, `neden`, `sonraki adım` alanlarını ekle.
- `UNREADABLE` ve düşük OCR güveni için açık tekrar dene/doğrula akışı ekle.
- Başarı kapısı: bir CSV, bir tablo görseli, üç yorum görseli, metin PDF'i ve
  taranmış PDF içeren proje; her kaynak için görünür durum doğrulaması.

### Aşama 2 — Görsel ve PDF'den güvenilir veri çıkarımı

**Amaç:** Tablo görselleri tabloya; müşteri yorumları nitel veri setine dönüşür.

- OCR ön işleme, tablo hizalama, başlık/kayıt doğrulaması ve örnek önizleme.
- Taranmış PDF sayfalarını OCR kuyruğuna yönlendir; metin PDF'i doğrudan oku.
- AI; sütun başlığı/alan anlamı önerir. Şema doğrulaması, satır sayısı ve kaynak
  izi başarısızsa çıktı `doğrulama bekliyor` durumuna düşer.
- Başarı kapısı: görsel tablodan indirilebilir CSV/XLSX; üç yorum görselinden
  kaynak dosyası ve OCR güveni olan temiz yorum listesi.

### Aşama 3 — Temizleme, adlandırma ve indirilebilir çıktılar

**Amaç:** Kullanıcı teknik kimlik yerine ne indirdiğini anlar.

- Her türetilmiş çıktı için kullanıcı adı, kaynak adı, satır sayısı, değişim
  özeti ve indirme eylemi ekle.
- Temizleme geçmişi: ne değişti, kaç kayıt etkilendi, hangi kural/AI önerisi
  kullanıldı, kullanıcı onayı gerekiyordu mu.
- Tek çıktı CSV/XLSX, onaylı ana tablo CSV/XLSX ve proje paketi ZIP oluştur.
- Başarı kapısı: indirilen her dosyanın biçimi, başlıkları, satır sayısı ve
  kaynak izi otomatik test edilir; ZIP içeriği manifest ile doğrulanır.

### Aşama 4 — İsteğe bağlı ana tablo ve çoklu kaynak bağlantısı

**Amaç:** Uyumlu tablolar birleştirilir, uyumsuz kaynaklar zarar görmez.

- AI bağlantı ajanı olası ortak alanları, satır tanesini ve kapsama oranını
  önerir; kullanıcı önizleme ve onay verir.
- Ana tablo yalnız yapılandırılmış, yeterli eşleşme kanıtı olan kaynaklardan
  oluşur.
- Yorum/PDF metni ana tabloya zorlanmaz; nitel kanıt olarak proje analizine
  katılır.
- Başarı kapısı: satış + ürün + müşteri örneğinde doğru birleşim; yorum
  görsellerinin ana tabloya eklenmediği ama analize katıldığı izolasyon testi.

### Aşama 5 — Nitel analiz ajanları ve çoklu kaynak içgörüsü

**Amaç:** Müşteri yorumları, belgeler ve tablolar birlikte anlamlı içgörü verir.

- Yorum ajanı: PII maskelenmiş metinlerden tekrar eden konu, duygu yönü,
  şikâyet/övgü yoğunluğu ve temsilî kanıt seçer.
- Sayısal ajan: trend, karşılaştırma, aykırı değer, ilişki ve tahmin uygunluğunu
  inceler.
- Birleştirme ajanı yalnız doğrulanmış nitel/nicel bulguları aynı proje içinde
  ilişkilendirir; kanıt yoksa “bağlantı doğrulanamadı” der.
- Başarı kapısı: üç yorum görseli + satış tablosunda kaynak kapsamı, tema,
  karşıt örnek, sınırlılık ve proje izolasyonu testleri.

### Aşama 6 — Yapıcı öneri ve Kanıta Sor deneyimi

**Amaç:** Yeni başlayan kullanıcı, analist dili görmeden ne anlama geldiğini
ve nasıl ölçebileceğini anlar.

- Her bulgu: `Ne gördük?`, `İş fırsatı`, `Beklenen fayda`, `Nasıl ölçeriz?`,
  `Dikkat edilmesi gerekenler`.
- Öneriler “şunu yap” listesi değil, gözlem → olası iş etkisi → ölçülebilir
  deneme biçiminde yazılır.
- Kanıta Sor yalnız seçili proje/içgörü kaynaklarını kullanır ve yanıtın hangi
  dosyalara dayandığını gösterir.
- Başarı kapısı: anlaşılabilirlik örnekleri, kanıt dışı satış iddiası retleri,
  model bozuk çıktısı güvenli geri dönüş testi.

### Aşama 7 — UI/UX sadeleştirme ve erişilebilirlik

**Amaç:** Kullanıcı hangi sayfada olduğunu, neyin çalıştığını ve sonraki adımı
tek bakışta anlar.

- Sol navigasyon: `Ana sayfa`, `Veri ve analiz`, `İçgörüler`, `Raporlar`,
  `Kararlar`. Bağlantı ve Kanıta Sor ilgili ekranın içinde yer alır.
- Veri merkezinde akış başlığı: `Kaynaklar → Temiz çıktılar → Ana tablo →
  Analiz özeti`.
- İlk görünümde birincil tek eylem: `Tüm kaynakları analiz et`.
- Dosya/iş durumları renk dışında metin ve ikonla belirtilir; uzun adlar,
  hata, boş, yükleme, onay ve tamamlanma durumları eklenir.
- Başarı kapısı: masaüstü/mobil ekran denetimi, klavye odağı, 200% yakınlaştırma,
  uzun Türkçe dosya adları, hata/boş/yükleme durumları.

### Aşama 8 — Uçtan uca kabul ve geçiş

**Amaç:** Yeni akış gerçekçi bir proje senaryosunda hatasız çalışır.

- Sahte şirket/proje ile CSV, XLSX, PDF metni, taranmış PDF, tablo görseli ve
  üç müşteri yorum görseli yükle.
- Her kaynak için sınıflandırma, temiz çıktı, indirme, katılım durumu, analiz,
  içgörü, Kanıta Sor, rapor ve karar akışını denetle.
- Kaynak kapsamı/başka proje izolasyonu/AI hata geri dönüşleri test edilir.
- Başarı kapısı: tam regresyon, production build, Docker health, indirilen
  artefakt kontrolü ve seçilmiş ekranların görsel QA'sı.

## 5. Teknik sorumluluk sınırları

| Katman | Sorumluluk |
|---|---|
| Import/worker | Dosya doğrulama, immutable depolama, kaynak türü çıkarımı, OCR/PDF işlemesi |
| AI ajanları | Şema/tema/niyet/bağlantı/öneri taslağı üretme |
| Doğrulayıcılar | PII, kapsam, şema, sayı, neden-sonuç, kaynak izi denetimi |
| Türetilmiş veri servisi | Temiz çıktı, adlandırma, CSV/XLSX/ZIP üretimi, dönüşüm geçmişi |
| Project API | Proje izolasyonu, kaynak kapsamı, indirme yetkisi |
| Frontend | Basit durumlar, tek ana eylem, ilerleme, kaynak ve indirme görünürlüğü |

## 6. Uygulama sırası ve geri dönüş

- Aşamalar küçük, eklemeli migration'lar ile uygulanır; mevcut endpoint veya
  veri sürümü silinmez.
- Yeni nitel kaynak akışı hata verirse, mevcut tablo analizi aynen çalışmaya
  devam eder ve kullanıcıya ilgili kaynağın kullanılamadığı açıkça bildirilir.
- Her aşama sonunda `docs/HANDOFF.md` güncellenir: değişiklik, test sonucu,
  açık risk ve sonraki aşama.

## 7. Tamamlanma tanımı

Bu plan ancak tüm yüklenen kaynakların katılım durumu görünür olduğunda,
uygun temiz çıktı indirilebildiğinde, kaynak dışı iddia yapılmadığında ve
çoklu kaynak projesi uçtan uca test edildiğinde tamamlanmış sayılır.
