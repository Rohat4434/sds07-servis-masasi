"""FastAPI uygulaması: REST API (/api/...) ve web arayüzü.

Çalıştırma:  uvicorn app.main:app --reload
API dokümantasyonu: http://localhost:8000/docs
"""

import asyncio
import contextlib
import logging
import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from . import clock, config, db, i18n, sla, views
from .models import (
    AssignRequest, CommentCreate, ImprovementCreate, ImprovementUpdate, PriorityChange, SlaPolicyUpdate,
    StatusChange, SurveyResponse, TicketCreate,
)
from .services import improvements, kpi, notify, sla_monitor, surveys, tickets
from .services.tickets import NotFoundError
from .workflow import WorkflowError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("servicedesk")


async def _sla_loop(db_path: str, interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            conn = db.connect(db_path)
            try:
                summary = sla_monitor.run_sla_check(conn)
            finally:
                conn.close()
            if summary["warning"] or summary["breach"] or summary["escalation"]:
                log.info("SLA kontrolü: %s", summary)
        except Exception:  # arka plan döngüsü hiçbir hatada durmamalı
            log.exception("SLA kontrolü başarısız")


def create_app(db_path: str | None = None, sla_interval: int | None = None) -> FastAPI:
    db_path = db_path or config.DB_PATH
    interval = config.SLA_CHECK_INTERVAL_SECONDS if sla_interval is None else sla_interval

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        conn = db.connect(db_path)
        db.init_db(conn)
        conn.close()
        task = asyncio.create_task(_sla_loop(db_path, interval)) if interval > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(
        title="SDS-07 IT Servis Masası",
        description="ISO 9001 prensiplerine uygun Incident & Change yönetimi, SLA takibi ve KPI raporlama.",
        version="1.1.0",
        lifespan=lifespan,
    )
    templates = Jinja2Templates(env=views.make_env())
    # Grafik kütüphanesi uygulamayla birlikte sunulur; panel internet bağlantısı olmadan da çalışır.
    app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "app" / "static")), name="static")

    def get_conn() -> Iterator:
        conn = db.connect(db_path)
        try:
            yield conn
        finally:
            conn.close()

    Conn = Annotated[object, Depends(get_conn)]

    basic = HTTPBasic(realm="SDS-07 Yonetim")

    def require_admin(credentials: Annotated[HTTPBasicCredentials, Depends(basic)]) -> str:
        """Ayarlar ekranı ve SLA politikası değişiklikleri yalnızca yetkili kullanıcıya açıktır (ISO 9001 5.3)."""
        user_ok = secrets.compare_digest(credentials.username.encode(), config.ADMIN_USER.encode())
        pass_ok = secrets.compare_digest(credentials.password.encode(), config.ADMIN_PASSWORD.encode())
        if not (user_ok and pass_ok):
            raise HTTPException(status_code=401, detail="Yetkisiz erişim",
                                headers={"WWW-Authenticate": 'Basic realm="SDS-07 Yonetim"'})
        return credentials.username

    Admin = Annotated[str, Depends(require_admin)]

    def _guard(fn, *args, **kwargs):
        """Servis hatalarını HTTP hatalarına çevirir."""
        try:
            return fn(*args, **kwargs)
        except (NotFoundError, LookupError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except WorkflowError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_url=False)) from exc

    # ------------------------------------------------------------------ REST API
    @app.get("/api/health", tags=["sistem"])
    def health():
        return {"status": "ok", "time": clock.to_iso(clock.now())}

    @app.get("/api/tickets", tags=["talepler"])
    def api_list_tickets(conn: Conn, status: str | None = None, ticket_type: str | None = None,
                         priority: str | None = None, q: str | None = None, open_only: bool = False):
        return tickets.list_tickets(conn, status=status, ticket_type=ticket_type, priority=priority, q=q,
                                    open_only=open_only)

    @app.post("/api/tickets", status_code=201, tags=["talepler"])
    def api_create_ticket(data: TicketCreate, conn: Conn):
        tid = tickets.create_ticket(conn, data)
        return tickets.get_ticket(conn, tid)

    @app.get("/api/tickets/{ticket_id}", tags=["talepler"])
    def api_get_ticket(ticket_id: int, conn: Conn):
        t = _guard(tickets.get_ticket, conn, ticket_id)
        return {**t, "sla": sla.sla_state(t, clock.now()), "comments": tickets.comments(conn, ticket_id)}

    @app.post("/api/tickets/{ticket_id}/status", tags=["talepler"])
    def api_change_status(ticket_id: int, body: StatusChange, conn: Conn):
        return _guard(tickets.change_status, conn, ticket_id, body.status, body.actor, note=body.note,
                      approver=body.approver, change_outcome=body.change_outcome)

    @app.post("/api/tickets/{ticket_id}/assign", tags=["talepler"])
    def api_assign(ticket_id: int, body: AssignRequest, conn: Conn):
        return _guard(tickets.assign, conn, ticket_id, body.assignee, body.support_level, body.actor)

    @app.post("/api/tickets/{ticket_id}/priority", tags=["talepler"])
    def api_priority(ticket_id: int, body: PriorityChange, conn: Conn):
        return _guard(tickets.change_priority, conn, ticket_id, body.priority, body.reason, body.actor)

    @app.post("/api/tickets/{ticket_id}/comments", tags=["talepler"])
    def api_comment(ticket_id: int, body: CommentCreate, conn: Conn):
        return _guard(tickets.add_comment, conn, ticket_id, body.author, body.body, body.is_public)

    @app.get("/api/tickets/{ticket_id}/audit", tags=["talepler"])
    def api_audit(ticket_id: int, conn: Conn):
        _guard(tickets.get_ticket, conn, ticket_id)
        return notify.audit_trail(conn, ticket_id)

    @app.get("/api/sla/policies", tags=["sla"])
    def api_policies(conn: Conn):
        return tickets.list_policies(conn)

    @app.put("/api/sla/policies/{priority}", tags=["sla"])
    def api_update_policy(priority: str, body: SlaPolicyUpdate, conn: Conn, admin: Admin):
        return _guard(tickets.update_policy, conn, priority, body.response_minutes, body.resolution_minutes,
                      actor=admin)

    @app.post("/api/sla/check", tags=["sla"])
    def api_sla_check(conn: Conn):
        return sla_monitor.run_sla_check(conn)

    @app.get("/api/sla/at-risk", tags=["sla"])
    def api_at_risk(conn: Conn):
        return sla_monitor.at_risk(conn)

    @app.get("/api/notifications", tags=["sla"])
    def api_notifications(conn: Conn, limit: int = 50):
        return notify.list_notifications(conn, limit)

    @app.get("/api/surveys/{token}", tags=["anket"])
    def api_get_survey(token: str, conn: Conn):
        return _guard(surveys.get_by_token, conn, token)

    @app.post("/api/surveys/{token}", tags=["anket"])
    def api_submit_survey(token: str, body: SurveyResponse, conn: Conn):
        return _guard(surveys.submit, conn, token, body)

    @app.get("/api/kpi", tags=["kpi"])
    def api_kpi(conn: Conn, days: int = 30):
        start, end = views.period_bounds(days, clock.now())
        return kpi.compute_kpis(conn, start, end)

    @app.get("/api/kpi/trend", tags=["kpi"])
    def api_kpi_trend(conn: Conn, months: int = 6):
        return kpi.monthly_trend(conn, months)

    @app.get("/api/improvements", tags=["iyileştirme"])
    def api_improvements(conn: Conn, status: str | None = None):
        return improvements.list_all(conn, status)

    @app.post("/api/improvements", status_code=201, tags=["iyileştirme"])
    def api_create_improvement(body: ImprovementCreate, conn: Conn):
        return improvements.get(conn, improvements.create(conn, body))

    @app.post("/api/improvements/{improvement_id}/status", tags=["iyileştirme"])
    def api_improvement_status(improvement_id: int, body: ImprovementUpdate, conn: Conn):
        return _guard(improvements.update_status, conn, improvement_id, body.status, body.actor,
                      root_cause=body.root_cause, action_plan=body.action_plan,
                      effectiveness_note=body.effectiveness_note)

    # ------------------------------------------------------------------ Web arayüzü
    def render(request: Request, name: str, ctx: dict, status_code: int = 200):
        i18n.set_lang(request.cookies.get(i18n.COOKIE))
        return templates.TemplateResponse(request, name, {"request": request, **ctx}, status_code=status_code)

    def back(url: str, msg: str | None = None, err: str | None = None):
        from urllib.parse import urlencode
        q = urlencode({k: v for k, v in {"msg": msg, "err": err}.items() if v})
        return RedirectResponse(f"{url}?{q}" if q else url, status_code=303)

    def web_action(url: str, fn, *args, **kwargs):
        try:
            fn(*args, **kwargs)
        except (WorkflowError, LookupError) as exc:
            return back(url, err=str(exc))
        except ValidationError as exc:
            return back(url, err="; ".join(e["msg"] for e in exc.errors()))
        return back(url, msg="İşlem kaydedildi.")

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/dashboard")

    @app.get("/lang/{code}", include_in_schema=False)
    def switch_lang(code: str, next: str = "/dashboard"):
        """Arayüz dilini (tr / en) çerezle değiştirir ve kullanıcıyı geldiği sayfaya döndürür."""
        if not next.startswith("/") or next.startswith("//"):
            next = "/dashboard"
        resp = RedirectResponse(next, status_code=303)
        resp.set_cookie(i18n.COOKIE, i18n.normalize(code), max_age=365 * 86400, samesite="lax")
        return resp

    @app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
    def page_dashboard(request: Request, conn: Conn, days: int = 30):
        return render(request, "dashboard.html", views.dashboard_context(conn, days))

    @app.get("/tickets", response_class=HTMLResponse, include_in_schema=False)
    def page_tickets(request: Request, conn: Conn, status: str = "", ticket_type: str = "", priority: str = "",
                     q: str = "", open_only: bool = False):
        filters = {"status": status, "ticket_type": ticket_type, "priority": priority, "q": q,
                   "open_only": open_only}
        return render(request, "tickets.html", views.ticket_list_context(conn, filters))

    @app.get("/tickets/new", response_class=HTMLResponse, include_in_schema=False)
    def page_new_ticket(request: Request):
        return render(request, "ticket_new.html", {})

    @app.post("/tickets/new", include_in_schema=False)
    async def form_new_ticket(request: Request, conn: Conn):
        form = {k: v for k, v in (await request.form()).items() if v != ""}
        try:
            data = TicketCreate(**form)
        except ValidationError as exc:
            msg = "; ".join(str(e["msg"]).replace("Value error, ", "") for e in exc.errors())
            return render(request, "ticket_new.html", {"error": msg, "form": form}, status_code=422)
        tid = tickets.create_ticket(conn, data)
        return back(f"/tickets/{tid}", msg="Talep oluşturuldu.")

    @app.get("/tickets/{ticket_id}", response_class=HTMLResponse, include_in_schema=False)
    def page_ticket(request: Request, ticket_id: int, conn: Conn):
        ctx = _guard(views.ticket_detail_context, conn, ticket_id)
        return render(request, "ticket_detail.html", ctx)

    @app.post("/tickets/{ticket_id}/status", include_in_schema=False)
    def form_status(ticket_id: int, conn: Conn, status: Annotated[str, Form()],
                    actor: Annotated[str, Form()] = "agent", note: Annotated[str, Form()] = "",
                    approver: Annotated[str, Form()] = "", change_outcome: Annotated[str, Form()] = ""):
        return web_action(f"/tickets/{ticket_id}", tickets.change_status, conn, ticket_id, status, actor,
                          note=note or None, approver=approver or None, change_outcome=change_outcome or None)

    @app.post("/tickets/{ticket_id}/assign", include_in_schema=False)
    def form_assign(ticket_id: int, conn: Conn, assignee: Annotated[str, Form()],
                    support_level: Annotated[int, Form()] = 1, actor: Annotated[str, Form()] = "agent"):
        return web_action(f"/tickets/{ticket_id}", tickets.assign, conn, ticket_id, assignee, support_level,
                          actor)

    @app.post("/tickets/{ticket_id}/priority", include_in_schema=False)
    def form_priority(ticket_id: int, conn: Conn, priority: Annotated[str, Form()],
                      reason: Annotated[str, Form()], actor: Annotated[str, Form()] = "agent"):
        return web_action(f"/tickets/{ticket_id}", tickets.change_priority, conn, ticket_id, priority, reason,
                          actor)

    @app.post("/tickets/{ticket_id}/comments", include_in_schema=False)
    def form_comment(ticket_id: int, conn: Conn, author: Annotated[str, Form()], body: Annotated[str, Form()],
                     is_public: Annotated[bool, Form()] = False):
        return web_action(f"/tickets/{ticket_id}", tickets.add_comment, conn, ticket_id, author, body, is_public)

    @app.post("/sla/check", include_in_schema=False)
    def form_sla_check(request: Request, conn: Conn):
        s = sla_monitor.run_sla_check(conn)
        msg = i18n.translate("SLA kontrolü: {checked} talep tarandı, {warning} uyarı, {breach} ihlal, "
                             "{escalation} eskalasyon.", lang=i18n.normalize(request.cookies.get(i18n.COOKIE)),
                             **{k: s[k] for k in ("checked", "warning", "breach", "escalation")})
        return back("/dashboard", msg=msg)

    @app.get("/survey/{token}", response_class=HTMLResponse, include_in_schema=False)
    def page_survey(request: Request, token: str, conn: Conn):
        survey = _guard(surveys.get_by_token, conn, token)
        return render(request, "survey.html", {"survey": survey, "public": True})

    @app.post("/survey/{token}", include_in_schema=False)
    def form_survey(token: str, conn: Conn, overall: Annotated[int, Form()], speed: Annotated[int, Form()],
                    communication: Annotated[int, Form()], resolved_ok: Annotated[str, Form()],
                    comment: Annotated[str, Form()] = ""):
        def _submit():
            surveys.submit(conn, token, SurveyResponse(overall=overall, speed=speed, communication=communication,
                                                       resolved_ok=resolved_ok == "yes", comment=comment or None))
        return web_action(f"/survey/{token}", _submit)

    @app.get("/surveys", response_class=HTMLResponse, include_in_schema=False)
    def page_surveys(request: Request, conn: Conn):
        return render(request, "surveys.html", views.surveys_context(conn))

    @app.get("/improvements", response_class=HTMLResponse, include_in_schema=False)
    def page_improvements(request: Request, conn: Conn):
        return render(request, "improvements.html", views.improvements_context(conn))

    @app.post("/improvements", include_in_schema=False)
    def form_new_improvement(conn: Conn, title: Annotated[str, Form()], owner: Annotated[str, Form()],
                             description: Annotated[str, Form()] = "", due_date: Annotated[str, Form()] = ""):
        return web_action("/improvements", lambda: improvements.create(conn, ImprovementCreate(
            title=title, owner=owner, description=description, due_date=due_date or None)))

    @app.post("/improvements/{improvement_id}/status", include_in_schema=False)
    def form_improvement_status(improvement_id: int, conn: Conn, status: Annotated[str, Form()],
                                root_cause: Annotated[str, Form()] = "", action_plan: Annotated[str, Form()] = "",
                                effectiveness_note: Annotated[str, Form()] = ""):
        return web_action("/improvements", improvements.update_status, conn, improvement_id, status,
                          root_cause=root_cause or None, action_plan=action_plan or None,
                          effectiveness_note=effectiveness_note or None)

    @app.get("/settings", response_class=HTMLResponse, include_in_schema=False)
    def page_settings(request: Request, conn: Conn, admin: Admin):
        return render(request, "settings.html", views.settings_context(conn))

    @app.post("/settings/sla/{priority}", include_in_schema=False)
    def form_policy(priority: str, conn: Conn, admin: Admin, response_minutes: Annotated[int, Form()],
                    resolution_minutes: Annotated[int, Form()]):
        def _save():
            body = SlaPolicyUpdate(response_minutes=response_minutes, resolution_minutes=resolution_minutes)
            tickets.update_policy(conn, priority, body.response_minutes, body.resolution_minutes, actor=admin)
        return web_action("/settings", _save)

    @app.post("/settings/kpi/{code}", include_in_schema=False)
    def form_target(code: str, conn: Conn, admin: Admin, target: Annotated[float, Form()]):
        return web_action("/settings", kpi.update_target, conn, code, target, actor=admin)

    return app


app = create_app()
