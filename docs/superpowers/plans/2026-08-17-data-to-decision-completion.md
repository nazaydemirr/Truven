# Veri–Karar Akışı Tamamlama Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Seçili proje için gerçek veri önizlemesi, proje özeti ve sonuç/karar ekranlarını kalıcı, izole ve testli biçimde tamamlamak.

**Architecture:** Backend, proje kapsamlı verileri ve tek bir özet payload'ını üretir; frontend yalnızca bu sözleşmeleri görüntüler. Her yeni sayım ve tarih kalıcı repository kayıtlarından türetilir.

**Tech Stack:** FastAPI, SQLAlchemy/PostgreSQL, Python 3.9, React, TypeScript, Vitest, pytest.

## Global Constraints

- `workspace_id` ve `project_id` izolasyonu korunur.
- Uydurma veri veya sonuç gösterilmez.
- Frontend `/api` göreli URL kullanır.

---

### Task 1: Gerçek veri önizlemesi

**Files:** `backend/app/main.py`, dataset repository/service, `backend/tests/test_company_projects.py`, `frontend/src/features/review/DataHubReview.tsx`.

- [ ] Önizleme endpointi için gerçek CSV sütunları ve ilk 100 satırı bekleyen test yaz.
- [ ] Failing testi çalıştır.
- [ ] Veri sürümü önizleme endpointini ve projeye aitlik kontrolünü uygula.
- [ ] DataHub'daki placeholder tabloyu gerçek önizleme, kalite ve dönüşüm durumuyla değiştir.
- [ ] Backend/frontend odak testlerini çalıştır.

### Task 2: Tek proje özeti sözleşmesi

**Files:** `backend/app/main.py`, repository katmanı, `backend/tests/test_company_projects.py`, `frontend/src/features/projects/companyApi.ts`, `frontend/src/App.tsx`.

- [ ] Veri seti/içgörü/rapor/inceleme sayıları, son etkinlik ve türetilmiş durum için failing API testi yaz.
- [ ] Failing testi çalıştır.
- [ ] Proje listesi payload'ını aggregate özetle genişlet.
- [ ] Ana sayfa kartlarını gerçek özet verilerine, arama ve kalıcı seçim durumuna bağla.
- [ ] Odak testlerini çalıştır.

### Task 3: İçgörü, rapor ve karar açıklığı

**Files:** `frontend/src/features/insights/InsightWorkspace.tsx`, `frontend/src/features/reports/Reports.tsx`, `frontend/src/features/review/DataHubReview.tsx`, ilgili API/test dosyaları.

- [ ] Her ekran için proje-bağlamlı boş durum ve gerçek meta veriyi bekleyen test yaz.
- [ ] Failing testi çalıştır.
- [ ] İçgörüye güven/kanıt/sınırlılık; rapora kaynak sürümü; karara sebep/etki/öneri alanlarını bağla.
- [ ] Odak testlerini çalıştır.

### Task 4: Uçtan uca kanıt

- [ ] İki şirket, üç proje ve kontrollü CSV ile kapsam izolasyon senaryosu yaz/çalıştır.
- [ ] `PYTHONPATH=backend python3 -m pytest backend/tests -q` çalıştır.
- [ ] `npm test && npm run build` çalıştır.
- [ ] Yerel tarayıcıda şirket → proje → veri → analiz → içgörü → rapor → karar akışını denetle.
