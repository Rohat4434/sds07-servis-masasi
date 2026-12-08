# Teknik Dokümantasyon

**Proje:** SDS-07 · ISO 9001 Kalite Yönetim Standardına Uygun IT Servis Masası ve Süreç Takip Sistemi
**Sürüm:** 1.1.0

## 1. Amaç ve kapsam

Sistem; kurum çalışanlarının IT arıza (Incident) ve değişiklik (Change) taleplerini kaydeder, her talebi
önceliğine göre tanımlı hizmet seviyesi (SLA) hedefleriyle izler, hedef aşılmadan önce uyarır, aşıldığında
yönetime eskale eder, talep kapandığında müşteri memnuniyetini ölçer ve tüm bu verilerden ISO 9001 madde 9.1
kapsamında süreç performans göstergeleri (KPI) üretir. Uygunsuzluklar (SLA ihlali, düşük memnuniyet,
başarısız değişiklik) otomatik olarak düzeltici faaliyet (DÖF) kaydına dönüşür ve PDCA döngüsüyle kapatılır.

**Kapsam dışı (sonraki sürümler):** tam kullanıcı yönetimi ve rol bazlı yetkilendirme (bu sürümde yalnızca
yönetim ekranı yetkili kullanıcıya kapalıdır, bkz. §8.1), gerçek e-posta/SMTP gönderimi, mesai takvimine göre SLA hesabı, bilgi bankası, varlık (CMDB) yönetimi.

## 2. Mimari

Katmanlı mimari kullanılmıştır. İş kuralları (SLA, iş akışı, KPI) web çatısından bağımsız saf Python
modüllerindedir; bu sayede FastAPI olmadan da birim testleri çalıştırılabilir.

```mermaid
flowchart TB
  subgraph Sunum["Sunum katmanı (app/main.py, templates/)"]
    WEB[Web arayüzü - Jinja2]
    API[REST API - FastAPI / OpenAPI]
  end
  subgraph Servis["Servis katmanı (app/services/)"]
    TK[tickets] --- SM[sla_monitor]
    TK --- SV[surveys]
    SV --- IM[improvements]
    SM --- IM
    KPI[kpi]
    NT[notify: audit + bildirim]
  end
  subgraph Alan["Alan katmanı (saf fonksiyonlar)"]
    WF[workflow.py - durum makineleri]
    SLA[sla.py - SLA motoru]
    MD[models.py - şemalar]
  end
  DB[(SQLite)]
  BG[[Arka plan SLA döngüsü - 60 sn]]
  WEB --> Servis
  API --> Servis
  BG --> SM
  Servis --> Alan
  Servis --> DB
```

| Katman | Teknoloji | Sorumluluk |
|---|---|---|
| Sunum | FastAPI, Jinja2, Chart.js (yerel, `app/static/vendor`) | HTTP uçları, formlar, panel, TR/EN arayüz (`i18n.py`) |
| Servis | Python, sqlite3 | İşlem bütünlüğü, denetim izi, bildirim |
| Alan | Python, Pydantic | İş kuralları, doğrulama |
| Veri | SQLite | Kalıcı kayıt (ISO 9001 7.5.3) |

**Tasarım kararları**

- *Zaman enjeksiyonu:* Tüm servis fonksiyonları `now` parametresi alır. SLA testleri gerçek saati beklemeden
  "75. dakikada ne olur" sorusunu deterministik biçimde doğrular; demo verisi de aynı fonksiyonlarla geçmişe
  dönük üretilir.
- *SLA hedefinin talebe kopyalanması:* Hedefler talep açıldığı anda talebe yazılır. Politika sonradan
  değişse bile açık talepler, müşteriye taahhüt edilen hedefle ölçülür.
- *Uyarıların tekrarlanmaması:* `*_warned` / `*_breached` bayrakları sayesinde SLA kontrolü idempotenttir;
  her dakika çalışsa bile aynı uyarıyı bir kez üretir.
- *Harici bağımlılık olmadan çalışma:* Panel grafikleri için Chart.js 4.4.1 uygulamayla birlikte
  (`/static/vendor/`) sunulur; sistem internet bağlantısı olmayan bir sınıf veya kurum ağında da tam çalışır.
- *SQLite:* Kurulum gerektirmez; şema standart SQL olduğundan PostgreSQL'e geçiş yalnızca bağlantı katmanını etkiler.

## 3. Veri modeli

```mermaid
erDiagram
  TICKETS ||--o{ TICKET_COMMENTS : "yorum"
  TICKETS ||--o| SURVEYS : "anket"
  TICKETS ||--o{ AUDIT_LOG : "iz"
  TICKETS ||--o{ NOTIFICATIONS : "bildirim"
  TICKETS ||--o{ IMPROVEMENT_ACTIONS : "DÖF"
  SLA_POLICIES ||--o{ TICKETS : "hedef"
  TICKETS {
    int id PK
    text ticket_type "incident | change"
    text priority "P1..P4"
    text status
    int support_level "L1..L3"
    int escalation_level "0..3"
    text response_due_at
    text resolution_due_at
    int paused_seconds
    int response_breached
    int resolution_breached
    int reopen_count
    text change_type "standard | normal | emergency"
    text change_outcome
  }
  SLA_POLICIES { text priority PK
    int response_minutes
    int resolution_minutes }
  SURVEYS { int ticket_id FK
    text token
    int overall "1-5"
    int resolved_ok }
  IMPROVEMENT_ACTIONS { int id PK
    text source "survey | sla_breach | change_failure | manual"
    text status "open > in_progress > done > verified"
    text root_cause
    text effectiveness_note }
  KPI_TARGETS { text code PK
    real target
    text direction "min | max" }
```

## 4. Süreç akışları

### 4.1 Incident (olay) akışı

```mermaid
stateDiagram-v2
  [*] --> Yeni
  Yeni --> Atandı
  Yeni --> Çalışılıyor
  Yeni --> İptal: gerekçe zorunlu
  Atandı --> Çalışılıyor
  Atandı --> Beklemede
  Atandı --> Çözüldü
  Atandı --> İptal
  Çalışılıyor --> Beklemede: gerekçe zorunlu, SLA durur
  Beklemede --> Çalışılıyor: SLA devam eder
  Çalışılıyor --> Çözüldü: çözüm notu zorunlu
  Çözüldü --> Çalışılıyor: yeniden açma
  Çözüldü --> Kapandı: anket gönderilir
  Kapandı --> [*]
  İptal --> [*]
```

### 4.2 Change (değişiklik) akışı

```mermaid
stateDiagram-v2
  [*] --> Yeni
  Yeni --> OnayBekliyor: normal / acil
  Yeni --> Onaylandı: standart (önceden onaylı)
  OnayBekliyor --> Onaylandı: CAB adı zorunlu
  OnayBekliyor --> Reddedildi: CAB + gerekçe zorunlu
  Reddedildi --> Kapandı
  Onaylandı --> Çalışılıyor
  Çalışılıyor --> Çözüldü: sonuç zorunlu
  Çözüldü --> Kapandı
  note right of Çözüldü: başarısız / geri alındı → otomatik DÖF
```

Geçersiz geçişler `WorkflowError` ile reddedilir (API'de HTTP 409).

### 4.3 Önceliklendirme (ITIL etki × aciliyet matrisi)

| Etki \ Aciliyet | 1 Yüksek | 2 Orta | 3 Düşük |
|---|---|---|---|
| **1 Yüksek** | P1 | P2 | P3 |
| **2 Orta** | P2 | P3 | P4 |
| **3 Düşük** | P3 | P4 | P4 |

## 5. SLA ve eskalasyon kuralları

Varsayılan hedefler (Ayarlar ekranından değiştirilebilir):

| Öncelik | İlk yanıt | Çözüm |
|---|---|---|
| P1 Kritik | 15 dk | 4 saat |
| P2 Yüksek | 30 dk | 8 saat |
| P3 Orta | 2 saat | 24 saat |
| P4 Düşük | 8 saat | 72 saat |

- **İlk yanıt:** Talebin "Yeni" durumundan çıkması, atanması veya müşteriye açık ilk yorum.
- **Etkin süre:** `şimdi − oluşturma − bekleme süreleri`. "Beklemede" iken SLA saati durur, devam edince hedef tarih ötelenir.
- **Uyarı:** Etkin süre hedefin **%75**'ine ulaşınca atanan kişiye bir kez bildirim.
- **İhlal:** Hedef aşılınca bayrak işaretlenir; P1/P2 çözüm ihlalinde otomatik DÖF açılır.
- **Hiyerarşik eskalasyon:**

| Çözüm süresi kullanımı | Seviye | Bildirilen |
|---|---|---|
| < %100 | 0 | L1 Servis Masası |
| ≥ %100 (veya ilk yanıt ihlali) | 1 | L2 Takım Lideri |
| ≥ %150 | 2 | Servis Masası Müdürü |
| ≥ %200 | 3 | BT Direktörü |

- **Fonksiyonel eskalasyon:** Talebin L1'den L2/L3'e atanması denetim izine ayrıca yazılır.
- Kontrol, uygulama içinde 60 saniyede bir arka planda (`SDS_SLA_INTERVAL`) ve panelden elle çalıştırılabilir.

## 6. KPI tanımları (ISO 9001 9.1)

| Kod | Gösterge | Formül (seçili dönem) | Varsayılan hedef |
|---|---|---|---|
| sla_response | SLA ilk yanıt uyumu | ilk yanıtı ihlalsiz talepler / ilk yanıtı verilen talepler | ≥ %95 |
| sla_resolution | SLA çözüm uyumu | ihlalsiz çözülen / çözülen | ≥ %90 |
| mttr | Ortalama çözüm süresi | Σ(çözüm − oluşturma − bekleme) / çözülen | ≤ 24 saat |
| first_response | Ortalama ilk yanıt | Σ(ilk yanıt − oluşturma) / yanıtlanan | ≤ 150 dk |
| fcr | İlk seviyede çözüm | L1'de, eskalasyonsuz, yeniden açılmadan çözülen incident / çözülen incident | ≥ %70 |
| reopen | Yeniden açılma oranı | en az 1 kez yeniden açılan / çözülen | ≤ %5 |
| csat | Müşteri memnuniyeti | 4–5 puan veren / yanıtlanan anket | ≥ %85 |
| csat_avg | Ortalama memnuniyet | Σ genel puan / yanıtlanan anket | ≥ 4.2 |
| survey_rate | Anket yanıt oranı | yanıtlanan / gönderilen | ≥ %30 |
| change_success | Başarılı değişiklik | başarılı / sonucu girilen değişiklik | ≥ %95 |

Örnek sayısı (n) her göstergenin yanında gösterilir; veri yoksa gösterge "Veri yok" olarak işaretlenir ve
hedef değerlendirmesine katılmaz.

## 7. REST API

Tam ve etkileşimli liste: `/docs` (OpenAPI/Swagger). Özet:

| Metot | Uç | Açıklama |
|---|---|---|
| GET | `/api/health` | Sağlık kontrolü |
| GET / POST | `/api/tickets` | Listeleme (filtre: status, ticket_type, priority, q, open_only) / oluşturma |
| GET | `/api/tickets/{id}` | Detay + SLA durumu + yorumlar |
| POST | `/api/tickets/{id}/status` | Durum değişikliği (note, approver, change_outcome) |
| POST | `/api/tickets/{id}/assign` | Atama / fonksiyonel eskalasyon |
| POST | `/api/tickets/{id}/priority` | Öncelik değişikliği (gerekçe zorunlu) |
| POST | `/api/tickets/{id}/comments` | Yorum (müşteriye açık / iç not) |
| GET | `/api/tickets/{id}/audit` | Denetim izi |
| GET / PUT | `/api/sla/policies[/{priority}]` | SLA politikaları (PUT yalnızca yönetici, HTTP Basic) |
| POST | `/api/sla/check` | SLA kontrolünü elle çalıştır |
| GET | `/api/sla/at-risk` | İhlal riski taşıyan talepler |
| GET | `/api/notifications` | Bildirimler |
| GET / POST | `/api/surveys/{token}` | Anket görüntüle / yanıtla |
| GET | `/api/kpi?days=30` | KPI'lar ve hedef değerlendirmesi |
| GET | `/api/kpi/trend?months=6` | Aylık trend |
| GET / POST | `/api/improvements` | DÖF listesi / oluşturma |
| POST | `/api/improvements/{id}/status` | DÖF durum ilerletme |

Hata kodları: **401** yetkisiz (yönetim uçları), **404** kayıt yok, **409** süreç kuralı ihlali, **422** doğrulama hatası.

Örnek:

```bash
curl -X POST localhost:8000/api/tickets -H "Content-Type: application/json" \
  -d '{"title":"VPN bağlanmıyor","impact":2,"urgency":1,"requester_name":"Ali Vural","requester_email":"ali@kurum.local"}'
```

## 8. Yapılandırma

| Ortam değişkeni | Varsayılan | Açıklama |
|---|---|---|
| `SDS_DB_PATH` | `./servicedesk.db` | Veritabanı dosyası |
| `SDS_SLA_INTERVAL` | `60` | SLA kontrol aralığı (sn), 0 = kapalı |
| `SDS_BASE_URL` | `http://localhost:8000` | Anket bağlantılarındaki adres |
| `SDS_L2_LEAD`, `SDS_SD_MANAGER`, `SDS_IT_DIRECTOR` | `...@kurum.local` | Eskalasyon alıcıları |
| `SDS_QUALITY_TEAM` | `kalite-ekibi@kurum.local` | DÖF bildirimleri |
| `SDS_ADMIN_USER` | `admin` | Yönetim ekranı kullanıcı adı |
| `SDS_ADMIN_PASSWORD` | `sds07-admin` | Yönetim ekranı parolası (demo değeri; kurulumda mutlaka değiştirilmeli) |

### 8.1 Yönetim ekranı erişim kontrolü (ISO 9001 5.3, 7.5.3)

SLA politikaları ve KPI hedefleri müşteriye verilen taahhüdü ve kalite hedeflerini belirlediği için yalnızca
yetkili kişi tarafından değiştirilebilir. `/settings` sayfası, `/settings/...` formları ve
`PUT /api/sla/policies/{priority}` ucu HTTP Basic kimlik doğrulaması ister; parola `secrets.compare_digest`
ile sabit sürede karşılaştırılır. Yetkisiz istek **401** döner. Hem SLA politikası hem KPI hedefi
değişiklikleri, değişikliği yapan kullanıcı adıyla denetim izine yazılır (`sla_policy_changed`,
`kpi_target_changed`). Talep ve DÖF ekranları bu sürümde açıktır; rol bazlı yetki §10'da gelecek çalışmadır.

### 8.2 Çok dilli arayüz (TR / EN)

Arayüz Türkçe ve İngilizce kullanılabilir. Sağ üstteki **TR / EN** düğmesi `/lang/{kod}` ucunu çağırır;
seçim `lang` çerezinde bir yıl saklanır ve kullanıcı geldiği sayfaya döndürülür (yalnızca site içi
adreslere yönlendirme yapılır, açık yönlendirme engellenir).

- Kaynak dil Türkçedir. Şablonlardaki metinler `{{ _('...') }}` ile işaretlenir; `app/i18n.py` içindeki
  sözlük Türkçe metni İngilizce karşılığına çevirir. Sözlükte olmayan metin Türkçe gösterilir.
- `{ad}` biçimindeki yer tutucular çeviriden sonra doldurulur (ör. SLA kontrolü özeti).
- Durum, öncelik, kategori ve KPI adları da aynı sözlükten çevrilir; tarih ve saatler Türkiye saatiyle
  (UTC+3) gösterilir.
- Testler: `tests/test_views.py::test_english_rendering`, `test_translate`.

Yeni bir metin eklerken şablona `_()` ile yazılır ve `i18n.py` sözlüğüne İngilizcesi eklenir.
## 9. Kalite güvencesi

- Kod standardı: PEP 8, `ruff` (E, F, W, B kuralları), satır uzunluğu 120.
- Test stratejisi ve sonuçlar: [test-sonuclari.md](test-sonuclari.md) (99 test, %93,2 satır kapsamı).
- Ekran görüntüleri: [ekran-goruntuleri/](ekran-goruntuleri/).
- CI/CD: lint → test (3.11, 3.12) → Docker build + duman testi → GHCR'a yayın.

## 10. Bilinen sınırlamalar ve geliştirme önerileri

1. Yalnızca yönetim ekranı korunuyor; kullanıcı hesapları ve rol bazlı yetki (talep eden / ajan / CAB /
   kalite yöneticisi) henüz yok.
2. SLA 7/24 hesaplanıyor; mesai saati ve resmi tatil takvimi desteklenmiyor.
3. Bildirimler veritabanına ve log'a yazılıyor; SMTP / Teams entegrasyonu `notify.notify()` içine eklenmeli.
4. Çözülen talepler otomatik kapanmıyor (ör. 3 gün sonra otomatik kapanış eklenebilir).
5. Yüksek hacimde KPI hesapları SQL toplama sorgularına taşınmalı.
