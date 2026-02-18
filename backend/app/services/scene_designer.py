import json
from typing import List
from app.models.schemas import Scene, KeyFrame, Wireframe, PageType
from app.services.decision_logger import DecisionLogger
from app.services.gemini_text_generator import GeminiTextGenerator


class SceneDesigner:
    def __init__(self):
        self.gemini = GeminiTextGenerator()
        self.decision_logger = DecisionLogger()

    async def design(
        self,
        keyframes: List[KeyFrame],
        wireframes: List[Wireframe],
        page_type: PageType,
        project_id: str,
        duration: float = 20.0,
    ) -> List[Scene]:
        page_type_str = (
            str(page_type.value) if hasattr(page_type, "value") else str(page_type)
        )

        prompt = self._build_scene_prompt(
            keyframes, wireframes, page_type_str, duration
        )
        system_prompt = self._get_system_prompt()

        result = await self.gemini.generate_json(
            prompt=prompt,
            system_prompt=system_prompt,
        )

        scenes = self._parse_scenes(result, keyframes, wireframes, duration)

        await self.decision_logger.log(
            project_id=project_id,
            step="design_scenes",
            prompt=prompt,
            response={"scenes_count": len(scenes)},
            reasoning=f"Designed {len(scenes)} scenes with animations and transitions",
        )

        return scenes

    def _get_system_prompt(self) -> str:
        return """You are an expert video scene designer. Create detailed scene descriptions for AI video generation.

Design scenes with:
1. Detailed visual descriptions optimized for video generation
2. Animation slide, zoom, styles (fade, morph, etc.)
3. Transitions between scenes
4. Timing and pacing
5. Audio/visual synchronization hints
6. Concise narration text for voiceover (controlled word count)

IMPORTANT: The narration_text should be SHORT and concise for voiceover.
- Speaking rate is approximately 2.5 words per second
- Keep narration_text word count proportional to scene duration
- For a 5-second scene: use about 10-12 words
- For a 3-second scene: use about 6-8 words
- Narration should complement visuals, not describe every detail

Return JSON:
{
  "scenes": [
    {
      "detailed_prompt": "Highly detailed prompt for video generation AI",
      "narration_text": "Short, punchy narration for this scene (6-12 words)",
      "animation_style": "fade-in|slide-left|zoom-in|morph|...",
      "transition": "dissolve|wipe|fade|cut|...",
      "duration": 4.0,
      "camera_movement": "static|pan-left|zoom-in|tilt|...",
      "lighting": "bright|dramatic|soft|natural|..."
    }
  ]
}"""

    def _build_scene_prompt(
        self,
        keyframes: List[KeyFrame],
        wireframes: List[Wireframe],
        page_type: str,
        duration: float,
    ) -> str:
        combined_data = []
        for i, (kf, wf) in enumerate(zip(keyframes, wireframes)):
            combined_data.append(
                {
                    "frame_id": kf.frame_id,
                    "keyframe_prompt": kf.prompt,
                    "keyframe_description": kf.description,
                    "wireframe_layout": wf.layout,
                    "wireframe_elements": wf.elements,
                    "text_overlays": wf.text_overlays,
                }
            )

        num_scenes = len(keyframes)
        scene_duration = duration / num_scenes
        words_per_scene = int(scene_duration * 2.5)

        return f"""Create detailed scene descriptions for a {page_type} page video.

Keyframes and Wireframes:
{json.dumps(combined_data, indent=2)}

Total Duration: {duration} seconds
Number of Scenes: {num_scenes}
Scene Duration: ~{scene_duration:.1f} seconds each
Target Narration: ~{words_per_scene} words per scene (speaking rate: 2.5 words/sec)

Create scenes that:
- Expand keyframe prompts for video generation
- Specify animations and transitions
- Create a cohesive visual narrative
- Are optimized for MiniMax video generation API
- Include SHORT narration_text (~{words_per_scene} words) for voiceover"""

    def _parse_scenes(
        self,
        result: dict,
        keyframes: List[KeyFrame],
        wireframes: List[Wireframe],
        duration: float,
    ) -> List[Scene]:
        scenes = []
        scene_data = result.get("scenes", [])

        for i, sd in enumerate(scene_data):
            if i < len(keyframes) and i < len(wireframes):
                start_time = keyframes[i].timestamp
                end_time = start_time + sd.get("duration", duration / len(keyframes))

                detailed_prompt = sd.get("detailed_prompt", keyframes[i].prompt)

                detailed_prompt = self._enhance_prompt(
                    detailed_prompt,
                    sd.get("camera_movement", "static"),
                    sd.get("lighting", "natural"),
                )

                narration_text = sd.get("narration_text", "")

                scenes.append(
                    Scene(
                        scene_id=i,
                        start_time=start_time,
                        end_time=end_time,
                        keyframe_id=keyframes[i].frame_id,
                        wireframe_id=wireframes[i].frame_id,
                        detailed_prompt=detailed_prompt,
                        narration_text=narration_text,
                        animation_style=sd.get("animation_style", "fade-in"),
                        transition=sd.get("transition", "dissolve"),
                    )
                )

        return scenes

    def _enhance_prompt(self, prompt: str, camera_movement: str, lighting: str) -> str:
        enhancements = []

        if camera_movement and camera_movement != "static":
            enhancements.append(f"Camera: {camera_movement}")

        if lighting:
            enhancements.append(f"Lighting: {lighting}")

        enhancements.append("High quality, professional video, smooth motion")

        if enhancements:
            return f"{prompt}. {', '.join(enhancements)}"

        return prompt
