# İlerleme Raporu 2 · Talep Yönetimi ve SLA Motoru

| | |
|---|---|
| **Proje** | SDS-07 · ISO 9001'e Uygun IT Servis Masası ve Süreç Takip Sistemi |
| **Dönem** | Sprint 2 · Hafta 3–4 · [03.11.2026 – 17.11.2026] |
| **Grup** | [Ad Soyad – öğrenci no – rol] |

## 1. Dönem hedefleri ve gerçekleşme

| Hedef | Durum |
|---|---|
| Veritabanı şeması (7 tablo) | Tamamlandı |
| Incident / Change durum makineleri | Tamamlandı |
| Talep yaşam döngüsü servisleri (oluşturma, atama, durum, öncelik, yorum) | Tamamlandı |
| SLA hesaplama motoru | Tamamlandı |
| Denetim izi | Tamamlandı (Sprint 1 planında yoktu, öne çekildi) |
| Web ekranları: yeni talep, liste, detay | Tamamlandı |

## 2. Yapılan çalışmalar

**Veri modeli.** `tickets`, `sla_policies`, `ticket_comments`, `audit_log`, `notifications`, `surveys`,
`improvement_actions`, `kpi_targets` tabloları oluşturuldu (`app/db.py`). SLA hedefleri talep açıldığında
talebe kopyalanır.

**İş akışı (`app/workflow.py`).** Her iki süreç için geçiş tablosu ve kurallar:
çözüm notu, iptal/bekletme/ret gerekçesi, CAB onaylayıcısı ve değişiklik sonucu zorunlu; standart
değişiklik önceden onaylı. Kural ihlali `WorkflowError` ile reddedilir (ISO 9001 8.5.1).

**SLA motoru (`app/sla.py`).** Saf fonksiyonlardan oluşur:
- `due_dates`: oluşturma + hedef + bekleme süresi
- `effective_elapsed`: bekleme süreleri düşülmüş geçen süre
- `evaluate_ticket`: uyarı / ihlal / eskalasyon olaylarını ve yapılacak güncellemeleri döndürür
- `sla_state`: arayüz için kalan süre ve renk durumu

İlk yanıt; atama, "Yeni"den çıkış veya müşteriye açık ilk yorum ile kaydedilir. Geç yanıt veya geç çözüm
anında ihlal bayrağı işaretlenir.

**Önceliklendirme.** Etki × aciliyet matrisi (`models.priority_from`); öncelik elle değiştirilirse gerekçe
zorunlu ve hedefler oluşturma anından yeniden hesaplanır.

## 3. Test durumu

| Test dosyası | Test sayısı | Sonuç |
|---|---|---|
| test_workflow.py | 12 | Geçti |
| test_sla.py | 14 | Geçti |
| test_tickets.py | 19 | Geçti |

Öne çıkan senaryolar: 2 saat bekletilen talebin hedef tarihinin 2 saat ötelenmesi; 45. dakikada atanan P2
talebin ilk yanıt ihlali olarak işaretlenmesi; geçersiz geçişlerin reddedilmesi.

## 4. Ekran görüntüleri

[Yeni talep formu, talep listesi (SLA rozetleriyle), talep detayı (SLA kartı ve denetim izi)]

## 5. Karşılaşılan sorunlar ve çözümler

| Sorun | Çözüm |
|---|---|
| SLA testleri gerçek saate bağlı olunca kararsızdı | Tüm servislere `now` parametresi eklendi |
| Öncelik değişince hedefin "şimdiden" mi "oluşturmadan" mı hesaplanacağı | Oluşturma anından; aksi hâlde öncelik düşürme ihlali gizleyebilirdi |
| Bekleme sonrası ilk yanıt hedefinin de ötelenmesi gerekiyordu | Yanıt verilmemişse her iki hedef birlikte ötelenir |

## 6. Sonraki dönem planı (Sprint 3)

- Arka planda periyodik SLA kontrolü, %75 uyarı ve 3 kademeli eskalasyon bildirimleri
- Memnuniyet anketi modülü (kapanışta otomatik, tek kullanımlık bağlantı)
- KPI hesaplama servisi ve panel
- GitHub Actions CI/CD hattı ve Docker imajı
