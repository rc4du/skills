"""AnkiConnect client (JSON over HTTP on http://127.0.0.1:8765, version 6) shared by the skills that write to Anki.

Not a command. Imported by the scripts of anki-cards and anki-english-vocab, which reach this folder
through the real path of their own file, so the skills must be symlinked, not copied.

Environment:
    ANKICONNECT_API_KEY  sent as "key" in every request when set
    ANKICONNECT_URL      endpoint override for tests (default http://127.0.0.1:8765)
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request

URL = os.environ.get("ANKICONNECT_URL") or "http://127.0.0.1:8765"
API_VERSION = 6
ADDON_CODE = "2055492159"
WAIT_SECONDS = 30


class AnkiDown(Exception):
    pass


class AnkiError(Exception):
    pass


def request(action: str, params: dict | None = None, timeout: float = 10.0):
    body: dict = {"action": action, "version": API_VERSION}
    if params:
        body["params"] = params
    key = os.environ.get("ANKICONNECT_API_KEY")
    if key:
        body["key"] = key
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise AnkiDown(str(exc)) from exc
    if not isinstance(payload, dict) or "result" not in payload:
        raise AnkiError(f"{action}: unexpected response {payload!r}")
    if payload.get("error"):
        raise AnkiError(f"{action}: {payload['error']}")
    return payload["result"]


def alive() -> bool:
    try:
        return request("version", timeout=2.0) == API_VERSION
    except AnkiDown:
        return False
    except AnkiError:
        return True  # answered with an error (for example a missing api key): the add-on is up


def install_steps(closing: str) -> str:
    return "\n".join(
        [
            f"AnkiConnect version {API_VERSION} did not answer on {URL} within {WAIT_SECONDS} s.",
            f"Install or update the AnkiConnect add-on, code {ADDON_CODE}:",
            "  1. Open Anki, then Tools > Add-ons > Get Add-ons...",
            f"  2. Paste {ADDON_CODE} and press OK.",
            "  3. Restart Anki and leave it open on your profile.",
            closing,
        ]
    )


# the collaborators are parameters so a caller can pass its own module globals, which its tests replace
def wait_until_up(closing: str, wait: float = WAIT_SECONDS, *, alive=alive, time=time, subprocess=subprocess, platform=platform) -> None:
    if alive():
        return
    if platform.system() == "Darwin":
        subprocess.run(["open", "-a", "Anki"], check=False)
    else:
        print("Open Anki by hand; automatic launch is macOS only.", flush=True)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        time.sleep(1)
        if alive():
            return
    print(install_steps(closing))
    sys.exit(1)


def check_permission(retry: str) -> None:
    try:
        result = request("requestPermission")
    except AnkiError as exc:
        sys.exit(str(exc))
    if not isinstance(result, dict):
        return
    if result.get("permission") == "denied":
        print(f"AnkiConnect denied this client. Click Yes in the Anki dialog, then run {retry}")
        sys.exit(1)
    # the add-on answers requireApikey (lower k); its README spells requireApiKey
    needs_key = result.get("requireApikey", result.get("requireApiKey"))
    if needs_key and not os.environ.get("ANKICONNECT_API_KEY"):
        print(f"AnkiConnect requires an API key. Export ANKICONNECT_API_KEY with the key from the add-on config, then run {retry}")
        sys.exit(1)
