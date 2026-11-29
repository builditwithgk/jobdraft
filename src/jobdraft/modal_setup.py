"""`jobdraft modal setup`: publish your own model server on Modal and point jobdraft at it."""

from __future__ import annotations

import re
import secrets
import shutil
import subprocess
from pathlib import Path

from .settings import Home

SCRIPT = Path(__file__).with_name("modal_server.py")
SECRET_NAME = "jobdraft-llm-key"
_URL = re.compile(r"https://[\w.-]+\.modal\.(?:direct|run)\b")

NOTICE = """\
This publishes a model server in your own Modal account.

  * Modal includes $30 of credit each month, but needs a payment card.
  * Use beyond the credit is charged. Set a budget at modal.com first.
  * The first run downloads about 32 GB into your Modal account.
  * Each use starts a large GPU, and it stays on for 3 minutes after the last request.
"""


def _modal_command() -> list[str] | None:
    if shutil.which("modal"):
        return ["modal"]
    uvx = shutil.which("uvx") or shutil.which("uvx", path=str(Path.home() / ".local" / "bin"))
    return [uvx, "modal"] if uvx else None


def run(home: Home, ask=input, execute=subprocess.run) -> int:
    modal = _modal_command()
    if modal is None:
        print("Install uv (https://docs.astral.sh/uv/) or the Modal tool, then run this again.")
        return 2
    print(NOTICE)
    if ask("Continue? Type yes: ").strip().lower() != "yes":
        print("Nothing was changed.")
        return 1

    def step(title: str, *arguments: str, capture: bool = False):
        print(f"\n== {title}")
        result = execute(
            [*modal, *arguments], text=True, encoding="utf-8", errors="replace",
            capture_output=capture,
        )
        if result.returncode != 0:
            if capture:
                print(result.stdout or "", result.stderr or "")
            raise RuntimeError(title)
        return result

    key = "jd-" + secrets.token_urlsafe(32)
    try:
        step("Sign in to Modal (a browser window opens)", "setup")
        step("Store a new server key", "secret", "create", SECRET_NAME, f"VLLM_API_KEY={key}", "--force")
        step("Download the model (once; this takes a while)", "run", f"{SCRIPT}::download_weights")
        deployed = step("Publish the server", "deploy", str(SCRIPT), capture=True)
    except RuntimeError as exc:
        print(f"\nStopped at: {exc}. Fix the message above and run the command again.")
        return 1

    output = f"{deployed.stdout}\n{deployed.stderr}"
    print(output)
    found = [u for u in _URL.findall(output) if not u.startswith("https://modal.")]
    settings = home.load()
    settings.model.preset = "modal"
    settings.model.model = ""
    settings.model.base_url = f"{found[-1]}/v1" if found else ""
    home.save(settings)
    # With no address found, keep the key; saving the address in Settings needs it re-entered.
    home.set_bound_secret("api_key:modal", key, settings.model.base_url)
    if found:
        print(f"Done. jobdraft now uses {settings.model.base_url}")
        return 0
    print("Published, but the address was not found in the output. In Settings, enter it\n"
          f"as the Server address, adding /v1 at the end, with this API key:\n  {key}")
    return 1
