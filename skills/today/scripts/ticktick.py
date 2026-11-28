#!/usr/bin/env python3
"""Two-way sync between the open boxes in wiki/daily/ and a TickTick list.

    python3 skills/today/scripts/ticktick.py auth   # once: OAuth in the browser, saves the token
    python3 skills/today/scripts/ticktick.py sync   # reconcile wiki <-> TickTick, print what moved

The daily notes stay the single source of truth. TickTick is a view on them that can
tick: a task completed (or deleted) in TickTick becomes `- [x]` in its note, a box
checked in the wiki completes its task, a new `- [ ]` becomes a task, and a box whose
text drifted (a ` · re-raised` appended) gets its task retitled. Each task is tagged
with the people and topics its line links ([[Dana Fischer]] → #dana-fischer, [[topics/warehouse-rollout]] → #warehouse-rollout).

Which task mirrors which box lives in wiki/.ticktick.json, shared by both writers.
A box is found again by its text, and by the closest text in the same note when the
line was edited since. This script never touches git: the calling flow pulls before
and commits + pushes after (CLAUDE.md).

Token: $TICKTICK_TOKEN, else ~/.config/organizer/ticktick-token, else none — the cloud
routine holds it as a network secret (Bearer, host api.ticktick.com) that its proxy adds.
`auth` needs $TICKTICK_CLIENT_ID and $TICKTICK_CLIENT_SECRET from an app registered at
https://developer.ticktick.com/manage with redirect URI http://127.0.0.1:8642/callback.
Standard library only. Any API error stops the run with a non-zero exit.
"""
import base64
import difflib
import functools
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WIKI = ROOT / "wiki"
DAILY = WIKI / "daily"
STATE = WIKI / ".ticktick.json"
TOKEN_FILE = Path.home() / ".config" / "organizer" / "ticktick-token"

API = "https://api.ticktick.com/open/v1"
AUTHORIZE = "https://ticktick.com/oauth/authorize"
TOKEN_URL = "https://ticktick.com/oauth/token"
SCOPE = "tasks:read tasks:write"
REDIRECT = "http://127.0.0.1:8642/callback"
PROJECT_NAME = "Organizer"
DONE = 2  # TickTick task status: 0 open, 2 completed
SAME_BOX = 0.6  # min text similarity for an edited line to still be the same box

NOTE = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")
BOX = re.compile(r"^- \[( |x)\] (.*)$")


# --- TickTick ---------------------------------------------------------------

def token():
    """The local token, or "" when a proxy (cloud network secret) adds it on the way out."""
    return os.environ.get("TICKTICK_TOKEN") or (TOKEN_FILE.read_text().strip() if TOKEN_FILE.exists() else "")


def call(method, path, body=None, missing_ok=False):
    """One API call. Returns parsed JSON (None for an empty body, or for 404 when missing_ok)."""
    req = urllib.request.Request(API + path, method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {t}"} if (t := token()) else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404 and missing_ok:
            return None
        if e.code == 401:
            sys.exit("ticktick: no token or token rejected (expired?) — run `ticktick.py auth`, "
                     "and in the cloud update the api.ticktick.com network secret")
        sys.exit(f"ticktick: {method} {path} → HTTP {e.code} {e.read()[:300]!r}")
    return json.loads(raw) if raw.strip() else None


def project_id(state):
    """The id of the Organizer list, created on first run."""
    if state.get("project"):
        return state["project"]
    found = [p["id"] for p in call("GET", "/project") if p.get("name") == PROJECT_NAME]
    state["project"] = found[0] if found else call("POST", "/project", {"name": PROJECT_NAME, "kind": "TASK"})["id"]
    return state["project"]


# --- wiki -------------------------------------------------------------------

def read_boxes():
    """{file: [lines]} for every daily note, plus every box as (file, line_no, checked, text)."""
    notes, boxes = {}, []
    for path in sorted(DAILY.glob("*.md")):
        if not NOTE.match(path.name):
            continue
        lines = path.read_text().split("\n")
        notes[path.name] = lines
        for n, line in enumerate(lines):
            m = BOX.match(line)
            if m:
                boxes.append((path.name, n, m[1] == "x", m[2]))
    return notes, boxes


def match_boxes(boxes, tasks):
    """{task id: box or None}. Exact text in the task's note claims first, then the most
    similar unclaimed box there — so an edited line never steals an unedited one's box."""
    found, claimed = {}, set()
    for tid, rec in tasks.items():
        exact = [b for b in boxes if b[0] == rec["file"] and b[3] == rec["text"] and b[:2] not in claimed]
        if exact:
            found[tid] = exact[0]
            claimed.add(exact[0][:2])
    for tid, rec in tasks.items():
        if tid in found:
            continue
        pool = [b for b in boxes if b[0] == rec["file"] and b[:2] not in claimed]
        score, box = max(((difflib.SequenceMatcher(None, rec["text"], b[3]).ratio(), b) for b in pool),
                         default=(0, None), key=lambda s: s[0])
        found[tid] = box if score >= SAME_BOX else None
        if found[tid]:
            claimed.add(box[:2])
    return found


def plain(text):
    """Wiki markup → readable text: [[topics/x]] → x, [[Name]] → Name, `code` → code."""
    text = re.sub(r"\[\[(?:topics/)?([^\]]+)\]\]", r"\1", text)
    return text.replace("`", "")


def tags(text):
    """One tag per linked person and topic: [[Dana Fischer]] → dana-fischer, [[topics/warehouse-rollout]] → warehouse-rollout."""
    links = re.findall(r"\[\[(?:topics/)?([^\]]+)\]\]", text)
    return sorted({re.sub(r"[^\w]+", "-", l.lower()).strip("-") for l in links if not NOTE.match(l + ".md")})


@functools.cache
def wiki_repo():
    """owner/name of the wiki's GitHub origin, or None."""
    try:
        origin = subprocess.run(["git", "-C", str(WIKI), "remote", "get-url", "origin"],
                                capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", origin)
    return m and m[1]


def task_fields(file, text):
    """Title is the action itself (before ` — `); content keeps the whole line and its source links;
    tags name the people and topics it links."""
    title = re.sub(r" · re-raised \d{4}-\d{2}-\d{2}", "", plain(text.split(" — ", 1)[0]))[:200]
    repo = wiki_repo()
    url = repo and f"https://github.com/{repo}/blob/main/daily/{file}"
    content = plain(text) + f"\n\nRaised {file[:-3]}" + (f" · {url}" if url else "")
    return {"title": title, "content": content, "tags": tags(text)}


def drift(task, want):
    """The update that brings an open task in line with its box, or None. Tags added by hand are kept."""
    have = set(task.get("tags") or [])
    if task.get("title") == want["title"] and task.get("content") == want["content"] and have >= set(want["tags"]):
        return None
    return {**want, "tags": sorted(have | set(want["tags"]))}


# --- sync -------------------------------------------------------------------

def sync():
    """Reconcile. Postcondition: every open box has exactly one open task and vice versa."""
    if not DAILY.is_dir():
        sys.exit(f"ticktick: {DAILY} missing — is the wiki checked out?")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    tasks = state.setdefault("tasks", {})  # task id → {"file", "text"} as last synced
    pid = project_id(state)
    data = call("GET", f"/project/{pid}/data")
    open_tasks = {t["id"]: t for t in data.get("tasks", []) if t.get("status", 0) != DONE}
    open_ids = open_tasks.keys()
    notes, boxes = read_boxes()
    dirty, today = set(), date.today().isoformat()
    moved = {"done in TickTick → ticked": [], "ticked in wiki → completed": [], "created": [], "updated": [],
             "gone from wiki → completed": []}

    def tick(box, suffix=""):
        file, n, _, text = box
        notes[file][n] = f"- [x] {text}{suffix}"
        dirty.add(file)

    try:
        found = match_boxes(boxes, tasks)
        claimed = {b[:2] for b in found.values() if b}
        for tid, rec in list(tasks.items()):
            box = found[tid]
            if box is None:  # line deleted or merged away (/lint): retire its task
                if tid in open_ids:
                    call("POST", f"/project/{pid}/task/{tid}/complete")
                moved["gone from wiki → completed"].append(rec["text"])
                del tasks[tid]
                continue
            file, _, checked, text = box
            if checked:
                if tid in open_ids:
                    call("POST", f"/project/{pid}/task/{tid}/complete")
                    moved["ticked in wiki → completed"].append(text)
                del tasks[tid]
            elif tid not in open_ids:
                task = call("GET", f"/project/{pid}/task/{tid}", missing_ok=True)
                tick(box, "" if task and task.get("status") == DONE else f" · dropped in TickTick {today}")
                moved["done in TickTick → ticked"].append(text)
                del tasks[tid]
            elif fix := drift(open_tasks[tid], task_fields(file, text)):  # line edited, or task edited in TickTick
                call("POST", f"/task/{tid}", {"id": tid, "projectId": pid, **fix})
                rec["text"] = text
                moved["updated"].append(text)

        for file, n, checked, text in boxes:
            if checked or (file, n) in claimed:
                continue
            task = call("POST", "/task", {"projectId": pid, **task_fields(file, text)})
            tasks[task["id"]] = {"file": file, "text": text}
            moved["created"].append(text)
    finally:  # keep what already happened, so a crash mid-run never duplicates tasks
        for file in dirty:
            (DAILY / file).write_text("\n".join(notes[file]))
        STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n")

    print(f"ticktick: {len(tasks)} open" + "".join(f" · {len(v)} {k}" for k, v in moved.items() if v))
    for k, v in moved.items():
        for text in v:
            print(f"  {k}: {text[:120]}")


# --- auth -------------------------------------------------------------------

def auth():
    cid, secret = os.environ.get("TICKTICK_CLIENT_ID"), os.environ.get("TICKTICK_CLIENT_SECRET")
    if not (cid and secret):
        sys.exit("ticktick: set TICKTICK_CLIENT_ID and TICKTICK_CLIENT_SECRET (app at https://developer.ticktick.com/manage, "
                 f"redirect URI {REDIRECT})")
    nonce = secrets.token_urlsafe(16)
    got = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ok = q.get("state") == [nonce] and "code" in q
            if ok:
                got["code"] = q["code"][0]
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"TickTick connected - close this tab." if ok else b"Bad callback.")

    server = HTTPServer(("127.0.0.1", 8642), Callback)
    url = AUTHORIZE + "?" + urllib.parse.urlencode({"scope": SCOPE, "client_id": cid, "state": nonce,
                                                    "redirect_uri": REDIRECT, "response_type": "code"})
    print(f"Opening {url}")
    webbrowser.open(url)
    while "code" not in got:
        server.handle_request()

    basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    req = urllib.request.Request(TOKEN_URL, method="POST",
                                 data=urllib.parse.urlencode({"code": got["code"], "grant_type": "authorization_code",
                                                              "scope": SCOPE, "redirect_uri": REDIRECT}).encode(),
                                 headers={"Authorization": f"Basic {basic}",
                                          "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        tok = json.loads(r.read())["access_token"]
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(tok)
    TOKEN_FILE.chmod(0o600)
    print(f"Saved token to {TOKEN_FILE}. For the cloud routine, add it as a network secret (Bearer, host api.ticktick.com).")


if __name__ == "__main__":
    {"auth": auth, "sync": sync}.get(sys.argv[1] if len(sys.argv) == 2 else "", lambda: sys.exit(__doc__))()
