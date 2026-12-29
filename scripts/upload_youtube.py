"""Upload generated YouTube Short via YouTube Data API v3 (OAuth2 Refresh Token)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def upload_video(video_path: Path, meta_path: Path, privacy: str, publish_at: str | None = None) -> str:
    client_id = os.environ["YOUTUBE_CLIENT_ID"]
    client_secret = os.environ["YOUTUBE_CLIENT_SECRET"]
    refresh_token = os.environ["YOUTUBE_REFRESH_TOKEN"]

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    youtube = build("youtube", "v3", credentials=creds)

    # YouTube API requires privacyStatus='private' whenever publishAt is specified.
    effective_privacy = "private" if publish_at else privacy
    status_body: dict = {
        "privacyStatus": effective_privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at:
        status_body["publishAt"] = publish_at

    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": meta.get("categoryId", "22"),
            "defaultLanguage": meta.get("defaultLanguage", "ta"),
            "defaultAudioLanguage": meta.get("defaultAudioLanguage", "ta"),
        },
        "status": status_body,
    }

    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    sched_info = f", publishAt={publish_at}" if publish_at else ""
    print(f"Uploaded successfully! Video ID: {video_id} (privacy={effective_privacy}{sched_info})")
    return video_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload Short to YouTube")
    parser.add_argument("--video", required=True, help="Path to MP4 file")
    parser.add_argument("--metadata", required=True, help="Path to metadata JSON")
    parser.add_argument(
        "--privacy",
        default="private",
        choices=["private", "unlisted", "public"],
        help="YouTube privacy status (default: private for safety)",
    )
    parser.add_argument(
        "--publish-at",
        default=None,
        help="Optional ISO-8601 scheduled publish time (e.g. 2026-12-30T05:30:00+05:30)",
    )
    args = parser.parse_args()

    upload_video(Path(args.video), Path(args.metadata), args.privacy, args.publish_at)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
