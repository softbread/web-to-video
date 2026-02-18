from zai import ZhipuAiClient
from typing import List, Optional
import asyncio
import os
from pathlib import Path
from app.config import settings
from app.models.schemas import Scene, AspectRatio
from app.services.decision_logger import DecisionLogger


class ZhipuVideoGenerator:
    def __init__(self, aspect_ratio: AspectRatio = "landscape"):
        self.client = ZhipuAiClient(api_key=settings.ZHIPU_API_KEY)
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/videos")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.aspect_ratio = aspect_ratio

    async def generate_scene_videos(
        self, scenes: List[Scene], keyframe_image_paths: List[str], project_id: str
    ) -> List[str]:
        video_urls = []

        await self.decision_logger.log(
            project_id=project_id,
            step="zhipu_video_generation_start",
            prompt=f"Generating {len(scenes)} scene videos using CogVideoX-3",
            response={"status": "starting"},
            reasoning="Starting ZhipuAI CogVideoX-3 image-to-video generation",
        )

        for i, scene in enumerate(scenes):
            keyframe_path = (
                keyframe_image_paths[i] if i < len(keyframe_image_paths) else None
            )
            if not keyframe_path or not os.path.exists(keyframe_path):
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"zhipu_video_skip_{i}",
                    prompt=scene.detailed_prompt,
                    response={"error": "No keyframe image available"},
                    reasoning=f"Skipping scene {i} - no keyframe image",
                )
                video_urls.append(None)
                continue

            try:
                video_url = await self._generate_scene_video(
                    scene, keyframe_path, project_id, i
                )
                video_urls.append(video_url)
            except Exception as e:
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"zhipu_video_error_{i}",
                    prompt=scene.detailed_prompt,
                    response={"error": str(e)},
                    reasoning=f"Failed to generate video for scene {i}",
                )
                video_urls.append(None)

        successful = len([u for u in video_urls if u])
        await self.decision_logger.log(
            project_id=project_id,
            step="zhipu_video_generation_complete",
            prompt=f"Generated {successful}/{len(scenes)} scene videos",
            response={"video_urls": video_urls},
            reasoning=f"Completed ZhipuAI video generation",
        )

        return video_urls

    async def _generate_scene_video(
        self,
        scene: Scene,
        keyframe_image_path: str,
        project_id: str,
        scene_index: int,
    ) -> Optional[str]:
        prompt = self._build_video_prompt(scene)

        size_map = {
            "landscape": "1920x1080",
            "portrait": "1080x1920",
        }

        await self.decision_logger.log(
            project_id=project_id,
            step=f"generate_video_scene_{scene_index}",
            prompt=prompt,
            response={"status": "generating", "keyframe": keyframe_image_path},
            reasoning=f"Generating video for scene {scene_index}",
        )

        try:
            image_url = self._encode_image(keyframe_image_path)

            response = await asyncio.to_thread(
                self.client.videos.generations,
                model="cogvideox-3",
                image_url=image_url,
                prompt=prompt,
                quality="quality",
                with_audio=False,
                size=size_map.get(self.aspect_ratio, "1920x1080"),
                fps=30,
            )

            task_id = response.id

            await self.decision_logger.log(
                project_id=project_id,
                step=f"video_task_created_{scene_index}",
                prompt=prompt,
                response={"task_id": task_id},
                reasoning=f"Video generation task created with ID: {task_id}",
            )

            video_url = await self._poll_for_result(task_id, project_id, scene_index)

            if video_url:
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"video_generated_scene_{scene_index}",
                    prompt=prompt,
                    response={"video_url": video_url},
                    reasoning=f"Successfully generated video for scene {scene_index}",
                )

            return video_url

        except Exception as e:
            raise Exception(f"ZhipuAI video generation failed: {str(e)}")

    def _encode_image(self, image_path: str) -> str:
        import base64

        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        return f"data:image/png;base64,{image_data}"

    async def _poll_for_result(
        self, task_id: str, project_id: str, scene_index: int
    ) -> Optional[str]:
        max_attempts = 120
        delay = 5

        await self.decision_logger.log(
            project_id=project_id,
            step=f"polling_video_{scene_index}",
            prompt=f"Polling for task {task_id}",
            response={"status": "polling"},
            reasoning=f"Starting to poll for video task",
        )

        for attempt in range(max_attempts):
            await asyncio.sleep(delay)

            try:
                result = await asyncio.to_thread(
                    self.client.videos.retrieve_videos_result, id=task_id
                )

                status = getattr(result, "task_status", None)

                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"polling_progress_{scene_index}",
                    prompt=f"Attempt {attempt + 1}",
                    response={"status": str(status)},
                    reasoning=f"Video task status: {status}",
                )

                if status == "SUCCESS":
                    video_result = getattr(result, "video_result", None)
                    if video_result:
                        if isinstance(video_result, list) and len(video_result) > 0:
                            first_result = video_result[0]
                            if hasattr(first_result, "url"):
                                return first_result.url
                            elif isinstance(first_result, dict):
                                return first_result.get("url")
                        elif isinstance(video_result, str):
                            return video_result

                    return None

                elif status == "FAIL":
                    raise Exception("Video generation failed")

            except Exception as e:
                if "fail" in str(e).lower():
                    raise

        raise Exception(
            f"Video generation timed out after {max_attempts * delay} seconds"
        )

    def _build_video_prompt(self, scene: Scene) -> str:
        prompt = f"{scene.detailed_prompt}\n\n"
        prompt += "Smooth, natural motion. Professional cinematography. High quality."

        if len(prompt) > 2000:
            prompt = prompt[:2000]

        return prompt
