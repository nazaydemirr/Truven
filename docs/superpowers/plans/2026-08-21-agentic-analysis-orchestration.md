# Agent ve Sub-Agent Tabanlı Analiz Orkestrasyonu

## Amaç

Truven’i sabit sektör kurallarıyla çalışan bir hesaplayıcıdan, aktif projenin amacını ve veri profilini anlayıp uygun analizleri planlayan kanıt-odaklı bir agent sistemi haline getirmek.

## Değişmez güvenlik sınırları

- AI hiçbir zaman ham satır, dosya, PII, API anahtarı veya serbest SQL/Python/shell erişimi almaz.
- AI yalnız PII’siz veri profili, proje amacı, izinli araç kataloğu ve doğrulanmış ölçüm sonuçlarını görür.
- Model analiz niyeti/önceliği önerir; hesaplama yalnız allowlist deterministic araçlarla yapılır.
- Verifier, her bulguyu kapsam, sayı, proje kimliği, güven ve nedensellik politikası açısından fail-closed doğrular.
- Tüm agent çalışma kayıtları aktif `workspace_id` + `project_id` ile kalıcı olarak sınırlandırılır.

## Roller

| Rol | Tip | Girdi | Çıktı | Yetki |
| --- | --- | --- | --- | --- |
| Data Understanding Agent | AI + profil araçları | PII’siz şema, eksik oranları, tipler, OCR güveni, proje amacı | sektör-bağımsız alan anlamları ve veri kullanılabilirliği | Ham satır yok |
| Analysis Planner Agent | AI | Data Agent çıktısı, izinli araç kataloğu | şemalı analiz niyetleri ve öncelik sırası | Araç çalıştırmaz |
| Analysis Sub-Agent’ları | deterministic | yalnız atanmış niyet + sınırlı veri kapsamı | ölçüm/dağılım/trend/ilişki sonuçları | Allowlist araçlar |
| Verifier Agent | deterministic | araç sonucu + kapsam + trace | yayınlanabilir evidence veya ret | Fail-closed |
| Insight Agent | AI | doğrulanmış evidence package | kullanıcı dilinde açıklama/öneri | Yeni sayı/iddia yok |
| Report & Ask Agent | AI | seçili projenin doğrulanmış evidence’i | rapor bölümü veya kanıta dayalı soru yanıtı | Proje dışına çıkamaz |

## Uygulama aşamaları

### 1. PII güvenli profil sözleşmesi

- [ ] Veri profili, kaynak türü, alan semantiği, tarih/ölçüm/kategori olasılığı, kalite ve OCR güveni için versioned JSON sözleşmesi oluştur.
- [ ] Ham değer/PII içermediğini test eden sanitizer ekle.
- [ ] Data Understanding Agent promptu ve katı JSON validator ekle.

### 2. AI analiz planlama

- [ ] Analysis Planner Agent’a proje amacı, güvenli profil ve tool catalog ver.
- [ ] Yalnız şemalı `analysis_intents` döndüren JSON sözleşmesi/validator ekle.
- [ ] Geçersiz, proje dışı veya izin verilmeyen araç isteğini verifier öncesinde reddet.

### 3. Sub-agent yürütme ve seçim

- [ ] Her onaylı intent için bağımsız deterministic sub-agent çalıştır; ölçüm, tarih trendi, dağılım, ilişki ve kalite kontrollerini destekle.
- [ ] Sonuçları ortak kanıt formatında topla, duplicate/çelişen sonuçları ayıkla ve değer puanına göre sırala.
- [ ] LLM kapalıyken mevcut deterministic profil-bazlı planlayıcı güvenli fallback olarak çalışsın.

### 4. Kanıt, içgörü, rapor ve soru-cevap

- [ ] Verifier’dan geçen en güçlü bulguları proje-kapsamlı içgörülere dönüştür.
- [ ] Insight/Report/Ask agent promptlarını aynı evidence contract’ını kullanacak biçimde sürümle.
- [ ] Arayüzde “AI planladı”, “araç hesapladı”, “kanıt doğruladı” durumlarını açıkça göster.

### 5. Dayanıklılık ve uçtan uca test

- [ ] Fake NVIDIA provider ile agent planı, tool allowlist, PII red, kapsam izolasyonu ve fallback testleri ekle.
- [ ] CSV, görsel OCR, nitel ve farklı sektör örneklerinde farklı planların seçildiğini doğrula.
- [ ] Docker worker yeniden başlatma, job kurtarma ve canlı local smoke testini çalıştır.

