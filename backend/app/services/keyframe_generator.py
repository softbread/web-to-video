import json
from typing import List
from app.models.schemas import KeyFrame, PageType, PageAnalysis
from app.services.decision_logger import DecisionLogger
from app.services.gemini_text_generator import GeminiTextGenerator


class KeyframeGenerator:
    def __init__(self):
        self.gemini = GeminiTextGenerator()
        self.decision_logger = DecisionLogger()

    async def generate(
        self,
        scraped_data,
        analysis: PageAnalysis,
        project_id: str,
        duration: float = 20.0,
    ) -> List[KeyFrame]:
        num_frames = max(4, int(duration / 4))

        prompt = self._build_keyframe_prompt(scraped_data, analysis, num_frames)
        system_prompt = self._get_system_prompt()

        result = await self.gemini.generate_json(
            prompt=prompt,
            system_prompt=system_prompt,
        )

        keyframes = self._parse_keyframes(result, num_frames, duration)

        await self.decision_logger.log(
            project_id=project_id,
            step="generate_keyframes",
            prompt=prompt,
            response=result,
            reasoning=f"Generated {len(keyframes)} keyframes for {analysis.page_type.value} page",
        )

        return keyframes

    def _get_system_prompt(self) -> str:
        return """You are an expert video storyboard designer. Create compelling keyframe descriptions for a short promotional video.

Generate keyframe descriptions that:
1. Tell a coherent story across the video timeline
2. Are visually interesting and engaging
3. Match the tone and target audience
4. Include specific visual elements and compositions
5. Work well for AI video generation

For PRODUCT pages, focus on:
- Product showcase shots
- Feature highlights
- Lifestyle/usage scenarios
- Emotional benefits
- Call to action

For SERVICE pages, focus on:
- Problem/solution narrative
- Service process visualization
- Customer success scenarios
- Trust and credibility elements
- Call to action

Return JSON:
{
  "keyframes": [
    {
      "description": "Detailed visual description of the frame",
      "visual_elements": ["element1", "element2"],
      "mood": "energetic|calm|professional|...",
      "camera_angle": "wide|close-up|medium|...",
      "text_overlay": "Optional text to display"
    }
  ]
}"""

    def _build_keyframe_prompt(
        self, scraped_data, analysis: PageAnalysis, num_frames: int
    ) -> str:
        page_context = self._get_page_context(analysis)

        return f"""Create {num_frames} keyframes for a {analysis.page_type.value} page video.

Page Details:
- Title: {scraped_data.title}
- Type: {analysis.page_type.value}
- Target Audience: {analysis.target_audience or "General"}
- Tone: {analysis.tone or "Professional"}

{page_context}

Available Images: {scraped_data.images[:10]}

Duration: ~20 seconds total
Create {num_frames} keyframes that flow naturally and tell a compelling story."""

    def _get_page_context(self, analysis: PageAnalysis) -> str:
        if analysis.page_type == PageType.PRODUCT and analysis.product_info:
            return f"""Product Information:
- Name: {analysis.product_info.get("name", "Unknown")}
- Features: {analysis.product_info.get("features", [])}
- Benefits: {analysis.product_info.get("benefits", [])}
- Price: {analysis.product_info.get("price", "N/A")}"""

        elif analysis.page_type == PageType.SERVICE and analysis.service_info:
            return f"""Service Information:
- Name: {analysis.service_info.get("name", "Unknown")}
- Description: {analysis.service_info.get("description", "")}
- Benefits: {analysis.service_info.get("benefits", [])}
- Use Cases: {analysis.service_info.get("use_cases", [])}"""

        else:
            return f"""Key Information:
{json.dumps(analysis.key_info, indent=2)}"""

    def _parse_keyframes(
        self, result: dict, num_frames: int, duration: float
    ) -> List[KeyFrame]:
        keyframes = []
        frame_duration = duration / num_frames

        for i, kf in enumerate(result.get("keyframes", [])[:num_frames]):
            keyframes.append(
                KeyFrame(
                    frame_id=i,
                    timestamp=i * frame_duration,
                    prompt=self._build_video_prompt(kf),
                    description=kf.get("description", ""),
                    metadata={
                        "visual_elements": kf.get("visual_elements", []),
                        "mood": kf.get("mood", "professional"),
                        "camera_angle": kf.get("camera_angle", "medium"),
                        "text_overlay": kf.get("text_overlay"),
                    },
                )
            )

        return keyframes

    def _build_video_prompt(self, kf: dict) -> str:
        parts = [
            kf.get("description", ""),
            f"Mood: {kf.get('mood', 'professional')}",
            f"Camera: {kf.get('camera_angle', 'medium')} shot",
        ]

        if kf.get("visual_elements"):
            parts.append(f"Elements: {', '.join(kf['visual_elements'])}")

        return ". ".join(parts)
