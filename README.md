# WebToVideo - AI-Powered Web Page to Video Generator

An AI-driven web application that transforms any webpage into a compelling marketing video with voice narration, subtitles, and background music.

## Features

- **Intelligent Page Analysis**: Automatically detects page type (product/service/article/landing)
- **Multi-Provider Video Generation**: Choose between MiniMax or ZhipuAI (CogVideoX)
- **Aspect Ratio Support**: Landscape (16:9) or Portrait (9:16)
- **Voice Narration**: TTS generated narration that matches video duration
- **Text Overlays**: Clean text composited on video (not AI-generated, avoiding text distortion)
- **Background Music**: Music with fade-out effect
- **Subtitles**: SRT and VTT subtitle files generated automatically
- **Decision Logging**: All AI prompts and decisions logged for reproducibility
- **Step Rebuild**: Modify prompts and rebuild from any pipeline step

## Architecture

```
WebToVideo/
├── backend/
│   ├── app/
│   │   ├── api/routes.py              # FastAPI endpoints
│   │   ├── config.py                  # Environment configuration
│   │   ├── main.py                    # FastAPI application
│   │   ├── models/
│   │   │   ├── schemas.py             # Pydantic models
│   │   │   └── database.py            # SQLAlchemy models
│   │   └── services/
│   │       ├── scraper.py             # Web scraping
│   │       ├── analyzer.py            # AI page analysis
│   │       ├── keyframe_generator.py  # Keyframe descriptions
│   │       ├── wireframe_designer.py  # Layout design
│   │       ├── scene_designer.py      # Scene & text overlay design
│   │       ├── gemini_image_generator.py    # Gemini keyframe images
│   │       ├── minimax_video_generator.py   # MiniMax I2V
│   │       ├── zhipu_video_generator.py     # ZhipuAI CogVideoX
│   │       ├── minimax_tts.py               # MiniMax TTS
│   │       ├── text_overlay_service.py      # MoviePy text compositing
│   │       ├── subtitle_generator.py        # SRT/VTT generation
│   │       ├── music_service.py             # Background music
│   │       ├── video_generator.py           # Pipeline orchestration
│   │       └── decision_logger.py           # Prompt logging
│   ├── music/
│   │   └── Modern Life & Vibe.mp3     # Local background music
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── ProjectsListPage.tsx   # Project showcase
│   │   │   ├── ProjectDetailPage.tsx  # Video, analysis, thinking logs
│   │   │   └── CreateVideoPage.tsx    # Video creation form
│   │   ├── services/api.ts            # API client
│   │   └── index.css                  # Styles
│   └── package.json
└── README.md
```

## Pipeline Flow

1. **Scraping**: Extracts title, description, content, images, and metadata
2. **Analysis**: Uses Gemini to classify page type (product/service/article/landing)
3. **Keyframe Generation**: Creates visual frame descriptions (NO text in prompts)
4. **Wireframe Design**: Designs layout and element positioning
5. **Scene Design**: Creates detailed prompts + text overlays + narration text
6. **Image Generation**: Gemini generates clean keyframe images
7. **Video Generation**: MiniMax/ZhipuAI generates video clips from keyframes
8. **Video Stitching**: Combines clips into single video
9. **Text Overlay**: MoviePy composites text onto video
10. **Voice Generation**: MiniMax TTS generates narration audio
11. **Subtitle Generation**: Creates SRT/VTT files
12. **Music Addition**: Adds background music with fade-out
13. **Final Output**: Combined video with voice, music, subtitles

## Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- Gemini API key (for text & image generation)
- MiniMax API key + Group ID (for video + TTS)
- ZhipuAI API key (optional, for ZhipuAI video generation)
- ImageMagick + Ghostscript (for text overlays)

### Backend Setup

```bash
cd backend

# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install ImageMagick and Ghostscript (macOS)
brew install imagemagick ghostscript

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

### Configuration

Create a `.env` file in the backend directory:

```env
GEMINI_API_KEY=your_gemini_api_key
MINIMAX_API_KEY=your_minimax_api_key
MINIMAX_GROUP_ID=your_minimax_group_id
ZHIPU_API_KEY=your_zhipu_api_key
DATABASE_URL=sqlite+aiosqlite:///./webtovideo.db
```

## Running the Application

### Start Backend

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --port 8000 --host 0.0.0.0
```

### Start Frontend

```bash
cd frontend
npm run dev
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/videos` | POST | Create a new video from URL |
| `/api/videos/{project_id}` | GET | Get video status |
| `/api/videos/{project_id}/details` | GET | Get full project details |
| `/api/videos/{project_id}/decisions` | GET | Get decision logs |
| `/api/videos/rebuild` | POST | Rebuild from a specific step |
| `/api/projects` | GET | List all projects |
| `/api/health` | GET | Health check |

## Output Files

For each project, the following files are generated:

```
output/
├── videos/{project_id}/
│   ├── scene_0.mp4, scene_1.mp4, ...   # Individual scene videos
│   ├── stitched_video.mp4              # Combined video (no audio)
│   ├── with_text_xxx.mp4               # Video with text overlays
│   └── final_xxx.mp4                   # Final video with audio
├── audio/{project_id}/
│   └── scene_0.mp3, scene_1.mp3, ...   # TTS audio files
├── subtitles/{project_id}/
│   ├── subtitles.srt                   # SRT format
│   └── subtitles.vtt                   # VTT format
├── keyframes/{project_id}/
│   └── keyframe_0.png, ...             # Generated keyframe images
└── music/{project_id}/
    └── final_with_music_xxx.mp4        # Intermediate with music
```

## Text Overlay Strategy

AI video generators cannot accurately render text. Our approach:

1. **Generate keyframes WITHOUT text** - Prompts describe only visual elements
2. **Generate AI video from clean keyframe** - Video has no text distortion
3. **Composite text with MoviePy** - Clean, accurate text overlays

Text overlay data is generated separately in `scene_designer.py` with position, font, color, and animation settings.

## Narration Timing

- Speaking rate: ~2.5 words per second
- Narration text is generated proportional to scene duration
- Voice audio is padded with silence if shorter than video
- Total voice duration should be slightly shorter than video for best results

## Decision Logs & Reproducibility

Every step logs:
- The prompt sent to AI
- The response received
- Reasoning for decisions
- Timestamp and metadata

You can:
1. View all decision logs in the UI
2. Edit any prompt
3. Rebuild from that step with modified prompt

## Tech Stack

- **Backend**: FastAPI, SQLAlchemy, httpx, MoviePy
- **Frontend**: React, TypeScript, Vite, React Router
- **AI Text/Images**: Gemini 3 Flash (text), Gemini 3 Pro (images)
- **AI Video**: MiniMax Hailuo 2.3 or ZhipuAI CogVideoX-3
- **TTS**: MiniMax TTS (speech-02-hd)
- **Database**: SQLite (async with aiosqlite)

## Dependencies

### Python
```
fastapi
uvicorn
sqlalchemy
aiosqlite
httpx
pydantic
pydantic-settings
google-genai
zai
moviepy
Pillow
python-multipart
```

### System
- ImageMagick 7.x
- Ghostscript

## License

MIT
