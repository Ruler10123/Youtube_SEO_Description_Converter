from __future__ import annotations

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
    # allow empty string, so fallback cannot fail
    description_lead: str = Field("", max_length=10000,
                                  description="Short summary placed at top of description")
    tags: List[str] = Field(default_factory=list, description="Keyword tags; total <= 500 chars incl. commas")
    category_id: Optional[int] = Field(None, description="YouTube numeric category ID, e.g., 17 for Sports")
    default_language: Optional[str] = Field(None, description="BCP-47 code like 'en'")
    default_audio_language: Optional[str] = Field(None, description="BCP-47 code like 'en'")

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
        # YouTube counts commas toward the 500-char limit
        total = sum(len(tag) for tag in v) + max(0, len(v) - 1)
        if total > 500:
            raise ValueError("Total tags length (including commas) must be <= 500 characters")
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
            raise ValueError("publish_at is only allowed when privacy_status is 'private'")
        return self

    # Build YouTube API payload: snippet/status/recordingDetails/localizations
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
                    "publishAt": self.publish_at.isoformat() if self.publish_at else None,
                    "madeForKids": self.made_for_kids,
                    "selfDeclaredMadeForKids": self.self_declared_made_for_kids,
                    "embeddable": self.embeddable,
                    "license": self.license,
                },
                "recordingDetails": (
                    {"recordingDate": self.recording_date.isoformat()}
                    if self.recording_date else None
                ),
                "localizations": (
                    {k: v.model_dump() for k, v in (self.localizations or {}).items()}
                    if self.localizations else None
                ),
            },
        }

        # Prune None recursively
        def prune_none(obj):
            if isinstance(obj, dict):
                return {k: prune_none(v) for k, v in obj.items() if v is not None}
            if isinstance(obj, list):
                return [prune_none(x) for x in obj if x is not None]
            return obj

        return prune_none(payload)


# =============== Helpers ===============

def extract_json_block(text: str) -> dict:
    """
    Extracts the first JSON object from model output.
    Handles extra text before/after the JSON.
    """
    text = text.strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except JSONDecodeError:
        pass

    # Fallback: take from first '{' to last '}'
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model output")

    candidate = text[start:end + 1]
    return json.loads(candidate)


def read_skip_list(skip_path: str) -> set:
    if not os.path.exists(skip_path):
        return set()
    with open(skip_path, "r", encoding="utf-8", errors="ignore") as f:
        return set(line.strip() for line in f if line.strip())


# =============== Paths & Client ===============

folder_path = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/transcriptions"
output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/outputs"
skip_file_path = "skip.txt"

os.makedirs(output_folder, exist_ok=True)
skip_list = read_skip_list(skip_file_path)

client = OpenAI(api_key=os.getenv("OPEN_AI_KEY"))

schema = YouTubeVideo.model_json_schema()

# =============== Main Loop ===============

print(f"{GREEN}\nStarting generation...\n{RESET}")

for filename in os.listdir(folder_path):
    file_path = os.path.join(folder_path, filename)
    if not os.path.isfile(file_path):
        continue

    if filename in skip_list:
        print(f"{YELLOW}Skipping {filename} as it is listed in skip.txt{RESET}")
        continue

    print(f"{GREEN}Generating JSON for {filename}...{RESET}")
    output_file_path = os.path.join(output_folder, f"{filename}.json")
    payload_path = os.path.join(output_folder, f"{filename}.payload.json")

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        transcript = f.read()

    # System + user messages, with schema and instructions
    system_content = (
        "You are a JSON generator that creates metadata for YouTube videos.\n\n"
        "You MUST output ONLY valid JSON, no markdown, no comments.\n\n"
        "The JSON MUST conform to this JSON Schema:\n"
        f"{json.dumps(schema, indent=2)}\n\n"
        "Rules:\n"
        "- Use the transcript as the primary source of truth.\n"
        "- Call the web_search tool to:\n"
        "  • Find the event it was a part of (IMPORTANT).\n"
        "  • Check spellings/names/entities mentioned in the transcript.\n"
        "  • Find 3–10 relevant SEO keywords or topics related to the main subject.\n"
        "  • Check current terminology/jargon if needed.\n"
        "- Do NOT mention web_search, tools, or external sources in the JSON.\n"
        "- Prefer concise, searchable titles (<=100 characters).\n"
        "- Make description_lead 1–2 sentences if possible.\n"
        "- Include 4–12 tags if relevant.\n"
        "- If the transcript naturally has sections, create 3–8 chapters.\n"
        "- Set privacy_status to 'unlisted' unless scheduling is clearly required.\n"
        "- Assume language is 'en' unless strongly indicated otherwise.\n"
        "If you are unsure about some fields, make your best guess but keep them consistent."
    )

    user_content = (
        "Generate a YouTubeVideo JSON object based on this transcript:\n\n"
        + transcript
    )

    # Call OpenAI Responses API with web_search tool enabled
    response = client.responses.create(
        model="gpt-5.1",
        tools=[{"type": "web_search"}],
        input=[
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
        store=True,
    )

    raw = response.output_text

    # Parse + validate against Pydantic model
    try:
        data = extract_json_block(raw)
        yt = YouTubeVideo.model_validate(data)
    except Exception as e:
        print(f"{RED}Validation failed for {filename}: {e}{RESET}")
        # Fallback minimal valid object
        yt = YouTubeVideo(
            title="Untitled Video",
            description_lead="Auto-generated metadata. Please edit.",
            tags=[],
            privacy_status="unlisted",
        )

    # Save the structured model JSON
    with open(output_file_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(yt.model_dump(), ensure_ascii=False, indent=2))

    # Also save the corresponding YouTube API payload (optional but handy)
    with open(payload_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(yt.to_youtube_payload(), ensure_ascii=False, indent=2))

    print(f"{GREEN}Conversion complete!{RESET} {output_file_path}")

    # Append to skip.txt so we don't regenerate next run
    with open(skip_file_path, "a", encoding="utf-8") as sf:
        sf.write(f"{filename}\n")
    skip_list.add(filename)

print(f"{BLUE}\nGeneration complete!\n{RESET}")
