# Dokümante Süreç Prosedürleri

ISO 9001 madde 7.5 gereği servis masası süreçlerinin yazılı prosedürleri. Yazılım, bu prosedürlerdeki
zorunlu adımları kod düzeyinde uygular (bkz. `app/workflow.py`).

| Kod | Prosedür | Süreç sahibi | Revizyon |
|---|---|---|---|
| PRO-01 | Olay (Incident) Yönetimi | Servis Masası Müdürü | 1.0 |
| PRO-02 | Değişiklik (Change) Yönetimi | CAB Başkanı | 1.0 |
| PRO-03 | SLA İzleme ve Eskalasyon | Servis Masası Müdürü | 1.0 |
| PRO-04 | Müşteri Memnuniyeti Ölçümü | Kalite Yöneticisi | 1.0 |
| PRO-05 | Düzeltici Faaliyet ve Sürekli İyileştirme | Kalite Yöneticisi | 1.0 |

---

## PRO-01 Olay (Incident) Yönetimi

**Amaç:** Kesintiye uğrayan IT hizmetini en kısa sürede ve SLA hedefleri içinde normale döndürmek.
**Kapsam:** Kurum çalışanlarının bildirdiği tüm arıza ve hizmet aksaklıkları.

| Adım | Sorumlu | Faaliyet | Kayıt |
|---|---|---|---|
| 1 | Talep eden | Portal veya API üzerinden talep açar; etki ve aciliyeti seçer. | Talep kaydı |
| 2 | Sistem | Önceliği matristen hesaplar, SLA hedeflerini talebe yazar, alındı bildirimi gönderir. | `created` izi |
| 3 | L1 ajan | Talebi üstlenir (atama = ilk yanıt). Gerekirse önceliği gerekçe yazarak düzeltir. | `assigned`, `priority_changed` |
| 4 | L1 ajan | Teşhis ve çözüm. Çözemezse L2/L3'e atar (fonksiyonel eskalasyon). | `assigned` (L2) |
| 5 | Ajan | Kullanıcıdan bilgi bekleniyorsa gerekçe yazarak "Beklemede"ye alır (SLA durur). | `status_changed` |
| 6 | Ajan | Çözüm notu yazarak "Çözüldü"ye alır; kullanıcı bilgilendirilir. | Çözüm notu |
| 7 | Talep eden | Sorun sürüyorsa talebi yeniden açtırır. | `reopened` |
| 8 | Ajan | Kullanıcı onayı ile talebi kapatır; anket otomatik gönderilir. | Anket kaydı |

**Kurallar:** Çözüm notu olmadan çözme, gerekçesiz iptal / bekletme yapılamaz. Kapalı talep değiştirilemez.

## PRO-02 Değişiklik (Change) Yönetimi

**Amaç:** IT altyapısındaki değişiklikleri riskleri kontrol altında, onaylı ve geri alınabilir biçimde yapmak.

| Tip | Tanım | Onay |
|---|---|---|
| Standart | Düşük riskli, tekrar eden, önceden onaylı (ör. yazıcı sürücüsü dağıtımı) | Gerekmez |
| Normal | Planlı, risk değerlendirmesi gerektiren | CAB |
| Acil | Hizmeti geri getirmek için hemen yapılması gereken | Hızlandırılmış CAB |

| Adım | Sorumlu | Faaliyet |
|---|---|---|
| 1 | Talep eden | Değişiklik tipini, riskini, uygulama ve **geri dönüş planını** (zorunlu) girer. |
| 2 | Değişiklik yöneticisi | Normal/acil değişikliği "Onay Bekliyor"a alır. |
| 3 | CAB | Onaylar veya gerekçe yazarak reddeder; onaylayanın adı kaydedilir. |
| 4 | Uygulayıcı | Bakım penceresinde uygular. |
| 5 | Uygulayıcı | Sonucu girer: başarılı / başarısız / geri alındı. |
| 6 | Sistem | Başarısız veya geri alınan değişiklik için otomatik DÖF açar (PRO-05). |

## PRO-03 SLA İzleme ve Eskalasyon

**Amaç:** Hizmet seviyesi taahhütlerinin ihlal edilmeden önce fark edilmesi ve yönetimin zamanında devreye girmesi.

1. Sistem açık talepleri 60 saniyede bir tarar (beklemedeki talepler hariç).
2. İlk yanıt veya çözüm süresinin **%75**'i dolduğunda atanan ajana uyarı gönderilir.
3. Süre aşıldığında talep **ihlal** olarak işaretlenir.
4. Hiyerarşik eskalasyon: çözüm süresinin %100 → L2 Takım Lideri, %150 → Servis Masası Müdürü,
   %200 → BT Direktörü. İlk yanıt ihlali doğrudan seviye 1'dir.
5. P1/P2 çözüm ihlalleri için kök neden analizi amacıyla otomatik DÖF açılır.
6. Eskalasyonu alan yönetici kaynak ataması veya önceliklendirme kararını talep yorumuna yazar.
7. SLA hedeflerindeki değişiklikler yalnızca Servis Masası Müdürü tarafından yapılır ve denetim izine kaydedilir.

## PRO-04 Müşteri Memnuniyeti Ölçümü

1. Çözülmüş talep kapandığında talep sahibine tek kullanımlık anket bağlantısı gönderilir.
2. Anket soruları: genel memnuniyet, çözüm hızı, iletişim (1–5) ve "sorununuz çözüldü mü?".
3. Genel puan ≤ 2 veya "çözülmedi" yanıtı → otomatik DÖF; kalite ekibi 2 iş günü içinde talep sahibiyle görüşür.
4. CSAT (%4–5 puan oranı), ortalama puan ve anket yanıt oranı aylık olarak raporlanır.
5. Sonuçlar yönetimin gözden geçirmesi toplantısında (madde 9.3) değerlendirilir.

## PRO-05 Düzeltici Faaliyet ve Sürekli İyileştirme

**Tetikleyiciler:** düşük memnuniyet, P1/P2 SLA ihlali, başarısız değişiklik, iç denetim bulgusu (manuel).

| Durum | Giriş şartı |
|---|---|
| Açık | Kayıt otomatik veya manuel açılır; sorumlu ve termin (varsayılan 14 gün) atanır. |
| Uygulanıyor | **Kök neden** ve **aksiyon planı** girilmeden geçilemez. |
| Uygulandı | Aksiyon tamamlandı. |
| Etkinliği doğrulandı | **Etkinlik doğrulama notu** girilmeden kapatılamaz (ör. "30 gün içinde tekrar etmedi"). Etkisizse "Uygulanıyor"a döner. |
