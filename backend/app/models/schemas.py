from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class PageType(str, Enum):
    PRODUCT = "product"
    SERVICE = "service"
    ARTICLE = "article"
    LANDING = "landing"
    UNKNOWN = "unknown"


class VideoStatus(str, Enum):
    PENDING = "pending"
    SCRAPING = "scraping"
    ANALYZING = "analyzing"
    GENERATING_KEYFRAMES = "generating_keyframes"
    DESIGNING_WIREFRAMES = "designing_wireframes"
    DESIGNING_SCENES = "designing_scenes"
    GENERATING_VIDEO = "generating_video"
    COMPLETED = "completed"
    FAILED = "failed"


VideoProvider = Literal["minimax", "zhipu"]
AspectRatio = Literal["landscape", "portrait"]


class ScrapedData(BaseModel):
    url: str
    title: str
    description: Optional[str] = None
    content: str
    images: List[str] = []
    metadata: Dict[str, Any] = {}
    scraped_at: datetime = Field(default_factory=datetime.utcnow)


class PageAnalysis(BaseModel):
    page_type: PageType
    confidence: float
    key_info: Dict[str, Any]
    product_info: Optional[Dict[str, Any]] = None
    service_info: Optional[Dict[str, Any]] = None
    target_audience: Optional[str] = None
    tone: Optional[str] = None


class KeyFrame(BaseModel):
    frame_id: int
    timestamp: float
    prompt: str
    description: str
    image_url: Optional[str] = None
    metadata: Dict[str, Any] = {}


class Wireframe(BaseModel):
    frame_id: int
    layout: str
    elements: List[Dict[str, Any]]
    text_overlays: List[str] = []
    image_positions: List[Dict[str, Any]] = []


class TextOverlay(BaseModel):
    text: str
    position: str = "bottom"  # top, center, bottom
    font_size: int = 48
    color: str = "white"
    stroke_color: str = "black"
    stroke_width: int = 2
    animation: str = "fade"  # fade, slide-left, slide-right, none
    start_offset: float = 0.0
    duration: Optional[float] = None


class Scene(BaseModel):
    scene_id: int
    start_time: float
    end_time: float
    keyframe_id: Optional[int] = None
    wireframe_id: Optional[int] = None
    detailed_prompt: str
    narration_text: Optional[str] = None
    animation_style: str
    transition: str
    text_overlays: List[TextOverlay] = []
    image_overlays: List[Dict[str, Any]] = []


class DecisionLog(BaseModel):
    step: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    prompt: str
    response: Any
    reasoning: str
    metadata: Dict[str, Any] = {}


class VideoProject(BaseModel):
    id: str
    url: str
    status: VideoStatus = VideoStatus.PENDING
    scraped_data: Optional[ScrapedData] = None
    analysis: Optional[PageAnalysis] = None
    keyframes: List[KeyFrame] = []
    wireframes: List[Wireframe] = []
    scenes: List[Scene] = []
    decision_logs: List[DecisionLog] = []
    video_url: Optional[str] = None
    duration: float = 20.0
    video_provider: VideoProvider = "minimax"
    aspect_ratio: AspectRatio = "landscape"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class CreateVideoRequest(BaseModel):
    url: str
    duration: float = 20.0
    video_provider: VideoProvider = "minimax"
    aspect_ratio: AspectRatio = "landscape"


class RebuildStepRequest(BaseModel):
    project_id: str
    step: str
    modified_prompt: Optional[str] = None


class VideoResponse(BaseModel):
    id: str
    status: VideoStatus
    message: str
    video_url: Optional[str] = None


class StepRebuildResponse(BaseModel):
    success: bool
    message: str
    new_project: Optional[VideoProject] = None
