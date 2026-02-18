import httpx
import asyncio
from typing import List, Optional
from app.config import settings
from app.services.decision_logger import DecisionLogger
from pathlib import Path


class MiniMaxTTS:
    def __init__(self):
        self.api_key = settings.MINIMAX_API_KEY
        self.group_id = settings.MINIMAX_GROUP_ID
        self.tts_url = settings.MINIMAX_TTS_URL
        self.decision_logger = DecisionLogger()
        self.output_dir = Path("output/audio")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_voice(
        self,
        text: str,
        project_id: str,
        scene_index: int,
        voice_id: str = "English_CalmWoman",
    ) -> Optional[str]:
        await self.decision_logger.log(
            project_id=project_id,
            step=f"tts_start_scene_{scene_index}",
            prompt=text[:200],
            response={"status": "generating"},
            reasoning=f"Generating voice for scene {scene_index}",
        )

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }

                payload = {
                    "text": text,
                    "model": "speech-02-hd",
                    "voice_setting": {
                        "voice_id": voice_id,
                        "speed": 1.0,
                        "pitch": 0,
                        "emotion": "neutral",
                    },
                    "audio_setting": {
                        "sample_rate": 32000,
                        "format": "mp3",
                    },
                }

                url = f"{self.tts_url}/v1/t2a_v2?GroupId={self.group_id}"
                response = await client.post(url, headers=headers, json=payload)

                if response.status_code == 200:
                    result = response.json()

                    if "data" in result and "audio" in result["data"]:
                        audio_hex = result["data"]["audio"]
                        audio_bytes = bytes.fromhex(audio_hex)

                        project_dir = self.output_dir / project_id
                        project_dir.mkdir(parents=True, exist_ok=True)

                        audio_path = str(project_dir / f"scene_{scene_index}.mp3")
                        with open(audio_path, "wb") as f:
                            f.write(audio_bytes)

                        await self.decision_logger.log(
                            project_id=project_id,
                            step=f"tts_complete_scene_{scene_index}",
                            prompt=text[:200],
                            response={"audio_path": audio_path},
                            reasoning=f"Generated voice for scene {scene_index}",
                        )

                        return audio_path
                    else:
                        await self.decision_logger.log(
                            project_id=project_id,
                            step=f"tts_error_scene_{scene_index}",
                            prompt=text[:200],
                            response={
                                "error": "No audio in response",
                                "result": str(result)[:500],
                            },
                            reasoning=f"TTS response missing audio data",
                        )
                        return None
                else:
                    error = response.text
                    await self.decision_logger.log(
                        project_id=project_id,
                        step=f"tts_error_scene_{scene_index}",
                        prompt=text[:200],
                        response={"error": error},
                        reasoning=f"TTS API error: {response.status_code}",
                    )
                    return None

        except Exception as e:
            await self.decision_logger.log(
                project_id=project_id,
                step=f"tts_exception_scene_{scene_index}",
                prompt=text[:200],
                response={"error": str(e)},
                reasoning=f"TTS failed: {str(e)}",
            )
            return None

    async def generate_voices_for_scenes(
        self, texts: List[str], project_id: str
    ) -> List[Optional[str]]:
        audio_paths = []

        for i, text in enumerate(texts):
            path = await self.generate_voice(text, project_id, i)
            audio_paths.append(path)

        return audio_paths
