"""Demo verisi üretir: son ~5 aya yayılmış gerçekçi talep geçmişi.

Kullanım:  python -m scripts.seed  [--db servicedesk.db] [--days 150] [--reset]

Veri, gerçek servis fonksiyonları zaman simülasyonuyla çağrılarak üretilir;
yani SLA uyarıları, eskalasyonlar, anketler ve DÖF kayıtları uygulamanın
kendi kurallarıyla oluşur. İlk aylarda SLA performansı zayıf, son aylarda
(iyileştirme aksiyonlarından sonra) daha iyidir — PDCA döngüsünü göstermek için.
"""

import argparse
import os
import random
import sqlite3
from datetime import datetime, timedelta

from app import clock, db
from app.models import ImprovementCreate, Priority, SurveyResponse, TicketCreate
from app.services import improvements, sla_monitor, surveys, tickets

L1 = ["Ayşe Demir", "Mehmet Kaya", "Zeynep Arslan"]
L2 = ["Emre Çelik", "Selin Yıldız"]
CAB = "CAB - Burak Şahin"
REQUESTERS = ["Ali Vural", "Elif Koç", "Can Aydın", "Deniz Öztürk", "Gizem Polat", "Hakan Erdem", "İrem Tekin",
              "Kerem Aksoy", "Merve Güneş", "Onur Bulut", "Pınar Kurt", "Serkan Doğan", "Tuğba Ateş", "Umut Kılıç"]

TITLES = {
    "Donanım": ["Dizüstü bilgisayar açılmıyor", "Yazıcı kağıt sıkıştırıyor", "Monitör görüntü vermiyor",
                "Klavye tuşları çalışmıyor"],
    "Yazılım": ["ERP uygulaması donuyor", "Office lisans hatası", "Muhasebe programı rapor almıyor",
                "Tarayıcı eklentisi yüklenemiyor"],
    "Ağ": ["Kat 3'te Wi-Fi bağlantısı kopuyor", "VPN bağlantısı kurulamıyor", "İnternet çok yavaş",
           "Şube bağlantısı kesildi"],
    "E-posta": ["Outlook e-posta göndermiyor", "Posta kutusu dolu uyarısı", "Paylaşılan takvim görünmüyor"],
    "Erişim / Yetki": ["Ortak klasöre erişim talebi", "Şifre sıfırlama", "Yeni personel hesap açılışı",
                       "CRM yetki genişletme"],
    "Sunucu": ["Dosya sunucusu disk doluluk alarmı", "Yedekleme işi başarısız", "Uygulama sunucusu yanıt vermiyor"],
    "Güvenlik": ["Şüpheli oltalama e-postası", "Antivirüs tehdit uyarısı", "USB engelleme istisnası"],
}
CHANGE_TITLES = ["Güvenlik yamalarının uygulanması", "Firewall kural güncellemesi", "ERP sürüm yükseltmesi",
                 "Yeni yazıcı sürücüsü dağıtımı", "Veritabanı sunucusu RAM artırımı", "SSL sertifika yenileme",
                 "E-posta sunucusu yapılandırma değişikliği"]
ROOT_CAUSES = [
    ("L1 ekibinde ağ sorunları için bilgi bankası makalesi eksik.",
     "VPN ve Wi-Fi için 5 yeni bilgi bankası makalesi yazıldı, L1 ekibine eğitim verildi."),
    ("Gece vardiyasında P1 taleplerini karşılayacak nöbetçi tanımlı değildi.",
     "Nöbet çizelgesi oluşturuldu, P1 bildirimleri nöbetçinin telefonuna yönlendirildi."),
    ("Talep sahibine ara bilgilendirme yapılmıyor.",
     "Durum değişikliklerinde otomatik bilgilendirme şablonları devreye alındı."),
    ("Değişiklik öncesi test ortamında doğrulama yapılmadı.",
     "Normal değişikliklerde test ortamı onayı CAB kontrol listesine eklendi."),
]


def _weighted(rng: random.Random, options: dict):
    return rng.choices(list(options), weights=list(options.values()))[0]


def simulate_ticket(conn: sqlite3.Connection, rng: random.Random, created: datetime, now: datetime,
                    progress: float) -> None:
    is_change = rng.random() < 0.15
    requester = rng.choice(REQUESTERS)
    email = requester.lower().replace(" ", ".").translate(str.maketrans("çğıöşüİ", "cgiosui")) + "@kurum.local"
    impact = _weighted(rng, {1: 15, 2: 45, 3: 40})
    urgency = _weighted(rng, {1: 15, 2: 45, 3: 40})

    if is_change:
        change_type = _weighted(rng, {"standard": 50, "normal": 40, "emergency": 10})
        data = TicketCreate(ticket_type="change", title=rng.choice(CHANGE_TITLES), category="Sunucu",
                            impact=impact, urgency=1 if change_type == "emergency" else urgency,
                            requester_name=requester, requester_email=email, change_type=change_type,
                            risk_level=_weighted(rng, {"low": 50, "medium": 35, "high": 15}),
                            implementation_plan="Bakım penceresinde uygulanacak, adımlar runbook'ta.",
                            rollback_plan="Önceki yapılandırma yedeğinden geri dönülecek.")
    else:
        category = _weighted(rng, {"Donanım": 20, "Yazılım": 22, "Ağ": 16, "E-posta": 12, "Erişim / Yetki": 18,
                                   "Sunucu": 6, "Güvenlik": 6})
        data = TicketCreate(title=rng.choice(TITLES[category]), category=category, impact=impact,
                            urgency=urgency, requester_name=requester, requester_email=email,
                            description="Kullanıcı tarafından portal üzerinden bildirildi.")

    tid = tickets.create_ticket(conn, data, now=created)
    t = tickets.get_ticket(conn, tid)
    resp_target = t["response_target_min"] * 60
    res_target = t["resolution_target_min"] * 60

    def check(at: datetime, before: datetime):
        if at <= now and at < before:
            sla_monitor.check_ticket(conn, tickets.get_ticket(conn, tid), at)
            conn.commit()

    # İlk yanıt -------------------------------------------------------------
    resp_breach_p = 0.10 * (1 - progress) + 0.02
    f = rng.uniform(1.05, 1.8) if rng.random() < resp_breach_p else rng.uniform(0.1, 0.85)
    t_resp = created + timedelta(seconds=resp_target * f)
    check(created + timedelta(seconds=resp_target * 0.8), t_resp)
    check(t_resp - timedelta(seconds=1), t_resp)
    if t_resp > now:
        return
    if is_change:
        tickets.add_comment(conn, tid, rng.choice(L1), "Değişiklik talebi incelemeye alındı.", now=t_resp)
        tickets.assign(conn, tid, rng.choice(L2), 2, now=t_resp)
    else:
        tickets.assign(conn, tid, rng.choice(L1), 1, now=t_resp)

    # Çözüm süresi ---------------------------------------------------------
    res_breach_p = 0.24 * (1 - progress) + 0.05
    if t["priority"] == Priority.P1:
        res_breach_p += 0.05
    g = rng.uniform(1.05, 2.4) if rng.random() < res_breach_p else rng.uniform(0.12, 0.92)
    t_res = created + timedelta(seconds=res_target * g)
    t_work = t_resp + (t_res - t_resp) * 0.2

    if t_work > now:
        return
    if is_change:
        if t["change_type"] != "standard":
            tickets.change_status(conn, tid, "pending_approval", now=t_work)
            t_work += timedelta(minutes=20)
            if rng.random() < 0.06:
                tickets.change_status(conn, tid, "rejected", approver=CAB, note="Risk değerlendirmesi yetersiz.",
                                      now=t_work)
                tickets.change_status(conn, tid, "closed", now=t_work + timedelta(hours=1))
                return
            tickets.change_status(conn, tid, "approved", approver=CAB, note="Uygun bulundu.", now=t_work)
        else:
            tickets.change_status(conn, tid, "approved", now=t_work)
        t_work += timedelta(minutes=10)
    tickets.change_status(conn, tid, "in_progress", now=t_work)

    # Fonksiyonel eskalasyon (L2) ve bekleme --------------------------------
    hold = timedelta(0)
    if not is_change and rng.random() < 0.18:
        t_l2 = t_work + (t_res - t_work) * 0.3
        if t_l2 > now:
            return
        tickets.assign(conn, tid, rng.choice(L2), 2, now=t_l2)
    if not is_change and rng.random() < 0.08:
        t_hold = t_work + (t_res - t_work) * 0.5
        hold = timedelta(hours=rng.uniform(1, 6))
        if t_hold + hold > now:
            return
        tickets.change_status(conn, tid, "on_hold", note="Kullanıcıdan bilgi bekleniyor.", now=t_hold)
        tickets.change_status(conn, tid, "in_progress", now=t_hold + hold)
    t_res += hold

    check(created + hold + timedelta(seconds=res_target * 0.8), t_res)
    check(t_res - timedelta(seconds=1), t_res)
    if t_res > now:
        return
    outcome = None
    if is_change:
        outcome = _weighted(rng, {"successful": 92, "failed": 4, "rolled_back": 4})
    tickets.change_status(conn, tid, "resolved", note="Sorun giderildi, kullanıcı ile doğrulandı.",
                          change_outcome=outcome, now=t_res)

    # Yeniden açılma ---------------------------------------------------------
    if rng.random() < 0.05 * (1 - progress) + 0.02:
        t_re = t_res + timedelta(hours=rng.uniform(1, 12))
        if t_re > now:
            return
        tickets.change_status(conn, tid, "in_progress", note="Kullanıcı sorunun devam ettiğini bildirdi.",
                              now=t_re)
        t_res = t_re + timedelta(hours=rng.uniform(1, 4))
        if t_res > now:
            return
        tickets.change_status(conn, tid, "resolved", note="Kalıcı çözüm uygulandı.", change_outcome=outcome,
                              now=t_res)

    # Kapanış ve anket ---------------------------------------------------------
    t_close = t_res + timedelta(hours=rng.uniform(4, 48))
    if t_close > now:
        return
    tickets.change_status(conn, tid, "closed", now=t_close)
    if rng.random() > 0.45:
        return
    t_answer = t_close + timedelta(hours=rng.uniform(1, 30))
    if t_answer > now:
        return
    final = tickets.get_ticket(conn, tid)
    breached = final["resolution_breached"] or final["reopen_count"]
    if breached:
        overall = _weighted(rng, {1: 14, 2: 20, 3: 30, 4: 26, 5: 10})
    else:
        overall = _weighted(rng, {1: 1, 2: 3, 3: 10 - 6 * progress, 4: 36, 5: 50 + 10 * progress})
    token = conn.execute("SELECT token FROM surveys WHERE ticket_id = ?", (tid,)).fetchone()[0]
    surveys.submit(conn, token, SurveyResponse(
        overall=overall, speed=max(1, min(5, overall + rng.choice([-1, 0, 0, 1]))),
        communication=max(1, min(5, overall + rng.choice([-1, 0, 0, 1]))),
        resolved_ok=rng.random() > (0.35 if overall <= 2 else 0.03),
        comment=rng.choice([None, None, "Hızlı ve ilgili destek, teşekkürler.", "Bilgilendirme geç geldi.",
                            "Sorun tekrar etti.", "Çok memnun kaldım."])), now=t_answer)


def progress_improvements(conn: sqlite3.Connection, rng: random.Random, now: datetime) -> None:
    """Eski DÖF kayıtlarını PDCA adımlarında ilerletir."""
    for item in improvements.list_all(conn):
        age = (now - clock.parse(item["created_at"])).days
        if age < 7:
            continue
        cause, action = rng.choice(ROOT_CAUSES)
        start = clock.parse(item["created_at"])
        improvements.update_status(conn, item["id"], "in_progress", root_cause=cause, action_plan=action,
                                   now=start + timedelta(days=2))
        if age >= 20:
            improvements.update_status(conn, item["id"], "done", now=start + timedelta(days=10))
        if age >= 45:
            improvements.update_status(conn, item["id"], "verified", now=start + timedelta(days=40),
                                       effectiveness_note="Takip eden 30 günde aynı kategoride tekrar ihlal "
                                                          "görülmedi; aksiyon etkili.")


def seed(conn: sqlite3.Connection, now: datetime | None = None, days: int = 150, seed_value: int = 7) -> dict:
    now = now or clock.now()
    rng = random.Random(seed_value)
    db.init_db(conn)
    start = now - timedelta(days=days)
    for d in range(days + 1):
        day = start + timedelta(days=d)
        if day.weekday() >= 5 and rng.random() < 0.7:
            continue
        for _ in range(rng.randint(3, 6)):
            created = day.replace(hour=5, minute=0, second=0) + timedelta(minutes=rng.randint(0, 600))
            if created > now:
                continue
            # Son 4 günün taleplerinin bir kısmı hâlâ üzerinde çalışılıyor (açık iş yükü)
            cutoff = now
            if now - created < timedelta(days=4) and rng.random() < 0.75:
                cutoff = min(now, created + timedelta(hours=rng.uniform(0.2, 5)))
            simulate_ticket(conn, rng, created, cutoff, progress=d / days)
    improvements.create(conn, ImprovementCreate(
        title="Yönetimin gözden geçirmesi: SLA hedeflerinin yeniden değerlendirilmesi",
        description="Çeyrek dönem KPI sonuçlarına göre P3 hedeflerinin gözden geçirilmesi (ISO 9001 9.3).",
        owner="Servis Masası Müdürü", due_date=(now + timedelta(days=20)).date().isoformat()),
        now=now - timedelta(days=3))
    progress_improvements(conn, rng, now)
    sla_monitor.run_sla_check(conn, now)
    return {"tickets": conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo verisi üret")
    parser.add_argument("--db", default=None)
    parser.add_argument("--days", type=int, default=150)
    parser.add_argument("--reset", action="store_true", help="Var olan veritabanını sil")
    args = parser.parse_args()
    from app import config
    path = args.db or config.DB_PATH
    if args.reset and os.path.exists(path):
        os.remove(path)
    conn = db.connect(path)
    result = seed(conn, days=args.days)
    print(f"{path}: {result['tickets']} talep oluşturuldu.")


if __name__ == "__main__":
    main()
