# Test Planı ve Sonuçları

## 1. Test stratejisi

| Seviye | Kapsam | Araç | Dosya |
|---|---|---|---|
| Birim | SLA motoru, iş akışı kuralları, önceliklendirme matrisi, biçimlendirme | unittest / pytest | `test_sla.py`, `test_workflow.py` |
| Entegrasyon (servis + veritabanı) | Talep yaşam döngüsü, SLA izleme/eskalasyon, anket, DÖF, KPI | gerçek SQLite (geçici dosya) | `test_tickets.py`, `test_sla_monitor.py`, `test_surveys_improvements.py`, `test_kpi.py` |
| Arayüz | Tüm sayfaların gerçekçi demo verisiyle hatasız render edilmesi | Jinja2 | `test_views.py` |
| Uçtan uca (API) | REST uçları, hata kodları (404/409/422), web formları | FastAPI TestClient | `test_api.py` |
| Duman (smoke) | Docker konteynerinin ayağa kalkması | CI, curl | `.github/workflows/ci.yml` |

**Zaman kontrolü:** Servisler `now` parametresi aldığından SLA senaryoları ("%77'de uyarı, %102'de ihlal,
%202'de 3. seviye eskalasyon") gerçek zaman beklenmeden test edilir.

**KPI doğrulaması:** `test_kpi.py`, sonuçları elle hesaplanmış 5 talepli sabit bir veri seti kurar ve
her göstergenin beklenen değeri verdiğini doğrular (ör. ilk yanıt ortalaması (5+45+10+5+5)/5 = 14 dk).

## 2. Kritik test senaryoları

| # | Senaryo | Beklenen | Sonuç |
|---|---|---|---|
| T-01 | P2 talep, 23. dakikada (ilk yanıt %77) kontrol | Tek bir ilk yanıt uyarısı | Geçti |
| T-02 | Aynı kontrolün tekrar çalışması | Yeni bildirim üretilmez (idempotent) | Geçti |
| T-03 | Çözüm süresinin %100 / %150 / %200'ü | Eskalasyon seviyesi 1 / 2 / 3 | Geçti |
| T-04 | 2 saat beklemede kalan talep | Hedef tarih 2 saat ötelenir, ihlal oluşmaz | Geçti |
| T-05 | P1 çözüm ihlali | Otomatik DÖF (kaynak: SLA ihlali) | Geçti |
| T-06 | P4 ihlali | DÖF açılmaz | Geçti |
| T-07 | Çözüm notu olmadan çözme | Reddedilir (API: 409) | Geçti |
| T-08 | Standart değişiklik | CAB onayı olmadan onaylanabilir | Geçti |
| T-09 | Normal değişiklik, onaylayan yok | Reddedilir | Geçti |
| T-10 | Geri alınan değişiklik | Otomatik DÖF (kaynak: başarısız değişiklik) | Geçti |
| T-11 | Talep kapanışı | Anket oluşturulur ve bildirilir | Geçti |
| T-12 | Anket puanı 2 veya "çözülmedi" | Otomatik DÖF | Geçti |
| T-13 | Aynı anketi iki kez yanıtlama | Reddedilir | Geçti |
| T-14 | Puan 0 veya 6 | Doğrulama hatası | Geçti |
| T-15 | Kök neden olmadan DÖF'ü uygulamaya alma | Reddedilir | Geçti |
| T-16 | Etkinlik notu olmadan DÖF kapatma | Reddedilir | Geçti |
| T-17 | Öncelik P3 → P1 | Hedefler oluşturma anından yeniden hesaplanır, gerekçe izde | Geçti |
| T-18 | Değişiklik talebinde geri dönüş planı yok | Doğrulama hatası (422) | Geçti |

## 3. Sonuçlar

Çalıştırma: `python -m unittest discover -s tests -t .` (Python 3.13, FastAPI'siz ortam)

| Modül | Test | Geçti | Atlandı | Başarısız |
|---|---|---|---|---|
| test_workflow | 12 | 12 | 0 | 0 |
| test_sla | 14 | 14 | 0 | 0 |
| test_tickets | 19 | 19 | 0 | 0 |
| test_sla_monitor | 7 | 7 | 0 | 0 |
| test_surveys_improvements | 12 | 12 | 0 | 0 |
| test_kpi | 10 | 10 | 0 | 0 |
| test_views | 8 | 8 | 0 | 0 |
| test_api | 11 | — | 11 | — |
| **Toplam** | **93** | **82** | **11** | **0** |

`test_api.py` bu ortamda FastAPI kurulu olmadığı için atlandı; CI hattında (`pip install -r
requirements-dev.txt` sonrası) tüm 93 test çalışır. CI çıktısındaki JUnit (`junit.xml`) ve kapsam
(`coverage.xml`) raporları GitHub Actions artefaktı olarak indirilebilir; ilk CI çalıştırmasından sonra
bu tabloyu o sonuçlarla güncelleyin.

**Satır kapsamı (FastAPI katmanı hariç, iş mantığı modülleri):** %96,9

| Modül | Kapsam |
|---|---|
| sla.py, workflow.py, db.py, views.py | %100 |
| services/sla_monitor.py, services/notify.py | %100 |
| services/kpi.py | %98,3 |
| services/improvements.py | %97,2 |
| models.py | %97,1 |
| services/surveys.py | %96,5 |
| services/tickets.py | %91,9 |

CI'da kapsam eşiği %80'dir; altına düşerse hat başarısız olur.
