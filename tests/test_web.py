import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from jobdraft import db, security
from jobdraft.web.app import COOKIE, create_app

BASE = "http://localhost:8420"


@pytest.fixture
def web(app):
    return create_app(app)


@pytest.fixture
def client(web):
    return TestClient(web, base_url=BASE)


def post(client, path, data=None, **kwargs):
    token = client.app.state.guard.csrf_token(client.cookies.get(COOKIE, ""))
    return client.post(path, data={"csrf": token, **(data or {})}, **kwargs)


def add(client, posting):
    response = post(client, "/new", {"text": posting, "seen_on": "a job board"})
    assert response.status_code == 200, response.text
    return int(response.url.path.rsplit("/", 1)[1])


def test_pages_render(client, posting):
    job = add(client, posting)
    for path in ("/new", "/jobs", f"/jobs/{job}", "/settings", "/health", "/static/app.css"):
        assert client.get(path).status_code == 200, path


def test_paste_to_email_file(client, app, posting):
    job = add(client, posting)
    assert post(client, f"/jobs/{job}/letter").status_code == 200
    with db.session(app.home.db_path) as conn:
        draft = db.latest_draft(conn, job)
    response = post(client, f"/drafts/{draft['id']}", {
        "to": "priya.nair@northwind.example", "subject": "My subject", "body": "Edited body", "action": "eml",
    })
    assert response.headers["content-type"].startswith("message/rfc822")
    assert b"Edited body" in response.content and b"Sam-Rivera-Resume.txt" in response.content
    assert app.job(job)["status"] == "drafted"


def test_a_second_gmail_copy_needs_confirmation(client, app, posting, monkeypatch):
    added = []
    monkeypatch.setattr("jobdraft.mail.GmailDrafts.add", lambda self, message: added.append(message))
    settings = app.settings()
    settings.gmail.address = "sam@mail.example"
    app.home.save(settings)
    app.home.set_bound_secret("gmail_app_password", "abcdabcdabcdabcd", "imap.gmail.com:993")
    job = add(client, posting)
    post(client, f"/jobs/{job}/letter")
    with db.session(app.home.db_path) as conn:
        draft = db.latest_draft(conn, job)["id"]
    data = {"subject": "s", "body": "b", "action": "gmail"}
    post(client, f"/drafts/{draft}", data)
    second = post(client, f"/drafts/{draft}", data)
    assert len(added) == 1 and "Add a second copy" in second.text
    post(client, f"/drafts/{draft}", {**data, "again": "yes"})
    assert len(added) == 2


def test_status_and_delete(client, app, posting):
    job = add(client, posting)
    post(client, f"/jobs/{job}/status", {"status": "applied"})
    assert app.job(job)["status"] == "applied"
    post(client, f"/jobs/{job}/status", {"status": "restore"})
    assert app.job(job)["status"] == "scored"
    post(client, f"/jobs/{job}/delete")
    assert client.get(f"/jobs/{job}").status_code == 400


def test_pasted_markup_is_shown_as_text(client, model):
    model.replies["extract"] = [{"title": "<script>alert(1)</script>", "company": "<b>x</b>"}]
    job = add(client, "A posting <img src=x onerror=alert(2)> that is long enough to be accepted.")
    page = client.get(f"/jobs/{job}").text + client.get("/jobs").text
    assert "<script>alert" not in page and "<img src=x" not in page


def test_pages_are_never_stored_and_static_files_are_always_rechecked(client):
    assert client.get("/settings").headers["cache-control"] == "no-store"
    css = client.get("/static/app.css")
    assert css.headers["cache-control"] == "no-cache" and css.headers.get("etag")
    assert client.get("/static/app.css", headers={"if-none-match": css.headers["etag"]}).status_code == 304


def test_no_inline_script_and_a_strict_policy(client):
    response = client.get("/settings")
    assert response.headers["content-security-policy"] == security.CSP
    assert "<script>" not in response.text and ' style="' not in response.text
    assert "https://cdn" not in response.text and "unpkg" not in response.text


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8420", "127.0.0.1.evil.example"])
def test_unknown_host_names_are_refused(client, host):
    assert client.get("/settings", headers={"host": host}).status_code == 400


@pytest.mark.parametrize("host", ["localhost:8420", "127.0.0.1:8420", "[::1]:8420"])
def test_local_host_names_are_accepted(client, host):
    assert client.get("/health", headers={"host": host}).status_code == 200


def test_changes_need_the_page_token(client):
    assert client.post("/data/delete", data={"confirm": "DELETE"}).status_code == 403
    assert client.post("/data/delete", data={"confirm": "DELETE", "csrf": "wrong"}).status_code == 403


def test_forms_from_another_site_are_refused(client):
    response = post(client, "/data/export", headers={"origin": "https://evil.example"})
    assert response.status_code == 403
    assert post(client, "/data/export", headers={"origin": BASE}).status_code == 200


def test_huge_requests_are_refused(client):
    response = client.post("/new", content=b"x", headers={"content-length": str(50 * 1024 * 1024)})
    assert response.status_code == 413


def test_saved_secrets_never_come_back(client, app):
    post(client, "/settings/gmail", {"address": "sam@mail.example", "app_password": "zzzz yyyy xxxx wwww"})
    post(client, "/settings/model", {"preset": "openai", "api_key": "sk-visible-nowhere"})
    page = client.get("/settings").text
    assert "sk-visible-nowhere" not in page and "zzzzyyyy" not in page and "zzzz yyyy" not in page
    export = post(client, "/data/export").content
    with zipfile.ZipFile(io.BytesIO(export)) as archive:
        assert "secrets.json" not in archive.namelist()
        everything = b"".join(archive.read(name) for name in archive.namelist())
    assert b"sk-visible-nowhere" not in everything and b"zzzzyyyyxxxxwwww" not in everything


def test_changing_the_address_removes_the_key(client, app):
    post(client, "/settings/model", {"preset": "openai", "base_url": "https://gateway.example/v1"})
    assert app.home.secret("api_key:openai") == ""
    post(client, "/settings/model", {"preset": "openai", "base_url": "https://gateway.example/v1", "api_key": "new"})
    assert app.home.secret("api_key:openai") == "new"
    post(client, "/settings/gmail", {"address": "sam@mail.example", "app_password": "abcd"})
    post(client, "/settings/gmail", {"address": "sam@mail.example", "host": "imap.other.example"})
    assert app.home.secret("gmail_app_password") == ""


def test_a_key_saved_for_one_address_never_follows_to_another(client, app):
    custom = {"preset": "custom", "model": "m"}
    post(client, "/settings/model", {**custom, "base_url": "https://a.example/v1", "api_key": "key-for-a"})
    post(client, "/settings/model", {"preset": "openai"})
    post(client, "/settings/model", {**custom, "base_url": "https://b.example/v1"})
    assert app.home.secret("api_key:custom") == ""


def test_model_test_button(client):
    assert "Connected to gpt-6-luna" in post(client, "/settings/model", {"preset": "openai", "action": "test"}).text


def test_letter_settings_are_saved(client, app):
    post(client, "/settings/letter", {
        "facts": "- One fact.\r\nTwo fact.\r\n\r\nThree fact.", "signature": "Sam\r\nRivera",
        "max_words": "150", "asks_sentences": "2", "subject": "{role}",
    })
    letter = app.settings().letter
    assert letter.facts == ["One fact.", "Two fact.", "Three fact."]
    assert letter.signature == "Sam\nRivera" and letter.max_words == 150
    assert post(client, "/settings/letter", {"max_words": "9999"}).status_code == 400


def test_suggested_facts_are_used_only_when_ticked(client, app):
    before = app.settings().letter.facts
    page = post(client, "/settings/facts/suggest")
    assert "Add the ticked facts" in page.text and app.settings().letter.facts == before
    post(client, "/settings/facts/add", {"use": ["1"], "fact": ["Not this.", "This new fact."]})
    assert app.settings().letter.facts == [*before, "This new fact."]


def test_preferences(client, app):
    form = {"preferred": "Remote, Berlin ,", "years_experience": "", "aliases": "blr = bangalore"}
    post(client, "/settings/preferences", form)
    prefs = app.settings().preferences
    assert prefs.preferred == ["Remote", "Berlin"] and prefs.aliases == {"blr": "bangalore"}


def _active(page):
    import re

    return re.findall(r'class="card pane active" id="(\w+)"', page)


def test_settings_show_one_section_at_a_time(client):
    assert _active(client.get("/settings?tab=gmail").text) == ["gmail"]
    assert _active(client.get("/settings?tab=model").text) == ["model"]


def test_settings_open_on_the_first_step_still_to_do(client):
    # the test setup has a model, a resume and facts, but no preferred places yet
    assert _active(client.get("/settings").text) == ["preferences"]
    assert _active(client.get("/settings?tab=nonsense").text) == ["preferences"]


def test_saving_a_section_brings_you_back_to_it(client):
    for path, data, tab in (
        ("/settings/letter", {"facts": "One.\nTwo.\nThree."}, "facts"),
        ("/settings/preferences", {"preferred": "Remote"}, "preferences"),
        ("/settings/gmail", {"address": "sam@mail.example"}, "gmail"),
    ):
        location = post(client, path, data, follow_redirects=False).headers["location"]
        assert f"tab={tab}" in location


def test_every_section_has_a_tab_and_back_next_links(client):
    page = client.get("/settings").text
    for key in ("model", "resume", "facts", "preferences", "gmail", "data"):
        assert f'data-tab="{key}"' in page and f'id="{key}"' in page
    assert page.count('class="pane-nav"') == 6


def test_delete_all_removes_the_folder_when_it_is_empty_and_the_app_keeps_working(client, app):
    post(client, "/data/delete", {"confirm": "DELETE"})
    assert not app.home.root.joinpath("resume.txt").exists()
    assert client.get("/jobs").status_code == 200  # the database is made again
    assert client.get("/settings").status_code == 200


def test_delete_all_needs_the_word_and_removes_only_our_files(client, app):
    (app.home.root / "mine.txt").write_text("not jobdraft's")
    assert post(client, "/data/delete", {"confirm": "delete"}).status_code == 400
    assert app.home.settings_path.exists()
    post(client, "/data/delete", {"confirm": "DELETE"})
    assert (app.home.root / "mine.txt").exists()
    assert not app.home.secrets_path.exists() and not list(app.home.root.glob("resume.*"))
    assert client.get("/jobs").status_code == 200


# -- server mode ---------------------------------------------------------------

@pytest.fixture
def server(app):
    app.home.set_secret("password_hash", security.hash_password("right horse"))
    return TestClient(create_app(app, server_mode=True), base_url=BASE)


@pytest.mark.parametrize("path", ["/", "/new", "/jobs", "/settings"])
def test_server_mode_requires_sign_in(server, path):
    response = server.get(path, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_server_mode_blocks_changes_without_sign_in(server, app):
    response = post(server, "/data/delete", {"confirm": "DELETE"}, follow_redirects=False)
    assert response.headers["location"] == "/login" and app.home.settings_path.exists()


def test_sign_in_and_out(server):
    assert post(server, "/login", {"password": "wrong"}).status_code == 401
    response = post(server, "/login", {"password": "right horse"}, follow_redirects=False)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert server.get("/settings", follow_redirects=False).status_code == 200
    post(server, "/logout")
    assert server.get("/settings", follow_redirects=False).status_code == 303


def test_a_new_password_ends_old_sessions(server, app):
    post(server, "/login", {"password": "right horse"})
    app.home.set_secret("password_hash", security.hash_password("another"))
    assert server.get("/settings", follow_redirects=False).status_code == 303


def test_the_sign_in_pages_token_does_not_work_after_signing_in(server):
    outsider = server.app.state.guard.csrf_token("")
    post(server, "/login", {"password": "right horse"})
    response = server.post("/data/delete", data={"csrf": outsider, "confirm": "DELETE"})
    assert response.status_code == 403


def test_guessing_is_limited(server):
    for _ in range(5):
        post(server, "/login", {"password": "wrong"})
    assert post(server, "/login", {"password": "right horse"}).status_code == 429


def test_deleting_all_data_keeps_a_server_locked(server, app):
    post(server, "/login", {"password": "right horse"})
    post(server, "/data/delete", {"confirm": "DELETE"})
    stored = json.loads(app.home.secrets_path.read_text())
    assert list(stored) == ["password_hash"]
