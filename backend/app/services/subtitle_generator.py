from typing import List
from app.services.decision_logger import DecisionLogger
from app.models.schemas import Scene
from pathlib import Path


class SubtitleGenerator:
    def __init__(self):
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/subtitles")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_subtitles(self, scenes: List[Scene], project_id: str) -> str:
        subtitles = []

        for scene in scenes:
            duration = scene.end_time - scene.start_time
            text = scene.narration_text or scene.detailed_prompt
            subtitle = self._create_subtitle_entry(
                scene.scene_id, scene.start_time, scene.end_time, text
            )
            subtitles.append(subtitle)

        srt_content = self._format_srt(subtitles)

        project_dir = self.output_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        srt_path = str(project_dir / "subtitles.srt")
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(srt_content)

        await self.decision_logger.log(
            project_id=project_id,
            step="subtitles_generated",
            prompt=f"Generated subtitles for {len(scenes)} scenes",
            response={"srt_path": srt_path},
            reasoning="Created SRT subtitle file",
        )

        return srt_path

    def _create_subtitle_entry(
        self, index: int, start_time: float, end_time: float, text: str
    ) -> dict:
        clean_text = self._clean_text_for_subtitle(text)

        max_chars = 80
        if len(clean_text) > max_chars:
            clean_text = clean_text[: max_chars - 3] + "..."

        return {
            "index": index + 1,
            "start": start_time,
            "end": end_time,
            "text": clean_text,
        }

    def _clean_text_for_subtitle(self, text: str) -> str:
        words_to_remove = [
            "Smooth camera motion",
            "Professional cinematography",
            "High quality",
            "Requirements:",
            "- ",
            "Generate",
            "Create",
            "Visualize",
        ]

        cleaned = text
        for word in words_to_remove:
            cleaned = cleaned.replace(word, "")

        cleaned = " ".join(cleaned.split())

        return cleaned.strip()

    def _format_srt(self, subtitles: List[dict]) -> str:
        lines = []

        for sub in subtitles:
            start_time = self._seconds_to_srt_time(sub["start"])
            end_time = self._seconds_to_srt_time(sub["end"])

            lines.append(str(sub["index"]))
            lines.append(f"{start_time} --> {end_time}")
            lines.append(sub["text"])
            lines.append("")

        return "\n".join(lines)

    def _seconds_to_srt_time(self, seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)

        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    async def generate_vtt(self, scenes: List[Scene], project_id: str) -> str:
        subtitles = []

        for scene in scenes:
            text = scene.narration_text or scene.detailed_prompt
            subtitle = self._create_subtitle_entry(
                scene.scene_id, scene.start_time, scene.end_time, text
            )
            subtitles.append(subtitle)

        vtt_content = self._format_vtt(subtitles)

        project_dir = self.output_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        vtt_path = str(project_dir / "subtitles.vtt")
        with open(vtt_path, "w", encoding="utf-8") as f:
            f.write(vtt_content)

        return vtt_path

    def _format_vtt(self, subtitles: List[dict]) -> str:
        lines = ["WEBVTT", ""]

        for sub in subtitles:
            start_time = self._seconds_to_vtt_time(sub["start"])
            end_time = self._seconds_to_vtt_time(sub["end"])

            lines.append(f"{start_time} --> {end_time}")
            lines.append(sub["text"])
            lines.append("")

        return "\n".join(lines)

    def _seconds_to_vtt_time(self, seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)

        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
