# Agentic ana veri ve analiz entegrasyon planı

## Amaç

Mevcut şirket → aktif proje → kaynak → temiz sürüm → kanıt → içgörü → rapor akışını bozmadan, çok formatlı kaynakları tek proje ana verisine dönüştüren ve her aşamada AI kullanan denetlenebilir bir sistem kurmak.

## Mimari kararı

AI, veriyi **anlar, sınıflandırır, analiz planı çıkarır ve sonucu kullanıcı dilinde açıklar**. Güvenli araçlar ise sayma, filtreleme, tablo birleştirme, hesaplama ve dosya üretimi gibi işlemleri uygular. Bu ayrım AI'ın veri uydurmasını engeller; fakat bütün deneyim AI destekli kalır.

```text
Kaynak ajanı → Tablo çıkarma ajanı → Ana veri ajanı
→ Temizlik ajanı → Analiz planlama ajanı → Araç sub-agent'ları
→ Kanıt doğrulama → İçgörü / Grafik / Rapor ajanları
```

Her işlem `workspace_id + company_id + project_id` bağlamında çalışır. Ham dosya, PII ve proje dışı veri dış LLM'e gönderilmez.

## Sözleşmeler

- `ExtractedTableCandidate`: bir kaynaktan çıkarılan sınırlı önizleme, sütunlar, güven, kaynak konumu ve uyarılar.
- `MasterDatasetPlan`: ana tablo olacak kaynak, satırın temsil ettiği varlık, sütun eşlemeleri, ilişki anahtarları, kapsama ve riskler.
- `MasterDatasetVersion`: yalnız onaylı tabloların birleştirilmiş/temizlenmiş ana sürümü; kaynak sürüm ve dönüşüm izi taşır.
- `AnalysisPlan`: AI'ın yalnız izinli araçlarla çalıştırılmak üzere ürettiği niyetler, öncelik ve gerekçeler.
- `EvidencePackage`: doğrulanmış ölçüm, kapsam, sınırlılık ve iz bilgisi; içgörü, grafik, Kanıta Sor ve raporun tek kaynağıdır.

## Aşama 0 — Mevcut akış için regresyon tabanı ✅

**Amaç:** Yeni orkestrasyon mevcut CSV, içgörü, Kanıta Sor, rapor ve proje kapsamını bozmasın.

- Aktif proje izolasyonu için API/UI smoke senaryosunu sabitle.
- Fake NVIDIA sağlayıcısı için ortak test fixture'ı oluştur.
- LLM kapalıyken mevcut güvenli fallback davranışını kabul kriteri yap.

**Geçiş kapısı:** Tam backend/frontend regresyon, production build ve local Docker health başarılı. **2026-08-22:** Backend 206 geçti/15 atlandı, frontend 59 geçti, build başarılı; API ve web HTTP 200, Docker bağımlı servisleri sağlıklı.

## Aşama 1 — Kaynak anlama ve ortak tablo adayı ✅

**Amaç:** CSV/XLSX/JSON/PDF/JPG kaynakları ortak bir sözleşmede gösterilsin.

- Mevcut `ExtractedTableCandidate` sözleşmesini API'ye bağla.
- Kaynak ajanı yalnız PII'siz profil ve dosya türü üzerinden alan anlamı, tablo olasılığı ve kullanıcıya gösterilecek kısa açıklama üretir.
- UI her kaynakta `Tablo hazır`, `Kontrol gerekli` veya `Tablo bulunamadı` durumunu açıklar.

**Geçiş kapısı:** Her format için parser + API kapsam testi; LLM geçersiz çıktısında güvenli fallback; proje dışı kaynak sızıntısı yok. **2026-08-22:** Kaynak envanteri ortak tablo adayı sözleşmesini kullanır; UI önizleme ve inceleme kuyruğuna gönderme eylemlerini gerçek proje-kapsamlı endpoint'lere bağlar. Backend 206 geçti/15 atlandı, frontend 59 geçti, build başarılı.

## Aşama 2 — Görsel ve PDF'yi gerçek tabloya dönüştürme ✅

**Amaç:** OCR/PDF metni sütunlu veri haline gelsin.

- Görselde kelime konumlarından satır/sütun adayları üret.
- PDF'de sayfa bazlı tablo bloklarını ayır.
- AI, yalnız çıkarılmış şema/konum özeti üzerinden başlık ve alan anlamı önerir.
- Kullanıcı önizlemede başlığı düzeltebilir, satırı hariç bırakabilir veya reddedebilir.
- Onaylanan aday yeni proje-dataset sürümü olur; ham dosya değişmez.

**Geçiş kapısı:** Düzenli görsel/PDF fixture'ı doğru tabloya dönüşür; serbest metin yanlışlıkla tablo olmaz; düşük güven otomatik kabul edilmez. **2026-08-23:** Görsel OCR konum boşlukları satır/sütun olarak korunuyor; PDF/OCR içindeki bağımsız tablo blokları ayrı aday; kullanıcı aday seçip incelemeye gönderiyor; onaylanan aday kaynak adıyla yeni proje dataset'i oluyor. Backend 209 geçti/15 atlandı, frontend 59 geçti, build başarılı.

## Aşama 3 — Tek ana temiz veri planı (devam ediyor)

**Amaç:** AI proje amacı ve kaynak profillerine göre tek ana tabloyu önerir.

- AI `MasterDatasetPlan` üretir: “her satır satış kaydıdır”, ana kaynak, eklenecek sütunlar, ortak anahtar ve riskler.
- Validator yalnız proje içi dataset/sütunları kabul eder; anahtar, tür uyumu, kapsama ve çoğalma riski deterministic araçla ölçülür.
- UI sade açıklama sunar: “Satışları ana tablo seçtim; şehir ve segment eklenebilir.”
- Kullanıcı onayıyla plan yürütülür; reddedilirse hiçbir ana sürüm oluşmaz.

**Geçiş kapısı:** Müşteri+satış+ürün demo verisi tek ana tabloya doğru sütunlarla birleşir; eşleşmeyen/çoğalan satırlar görünür; başka proje etkilenmez.

**2026-08-23 ilerleme (Aşama 3.1–3.3):** `MasterDatasetPlanningService` eklendi. AI yalnız proje içindeki tablo kaynaklarının PII'siz şemasını görerek ana tablo ve zenginleştirme önerisi üretebilir. Geçersiz model çıktısı güvenli, deterministik plana düşer; plan hiçbir veriyi birleştirmez, saklamaz veya değiştirmez. Veri ve analiz ekranındaki `Ana veri planı` eylemi, önerilen başlangıç tablosunu, satırın anlamını ve eklenebilecek alanları sade dille gösterir; görünür güvenlik notu henüz hiçbir verinin birleşmediğini açıklar. Kullanıcı `Birleştirme onayına gönder` dediğinde plan İnceleme kuyruğuna alınır. Onay anında anahtar/kapsam/cardinality yeniden ölçülür; yalnız yeterli kapsamlı bire-bir eşleşmeler yeni, ayrı ana veri dataset'ine dönüşür. Ham kaynaklar korunur; satır çoğaltabilecek veya çakışan sütun yaratacak birleşimler reddedilir.

## Aşama 4 — Ana verinin temizlenmesi ve sürüm geçmişi ✅

**Amaç:** Temizlik, birleştirilmiş ana tabloda AI destekli fakat denetlenebilir olsun.

- Temizlik ajanı kalite bulgularını ve güvenli dönüşüm önerilerini kullanıcı dilinde açıklar.
- Düşük riskli yazım/tarih/sayı standardizasyonları araçlarla uygulanır; eksik değer doldurma, belirsiz eşleme ve anlam değiştirici dönüşümler onay ister.
- Her sürümde veri sözlüğü, kaynak geçmişi, değişiklik listesi ve önce/sonra kayıt sayısı tutulur.

**Geçiş kapısı:** Ham kaynak değişmeden kalır; her dönüşüm izlenir; onaysız riskli değişiklik yoktur.

**2026-08-23 ilerleme (Aşama 4.1–4.3):** Onaylı temizleme planı artık ayrı bir `cleaning.v1` sürümü üretir ve işlem ayrıntılarını kalıcı `transformations` kaydına yazar. Bu kayıt ham/temiz satır sayılarını, gerçek değişiklikleri ve planın onay durumunu taşır. Böylece ana veri de dahil olmak üzere tüm proje datasetleri aynı kaynak-koruyan temiz sürüm zincirinden geçebilir. Veri ve analiz ekranında düşük riskli planlar için açık `Temizlenmiş sürüm oluştur` eylemi vardır; yüksek riskli planlar İnceleme kuyruğuna yönlenmeye devam eder. Temizlenmiş veri ve Değişiklikler sekmeleri artık kaynak sürümün korunduğunu, temiz kopyanın sonuç sayısını ve uygulanmış plan alanlarını anlaşılır biçimde gösterir; teknik kimlikler kullanıcı arayüzünde görünmez.

## Aşama 5 — Agentic analiz orkestrasyonu

**Amaç:** Analiz sabit sektör şablonu yerine AI'ın seçtiği, güvenli araçlarla yürütülen planla çalışsın.

- Analysis Planner Agent proje amacı + güvenli ana veri profili + kalite durumu + araç kataloğunu alır.
- Şemalı analiz niyetleri üretir: trend, dağılım, karşılaştırma, ilişki, nitel tema, kalite veya tahmin uygunluğu.
- Sub-agent'lar yalnız kendi izinli aracını çalıştırır; hesaplar doğrulanabilir kanıta dönüşür.
- Verifier kapsam, sayı, nedensellik, PII ve proje sınırını fail-closed kontrol eder.

**Geçiş kapısı:** Farklı sektör/demo verilerinde farklı plan seçilir; izin verilmeyen araç/alan reddedilir; LLM kapalıyken fallback çalışır.

**2026-08-23 ilerleme (Aşama 5.1):** Analysis Planner Agent eklendi. Bu katman yalnız proje amacı, alan adı/türü/PII riski, satır sayısı ve kalite sayılarını alır; ham satırlar ve PII model istemine dahil edilmez. Planner yalnız izinli niyetleri ve mevcut alanları döndürebilir; geçersiz alan, PII alanı veya araç niyeti geldiğinde güvenli, şema-bağımlı fallback plana döner. Yeni uç nokta planı üretir fakat henüz hesap çalıştırmaz; böylece sonraki alt aşamada araç sub-agent'larına bağlanmadan önce karar sınırı denetlenebilir.

**2026-08-23 ilerleme (Aşama 5.2):** Plan niyetleri artık ayrı agentic yürütücüde kayıtlı araçlara bağlandı. Trend, dağılım, karşılaştırma, ilişki, kalite ve tahmin uygunluğu niyetleri yalnız ilgili deterministik araçla çalışabilir; her kayıt `VERIFIED`, kapsam satır sayısı, `NOT_INFERRED` nedensellik sınırı ve PII kontrol işaretini taşır. Henüz doğrulanabilir aracı olmayan nitel inceleme niyeti sonuç uydurmak yerine açıkça atlanır. Yeni `/analysis/agentic` akışı planı çalıştırır, sonuçları proje-kapsamlı evidence kayıtları olarak saklar ve eski analiz uç noktasını değiştirmez.

**2026-08-23 ilerleme (Aşama 5.3):** Veri ve analiz ekranındaki gerçek eylem artık agentic uç noktayı kullanır. Kullanıcı “AI ile analiz et” dediğinde yalnız seçili proje/dataset için plan oluşturulur ve araçlar çalıştırılır; arayüz teknik araç adlarını değil, AI planı kullanılıp kullanılmadığını, tamamlanan kontrol sayısını ve güvenli araç henüz olmadığı için sonuç üretilemeyen incelemeleri açıklar. İşlem devamı, başarı ve hata durumları erişilebilir canlı bildirim olarak gösterilir.

**2026-08-23 ilerleme (Aşama 5.4):** Doğrulanmış tool run'larından kalıcı olmayan `InsightDraft` üretiliyor. Taslak, tek bir doğrulanmış sonucu önceliklendirir ve `Ne gördük? / Neden önemli? / Sonraki adım` dilini kullanır; kanıt paketinde seçili dataset, analiz işi, filtreler, örneklem kapsamı, araç izi, PII işareti ve nedensellik sınırlılığı tutulur. Doğrulanmamış veya PII kontrolü geçmemiş tool run'dan taslak üretimi reddedilir. Bu taslak henüz otomatik yayınlanmaz; Aşama 6 yayınlama/otomatik içgörü deneyimini ele alır.

## Aşama 6 — Otomatik içgörü, öneri, filtre ve grafik

**Amaç:** Veri analizi bilmeyen kullanıcıya doğrudan yardımcı olmak.

- Analiz bitince Insight Agent “dikkat çeken noktalar” ve önerilen sorular üretir.
- Doğal dil filtresi AI tarafından güvenli filtre planına çevrilir; uygulamadan önce kullanıcı neyin filtreleneceğini görür.
- Grafik ajanı soruya uygun görseli seçer; çizim verisi yalnız kanıt/araç sonucundan gelir.
- Tüm sonuçlar `Ne gördük? / Neden? / Ne yapmalısınız?` yapısında anlatılır.

**Geçiş kapısı:** Doğal dil isteği yalnız aktif proje ana verisini filtreler; grafik sayıları tablo alternatifiyle doğrulanır; kanıtsız içgörü yayınlanmaz.

**2026-08-23 ilerleme (Aşama 6.1):** Agentic analiz tamamlandıktan sonra kanıt taslağı Veri ve analiz ekranında `Ne gördük? / Neden önemli? / Sonraki adım` biçiminde görünür. Kullanıcı `İçgörü olarak kaydet` eylemiyle aynı taslağı yalnız aktif projeye yayınlar; aynı analiz işi yeniden gönderilirse yeni kayıt yaratılmaz. Kaydedilen içgörü İçgörüler, Kanıta Sor ve Raporlar ekranlarının proje-kapsamlı kaynağıdır.

**2026-08-23 ilerleme (Aşama 6.2):** Soru öneri ajanı eklendi. Sağlayıcı etkinse yalnız içgörü başlığı, doğrulanmış araç türü ve örneklem kapsamı üzerinden kısa Türkçe takip soruları üretir; ham satır, hücre değeri ve PII gönderilmez. Yanıt şeması bozulursa veri yapısı/araç odağına göre güvenli fallback sorular kullanılır. Öneriler Veri ve analiz ekranındaki taslağın altında görünür; kullanıcıya bu soruların sadece mevcut analiz için önerildiği açıkça söylenir.

**2026-08-23 ilerleme (Aşama 6.3):** Doğal dilde filtre önizlemesi eklendi. Sistem yalnız seçili datasetin PII'siz şema profilinden alanı tanır; eşit, üzeri ve altı koşullarını planlar, ilgili kayıt sayısını hesaplar ve kullanıcıya planı gösterir. PII alanları veya belirsiz istekler fail-closed açıklama ister. Önizleme veri veya aktif analiz kapsamını değiştirmez; filtreyi gerçekten uygulama sonraki alt aşamanın onaylı eylemi olacaktır.

**2026-08-23 ilerleme (Aşama 6.4):** Kullanıcının önizlemede onayladığı plan şimdi yalnız yeni agentic analiz çalışmasına aktarılır. `EQ`, `GT`, `LT` koşulları PII'siz alan allowlist'iyle tekrar doğrulanır, filtrelenmiş satır kopyası üzerinden araçlar çalışır, ham kaynak değişmeden kalır. Filtre planı ve etkilenen satır sayısı query audit/verifier izine eklenir; standart “AI ile analiz et” çağrısı filtre uygulanmadan aynı davranışını korur.

**2026-08-23 ilerleme (Aşama 6.5):** Grafik planlayıcısı yalnız seçili projenin `VERIFIED`, PII denetimli araç sonuçlarından görünüm seçer. Kırılımlar için doğrulanmış grup ortalamaları varsa çubuk grafik ve aynı değerlerin tablosu döner; tek özet değer içeren sonuçlarda yanıltıcı grafik çizmek yerine tablo görünümü zorunlu tutulur. Grafik planı analiz işi ve proje sınırını API katmanında da korur.

**2026-08-23 ilerleme (Aşama 6.6):** Kullanıcı artık doğal cümleyle görmek istediği görünümü isteyebilir. Grafik istek ajanı yalnız talep metni ile mevcut doğrulanmış planın türü, başlığı ve güvenli sütun adlarını yorumlar; ham satır veya PII modele gönderilmez. Geçerli görsel isteğinde mevcut plan aynen döner, belirsiz veya hassas bilgi içeren istekte yeni hesap/grafik üretmeden açıklama ister.

## Aşama 7 — AI destekli rapor ve proje veri paketi

**Amaç:** Tek tıkta, anlaşılır ve denetlenebilir çıktılar.

- Rapor ajanı doğrulanmış evidence package'ten yönetici özeti, bulgular ve öneriler yazar.
- PDF: özet, grafik, kanıt, kapsam, sınırlılık ve öneriler.
- XLSX: ana temiz veri, kaynak tabloları, veri sözlüğü, temizleme/kaynak geçmişi.
- AI metni yeni sayı/iddia ekleyemez; her rapor aktif projeye bağlı kalır.

**Geçiş kapısı:** PDF/XLSX indirilebilir; rapordaki tüm metrikler kanıtla eşleşir; proje dışı veri görünmez.

**2026-08-23 ilerleme (Aşama 7.1):** Raporlar ekranında, seçili doğrulanmış içgörüden proje-kapsamlı yönetici özeti taslağı hazırlanır. AI etkinse yalnız `Ne gördük? / Neden önemli? / Önerilen ilk adım` metinlerini sadeleştirir; yeni sayı, kişi, nedensellik veya veri alanı eklemesi reddedilir. Sağlayıcı yoksa aynı doğrulanmış metinden açıklayıcı fallback özet üretilir. Taslak henüz dosya olarak kalıcılaştırılmaz.

**2026-08-23 ilerleme (Aşama 7.2):** Seçili doğrulanmış içgörüden oluşturulan yönetici özeti artık proje-kapsamlı indirilebilir PDF artefaktına dönüştürülür. PDF; kısa özet, üç sade bölüm, sınırlar ile kapsam/güven bilgisini taşır ve Türkçe karakterler gömülü Unicode fontla doğru render edilir. Sunucu taslağı dışa aktarma anında yeniden üretir; istemci taslağı veya başka projeye ait veri kabul edilmez.

**2026-08-23 ilerleme (Aşama 7.3):** Seçili clean veri sürümünden oluşturulan Excel paketi üç açık sayfa içerir: `Temiz Veri`, `Veri Sözlüğü` ve `Temizleme Geçmişi`. Sözlük yalnız gözlenen alan türü, eksik değer ve PII riski gibi güvenli metadata taşır; geçmiş yalnız kaydedilmiş dönüşümleri insan dilinde açıklar. Ham kayıtlar ve başka projeye ait satırlar pakete dahil edilmez.

## Aşama 8 — Tahmin uygunluğu ve tahmin

**Amaç:** Yalnız yeterli veri olduğunda güvenilir basit tahmin sunmak.

- AI uygunluğu açıklar; araç tarih düzeni, yeterli dönem, eksik oranı ve aykırı değerleri ölçer.
- Uygunsa tahmin sub-agent'ı tahmin, belirsizlik ve değerlendirme sonucu üretir.
- Uygun değilse kullanıcıya eksik veriyi sade dille söyler.

**Geçiş kapısı:** Tahmin geçmiş veriye karşı ölçülür; yetersiz veride tahmin değil yönlendirme görünür.

**2026-08-23 ilerleme (Aşama 8):** Tahmin uygunluğu artık yalnız satır sayısına bakmaz; tarih/ölçüm alanlarının okunabilirliğini, en az 12 ayrı dönemi ve kullanılabilir kayıt oranını ölçer. Uygun seride yalnız son üç dönemin hareketli ortalaması kullanılır; tahmin aralığı ve geçmişe dönük MAPE hata oranı sunulur. Uygun olmayan seride sayı uydurulmaz; kullanıcıya eksik olan geçmiş veri sade dille açıklanır.

## Aşama 9 — Tahmin içgörüsü ve rapor akışı ✅

**Amaç:** Uygun zaman serisinden üretilen tahmin, diğer analiz bulgularını değiştirmeden ayrı bir doğrulanmış proje içgörüsü olarak kaydedilebilsin ve mevcut rapor akışında kullanılabilsin.

- Tahmin sonucu mevcut doğrulanmış araç kaydından yeniden hesaplama yapmadan içgörü taslağına çevrilir.
- Tahmin taslağı; tahmini değer, olası aralık, geçmiş kontrol hatası ve "kesin sonuç değildir" sınırını yeni başlayan dostu dille açıklar.
- Ana analiz içgörüsü ile tahmin içgörüsü aynı analiz işinde ayrı kanıt paketleri olarak kalır; biri diğerini ezmez.
- Yayınlama, yalnız aktif proje/analiz işi için idempotenttir; tahmin içgörüsü kaydedilince mevcut İçgörüler ve Raporlar akışında kaynak olarak görünür.

**Geçiş kapısı:** Uygun seri ana içgörü ve tahmin içgörüsünü ayrı kaydedebilir; yetersiz veya doğrulanmamış seride tahmin içgörüsü yayınlanamaz; başka proje yolu 404 döner.

**2026-08-23 ilerleme (Aşama 9):** `forecast_insights` yalnız `forecast.eligibility.v1` ve `forecast.moving_average.v1` kayıtları doğrulanmışsa, yeni hesap yapmadan ayrı bir kanıt paketi üretir. Tahmin içgörüsü `FORECAST` iziyle kaydedilir; genel içgörü yayınlaması bu kaydı tekrar kullanmaz ve böylece iki bulgu aynı analiz işinde birlikte saklanabilir. Veri ve analiz ekranında tahmin kartındaki `Tahmini içgörü olarak kaydet` eylemi, kullanıcıya bunun yalnız aktif projeye kaydedileceğini ve sonrasında Raporlar'da kullanılacağını açıkça belirtir.

## Aşama 10 — Tahmin uygun değilse anlaşılır yönlendirme ✅

**Amaç:** Tahmin için gerekli zaman serisi yapısı olmayan veride, kullanıcıya teknik hata yerine neyin eksik olduğu ve verisiyle şimdilik ne yapabileceği açıklansın.

- Güvenli alan profilinden tarih alanı ve sayısal ölçüm eksikleri belirlenir; ham değerler kullanılmaz veya gösterilmez.
- Tarih, ölçüm ya da ikisi birden eksik olduğunda kullanıcıya eklemesi gereken bilgi örnekle açıklanır.
- Mevcut güvenli yapıdan alternatif bir sonraki inceleme önerilir: kırılım karşılaştırması, dağılım/sıra dışı değer, metin incelemesi veya veri kalitesi.

**Geçiş kapısı:** Zaman serisi olmayan veri `NOT_AVAILABLE` dönerken açıklayıcı mesaj ve en az iki somut sonraki adımı taşır; proje kapsamı aynı biçimde korunur.

**2026-08-23 ilerleme (Aşama 10):** Agentic analiz işinin güvenli şema profili audit bağlamına eklendi. Tahmin uygunluğu çalıştırılamadığında `forecast_guidance` bu profilden yalnız yapısal eksikleri belirliyor ve `GET .../forecast` yanıtına sade `guidance` alanı ekliyor. Veri ve analiz ekranı bu yönlendirmeyi `Ne yapabilirsiniz?` altında gösteriyor; tarih/sayısal ölçüm yokken uydurma tahmin ya da belirsiz hata görünmüyor.

## Aşama 11 — Düzenli dönem denetimi ✅

**Amaç:** Yeterli sayıda tarih kaydı olsa bile düzensiz zaman aralıklarından yanıltıcı tahmin üretilmesini engellemek.

- Tahmin uygunluğu ayrı dönem sayısının yanında ardışık tarih boşluklarının medyanını ve düzensiz boşluk sayısını kontrol eder.
- Günlük, haftalık veya ay sonu farkları gibi küçük doğal oynamalar kabul edilir; belirgin biçimde karışık aralıklarda tahmin durdurulur.
- Uygun tahminde arayüz, geçmiş dönemlerin yaklaşık hangi aralıkla geldiğini sade biçimde belirtir.

**Geçiş kapısı:** Düzensiz zaman aralığı `NOT_READY` döndürür ve tahmin üretmez; düzenli serinin sonraki dönemi medyan aralığa göre hesaplanır.

**2026-08-23 ilerleme (Aşama 11):** `forecast_eligibility` artık dönem aralığını denetleyip `cadence_days` kaydını taşıyor. Belirgin düzensizlikte kullanıcıya kayıtları günlük/aylık gibi aynı dönem düzeninde toplamayı öneriyor. Hareketli ortalama tahmini, sonraki tarihi ortalama yerine daha dayanıklı medyan dönem aralığıyla hesaplıyor; UI bu düzeni yalnız tahmin hazırsa gösteriyor.

## Aşama 12 — Aylık dönem biçimlerini tanıma ✅

**Amaç:** Kullanıcının CSV veya Excel’den getirdiği aylık rapor dönemleri tam gün içermese de tahmin için güvenli biçimde okunabilsin.

- `YYYY-MM`, `MM/YYYY` ve Türkçe ay adı + yıl (ör. `Eylül 2026`) dönem başlangıcına dönüştürülür.
- Bu dönüşüm yalnız tarih alanındaki dönem etiketini standartlaştırır; ölçüm değeri veya kaynak satır değişmez.
- Aynı yıl içindeki karışık aylık yazımlar düzenli zaman serisi olarak değerlendirilir; sonraki dönem hesabı ay ritmini korur.

**Geçiş kapısı:** Türkçe ay adı, ay/yıl ve yıl/ay biçimleri aynı 12 aylık seride `READY` tahmin üretebilir; geçersiz etiketler yine okunamayan kayıt olarak kalır.

**2026-08-23 ilerleme (Aşama 12):** Tahmin tarih ayrıştırıcısı aylık raporlarda sık gelen `2026-09`, `09/2026` ve `Eylül 2026` biçimlerini destekliyor; Türkçe karakterli/karaktersiz ay adları güvenli ay eşlemesiyle çözümleniyor. Bu normalizasyon yalnız tahminin dönem okumasında kullanılıyor; kaynak dataset saklama biçimi değişmiyor.

## Aşama 13 — Geçmiş hataya göre yöntem seçimi ✅

**Amaç:** Her uygun zaman serisine aynı tahmin yöntemini zorlamak yerine, yalnız iki basit ve açıklanabilir adayın geçmiş hata oranına göre seçilmesi.

- Tahmin sub-agent'ı son değer ve üç dönemlik hareketli ortalama adaylarını aynı geçmiş veri üzerinde sınar.
- Daha düşük MAPE hata oranına sahip aday seçilir; adayların hata oranları kanıt sonucunda saklanır.
- Kullanıcı yalnız seçilen yöntemi görür; sistem bunun dış etkenleri açıklamadığını ve kesin sonuç olmadığını belirtmeye devam eder.

**Geçiş kapısı:** Seçilen yöntemin hata oranı adaylar arasındaki en düşük oranla eşleşir; tahmin/insight/rapor proje kapsamı değişmez.

**2026-08-23 ilerleme (Aşama 13):** Yeni kayıtlı `forecast.selection.v1` aracı, uygun seride iki şeffaf temel yöntemi geçmişe dönük ölçüyor ve MAPE değeri düşük olanı sonuç olarak yayımlıyor. `forecast.moving_average.v1` eski analiz kayıtları için okunabilir kalırken yeni çalışmalar seçici aracı kullanıyor; forecast endpoint'i ve ayrı tahmin içgörüsü her iki güvenli kayıt türünü de destekliyor.

## Aşama 14 — Tahmin yöntemi gerekçesini görünür kılma ✅

**Amaç:** Veri analizi deneyimi olmayan kullanıcının seçilen tahmin yönteminin neden seçildiğini anlayabilmesi.

- API, seçici araçtaki aday MAPE değerlerini yalnız hazır tahmin sonucunda arayüze taşır.
- Tahmin kartı seçimin geçmiş veride daha düşük hata verdiğini açıklar; iki adayın hata yüzdesini karşılaştırmalı olarak gösterir.
- Teknik kayıt adları, ham değerler ve model ayrıntıları kullanıcıya gösterilmez.

**2026-08-23 ilerleme (Aşama 14):** Tahmin kartına `Neden bu yöntem?` açıklaması eklendi. Yalnız mevcut doğrulanmış `candidate_mapes` kanıtından gelen bu alan, kullanıcıya seçimin geçmişte daha düşük hata verdiğini ve diğer adayla farkını sade biçimde gösteriyor.

## Aşama 15 — Yeterli aylık geçmişte mevsimsel aday ✅

**Amaç:** Yalnız en az iki yıllık düzenli aylık geçmişte, geçen yılın aynı dönemini kullanan açıklanabilir bir üçüncü tahmin adayını güvenle değerlendirmek.

- Mevsimsel aday sadece 24+ dönem ve yaklaşık aylık düzen bulunduğunda hesaplanır.
- Aday, geçmişteki aynı ayı baz alır ve diğer adaylarla aynı MAPE ölçümünde karşılaştırılır.
- Kısa, günlük veya düzensiz serilerde aday hiç eklenmez.

**2026-08-23 ilerleme (Aşama 15):** `forecast.selection.v1` artık uygun iki yıllık aylık seride `Geçen yılın aynı dönemi` adayını da geçmiş hata oranıyla karşılaştırıyor. Bu ek yöntem seçilmezse kullanıcıya zorla gösterilmiyor; seçilirse mevcut kanıt ve açıklama akışıyla aynı şekilde sunuluyor.

## Aşama 17 — Çoklu içgörü yönetici raporu

**Amaç:** Aynı aktif projedeki birden fazla doğrulanmış içgörüyü, kaynaklarını ve sınırlarını koruyarak tek bir yönetici raporunda sunmak.

1. **Kapsam seçimi:** Kullanıcı yalnız aktif proje içgörülerinden en fazla beşini seçer; seçimin özeti, güveni ve sınırı rapor oluşturmadan önce görünür olur.
2. **Birleştirilmiş taslak:** Sunucu yalnız seçili doğrulanmış içgörülerin mevcut sade açıklamalarını kullanarak öncelikli bulgular, önerilen ilk adımlar ve ortak kapsam/sınır bölümünü üretir. AI varsa yalnız bu güvenli metni sadeleştirir; yeni sayı veya iddia ekleyemez.
3. **PDF ve iz:** PDF, seçili içgörü kimlikleri ve her birinin kanıt izini korur. Aynı seçimin tekrarında idempotent dışa aktarma davranışı değerlendirilir.
4. **Kontrol:** Seçili proje dışı içgörü 404; boş/tekrarlı seçim 422; API/UI odak testleri, PDF görsel kontrolü, tam regresyon ve Docker smoke zorunludur.

## Her aşamanın zorunlu kontrol döngüsü

1. Önce başarısız olması beklenen odaklı test yazılır.
2. Backend, veritabanı ve API sözleşmesi uygulanır.
3. Arayüz yalnız gerçek API sonucunu gösterir.
4. Odaklı testler, tam regresyon ve production build çalıştırılır.
5. Local Docker yeniden kurulur; API health ve seçili proje ile gerçek/fake veri smoke testi yapılır.
6. Sonuç `docs/HANDOFF.md` dosyasına yazılır. Başarısızsa aynı aşama düzeltilmeden sonrakine geçilmez.
