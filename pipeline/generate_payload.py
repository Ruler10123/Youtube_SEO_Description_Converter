import json
from json import JSONDecodeError
from pathlib import Path

from openai import OpenAI

from config.settings import (
    OUTPUTS_DIR,
    JSON_OUTPUTS_DIR,
    PAYLOAD_OUTPUTS_DIR,
    DEBUG_RAW_DIR,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from models.youtube_video import YouTubeVideo
from utils.colors import GREEN, YELLOW, BLUE, RED, RESET
from utils import skip_tracker

STAGE = "payload"


def extract_json_block(text: str) -> str:
    """Extract JSON object from model output."""
    t = text.strip()

    if t.startswith("```"):
        t = t.split("```", 1)[1]
    if "```" in t:
        t = t.split("```")[0]

    if t.startswith("{") and t.endswith("}"):
        return t

    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model output")

    return t[start: end + 1]


def parse_json_safely(text: str) -> dict:
    """Parse JSON with basic sanitization."""
    candidate = extract_json_block(text)
    try:
        return json.loads(candidate)
    except JSONDecodeError as e:
        cleaned = candidate.replace(",\n}", "\n}").replace(",\r\n}", "\r\n}")
        cleaned = cleaned.replace(",\n]", "\n]").replace(",\r\n]", "\r\n]")
        try:
            return json.loads(cleaned)
        except JSONDecodeError:
            raise e


def run():
    """Convert SEO text to structured YouTube payload."""
    JSON_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    PAYLOAD_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    DEBUG_RAW_DIR.mkdir(parents=True, exist_ok=True)

    seo_files = [f.name for f in OUTPUTS_DIR.iterdir() if f.is_file() and f.suffix == ".txt"]
    pending = skip_tracker.get_pending(STAGE, seo_files)

    if not pending:
        print(f"{YELLOW}No new SEO files to convert to payload.{RESET}")
        return

    client = OpenAI(api_key=OPENAI_API_KEY)
    schema = YouTubeVideo.model_json_schema()

    system_content = (
        "You are a JSON generator that creates metadata for YouTube videos on the "
        "Meloy Engineering Entrepreneurship Program YouTube channel at Texas A&M University.\n\n"
        "Channel context:\n"
        "- Audience: engineering students, founders, innovators, faculty, and alumni.\n"
        "- Focus: engineering entrepreneurship, student innovation, impact stories, competitions, "
        "  and educational content about building and pitching ideas.\n"
        "- Tone: professional but approachable, impact-driven, clear, and student-centered.\n\n"
        "CRITICAL RULES:\n"
        "1. OUTPUT EXACTLY ONE JSON OBJECT. No explanations, no markdown, no comments.\n"
        "2. Do NOT wrap the JSON in ``` or any other fences.\n"
        "3. Do NOT print anything before the opening '{' or after the closing '}'.\n"
        "4. The JSON MUST conform exactly to this JSON Schema:\n"
        f"{json.dumps(schema, indent=2)}\n\n"
        "Input format you will receive:\n"
        "- TITLE: <single line>\n"
        "- DESCRIPTION: <multi-line, paragraphs>\n"
        "- HASHTAGS: <space-separated hashtags>\n"
        "- TAGS: <comma-separated tags>\n"
        "- THUMBNAIL_TEXT: <3–5 lines of short text>\n\n"
        "Mapping rules:\n"
        "- Use the TITLE line as `title` (trimmed, <= 100 characters).\n"
        "- Use the DESCRIPTION block as `description_lead`.\n"
        "- Split TAGS into the `tags` array (strip spaces, no #).\n"
        "- Split HASHTAGS into the `hashtags` array (remove the # when storing).\n"
        "- If language appears to be English, set both `default_language` and "
        "  `default_audio_language` to 'en'.\n"
        "- Set `privacy_status` to 'unlisted' unless the SEO text clearly says otherwise.\n"
        "- `chapters`, `resources`, `thumbnail`, and `localizations` may be null if not obvious.\n"
        "- In `tags` and `hashtags`, avoid duplicates and overly repetitive phrases.\n"
        "- When relevant, you may add channel-related tags like 'Meloy Program', "
        "  'Meloy Engineering Entrepreneurship', 'Texas A&M Engineering', etc.\n"
        "Return exactly one valid JSON object representing a YouTubeVideo."
    )

    print(f"{GREEN}\nStarting payload generation...\n{RESET}")

    for filename in pending:
        file_path = OUTPUTS_DIR / filename
        base_name = Path(filename).stem

        output_path = JSON_OUTPUTS_DIR / f"{base_name}.json"
        payload_path = PAYLOAD_OUTPUTS_DIR / f"{base_name}.payload.json"
        debug_path = DEBUG_RAW_DIR / f"{base_name}.raw.txt"

        print(f"{GREEN}Generating payload for {filename}...{RESET}")

        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            seo_text = f.read()

        user_content = (
            "Convert the following structured SEO metadata into a single `YouTubeVideo` JSON "
            "object that matches the schema above and is suitable for the Meloy channel:\n\n"
            + seo_text
        )

        response = client.responses.create(
            model=OPENAI_MODEL,
            input=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_content},
            ],
            store=True,
        )

        raw = response.output_text

        with open(debug_path, "w", encoding="utf-8") as df:
            df.write(raw)

        try:
            data = parse_json_safely(raw)
            yt = YouTubeVideo.model_validate(data)
        except Exception as e:
            print(f"{RED}Validation failed for {filename}: {e}{RESET}")
            yt = YouTubeVideo(
                title="Untitled Video",
                description_lead="Auto-generated metadata from SEO text. Please edit.",
                tags=[
                    "Meloy Program",
                    "Meloy Engineering Entrepreneurship",
                    "Texas A&M",
                    "Texas A&M Engineering",
                ],
                privacy_status="unlisted",
                default_language="en",
                default_audio_language="en",
            )

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(yt.model_dump(), ensure_ascii=False, indent=2))

        with open(payload_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(yt.to_youtube_payload(), ensure_ascii=False, indent=2))

        print(f"{GREEN}Created: {payload_path}{RESET}")
        skip_tracker.mark_complete(filename, STAGE)

    print(f"{BLUE}\nPayload generation complete!\n{RESET}")


if __name__ == "__main__":
    run()
