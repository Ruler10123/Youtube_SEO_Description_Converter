from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Dict, Optional, Literal
from datetime import datetime


class Chapter(BaseModel):
    t: str = Field(..., description="Timestamp like 00:00, 01:05, or 1:02:33")
    title: str = Field(..., min_length=1, max_length=80)

    @field_validator("t")
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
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
    localizations: Optional[Dict[str, Localization]] = None
    thumbnail: Optional[ThumbnailSpec] = None

    # --- shorts heuristic flag ---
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
