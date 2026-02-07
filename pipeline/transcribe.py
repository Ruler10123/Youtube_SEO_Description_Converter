from faster_whisper import BatchedInferencePipeline, WhisperModel
from pathlib import Path

from config.settings import AUDIO_DIR, TRANSCRIPTIONS_DIR
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "transcribe"
MIN_TRANSCRIPT_CHARS = 50  # Minimum chars for valid transcript


def run():
    """Transcribe audio files using faster-whisper."""
    TRANSCRIPTIONS_DIR.mkdir(parents=True, exist_ok=True)

    audio_files = [f.name for f in AUDIO_DIR.iterdir() if f.is_file()]
    # Filter out files that exceeded retry limit
    pending = [
        f for f in skip_tracker.get_pending(STAGE, audio_files)
        if not skip_tracker.should_skip_failed(f, STAGE)
    ]

    if not pending:
        print(f"{YELLOW}No new audio files to transcribe.{RESET}")
        return

    try:
        print(f"{GREEN}\nLoading whisper model...{RESET}")
        model = WhisperModel("medium.en", device="cpu", compute_type="int8")
        batched_model = BatchedInferencePipeline(model=model)
        print(f"{GREEN}Model loaded successfully.{RESET}")
    except Exception as e:
        print(f"{RED}Failed to load whisper model: {e}{RESET}")
        return

    print(f"{GREEN}\nStarting transcription...\n{RESET}")

    for filename in pending:
        file_path = AUDIO_DIR / filename
        output_path = TRANSCRIPTIONS_DIR / f"{filename}.txt"

        print(f"{GREEN}Transcribing {filename}...{RESET}")

        try:
            segments, info = batched_model.transcribe(
                str(file_path),
                batch_size=16,
                vad_filter=True,
                no_speech_threshold=0.6,
            )

            # Collect all segments first to check for empty transcript
            transcript_lines = []
            for segment in segments:
                transcript_lines.append(f"[{segment.start:.2f}s -> {segment.end:.2f}s] {segment.text}\n")

            transcript_text = "".join(transcript_lines)

            # Check for empty/insufficient transcript
            if len(transcript_text.strip()) < MIN_TRANSCRIPT_CHARS:
                count = skip_tracker.mark_failed(filename, STAGE)
                print(f"{YELLOW}Empty/insufficient transcript for {filename} (attempt {count}){RESET}")
                continue

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(transcript_text)

            print(f"{GREEN}Created: {output_path}{RESET}")
            skip_tracker.mark_complete(filename, STAGE)
            skip_tracker.clear_failure(filename, STAGE)

        except Exception as e:
            count = skip_tracker.mark_failed(filename, STAGE)
            print(f"{RED}Error transcribing {filename} (attempt {count}): {e}{RESET}")

    print(f"{BLUE}\nTranscription complete!\n{RESET}")


if __name__ == "__main__":
    run()
