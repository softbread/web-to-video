from typing import Optional
from pathlib import Path
from app.services.decision_logger import DecisionLogger
import os


class MusicService:
    def __init__(self):
        self.decision_logger = DecisionLogger()
        self.music_dir = Path("music")
        self.output_dir = Path("output/music")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Default local music file
        self.local_music_file = self.music_dir / "Modern Life & Vibe.mp3"

        # Music segment for local dev (11s to 32s = 21 seconds)
        self.local_start_time = 11.0
        self.local_end_time = 32.0

    async def add_background_music(
        self, video_path: str, project_id: str, use_local: bool = True
    ) -> str:
        if use_local and self.local_music_file.exists():
            return await self._add_local_music(video_path, project_id)
        else:
            return await self._generate_music_with_minimax(video_path, project_id)

    async def _add_local_music(self, video_path: str, project_id: str) -> str:
        await self.decision_logger.log(
            project_id=project_id,
            step="add_local_music",
            prompt=f"Adding local music from {self.local_music_file}",
            response={"status": "processing"},
            reasoning=f"Using local music from {self.local_start_time}s to {self.local_end_time}s",
        )

        try:
            from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip
            import uuid

            video = VideoFileClip(video_path)
            video_duration = video.duration

            music = AudioFileClip(str(self.local_music_file))

            # Extract the segment from 11s to 32s
            music_segment = music.subclip(self.local_start_time, self.local_end_time)

            # Loop or trim to match video duration
            fade_duration = min(
                3.0, video_duration * 0.2
            )  # 3s or 20% of video, whichever is shorter

            if video_duration > music_segment.duration:
                # Loop the music
                loops_needed = int(video_duration / music_segment.duration) + 1
                looped_segments = [music_segment] * loops_needed
                from moviepy.editor import concatenate_audioclips

                music_audio = concatenate_audioclips(looped_segments)
                music_audio = music_audio.subclip(0, video_duration)
            else:
                music_audio = music_segment.subclip(0, video_duration)

            # Apply fade out effect
            music_audio = music_audio.audio_fadeout(fade_duration)

            # Lower music volume
            music_audio = music_audio.volumex(0.3)

            # Mix with original video audio if exists
            if video.audio:
                final_audio = CompositeAudioClip([video.audio, music_audio])
            else:
                final_audio = music_audio

            final_audio = final_audio.set_duration(video_duration)

            # Write output
            project_dir = self.output_dir / project_id
            project_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(
                project_dir / f"final_with_music_{uuid.uuid4().hex[:8]}.mp4"
            )

            video = video.set_audio(final_audio)
            video.write_videofile(
                output_path,
                fps=24,
                codec="libx264",
                audio_codec="aac",
                verbose=False,
                logger=None,
            )

            video.close()
            music.close()

            await self.decision_logger.log(
                project_id=project_id,
                step="local_music_complete",
                prompt="Local music added successfully",
                response={"output_path": output_path},
                reasoning=f"Added background music to video",
            )

            return output_path

        except Exception as e:
            await self.decision_logger.log(
                project_id=project_id,
                step="local_music_error",
                prompt="Add local music",
                response={"error": str(e)},
                reasoning=f"Failed to add local music: {str(e)}",
            )
            return video_path

    async def _generate_music_with_minimax(
        self, video_path: str, project_id: str
    ) -> str:
        await self.decision_logger.log(
            project_id=project_id,
            step="generate_music_minimax",
            prompt="Generating music with MiniMax",
            response={"status": "generating"},
            reasoning="Using MiniMax 2.5 music API",
        )

        # TODO: Implement MiniMax music generation
        # For now, fallback to local music
        return await self._add_local_music(video_path, project_id)

    def get_music_path(self) -> Optional[str]:
        if self.local_music_file.exists():
            return str(self.local_music_file)
        return None
