# Test Planı ve Sonuçları

## 1. Test stratejisi

| Seviye | Kapsam | Araç | Dosya |
|---|---|---|---|
| Birim | SLA motoru, iş akışı kuralları, önceliklendirme matrisi, biçimlendirme | unittest / pytest | `test_sla.py`, `test_workflow.py` |
| Entegrasyon (servis + veritabanı) | Talep yaşam döngüsü, SLA izleme/eskalasyon, anket, DÖF, KPI | gerçek SQLite (geçici dosya) | `test_tickets.py`, `test_sla_monitor.py`, `test_surveys_improvements.py`, `test_kpi.py` |
| Arayüz | Tüm sayfaların gerçekçi demo verisiyle hatasız render edilmesi | Jinja2 | `test_views.py` |
| Uçtan uca (API) | REST uçları, hata kodları (401/404/409/422), web formları, yönetim ekranı erişim kontrolü | FastAPI TestClient | `test_api.py` |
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
| T-19 | Ayarlar sayfası / SLA politikası API'si kimlik bilgisi olmadan veya yanlış parolayla | 401, değişiklik yapılmaz | Geçti |
| T-20 | Yönetici KPI hedefini ve SLA politikasını değiştirir | Değişiklikler yönetici adıyla denetim izine yazılır | Geçti |
| T-21 | Tanımsız KPI koduna hedef girilir | Reddedilir, hata mesajı gösterilir | Geçti |
| T-22 | Arayüz İngilizceye çevrilir | KPI paneli İngilizce başlıklarla render edilir, Türkçe başlık kalmaz | Geçti |
| T-23 | KPI paneli internet bağlantısı olmadan açılır | Grafik kütüphanesi uygulamanın kendisinden (`/static`) yüklenir | Geçti |

## 3. Sonuçlar

Çalıştırma: `pytest --cov=app` (tüm bağımlılıklar kurulu, FastAPI dahil). CI hattında aynı komut Python 3.11
ve 3.12 ile çalışır; JUnit (`junit.xml`) ve kapsam (`coverage.xml`) raporları GitHub Actions artefaktı olarak
saklanır.

| Modül | Test | Geçti | Atlandı | Başarısız |
|---|---|---|---|---|
| test_workflow | 12 | 12 | 0 | 0 |
| test_sla | 14 | 14 | 0 | 0 |
| test_tickets | 19 | 19 | 0 | 0 |
| test_sla_monitor | 7 | 7 | 0 | 0 |
| test_surveys_improvements | 12 | 12 | 0 | 0 |
| test_kpi | 10 | 10 | 0 | 0 |
| test_views | 10 | 10 | 0 | 0 |
| test_api | 15 | 15 | 0 | 0 |
| **Toplam** | **99** | **99** | **0** | **0** |

`ruff check .` → hata yok.

**Toplam satır kapsamı (FastAPI katmanı dahil):** %93,2 (1022 satırın 952'si)

| Modül | Kapsam |
|---|---|
| sla.py, workflow.py, db.py, views.py, config.py | %100 |
| services/sla_monitor.py, services/notify.py, services/kpi.py | %100 |
| models.py | %99 |
| i18n.py | %97 |
| services/improvements.py | %96 |
| services/surveys.py | %95 |
| services/tickets.py | %91 |
| main.py (HTTP katmanı) | %81 |
| clock.py | %81 |

CI'da kapsam eşiği %80'dir; altına düşerse hat başarısız olur.

### Sürüm geçmişi

| Sürüm | Test | Kapsam | Not |
|---|---|---|---|
| 1.0.0 | 95 | %92,7 | DÖF modülü, TR/EN arayüz, arayüz ve API testleri |
| 1.1.0 | 99 | %93,2 | Yönetim ekranı erişim kontrolü, KPI hedefi denetim izi, grafik kütüphanesinin yerel sunulması (+4 test) |
