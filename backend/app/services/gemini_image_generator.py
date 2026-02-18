from google import genai
from google.genai import types
from PIL import Image as PILImage
from typing import List, Optional
import io
import os
import asyncio
import httpx
import base64
from pathlib import Path
from app.config import settings
from app.models.schemas import KeyFrame, ScrapedData, AspectRatio
from app.services.decision_logger import DecisionLogger


class GeminiKeyFrameGenerator:
    def __init__(self, aspect_ratio: AspectRatio = "landscape"):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.model = settings.GEMINI_IMAGE_MODEL
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/keyframes")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.aspect_ratio = aspect_ratio

    async def generate_keyframe_images(
        self,
        keyframes: List[KeyFrame],
        project_id: str,
        scraped_data: Optional[ScrapedData] = None,
        use_google_search: bool = False,
    ) -> List[str]:
        image_paths = []

        downloaded_images = []
        if scraped_data and scraped_data.images:
            downloaded_images = await self._download_reference_images(
                scraped_data.images[:5], project_id
            )

        await self.decision_logger.log(
            project_id=project_id,
            step="keyframe_image_generation_start",
            prompt=f"Generating {len(keyframes)} keyframe images with {len(downloaded_images)} reference images",
            response={"status": "starting", "reference_images": len(downloaded_images)},
            reasoning="Starting Gemini image generation with reference images",
        )

        for i, keyframe in enumerate(keyframes):
            try:
                image_path = await self._generate_keyframe_image(
                    keyframe=keyframe,
                    project_id=project_id,
                    index=i,
                    reference_images=downloaded_images,
                    use_google_search=use_google_search,
                    page_context=scraped_data.title if scraped_data else None,
                )
                image_paths.append(image_path)
            except Exception as e:
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"keyframe_image_error_{i}",
                    prompt=keyframe.prompt,
                    response={"error": str(e)},
                    reasoning=f"Failed to generate keyframe image {i}",
                )
                image_paths.append(None)

        successful = len([p for p in image_paths if p])
        await self.decision_logger.log(
            project_id=project_id,
            step="keyframe_image_generation_complete",
            prompt=f"Generated {successful}/{len(keyframes)} keyframe images",
            response={"image_paths": image_paths},
            reasoning=f"Completed keyframe image generation",
        )

        return image_paths

    async def _download_reference_images(
        self, image_urls: List[str], project_id: str
    ) -> List[str]:
        downloaded = []
        project_dir = self.output_dir / project_id / "references"
        project_dir.mkdir(parents=True, exist_ok=True)

        async with httpx.AsyncClient(
            timeout=30.0, follow_redirects=True, verify=False
        ) as client:
            for i, url in enumerate(image_urls):
                try:
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    }
                    response = await client.get(url, headers=headers)
                    if response.status_code == 200:
                        ext = url.split(".")[-1].lower()[:4]
                        if ext not in ["jpg", "jpeg", "png", "gif", "webp"]:
                            ext = "jpg"
                        path = str(project_dir / f"reference_{i}.{ext}")
                        with open(path, "wb") as f:
                            f.write(response.content)
                        downloaded.append(path)
                except Exception:
                    pass

        return downloaded

    async def _generate_keyframe_image(
        self,
        keyframe: KeyFrame,
        project_id: str,
        index: int,
        reference_images: Optional[List[str]] = None,
        use_google_search: bool = False,
        page_context: Optional[str] = None,
    ) -> Optional[str]:
        prompt = self._build_image_prompt(keyframe, page_context)

        await self.decision_logger.log(
            project_id=project_id,
            step=f"generate_keyframe_{index}",
            prompt=prompt,
            response={
                "status": "generating",
                "references": len(reference_images or []),
            },
            reasoning=f"Generating keyframe {index} with {len(reference_images or [])} references",
        )

        try:
            contents = self._build_contents(prompt, reference_images)
            config = self._build_config(use_google_search)

            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model,
                contents=contents,
                config=config,
            )

            image_path = None
            if response.candidates and len(response.candidates) > 0:
                candidate = response.candidates[0]
                if candidate.content and candidate.content.parts:
                    for part in candidate.content.parts:
                        if part.text is not None:
                            await self.decision_logger.log(
                                project_id=project_id,
                                step=f"keyframe_text_response_{index}",
                                prompt=prompt,
                                response={"text": part.text},
                                reasoning=f"Gemini returned text response",
                            )
                        elif part.inline_data is not None:
                            image_data = part.inline_data.data

                            # Data is base64-encoded bytes, decode first
                            if isinstance(image_data, bytes):
                                # Try direct decode first
                                try:
                                    image = PILImage.open(io.BytesIO(image_data))
                                except Exception:
                                    # Data might be base64 encoded
                                    decoded = base64.b64decode(image_data)
                                    image = PILImage.open(io.BytesIO(decoded))
                            else:
                                decoded = base64.b64decode(image_data)
                                image = PILImage.open(io.BytesIO(decoded))

                            project_dir = self.output_dir / project_id
                            project_dir.mkdir(parents=True, exist_ok=True)

                            image_path = str(project_dir / f"keyframe_{index}.png")
                            image.save(image_path)

                            await self.decision_logger.log(
                                project_id=project_id,
                                step=f"keyframe_saved_{index}",
                                prompt=prompt,
                                response={"image_path": image_path},
                                reasoning=f"Saved keyframe image to {image_path}",
                            )

            return image_path

        except Exception as e:
            raise Exception(f"Gemini keyframe generation failed: {str(e)}")

    def _build_contents(
        self, prompt: str, reference_images: Optional[List[str]] = None
    ) -> list:
        contents = [prompt]

        if reference_images:
            for img_path in reference_images:
                if os.path.exists(img_path):
                    try:
                        contents.append(PILImage.open(img_path))
                    except Exception:
                        pass

        return contents

    def _build_config(
        self, use_google_search: bool = False
    ) -> types.GenerateContentConfig:
        aspect_ratio_map = {
            "landscape": "16:9",
            "portrait": "9:16",
        }

        config = types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
        )

        if use_google_search:
            config.tools = [types.GoogleSearch()]

        return config

    def _build_image_prompt(
        self, keyframe: KeyFrame, page_context: Optional[str] = None
    ) -> str:
        visual_elements = keyframe.metadata.get("visual_elements", [])
        mood = keyframe.metadata.get("mood", "professional")
        camera_angle = keyframe.metadata.get("camera_angle", "medium")
        text_overlay = keyframe.metadata.get("text_overlay")

        context_part = (
            f"\nContext: This is for a video about '{page_context}'"
            if page_context
            else ""
        )

        aspect_ratio_text = (
            "16:9 landscape" if self.aspect_ratio == "landscape" else "9:16 portrait"
        )

        prompt = f"""Generate a high-quality keyframe image for a video scene.{context_part}

Scene Description: {keyframe.description}

Visual Elements: {", ".join(visual_elements) if visual_elements else "General scene"}
Mood: {mood}
Camera Angle: {camera_angle} shot

Requirements:
- Create a photorealistic or high-quality artistic image
- Professional quality suitable for marketing video production
- Clear focal point with strong composition
- Cinematic lighting and color grading
- Suitable for animation and video transition effects
- No text overlays or watermarks
- If reference images are provided, maintain visual consistency with them
- Aspect ratio: {aspect_ratio_text}"""

        if text_overlay:
            prompt += f"\n\nNote: Text overlay '{text_overlay}' will be added separately - leave appropriate space."

        return prompt
