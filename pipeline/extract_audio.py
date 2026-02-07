import shutil
import subprocess
from pathlib import Path

from config.settings import VIDEOS_DIR, AUDIO_DIR
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "extract"


def _check_ffmpeg() -> bool:
    """Check if ffmpeg is available in PATH."""
    return shutil.which("ffmpeg") is not None


def run():
    """Extract audio from videos using ffmpeg."""
    if not _check_ffmpeg():
        print(f"{RED}ffmpeg not found in PATH. Please install ffmpeg and add it to PATH.{RESET}")
        return

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    video_files = [f.name for f in VIDEOS_DIR.iterdir() if f.is_file()]
    pending = [
        f for f in skip_tracker.get_pending(STAGE, video_files)
        if not skip_tracker.should_skip_failed(f, STAGE)
    ]

    if not pending:
        print(f"{YELLOW}No new videos to extract audio from.{RESET}")
        return

    print(f"{GREEN}\nStarting audio extraction...\n{RESET}")

    for filename in pending:
        file_path = VIDEOS_DIR / filename
        output_path = AUDIO_DIR / f"{filename}.mp3"

        print(f"{GREEN}Extracting audio from {filename}...{RESET}")

        result = subprocess.run(
            ["ffmpeg", "-i", str(file_path), "-y", str(output_path)],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print(f"{GREEN}Created: {output_path}{RESET}")
            skip_tracker.mark_complete(filename, STAGE)
            skip_tracker.clear_failure(filename, STAGE)
        else:
            count = skip_tracker.mark_failed(filename, STAGE)
            print(f"{RED}Failed to extract {filename} (attempt {count}){RESET}")
            if result.stderr:
                # Show last few lines of stderr for debugging
                stderr_lines = result.stderr.strip().split("\n")[-5:]
                for line in stderr_lines:
                    print(f"{RED}  {line}{RESET}")

    print(f"{BLUE}\nAudio extraction complete!\n{RESET}")


if __name__ == "__main__":
    run()
