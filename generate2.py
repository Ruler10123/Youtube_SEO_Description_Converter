from __future__ import annotations
"""
Step 2: Convert structured SEO text into YouTubeVideo JSON and API payload
for the Meloy Engineering Entrepreneurship Program YouTube channel.

Input:
  - seo_folder: outputs (SEO .txt files from Step 1)

Outputs:
  - json_output_folder: JSON (.json) metadata
  - payload_output_folder: YouTube API payload (.payload.json)
  - debug_raw_folder: raw model output for any validation failures
"""

from openai import OpenAI
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Dict, Optional, Literal
from datetime import datetime
import json
import os
from json import JSONDecodeError

# =============== COLORS ===============
RED = "\033[31m"
GREEN = "\033[32m"
BLUE = "\033[34m"
YELLOW = "\033[33m"
RESET = "\033[0m"

# =============== Pydantic Models ===============

class Chapter(BaseModel):
    t: str = Field(..., description="Timestamp like 00:00, 01:05, or 1:02:33")
    title: str = Field(..., min_length=1, max_length=80)

    @field_validator("t")
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        # Accept mm:ss or hh:mm:ss
        parts = v.split(":")
        if len(parts) not in (2, 3):
            raise ValueError("Use mm:ss or hh:mm:ss")
        try:
            parts = list(map(int, parts))
        except ValueError:
            raise ValueError("Timestamp must be numeric segments")
        if len(parts) == 2:
            m, s = parts
            if not (0 <= m and 0 <= s < 60):
                raise ValueError("Invalid mm:ss")
        else:
            h, m, s = parts
            if not (0 <= h and 0 <= m < 60 and 0 <= s < 60):
                raise ValueError("Invalid hh:mm:ss")
        return v


class Localization(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    description: str = Field(..., min_length=1, max_length=5000)


class ResourceLink(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    url: str = Field(..., min_length=1, max_length=2048)


class ThumbnailSpec(BaseModel):
    file_path: str = Field(..., description="Local path to custom thumbnail")
    alt_text: Optional[str] = Field(None, max_length=140)


class YouTubeVideo(BaseModel):
    # --- snippet (core) ---
    title: str = Field(..., max_length=100)
    description_lead: str = Field(
        "",
        max_length=10000,
        description="Short summary placed at top of description"
    )
    tags: List[str] = Field(
        default_factory=list,
        description="Keyword tags; total <= 500 chars incl. commas"
    )
    category_id: Optional[int] = Field(
        None,
        description="YouTube numeric category ID, e.g., 17 for Sports"
    )
    default_language: Optional[str] = Field(
        None,
        description="BCP-47 code like 'en'"
    )
    default_audio_language: Optional[str] = Field(
        None,
        description="BCP-47 code like 'en'"
    )

    # --- extras for description building ---
    chapters: Optional[List[Chapter]] = None
    resources: Optional[List[ResourceLink]] = None
    hashtags: Optional[List[str]] = Field(
        default=None,
        description="Without #; will be rendered with # at end of description"
    )

    # --- status ---
    privacy_status: Literal["public", "unlisted", "private"] = "unlisted"
    publish_at: Optional[datetime] = Field(
        None,
        description="Only valid if privacy_status='private'"
    )
    made_for_kids: bool = False
    self_declared_made_for_kids: bool = False
    embeddable: bool = True
    license: Literal["youtube", "creativeCommon"] = "youtube"

    # --- optional metadata ---
    recording_date: Optional[datetime] = None
    localizations: Optional[Dict[str, Localization]] = None  # e.g., {"es": {...}}
    thumbnail: Optional[ThumbnailSpec] = None

    # --- shorts heuristic flag (for you, not YouTube) ---
    is_shorts_candidate: Optional[bool] = None

    @field_validator("tags")
    @classmethod
    def validate_tags_total_length(cls, v: List[str]) -> List[str]:
        total = sum(len(tag) for tag in v) + max(0, len(v) - 1)
        if total > 500:
            raise ValueError(
                "Total tags length (including commas) must be <= 500 characters"
            )
        return [t.strip() for t in v if t.strip()]

    @field_validator("hashtags")
    @classmethod
    def normalize_hashtags(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        clean = []
        for tag in v:
            t = tag.strip()
            if t.startswith("#"):
                t = t[1:]
            if t:
                clean.append(t)
        return clean or None

    @model_validator(mode="after")
    def check_publish_rules(self):
        if self.publish_at is not None and self.privacy_status != "private":
            raise ValueError(
                "publish_at is only allowed when privacy_status is 'private'"
            )
        return self

    def to_youtube_payload(self) -> dict:
        chapters_block = ""
        if self.chapters:
            lines = [f"{c.t} {c.title}" for c in self.chapters]
            chapters_block = "Chapters:\n" + "\n".join(lines)

        resources_block = ""
        if self.resources:
            rlines = [f"• {r.label}: {r.url}" for r in self.resources]
            resources_block = "\n\nResources:\n" + "\n".join(rlines)

        hashtags_block = ""
        if self.hashtags:
            hashtags_block = "\n\n" + " ".join(f"#{h}" for h in self.hashtags)

        description = (
            (self.description_lead or "").strip()
            + ("\n\n" + chapters_block if chapters_block else "")
            + (resources_block if resources_block else "")
            + (hashtags_block if hashtags_block else "")
        ).strip()

        payload = {
            "part": "snippet,status,recordingDetails,localizations",
            "requestBody": {
                "snippet": {
                    "title": self.title,
                    "description": description,
                    "tags": self.tags or None,
                    "categoryId": self.category_id,
                    "defaultLanguage": self.default_language,
                    "defaultAudioLanguage": self.default_audio_language,
                },
                "status": {
                    "privacyStatus": self.privacy_status,
                    "publishAt": self.publish_at.isoformat()
                    if self.publish_at
                    else None,
                    "madeForKids": self.made_for_kids,
                    "selfDeclaredMadeForKids": self.self_declared_made_for_kids,
                    "embeddable": self.embeddable,
                    "license": self.license,
                },
                "recordingDetails": (
                    {"recordingDate": self.recording_date.isoformat()}
                    if self.recording_date
                    else None
                ),
                "localizations": (
                    {
                        k: v.model_dump()
                        for k, v in (self.localizations or {}).items()
                    }
                    if self.localizations
                    else None
                ),
            },
        }

        def prune_none(obj):
            if isinstance(obj, dict):
                return {k: prune_none(v) for k, v in obj.items() if v is not None}
            if isinstance(obj, list):
                return [prune_none(x) for x in obj if x is not None]
            return obj

        return prune_none(payload)


# =============== Helpers ===============

def extract_json_block(text: str) -> str:
    """
    Extract the first JSON object substring from the model output.
    'Repair mode':
      - Strips code fences if present
      - Takes from first '{' to last '}'
    Returns the JSON string (not yet loaded).
    """
    t = text.strip()

    # Remove common code fences if model ignored instructions
    if t.startswith("```"):
        # remove first fence
        t = t.split("```", 1)[1]
    if "```" in t:
        # remove trailing fence
        t = t.split("```")[0]

    # If it already looks like pure JSON, return directly
    if t.startswith("{") and t.endswith("}"):
        return t

    # Fallback: from first '{' to last '}'
    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model output")

    candidate = t[start: end + 1]
    return candidate


def parse_json_safely(text: str) -> dict:
    """
    Try parsing JSON with basic sanitization.
    If it fails, raise the original error.
    """
    candidate = extract_json_block(text)
    try:
        return json.loads(candidate)
    except JSONDecodeError as e:
        # As a simple additional repair, try removing any trailing commas
        cleaned = candidate.replace(",\n}", "\n}").replace(",\r\n}", "\r\n}")
        cleaned = cleaned.replace(",\n]", "\n]").replace(",\r\n]", "\r\n]")
        try:
            return json.loads(cleaned)
        except JSONDecodeError:
            # If still broken, re-raise original
            raise e


def read_skip_list(skip_path: str) -> set:
    if not os.path.exists(skip_path):
        return set()
    with open(skip_path, "r", encoding="utf-8", errors="ignore") as f:
        return set(line.strip() for line in f if line.strip())


# =============== Paths & Client ===============

seo_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/outputs"
json_output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/json_outputs"
payload_output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/payload_outputs"
debug_raw_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/debug_raw"

skip_file_path = "skip.txt"

os.makedirs(json_output_folder, exist_ok=True)
os.makedirs(payload_output_folder, exist_ok=True)
os.makedirs(debug_raw_folder, exist_ok=True)

skip_list = read_skip_list(skip_file_path)

client = OpenAI(api_key=os.getenv("OPEN_AI_KEY"))

schema = YouTubeVideo.model_json_schema()

# =============== Main Loop ===============

print(f"{GREEN}\nStarting structured JSON generation from SEO text...\n{RESET}")

for filename in os.listdir(seo_folder):
    file_path = os.path.join(seo_folder, filename)
    if not os.path.isfile(file_path):
        continue

    if not filename.lower().endswith(".txt"):
        continue

    base_name, _ = os.path.splitext(filename)

    if base_name in skip_list:
        print(
            f"{YELLOW}Skipping {filename} (base: {base_name}) as it is listed in skip.txt{RESET}"
        )
        continue

    print(f"{GREEN}Generating JSON for {filename}...{RESET}")

    output_file_path = os.path.join(json_output_folder, f"{base_name}.json")
    payload_path = os.path.join(payload_output_folder, f"{base_name}.payload.json")
    debug_path = os.path.join(debug_raw_folder, f"{base_name}.raw.txt")

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        seo_text = f.read()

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

    user_content = (
        "Convert the following structured SEO metadata into a single `YouTubeVideo` JSON "
        "object that matches the schema above and is suitable for the Meloy channel:\n\n"
        + seo_text
    )

    response = client.responses.create(
        model="gpt-5.1",
        input=[
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
        store=True,
    )

    raw = response.output_text

    # Always dump raw once (useful for debugging even if it succeeds)
    with open(debug_path, "w", encoding="utf-8") as df:
        df.write(raw)

    try:
        data = parse_json_safely(raw)
        yt = YouTubeVideo.model_validate(data)
    except Exception as e:
        print(f"{RED}Validation failed for {filename}: {e}{RESET}")
        # Fallback minimal valid object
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

    with open(output_file_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(yt.model_dump(), ensure_ascii=False, indent=2))

    with open(payload_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(yt.to_youtube_payload(), ensure_ascii=False, indent=2))

    print(f"{GREEN}Conversion complete!{RESET} {output_file_path}")

    with open(skip_file_path, "a", encoding="utf-8") as sf:
        sf.write(f"{base_name}\n")
    skip_list.add(base_name)

print(f"{BLUE}\nStructured JSON generation complete!\n{RESET}")
