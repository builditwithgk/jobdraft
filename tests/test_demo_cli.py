import socket
import subprocess

import pytest
from fastapi.testclient import TestClient

from jobdraft import cli, db, demo, modal_setup, uninstall
from jobdraft.flow import App, FlowError
from jobdraft.settings import Home
from jobdraft.web.app import create_app


def test_demo_runs_the_real_flow_without_network(home, monkeypatch):
    def no_network(*_args, **_kwargs):
        raise AssertionError("the demo must not open a connection")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    app = demo.seed(home)
    with db.session(app.home.db_path) as conn:
        jobs = db.list_jobs(conn)
        draft = db.latest_draft(conn, min(j["id"] for j in jobs))
    assert sorted(round(j["composite"]) for j in jobs) == [27, 78, 93]
    assert "Hi Priya," in draft["body"] and draft["notes"] == []
    with pytest.raises(FlowError, match="Sample-data mode"):
        app.add_job("Something that is not one of the samples, but long enough to be read.")


def test_demo_refuses_real_connections(home):
    client = TestClient(create_app(demo.seed(home), demo=True), base_url="http://localhost")
    token = client.app.state.guard.csrf_token()
    for path in ("/settings/gmail", "/settings/model"):
        assert client.post(path, data={"csrf": token, "preset": "openai"}).status_code == 400
    response = client.post("/drafts/1", data={"csrf": token, "subject": "s", "body": "b", "action": "gmail"})
    assert response.status_code == 400


@pytest.fixture
def served(monkeypatch):
    calls = []
    monkeypatch.setattr("uvicorn.run", lambda app, **kwargs: calls.append((app, kwargs)))
    monkeypatch.setattr(cli, "_port_taken", lambda *_: False)
    return calls


def test_listening_beyond_this_computer_always_needs_a_password(served, tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "serve", "--host", "0.0.0.0"]) == 0
    web, kwargs = served[0]
    assert kwargs["host"] == "0.0.0.0" and Home(tmp_path).secret("password_hash")
    assert "shown only now" in capsys.readouterr().out
    client = TestClient(web, base_url="http://localhost")
    assert client.get("/settings", follow_redirects=False).headers["location"] == "/login"


def test_local_start_needs_no_password(served, tmp_path):
    assert cli.main(["--home", str(tmp_path), "--no-browser"]) == 0
    assert served[0][1]["host"] == "127.0.0.1" and not Home(tmp_path).secret("password_hash")


def test_extra_host_names(served, tmp_path, monkeypatch):
    monkeypatch.setenv("JOBDRAFT_ALLOWED_HOSTS", "jobs.example")
    cli.main(["--home", str(tmp_path), "serve", "--allow-host", "other.example"])
    client = TestClient(served[0][0], base_url="http://localhost")
    for host in ("jobs.example", "other.example", "localhost"):
        assert client.get("/health", headers={"host": host}).status_code == 200


def test_ports_can_be_given_before_or_after_the_command():
    parser = cli.build_parser()
    assert parser.parse_args(["--port", "9000", "serve"]).port == 9000
    assert parser.parse_args(["serve", "--port", "9001"]).port == 9001
    assert parser.parse_args(["demo", "--no-browser"]).no_browser is True
    assert parser.parse_args(["--no-browser", "demo"]).no_browser is True


def test_installer_password_is_set_once(tmp_path):
    args = ["--home", str(tmp_path), "password", "--if-missing"]
    cli.main(args)
    first = Home(tmp_path).secret("password_hash")
    cli.main(args)
    assert first and Home(tmp_path).secret("password_hash") == first


def test_export_does_not_overwrite(tmp_path):
    demo.seed(Home(tmp_path / "h"))
    target = tmp_path / "out.zip"
    args = ["--home", str(tmp_path / "h"), "export", "-o", str(target)]
    assert cli.main(args) == 0 and target.stat().st_size > 0
    assert cli.main(args) == 2


def test_doctor_reports_what_is_missing(tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "doctor"]) == 1
    assert "notice" in capsys.readouterr().out  # nothing is tried before the notice is accepted


def test_modal_setup_points_the_app_at_the_new_server(home, monkeypatch):
    monkeypatch.setattr(modal_setup, "_modal_command", lambda: ["modal"])
    commands = []

    def execute(command, **kwargs):
        commands.append(command)
        out = "Created https://sam--jobdraft-llm-server.us-east.modal.direct" if "deploy" in command else ""
        return subprocess.CompletedProcess(command, 0, out, "")

    assert modal_setup.run(home, ask=lambda _: "yes", execute=execute) == 0
    settings = home.load()
    assert settings.model.preset == "modal"
    assert settings.model.base_url == "https://sam--jobdraft-llm-server.us-east.modal.direct/v1"
    assert [c[1] for c in commands] == ["setup", "secret", "run", "deploy"]
    key = home.api_key("modal", settings.model.base_url)
    assert key and f"VLLM_API_KEY={key}" in commands[1]


def test_modal_setup_does_nothing_without_a_yes(home, monkeypatch):
    monkeypatch.setattr(modal_setup, "_modal_command", lambda: ["modal"])
    assert modal_setup.run(home, ask=lambda _: "", execute=lambda *a, **k: pytest.fail("ran")) == 1


def test_uninstall_keeps_data_unless_asked(home, monkeypatch, tmp_path):
    monkeypatch.setattr(uninstall.Path, "home", lambda: tmp_path / "user")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    App(home)
    uninstall.run(home, execute=lambda *a, **k: None)
    assert home.db_path.exists()
    uninstall.run(home, delete_data=True, execute=lambda *a, **k: None)
    assert not home.db_path.exists()
    assert not home.root.exists()  # nothing is left behind
