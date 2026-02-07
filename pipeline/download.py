import io
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from googleapiclient.http import MediaIoBaseDownload

from auth.google_auth import get_drive_service
from config.settings import VIDEOS_DIR, VIDEO_MIME_TYPES, DRIVE_FOLDER_ID, MAX_CONCURRENT_DOWNLOADS
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "download"
_skip_lock = threading.Lock()


def list_drive_videos(service, folder_id: str) -> list:
    """List video files in the specified Drive folder."""
    mime_filter = " or ".join(f"mimeType='{m}'" for m in VIDEO_MIME_TYPES)
    query = f"'{folder_id}' in parents and ({mime_filter}) and trashed=false"

    results = service.files().list(
        q=query,
        fields="files(id, name, mimeType, size)",
        pageSize=100,
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()

    return results.get("files", [])


def download_file(service, file_id: str, file_name: str, dest_path: Path) -> bool:
    """Download a file from Drive."""
    try:
        request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)

        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"  {file_name}: {int(status.progress() * 100)}%")

        fh.seek(0)
        with open(dest_path, "wb") as f:
            f.write(fh.read())

        return True
    except Exception as e:
        print(f"{RED}Error downloading {file_name}: {e}{RESET}")
        return False


def _download_and_mark(service, file_info: dict) -> tuple[str, bool]:
    """Download a single file and mark complete. Thread-safe."""
    file_name = file_info["name"]
    file_id = file_info["id"]
    dest_path = VIDEOS_DIR / file_name

    print(f"{GREEN}Starting: {file_name}{RESET}")

    if download_file(service, file_id, file_name, dest_path):
        with _skip_lock:
            skip_tracker.mark_complete(file_name, STAGE)
        print(f"{GREEN}Completed: {file_name}{RESET}")
        return file_name, True

    return file_name, False


def run():
    """Download videos from Google Drive folder."""
    if not DRIVE_FOLDER_ID:
        print(f"{RED}DRIVE_FOLDER_ID not set in environment.{RESET}")
        return

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"{GREEN}\nConnecting to Google Drive...{RESET}")
    service = get_drive_service()

    print(f"{GREEN}Listing videos in folder: {DRIVE_FOLDER_ID}{RESET}")
    files = list_drive_videos(service, DRIVE_FOLDER_ID)

    if not files:
        print(f"{YELLOW}No videos found in Drive folder.{RESET}")
        return

    file_names = [f["name"] for f in files]
    pending = skip_tracker.get_pending(STAGE, file_names)

    if not pending:
        print(f"{YELLOW}No new videos to download.{RESET}")
        return

    pending_files = [f for f in files if f["name"] in pending]

    print(f"{GREEN}\nDownloading {len(pending_files)} video(s) (max {MAX_CONCURRENT_DOWNLOADS} concurrent)...\n{RESET}")

    success_count = 0
    fail_count = 0

    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DOWNLOADS) as executor:
        futures = {
            executor.submit(_download_and_mark, service, f): f["name"]
            for f in pending_files
        }

        for future in as_completed(futures):
            file_name = futures[future]
            try:
                _, success = future.result()
                if success:
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f"{RED}Error with {file_name}: {e}{RESET}")
                fail_count += 1

    print(f"{BLUE}\nDownload complete! {success_count} succeeded, {fail_count} failed.{RESET}")


if __name__ == "__main__":
    run()
