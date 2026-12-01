# Müşteri geri bildirimleri ve yapıcı öneriler

## Amaç

CSV/Excel tablosu, PDF ve görseller içindeki müşteri yorumlarını aynı proje
bağlamında analiz etmek; kullanıcıya teknik kontrol listesi değil, kanıta
dayanan ve anlaşılır iş fırsatları sunmak.

## Mevcut açık

- Görseller OCR ile okunuyor ancak `image / text / confidence` kaynağı olarak
  kalıyor.
- Bu kaynaklar tablo doğrulamasına yönlendiriliyor ve seçili sayısal veri seti
  için çalışan içgörü üretimine katılmıyor.
- Güvenli geri dönüş açıklaması, kullanıcıya yararlı bir öncelik yerine genel
  “kontrol edin” dili üretebiliyor.

## Aşamalı uygulama

1. **Kaynak toplama ve iz**
   - Aktif projenin görsel/PDF/metin kaynaklarından PII maskelenmiş yorum
     parçalarını topla.
   - Her parçanın kaynak dosya, OCR güveni ve konum bilgisini sakla.
   - Kullanıcıya kaç dosya ve kaç yorumun okunduğunu göster; kaynak metnini
     sessizce başka projeye veya modele göndermeme kuralını koru.

2. **Nitel analiz ajanı**
   - LLM varsa yalnız maskelenmiş yorum parçalarıyla konu, olumlu/olumsuz
     ifade ve tekrar yoğunluğu için yapılandırılmış öneri üretsin.
   - Çıktı şeması kaynak alıntısı, etkilenen yorum sayısı, güven ve belirsizlik
     içersin. Şema/kanıt doğrulamasından geçmeyen model çıktısı yayınlanmaz.
   - LLM yoksa yerel, açıklanabilir tema/ifade sayımı kullanılsın ve bunun
     sınırlılığı açıkça yazılsın.

3. **Yapıcı öneri katmanı**
   - Dil: “Şu geri bildirimlerde X sık geçiyor. X'i iyileştirmek, Y sürtünmesini
     azaltma fırsatı sunabilir.”
   - Kesin satış artışı yalnız yorumlara dayanarak iddia edilmez. Satış verisi
     de varsa öneri, ölçülebilir bir deneme ve önce/sonra metriği ile bağlanır.
   - Her öneri `Gördüğümüz`, `İş fırsatı`, `Beklenen fayda`, `Nasıl ölçeriz?`
     yapısında gösterilir.

4. **Arayüz ve proje kapsamı**
   - Veri ve analiz ekranına “Müşteri yorumlarını analiz et” eylemi eklenir.
   - Sonuç yalnız aktif projeye ait yorumları kullanır; İçgörüler, Kanıta Sor
     ve Raporlar aynı nitel kanıt paketini görür.
   - Kaynak listesi üç görselin de analizde kullanıldığını açıkça gösterir.

5. **Test kapısı**
   - Üç yorum görseli + bir CSV ile E2E senaryo: OCR, maskeleme, kaynak sayısı,
     tema analizi, öneri, proje izolasyonu, Kanıta Sor ve rapor kapsamı.
   - Model kapalı ve model bozuk yanıt senaryoları için güvenli geri dönüş.

6. **Temiz çıktı ve indirme sözleşmesi**
   - Her temiz çıktı, kullanıcı tarafından okunabilir bir adla saklanır:
     `Satışlar — temiz veri`, `Müşteri yorumları — görsel 1`,
     `Müşteri yorumları — birleşik tema verisi`, `Eylül analizi — ana tablo`.
   - Orijinal dosya değişmez; temiz çıktının hangi kaynak dosyadan ve hangi
     kurallarla oluştuğu her zaman görülebilir.
   - Uygun anahtarı bulunan yapılandırılmış kaynaklar için AI birleştirme
     önerisi hazırlar. Kullanıcı önizleme ve onaydan sonra ayrı bir ana tablo
     oluşturur; yorum/metin kaynakları zorla bu tabloya katılmaz.
   - İndirme seçenekleri: tek temiz kaynak (CSV/XLSX), onaylı ana tablo
     (CSV/XLSX) ve tüm temiz kaynaklar + kalite geçmişi + içgörü kapsamını
     içeren proje paketi (ZIP).

7. **Kullanıcı arayüzü ilkesi**
   - Veri merkezi ilk görünümünde yalnız `Kaynaklar`, `Temiz çıktılar` ve
     `Ana tablo` bölümleri yer alır. Teknik kimlikler, çalışma adları ve
     araç sürümleri `Nasıl oluşturuldu?` ayrıntısında kalır.
   - Her kaynak için net durum: `Okundu`, `AI inceledi`, `Temiz çıktı hazır`,
     `Onay bekliyor` veya `Kullanılamadı`.
   - Birincil eylem, uygun durumda `Tüm kaynakları analiz et` olur; kullanıcı
     veri türüne göre hangi ajanların çalışacağını seçmek zorunda kalmaz.

## AI ve doğrulama sınırı

- AI; dosyanın anlamını/sınıfını, sütun başlıklarını, yorum temalarını,
  önerilen analizleri ve uygun tablo bağlantılarını değerlendirir.
- AI'nın önerdiği tablo yapısı, eşleşme veya iş önerisi kanıt/şema denetiminden
  geçmeden kalıcı veri ya da kesin sonuç olarak gösterilmez.
- CSV/XLSX yazımı, satır sayıları, dönüşüm geçmişi ve indirilebilir artefakt
  üretimi deterministik kalır. Bu AI'yı devre dışı bırakmak değil; AI'nın
  kararını izlenebilir ve geri alınabilir kılmaktır.

## Kabul ölçütleri

- Üç görselden gelen yorumların her biri analiz kapsamı ve kaynak listesinde
  görünür.
- Öneri hangi yoruma/temaya dayandığını söyler; veri dışı satış garantisi vermez.
- Başka proje/şirket kaynağı hiçbir aşamada analize veya yanıta karışmaz.
- Nitel kaynaklar tabloya zorla dönüştürülmez; yorum verisi olarak işlenir.
