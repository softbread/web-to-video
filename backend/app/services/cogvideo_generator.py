from zai import ZhipuAiClient
from typing import List, Optional
import asyncio
import os
from pathlib import Path
from app.config import settings
from app.models.schemas import Scene
from app.services.decision_logger import DecisionLogger


class CogVideoGenerator:
    def __init__(self):
        self.client = ZhipuAiClient(api_key=settings.ZHIPU_API_KEY)
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/videos")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_scene_videos(
        self, scenes: List[Scene], keyframe_image_paths: List[str], project_id: str
    ) -> List[str]:
        video_urls = []

        await self.decision_logger.log(
            project_id=project_id,
            step="cogvideo_generation_start",
            prompt=f"Generating {len(scenes)} scene videos using CogVideoX-3",
            response={"status": "starting"},
            reasoning="Starting CogVideoX-3 image-to-video generation",
        )

        for i, scene in enumerate(scenes):
            keyframe_path = (
                keyframe_image_paths[i] if i < len(keyframe_image_paths) else None
            )
            if not keyframe_path or not os.path.exists(keyframe_path):
                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"cogvideo_skip_{i}",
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
                    step=f"cogvideo_error_{i}",
                    prompt=scene.detailed_prompt,
                    response={"error": str(e)},
                    reasoning=f"Failed to generate video for scene {i}",
                )
                video_urls.append(None)

        successful = len([u for u in video_urls if u])
        await self.decision_logger.log(
            project_id=project_id,
            step="cogvideo_generation_complete",
            prompt=f"Generated {successful}/{len(scenes)} scene videos",
            response={"video_urls": video_urls},
            reasoning=f"Completed CogVideoX-3 video generation",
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
            image_url = await self._upload_image(
                keyframe_image_path, project_id, scene_index
            )

            response = await asyncio.to_thread(
                self.client.videos.generations,
                model="cogvideox-3",
                image_url=image_url,
                prompt=prompt,
                quality="quality",
                with_audio=False,
                size="1920x1080",
                fps=30,
            )

            await self.decision_logger.log(
                project_id=project_id,
                step=f"video_task_created_{scene_index}",
                prompt=prompt,
                response={"task_id": response.id},
                reasoning=f"Video generation task created with ID: {response.id}",
            )

            video_url = await self._poll_for_result(
                response.id, project_id, scene_index
            )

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
            raise Exception(f"CogVideoX-3 generation failed: {str(e)}")

    async def _upload_image(
        self, image_path: str, project_id: str, scene_index: int
    ) -> str:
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

                status = getattr(result, "status", None)

                await self.decision_logger.log(
                    project_id=project_id,
                    step=f"polling_progress_{scene_index}",
                    prompt=f"Attempt {attempt + 1}",
                    response={"status": str(status), "result": str(result)[:500]},
                    reasoning=f"Video task status: {status}",
                )

                if status == "success" or status == "completed":
                    video_url = getattr(result, "video_url", None)
                    if video_url:
                        return video_url

                    videos = getattr(result, "videos", None)
                    if videos and len(videos) > 0:
                        return (
                            videos[0].url
                            if hasattr(videos[0], "url")
                            else videos[0].get("url")
                        )

                    result_dict = (
                        result.model_dump() if hasattr(result, "model_dump") else result
                    )
                    if isinstance(result_dict, dict):
                        return result_dict.get("video_url") or result_dict.get(
                            "videos", [{}]
                        )[0].get("url")

                elif status == "failed":
                    raise Exception("Video generation failed")

            except Exception as e:
                if "failed" in str(e).lower():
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
