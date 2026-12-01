# Çok kaynaklı veriyi anlaşılır tabloya dönüştürme planı

**Amaç:** Seçili proje içindeki CSV/XLSX/JSON, PDF ve PNG/JPG kaynaklarından veriyi güvenli biçimde çıkarmak; kullanıcıya hangi bilginin nereden geldiği görünür olan temiz, kullanılabilir tablolar vermek.

## Ürün kararı

Kullanıcının dosyaları doğrudan tek, devasa bir tabloya zorla birleştirilmez. Farklı kaynaklar aynı satırı temsil etmiyor olabilir; böyle bir otomatik birleştirme yanlış eşleşme ve yanıltıcı içgörü üretir.

Bunun yerine uygulama aşağıdaki üç çıktıyı verir:

1. Her dosyadan çıkarılmış **ayrı, sütunlu tablo** (ör. görselden `müşteri`, `tarih`, `tutar`).
2. Tek indirilebilir **proje veri paketi**: Excel içinde her doğrulanmış tablo ayrı sekmede, ayrıca bir `Veri sözlüğü` sekmesinde alanın ne olduğu ve hangi dosyadan geldiği yazılıdır.
3. Dosyalar arasında ortak anahtar (ör. `müşteri_no`) güçlü biçimde tespit edilirse, kullanıcıya anlaşılır bir **birleştirme önerisi** gösterilir. Kullanıcı onaylamadan ortak tablo oluşturulmaz.

Bu yaklaşım hem “tek veri dosyası” beklentisini karşılar hem de farklı yapıları yanlışlıkla karıştırmaz.

## Değişmez kurallar

- Şirket/proje sınırı her çıkarılmış tablo, paket, ilişki ve içgörüde korunur.
- Ham dosya değişmez; OCR/PDF çıktısı da ayrı bir türetilmiş sürüm olarak saklanır.
- Görsel/PDF ikili verisi dış LLM'e gönderilmez. Yerel çıkarım kullanılır; AI yalnız güvenli şema/profil üzerinden sınıflandırma önerir.
- Düşük güvenli OCR, belirsiz başlık veya belirsiz dosya ilişkisi otomatik kabul edilmez.
- Kullanıcı her sonuçta `Nereden geldi?`, `Ne kadar güvenilir?` ve `Ne yapmalıyım?` bilgilerini görür.

## Aşama 1 — Ortak tablo çıkarım sözleşmesi

**Hedef:** Tüm kaynak türlerinin aynı güvenli sonuç biçimiyle temsil edilmesi.

- `ExtractedTableCandidate` sözleşmesi: kaynak dataset/sürümü, tablo başlığı, sütunlar, sınırlı satır önizlemesi, güven, çıkarım yöntemi, uyarılar ve kaynak konumu (sayfa/görsel) taşır.
- CSV/XLSX/JSON mevcut tabloları bu sözleşmeye uyarlanır; PDF/görsel henüz “tablo adayı yok” sonucunu da açık nedene bağlar.
- Bu aşama yalnız doğru veri taşıma temeli kurar; hiçbir kaynağı otomatik birleştirmez.

**Kabul:** Sözleşme testleri tüm kaynak türleri için geçer; başka projedeki dataset kimliği hiçbir yanıta sızmaz.

## Aşama 2 — Görselden tablo çıkarma

**Hedef:** JPG/PNG içindeki tabloyu sadece OCR metni olarak değil, satır/sütun yapısıyla sunmak.

- Yerel OCR kelimelerinin konumları kullanılarak satırlar gruplanır; yatay konuma göre sütun adayları üretilir.
- İlk satır başlık olma olasılığı için kontrol edilir; başlık belirsizse `Sütun 1`, `Sütun 2` gibi güvenli geçici adlar verilir ve kullanıcı düzenler.
- Her hücre `görsel no`, satır ve OCR güveniyle izlenebilir kalır.

**Kabul:** Düzenli test görseli, anlamlı başlıklar/satırlar ile doğrulanabilir tablo adayına dönüşür. Düşük güvenli veya serbest metin görseli tablo diye sunulmaz.

## Aşama 3 — PDF'den tablo çıkarma

**Hedef:** Metin tabanlı PDF'lerdeki tabloları sayfa bazında ayırmak.

- Önce PDF'nin metin yerleşimi/ayraç yapısı incelenir; her tablo ayrı aday olur.
- Tarama PDF'sinde metin yoksa kullanıcıya “görüntü kalitesi nedeniyle tablo çıkarılamadı” denir; sessizce boş tablo üretilmez.
- Sayfa numarası ve tablo sırası her çıktı hücresinin kaynağında kalır.

**Kabul:** Aynı PDF'deki iki farklı tablo iki aday olarak görünür; düz metin paragrafları tabloya çevrilmez.

## Aşama 4 — Kullanıcıya açık doğrulama ve temiz sürüm

**Hedef:** Teknik bilgi gerektirmeden kullanıcı doğru tabloyu onaylayabilsin.

- Veri merkezinde kaynak kartı `Tablo bulundu`, `Kontrol gerekli` veya `Tablo bulunamadı` durumunu açıklar.
- Önizleme, başlıkları ve örnek satırları gösterir; kullanıcı başlıkları düzenleyebilir ve yanlış satırları hariç bırakabilir.
- Onayda yeni bir temiz veri sürümü oluşturulur; `hangi sayfadan/görselden hangi satır geldi` geçmişi saklanır.

**Kabul:** Onay/red işlemi sadece seçili projeyi etkiler; red ham dosyayı ve eski sonuçları değiştirmez.

## Aşama 5 — Dosyalar arası ilişki önerileri

**Hedef:** Birden fazla tabloyu güvenli biçimde ilişkilendirmek.

- Alan adı benzerliği, değer örtüşmesi, tür uyumu ve benzersizlik ile ilişki adayları hesaplanır.
- Kullanıcıya “Satışlar’daki `müşteri_no`, Müşteriler’deki `müşteri_no` ile eşleşiyor olabilir” gibi sade öneri verilir.
- Kapsama, çoğalma riski ve eşleşmeyen kayıt sayısı görünür; düşük güvenli ilişki onaysız uygulanmaz.

**Kabul:** Doğrulanmış ilişki yeni türetilmiş sürüm üretir; ilişki yoksa kaynaklar aynı proje paketinde ayrı kalır.

## Aşama 6 — Proje veri paketi, analiz ve içgörü

**Hedef:** Kullanıcı çıktılarını tek yerden kullanabilsin.

- Proje veri paketi XLSX: her doğrulanmış tablo ayrı sekme, `Veri sözlüğü` ve `Kaynak geçmişi` sekmeleri.
- Analiz agent'ı yalnız onaylı/tanımlı tabloları seçer; her otomatik içgörü hangi tablo/alanlardan çıktığını sade dilde söyler.
- Kanıta Sor, raporlar ve grafikler aktif proje içindeki bu doğrulanmış kaynaklarla sınırlı kalır.

**Kabul:** Çok kaynaklı demo projesinde paket, içgörü ve Kanıta Sor başka proje verisi karıştırmadan çalışır.

## Test sırası

Her aşamada önce parser/service testleri, sonra API kapsam testi, sonra frontend etkileşim testi, en son local Docker + gerçek dosya ile uçtan uca deneme çalıştırılır. Bir aşama geçmeden sonrakine geçilmez.
