import subprocess
import sys
from pathlib import Path


def windows_notifier(message: str) -> None:
    if sys.platform != "win32":
        return
    script = Path(__file__).resolve().parents[3] / "scripts" / "notify-season-failure.ps1"
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(script),
            "-Message",
            message[:400],
        ],
        check=True,
        timeout=15,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
