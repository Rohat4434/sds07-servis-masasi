# İlerleme Raporu 4 (Final) · Sürekli İyileştirme, Test ve Teslim

| | |
|---|---|
| **Proje** | SDS-07 · ISO 9001'e Uygun IT Servis Masası ve Süreç Takip Sistemi |
| **Dönem** | Sprint 4 · Hafta 7–8 · [01.12.2026 – 15.12.2026] |
| **Grup** | [Ad Soyad – öğrenci no – rol] |

## 1. Dönem hedefleri ve gerçekleşme

| Hedef | Durum |
|---|---|
| Düzeltici faaliyet (DÖF) modülü, PDCA akışı | Tamamlandı |
| Test kapsamının tamamlanması ve test raporu | Tamamlandı · 93 test, iş mantığında %96,9 satır kapsamı |
| Teknik dokümantasyon, ISO eşleme, prosedürler | Tamamlandı |
| Final sunum | [Tamamlandı / tarih] |

## 2. Yapılan çalışmalar

**DÖF modülü (`services/improvements.py`, `/improvements`).** Kaynaklar: memnuniyet anketi, P1/P2 SLA
ihlali, başarısız değişiklik (otomatik) ve iç denetim (manuel). Akış ISO 9001 10.2'yi zorunlu kılar:

```
Açık → (kök neden + aksiyon planı zorunlu) → Uygulanıyor → Uygulandı
     → (etkinlik doğrulama notu zorunlu) → Etkinliği doğrulandı
```

Etkisiz bulunan aksiyon "Uygulanıyor"a geri döndürülebilir. Aynı talep ve kaynak için mükerrer kayıt açılmaz.

**Test.** 8 test modülünde 93 test: birim (SLA, iş akışı), entegrasyon (gerçek SQLite), arayüz render
ve uçtan uca API testleri. 18 kritik senaryo [test-sonuclari.md](../test-sonuclari.md)'de listelenmiştir.

**Dokümantasyon.** README, teknik dokümantasyon (mimari, veri modeli, akış diyagramları, SLA kuralları,
KPI formülleri, API), ISO 9001 eşleme tablosu (19 madde), 5 prosedür, test raporu.

## 3. Proje çıktılarının değerlendirmesi

| Hedeflenen çıktı | Sonuç | Kanıt |
|---|---|---|
| SLA ihlal uyarı ve eskalasyon mekanizması | %75 uyarı, 3 kademeli hiyerarşik + fonksiyonel eskalasyon, idempotent arka plan kontrolü | `sla.py`, `sla_monitor.py`, 21 test |
| Müşteri geri bildirim ve memnuniyet anketi modülü | Otomatik anket, 4 soru, CSAT/ortalama/yanıt oranı, düşük puanda DÖF | `surveys.py`, 7 test |
| ISO 9001 KPI raporlama paneli | 10 KPI, hedef karşılaştırması, trend, kırılımlar | `kpi.py`, `/dashboard`, 10 test |

## 4. PDCA örneği (demo verisinden)

1. **Planla:** SLA çözüm uyumu hedefi ≥ %90.
2. **Uygula:** Talepler süreçlere göre yönetildi.
3. **Kontrol et:** Haziran ayında uyum %75 ile hedef altında kaldı; P1/P2 ihlalleri otomatik DÖF açtı.
4. **Önlem al:** Örnek DÖF: kök neden "L1'de ağ sorunları için bilgi bankası eksik" → 5 makale ve L1 eğitimi;
   30 gün sonra etkinlik doğrulandı. Ekim'de uyum %94,9'a yükseldi. [Kendi panelinizdeki değerlerle güncelleyin.]

## 5. Öğrenilenler

- Standart şartlarını kod kuralına çevirmek (ör. "etkinlik notu olmadan DÖF kapatılamaz") denetimde kanıt üretmeyi kolaylaştırıyor.
- İş kurallarını çatıdan bağımsız tutmak ve zamanı parametre yapmak, zaman bağımlı sistemleri test edilebilir kılıyor.
- KPI'lar formül, örnek sayısı ve hedefle birlikte sunulmadığında yanıltıcı olabiliyor.

## 6. Bilinen sınırlamalar ve gelecek çalışmalar

Kimlik doğrulama ve rol bazlı yetki, mesai takvimine göre SLA, gerçek e-posta entegrasyonu, çözülen
taleplerin otomatik kapanışı, bilgi bankası ve CMDB entegrasyonu.

## 7. Teslim edilenler

- Kaynak kod: [GitHub bağlantısı]
- Teknik dokümantasyon: `docs/`
- Test sonuçları: `docs/test-sonuclari.md` + CI artefaktları (JUnit, coverage)
- CI/CD: `.github/workflows/ci.yml` · [Actions bağlantısı]
- Sunum: [dosya]
