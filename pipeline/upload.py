import json
from pathlib import Path
from datetime import date

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from auth.google_auth import get_youtube_service
from config.settings import (
    VIDEOS_DIR,
    PAYLOAD_OUTPUTS_DIR,
    YOUTUBE_MAX_UPLOADS_PER_DAY,
    YOUTUBE_WARN_AT,
)
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "upload"
STAGE_PAYLOAD_MISSING = "upload_no_payload"  # Separate tracking for missing payloads
QUOTA_FILE = Path(__file__).parent.parent / "data" / ".upload_quota.json"


def _get_upload_count() -> int:
    """Get today's upload count from quota file."""
    if not QUOTA_FILE.exists():
        return 0
    try:
        with open(QUOTA_FILE, "r") as f:
            data = json.load(f)
        if data.get("date") != str(date.today()):
            return 0
        return data.get("count", 0)
    except Exception:
        return 0


def _increment_upload_count():
    """Increment today's upload count."""
    count = _get_upload_count() + 1
    QUOTA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(QUOTA_FILE, "w") as f:
        json.dump({"date": str(date.today()), "count": count}, f)
    return count


def _find_payload_for_video(video_name: str) -> Path | None:
    """Find payload file matching a video."""
    # video.mp4 -> video.mp4.mp3.txt.payload.json
    expected = f"{video_name}.mp3.txt.payload.json"
    payload_path = PAYLOAD_OUTPUTS_DIR / expected
    if payload_path.exists():
        return payload_path

    # Try other patterns
    for p in PAYLOAD_OUTPUTS_DIR.glob("*.payload.json"):
        if video_name in p.name:
            return p

    return None


def upload_video(video_path: Path, payload_path: Path) -> tuple[str | None, str | None]:
    """Upload video to YouTube with metadata from payload.

    Returns: (video_id, error_type) where error_type is None on success,
    'quota' for 403, 'rate_limit' for 429, or 'error' for other failures.
    """
    try:
        youtube = get_youtube_service()

        with open(payload_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        media = MediaFileUpload(
            str(video_path),
            mimetype="video/*",
            resumable=True,
            chunksize=1024 * 1024 * 10,  # 10MB chunks
        )

        request = youtube.videos().insert(
            part=payload.get("part", "snippet,status"),
            body=payload.get("requestBody", {}),
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(f"  {int(status.progress() * 100)}%", end="\r")

        return response.get("id"), None

    except HttpError as e:
        if e.resp.status == 403:
            print(f"{RED}Quota exceeded (403): {e}{RESET}")
            return None, "quota"
        elif e.resp.status == 429:
            print(f"{RED}Rate limited (429): {e}{RESET}")
            return None, "rate_limit"
        else:
            print(f"{RED}HTTP error ({e.resp.status}): {e}{RESET}")
            return None, "error"
    except Exception as e:
        print(f"{RED}Upload failed: {e}{RESET}")
        return None, "error"


def run():
    """Upload processed videos to YouTube."""
    video_files = [f.name for f in VIDEOS_DIR.iterdir() if f.is_file()]
    pending = [
        f for f in skip_tracker.get_pending(STAGE, video_files)
        if not skip_tracker.should_skip_failed(f, STAGE)
    ]

    if not pending:
        print(f"{YELLOW}No videos to upload.{RESET}")
        return

    current_count = _get_upload_count()
    if current_count >= YOUTUBE_MAX_UPLOADS_PER_DAY:
        print(f"{RED}Daily upload quota reached ({YOUTUBE_MAX_UPLOADS_PER_DAY}). Try again tomorrow.{RESET}")
        return

    print(f"{GREEN}\nStarting YouTube uploads...{RESET}")
    print(f"{YELLOW}Today's uploads: {current_count}/{YOUTUBE_MAX_UPLOADS_PER_DAY}{RESET}")

    for video_name in pending:
        if _get_upload_count() >= YOUTUBE_MAX_UPLOADS_PER_DAY:
            print(f"{RED}Quota reached. Stopping uploads.{RESET}")
            break

        if _get_upload_count() >= YOUTUBE_WARN_AT:
            print(f"{YELLOW}Warning: Approaching daily limit ({_get_upload_count()}/{YOUTUBE_MAX_UPLOADS_PER_DAY}){RESET}")

        video_path = VIDEOS_DIR / video_name
        payload_path = _find_payload_for_video(video_name)

        if not payload_path:
            # Track missing payloads separately - mark as failed so we don't retry forever
            count = skip_tracker.mark_failed(video_name, STAGE_PAYLOAD_MISSING)
            if skip_tracker.should_skip_failed(video_name, STAGE_PAYLOAD_MISSING):
                print(f"{RED}No payload for {video_name} after {count} attempts. Run payload stage first.{RESET}")
            else:
                print(f"{YELLOW}No payload found for {video_name} (attempt {count}), skipping.{RESET}")
            continue

        # Clear payload-missing failures since we found one
        skip_tracker.clear_failure(video_name, STAGE_PAYLOAD_MISSING)

        print(f"{GREEN}Uploading {video_name}...{RESET}")

        video_id, error_type = upload_video(video_path, payload_path)

        if video_id:
            print(f"{GREEN}Uploaded: https://youtu.be/{video_id}{RESET}")
            skip_tracker.mark_complete(video_name, STAGE)
            skip_tracker.clear_failure(video_name, STAGE)
            count = _increment_upload_count()
            print(f"{BLUE}Uploads today: {count}/{YOUTUBE_MAX_UPLOADS_PER_DAY}{RESET}")
        elif error_type == "quota":
            # Quota exceeded - stop all uploads, don't count as failure
            print(f"{RED}Stopping uploads due to quota.{RESET}")
            break
        elif error_type == "rate_limit":
            # Rate limited - stop but don't count as failure
            print(f"{RED}Rate limited. Try again later.{RESET}")
            break
        else:
            # Other error - track failure for retry limiting
            count = skip_tracker.mark_failed(video_name, STAGE)
            print(f"{RED}Failed to upload {video_name} (attempt {count}){RESET}")

    print(f"{BLUE}\nUpload complete!\n{RESET}")


if __name__ == "__main__":
    run()
