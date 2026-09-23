#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Serve a folder on the loopback interface, wait for one valid POST, write it to a file, exit.

Usage:
    serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200

Behaviour:
    - binds 127.0.0.1 on the first free port at or above 8000
    - prints http://127.0.0.1:<port>/<page> on stdout (the only line on stdout) and opens it in the default browser
    - serves only files under <folder>; directory listings are refused
    - the first POST to <post> whose JSON body passes validation is written to <folder>/<out>, answered 200, and the server exits 0
    - an invalid POST is answered 400 with {"error": "<reason>"} and the server keeps waiting
    - no valid POST within <timeout> seconds: exit 2

Validation and write by endpoint (this script is shared by quiz-me and anki-cards, byte for byte):
    /results  body.slug equals the folder name; body.answers holds exactly one entry per question id of questions.json;
              <out> is unchanged since this server started, so of two servers for one folder the first valid POST
              wins; the body is written as is
    /approve  body.deck is a non-empty string; body.cards is a list of objects with distinct string ids, none already
              in <out>; <out> is rewritten with its cards unchanged, the posted cards appended with approved: true,
              and deck set to body.deck, so the first approval of an id wins
    other     body is a JSON object, written as is

Exit codes: 0 valid POST written; 1 bad arguments; 2 timeout.
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import sys
import threading
import time
import webbrowser
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIRST_PORT = 8000
LAST_PORT = 8999


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def validate_results(body: dict, folder: Path) -> str | None:
    if body.get("slug") != folder.name:
        return f"slug must equal '{folder.name}'"
    answers = body.get("answers")
    if not isinstance(answers, list):
        return "answers must be a list"
    questions_path = folder / "questions.json"
    try:
        questions = json.loads(questions_path.read_text(encoding="utf-8")).get("questions", [])
    except (OSError, ValueError):
        return "questions.json is missing or invalid on the server side"
    expected = [q.get("id") for q in questions]
    got = [a.get("id") if isinstance(a, dict) else None for a in answers]
    if len(got) != len(set(got)):
        return "answers holds a duplicate id"
    if set(got) != set(expected):
        missing = sorted(set(expected) - set(got))
        extra = sorted(str(x) for x in set(got) - set(expected))
        return f"answers must hold exactly one entry per question id (missing: {missing}, unknown: {extra})"
    return None


def approved_file(out_path: Path) -> dict:
    if not out_path.is_file():
        return {"slug": out_path.parent.name, "cards": []}
    data = json.loads(out_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("cards", []), list):
        raise ValueError(f"{out_path.name} must be an object with a cards list")
    return data


def validate_approve(body: dict, out_path: Path) -> str | None:
    deck = body.get("deck")
    if not isinstance(deck, str) or not deck.strip():
        return "deck must be a non-empty string"
    cards = body.get("cards")
    if not isinstance(cards, list) or not all(isinstance(c, dict) and isinstance(c.get("id"), str) for c in cards):
        return "cards must be a list of objects with a string id"
    ids = [c["id"] for c in cards]
    if len(ids) != len(set(ids)):
        return "cards holds a duplicate id"
    try:
        existing = approved_file(out_path)
    except (OSError, ValueError):
        return f"{out_path.name} is missing or invalid on the server side"
    taken = sorted(set(ids) & {str(c.get("id")) for c in existing.get("cards", []) if isinstance(c, dict)})
    if taken:
        return f"already approved in {out_path.name}: {', '.join(taken)}"
    return None


def merge_approved(body: dict, out_path: Path) -> dict:
    existing = approved_file(out_path)
    merged = {
        "slug": existing.get("slug") or out_path.parent.name,
        "deck": body["deck"],
        "cards": existing.get("cards", []) + [dict(card, approved=True) for card in body["cards"]],
    }
    merged.update({key: value for key, value in existing.items() if key not in merged})
    return merged


def file_signature(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return (stat.st_mtime_ns, stat.st_size)


def validate(body, post_path: str, folder: Path, out_path: Path, out_at_start: tuple[int, int] | None) -> str | None:
    if not isinstance(body, dict):
        return "body must be a JSON object"
    if post_path == "/results":
        reason = validate_results(body, folder)
        if reason is None and file_signature(out_path) != out_at_start:
            reason = f"{out_path.name} was written by another server after this one started; the first valid POST wins"
        return reason
    if post_path == "/approve":
        return validate_approve(body, out_path)
    return None


class Handler(SimpleHTTPRequestHandler):
    server_version = "serve_and_wait/1.0"

    def __init__(self, *args, config, done: threading.Event, **kwargs):
        self.config = config
        self.done = done
        super().__init__(*args, directory=str(config.dir), **kwargs)

    def log_message(self, format, *args):  # noqa: A002 - signature fixed by the base class
        log("%s %s" % (self.command, format % args))

    def send_json(self, status: HTTPStatus, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

    def do_GET(self):
        if self.path.split("?", 1)[0] in ("", "/"):
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/" + self.config.page)
            self.end_headers()
            return
        if os.path.isdir(self.translate_path(self.path)):
            self.send_error(HTTPStatus.NOT_FOUND, "Directory listing refused")
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        if self.path.split("?", 1)[0] != self.config.post:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": f"POST only on {self.config.post}"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "body is not valid JSON"})
            return
        out_path = self.config.dir / self.config.out
        reason = validate(body, self.config.post, self.config.dir, out_path, self.config.out_at_start)
        if reason:
            log(f"rejected POST {self.config.post}: {reason}")
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": reason})
            return
        if self.done.is_set():
            self.send_json(HTTPStatus.CONFLICT, {"error": "a valid POST was already received"})
            return
        data = merge_approved(body, out_path) if self.config.post == "/approve" else body
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log(f"wrote {out_path}")
        self.send_json(HTTPStatus.OK, {"ok": True, "file": str(out_path)})
        self.done.set()


def bind_server(handler) -> ThreadingHTTPServer:
    for port in range(FIRST_PORT, LAST_PORT + 1):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, errno.EACCES):
                continue
            raise
    log(f"no free port between {FIRST_PORT} and {LAST_PORT}")
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve a folder, wait for one valid POST, write it, exit.")
    parser.add_argument("--dir", required=True, help="folder to serve")
    parser.add_argument("--page", required=True, help="page to open, relative to --dir")
    parser.add_argument("--post", required=True, help="POST path to wait for, e.g. /results")
    parser.add_argument("--out", required=True, help="file to write inside --dir, e.g. results.json")
    parser.add_argument("--timeout", type=int, default=7200, help="seconds to wait (default 7200)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser (tests)")
    config = parser.parse_args()

    config.dir = Path(config.dir).expanduser().resolve()
    if not config.dir.is_dir():
        log(f"folder not found: {config.dir}")
        sys.exit(1)
    if not (config.dir / config.page).is_file():
        log(f"page not found: {config.dir / config.page}")
        sys.exit(1)
    if not config.post.startswith("/"):
        config.post = "/" + config.post
    if "/" in config.out or config.out in ("", ".", ".."):
        log("--out must be a file name inside --dir")
        sys.exit(1)

    config.out_at_start = file_signature(config.dir / config.out)
    done = threading.Event()
    server = bind_server(partial(Handler, config=config, done=done))
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/{config.page}"
    print(url, flush=True)

    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True)
    thread.start()
    if not config.no_browser:
        try:
            webbrowser.open(url)
        except Exception as exc:  # noqa: BLE001 - the URL is already printed; the browser is a convenience
            log(f"could not open the browser: {exc}")

    received = done.wait(timeout=config.timeout)
    time.sleep(0.2)
    server.shutdown()
    server.server_close()
    if received:
        sys.exit(0)
    log(f"timeout: no valid POST to {config.post} within {config.timeout} s")
    sys.exit(2)


if __name__ == "__main__":
    main()
