from google import genai
from google.genai import types
from typing import Optional, List, Any
import json
import asyncio
from app.config import settings


class GeminiTextGenerator:
    def __init__(self):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.model = settings.GEMINI_TEXT_MODEL

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        response_schema: Optional[type] = None,
    ) -> str:
        config = types.GenerateContentConfig()

        if system_prompt:
            config.system_instruction = system_prompt

        if response_schema:
            config.response_schema = response_schema
            config.response_mime_type = "application/json"

        contents = prompt

        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model,
                contents=contents,
                config=config,
            )
            return response.text
        except Exception as e:
            raise Exception(f"Gemini text generation failed: {str(e)}")

    async def generate_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> dict:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
        )

        if system_prompt:
            config.system_instruction = system_prompt

        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model,
                contents=prompt,
                config=config,
            )
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            return json.loads(text.strip())
        except json.JSONDecodeError as e:
            raise Exception(f"Failed to parse JSON response: {str(e)}")
        except Exception as e:
            raise Exception(f"Gemini JSON generation failed: {str(e)}")
