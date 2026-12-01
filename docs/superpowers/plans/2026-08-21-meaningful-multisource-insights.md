# Anlamlı Çok Kaynaklı İçgörü Planı

## Amaç

Bir proje içindeki CSV, Excel/JSON ve görsel/PDF kaynaklarını yalnızca kaynak varlığı olarak değil; veri kalitesi, sayısal ölçümler, kategorik dağılımlar ve doğrulanabilir kanıt üzerinden analiz edilebilir hale getirmek. "Nitel kaynak kapsam özeti" iş sonucu yerine yalnızca teknik kaynak profili olarak kalacak; kullanıcıya yayınlanan içgörü gerçek bir ölçüm veya içerik dağılımı sunacak.

## Kapsam kuralları

- Her işlem aktif `workspace_id` ve `project_id` ile sınırlandırılır.
- Sayısal sonuçlar yalnız mevcut kayıtların deterministik hesaplarından gelir; LLM yeni sayı üretmez.
- Görsel/PDF OCR sonucu, satır yapısı güvenle doğrulanmadıkça CSV ile otomatik birleştirilmez.
- Birden fazla kaynak yalnız aynı proje altında açıkça seçildiğinde birlikte değerlendirilir; farklı proje/şirket verisi asla taşınmaz.
- Ham satırlar ve PII harici LLM'e gönderilmez.

## Teslim sırası

### 1. Türkçe ve gerçek dünya sayı biçimleri

- [x] `1.250,50 TL`, `%12,4`, `1,250.50` gibi değerleri güvenli biçimde sayıya dönüştür.
- [x] Sütun adına bakmadan, değerlerin yeterli kısmı sayıysa metriği tespit et.
- [x] Türkçe satış/kâr/maliyet/sipariş alan adları için metrik önceliği ekle.
- [x] Birim testlerle hem doğru dönüşümü hem tarih/kimlik gibi değerlerin yanlışlıkla ölçüm sayılmamasını doğrula.

### 2. Kanıtlı iş içgörüsü üretimi

- [x] Sayısal veri için toplam, ortalama ve en yüksek katkı yapan uygun kırılımı hesapla.
- [x] Sayısal ölçüm yoksa kaynak sayımı yerine en anlamlı kategorik/metinsel dağılımı üret.
- [x] Kanıt paketine metrik, örneklem, kırılım, pay ve kullanılan araç sürümünü ekle.
- [x] Nedensellik iddiası üretmeden sınırlılığı açıkla; `nitel kaynak kapsam özeti`ni iş içgörüsü olarak yayınlama.

### 2b. Veri profiline göre analiz seçimi

- [x] Satış + net kâr verisinde kârlılık, risk oranlarında risk, yalnız satışta katkı dağılımı adayını seç.
- [x] Adayın neden seçildiğini kanıt paketi ve araç sürümünde göster.
- [x] Aynı şablon yerine farklı veri profillerinde farklı içgörü türü üretildiğini test et.

### 3. Çok kaynaklı proje bağlamı

- [ ] Proje kaynak envanterinde tablo, görsel ve belge türlerini; kullanılabilirlik/kalite durumlarını göster.
- [ ] Aynı proje içindeki yapılandırılmış kaynaklar için kullanıcı onaylı birlikte analiz seçimi ekle.
- [ ] OCR ile güvenilir satır/tablo yapısı çıkarılamayan görselleri destekleyici kanıt olarak işaretle; otomatik metrik birleştirmeyi engelle.
- [ ] Aynı isimli fakat farklı projelerdeki kaynakların açıkça ayrıldığını test et.

### 4. Sonuç deneyimi ve uçtan uca doğrulama

- [x] İçgörü kartında ana ölçüm, katkı yapan kırılım, örneklem ve sınırlılığı kolay taranır göster.
- [ ] Test projesinde CSV + iki görsel ile kaynak analizi, içgörü, AI açıklaması, Kanıta Sor ve rapor akışını doğrula.
- [ ] Backend, frontend, Docker kalıcı çalışma ve canlı tarayıcı denetimini çalıştır.
