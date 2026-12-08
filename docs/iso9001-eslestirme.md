# ISO 9001:2015 Eşleme Tablosu

Bu tablo, standardın ilgili maddelerinin yazılımda **nasıl karşılandığını** ve bunun **hangi kod ve testle
kanıtlandığını** gösterir. Denetimde "bu şartı nasıl sağlıyorsunuz?" sorusunun yanıtıdır.

| Madde | Şart (özet) | Yazılımdaki karşılığı | Kanıt (kod / test) |
|---|---|---|---|
| 4.4 | Süreçlerin girdileri, çıktıları, sırası ve performans göstergeleri belirlenmeli | Incident ve Change süreçleri durum makinesi olarak tanımlı; her sürecin KPI'ı var | `app/workflow.py`, `teknik-dokumantasyon.md §4`, `tests/test_workflow.py` |
| 5.1.2 | Müşteri odağı; müşteri şartları belirlenip karşılanmalı | Önceliğe göre taahhüt edilen SLA hedefleri, talep açılışında müşteriye bildirilir | `services/tickets.py::create_ticket` |
| 5.3 | Roller, sorumluluklar ve yetkiler atanmalı | Destek seviyeleri (L1–L3), eskalasyon sorumluları, CAB onaylayıcısı, DÖF sorumlusu; SLA ve KPI hedeflerini yalnızca yetkili yönetici değiştirebilir | `config.ESCALATION_CONTACTS`, `sla.ESCALATION_LEVELS`, `main.require_admin`, `tests/test_api.py::test_settings_require_admin` |
| 6.1 | Riskler ve fırsatlar ele alınmalı | SLA'nın %75'inde proaktif uyarı; değişikliklerde risk seviyesi ve geri dönüş planı zorunlu | `sla.WARNING_RATIO`, `models.TicketCreate._change_rules` |
| 6.2 | Ölçülebilir kalite hedefleri belirlenmeli ve izlenmeli | 10 KPI için yapılandırılabilir hedef; panelde hedef/gerçekleşen karşılaştırması | `kpi_targets` tablosu, `/settings`, `tests/test_kpi.py::test_target_evaluation` |
| 7.4 | İç ve dış iletişim | Talep alındı / çözüldü / anket bildirimleri; SLA uyarı ve eskalasyon bildirimleri | `services/notify.py` |
| 7.5.3 | Dokümante bilginin kontrolü ve kayıtların muhafazası | Her işlem değiştirilemez denetim izine (kim, ne zaman, ne) yazılır; SLA politikası ve KPI hedefi değişiklikleri de yapan kişiyle kayıt altında | `audit_log` tablosu, `tests/test_tickets.py::test_policy_update_is_audited`, `tests/test_api.py::test_settings_changes_are_audited_with_admin_name` |
| 8.1 | Operasyonun planlanması ve kontrolü | Önceliklendirme matrisi ve SLA politikaları | `models.priority_from`, `sla_policies` |
| 8.2.1 | Müşteriyle iletişim, geri bildirim ve şikâyetler | Müşteriye açık yorumlar, memnuniyet anketi, yeniden açma hakkı | `services/surveys.py`, `tickets.add_comment` |
| 8.5.1 | Hizmet sunumunun kontrollü koşullarda yapılması | Geçersiz durum geçişleri engellenir; çözüm notu, iptal/bekletme gerekçesi zorunlu | `workflow.validate_transition`, `tests/test_workflow.py` |
| 8.5.2 | Tanımlama ve izlenebilirlik | Her talep benzersiz numara ile takip edilir; tüm yaşam döngüsü izlenebilir | `tickets.id`, `/api/tickets/{id}/audit` |
| 8.5.6 | Değişikliklerin kontrolü | Change akışı: CAB onayı, risk, uygulama ve geri dönüş planı, sonuç kaydı | `CHANGE_FLOW`, `tests/test_workflow.py::ChangeFlowTests` |
| 8.7 | Uygun olmayan çıktıların kontrolü | SLA ihlali, yeniden açılma ve başarısız değişiklik işaretlenir ve DÖF'e bağlanır | `resolution_breached`, `reopen_count`, `change_outcome` |
| 9.1.1 | İzleme, ölçme, analiz ve değerlendirme | KPI paneli, aylık trend, önceliğe/kategoriye göre kırılım | `services/kpi.py`, `/dashboard`, `tests/test_kpi.py` |
| 9.1.2 | Müşteri memnuniyeti | Kapanışta otomatik anket (genel, hız, iletişim, çözüldü mü); CSAT ve yanıt oranı | `services/surveys.py`, `tests/test_surveys_improvements.py` |
| 9.1.3 | Analiz ve değerlendirme | Hedef altı göstergeler panelde vurgulanır; risk altındaki talepler listelenir | `dashboard.html`, `sla_monitor.at_risk` |
| 9.3 | Yönetimin gözden geçirmesi | KPI ve trend verisi YGG toplantısı girdisi olarak dışa aktarılabilir (`/api/kpi`) | `/api/kpi`, `/api/kpi/trend` |
| 10.2 | Uygunsuzluk ve düzeltici faaliyet: kök neden, aksiyon, etkinlik doğrulama | Otomatik/manuel DÖF; kök neden ve plan girilmeden uygulamaya, etkinlik notu girilmeden kapatmaya izin verilmez | `services/improvements.py`, `tests/test_surveys_improvements.py::ImprovementTests` |
| 10.3 | Sürekli iyileştirme | PDCA: ölç (KPI) → analiz (DÖF) → aksiyon → etkinlik doğrulama; trend grafiğinde iyileşme izlenir | `/improvements`, aylık trend |

## PDCA döngüsünün sistemdeki karşılığı

```mermaid
flowchart LR
  P["PLANLA<br/>SLA politikaları<br/>KPI hedefleri (6.2)"] --> D["UYGULA<br/>Incident / Change<br/>süreçleri (8.5)"]
  D --> C["KONTROL ET<br/>SLA izleme, anket,<br/>KPI paneli (9.1)"]
  C --> A["ÖNLEM AL<br/>DÖF: kök neden,<br/>aksiyon, etkinlik (10.2)"]
  A --> P
```
