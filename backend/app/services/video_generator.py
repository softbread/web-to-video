import asyncio
from typing import List, Optional
from pathlib import Path
from app.models.schemas import Scene, KeyFrame, ScrapedData, VideoProvider, AspectRatio
from app.services.gemini_image_generator import GeminiKeyFrameGenerator
from app.services.minimax_video_generator import MiniMaxVideoGenerator
from app.services.zhipu_video_generator import ZhipuVideoGenerator
from app.services.minimax_tts import MiniMaxTTS
from app.services.subtitle_generator import SubtitleGenerator
from app.services.music_service import MusicService
from app.services.text_overlay_service import TextOverlayService
from app.services.decision_logger import DecisionLogger
import httpx
import os


class VideoPipeline:
    def __init__(
        self,
        video_provider: VideoProvider = "minimax",
        aspect_ratio: AspectRatio = "landscape",
    ):
        self.gemini_generator = GeminiKeyFrameGenerator(aspect_ratio=aspect_ratio)
        self.video_provider = video_provider
        self.aspect_ratio = aspect_ratio

        if video_provider == "zhipu":
            self.video_generator = ZhipuVideoGenerator(aspect_ratio=aspect_ratio)
        else:
            self.video_generator = MiniMaxVideoGenerator(aspect_ratio=aspect_ratio)

        self.tts_service = MiniMaxTTS()
        self.subtitle_generator = SubtitleGenerator()
        self.music_service = MusicService()
        self.text_overlay_service = TextOverlayService()
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/videos")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_video(
        self,
        scenes: List[Scene],
        keyframes: List[KeyFrame],
        project_id: str,
        output_path: str,
        scraped_data: Optional[ScrapedData] = None,
        use_google_search: bool = False,
        add_voice: bool = True,
        add_subtitles: bool = True,
        add_music: bool = True,
    ) -> Optional[str]:
        await self.decision_logger.log(
            project_id=project_id,
            step="video_pipeline_start",
            prompt=f"Starting video pipeline for {len(scenes)} scenes",
            response={
                "status": "starting",
                "provider": self.video_provider,
                "aspect_ratio": self.aspect_ratio,
                "voice": add_voice,
                "subtitles": add_subtitles,
                "music": add_music,
            },
            reasoning=f"Beginning full video pipeline with TTS, subtitles, and music",
        )

        # Generate keyframe images
        keyframe_images = await self.gemini_generator.generate_keyframe_images(
            keyframes=keyframes,
            project_id=project_id,
            scraped_data=scraped_data,
            use_google_search=use_google_search,
        )

        valid_images = [(i, p) for i, p in enumerate(keyframe_images) if p]
        if not valid_images:
            raise Exception("No keyframe images were successfully generated")

        # Generate scene videos
        scene_video_urls = await self.video_generator.generate_scene_videos(
            scenes, keyframe_images, project_id
        )

        valid_videos = [u for u in scene_video_urls if u]
        if not valid_videos:
            raise Exception("No scene videos were successfully generated")

        # Stitch videos together
        if len(valid_videos) == 1:
            stitched_video = valid_videos[0]
        else:
            stitched_video = await self._stitch_videos(valid_videos, project_id)

        # Apply text overlays
        video_with_text = await self.text_overlay_service.apply_overlays_to_video(
            stitched_video, scenes, project_id
        )

        # Generate voice for each scene
        voice_paths = []
        if add_voice:
            scene_texts = [
                scene.narration_text or scene.detailed_prompt for scene in scenes
            ]
            voice_paths = await self.tts_service.generate_voices_for_scenes(
                scene_texts, project_id
            )

        # Generate subtitles
        subtitle_path = None
        vtt_path = None
        if add_subtitles:
            subtitle_path = await self.subtitle_generator.generate_subtitles(
                scenes, project_id
            )
            vtt_path = await self.subtitle_generator.generate_vtt(scenes, project_id)

        # Combine video with voice and music
        final_video = await self._combine_audio_video(
            video_with_text, voice_paths, project_id, add_music=add_music
        )

        # Generate accessible URL
        final_video_url = self._get_accessible_url(final_video, project_id)

        await self.decision_logger.log(
            project_id=project_id,
            step="video_pipeline_complete",
            prompt="Video pipeline completed",
            response={
                "final_video_url": final_video_url,
                "subtitle_path": subtitle_path,
                "vtt_path": vtt_path,
            },
            reasoning=f"Successfully generated final video with audio and subtitles",
        )

        return final_video_url

    async def _combine_audio_video(
        self,
        video_path: str,
        voice_paths: List[Optional[str]],
        project_id: str,
        add_music: bool = True,
    ) -> str:
        try:
            from moviepy.editor import (
                VideoFileClip,
                AudioFileClip,
                CompositeAudioClip,
                concatenate_audioclips,
                AudioClip,
            )

            video = VideoFileClip(video_path)
            final_audio = None

            # Add voice audio if available
            valid_voices = [p for p in voice_paths if p and os.path.exists(p)]
            if valid_voices:
                voice_clips = []
                for i, voice_path in enumerate(valid_voices):
                    if voice_path and os.path.exists(voice_path):
                        clip = AudioFileClip(voice_path)
                        voice_clips.append(clip)

                if voice_clips:
                    voice_audio = concatenate_audioclips(voice_clips)

                    # Pad voice with silence if shorter than video
                    if voice_audio.duration < video.duration:
                        silence_duration = video.duration - voice_audio.duration
                        silence = AudioClip(lambda t: 0, duration=silence_duration)
                        voice_audio = concatenate_audioclips([voice_audio, silence])

                    final_audio = voice_audio

            # Add background music
            if add_music:
                video_with_music = await self.music_service.add_background_music(
                    video_path, project_id, use_local=True
                )
                if video_with_music != video_path:
                    video.close()
                    video = VideoFileClip(video_with_music)

                    if final_audio and video.audio:
                        # Mix voice with music
                        music_audio = video.audio.volumex(0.2)
                        final_audio = CompositeAudioClip(
                            [final_audio.volumex(1.0), music_audio]
                        )
                    elif video.audio:
                        final_audio = video.audio

            # Create final video with combined audio
            if final_audio:
                import uuid

                project_dir = self.output_dir / project_id
                project_dir.mkdir(parents=True, exist_ok=True)

                output_path = str(project_dir / f"final_{uuid.uuid4().hex[:8]}.mp4")

                video = video.set_audio(final_audio.set_duration(video.duration))
                video.write_videofile(
                    output_path,
                    fps=24,
                    codec="libx264",
                    audio_codec="aac",
                    verbose=False,
                    logger=None,
                )

                video.close()
                return output_path

            video.close()
            return video_path

        except Exception as e:
            await self.decision_logger.log(
                project_id=project_id,
                step="audio_combine_error",
                prompt="Combine audio and video",
                response={"error": str(e)},
                reasoning=f"Failed to combine audio: {str(e)}",
            )
            return video_path

    def _get_accessible_url(self, video_path: str, project_id: str) -> str:
        # Convert local path to accessible URL
        if video_path.startswith("output/"):
            return f"/{video_path}"
        elif video_path.startswith("/"):
            # Extract relative path from output directory
            if "output" in video_path:
                idx = video_path.index("output")
                return f"/{video_path[idx:]}"

        # If it's already a URL, return as-is
        if video_path.startswith("http"):
            return video_path

        # Copy to output directory and return URL
        import shutil

        project_dir = self.output_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        filename = os.path.basename(video_path)
        dest_path = str(project_dir / filename)

        if os.path.exists(video_path) and video_path != dest_path:
            shutil.copy2(video_path, dest_path)

        return f"/output/videos/{project_id}/{filename}"

    async def _stitch_videos(self, video_urls: List[str], project_id: str) -> str:
        project_dir = self.output_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        local_paths = []
        async with httpx.AsyncClient(timeout=120.0, verify=False) as client:
            for i, url in enumerate(video_urls):
                try:
                    response = await client.get(url)
                    if response.status_code == 200:
                        local_path = str(project_dir / f"scene_{i}.mp4")
                        with open(local_path, "wb") as f:
                            f.write(response.content)
                        local_paths.append(local_path)
                except Exception as e:
                    await self.decision_logger.log(
                        project_id=project_id,
                        step=f"download_video_error_{i}",
                        prompt=f"Download video from {url}",
                        response={"error": str(e)},
                        reasoning=f"Failed to download scene video {i}",
                    )

        if not local_paths:
            raise Exception("Failed to download any videos for stitching")

        if len(local_paths) == 1:
            return local_paths[0]

        final_path = str(project_dir / "stitched_video.mp4")

        try:
            from moviepy.editor import concatenate_videoclips, VideoFileClip

            clips = [VideoFileClip(p) for p in local_paths]
            final_clip = concatenate_videoclips(clips, method="compose")
            final_clip.write_videofile(
                final_path,
                fps=24,
                codec="libx264",
                audio=False,
                verbose=False,
                logger=None,
            )

            for clip in clips:
                clip.close()

            await self.decision_logger.log(
                project_id=project_id,
                step="video_stitching_complete",
                prompt=f"Stitched {len(local_paths)} videos",
                response={"final_path": final_path},
                reasoning=f"Successfully stitched videos into final output",
            )

            return final_path

        except ImportError:
            await self.decision_logger.log(
                project_id=project_id,
                step="video_stitching_fallback",
                prompt="MoviePy not available, returning first video",
                response={"video_path": local_paths[0]},
                reasoning="MoviePy not installed, using first video as fallback",
            )
            return local_paths[0]
        except Exception as e:
            await self.decision_logger.log(
                project_id=project_id,
                step="video_stitching_error",
                prompt="Stitch videos together",
                response={"error": str(e)},
                reasoning=f"Failed to stitch videos: {str(e)}",
            )
            return local_paths[0]


def get_video_generator(
    video_provider: VideoProvider = "minimax",
    aspect_ratio: AspectRatio = "landscape",
):
    return VideoPipeline(video_provider=video_provider, aspect_ratio=aspect_ratio)
