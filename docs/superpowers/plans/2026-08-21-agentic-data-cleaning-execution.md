# Agentic Veri Temizleme — Aşamalı Uygulama Akışı

## Çalışma kuralı

Her aşama şu sırayla yürür: hedef ve kabul kriteri → dar kapsamlı test → implementasyon → hedef test → ilgili regresyon → local servis kontrolü → çalışma devri notu. Bir aşama geçmeden sonraki aşamaya kod yazılmaz.

## Aşama 1 — Kaynak envanteri ve güvenli profil

**Amaç:** Aktif proje içindeki her CSV, XLSX, JSON, PDF ve görsel kaynağın türünü, satır/alan yapısını, OCR güvenini ve analize uygunluğunu görünür kılmak.

**Çıktı:** PII’siz, sürümlü `source profile` sözleşmesi; kaynak türü, alan türleri, eksik/yinelenen oranı, OCR güveni ve “tablo olarak kullanılabilir / inceleme gerekli” durumu.

**Kabul:** Aynı projedeki kaynaklar listelenir, başka proje kaynağı görünmez; görsel düşük güvenliyse analize otomatik katılmaz.

**Durum (2026-08-21):** Tamamlandı. Proje-kapsamlı güvenli envanter endpointi ve Veri ve analiz ekranındaki kaynak listesi eklendi; dönüşüm/temizleme henüz başlatılmadı.

## Aşama 2 — Deterministik temizleme çekirdeği

**Amaç:** Format normalizasyonu, boş değer, tekrar, tarih ve para/yüzde standardizasyonunu ham veriye dokunmadan temiz sürüme uygulamak. Anlamsal alan adı yeniden adlandırmaları bu aşamada otomatik uygulanmaz; Data Understanding/Planlama aşamasında öneri ve kullanıcı onayı gerektirir.

**Çıktı:** Ham sürüm → temiz sürüm; değişiklik günlüğü ve kalite özeti.

**Kabul:** Her değişiklik neden kodu ve önce/sonra özeti taşır; ham sürüm değişmez; CSV/XLSX dışa aktarımı temiz sürümü verir.

**Durum (2026-08-21):** Tamamlandı. Güvenli deterministik kurallar ayrı, kalıcı temiz sürüme uygulanır; düşük güvenli/anlamsal alan adı dönüşümleri sonraki onaylı planlama aşamasına bırakıldı.

## Aşama 3 — Data Understanding Agent

**Amaç:** PII’siz profil ile proje amacını yorumlayıp hangi alanların tarih, metrik, kategori, kimlik veya potansiyel eşleşme anahtarı olduğunu önermek.

**Çıktı:** Şemalı alan anlamı/eşleştirme önerileri ve güven seviyesi.

**Kabul:** AI ham satır görmez; geçersiz şema veya PII riski fail-closed reddedilir; LLM kapalıyken deterministik fallback çalışır.

**Durum (2026-08-22):** Tamamlandı. Seçili veri setinde UI üzerinden çağrılabilir; geçerli fake provider, geçersiz provider ve LLM'siz fallback doğrulandı.

## Aşama 4 — Temizlik Planlama Agent’ı ve kullanıcı onayı

**Amaç:** Agent’ın önerilerini uygulanabilir temizlik adımlarına dönüştürmek; düşük güvenli veya veri kaybı riski taşıyan adımları kullanıcı incelemesine vermek.

**Çıktı:** Önizlenebilir temizleme planı, etki özeti ve onay/ret/düzenleme akışı.

**Kabul:** Onaysız yıkıcı değişiklik uygulanmaz; onaylanan plan idempotent çalışır ve yeniden başlatmada sürer.

## Aşama 5 — Çok kaynaklı eşleştirme ve görsel tablo doğrulaması

**Amaç:** Aynı proje içindeki yapılandırılmış kaynakları alan eşleştirmesiyle birleştirmek; görsel/PDF OCR tablosunu yalnız yeterli güven ve doğrulama varsa dahil etmek.

**Çıktı:** Kaynak eşleştirme önerisi, kapsama oranı, çakışma raporu ve birleşik temiz görünüm.

**Kabul:** Farklı proje/şirket verisi karışmaz; düşük güvenli görsel veri otomatik birleşmez; kullanıcı hangi kaynakların kullanılacağını görür.

**Durum (2026-08-22):** Tamamlandı. OCR/PDF adayları otomatik birleşmez; satır-sütun taslağı yalnız inceleme kaydında gösterilir. Onaylanmış taslak, kaynak dosyayı değiştirmeden ayrı proje dataset/sürümü olarak saklanır.

## Aşama 6 — Agentic analiz, içgörü ve uçtan uca kabul

**Amaç:** Temiz ve onaylı veri üzerinden Analysis sub-agent’larının planlanması, verifier ile kanıtlanması, Insight/Report/Ask agent’larının aynı proje kapsamıyla çalışması.

**Çıktı:** Proje amacına ve veri profiline göre değişen, kanıtlı içgörü/rapor/soru-cevap.

**Kabul:** CSV + görsel + farklı sektör test senaryolarında farklı analiz planları seçilir; tam backend/frontend/Docker ve canlı tarayıcı denetimi geçer.

**Durum (2026-08-22):** Tamamlandı. Tam backend regresyon, tam frontend regresyon/production build ve local API/web süreklilik kontrolleri geçti.
