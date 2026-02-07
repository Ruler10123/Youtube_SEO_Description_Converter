from openai import OpenAI
from pathlib import Path

from config.settings import TRANSCRIPTIONS_DIR, OUTPUTS_DIR, OPENAI_API_KEY, OPENAI_MODEL
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "seo"


def run():
    """Generate SEO text from transcripts using OpenAI."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    transcript_files = [f.name for f in TRANSCRIPTIONS_DIR.iterdir() if f.is_file()]
    pending = skip_tracker.get_pending(STAGE, transcript_files)

    if not pending:
        print(f"{YELLOW}No new transcripts to generate SEO for.{RESET}")
        return

    client = OpenAI(api_key=OPENAI_API_KEY)

    system_prompt = (
        "You generate SEO-optimized text for YouTube videos based on a transcript.\n"
        "Write in PLAIN TEXT only.\n"
        "- Do NOT use markdown (no # headings, no **bold**, no lists starting with '-' or '1.').\n"
        "- Do NOT output JSON, XML, or any structure using '{', '}', '[' or ']'.\n"
        "- Do NOT use code fences like ```.\n\n"
        "Structure your response in this exact order with these labels on their own line:\n"
        "Title:\n"
        "<one single-line SEO-optimized title, <= 100 characters>\n\n"
        "Description:\n"
        "<one or more paragraphs of description; you may use normal line breaks, but no bullets>\n\n"
        "Hashtags:\n"
        "<space-separated hashtags, each starting with #, 5–20 total>\n\n"
        "Tags:\n"
        "<comma-separated list of keyword tags (no #, no emojis), 5–25 tags>\n\n"
        "Do not add any extra sections, labels, or commentary before or after these."
    )

    print(f"{GREEN}\nStarting SEO generation...\n{RESET}")

    # Filter out files that exceeded retry limit
    pending = [
        f for f in pending
        if not skip_tracker.should_skip_failed(f, STAGE)
    ]

    if not pending:
        print(f"{YELLOW}No transcripts to process (all skipped or exhausted retries).{RESET}")
        return

    for filename in pending:
        file_path = TRANSCRIPTIONS_DIR / filename
        output_path = OUTPUTS_DIR / f"{filename}.txt"

        print(f"{GREEN}Generating SEO for {filename}...{RESET}")

        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            transcript = f.read()

        user_prompt = (
            "please write everything necessary for a youtube video to maximize SEO: "
            "title, description, hashtags, etc.:\n\n"
            + transcript
        )

        try:
            response = client.responses.create(
                model=OPENAI_MODEL,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                store=True,
            )

            seo_text = response.output_text.strip()

            with open(output_path, "w", encoding="utf-8") as out:
                out.write(seo_text)

            print(f"{BLUE}Created: {output_path}{RESET}")
            skip_tracker.mark_complete(filename, STAGE)
            skip_tracker.clear_failure(filename, STAGE)

        except Exception as e:
            count = skip_tracker.mark_failed(filename, STAGE)
            print(f"{RED}Error processing {filename} (attempt {count}): {e}{RESET}")

    print(f"{GREEN}\nSEO generation complete!\n{RESET}")


if __name__ == "__main__":
    run()
