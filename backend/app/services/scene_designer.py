import json
from typing import List
from app.models.schemas import Scene, KeyFrame, Wireframe, PageType, TextOverlay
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

IMPORTANT RULES:
1. detailed_prompt should describe ONLY visual elements - colors, shapes, objects, lighting, camera movements
2. NEVER include text, words, or typography in detailed_prompt - AI cannot render text accurately
3. All text content (titles, headlines, CTAs) must go in text_overlays array
4. text_overlays will be composited onto the video separately using video editing software

Design scenes with:
- Detailed visual descriptions (objects, colors, lighting, composition)
- Camera movements and animation styles
- Text overlays as separate structured data
- Concise narration text for voiceover

Speaking rate is ~2.5 words per second. Keep narration_text short.

Return JSON:
{
  "scenes": [
    {
      "detailed_prompt": "Visual scene description WITHOUT any text mentions. Describe objects, lighting, colors, camera movement.",
      "narration_text": "Short narration for voiceover (6-12 words)",
      "text_overlays": [
        {
          "text": "Text to display on screen",
          "position": "top|center|bottom",
          "animation": "fade|slide-left|slide-right|none"
        }
      ],
      "animation_style": "fade-in|slide-left|zoom-in|...",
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
            text_overlay_meta = kf.metadata.get("text_overlay", "")
            combined_data.append(
                {
                    "frame_id": kf.frame_id,
                    "keyframe_description": kf.description,
                    "visual_elements": kf.metadata.get("visual_elements", []),
                    "mood": kf.metadata.get("mood", "professional"),
                    "camera_angle": kf.metadata.get("camera_angle", "medium"),
                    "wireframe_layout": wf.layout,
                    "suggested_text_overlay": text_overlay_meta,
                }
            )

        num_scenes = len(keyframes)
        scene_duration = duration / num_scenes
        words_per_scene = int(scene_duration * 2.5)

        return f"""Create detailed scene descriptions for a {page_type} page video.

Keyframes:
{json.dumps(combined_data, indent=2)}

Total Duration: {duration} seconds
Number of Scenes: {num_scenes}
Scene Duration: ~{scene_duration:.1f} seconds each

REMEMBER:
- detailed_prompt: ONLY visual elements, NO text mentions
- text_overlays: Array of text content to display (will be added via video editing)
- narration_text: ~{words_per_scene} words for voiceover

Create scenes that describe visuals only, with text as separate overlays."""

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

                detailed_prompt = sd.get("detailed_prompt", keyframes[i].description)
                detailed_prompt = self._enhance_prompt(
                    detailed_prompt,
                    sd.get("camera_movement", "static"),
                    sd.get("lighting", "natural"),
                )

                narration_text = sd.get("narration_text", "")

                text_overlays = self._parse_text_overlays(sd.get("text_overlays", []))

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
                        text_overlays=text_overlays,
                        image_overlays=[],
                    )
                )

        return scenes

    def _parse_text_overlays(self, overlays_data: List[dict]) -> List[TextOverlay]:
        overlays = []
        for od in overlays_data:
            if isinstance(od, dict) and od.get("text"):
                overlays.append(
                    TextOverlay(
                        text=od.get("text", ""),
                        position=od.get("position", "bottom"),
                        font_size=od.get("font_size", 48),
                        color=od.get("color", "white"),
                        stroke_color=od.get("stroke_color", "black"),
                        stroke_width=od.get("stroke_width", 2),
                        animation=od.get("animation", "fade"),
                        start_offset=od.get("start_offset", 0.0),
                        duration=od.get("duration"),
                    )
                )
        return overlays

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
