import httpx
import asyncio
import os
import base64
from typing import List, Optional, Dict, Any
from app.config import settings
from app.models.schemas import Scene, AspectRatio
from app.services.decision_logger import DecisionLogger


class MiniMaxVideoGenerator:
    def __init__(self, aspect_ratio: AspectRatio = "landscape"):
        self.api_key = settings.MINIMAX_API_KEY
        self.base_url = settings.MINIMAX_BASE_URL
        self.model = settings.MINIMAX_MODEL
        self.decision_logger = DecisionLogger()
        self.aspect_ratio = aspect_ratio

    async def generate_scene_videos(
        self, scenes: List[Scene], keyframe_image_paths: List[str], project_id: str
    ) -> List[str]:
        video_urls = []

        await self.decision_logger.log(
            project_id=project_id,
            step="minimax_video_generation_start",
            prompt=f"Generating {len(scenes)} scene videos using MiniMax I2V",
            response={"status": "starting"},
            reasoning="Starting MiniMax Image-to-Video generation for each scene",
        )

        for i, scene in enumerate(scenes):
            keyframe_path = (
                keyframe_image_paths[i] if i < len(keyframe_image_paths) else None
            )
            if not keyframe_path or not os.path.exists(keyframe_path):
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"minimax_video_skip_{i}",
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
                    step=f"minimax_video_error_{i}",
                    prompt=scene.detailed_prompt,
                    response={"error": str(e)},
                    reasoning=f"Failed to generate video for scene {i}",
                )
                video_urls.append(None)

        successful = len([u for u in video_urls if u])
        await self.decision_logger.log(
            project_id=project_id,
            step="minimax_video_generation_complete",
            prompt=f"Generated {successful}/{len(scenes)} scene videos",
            response={"video_urls": video_urls},
            reasoning=f"Completed MiniMax video generation",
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

        await self.decision_logger.log(
            project_id=project_id,
            step=f"generate_video_scene_{scene_index}",
            prompt=prompt,
            response={"status": "generating", "keyframe": keyframe_image_path},
            reasoning=f"Generating video for scene {scene_index}",
        )

        try:
            task_id = await self._call_minimax_api(
                prompt=prompt,
                image_path=keyframe_image_path,
                duration=scene.end_time - scene.start_time,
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
            raise Exception(f"MiniMax video generation failed: {str(e)}")

    def _build_video_prompt(self, scene: Scene) -> str:
        camera_movement = self._get_camera_movement(scene)

        prompt = f"""{scene.detailed_prompt}

{camera_movement}

Requirements:
- Smooth, natural motion
- Realistic visual quality
- Professional cinematography
- High quality output"""

        if len(prompt) > 2000:
            prompt = prompt[:2000]

        return prompt

    def _get_camera_movement(self, scene: Scene) -> str:
        movements = []
        animation = scene.animation_style.lower()

        if "zoom" in animation:
            movements.append("[Zoom in]")
        if "pan" in animation or "slide" in animation:
            movements.append("[Pan left]")
        if "fade" in animation:
            movements.append("[Tilt up]")
        if "tilt" in animation:
            movements.append("[Tilt up]")

        if not movements:
            return "[Static shot]"

        return " ".join(movements)

    async def _call_minimax_api(
        self, prompt: str, image_path: str, duration: float = 5.0
    ) -> str:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            image_base64 = self._encode_image(image_path)
            image_data_url = f"data:image/png;base64,{image_base64}"

            if duration >= 10:
                duration_sec = 10
            else:
                duration_sec = 6
            resolution = "768P"

            payload = {
                "model": self.model,
                "first_frame_image": image_data_url,
                "prompt": prompt,
                "duration": duration_sec,
                "resolution": resolution,
                "prompt_optimizer": True,
            }

            response = await client.post(
                f"{self.base_url}/v1/video_generation", headers=headers, json=payload
            )

            if response.status_code == 200:
                result = response.json()
                task_id = result.get("task_id")
                if task_id:
                    return task_id
                raise Exception(f"No task_id in response: {result}")
            else:
                error_detail = response.text
                raise Exception(
                    f"MiniMax API error: {response.status_code} - {error_detail}"
                )

    async def _poll_for_result(
        self, task_id: str, project_id: str, scene_index: int
    ) -> Optional[str]:
        max_attempts = 60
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
                async with httpx.AsyncClient(timeout=30.0) as client:
                    headers = {
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    }

                    response = await client.get(
                        f"{self.base_url}/v1/query/video_generation?task_id={task_id}",
                        headers=headers,
                    )

                    if response.status_code == 200:
                        result = response.json()
                        status = result.get("status")

                        if status == "Success":
                            file_id = result.get("file_id")
                            video_url = await self._get_video_download_url(
                                file_id, project_id
                            )
                            return video_url
                        elif status == "Fail":
                            reason = result.get("fail_reason", "Unknown error")
                            raise Exception(f"Video generation failed: {reason}")
                        elif status in ["Processing", "Preparing", "Queueing"]:
                            await self.decision_logger.log(
                                project_id=project_id,
                                step=f"polling_progress_{scene_index}",
                                prompt=f"Attempt {attempt + 1}",
                                response={"status": status},
                                reasoning=f"Video still {status.lower()}...",
                            )

            except Exception as e:
                if "failed" in str(e).lower() or "fail" in str(e).lower():
                    raise

        raise Exception(
            f"Video generation timed out after {max_attempts * delay} seconds"
        )

    async def _get_video_download_url(self, file_id: str, project_id: str) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            response = await client.get(
                f"{self.base_url}/v1/files/retrieve?file_id={file_id}", headers=headers
            )

            if response.status_code == 200:
                result = response.json()
                file_info = result.get("file", {})
                download_url = file_info.get("download_url")
                if download_url:
                    return download_url

            raise Exception(f"Failed to get download URL for file_id: {file_id}")

    def _encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
