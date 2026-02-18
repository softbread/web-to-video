import json
from typing import Optional, Dict, Any
from app.models.schemas import PageAnalysis, PageType
from app.services.decision_logger import DecisionLogger
from app.services.gemini_text_generator import GeminiTextGenerator


class AIAnalyzer:
    def __init__(self):
        self.gemini = GeminiTextGenerator()
        self.decision_logger = DecisionLogger()

    async def analyze(self, scraped_data, project_id: str) -> PageAnalysis:
        prompt = self._build_analysis_prompt(scraped_data)
        system_prompt = self._get_system_prompt()

        result = await self.gemini.generate_json(
            prompt=prompt,
            system_prompt=system_prompt,
        )

        analysis = PageAnalysis(
            page_type=PageType(result.get("page_type", "unknown")),
            confidence=result.get("confidence", 0.5),
            key_info=result.get("key_info", {}),
            product_info=result.get("product_info"),
            service_info=result.get("service_info"),
            target_audience=result.get("target_audience"),
            tone=result.get("tone", "professional"),
        )

        await self.decision_logger.log(
            project_id=project_id,
            step="analyze_page",
            prompt=prompt,
            response=result,
            reasoning=f"Analyzed page type as {analysis.page_type.value} with {analysis.confidence} confidence",
        )

        return analysis

    def _get_system_prompt(self) -> str:
        return """You are an expert web content analyzer. Your task is to analyze webpage content and classify it accurately.

Analyze the webpage and determine:
1. Page type: "product", "service", "article", "landing", or "unknown"
2. Confidence level (0.0 to 1.0)
3. Key information extracted
4. If product page: product details (name, price, features, benefits, images)
5. If service page: service details (name, description, benefits, use cases)
6. Target audience
7. Tone of content

Return a JSON object with this structure:
{
  "page_type": "product|service|article|landing|unknown",
  "confidence": 0.0-1.0,
  "key_info": {
    "main_topic": "...",
    "key_points": ["...", "..."],
    "call_to_action": "..."
  },
  "product_info": {
    "name": "...",
    "price": "...",
    "features": ["...", "..."],
    "benefits": ["...", "..."],
    "images": ["url1", "url2"]
  },
  "service_info": {
    "name": "...",
    "description": "...",
    "benefits": ["...", "..."],
    "use_cases": ["...", "..."]
  },
  "target_audience": "...",
  "tone": "professional|casual|technical|playful|..."
}"""

    def _build_analysis_prompt(self, scraped_data) -> str:
        content_preview = (
            scraped_data.content[:3000]
            if len(scraped_data.content) > 3000
            else scraped_data.content
        )

        return f"""Analyze this webpage:

URL: {scraped_data.url}
Title: {scraped_data.title}
Description: {scraped_data.description or "N/A"}

Content:
{content_preview}

Images found: {len(scraped_data.images)}
Top images: {scraped_data.images[:5]}

Provide a complete analysis as JSON."""
