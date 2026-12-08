# SDS-07 · ISO 9001'e Uygun IT Servis Masası ve Süreç Takip Sistemi

Kurumsal IT destek taleplerini (**Incident & Change Management**) ISO 9001 Kalite Yönetim Sistemi
prensiplerine göre yöneten servis masası yazılımı.

| Hedeflenen çıktı | Karşılığı |
|---|---|
| SLA ihlal uyarı ve eskalasyon mekanizması | `app/sla.py`, `app/services/sla_monitor.py` — %75'te uyarı, %100'de ihlal, %100/%150/%200'de 3 kademeli eskalasyon |
| Müşteri geri bildirim ve memnuniyet anketi modülü | `app/services/surveys.py` — kapanışta otomatik anket, düşük puanda otomatik DÖF |
| ISO 9001 süreç performans göstergeleri (KPI) paneli | `app/services/kpi.py`, `/dashboard` — 10 KPI, hedef karşılaştırması, aylık trend |

Ek olarak: Incident/Change iş akışları, CAB onayı, denetim izi (audit log), düzeltici faaliyet (DÖF / PDCA)
kayıtları, yalnızca yöneticinin değiştirebildiği SLA politikaları ve kalite hedefleri, Türkçe / İngilizce arayüz.

![KPI paneli](docs/ekran-goruntuleri/01-kpi-paneli.png)

## Hızlı başlangıç

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m scripts.seed --reset                          # ~5 aylık demo verisi
uvicorn app.main:app --reload
```

Windows'ta tek tıkla: `baslat.bat` dosyasına çift tıklayın (ilk çalıştırmada sanal ortamı kurar,
demo verisini yükler ve tarayıcıyı açar).

- Web arayüzü: <http://localhost:8000> (KPI paneli, talepler, anketler, DÖF, ayarlar)
- Arayüz dili: sağ üstteki **TR / EN** düğmesiyle Türkçe ve İngilizce arasında geçilir (tercih çerezde saklanır;
  çeviriler `app/i18n.py` içinde)
- API dokümantasyonu (Swagger): <http://localhost:8000/docs>
- **SLA & Hedefler** (ayarlar) sayfası yönetici girişi ister: kullanıcı `admin`, parola `sds07-admin`
  (demo değerleri; `SDS_ADMIN_USER` / `SDS_ADMIN_PASSWORD` ortam değişkenleriyle değiştirin)

Docker ile:

```bash
docker build -t sds07 . && docker run -p 8000:8000 sds07
```

## Testler

```bash
pytest --cov=app                  # 99 test, %93,2 satır kapsamı
ruff check .                      # kod standardı kontrolü
```

FastAPI kurulu olmayan bir ortamda `python -m unittest discover -s tests -t .` da çalışır
(API testleri o durumda atlanır). Sonuçlar: [`docs/test-sonuclari.md`](docs/test-sonuclari.md).

## CI/CD

`.github/workflows/ci.yml` her push / pull request'te sırasıyla çalışır:

1. **lint** — `ruff check`
2. **test** — Python 3.11 ve 3.12'de pytest + kapsam (%80 altı başarısız), JUnit/coverage raporları artefakt olarak saklanır
3. **build** — Docker imajı oluşturulur, konteyner ayağa kaldırılıp `/api/health` ve `/dashboard` duman testi yapılır
4. **deploy** — `main` dalına push'ta imaj GitHub Container Registry'ye (`ghcr.io`) yayınlanır

## Proje yapısı

```
app/
  main.py            FastAPI uygulaması (REST API + web arayüzü, yönetici erişim kontrolü)
  i18n.py            Türkçe / İngilizce arayüz çevirileri
  models.py          Durumlar, sabitler, Pydantic doğrulama şemaları
  workflow.py        Incident / Change durum makineleri ve süreç kuralları
  sla.py             SLA hesaplama motoru (saf fonksiyonlar)
  db.py              SQLite şeması, varsayılan SLA ve KPI hedefleri
  views.py           Web sayfası bağlamları ve şablon filtreleri
  services/
    tickets.py       Talep yaşam döngüsü
    sla_monitor.py   SLA izleme, uyarı ve eskalasyon
    surveys.py       Memnuniyet anketleri
    improvements.py  Düzeltici faaliyetler (DÖF)
    kpi.py           KPI hesaplama ve raporlama
    notify.py        Denetim izi ve bildirimler
  templates/         Jinja2 şablonları
scripts/seed.py      Demo verisi üretici
tests/               Birim, entegrasyon ve API testleri
docs/                Teknik dokümantasyon, ISO eşleme, prosedürler, test sonuçları, ekran görüntüleri, sunum
```

## Dokümantasyon

- [Teknik dokümantasyon](docs/teknik-dokumantasyon.md) — mimari, veri modeli, akışlar, API
- [ISO 9001 eşleme tablosu](docs/iso9001-eslestirme.md) — standart maddeleri ↔ yazılım özellikleri ↔ kanıt
- [Süreç prosedürleri](docs/prosedurler.md) — dokümante edilmiş prosedürler (PRO-01…PRO-05)
- [Test sonuçları](docs/test-sonuclari.md)
- [Ekran görüntüleri](docs/ekran-goruntuleri/) — panel, talepler, talep detayı, anket, DÖF, ayarlar, Swagger, İngilizce arayüz
- [İlerleme raporları](docs/raporlar/) — 2 haftalık 5 rapor
- [Final sunum](docs/sunum/)

## Ekran görüntüleri

| Talep listesi | Talep detayı ve denetim izi |
|---|---|
| ![Talepler](docs/ekran-goruntuleri/02-talepler.png) | ![Talep detayı](docs/ekran-goruntuleri/03-talep-detayi.png) |
| **Düzeltici faaliyetler (DÖF)** | **SLA ve KPI hedefleri** |
| ![DÖF](docs/ekran-goruntuleri/06-dof.png) | ![Ayarlar](docs/ekran-goruntuleri/07-ayarlar.png) |

## Ekip

| Üye | Öğrenci no |
|---|---|
| İlyas Rohat Akyıldız | 2100002523 |
| Mehmet Berke Gülmez | 2100004231 |
| Samira Yıldız | 2200005295 |

## Lisans

[MIT](LICENSE)
