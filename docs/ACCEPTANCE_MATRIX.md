# PRD Kabul ve Güvenlik Test Matrisi

Bu matris, MVP kabul koşullarını uygulanmış testler ve tekrar çalıştırılabilir doğrulama komutlarıyla eşler. Sağlayıcı seçimi bekleyen işler ayrıca belirtilir; bu satırlar tamamlanmış kabul edilmez.

| Kabul alanı | Otomatik test | Fixture / negatif senaryo | CI komutu |
|---|---|---|---|
| Makro/parola/bozuk CSV | `test_import_limits.py`, `test_parsers.py`, `test_api.py` | XLSM, limit aşımı, UTF-8 hata, hatalı başlık | `PYTHONPATH=backend python3 -m pytest backend/tests/test_import_limits.py backend/tests/test_parsers.py -q` |
| Ham PII egress | `test_pii_gateway.py`, `test_insight_policy.py` | e-posta/telefon, belirsiz PII, insight e-posta metni | `PYTHONPATH=backend python3 -m pytest backend/tests/test_pii_gateway.py backend/tests/test_insight_policy.py -q` |
| Keyfi tool input | `test_tool_security.py` | shell benzeri tool adı, serbest SQL argümanı, timeout | `PYTHONPATH=backend python3 -m pytest backend/tests/test_tool_security.py -q` |
| Review ve checkpoint resume | `test_review_resume.py`, `test_workflow_durability.py` | approve/reject/edit, restart, cancel, retry | `python3 infra/scripts/service_tests.py` |
| Confidence ve insufficient data | `test_verifier.py` | örneklem < 10, tekrar üretilebilir skor | `PYTHONPATH=backend python3 -m pytest backend/tests/test_verifier.py -q` |
| Lineage ve workspace izolasyonu | `test_lineage.py`, `test_workspace_isolation.py` | immutable source, cross-workspace erişim | `python3 infra/scripts/service_tests.py` |
| Deterministik connection/analysis | `test_connections.py`, `test_analysis_determinism.py` | düşük coverage, aynı input → aynı output | `PYTHONPATH=backend python3 -m pytest backend/tests/test_connections.py backend/tests/test_analysis_determinism.py -q` |
| Frontend kritik akışlar | `frontend/src/features/**/*.test.tsx` | import, review, evidence trace, reports | `cd frontend && npm test -- --run && npm run build` |
| Docker iç ağ | `db-test` compose profili | host port açmadan PostgreSQL entegrasyonu | `python3 infra/scripts/service_tests.py` |

## Zorunlu Güvenlik Kapıları

- Ham PII, LLM veya harici sağlayıcı payload’ına aktarılmaz; belirsiz PII fail-closed durur.
- Keyfi shell, Python kaynak metni veya SQL tool adı/argümanı çalışmaz.
- Workspace sınırı, immutable ham sürüm ve clean-only export regresyon testleriyle korunur.
- Test dışında gerçek OAuth, gerçek process/container sandbox, kalıcı analytics sink ve üretim secret manager sağlayıcı kararı gerektirir.

## Yayın Öncesi Komutlar

```sh
TRUVEN_PYTHONPATH=/Users/nazlicanaydemir/Library/Python/3.9/lib/python/site-packages \
PYTHONPATH="$TRUVEN_PYTHONPATH:backend" python3 -m pytest backend/tests -q

cd frontend && npm test -- --run && npm run build

python3 infra/scripts/service_tests.py
```
