import json
from typing import List
from app.models.schemas import Wireframe, KeyFrame
from app.services.decision_logger import DecisionLogger
from app.services.gemini_text_generator import GeminiTextGenerator


class WireframeDesigner:
    def __init__(self):
        self.gemini = GeminiTextGenerator()
        self.decision_logger = DecisionLogger()

    async def design(
        self, keyframes: List[KeyFrame], project_id: str
    ) -> List[Wireframe]:
        prompt = self._build_wireframe_prompt(keyframes)
        system_prompt = self._get_system_prompt()

        result = await self.gemini.generate_json(
            prompt=prompt,
            system_prompt=system_prompt,
        )

        wireframes = self._parse_wireframes(result, keyframes)

        await self.decision_logger.log(
            project_id=project_id,
            step="design_wireframes",
            prompt=prompt,
            response=result,
            reasoning=f"Created wireframes for {len(keyframes)} keyframes",
        )

        return wireframes

    def _get_system_prompt(self) -> str:
        return """You are an expert video wireframe designer. Create detailed layout wireframes for each keyframe.

Design wireframes that specify:
1. Layout type (split-screen, centered, thirds, grid, etc.)
2. Element positions and sizes
3. Text overlay placements
4. Image/video positioning
5. Visual hierarchy

Consider:
- Visual flow between frames
- Text readability
- Brand consistency
- Animation possibilities

Return JSON:
{
  "wireframes": [
    {
      "layout": "split-left|split-right|centered|thirds|grid|full",
      "elements": [
        {"type": "image|video|text", "position": "left|right|center|top|bottom", "size": "small|medium|large"}
      ],
      "text_overlays": ["text1", "text2"],
      "image_positions": [{"x": 0.5, "y": 0.5, "scale": 1.0}]
    }
  ]
}"""

    def _build_wireframe_prompt(self, keyframes: List[KeyFrame]) -> str:
        keyframe_descriptions = []
        for kf in keyframes:
            keyframe_descriptions.append(
                {
                    "frame_id": kf.frame_id,
                    "description": kf.description,
                    "prompt": kf.prompt,
                    "metadata": kf.metadata,
                }
            )

        return f"""Create wireframe layouts for these {len(keyframes)} keyframes:

{json.dumps(keyframe_descriptions, indent=2)}

Design layouts that:
- Create visual interest
- Support the narrative flow
- Allow for smooth transitions
- Balance text and visuals"""

    def _parse_wireframes(
        self, result: dict, keyframes: List[KeyFrame]
    ) -> List[Wireframe]:
        wireframes = []

        for i, wf in enumerate(result.get("wireframes", [])):
            if i < len(keyframes):
                wireframes.append(
                    Wireframe(
                        frame_id=keyframes[i].frame_id,
                        layout=wf.get("layout", "centered"),
                        elements=wf.get("elements", []),
                        text_overlays=wf.get("text_overlays", []),
                        image_positions=wf.get("image_positions", []),
                    )
                )

        return wireframes
