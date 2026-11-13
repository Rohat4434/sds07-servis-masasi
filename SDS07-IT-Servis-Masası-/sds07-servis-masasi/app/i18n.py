"""Arayüz dil desteği (Türkçe / İngilizce).

Kaynak metinler Türkçedir; İngilizce çeviriler aşağıdaki sözlükte tutulur.
Etkin dil istek başına ``lang`` çerezinden okunur ve bir ContextVar'da saklanır,
böylece şablonlar, makrolar ve filtreler istek nesnesine erişmeden çeviri yapabilir.
"""

import re
from contextvars import ContextVar

LANGUAGES = ("tr", "en")
DEFAULT_LANG = "tr"
COOKIE = "lang"

current_lang: ContextVar[str] = ContextVar("lang", default=DEFAULT_LANG)


def normalize(lang: str | None) -> str:
    return lang if lang in LANGUAGES else DEFAULT_LANG


def set_lang(lang: str | None) -> str:
    lang = normalize(lang)
    current_lang.set(lang)
    return lang


EN = {
    # Genel / gezinme
    "Servis Masası": "Service Desk",
    "IT Servis Masası": "IT Service Desk",
    "KPI Paneli": "KPI Dashboard",
    "Talepler": "Tickets",
    "Yeni Talep": "New Ticket",
    "Geri Bildirimler": "Feedback",
    "İyileştirme (DÖF)": "Improvement (CAPA)",
    "SLA & Hedefler": "SLA & Targets",
    "Dil": "Language",
    "İşlem kaydedildi.": "Saved.",
    "Talep oluşturuldu.": "Ticket created.",
    "Kaydet": "Save",
    "Kayıt yok": "No records",
    "Kayıt yok.": "No records.",
    "Evet": "Yes",
    "Hayır": "No",
    "Başlık": "Title",
    "Açıklama": "Description",
    "Öncelik": "Priority",
    "Durum": "Status",
    "Kategori": "Category",
    "Yorum": "Comment",
    "Tarih": "Date",
    "Talep": "Ticket",
    "Yeni durum": "New status",
    "Seçiniz": "Select",
    "Düşük": "Low",
    "Orta": "Medium",
    "Yüksek": "High",
    # Durumlar ve etiketler
    "Yeni": "New",
    "Atandı": "Assigned",
    "Onay Bekliyor": "Pending Approval",
    "Onaylandı": "Approved",
    "Reddedildi": "Rejected",
    "Çalışılıyor": "In Progress",
    "Beklemede": "On Hold",
    "Çözüldü": "Resolved",
    "Kapandı": "Closed",
    "İptal": "Cancelled",
    "Olay (Incident)": "Incident",
    "Değişiklik (Change)": "Change",
    "Standart": "Standard",
    "Normal": "Normal",
    "Acil": "Emergency",
    "Başarılı": "Successful",
    "Başarısız": "Failed",
    "Geri alındı": "Rolled back",
    "Açık": "Open",
    "Uygulanıyor": "In progress",
    "Uygulandı": "Implemented",
    "Etkinliği doğrulandı": "Effectiveness verified",
    "Müşteri anketi": "Customer survey",
    "SLA ihlali": "SLA breach",
    "Başarısız değişiklik": "Failed change",
    "Manuel / iç denetim": "Manual / internal audit",
    "Donanım": "Hardware",
    "Yazılım": "Software",
    "Ağ": "Network",
    "E-posta": "Email",
    "Erişim / Yetki": "Access / Permissions",
    "Sunucu": "Server",
    "Güvenlik": "Security",
    "Genel": "General",
    "L1 Servis Masası": "L1 Service Desk",
    "L2 Takım Lideri": "L2 Team Lead",
    "Servis Masası Müdürü": "Service Desk Manager",
    "BT Direktörü": "IT Director",
    # SLA politikaları ve KPI adları (veritabanındaki varsayılanlar)
    "Kritik: iş tamamen durmuş, çok sayıda kullanıcı etkileniyor":
        "Critical: business fully stopped, many users affected",
    "Yüksek: önemli bir hizmet ciddi şekilde etkilenmiş": "High: an important service is seriously affected",
    "Orta: tek kullanıcı veya geçici çözümü olan sorun": "Medium: single user or issue with a workaround",
    "Düşük: bilgi talebi, küçük aksaklık": "Low: information request, minor glitch",
    "SLA ilk yanıt uyumu": "SLA first response compliance",
    "SLA çözüm uyumu": "SLA resolution compliance",
    "Ortalama çözüm süresi (MTTR)": "Mean time to resolve (MTTR)",
    "Ortalama ilk yanıt süresi": "Average first response time",
    "İlk seviyede çözüm oranı (FCR)": "First contact resolution (FCR)",
    "Yeniden açılma oranı": "Reopen rate",
    "Müşteri memnuniyeti (CSAT)": "Customer satisfaction (CSAT)",
    "Ortalama memnuniyet puanı": "Average satisfaction score",
    "Anket yanıt oranı": "Survey response rate",
    "Başarılı değişiklik oranı": "Change success rate",
    "saat": "hours",
    "dk": "min",
    # SLA rozetleri
    "Zamanında": "On time",
    "Risk": "At risk",
    "İhlal": "Breached",
    "aşıldı": "over",
    "Durduruldu": "Paused",
    "SLA karşılandı": "SLA met",
    # Panel
    "Süreç Performans Paneli": "Process Performance Dashboard",
    "ISO 9001 madde 9.1 · Son {days} gün · {created} yeni talep, {resolved} çözülen talep ·":
        "ISO 9001 clause 9.1 · Last {days} days · {created} new tickets, {resolved} resolved ·",
    "hedeflerin <b>{met}/{measured}</b>'ı karşılandı": "<b>{met}/{measured}</b> targets met",
    "Son {n} gün": "Last {n} days",
    "SLA kontrolünü çalıştır": "Run SLA check",
    "Hedef tuttu": "Target met",
    "Hedef altı": "Below target",
    "Veri yok": "No data",
    "hedef": "target",
    "Aylık trend · SLA uyumu ve memnuniyet": "Monthly trend · SLA compliance and satisfaction",
    "Aylık talep hacmi": "Monthly ticket volume",
    "Önceliğe göre SLA çözüm uyumu": "SLA resolution compliance by priority",
    "Çözülen": "Resolved",
    "Uyum": "Compliance",
    "Kategoriye göre talepler": "Tickets by category",
    "Anlık iş yükü": "Current workload",
    "Açık talep": "Open tickets",
    "Açık DÖF": "Open CAPAs",
    "SLA riski taşıyan açık talepler": "Open tickets at SLA risk",
    "Eskalasyon": "Escalation",
    "Risk altında talep yok.": "No tickets at risk.",
    "Son SLA uyarıları ve eskalasyonlar": "Recent SLA warnings and escalations",
    "Uyarı": "Warning",
    "Bildirim yok.": "No notifications.",
    "SLA çözüm uyumu %": "SLA resolution compliance %",
    "Açılan": "Opened",
    "SLA kontrolü: {checked} talep tarandı, {warning} uyarı, {breach} ihlal, {escalation} eskalasyon.":
        "SLA check: {checked} tickets scanned, {warning} warnings, {breach} breaches, {escalation} escalations.",
    # Talep listesi
    "Incident ve Change kayıtları, SLA durumlarıyla birlikte.": "Incident and Change records with their SLA status.",
    "Ara": "Search",
    "Başlık, açıklama, kişi": "Title, description, person",
    "Tür": "Type",
    "Tümü": "All",
    "Sadece açık": "Open only",
    "Filtrele": "Filter",
    "Atanan": "Assignee",
    "Oluşturma": "Created",
    "Esk.": "Esc.",
    "Kayıt bulunamadı.": "No records found.",
    # Talep detayı
    "← Talepler": "← Tickets",
    "Çözüm notu": "Resolution note",
    "Değişiklik bilgileri": "Change details",
    "Tip": "Type",
    "Planlanan pencere": "Planned window",
    "Uygulama planı": "Implementation plan",
    "Geri dönüş planı": "Rollback plan",
    "Onaylayan (CAB)": "Approver (CAB)",
    "Sonuç": "Outcome",
    "Yorumlar": "Comments",
    "müşteriye açık": "public",
    "iç not": "internal note",
    "Henüz yorum yok.": "No comments yet.",
    "Yazan": "Author",
    "Müşteriye açık": "Visible to customer",
    "Yorum ekle": "Add comment",
    "Denetim izi (ISO 9001 · 7.5)": "Audit trail (ISO 9001 · 7.5)",
    "Zaman": "Time",
    "Kim": "Who",
    "İşlem": "Action",
    "Ayrıntı": "Details",
    "İlk yanıt hedefi": "Response target",
    "İlk yanıt": "First response",
    "Uygun": "Met",
    "Çözüm hedefi": "Resolution target",
    "Bekleme": "On hold",
    "Seviye": "Level",
    "Destek seviyesi": "Support level",
    "Yeniden açılma": "Reopened",
    "Çözüm süresinin %{pct}'i kullanıldı": "{pct}% of resolution time used",
    "Durum değiştir": "Change status",
    "Not / gerekçe / çözüm notu": "Note / reason / resolution note",
    "Değişiklik sonucu": "Change outcome",
    "İşlemi yapan": "Performed by",
    "Atama": "Assignment",
    "Ata": "Assign",
    "Öncelik değiştir": "Change priority",
    "Gerekçe": "Reason",
    "Güncelle": "Update",
    "Memnuniyet anketi": "Satisfaction survey",
    "Hız": "Speed",
    "İletişim": "Communication",
    "Çözüldü mü": "Resolved?",
    "Gönderildi, yanıt bekleniyor.": "Sent, awaiting response.",
    "Anket bağlantısı": "Survey link",
    # Yeni talep
    "Öncelik, etki ve aciliyet seçimine göre ITIL önceliklendirme matrisiyle otomatik hesaplanır.":
        "Priority is calculated automatically from impact and urgency using the ITIL priority matrix.",
    "Talep türü": "Ticket type",
    "Etki": "Impact",
    "1 · Yüksek (birim / kurum)": "1 · High (department / organization)",
    "2 · Orta (birkaç kullanıcı)": "2 · Medium (several users)",
    "3 · Düşük (tek kullanıcı)": "3 · Low (single user)",
    "Aciliyet": "Urgency",
    "1 · Yüksek (iş durdu)": "1 · High (work stopped)",
    "2 · Orta": "2 · Medium",
    "3 · Düşük": "3 · Low",
    "Öncelik (opsiyonel, elle)": "Priority (optional, manual)",
    "Matristen hesapla": "Calculate from matrix",
    "Talep eden": "Requester",
    "Değişiklik tipi": "Change type",
    "Planlanan başlangıç": "Planned start",
    "Planlanan bitiş": "Planned end",
    "Geri dönüş (rollback) planı": "Rollback plan",
    "Talebi oluştur": "Create ticket",
    # İyileştirme
    "Düzeltici faaliyetler ve sürekli iyileştirme": "Corrective actions and continual improvement",
    "ISO 9001 madde 10.2 / 10.3 · Planla → Uygula → Kontrol et → Önlem al. Kayıtlar SLA ihlali, "
    "düşük memnuniyet ve başarısız değişikliklerden otomatik açılır.":
        "ISO 9001 clause 10.2 / 10.3 · Plan → Do → Check → Act. Records are opened automatically from "
        "SLA breaches, low satisfaction and failed changes.",
    "talep": "ticket",
    "sorumlu": "owner",
    "termin": "due",
    "Kök neden": "Root cause",
    "Aksiyon": "Action",
    "Etkinlik": "Effectiveness",
    "Aksiyon planı": "Action plan",
    "Etkinlik doğrulama notu": "Effectiveness verification note",
    "Yeni iyileştirme kaydı": "New improvement record",
    "Sorumlu": "Owner",
    "Termin": "Due date",
    "Oluştur": "Create",
    # Geri bildirimler
    "Müşteri geri bildirimleri": "Customer feedback",
    "ISO 9001 madde 9.1.2 · 2 ve altı puanlar ile \"çözülmedi\" yanıtları otomatik olarak "
    "düzeltici faaliyet (DÖF) açar.":
        "ISO 9001 clause 9.1.2 · Scores of 2 or lower and \"not resolved\" answers automatically open a "
        "corrective action (CAPA).",
    "Henüz yanıtlanmış anket yok.": "No survey responses yet.",
    # Anket
    "Memnuniyet Anketi": "Satisfaction Survey",
    "Hizmetimizi değerlendirin": "Rate our service",
    "Teşekkür ederiz, {name}. Geri bildiriminiz kaydedildi.": "Thank you, {name}. Your feedback has been recorded.",
    "Genel memnuniyetiniz": "Overall satisfaction",
    "Çözüm hızı": "Resolution speed",
    "Bilgilendirme ve iletişim": "Updates and communication",
    "1 = Hiç memnun değilim · 5 = Çok memnunum": "1 = Very dissatisfied · 5 = Very satisfied",
    "Sorununuz çözüldü mü?": "Was your issue resolved?",
    "Yorumunuz (opsiyonel)": "Your comment (optional)",
    "Gönder": "Submit",
    # Ayarlar
    "SLA politikaları ve kalite hedefleri": "SLA policies and quality objectives",
    "ISO 9001 madde 6.2 (kalite hedefleri) ve 8.2 (müşteriyle mutabık kalınan hizmet şartları). "
    "Her değişiklik denetim izine yazılır.":
        "ISO 9001 clause 6.2 (quality objectives) and 8.2 (service requirements agreed with the customer). "
        "Every change is written to the audit trail.",
    "SLA hedefleri": "SLA targets",
    "İlk yanıt (dk)": "First response (min)",
    "Çözüm (dk)": "Resolution (min)",
    "Değişiklik yeni taleplere uygulanır; açık taleplerin hedefleri oluşturuldukları andaki politikayla korunur.":
        "Changes apply to new tickets; open tickets keep the targets of the policy in force when they were created.",
    "KPI hedefleri": "KPI targets",
    "Gösterge": "Indicator",
    "Yön": "Direction",
    "Hedef": "Target",
    "en az": "at least",
    "en fazla": "at most",
    # Servis hata mesajları
    "Değişiklik talebinde değişiklik tipi zorunludur.": "A change request requires a change type.",
    "Değişiklik talebinde geri dönüş (rollback) planı zorunludur.": "A change request requires a rollback plan.",
    "Çözüm süresi ilk yanıt süresinden kısa olamaz.": "Resolution time cannot be shorter than first response time.",
    "Talep çözüldü olarak işaretlenmeden önce çözüm notu girilmelidir.":
        "A resolution note is required before marking the ticket resolved.",
    "İptal için gerekçe yazılmalıdır.": "A reason is required to cancel.",
    "Beklemeye alma gerekçesi yazılmalıdır (SLA saati durur).":
        "A reason is required to put on hold (SLA clock stops).",
    "Onay veya ret kararı için onaylayan kişi (CAB) belirtilmelidir.":
        "An approver (CAB) is required to approve or reject.",
    "Ret gerekçesi yazılmalıdır.": "A rejection reason is required.",
    "Değişiklik tamamlanırken sonucu (başarılı / başarısız / geri alındı) seçilmelidir.":
        "Select the outcome (successful / failed / rolled back) when completing a change.",
    "Uygulamaya geçmeden önce kök neden ve aksiyon planı girilmelidir.":
        "Root cause and action plan are required before implementation.",
    "Kapatmadan önce etkinlik doğrulama notu yazılmalıdır (ISO 9001 10.2.1).":
        "An effectiveness verification note is required before closing (ISO 9001 10.2.1).",
    "Anket bulunamadı.": "Survey not found.",
    "Bu anket daha önce yanıtlanmış.": "This survey has already been answered.",
    "Kapanmış veya çözülmüş talep yeniden atanamaz.": "A closed or resolved ticket cannot be reassigned.",
    "Kapanmış talebin önceliği değiştirilemez.": "The priority of a closed ticket cannot be changed.",
}

# Değişken içeren sunucu mesajları (bildirimler, hata mesajları) için kalıplar
PATTERNS = [
    (re.compile(r"^#(\d+) ilk yanıt SLA'sı İHLAL edildi \((\w+)\)\.$"), "#{0} first response SLA BREACHED ({1})."),
    (re.compile(r"^#(\d+) ilk yanıt süresinin %(\d+)'i doldu\.$"), "#{0}: {1}% of first response time elapsed."),
    (re.compile(r"^#(\d+) çözüm SLA'sı İHLAL edildi \((\w+)\)\.$"), "#{0} resolution SLA BREACHED ({1})."),
    (re.compile(r"^#(\d+) çözüm süresinin %(\d+)'i doldu\.$"), "#{0}: {1}% of resolution time elapsed."),
    (re.compile(r"^#(\d+) seviye (\d+)'e eskale edildi: (.+)\.$"), "#{0} escalated to level {1}: {2}."),
    (re.compile(r"^'(.+)' durumundan '(.+)' durumuna geçiş yapılamaz\.$"), "Cannot move from '{0}' to '{1}'."),
    (re.compile(r"^İyileştirme kaydı '(.+)' durumundan '(.+)' durumuna geçemez\.$"),
     "Improvement record cannot move from '{0}' to '{1}'."),
    (re.compile(r"^#(\d+) numaralı talep bulunamadı\.$"), "Ticket #{0} not found."),
    (re.compile(r"^#(\d+) numaralı iyileştirme kaydı bulunamadı\.$"), "Improvement record #{0} not found."),
]


def translate(text, lang: str | None = None, **kwargs) -> str:
    """Türkçe kaynak metni etkin dile çevirir; ``{ad}`` yer tutucularını doldurur."""
    if text is None:
        return ""
    text = str(text)
    lang = lang or current_lang.get()
    out = text
    if lang == "en":
        if text in EN:
            out = EN[text]
        else:
            for rx, tpl in PATTERNS:
                m = rx.match(text)
                if m:
                    out = tpl.format(*(translate(g, lang) for g in m.groups()))
                    break
    return out.format(**kwargs) if kwargs else out
