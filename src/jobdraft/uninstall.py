"""`jobdraft uninstall`: remove what the install scripts added."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import export
from .settings import Home


def shortcut_paths() -> list[Path]:
    home = Path.home()
    if sys.platform == "win32":
        roaming = Path(os.getenv("APPDATA") or home / "AppData" / "Roaming")
        return [roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "jobdraft.lnk"]
    if sys.platform == "darwin":
        return [home / "Applications" / "jobdraft.command"]
    return [home / ".local" / "share" / "applications" / "jobdraft.desktop"]


def run(home: Home, delete_data: bool = False, execute=subprocess.run) -> int:
    user_unit = Path.home() / ".config" / "systemd" / "user" / "jobdraft.service"
    if user_unit.exists():
        execute(["systemctl", "--user", "disable", "--now", "jobdraft"], check=False)
        user_unit.unlink()
        execute(["systemctl", "--user", "daemon-reload"], check=False)
        print("Removed the background service.")
    system_unit = Path("/etc/systemd/system/jobdraft.service")
    if system_unit.exists():
        print("A system service exists. Remove it with:\n"
              "  sudo systemctl disable --now jobdraft && sudo rm /etc/systemd/system/jobdraft.service")
    for path in shortcut_paths():
        if path.exists():
            path.unlink()
            print(f"Removed {path}")
    if delete_data:
        export.delete_all(home)
        print(f"Deleted your data in {home.root}")
    else:
        print(f"Your data is still in {home.root} (add --delete-data to remove it).")
    print("To remove the program itself, run:  uv tool uninstall jobdraft")
    return 0
