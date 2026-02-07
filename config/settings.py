import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Base paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"

# Data subdirectories
VIDEOS_DIR = DATA_DIR / "videos"
AUDIO_DIR = DATA_DIR / "audio"
TRANSCRIPTIONS_DIR = DATA_DIR / "transcriptions"
OUTPUTS_DIR = DATA_DIR / "outputs"
JSON_OUTPUTS_DIR = DATA_DIR / "json_outputs"
PAYLOAD_OUTPUTS_DIR = DATA_DIR / "payload_outputs"
DEBUG_RAW_DIR = DATA_DIR / "debug_raw"

# Auth paths
AUTH_DIR = BASE_DIR / "auth"
CONFIG_DIR = BASE_DIR / "config"
CLIENT_SECRETS_PATH = CONFIG_DIR / "client_secrets.json"
TOKEN_PATH = AUTH_DIR / "token.json"

# Skip file
SKIP_FILE = BASE_DIR / "skip.txt"

# Google API scopes
SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
]

# Video MIME types to download from Drive
VIDEO_MIME_TYPES = [
    "video/mp4",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
    "video/webm",
]

# YouTube quota limits
YOUTUBE_DAILY_QUOTA = 10000
YOUTUBE_UPLOAD_COST = 1600
YOUTUBE_MAX_UPLOADS_PER_DAY = YOUTUBE_DAILY_QUOTA // YOUTUBE_UPLOAD_COST  # 6
YOUTUBE_WARN_AT = 5

# Download settings
MAX_CONCURRENT_DOWNLOADS = 3

# OpenAI
OPENAI_MODEL = "gpt-5.1"

# Environment variables
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "")
OPENAI_API_KEY = os.getenv("OPEN_AI_KEY", "")


def ensure_directories():
    """Create all data directories if they don't exist."""
    for d in [
        VIDEOS_DIR,
        AUDIO_DIR,
        TRANSCRIPTIONS_DIR,
        OUTPUTS_DIR,
        JSON_OUTPUTS_DIR,
        PAYLOAD_OUTPUTS_DIR,
        DEBUG_RAW_DIR,
    ]:
        d.mkdir(parents=True, exist_ok=True)
