# İlerleme Raporu 3 · Eskalasyon, Memnuniyet Anketi, KPI Paneli ve CI/CD

| | |
|---|---|
| **Proje** | SDS-07 · ISO 9001'e Uygun IT Servis Masası ve Süreç Takip Sistemi |
| **Dönem** | Sprint 3 · Hafta 5–6 · [17.11.2026 – 01.12.2026] |
| **Grup** | [Ad Soyad – öğrenci no – rol] |

## 1. Dönem hedefleri ve gerçekleşme

| Hedef | Durum |
|---|---|
| SLA ihlal uyarı ve eskalasyon mekanizması (Çıktı 1) | Tamamlandı |
| Müşteri geri bildirim ve memnuniyet anketi modülü (Çıktı 2) | Tamamlandı |
| ISO 9001 KPI raporlama paneli (Çıktı 3) | Tamamlandı |
| REST API ve OpenAPI dokümantasyonu | Tamamlandı |
| CI/CD hattı (lint → test → build → deploy) | Tamamlandı |
| Demo verisi üretici | Tamamlandı |

## 2. Yapılan çalışmalar

**SLA izleme ve eskalasyon (`services/sla_monitor.py`).** Uygulama açıldığında başlayan arka plan döngüsü
60 saniyede bir açık talepleri tarar:

| Eşik | Olay | Alıcı |
|---|---|---|
| %75 | Uyarı | Atanan ajan |
| %100 | İhlal + seviye 1 | L2 Takım Lideri |
| %150 | Seviye 2 | Servis Masası Müdürü |
| %200 | Seviye 3 | BT Direktörü |

Kontrol idempotenttir (aynı uyarı bir kez üretilir). P1/P2 çözüm ihlalleri otomatik DÖF açar. Panelde
"SLA riski taşıyan talepler" listesi ve son uyarılar akışı bulunur.

**Memnuniyet anketi (`services/surveys.py`).** Çözülmüş talep kapandığında tek kullanımlık bağlantı
oluşturulup talep sahibine gönderilir. Sorular: genel memnuniyet, hız, iletişim (1–5) ve "sorununuz
çözüldü mü?". Puan ≤ 2 veya "çözülmedi" yanıtı otomatik DÖF açar. Anket sayfası, ajan menüsünü göstermeyen
müşteri görünümündedir.

**KPI paneli (`services/kpi.py`, `/dashboard`).** 10 gösterge hedefleriyle karşılaştırılır (yeşil: hedef
tuttu, kırmızı: hedef altı), her birinin örnek sayısı gösterilir. Dönem seçimi (7/30/90/180 gün), 6 aylık
trend grafiği, önceliğe ve kategoriye göre kırılım, anlık iş yükü. Hedefler Ayarlar ekranından değiştirilebilir.

**CI/CD (`.github/workflows/ci.yml`).** 4 aşama: `ruff` ile lint → Python 3.11 ve 3.12'de pytest + kapsam
(eşik %80) → Docker imajı ve duman testi → `main` dalında GHCR'a yayın.

**Demo verisi (`scripts/seed.py`).** Gerçek servis fonksiyonları zaman simülasyonuyla çağrılarak 5 aylık
yaklaşık 550 talep üretilir; böylece uyarılar, eskalasyonlar ve DÖF'ler uygulamanın kendi kurallarıyla oluşur.

## 3. Demo verisi üzerinde ilk KPI sonuçları (son 30 gün)

| Gösterge | Değer | Hedef | Durum |
|---|---|---|---|
| SLA ilk yanıt uyumu | %96,8 | ≥ %95 | Tuttu |
| SLA çözüm uyumu | %95,6 | ≥ %90 | Tuttu |
| MTTR | 30 saat | ≤ 24 saat | Hedef altı |
| Ortalama ilk yanıt | 155 dk | ≤ 150 dk | Hedef altı |
| FCR | %64,6 | ≥ %70 | Hedef altı |
| Yeniden açılma | %0,9 | ≤ %5 | Tuttu |
| CSAT | %98,2 | ≥ %85 | Tuttu |
| Ortalama puan | 4,65 | ≥ 4,2 | Tuttu |
| Anket yanıt oranı | %49,1 | ≥ %30 | Tuttu |
| Başarılı değişiklik | %86,7 | ≥ %95 | Hedef altı |

Aylık trendde SLA çözüm uyumu Haziran'daki %75'ten Ekim'de %94,9'a çıkıyor; hedef altı kalan 4 gösterge
Sprint 4'te DÖF örnekleri olarak ele alınacak. (Değerler demo verisine aittir. `seed` geçmişi çalıştırıldığı
güne göre ürettiği için sayılar küçük farklılık gösterebilir; raporu kendi panelinizdeki değerlerle güncelleyin.)

## 4. Test durumu

| Test dosyası | Test | Sonuç |
|---|---|---|
| test_sla_monitor.py | 7 | Geçti |
| test_surveys_improvements.py (anket kısmı) | 7 | Geçti |
| test_kpi.py | 10 | Geçti |
| test_api.py | 11 | CI'da çalışıyor |

## 5. Ekran görüntüleri

[KPI paneli, anket sayfası, GitHub Actions çalıştırma ekranı]

## 6. Karşılaşılan sorunlar ve çözümler

| Sorun | Çözüm |
|---|---|
| Her dakika çalışan kontrol aynı uyarıyı tekrar gönderiyordu | `*_warned` / `*_breached` bayrakları eklendi |
| Az veriyle KPI yüzdeleri yanıltıcıydı | Her göstergenin yanına örnek sayısı (n) eklendi; veri yoksa "Veri yok" |
| KPI'ların doğruluğunun kanıtlanması | Elle hesaplanmış sabit veri setiyle birebir değer testleri yazıldı |

## 7. Sonraki dönem planı (Sprint 4)

- DÖF modülünün PDCA akışı (kök neden → aksiyon → etkinlik doğrulama)
- Test kapsamının tamamlanması, arayüz render testleri, test raporu
- Teknik dokümantasyonun tamamlanması, final sunum
