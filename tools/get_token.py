#!/usr/bin/env python3
"""Get a YouTube refresh token. Run this once, on your own computer.

It cannot run in the cloud container: signing in needs a browser logged
into the channel's Google account, and the redirect comes back to
127.0.0.1 on the machine that opened it.

    python3 pipeline/youtube/get_token.py --client-secret ~/Downloads/client_secret_*.json

It prints the refresh token and nothing else is stored. Put that token
into the repository's GitHub Actions secrets, never into a file in the
repository and never into a chat message.

Standard library only, so there is nothing to install.
"""
import argparse
import http.server
import shutil
import subprocess
import json
import secrets
import socket
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
# youtube covers uploading AND editing a video after the fact. The narrower
# youtube.upload does not: it can put a video on the channel and then cannot
# change its visibility, which is a trap, because publishing privately first
# and flipping to public later is the normal way to work. yt-analytics gives
# the dashboard the channel's own figures.
SCOPES = [
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

PAGE = b"""<!doctype html><meta charset=utf-8><title>Done</title>
<body style="font:16px/1.6 system-ui;padding:3rem;max-width:30rem">
<h1 style="font-size:1.2rem">Signed in.</h1>
<p>Close this tab and go back to the terminal.</p>"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--client-secret", required=True,
                    help="the JSON downloaded from Google Cloud, OAuth client of type Desktop app")
    ap.add_argument("--github-repo", metavar="owner/name",
                    help="write the three values straight into that repository's "
                         "Actions secrets with gh, so they are never shown or copied")
    a = ap.parse_args()

    # Before the sign-in, not after. Checking once the browser dance is done
    # throws away a refresh token that cannot be fetched again without
    # repeating the whole flow, which is exactly what happened the first
    # time this ran on a machine without gh.
    if a.github_repo and not shutil.which("gh"):
        sys.exit("gh is not installed, so the secrets cannot be set for you.\n"
                 "Run again without --github-repo: the three values are then\n"
                 "printed for you to add by hand, and the sign-in is not wasted.")

    blob = json.loads(Path(a.client_secret).expanduser().read_text())
    conf = blob.get("installed") or blob.get("web")
    if not conf:
        sys.exit("that JSON has neither an 'installed' nor a 'web' client in it")
    cid, csec = conf["client_id"], conf["client_secret"]

    port = free_port()
    redirect = f"http://127.0.0.1:{port}/"
    state = secrets.token_urlsafe(16)
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(PAGE)

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()

    url = AUTH + "?" + urllib.parse.urlencode({
        "client_id": cid,
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",      # without this there is no refresh token
        "prompt": "consent",           # force one, even on a repeat sign-in
        "state": state,
    })
    print("\nSign in as the channel's Google account:\n")
    print(url + "\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    print("waiting for the redirect...")

    for _ in range(600):
        if got:
            break
        threading.Event().wait(0.5)
    if not got:
        sys.exit("timed out waiting for the browser")
    if got.get("state") != state:
        sys.exit("state did not match; start again")
    if "error" in got:
        sys.exit(f"Google refused: {got['error']}")

    body = urllib.parse.urlencode({
        "code": got["code"], "client_id": cid, "client_secret": csec,
        "redirect_uri": redirect, "grant_type": "authorization_code",
    }).encode()
    with urllib.request.urlopen(urllib.request.Request(TOKEN, body)) as r:
        tok = json.loads(r.read())

    rt = tok.get("refresh_token")
    if not rt:
        sys.exit("no refresh token came back. The app's publishing status is "
                 "probably still Testing, or consent was skipped.")

    secrets_out = {
        "YOUTUBE_CLIENT_ID": cid,
        "YOUTUBE_CLIENT_SECRET": csec,
        "YOUTUBE_REFRESH_TOKEN": rt,
    }

    if a.github_repo:
        # Piped to gh on stdin, so no value is printed, pasted, or left in
        # shell history. This is the path to prefer.
        for name, value in secrets_out.items():
            r = subprocess.run(["gh", "secret", "set", name,
                                "--repo", a.github_repo, "--body-file", "-"],
                               input=value, text=True)
            if r.returncode != 0:
                sys.exit(f"gh could not set {name}")
            print(f"  set {name}")
        print(f"\nAll three are in {a.github_repo}. Nothing was printed and "
              f"nothing was written to disk.")
        return

    print("\n" + "=" * 62)
    print("Put these three into the repository's GitHub Actions secrets")
    print("(Settings -> Secrets and variables -> Actions -> New secret).")
    print("Do not paste them into a chat and do not commit them.")
    print("=" * 62)
    for name, value in secrets_out.items():
        print(f"\n{name}\n  {value}")
    print()


if __name__ == "__main__":
    main()
