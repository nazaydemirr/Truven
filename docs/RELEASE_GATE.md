# Truven MVP Release Gate

## Otomatik Kanıt

- Backend regresyon: `PYTHONPATH=backend python3 -m pytest backend/tests -q`
- Frontend regresyon/build: `cd frontend && npm test -- --run && npm run build`
- Kalıcı workflow/lineage: `python3 infra/scripts/service_tests.py`
- Staging web image smoke check: `docker build --build-arg VITE_API_ORIGIN=https://api.staging.example -f frontend/Dockerfile -t truven-web-staging-smoke .`
- Bağımsız staging Nginx kontrolü: `docker run --rm --network none truven-web-staging-smoke nginx -t`
- Kabul ve güvenlik eşlemesi: [ACCEPTANCE_MATRIX.md](ACCEPTANCE_MATRIX.md)
- İzole yerel HTTP/worker ve restore provası: `python3 infra/scripts/local_release_check.py`
- Prova ve Compose yapılandırma korumaları: `python3 -m pytest infra/tests -q -o asyncio_default_fixture_loop_scope=function`

Web image smoke check yalnız image'ın production static artifact olarak oluştuğunu kanıtlar; Railway kaynağı oluşturmaz ve production yayın onayı yerine geçmez.

## UAT Demo Akışı

`Upload → Review → Clean Dataset → Connection → Verified Insight → Export`

1. Kullanıcı workspace içinde CSV, XLSX, JSON, PDF veya PNG/JPG kaynağı seçer; limit/makro/encoding hataları güvenli biçimde görünür. PDF ve görseller yerelde çıkarılır, ham dosya dış LLM'e gönderilmez.
2. Quality Issue düşük güvenliyse Review Queue’dan Approve/Reject/Edit kararı verilir ve checkpoint korunur.
3. Clean dataset version oluştuğu; raw sürümün değişmediği doğrulanır.
4. İki clean dataset için coverage/cardinality ölçülü teknik connection görünür; düşük coverage otomatik join olmaz.
5. Verified insight confidence, kapsam, sınırlılık ve Show Your Work trace ile görüntülenir.
6. Clean-only CSV ve evidence PDF export oluşturulur; Reports durum satırında izlenir.

## Yayın Kararı

- [ ] Tüm otomatik test komutları release adayında yeşil.
- [ ] Staging’de UAT demo akışı tamamlandı ve correlation ID kanıtları kaydedildi.
- [ ] Backup/restore testi ve rollback sorumlusu onaylandı.
- [ ] PII egress, tool validation ve workspace isolation negatif testleri yeşil.

## Bloklayan Açık Kararlar

- OAuth: Google OAuth client ID/secret, callback URL, token encryption ve Drive erişim bölgesi seçilmeden gerçek Drive import/export yayınlanamaz.
- Gerçek process/container sandbox, CPU/RAM/disk/network izolasyon sağlayıcısı seçilmeden untrusted tool execution üretime alınamaz.
- Managed PostgreSQL, queue, object storage, secret manager, log/metric sink, region ve retention politikaları seçilmeden production rollout yapılmaz.
- PRD’de açık biçimde tanımlanmayan confidence sabitleri/otomatik dönüşüm eşikleri ürün sahibi tarafından onaylanmalıdır.

## Mevcut Durum

28 Ekim 2026'da sentetik verili izole yerel prova tamamlandı: gerçek HTTP import/review/analiz/rapor işleri, proje izolasyonu ve API/worker restart kalıcılığı geçti. Beş dosya indirildi; 29 PostgreSQL tablosu ve 32 MinIO nesnesi geri yüklemede içerik özetleriyle eşleşti. Kanıt ve tekrar çalıştırma: [yerel yayın provası](../infra/runbooks/LOCAL_RELEASE_CHECK.md).

Provada bulunan iki hata düzeltildi: Compose artık inceleme tokenı eşlemesini API'ye iletiyor; kalıcı rapor indirmede eksik/kapsam dışı kayıt `500` yerine `404` dönüyor. Yerel kanıt, dış staging UAT veya production backup/restore onayı yerine geçmez. Gerçek production go-live, yukarıdaki bloklayan altyapı/sağlayıcı kararları ve staging UAT kanıtı tamamlandığında onaylanabilir.
