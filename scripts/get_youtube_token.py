"""One-time local OAuth2 helper to obtain a YouTube Data API v3 refresh token."""

from __future__ import annotations

import argparse
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Authorize YouTube channel and print refresh token")
    parser.add_argument("--client-secrets", required=True, help="Path to Google OAuth client_secret.json")
    args = parser.parse_args()

    flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent select_account")

    print("\n=== Save these as GitHub Repository Secrets ===")
    print(f"YOUTUBE_CLIENT_ID     = {creds.client_id}")
    print(f"YOUTUBE_CLIENT_SECRET = {creds.client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN = {creds.refresh_token}")
    print("==============================================\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
