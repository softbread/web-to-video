from typing import List, Optional
from pathlib import Path
from app.models.schemas import Scene, TextOverlay
from app.services.decision_logger import DecisionLogger
import os

# Configure ImageMagick for MoviePy
try:
    from moviepy.config import change_settings

    change_settings({"IMAGEMAGICK_BINARY": "/opt/homebrew/bin/magick"})
except Exception:
    pass


class TextOverlayService:
    def __init__(self):
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/videos")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def apply_overlays_to_video(
        self,
        video_path: str,
        scenes: List[Scene],
        project_id: str,
    ) -> str:
        if not any(scene.text_overlays for scene in scenes):
            return video_path

        await self.decision_logger.log(
            project_id=project_id,
            step="apply_text_overlays_start",
            prompt=f"Applying text overlays to video",
            response={"video_path": video_path, "scenes": len(scenes)},
            reasoning="Starting text overlay compositing",
        )

        try:
            from moviepy.editor import (
                VideoFileClip,
                TextClip,
                CompositeVideoClip,
            )
            import uuid

            video = VideoFileClip(video_path)
            text_clips = []

            for scene in scenes:
                if scene.text_overlays:
                    scene_duration = scene.end_time - scene.start_time
                    for overlay in scene.text_overlays:
                        text_clip = self._create_text_clip(
                            overlay=overlay,
                            video=video,
                            start_time=scene.start_time,
                            duration=scene_duration,
                        )
                        if text_clip:
                            text_clips.append(text_clip)

            if not text_clips:
                video.close()
                return video_path

            final_video = CompositeVideoClip([video] + text_clips)

            project_dir = self.output_dir / project_id
            project_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(project_dir / f"with_text_{uuid.uuid4().hex[:8]}.mp4")

            final_video.write_videofile(
                output_path,
                fps=24,
                codec="libx264",
                audio_codec="aac",
                verbose=False,
                logger=None,
            )

            video.close()
            final_video.close()
            for tc in text_clips:
                tc.close()

            await self.decision_logger.log(
                project_id=project_id,
                step="apply_text_overlays_complete",
                prompt="Text overlays applied",
                response={"output_path": output_path, "text_clips": len(text_clips)},
                reasoning="Successfully composited text overlays onto video",
            )

            return output_path

        except Exception as e:
            await self.decision_logger.log(
                project_id=project_id,
                step="apply_text_overlays_error",
                prompt="Apply text overlays",
                response={"error": str(e)},
                reasoning=f"Failed to apply text overlays: {str(e)}",
            )
            return video_path

    def _create_text_clip(
        self,
        overlay: TextOverlay,
        video: "VideoFileClip",
        start_time: float,
        duration: float,
    ) -> Optional["TextClip"]:
        try:
            from moviepy.editor import TextClip

            font_size = self._calculate_font_size(overlay.font_size, video.size)
            position = self._get_position(
                overlay.position, video.size, overlay.font_size
            )

            text_clip = TextClip(
                txt=overlay.text,
                fontsize=font_size,
                color=overlay.color,
                stroke_color=overlay.stroke_color,
                stroke_width=overlay.stroke_width,
                font="Arial",
                method="caption",
                size=(int(video.size[0] * 0.9), None),
                align="center",
            )

            text_clip = text_clip.set_position(position)
            text_clip = text_clip.set_start(start_time + overlay.start_offset)

            clip_duration = overlay.duration if overlay.duration else duration
            text_clip = text_clip.set_duration(min(clip_duration, duration))

            text_clip = self._apply_animation(text_clip, overlay.animation, start_time)

            return text_clip

        except Exception as e:
            return None

    def _calculate_font_size(self, base_size: int, video_size: tuple) -> int:
        width, height = video_size
        if width > height:
            scale = width / 1920
        else:
            scale = height / 1080
        return max(int(base_size * scale), 24)

    def _get_position(self, position: str, video_size: tuple, font_size: int) -> tuple:
        width, height = video_size
        margin = font_size + 20

        if position == "top":
            return ("center", margin)
        elif position == "center":
            return ("center", "center")
        elif position == "bottom":
            return ("center", height - margin * 2)
        else:
            return ("center", "center")

    def _apply_animation(
        self, text_clip: "TextClip", animation: str, start_time: float
    ) -> "TextClip":
        if animation == "fade":
            text_clip = text_clip.crossfadein(0.5).crossfadeout(0.5)
        elif animation == "slide-left":
            text_clip = text_clip.set_position(
                lambda t: (
                    ("center", text_clip.size[1] + 50)
                    if t < start_time + 0.3
                    else ("center", "center")
                )
            )
        elif animation == "slide-right":
            text_clip = text_clip.set_position(
                lambda t: (
                    ("center", -50) if t < start_time + 0.3 else ("center", "center")
                )
            )
        return text_clip
