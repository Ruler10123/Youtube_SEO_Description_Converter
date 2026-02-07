# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

End-to-end YouTube pipeline for the Meloy Engineering Entrepreneurship Program at Texas A&M:
**Google Drive → video → audio → transcript → SEO → payload → YouTube (unlisted)**

## Commands

Run the full pipeline:
```bash
python main.py
```

Run with options:
```bash
python main.py --skip-download    # Skip Drive download
python main.py --skip-upload      # Skip YouTube upload
python main.py --stage download   # Run only download
python main.py --stage extract    # Run only audio extraction
python main.py --stage transcribe # Run only transcription
python main.py --stage seo        # Run only SEO generation
python main.py --stage payload    # Run only payload generation
python main.py --stage upload     # Run only YouTube upload
```

## Architecture

```
Google Drive Folder
        │
        ▼
┌─────────────────┐
│  download.py    │ ← Drive API (OAuth2)
└────────┬────────┘
         ▼
┌─────────────────┐
│ extract_audio.py│ ← ffmpeg
└────────┬────────┘
         ▼
┌─────────────────┐
│  transcribe.py  │ ← faster-whisper
└────────┬────────┘
         ▼
┌─────────────────┐
│ generate_seo.py │ ← OpenAI (SEO text)
└────────┬────────┘
         ▼
┌─────────────────┐
│generate_payload │ ← OpenAI (JSON payload)
└────────┬────────┘
         ▼
┌─────────────────┐
│   upload.py     │ ← YouTube API (OAuth2)
└────────┬────────┘
         ▼
   YouTube (unlisted)
```

### Directory Structure
```
├── config/
│   ├── settings.py           # Paths, scopes, constants
│   └── client_secrets.json   # OAuth credentials (gitignored)
├── auth/
│   ├── google_auth.py        # Unified OAuth2 (Drive + YouTube)
│   └── token.json            # Cached tokens (gitignored)
├── pipeline/
│   ├── download.py           # Google Drive download
│   ├── extract_audio.py      # ffmpeg video→mp3
│   ├── transcribe.py         # faster-whisper
│   ├── generate_seo.py       # LLM Stage 1
│   ├── generate_payload.py   # LLM Stage 2
│   └── upload.py             # YouTube videos.insert
├── models/
│   └── youtube_video.py      # Pydantic models
├── utils/
│   ├── colors.py             # Terminal colors
│   └── skip_tracker.py       # Stage-aware skip management
├── data/
│   ├── videos/
│   ├── audio/
│   ├── transcriptions/
│   ├── outputs/
│   ├── json_outputs/
│   └── payload_outputs/
├── main.py                   # CLI entry point
└── skip.txt                  # Stage-prefixed tracking
```

### Key Patterns
- **Skip tracking**: Stage-prefixed format `download:file.mp4`, `extract:file.mp4`
- **Pydantic models**: `YouTubeVideo`, `Chapter`, `Localization`, `ResourceLink`, `ThumbnailSpec`
- **Quota tracking**: Daily upload count in `data/.upload_quota.json` (~6 uploads/day limit)

## Environment

```
OPEN_AI_KEY=sk-...           # OpenAI API key
DRIVE_FOLDER_ID=1abc...      # Google Drive folder ID
```

Required: ffmpeg in PATH, faster-whisper (GPU optional, CPU/int8 fallback)

## Setup

1. **Google Cloud Console**: Enable Drive API + YouTube Data API v3
2. **OAuth consent**: Add scopes `drive.readonly`, `youtube.upload`
3. **Download credentials**: Save as `config/client_secrets.json`
4. **First run**: `python main.py` opens browser for OAuth consent
