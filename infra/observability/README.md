# Observability Baseline

- Her iş/tool/import/verifier/export olayı correlation ID ile yazılır.
- Log alanlarında PII, token, API anahtarı ve secret değerleri maskelenir.
- Başlangıç metrikleri: queue depth, latency, error code sayısı, job timeout/retry ve verifier rejection.
- Üretim dashboard/alert sağlayıcısı T10.1 deployment kararıyla bağlanacaktır.
