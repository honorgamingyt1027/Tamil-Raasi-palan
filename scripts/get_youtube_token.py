"""One-time local OAuth2 helper to obtain a YouTube Data API v3 refresh token."""

from __future__ import annotations

import argparse
import http.server
import json
import urllib.parse
import webbrowser
from pathlib import Path

from google_auth_oauthlib.flow import Flow, InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MANAGER_DB = Path(__file__).resolve().parent.parent.parent / "data" / "db.json"


def _auth_via_manager_db() -> tuple[str, str, str]:
    data = json.loads(MANAGER_DB.read_text(encoding="utf-8"))
    settings = data["settings"]
    client_id = settings["youtubeClientId"].strip()
    client_secret = settings["youtubeClientSecret"].strip()
    redirect_uri = (settings.get("youtubeRedirectUri") or "http://localhost:3456/api/youtube/callback").strip()
    parsed = urllib.parse.urlparse(redirect_uri)
    port = parsed.port or 3456
    callback_path = parsed.path or "/api/youtube/callback"

    client_config = {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=redirect_uri)
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent select_account",
        include_granted_scopes="true",
    )

    auth_code_holder: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            req = urllib.parse.urlparse(self.path)
            if req.path != callback_path:
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(req.query)
            if "code" in qs:
                auth_code_holder["code"] = qs["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h2>YouTube authorized! You can close this tab and return to PowerShell.</h2>")
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Authorization failed or cancelled.")

        def log_message(self, format: str, *args: object) -> None:
            return

    server = http.server.HTTPServer(("localhost", port), Handler)
    print(f"Opening browser to authorize YouTube channel (listening on {redirect_uri})...")
    webbrowser.open(auth_url)
    while "code" not in auth_code_holder:
        server.handle_request()
    server.server_close()

    flow.fetch_token(code=auth_code_holder["code"])
    creds = flow.credentials
    return client_id, client_secret, creds.refresh_token


def main() -> int:
    parser = argparse.ArgumentParser(description="Authorize YouTube channel and print refresh token")
    parser.add_argument("--client-secrets", help="Optional path to Desktop OAuth client_secret.json")
    args = parser.parse_args()

    if args.client_secrets:
        flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent select_account")
        cid, csec, rtok = creds.client_id, creds.client_secret, creds.refresh_token
    elif MANAGER_DB.exists():
        cid, csec, rtok = _auth_via_manager_db()
    else:
        raise SystemExit("Provide --client-secrets <path> or ensure ../data/db.json exists.")

    print("\n=== Save these as GitHub Repository Secrets ===")
    print(f"YOUTUBE_CLIENT_ID     = {cid}")
    print(f"YOUTUBE_CLIENT_SECRET = {csec}")
    print(f"YOUTUBE_REFRESH_TOKEN = {rtok}")
    print("==============================================\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
