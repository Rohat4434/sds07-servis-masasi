# İlerleme Raporları · Proje Planı

Proje 8 haftalık, 2 haftalık 4 iterasyona (sprint) bölünmüştür. Her sprint sonunda bir ilerleme raporu
teslim edilir. Tarihler 20.10.2026 başlangıcına göre önerilmiştir; dersin takvimine göre güncelleyin.

| Sprint | Hafta | Önerilen teslim | Odak | Rapor |
|---|---|---|---|---|
| 1 | 1–2 | 03.11.2026 | Gereksinim analizi, ISO 9001 eşleme, mimari ve süreç tasarımı | [rapor-1.md](rapor-1.md) |
| 2 | 3–4 | 17.11.2026 | Talep yönetimi (Incident/Change) ve SLA motoru | [rapor-2.md](rapor-2.md) |
| 3 | 5–6 | 01.12.2026 | Eskalasyon, memnuniyet anketi, KPI paneli, CI/CD | [rapor-3.md](rapor-3.md) |
| 4 | 7–8 | 15.12.2026 | Test, DÖF modülü, dokümantasyon, final sunum | [rapor-4.md](rapor-4.md) |

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d.%m
  section Sprint 1
  Gereksinim ve ISO eşleme      :s1a, 2026-10-20, 7d
  Mimari ve süreç tasarımı      :s1b, after s1a, 7d
  section Sprint 2
  Talep yaşam döngüsü           :s2a, 2026-11-03, 7d
  SLA motoru                    :s2b, after s2a, 7d
  section Sprint 3
  Eskalasyon ve anket           :s3a, 2026-11-17, 7d
  KPI paneli ve CI/CD           :s3b, after s3a, 7d
  section Sprint 4
  DÖF modülü ve testler         :s4a, 2026-12-01, 7d
  Dokümantasyon ve sunum        :s4b, after s4a, 7d
```

Her raporda `[ ]` ile işaretli yerleri (grup üyeleri, gerçek tarihler, commit sayıları, ekran görüntüleri)
kendi çalışmanıza göre doldurun.
