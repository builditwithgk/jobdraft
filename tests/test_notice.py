"""The notice must be accepted before anything is sent anywhere or any secret is stored."""

import pytest
from fastapi.testclient import TestClient

from jobdraft import db
from jobdraft.constants import GUIDE_URL, NOTICE_POINTS, NOTICE_VERSION
from jobdraft.flow import FlowError
from jobdraft.web.app import create_app


@pytest.fixture
def fresh(app):
    """The same app, before the notice has been accepted."""
    settings = app.settings()
    settings.accepted_notice = ""
    app.home.save(settings)
    return app


@pytest.fixture
def client(fresh):
    return TestClient(create_app(fresh), base_url="http://localhost:8420")


def post(client, path, data=None):
    return client.post(path, data={"csrf": client.app.state.guard.csrf_token(), **(data or {})})


def test_nothing_reaches_a_provider_before_acceptance(fresh, model, posting):
    for call in (lambda: fresh.add_job(posting), fresh.test_model, fresh.suggest_facts):
        with pytest.raises(FlowError, match="notice"):
            call()
    assert model.calls == [] and model.connections == []
    assert "notice" in fresh.missing_setup()


def test_nothing_is_stored_before_acceptance(client, fresh):
    for path, data in (
        ("/settings/model", {"preset": "openai", "api_key": "sk-nothing"}),
        ("/settings/gmail", {"address": "sam@mail.example", "app_password": "abcd"}),
    ):
        assert post(client, path, data).status_code == 400
    assert not fresh.home.secrets_path.exists() or "sk-nothing" not in fresh.home.secrets_path.read_text()


def test_the_page_shows_the_notice_and_locks_the_forms(client):
    page = client.get("/settings").text
    assert "Before you start" in page and "<fieldset class=\"gate\" disabled>" in page
    assert all(point.split(",")[0][:40] in page for point in NOTICE_POINTS)
    assert GUIDE_URL in page and "#openai" in page and "#gmail-app-password" in page


def test_acceptance_needs_the_box_and_then_unlocks(client, fresh):
    assert post(client, "/settings/accept", {}).status_code == 400
    assert not fresh.accepted(fresh.settings())
    assert post(client, "/settings/accept", {"agree": "yes"}).status_code == 200
    settings = fresh.settings()
    assert settings.accepted_notice == NOTICE_VERSION and settings.accepted_at
    page = client.get("/settings").text
    assert "read it again" in page and "<fieldset class=\"gate\" >" in page.replace("  ", " ")
    assert "notice" not in fresh.missing_setup()
    assert fresh.test_model().startswith("Connected")


def test_a_new_version_of_the_notice_must_be_accepted_again(app, monkeypatch):
    settings = app.settings()
    settings.accepted_notice = "0"
    app.home.save(settings)
    with pytest.raises(FlowError):
        app.test_model()


def test_the_new_job_page_says_what_is_missing(client):
    assert "read and accept the notice" in client.get("/new").text


def test_the_demo_needs_no_acceptance(home):
    from jobdraft import demo

    app = demo.seed(home)
    with db.session(app.home.db_path) as conn:
        assert db.list_jobs(conn)
    assert app.accepted(app.settings())


def test_every_guide_link_has_a_heading():
    """The in-app and README links into the setup guide must land on a real heading."""
    import re
    from pathlib import Path

    from jobdraft.llm import presets

    root = Path(__file__).resolve().parents[1]

    def slug(heading):
        return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")

    guide = (root / "docs" / "SETUP-KEYS.md").read_text(encoding="utf-8")
    headings = {slug(h) for h in re.findall(r"^#{1,3} (.+)$", guide, re.M)}
    used = {p.guide for p in presets.PRESETS.values()} | {"gmail-app-password"}
    used |= set(re.findall(r"SETUP-KEYS\.md#([\w-]+)", (root / "README.md").read_text(encoding="utf-8")))
    assert used - headings == set()
