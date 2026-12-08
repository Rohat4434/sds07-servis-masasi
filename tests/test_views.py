"""Tüm web sayfalarının demo verisiyle hatasız render edildiğini doğrular (FastAPI gerektirmez)."""

from types import SimpleNamespace

from app import clock, views
from scripts.seed import seed
from tests.helpers import DbTestCase


def fake_request(path="/", **query):
    return SimpleNamespace(url=SimpleNamespace(path=path), query_params=query)


class TemplateRenderTests(DbTestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = views.make_env()

    def setUp(self):
        super().setUp()
        self.now = clock.now()
        seed(self.conn, now=self.now, days=45, seed_value=3)

    def render(self, name, ctx, path="/"):
        return self.env.get_template(name).render(request=fake_request(path, msg="Kaydedildi"), **ctx)

    def test_dashboard(self):
        html = self.render("dashboard.html", views.dashboard_context(self.conn, 30, self.now), "/dashboard")
        self.assertIn("Süreç Performans Paneli", html)
        self.assertIn("SLA çözüm uyumu", html)
        self.assertIn("Kaydedildi", html)

    def test_ticket_list_and_details(self):
        ctx = views.ticket_list_context(self.conn, {"open_only": False}, self.now)
        self.assertGreater(len(ctx["tickets"]), 10)
        self.assertIn("Talepler", self.render("tickets.html", ctx, "/tickets"))
        for t in ctx["tickets"][:40]:  # farklı durumlardaki talepler
            html = self.render("ticket_detail.html", views.ticket_detail_context(self.conn, t["id"], self.now))
            self.assertIn(f"#{t['id']}", html)

    def test_change_detail_shows_change_section(self):
        row = self.conn.execute("SELECT id FROM tickets WHERE ticket_type = 'change' LIMIT 1").fetchone()
        html = self.render("ticket_detail.html", views.ticket_detail_context(self.conn, row[0], self.now))
        self.assertIn("Değişiklik bilgileri", html)

    def test_other_pages(self):
        self.assertIn("DÖF", self.render("improvements.html", views.improvements_context(self.conn)))
        self.assertIn("geri bildirimleri", self.render("surveys.html", views.surveys_context(self.conn)))
        self.assertIn("SLA hedefleri", self.render("settings.html", views.settings_context(self.conn)))
        self.assertIn("Yeni Talep", self.render("ticket_new.html", {}, "/tickets/new"))

    def test_public_survey_page_hides_navigation(self):
        token = self.conn.execute("SELECT token FROM surveys WHERE responded_at IS NULL LIMIT 1").fetchone()[0]
        from app.services import surveys
        html = self.render("survey.html", {"survey": surveys.get_by_token(self.conn, token), "public": True})
        self.assertIn("Hizmetimizi değerlendirin", html)
        self.assertNotIn("KPI Paneli", html)


    def test_english_rendering(self):
        from app import i18n
        token = i18n.current_lang.set("en")
        try:
            html = self.render("dashboard.html", views.dashboard_context(self.conn, 30, self.now), "/dashboard")
            self.assertIn("Process Performance Dashboard", html)
            self.assertIn('<html lang="en">', html)
            self.assertNotIn("Süreç Performans Paneli", html)
        finally:
            i18n.current_lang.reset(token)


class TranslateTests(DbTestCase):
    def test_translate(self):
        from app import i18n
        self.assertEqual(i18n.translate("Talepler", "en"), "Tickets")
        self.assertEqual(i18n.translate("Talepler", "tr"), "Talepler")
        self.assertEqual(i18n.translate("Son {n} gün", "en", n=7), "Last 7 days")
        self.assertEqual(i18n.translate("#5 çözüm SLA'sı İHLAL edildi (P1).", "en"),
                         "#5 resolution SLA BREACHED (P1).")
        self.assertEqual(i18n.translate("Bilinmeyen metin", "en"), "Bilinmeyen metin")


class FormatTests(DbTestCase):
    def test_duration(self):
        self.assertEqual(views.fmt_duration(90), "1dk")
        self.assertEqual(views.fmt_duration(3 * 3600 + 120), "3s 2dk")
        self.assertEqual(views.fmt_duration(2 * 86400 + 3600), "2g 1s")
        self.assertEqual(views.fmt_duration(-600), "-10dk")
        self.assertEqual(views.fmt_duration(None), "—")

    def test_value(self):
        self.assertEqual(views.fmt_value(95.0, "%"), "%95")
        self.assertEqual(views.fmt_value(4.3, "/5"), "4.3 /5")
        self.assertEqual(views.fmt_value(None, "%"), "—")

    def test_datetime_in_turkey_time(self):
        self.assertEqual(views.fmt_dt("2026-10-01T09:00:00+00:00"), "01.10.2026 12:00")
