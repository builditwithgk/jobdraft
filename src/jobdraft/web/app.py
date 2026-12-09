"""The web app: setup, paste a job, review, hand the letter over."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from .. import __version__, db, export, mail, security
from ..constants import (
    DIMENSION_LABELS,
    DIMENSIONS,
    GUIDE_URL,
    JOB_STATUSES,
    LOW_SCORE,
    MAX_IMAGE_BYTES,
    MAX_RESUME_BYTES,
    MIN_FACTS,
    NOTICE_POINTS,
)
from ..flow import App, FlowError
from ..llm import presets
from ..scoring import MIN_TRUSTED_COVERAGE
from ..settings import SettingsError

log = logging.getLogger(__name__)

HERE = Path(__file__).parent
#: The Settings sections, in the order they are done: key and label.
SETTINGS_TABS = {
    "model": "AI model", "resume": "Resume", "facts": "Letter",
    "preferences": "Preferences", "gmail": "Gmail", "data": "Your data",
}
#: The largest request accepted: a screenshot or resume plus the form around it.
MAX_BODY_BYTES = max(MAX_IMAGE_BYTES, MAX_RESUME_BYTES) + 1024 * 1024
COOKIE = "jobdraft_session"
_OPEN_PATHS = ("/login", "/health", "/static/")

#: Messages shown after a redirect. Only these keys are accepted from the address bar.
NOTICES = {
    "saved": "Saved.",
    "accepted": "Thank you. You can now set up the model.",
    "resume": "Resume saved and read.",
    "facts": "Facts added.",
    "key-cleared": "Saved. The server address changed, so the stored key was removed: enter it again.",
    "duplicate": "You pasted this job before. Here it is.",
    "scored": "Scored again.",
    "letter": "Letter written. Read it before you use it.",
    "gmail": "Draft added to Gmail. Open Gmail, check it and press Send yourself.",
    "deleted": "Deleted.",
    "wiped": "All your data was deleted.",
}


def create_app(
    app_core: App,
    *,
    server_mode: bool = False,
    allowed_hosts: Iterable[str] = (),
    demo: bool = False,
) -> FastAPI:
    guard = security.Guard()
    hosts = security.LOCAL_HOSTS | {h.strip().lower() for h in allowed_hosts if h.strip()}
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    web = FastAPI(title="jobdraft", docs_url=None, redoc_url=None, openapi_url=None)
    web.state.guard = guard
    web.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")

    def password_hash() -> str:
        return app_core.home.secret("password_hash")

    def session_of(request: Request) -> str:
        return request.cookies.get(COOKIE, "") if server_mode else ""

    def render(request: Request, name: str, code: int = 200, /, **context: Any) -> HTMLResponse:
        context.setdefault("notice", NOTICES.get(request.query_params.get("done", "")))
        context.setdefault("error", None)
        try:
            context.setdefault("setup_missing", app_core.missing_setup())
        except SettingsError:
            context.setdefault("setup_missing", [])
        context.update(
            csrf=guard.csrf_token(session_of(request)), server_mode=server_mode, demo=demo,
            version=__version__,
        )
        return templates.TemplateResponse(request, name, context, status_code=code)

    def go(path: str, done: str = "", tab: str = "") -> RedirectResponse:
        query = "&".join(f"{k}={quote(v)}" for k, v in (("done", done), ("tab", tab)) if v)
        return RedirectResponse(f"{path}?{query}" if query else path, status_code=303)

    # -- protection -----------------------------------------------------------

    @web.middleware("http")
    async def protect(request: Request, call_next):
        host_header = request.headers.get("host", "")
        if security.host_name(host_header) not in hosts:
            return PlainTextResponse(
                "This host name is not allowed. Start jobdraft with --allow-host to add it.", 400
            )
        if request.method not in ("GET", "HEAD"):
            length = request.headers.get("content-length", "")
            if not length.isdigit():
                return PlainTextResponse("A request length is required.", 411)
            if int(length) > MAX_BODY_BYTES:
                return PlainTextResponse("That upload is too large.", 413)
            origin = request.headers.get("origin")
            if origin and not security.same_origin(origin, host_header):
                return PlainTextResponse("Request from another site refused.", 403)
        path = request.url.path
        if server_mode and not path.startswith(_OPEN_PATHS):
            if not guard.session_ok(request.cookies.get(COOKIE, ""), password_hash()):
                return RedirectResponse("/login", status_code=303)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = security.CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        # Pages hold private data and are never stored. Styles and scripts may be kept but must be
        # checked each time, so an upgrade never leaves a browser with old files beside new pages.
        response.headers["Cache-Control"] = "no-cache" if path.startswith("/static/") else "no-store"
        return response

    def csrf(request: Request, csrf: str = Form("")) -> None:
        if not guard.csrf_ok(csrf, session_of(request)):
            raise _Expired()

    protected = [Depends(csrf)]

    class _Expired(Exception):
        pass

    @web.exception_handler(_Expired)
    async def expired(request: Request, _exc: Exception):
        return render(request, "error.html", 403, error="This page expired. Go back, reload and try again.")

    @web.exception_handler(FlowError)
    async def flow_error(request: Request, exc: Exception):
        return render(request, "error.html", 400, error=str(exc))

    @web.exception_handler(mail.MailError)
    async def mail_error(request: Request, exc: Exception):
        return render(request, "error.html", 400, error=str(exc))

    @web.exception_handler(SettingsError)
    async def settings_error(request: Request, exc: Exception):
        return PlainTextResponse(str(exc), 500)

    # -- sign in --------------------------------------------------------------

    @web.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @web.get("/login", response_class=HTMLResponse)
    def login_page(request: Request):
        if not server_mode:
            return go("/")
        return render(request, "login.html")

    @web.post("/login", dependencies=protected)
    def login(request: Request, password: str = Form("")):
        client = request.client.host if request.client else "unknown"
        if not guard.login_allowed(client):
            return render(request, "login.html", 429, error="Too many attempts. Wait five minutes.")
        stored = password_hash()
        if not stored or not security.verify_password(password, stored):
            return render(request, "login.html", 401, error="Wrong password.")
        guard.login_succeeded(client)
        response = go("/")
        response.set_cookie(
            COOKIE, guard.start_session(stored), max_age=security.SESSION_SECONDS,
            httponly=True, samesite="strict", secure=request.url.scheme == "https",
        )
        return response

    @web.post("/logout", dependencies=protected)
    def logout(request: Request):
        guard.end_session(request.cookies.get(COOKIE, ""))
        response = go("/login")
        response.delete_cookie(COOKIE)
        return response

    # -- settings -------------------------------------------------------------

    def settings_page(request: Request, status: int = 200, tab: str = "", **extra: Any) -> HTMLResponse:
        settings = app_core.settings()
        missing = app_core.missing_setup()
        # The section shown: the one asked for, else the first step still to do.
        wanted = tab or request.query_params.get("tab", "")
        todo = [
            name for name, done in (
                ("model", "model" not in missing), ("resume", "resume" not in missing),
                ("facts", len(settings.letter.facts) >= MIN_FACTS),
                ("preferences", bool(settings.preferences.preferred)),
            ) if not done
        ]
        active = wanted if wanted in SETTINGS_TABS else (todo[0] if todo else "model")
        return render(
            request, "settings.html", status,
            s=settings, presets=presets.PRESETS, missing=missing,
            has_key=bool(app_core.api_key(settings)),
            has_gmail_password=bool(app_core.home.gmail_password(settings.gmail)),
            has_resume=app_core.home.resume_path(settings) is not None,
            facts_ready=len(settings.letter.facts) >= MIN_FACTS, min_facts=MIN_FACTS,
            data_folder=str(app_core.home.root), accepted=app_core.accepted(settings),
            notice_points=NOTICE_POINTS, guide_url=GUIDE_URL, active=active,
            tabs=SETTINGS_TABS, **extra,
        )

    def save_section(name: str, values: dict[str, Any]) -> None:
        settings = app_core.settings()
        section = getattr(settings, name)
        try:
            updated = type(section).model_validate({**section.model_dump(), **values})
        except ValidationError as exc:
            problem = exc.errors()[0]
            raise FlowError(f"{problem['loc'][0]}: {problem['msg']}") from exc
        setattr(settings, name, updated)
        app_core.home.save(settings)

    @web.get("/settings", response_class=HTMLResponse)
    def settings_view(request: Request):
        return settings_page(request)

    @web.post("/settings/accept", dependencies=protected)
    def accept(request: Request, agree: str = Form("")):
        if agree != "yes":
            raise FlowError("Tick the box to accept the notice.")
        app_core.accept_notice()
        return go("/settings", "accepted", "model")

    @web.post("/settings/model", dependencies=protected)
    def save_model(
        request: Request, preset: str = Form("openai"), base_url: str = Form(""),
        model: str = Form(""), limit_parameter: str = Form(""), api_key: str = Form(""),
        remove_key: str = Form(""), action: str = Form("save"),
    ):
        if demo:
            raise FlowError("The model cannot be changed in demo mode.")
        app_core.require_accepted()
        if preset not in presets.PRESETS:
            raise FlowError("Choose a provider from the list.")
        if limit_parameter not in ("", "max_tokens", "max_completion_tokens"):
            raise FlowError("Choose a listed limit setting.")
        save_section("model", {
            "preset": preset, "base_url": base_url, "model": model, "limit_parameter": limit_parameter,
        })
        secret = f"api_key:{preset}"
        address = presets.address(preset, base_url)
        cleared = False
        if api_key.strip():
            app_core.home.set_bound_secret(secret, api_key.strip(), address)
        elif remove_key:
            app_core.home.set_bound_secret(secret, "", address)
        elif app_core.home.secret(secret) and not app_core.home.api_key(preset, address):
            # A key goes only to the address it was entered for.
            app_core.home.set_bound_secret(secret, "", address)
            cleared = True
        if action == "test":
            return settings_page(request, tab="model", notice=app_core.test_model())
        return go("/settings", "key-cleared" if cleared else "saved", "model")

    @web.post("/settings/resume", dependencies=protected)
    def save_resume(request: Request, resume: UploadFile = File(...)):
        data = resume.file.read(MAX_RESUME_BYTES + 1)
        app_core.save_resume(resume.filename or "resume", data)
        return go("/settings", "resume", "resume")

    @web.post("/settings/facts/suggest", dependencies=protected)
    def suggest_facts(request: Request):
        return settings_page(request, tab="facts", suggestions=app_core.suggest_facts())

    @web.post("/settings/facts/add", dependencies=protected)
    def add_facts(request: Request, use: list[int] = Form([]), fact: list[str] = Form([])):
        settings = app_core.settings()
        chosen = [fact[i] for i in use if 0 <= i < len(fact)]
        merged = list(dict.fromkeys([*settings.letter.facts, *(" ".join(f.split()) for f in chosen)]))
        save_section("letter", {"facts": merged})
        return go("/settings", "facts", "facts")

    @web.post("/settings/letter", dependencies=protected)
    def save_letter(
        request: Request, greeting_named: str = Form(""), greeting: str = Form(""),
        first_sentence: str = Form(""), facts: str = Form(""), closing: str = Form(""),
        signature: str = Form(""), note: str = Form(""), subject: str = Form(""),
        your_name: str = Form(""), max_words: str = Form("130"), tone: str = Form(""),
        asks_sentences: str = Form("1"), reply_to: str = Form(""), postscript: str = Form(""),
    ):
        mail.clean_address(reply_to, "reply-to")

        def text(value: str) -> str:
            return value.replace("\r\n", "\n")

        save_section("letter", {
            "greeting_named": greeting_named, "greeting": greeting, "first_sentence": first_sentence,
            "facts": [line.strip().removeprefix("- ") for line in facts.splitlines()],
            "closing": text(closing), "signature": text(signature), "note": note, "subject": subject,
            "your_name": your_name, "max_words": max_words, "tone": tone,
            "asks_sentences": asks_sentences, "reply_to": reply_to, "postscript": text(postscript),
        })
        return go("/settings", "saved", "facts")

    @web.post("/settings/preferences", dependencies=protected)
    def save_preferences(
        request: Request, target_role: str = Form(""), years_experience: str = Form(""),
        preferred: str = Form(""), acceptable: str = Form(""), excluded: str = Form(""),
        aliases: str = Form(""),
    ):
        def places(value: str) -> list[str]:
            return [p.strip() for p in value.split(",") if p.strip()]

        pairs = (line.split("=", 1) for line in aliases.splitlines() if "=" in line)
        save_section("preferences", {
            "target_role": target_role,
            "years_experience": years_experience.strip() or None,
            "preferred": places(preferred), "acceptable": places(acceptable),
            "excluded": places(excluded),
            "aliases": {a.strip(): b.strip() for a, b in pairs if a.strip() and b.strip()},
        })
        return go("/settings", "saved", "preferences")

    def gmail_client() -> mail.GmailDrafts:
        settings = app_core.settings()
        app_core.require_accepted(settings)
        return mail.GmailDrafts(
            settings.gmail.address, app_core.home.gmail_password(settings.gmail),
            settings.gmail.host, settings.gmail.port,
        )

    @web.post("/settings/gmail", dependencies=protected)
    def save_gmail(
        request: Request, address: str = Form(""), app_password: str = Form(""),
        host: str = Form("imap.gmail.com"), port: str = Form("993"),
        remove_password: str = Form(""), action: str = Form("save"),
    ):
        if demo:
            raise FlowError("Gmail is switched off in demo mode.")
        app_core.require_accepted()
        address = mail.clean_address(address, "Gmail")
        host = host.strip() or "imap.gmail.com"
        save_section("gmail", {"address": address, "host": host, "port": port})
        gmail = app_core.settings().gmail
        server = f"{gmail.host}:{gmail.port}"
        secret = "gmail_app_password"
        cleared = False
        if app_password.strip():
            app_core.home.set_bound_secret(secret, "".join(app_password.split()), server)
        elif remove_password:
            app_core.home.set_bound_secret(secret, "", server)
        elif app_core.home.secret(secret) and not app_core.home.gmail_password(gmail):
            app_core.home.set_bound_secret(secret, "", server)
            cleared = True
        if action == "test":
            folder = gmail_client().check()
            return settings_page(
                request, tab="gmail", notice=f"Signed in. Drafts will go to “{folder}”. Nothing was written."
            )
        return go("/settings", "key-cleared" if cleared else "saved", "gmail")

    @web.post("/data/export", dependencies=protected)
    def export_data(request: Request):
        return Response(
            export.export_zip(app_core.home), media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="jobdraft-export.zip"'},
        )

    @web.post("/data/delete", dependencies=protected)
    def delete_data(request: Request, confirm: str = Form("")):
        if confirm.strip() != "DELETE":
            raise FlowError("Type DELETE in capitals to confirm.")
        export.delete_all(app_core.home, keep_password=server_mode)
        db.init(app_core.home.db_path)
        return go("/settings", "wiped", "data")

    # -- jobs -----------------------------------------------------------------

    @web.get("/")
    def home():
        return go("/settings" if app_core.missing_setup() else "/new")

    def new_page(request: Request, status: int = 200, **extra: Any) -> HTMLResponse:
        return render(request, "new.html", status, missing=app_core.missing_setup(), **extra)

    @web.get("/new", response_class=HTMLResponse)
    def new_view(request: Request):
        return new_page(request)

    @web.post("/new", dependencies=protected)
    def new_job(
        request: Request, text: str = Form(""), seen_on: str = Form(""),
        screenshot: UploadFile | None = File(None),
    ):
        image = None
        if screenshot is not None and screenshot.filename:
            image = screenshot.file.read(MAX_IMAGE_BYTES + 1)
        try:
            job_id, duplicate = app_core.add_job(text, image, seen_on)
        except FlowError as exc:  # keep what was typed
            return new_page(request, 400, error=str(exc), text=text, seen_on=seen_on)
        return go(f"/jobs/{job_id}", "duplicate" if duplicate else "")

    @web.get("/jobs", response_class=HTMLResponse)
    def jobs_view(request: Request, status: str = "", q: str = ""):
        status = status if status in JOB_STATUSES else ""
        with db.session(app_core.home.db_path) as conn:
            rows = db.list_jobs(conn, status or None, q.strip()[:80])
            counts = db.status_counts(conn)
        return render(
            request, "jobs.html", jobs=rows, counts=counts, status=status, q=q,
            statuses=JOB_STATUSES, trusted=MIN_TRUSTED_COVERAGE,
        )

    def job_page(request: Request, job_id: int, status: int = 200, **extra: Any) -> HTMLResponse:
        job = app_core.job(job_id)
        settings = app_core.settings()
        with db.session(app_core.home.db_path) as conn:
            score = db.get_score(conn, job_id)
            draft = db.latest_draft(conn, job_id)
            usage = db.job_usage(conn, job_id)
        preset = presets.get(settings.model.preset)
        return render(
            request, "job.html", status, job=job, score=score, draft=draft, usage=usage,
            labels=DIMENSION_LABELS, dimensions=DIMENSIONS, low=LOW_SCORE,
            trusted=MIN_TRUSTED_COVERAGE, price_note=preset.price_note,
            preset=preset.key, facts_ready=len(settings.letter.facts) >= MIN_FACTS,
            gmail_ready=bool(settings.gmail.address and app_core.home.gmail_password(settings.gmail)),
            **extra,
        )

    @web.get("/jobs/{job_id}", response_class=HTMLResponse)
    def job_view(request: Request, job_id: int):
        return job_page(request, job_id)

    @web.post("/jobs/{job_id}/fields", dependencies=protected)
    def edit_job(
        request: Request, job_id: int, title: str = Form(""), company: str = Form(""),
        location: str = Form(""), contact_name: str = Form(""), contact_email: str = Form(""),
        seen_on: str = Form(""),
    ):
        app_core.job(job_id)
        values = {
            "title": title, "company": company, "location": location, "contact_name": contact_name,
            "contact_email": mail.clean_address(contact_email, "contact"), "seen_on": seen_on,
        }
        with db.session(app_core.home.db_path) as conn:
            db.update_job(conn, job_id, {k: v.strip() or None for k, v in values.items()})
        return go(f"/jobs/{job_id}", "saved")

    @web.post("/jobs/{job_id}/score", dependencies=protected)
    def rescore(request: Request, job_id: int):
        try:
            app_core.score(job_id)
        except FlowError as exc:
            return job_page(request, job_id, 400, error=str(exc))
        return go(f"/jobs/{job_id}", "scored")

    @web.post("/jobs/{job_id}/letter", dependencies=protected)
    def write_letter(request: Request, job_id: int, seen_on: str = Form("")):
        try:
            app_core.write_letter(job_id, seen_on)
        except FlowError as exc:
            return job_page(request, job_id, 400, error=str(exc))
        return go(f"/jobs/{job_id}", "letter")

    @web.post("/jobs/{job_id}/status", dependencies=protected)
    def change_status(request: Request, job_id: int, status: str = Form("")):
        app_core.job(job_id)
        if status not in ("applied", "dismissed", "restore"):
            raise FlowError("Unknown status.")
        with db.session(app_core.home.db_path) as conn:
            if status == "restore":
                draft = db.latest_draft(conn, job_id)
                delivered = draft is not None and draft["delivered_at"]
                status = "drafted" if delivered else "scored" if db.get_score(conn, job_id) else "new"
            db.set_status(conn, job_id, status)
        return go(f"/jobs/{job_id}", "saved")

    @web.post("/jobs/{job_id}/delete", dependencies=protected)
    def delete_job(request: Request, job_id: int):
        app_core.job(job_id)
        with db.session(app_core.home.db_path) as conn:
            db.delete_job(conn, job_id)
        return go("/jobs", "deleted")

    # -- the draft ------------------------------------------------------------

    #: One delivery at a time, so a double click cannot add two copies.
    delivery = threading.Lock()

    @web.post("/drafts/{draft_id}", dependencies=protected)
    def use_draft(
        request: Request, draft_id: int, to: str = Form(""), subject: str = Form(""),
        body: str = Form(""), action: str = Form("save"), again: str = Form(""),
    ):
        with delivery:
            return deliver(request, draft_id, to, subject, body, action, again)

    def deliver(
        request: Request, draft_id: int, to: str, subject: str, body: str, action: str, again: str,
    ) -> Response:
        with db.session(app_core.home.db_path) as conn:
            draft = db.get_draft(conn, draft_id)
        if draft is None:
            raise FlowError("That draft no longer exists.")
        job_id = draft["job_id"]
        body = body.replace("\r\n", "\n").strip()
        subject = " ".join(subject.split())
        if not subject or not body:
            return job_page(request, job_id, 400, error="The subject and the letter cannot be empty.")
        to = mail.clean_address(to, "To")
        with db.session(app_core.home.db_path) as conn:
            db.update_draft(conn, draft_id, to, subject, body)
        if action not in ("gmail", "eml"):
            return go(f"/jobs/{job_id}", "saved")

        if action == "gmail":
            if demo:
                raise FlowError("Gmail is switched off in demo mode. Use the email file or copy.")
            if draft["delivered_via"] == "gmail" and again != "yes":
                return job_page(request, job_id, confirm_again=True)

        settings = app_core.settings()
        resume = app_core.home.resume_path(settings)
        message = mail.build_message(
            subject=subject, body=body, to=to, sender=settings.gmail.address,
            sender_name=settings.letter.your_name, reply_to=settings.letter.reply_to,
            attachment=resume, attachment_name=settings.resume_name, unsent=action == "eml",
        )
        if action == "gmail":
            gmail_client().add(message)
        with db.session(app_core.home.db_path) as conn:
            if action == "gmail" or draft["delivered_via"] != "gmail":
                db.mark_delivered(conn, draft_id, action)
            if db.get_job(conn, job_id)["status"] not in ("applied", "dismissed"):
                db.set_status(conn, job_id, "drafted")
        if action == "gmail":
            return go(f"/jobs/{job_id}", "gmail")
        return Response(
            message, media_type="message/rfc822",
            headers={"Content-Disposition": f'attachment; filename="application-{job_id}.eml"'},
        )

    return web
