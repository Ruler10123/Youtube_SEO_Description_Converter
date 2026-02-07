# Setup Guide

## Prerequisites

- Python 3.10+
- ffmpeg in PATH
- Google account with YouTube channel

## 1. Install Dependencies

```bash
pip install -r requirements.txt
```

## 2. Google Cloud Console Setup

### Create Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **Select a project** → **New Project**
3. Name it (e.g., "YouTube Pipeline") → **Create**

### Enable APIs
1. Go to **APIs & Services** → **Library**
2. Search and enable:
   - **Google Drive API**
   - **YouTube Data API v3**

### Configure OAuth (Google Auth Platform)
1. Go to **APIs & Services** → **OAuth consent screen** (opens Google Auth Platform)

2. **Branding** (sidebar):
   - App name: "YouTube Pipeline"
   - User support email: your email
   - Developer contact: your email
   - Save

3. **Audience** (sidebar):
   - User type: **External**
   - Add your Google email as a test user
   - Save

4. **Data Access** (sidebar):
   - Add scopes:
     - `https://www.googleapis.com/auth/drive.readonly`
     - `https://www.googleapis.com/auth/youtube.upload`
   - Save

5. **Clients** (sidebar):
   - Click **Create Client**
   - Application type: **Desktop app**
   - Name: "YouTube Pipeline Desktop"
   - Click **Create**
   - Click **Download JSON**
   - Save as `config/client_secrets.json`

## 3. Google Drive Folder

1. Create a folder in Google Drive for video uploads
2. Open the folder
3. Copy the folder ID from the URL:
   ```
   https://drive.google.com/drive/folders/1aBcDeFgHiJkLmNoPqRsTuVwXyZ
                                          └─────────────────────────────┘
                                                    This is the ID
   ```

## 4. Environment Variables

Create `.env` file in project root:

```
OPEN_AI_KEY=sk-your-openai-api-key
DRIVE_FOLDER_ID=your-folder-id-from-step-3
```

## 5. First Run

```bash
python main.py
```

On first run:
1. Browser opens automatically
2. Sign in with your Google account
3. Click **Continue** (ignore "unverified app" warning for test users)
4. Grant Drive and YouTube permissions
5. Close browser tab when done
6. Pipeline starts automatically

Token is cached in `auth/token.json` for future runs.

## Usage

```bash
# Full pipeline
python main.py

# Skip Google Drive download (use local videos/)
python main.py --skip-download

# Skip YouTube upload (process only)
python main.py --skip-upload

# Run single stage
python main.py --stage download
python main.py --stage extract
python main.py --stage transcribe
python main.py --stage seo
python main.py --stage payload
python main.py --stage upload
```

## Daily Workflow

1. Upload videos to your Google Drive folder
2. Run `python main.py`
3. Videos appear as **unlisted** on YouTube

## Quota Limits

YouTube API allows ~6 uploads per day (1600 units each, 10000 daily quota).
Pipeline warns at 5 uploads and stops at 6.

## Troubleshooting

### "Access blocked: This app's request is invalid"
- Ensure you added your email as a test user in OAuth consent screen

### "File not found: client_secrets.json"
- Download OAuth credentials and save to `config/client_secrets.json`

### "DRIVE_FOLDER_ID not set"
- Add `DRIVE_FOLDER_ID=...` to your `.env` file

### "Daily upload quota reached"
- Wait 24 hours (quota resets at midnight Pacific Time)

### Token expired
- Delete `auth/token.json` and run again to re-authenticate
