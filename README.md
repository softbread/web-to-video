# WebToVideo - AI-Powered Web Page to Video Generator

An AI-driven web application that transforms any webpage into a compelling ~20 second video.

## Features

- **Intelligent Page Analysis**: Automatically detects if a page is a product page or service page
- **Multi-Stage Pipeline**: 
  1. Scrapes and analyzes webpage content
  2. Generates keyframes based on page type
  3. Designs wireframes for each frame
  4. Creates detailed scene descriptions
  5. Produces final video via Gemini API image generation
- **Decision Logging**: Saves all prompts and decisions for reproducibility
- **Step Rebuild**: Modify prompts and rebuild from any pipeline step

## Architecture

```
WebToVideo/
├── backend/
│   ├── app/
│   │   ├── api/routes.py          # FastAPI endpoints
│   │   ├── config.py               # Environment configuration
│   │   ├── main.py                 # FastAPI application
│   │   ├── models/
│   │   │   ├── schemas.py          # Pydantic models
│   │   │   └── database.py         # SQLAlchemy models
│   │   └── services/
│   │       ├── scraper.py          # Web scraping service
│   │       ├── analyzer.py         # AI page analysis
│   │       ├── keyframe_generator.py
│   │       ├── wireframe_designer.py
│   │       ├── scene_designer.py
    │   │       ├── gemini_image_generator.py  # Gemini keyframe images
    │   │       ├── minimax_video_generator.py  # MiniMax video clips
    │   │       ├── video_generator.py          # Pipeline orchestration
│   │       └── decision_logger.py  # Prompt logging
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                 # Main React component
│   │   ├── services/api.ts         # API client
│   │   └── index.css               # Styles
│   └── package.json
└── README.md
```

## Pipeline Flow

1. **Scraping**: Extracts title, description, content, images, and metadata
2. **Analysis**: Uses GPT-4 to classify page type (product/service/article/landing)
3. **Keyframe Generation**: Creates visual frame descriptions based on page type
4. **Wireframe Design**: Designs layout and element positioning
5. **Scene Design**: Adds animations, transitions, and detailed prompts
6. **Image Generation**: Uses Gemini API to generate keyframe images
7. **Video Generation**: Uses MiniMax API to generate scene video clips
8. **Stitching**: Combines video clips into final output

## Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- Gemini API key (for text & image generation)
- MiniMax API key (for image-to-video generation)

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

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
DATABASE_URL=sqlite+aiosqlite:///./webtovideo.db
```

## Running the Application

### Start Backend

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

### Start Frontend

```bash
cd frontend
npm run dev
```

The application will be available at `http://localhost:3000`

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/videos` | POST | Create a new video from URL |
| `/api/videos/{project_id}` | GET | Get video status |
| `/api/videos/{project_id}/details` | GET | Get full project details |
| `/api/videos/{project_id}/decisions` | GET | Get decision logs |
| `/api/videos/rebuild` | POST | Rebuild from a specific step |
| `/api/health` | GET | Health check |

## Product vs Service Page Handling

### Product Pages
- Showcase product images and features
- Highlight benefits and use cases
- Include pricing and CTA
- Lifestyle/usage scenarios

### Service Pages
- Problem/solution narrative
- Service process visualization
- Customer success scenarios
- Trust and credibility elements

## Decision Logs & Reproducibility

Every step of the pipeline logs:
- The prompt sent to AI
- The response received
- Reasoning for decisions
- Timestamp and metadata

You can:
1. View all decision logs in the UI
2. Edit any prompt
3. Rebuild from that step with modified prompt

## Tech Stack

- **Backend**: FastAPI, SQLAlchemy, OpenAI SDK
- **Frontend**: React, TypeScript, Vite
- **AI**: Gemini 3 Flash (text), Gemini 3 Pro (images), MiniMax Hailuo (video)
- **Database**: SQLite (async)

## License

MIT
