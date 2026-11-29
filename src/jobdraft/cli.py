"""The `jobdraft` command."""

from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

from . import __version__, export, mail, security
from .constants import MIN_FACTS
from .flow import App, FlowError
from .settings import Home, SettingsError

DEFAULT_PORT = 8420


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "on")


def _port_taken(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    target = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    with socket.socket(family) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((target, port)) == 0


def _is_jobdraft(url: str) -> bool:
    import httpx

    try:
        reply = httpx.get(f"{url}/health", timeout=2, trust_env=False)
        return reply.json() == {"status": "ok"} and "frame-ancestors" in reply.headers.get(
            "content-security-policy", ""
        )
    except (httpx.HTTPError, ValueError):
        return False


def set_new_password(home: Home) -> str:
    password = security.new_password()
    home.set_secret("password_hash", security.hash_password(password))
    return password


def run_server(
    app_core: App, host: str, port: int, *, server_mode: bool = False,
    allowed_hosts: list[str] | None = None, open_browser: bool = False, demo: bool = False,
) -> int:
    import uvicorn

    from .web.app import create_app

    shown = "localhost" if host in ("127.0.0.1", "0.0.0.0", "::", "::1") else host
    url = f"http://{shown}:{port}"
    if _port_taken(host, port):
        if open_browser and _is_jobdraft(url):
            print(f"jobdraft is already running at {url}")
            webbrowser.open(url)
            return 0
        print(f"Port {port} is in use by another program. Choose another with --port.", file=sys.stderr)
        return 2

    # Anything reachable from another machine needs a password.
    server_mode = server_mode or not security.is_loopback(host)
    if server_mode and not app_core.home.secret("password_hash"):
        password = set_new_password(app_core.home)
        print(f"\n  Sign-in password (shown only now): {password}\n", flush=True)

    allowed = list(allowed_hosts or [])
    if host not in ("0.0.0.0", "::"):
        allowed.append(host.strip("[]"))
    web = create_app(app_core, server_mode=server_mode, allowed_hosts=allowed, demo=demo)
    print(f"jobdraft {__version__} on {url}   (Ctrl+C stops it)")
    if server_mode:
        print(f"From your own computer: ssh -L {port}:127.0.0.1:{port} user@your-server, then open http://localhost:{port}")
    if open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(web, host=host, port=port, access_log=False, log_level="warning", proxy_headers=False)
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    return run_server(App(Home(args.home)), "127.0.0.1", args.port, open_browser=not args.no_browser)


def cmd_serve(args: argparse.Namespace) -> int:
    extra = [*args.allow_host, *os.getenv("JOBDRAFT_ALLOWED_HOSTS", "").split(",")]
    return run_server(
        App(Home(args.home)), args.host, args.port,
        server_mode=args.server or _env_flag("JOBDRAFT_SERVER"), allowed_hosts=extra,
    )


def cmd_demo(args: argparse.Namespace) -> int:
    from . import demo

    # A throwaway folder: the demo can never touch your real data.
    with tempfile.TemporaryDirectory(prefix="jobdraft-demo-") as folder:
        app_core = demo.seed(Home(folder))
        return run_server(
            app_core, "127.0.0.1", args.port, open_browser=not args.no_browser, demo=True
        )


def cmd_doctor(args: argparse.Namespace) -> int:
    home = Home(args.home)
    app_core = App(home)
    settings = app_core.settings()
    problems = 0

    def report(ok: bool, text: str) -> None:
        nonlocal problems
        problems += not ok
        print(f"  {'ok  ' if ok else 'FIX '} {text}")

    print(f"jobdraft {__version__}   data folder: {home.root}")
    try:
        report(True, app_core.test_model())
    except FlowError as exc:
        report(False, f"model: {exc}")
    report(home.resume_path(settings) is not None, "resume uploaded")
    report(len(settings.letter.facts) >= MIN_FACTS, f"{len(settings.letter.facts)} facts approved (need {MIN_FACTS})")
    password = home.gmail_password(settings.gmail)
    if settings.gmail.address and password:
        try:
            folder = mail.GmailDrafts(
                settings.gmail.address, password, settings.gmail.host, settings.gmail.port
            ).check()
            report(True, f"Gmail sign-in works; drafts folder: {folder}")
        except mail.MailError as exc:
            report(False, f"Gmail: {exc}")
    else:
        print("  --   Gmail not set up (optional)")
    return 1 if problems else 0


def cmd_export(args: argparse.Namespace) -> int:
    target = Path(args.output)
    if target.exists():
        print(f"{target} already exists. Choose another name with -o.", file=sys.stderr)
        return 2
    target.write_bytes(export.export_zip(Home(args.home)))
    print(f"Wrote {target}. It holds personal data; keys and passwords are not in it.")
    return 0


def cmd_password(args: argparse.Namespace) -> int:
    home = Home(args.home)
    if args.if_missing and home.secret("password_hash"):
        print("A sign-in password is already set. Run `jobdraft password` to replace it.")
        return 0
    password = set_new_password(home)
    print(f"New sign-in password (shown only now): {password}")
    return 0


def cmd_modal(args: argparse.Namespace) -> int:
    from . import modal_setup

    return modal_setup.run(Home(args.home))


def cmd_uninstall(args: argparse.Namespace) -> int:
    from . import uninstall

    return uninstall.run(Home(args.home), delete_data=args.delete_data)


def build_parser() -> argparse.ArgumentParser:
    port = int(os.getenv("JOBDRAFT_PORT") or DEFAULT_PORT)
    parser = argparse.ArgumentParser(
        prog="jobdraft", description="Paste a job. Get an honest draft in Gmail. You press Send."
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--home", help="data folder (default: ~/.jobdraft, or JOBDRAFT_HOME)")
    parser.add_argument("--port", type=int, default=port, help=f"default {DEFAULT_PORT}")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.set_defaults(func=cmd_start)
    sub = parser.add_subparsers(metavar="command")

    def command(name: str, func, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text)
        p.set_defaults(func=func)
        return p

    serve = command("serve", cmd_serve, "run without opening a browser, for servers")
    serve.add_argument("--host", default=os.getenv("JOBDRAFT_HOST") or "127.0.0.1")
    serve.add_argument("--port", type=int, default=argparse.SUPPRESS)
    serve.add_argument("--server", action="store_true", help="require a password")
    serve.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                       help="also answer to this host name (repeatable)")

    demo = command("demo", cmd_demo, "try it with sample data: no key, no network")
    demo.add_argument("--port", type=int, default=argparse.SUPPRESS)
    demo.add_argument("--no-browser", action="store_true", default=argparse.SUPPRESS)

    command("doctor", cmd_doctor, "check the settings, the model and Gmail")
    out = command("export", cmd_export, "save your data to a zip file")
    out.add_argument("-o", "--output", default="jobdraft-export.zip")
    password = command("password", cmd_password, "set a new sign-in password for server mode")
    password.add_argument("--if-missing", action="store_true", help="only if none is set yet")
    modal = command("modal", cmd_modal, "set up your own model on Modal")
    modal.add_argument("action", choices=["setup"])
    remove = command("uninstall", cmd_uninstall, "remove the shortcut or service")
    remove.add_argument("--delete-data", action="store_true", help="also delete your data")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    try:
        return int(args.func(args))
    except SettingsError as exc:
        print(exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
