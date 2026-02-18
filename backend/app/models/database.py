from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from datetime import datetime
import uuid


class Base(DeclarativeBase):
    pass


def generate_uuid():
    return str(uuid.uuid4())


class ProjectDB(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    url = Column(String(2048), nullable=False)
    status = Column(String(50), nullable=False, default="pending")
    scraped_data = Column(JSON, nullable=True)
    analysis = Column(JSON, nullable=True)
    video_url = Column(String(2048), nullable=True)
    duration = Column(String(10), default="20.0")
    video_provider = Column(String(20), default="minimax")
    aspect_ratio = Column(String(20), default="landscape")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    keyframes = relationship(
        "KeyFrameDB", back_populates="project", cascade="all, delete-orphan"
    )
    wireframes = relationship(
        "WireframeDB", back_populates="project", cascade="all, delete-orphan"
    )
    scenes = relationship(
        "SceneDB", back_populates="project", cascade="all, delete-orphan"
    )
    decision_logs = relationship(
        "DecisionLogDB", back_populates="project", cascade="all, delete-orphan"
    )


class KeyFrameDB(Base):
    __tablename__ = "keyframes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    frame_id = Column(String(10), nullable=False)
    timestamp = Column(String(10), nullable=False)
    prompt = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    image_url = Column(String(2048), nullable=True)
    meta_data = Column(JSON, nullable=True)

    project = relationship("ProjectDB", back_populates="keyframes")


class WireframeDB(Base):
    __tablename__ = "wireframes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    frame_id = Column(String(10), nullable=False)
    layout = Column(Text, nullable=False)
    elements = Column(JSON, nullable=True)
    text_overlays = Column(JSON, nullable=True)
    image_positions = Column(JSON, nullable=True)

    project = relationship("ProjectDB", back_populates="wireframes")


class SceneDB(Base):
    __tablename__ = "scenes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    scene_id = Column(String(10), nullable=False)
    start_time = Column(String(10), nullable=False)
    end_time = Column(String(10), nullable=False)
    keyframe_id = Column(String(36), nullable=True)
    wireframe_id = Column(String(36), nullable=True)
    detailed_prompt = Column(Text, nullable=False)
    narration_text = Column(Text, nullable=True)
    animation_style = Column(String(100), nullable=True)
    transition = Column(String(100), nullable=True)
    text_overlays = Column(JSON, nullable=True)
    image_overlays = Column(JSON, nullable=True)

    project = relationship("ProjectDB", back_populates="scenes")


class DecisionLogDB(Base):
    __tablename__ = "decision_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    step = Column(String(100), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    prompt = Column(Text, nullable=False)
    response = Column(JSON, nullable=True)
    reasoning = Column(Text, nullable=True)
    meta_data = Column(JSON, nullable=True)

    project = relationship("ProjectDB", back_populates="decision_logs")
