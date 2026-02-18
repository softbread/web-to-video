import asyncio
from typing import Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from datetime import datetime

from app.config import settings
from app.models.schemas import (
    CreateVideoRequest,
    VideoResponse,
    RebuildStepRequest,
    StepRebuildResponse,
    VideoProject,
    VideoStatus,
    PageType,
)
from app.models.database import (
    Base,
    ProjectDB,
    KeyFrameDB,
    WireframeDB,
    SceneDB,
    DecisionLogDB,
)
from app.services.scraper import WebScraper
from app.services.analyzer import AIAnalyzer
from app.services.keyframe_generator import KeyframeGenerator
from app.services.wireframe_designer import WireframeDesigner
from app.services.scene_designer import SceneDesigner
from app.services.video_generator import VideoPipeline
from app.services.decision_logger import DecisionLogger

router = APIRouter()

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_project_from_db(project_id: str) -> Optional[ProjectDB]:
    async with async_session() as session:
        result = await session.execute(
            select(ProjectDB).where(ProjectDB.id == project_id)
        )
        return result.scalar_one_or_none()


async def save_project_to_db(project: VideoProject) -> ProjectDB:
    from sqlalchemy import select, delete
    import json

    async with async_session() as session:
        result = await session.execute(
            select(ProjectDB).where(ProjectDB.id == project.id)
        )
        existing = result.scalar_one_or_none()

        scraped_data_dict = None
        if project.scraped_data:
            try:
                scraped_data_dict = json.loads(
                    json.dumps(project.scraped_data.model_dump(mode="json"))
                )
            except:
                scraped_data_dict = None

        analysis_dict = None
        if project.analysis:
            try:
                analysis_dict = json.loads(
                    json.dumps(project.analysis.model_dump(mode="json"))
                )
            except:
                analysis_dict = None

        if existing:
            existing.url = project.url
            existing.status = project.status.value
            existing.scraped_data = scraped_data_dict
            existing.analysis = analysis_dict
            existing.video_url = project.video_url
            existing.duration = str(project.duration)
            existing.video_provider = project.video_provider
            existing.aspect_ratio = project.aspect_ratio
            existing.updated_at = datetime.utcnow()
            db_project = existing

            await session.execute(
                delete(KeyFrameDB).where(KeyFrameDB.project_id == project.id)
            )
            await session.execute(
                delete(WireframeDB).where(WireframeDB.project_id == project.id)
            )
            await session.execute(
                delete(SceneDB).where(SceneDB.project_id == project.id)
            )
        else:
            db_project = ProjectDB(
                id=project.id,
                url=project.url,
                status=project.status.value,
                scraped_data=scraped_data_dict,
                analysis=analysis_dict,
                video_url=project.video_url,
                duration=str(project.duration),
                video_provider=project.video_provider,
                aspect_ratio=project.aspect_ratio,
            )
            session.add(db_project)

        for kf in project.keyframes:
            kf_metadata = None
            if kf.metadata:
                try:
                    kf_metadata = json.loads(json.dumps(kf.metadata))
                except:
                    kf_metadata = None

            db_kf = KeyFrameDB(
                project_id=project.id,
                frame_id=str(kf.frame_id),
                timestamp=str(kf.timestamp),
                prompt=kf.prompt,
                description=kf.description,
                image_url=kf.image_url,
                meta_data=kf_metadata,
            )
            session.add(db_kf)

        for wf in project.wireframes:
            wf_elements = json.loads(json.dumps(wf.elements)) if wf.elements else []
            wf_text = (
                json.loads(json.dumps(wf.text_overlays)) if wf.text_overlays else []
            )
            wf_positions = (
                json.loads(json.dumps(wf.image_positions)) if wf.image_positions else []
            )

            db_wf = WireframeDB(
                project_id=project.id,
                frame_id=str(wf.frame_id),
                layout=wf.layout,
                elements=wf_elements,
                text_overlays=wf_text,
                image_positions=wf_positions,
            )
            session.add(db_wf)

        for sc in project.scenes:
            sc_text_overlays = None
            if sc.text_overlays:
                sc_text_overlays = [to.model_dump() for to in sc.text_overlays]

            db_sc = SceneDB(
                project_id=project.id,
                scene_id=str(sc.scene_id),
                start_time=str(sc.start_time),
                end_time=str(sc.end_time),
                detailed_prompt=sc.detailed_prompt,
                narration_text=sc.narration_text,
                animation_style=sc.animation_style,
                transition=sc.transition,
                text_overlays=sc_text_overlays,
                image_overlays=sc.image_overlays,
            )
            session.add(db_sc)

        await session.commit()
        return db_project


async def update_project_status(
    project_id: str, status: VideoStatus, video_url: Optional[str] = None
):
    async with async_session() as session:
        from sqlalchemy import update

        values = {"status": status.value, "updated_at": datetime.utcnow()}
        if video_url:
            values["video_url"] = video_url

        await session.execute(
            update(ProjectDB).where(ProjectDB.id == project_id).values(**values)
        )
        await session.commit()


async def process_video_pipeline(
    project_id: str,
    url: str,
    duration: float,
    video_provider: str = "minimax",
    aspect_ratio: str = "landscape",
):
    project = VideoProject(
        id=project_id,
        url=url,
        duration=duration,
        video_provider=video_provider,
        aspect_ratio=aspect_ratio,
    )

    try:
        await update_project_status(project_id, VideoStatus.SCRAPING)
        scraper = WebScraper()
        scraped_data = await scraper.scrape(url)
        project.scraped_data = scraped_data
        await save_project_to_db(project)

        await update_project_status(project_id, VideoStatus.ANALYZING)
        analyzer = AIAnalyzer()
        analysis = await analyzer.analyze(scraped_data, project_id)
        project.analysis = analysis
        await save_project_to_db(project)

        await update_project_status(project_id, VideoStatus.GENERATING_KEYFRAMES)
        keyframe_gen = KeyframeGenerator()
        keyframes = await keyframe_gen.generate(
            scraped_data, analysis, project_id, duration
        )
        project.keyframes = keyframes
        await save_project_to_db(project)

        await update_project_status(project_id, VideoStatus.DESIGNING_WIREFRAMES)
        wireframe_designer = WireframeDesigner()
        wireframes = await wireframe_designer.design(keyframes, project_id)
        project.wireframes = wireframes
        await save_project_to_db(project)

        await update_project_status(project_id, VideoStatus.DESIGNING_SCENES)
        scene_designer = SceneDesigner()
        scenes = await scene_designer.design(
            keyframes, wireframes, analysis.page_type, project_id, duration
        )
        project.scenes = scenes
        await save_project_to_db(project)

        await update_project_status(project_id, VideoStatus.GENERATING_VIDEO)
        video_gen = VideoPipeline(
            video_provider=video_provider, aspect_ratio=aspect_ratio
        )
        video_url = await video_gen.generate_video(
            scenes,
            keyframes,
            project_id,
            f"output/{project_id}",
            scraped_data=scraped_data,
        )
        project.video_url = video_url

        await update_project_status(project_id, VideoStatus.COMPLETED, video_url)
        project.status = VideoStatus.COMPLETED
        await save_project_to_db(project)

    except Exception as e:
        import traceback

        error_trace = traceback.format_exc()

        await update_project_status(project_id, VideoStatus.FAILED)
        project.status = VideoStatus.FAILED

        decision_logger = DecisionLogger()
        await decision_logger.log(
            project_id=project_id,
            step="error",
            prompt="Pipeline error",
            response={"error": str(e), "trace": error_trace[:2000]},
            reasoning="Video generation pipeline failed",
        )
        raise


@router.post("/videos", response_model=VideoResponse)
async def create_video(request: CreateVideoRequest, background_tasks: BackgroundTasks):
    import uuid

    project_id = str(uuid.uuid4())

    project = VideoProject(
        id=project_id,
        url=request.url,
        duration=request.duration,
        video_provider=request.video_provider,
        aspect_ratio=request.aspect_ratio,
    )
    await save_project_to_db(project)

    background_tasks.add_task(
        process_video_pipeline,
        project_id,
        request.url,
        request.duration,
        request.video_provider,
        request.aspect_ratio,
    )

    return VideoResponse(
        id=project_id, status=VideoStatus.PENDING, message="Video generation started"
    )


@router.get("/videos/{project_id}", response_model=VideoResponse)
async def get_video_status(project_id: str):
    project = await get_project_from_db(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return VideoResponse(
        id=project_id,
        status=VideoStatus(project.status),
        message="Project found",
        video_url=project.video_url,
    )


@router.get("/videos/{project_id}/details")
async def get_video_details(project_id: str):
    project = await get_project_from_db(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    decision_logger = DecisionLogger()
    decisions = await decision_logger.get_decisions(project_id)

    return {
        "id": project_id,
        "url": project.url,
        "status": project.status,
        "video_url": project.video_url,
        "scraped_data": project.scraped_data,
        "analysis": project.analysis,
        "decision_logs": [
            decision_logger.format_decision_for_rebuild(d) for d in decisions
        ],
    }


@router.get("/videos/{project_id}/decisions")
async def get_decisions(project_id: str):
    decision_logger = DecisionLogger()
    decisions = await decision_logger.get_decisions(project_id)

    return {
        "project_id": project_id,
        "decisions": [
            decision_logger.format_decision_for_rebuild(d) for d in decisions
        ],
    }


@router.post("/videos/rebuild", response_model=StepRebuildResponse)
async def rebuild_from_step(request: RebuildStepRequest):
    import uuid

    original_project = await get_project_from_db(request.project_id)

    if not original_project:
        raise HTTPException(status_code=404, detail="Original project not found")

    decision_logger = DecisionLogger()
    step_decision = await decision_logger.get_decision_by_step(
        request.project_id, request.step
    )

    if not step_decision:
        raise HTTPException(status_code=404, detail="Step not found in decision logs")

    prompt_to_use = request.modified_prompt or step_decision.prompt

    new_project_id = str(uuid.uuid4())
    new_project = VideoProject(
        id=new_project_id,
        url=original_project.url,
        duration=float(original_project.duration),
    )

    await decision_logger.log(
        project_id=new_project_id,
        step=f"rebuild_from_{request.step}",
        prompt=prompt_to_use,
        response={"original_project": request.project_id, "step": request.step},
        reasoning=f"Rebuilding from step '{request.step}' with modified prompt",
    )

    return StepRebuildResponse(
        success=True,
        message=f"Rebuild initiated from step '{request.step}'",
        new_project=new_project,
    )


@router.get("/projects")
async def list_projects():
    async with async_session() as session:
        from sqlalchemy import select, desc

        result = await session.execute(
            select(ProjectDB).order_by(desc(ProjectDB.created_at)).limit(50)
        )
        projects = result.scalars().all()

        return {
            "projects": [
                {
                    "id": p.id,
                    "url": p.url,
                    "status": p.status,
                    "video_url": p.video_url,
                    "video_provider": p.video_provider,
                    "aspect_ratio": p.aspect_ratio,
                    "duration": p.duration,
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in projects
            ]
        }


@router.get("/health")
async def health_check():
    return {"status": "healthy"}
