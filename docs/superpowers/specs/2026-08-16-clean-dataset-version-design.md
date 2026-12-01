# Clean Dataset Version Tasarımı

## Amaç

Worker'ın immutable raw dataset version'dan deterministik biçimde temiz çıktı üretmesi, bu çıktıyı object storage'a yazması ve lineage bilgisi olan tekil bir clean dataset version olarak kaydetmesi.

## Kapsam

Bu dilim yalnızca clean version üretimini kapsar. CSV/XLSX export üretimi sonraki dilimde clean version'dan beslenecektir.

## Akış

1. Worker, job'ın bağlı olduğu raw dataset version'ı alır.
2. Raw nesne `storage_ref` ile object storage'dan okunur.
3. Mevcut deterministic cleaning kuralları uygulanır; raw veri ve raw version değiştirilmez.
4. Temiz satırlar `clean/{workspace_id}/{dataset_id}/{job_id}.csv` altında saklanır.
5. Dataset repository, `parent_version_id` raw version kimliği, `operation_id` `cleaning.v1` ve `idempotency_key` `{job_id}:cleaning.v1` ile clean version oluşturur.
6. Aynı job yeniden çalıştığında repository mevcut clean version'ı döndürür; ikinci bir version veya artifact oluşmaz.

## Hata Davranışı

- Raw version veya kaynak artifact bulunamaz ya da okunamazsa clean version oluşturulmaz ve worker job'ı başarısız olur.
- Cleaning hard-stop'u bir dönüşümü güvensiz bulursa temiz çıktı üretilmez; ham veri korunur.
- Storage yazımı başarısızsa clean version metadata'sı oluşturulmaz.
- Storage yazımı başarılı fakat version kaydı başarısızsa job başarısız olur; artifact kullanıcıya clean version olarak sunulmaz.

## Doğrulama

- Başarılı akış clean artifact, doğru row count ve raw version'a lineage bağlantısı oluşturur.
- Raw artifact içerik olarak değişmeden kalır.
- Aynı job için tekrar deneme tek bir clean version döndürür ve yeni artifact yazmaz.
- Storage hatasında clean version kaydı oluşmaz.

## Sınırlar

- Clean artifact CSV olarak saklanır; parquet dönüşümü ve CSV/XLSX export endpoint'leri bu dilime dahil değildir.
- Review kararıyla bekleyen dönüşümlerin uygulanması bu dilimde değiştirilmez.
