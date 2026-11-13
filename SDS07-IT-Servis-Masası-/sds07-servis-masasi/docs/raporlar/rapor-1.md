# İlerleme Raporu 1 · Gereksinim Analizi ve Tasarım

| | |
|---|---|
| **Proje** | SDS-07 · ISO 9001'e Uygun IT Servis Masası ve Süreç Takip Sistemi |
| **Ders** | Software Development with Standards |
| **Dönem** | Sprint 1 · Hafta 1–2 · [20.10.2026 – 03.11.2026] |
| **Grup** | [Ad Soyad – öğrenci no – rol] |

## 1. Dönem hedefleri

1. Proje kapsamının ve fonksiyonel / fonksiyonel olmayan gereksinimlerin belirlenmesi
2. ISO 9001:2015 maddelerinin yazılım özelliklerine eşlenmesi
3. Incident ve Change süreçlerinin modellenmesi, SLA ve eskalasyon kurallarının tanımlanması
4. Mimari, teknoloji ve veri modeli kararları
5. Geliştirme ortamı, depo ve çalışma kurallarının oluşturulması

## 2. Yapılan çalışmalar

**Gereksinimler.** Üç ana çıktı fonksiyonel gereksinimlere ayrıldı:

| Kod | Gereksinim | Öncelik |
|---|---|---|
| FR-01 | Incident ve Change taleplerinin kaydı, atanması, durum takibi | Zorunlu |
| FR-02 | Etki × aciliyet matrisiyle otomatik önceliklendirme | Zorunlu |
| FR-03 | Önceliğe göre ilk yanıt ve çözüm SLA hedefleri | Zorunlu |
| FR-04 | %75'te uyarı, ihlalde 3 kademeli hiyerarşik eskalasyon | Zorunlu |
| FR-05 | Kapanışta memnuniyet anketi, düşük puanda düzeltici faaliyet | Zorunlu |
| FR-06 | 10 KPI'lık performans paneli, hedef karşılaştırması ve aylık trend | Zorunlu |
| FR-07 | Tüm işlemler için denetim izi | Zorunlu |
| FR-08 | Change için CAB onayı ve geri dönüş planı | Zorunlu |
| FR-09 | Düzeltici faaliyet (DÖF) kayıtlarının PDCA ile takibi | İsteğe bağlı → kapsama alındı |

Fonksiyonel olmayan: Türkçe arayüz, REST API + OpenAPI dokümantasyonu, %80+ test kapsamı, kurulum
gerektirmeyen veritabanı, Docker ile tek komutla çalıştırma.

**ISO 9001 eşleme.** 19 madde (4.4'ten 10.3'e) yazılım özelliklerine eşlendi
([iso9001-eslestirme.md](../iso9001-eslestirme.md)). En kritik bağlantılar: 9.1.2 → anket modülü,
9.1.1 → KPI paneli, 10.2 → DÖF modülü, 8.5.6 → Change akışı, 7.5.3 → denetim izi.

**Süreç tasarımı.** Incident ve Change akışları durum diyagramı olarak modellendi; 5 prosedür
(PRO-01…PRO-05) yazıldı ([prosedurler.md](../prosedurler.md)). SLA hedefleri ITIL pratiklerine göre
belirlendi (P1: 15 dk / 4 saat … P4: 8 saat / 72 saat).

**Mimari kararlar.**

| Karar | Gerekçe |
|---|---|
| Python + FastAPI | Otomatik OpenAPI dokümantasyonu, Pydantic ile doğrulama, kolay test |
| SQLite | Kurulum gerektirmez; standart SQL olduğundan PostgreSQL'e taşınabilir |
| Katmanlı mimari (sunum / servis / alan) | İş kuralları web çatısından bağımsız test edilebilir |
| Zaman enjeksiyonu (`now` parametresi) | SLA senaryolarının deterministik testi |
| SLA hedefinin talebe kopyalanması | Politika değişse de müşteriye verilen taahhüt korunur |

**Ortam.** GitHub deposu açıldı, `main` / `develop` dal stratejisi ve PR ile birleştirme kuralı belirlendi,
kod standardı olarak PEP 8 + ruff seçildi.

## 3. Çıktılar

- Gereksinim listesi (bu rapor §2)
- ISO 9001 eşleme tablosu, süreç prosedürleri, teknik dokümantasyonun mimari / veri modeli bölümleri
- Proje iskeleti: `app/`, `tests/`, `docs/` klasörleri, `requirements.txt`, `pyproject.toml`
- [Commit sayısı / PR bağlantıları]

## 4. Karşılaşılan sorunlar ve çözümler

| Sorun | Çözüm |
|---|---|
| "Beklemede" durumunda SLA'nın nasıl ölçüleceği belirsizdi | SLA saatinin durması, bekleme süresinin hedef tarihe eklenmesi kararlaştırıldı |
| Standart değişikliklerin CAB onayına takılması süreci yavaşlatıyordu | ITIL'deki gibi standart değişiklikler önceden onaylı kabul edildi |

## 5. Sonraki dönem planı (Sprint 2)

- Veritabanı şeması ve talep yaşam döngüsü servisleri
- Incident / Change durum makineleri ve kural doğrulamaları
- SLA hesaplama motoru ve birim testleri
- Talep oluşturma / listeleme / detay ekranları

## 6. Riskler

| Risk | Olasılık | Önlem |
|---|---|---|
| SLA zaman hesaplarında hata | Orta | Zaman enjeksiyonu ile sınır değer testleri |
| Kapsamın büyümesi (yetkilendirme, e-posta) | Orta | Kapsam dışı listesi teknik dokümanda sabitlendi |
