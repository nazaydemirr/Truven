# MVP Performans ve Dayanıklılık Baseline’ı

## Ölçülen smoke benchmark

| Senaryo | Hedef | Otomatik kanıt |
|---|---|---|
| 10.000 satırlık UTF-8 CSV parse | 4 sn altında smoke bütçesi | `backend/tests/test_performance_resilience.py` |
| Retry/checkpoint | Timeout sonrası checkpoint korunur | `backend/tests/test_workflow_durability.py` |
| Worker restart | PostgreSQL `QUEUED` job yeniden alınır | `backend/tests/test_workflow_durability.py` (Docker iç ağ) |
| Güvenli cancel | Checkpoint sonrası `CANCELLED` | `backend/tests/test_workflow_durability.py` (Docker iç ağ) |
| Limitler | 50 MB / 1M satır fail-closed | `backend/tests/test_import_limits.py` |

Bu ölçüm parse smoke testidir. PRD’nin uçtan uca ilk insight p50/p90 hedefinin gerçek ölçümü, kalıcı worker, gerçek object storage ve LLM/OCR sağlayıcısı bağlandığında staging’de yapılmalıdır.
