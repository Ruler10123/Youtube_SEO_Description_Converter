#!/usr/bin/env python3
"""
End-to-end YouTube pipeline: Google Drive → video processing → YouTube upload.

Usage:
    python main.py                    # Run full pipeline
    python main.py --skip-download    # Skip Drive download
    python main.py --skip-upload      # Skip YouTube upload
    python main.py --stage download   # Run only download stage
    python main.py --stage extract    # Run only audio extraction
    python main.py --stage transcribe # Run only transcription
    python main.py --stage seo        # Run only SEO generation
    python main.py --stage payload    # Run only payload generation
    python main.py --stage upload     # Run only YouTube upload
"""

import argparse
import sys
from pathlib import Path

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import ensure_directories, DRIVE_FOLDER_ID, OPENAI_API_KEY
from utils.colors import GREEN, BLUE, RED, YELLOW, RESET


def validate_env(stages: list[str]) -> bool:
    """Validate required env vars for stages to run. Returns True if valid."""
    errors = []

    if "download" in stages and not DRIVE_FOLDER_ID:
        errors.append("DRIVE_FOLDER_ID not set (required for download stage)")

    if ("seo" in stages or "payload" in stages) and not OPENAI_API_KEY:
        errors.append("OPEN_AI_KEY not set (required for seo/payload stages)")

    if errors:
        print(f"{RED}Environment validation failed:{RESET}")
        for e in errors:
            print(f"{RED}  - {e}{RESET}")
        return False

    return True


def run_download():
    from pipeline.download import run
    run()


def run_extract():
    from pipeline.extract_audio import run
    run()


def run_transcribe():
    from pipeline.transcribe import run
    run()


def run_seo():
    from pipeline.generate_seo import run
    run()


def run_payload():
    from pipeline.generate_payload import run
    run()


def run_upload():
    from pipeline.upload import run
    run()


STAGES = {
    "download": run_download,
    "extract": run_extract,
    "transcribe": run_transcribe,
    "seo": run_seo,
    "payload": run_payload,
    "upload": run_upload,
}


def main():
    parser = argparse.ArgumentParser(
        description="YouTube video processing pipeline"
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip Google Drive download stage",
    )
    parser.add_argument(
        "--skip-upload",
        action="store_true",
        help="Skip YouTube upload stage",
    )
    parser.add_argument(
        "--stage",
        choices=list(STAGES.keys()),
        help="Run only a specific stage",
    )

    args = parser.parse_args()

    ensure_directories()

    # Determine stages to run
    if args.stage:
        stages_to_run = [args.stage]
    else:
        stages_to_run = list(STAGES.keys())
        if args.skip_download:
            stages_to_run.remove("download")
        if args.skip_upload:
            stages_to_run.remove("upload")

    # Validate env vars before running
    if not validate_env(stages_to_run):
        return 1

    if args.stage:
        print(f"{BLUE}Running stage: {args.stage}{RESET}")
        STAGES[args.stage]()
        return

    print(f"{GREEN}Starting full pipeline...{RESET}\n")

    for stage in stages_to_run:
        print(f"\n{BLUE}{'=' * 50}{RESET}")
        print(f"{BLUE}Stage: {stage}{RESET}")
        print(f"{BLUE}{'=' * 50}{RESET}\n")

        try:
            STAGES[stage]()
        except Exception as e:
            print(f"{RED}Error in {stage}: {e}{RESET}")
            return 1

    print(f"\n{GREEN}Pipeline complete!{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
