import json
from typing import Any, Dict, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.database import DecisionLogDB


class DecisionLogger:
    def __init__(self):
        self.engine = create_async_engine(settings.DATABASE_URL, echo=False)
        self.async_session = sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    async def log(
        self,
        project_id: str,
        step: str,
        prompt: str,
        response: Any,
        reasoning: str,
        metadata: Optional[Dict] = None,
    ) -> str:
        if hasattr(response, "model_dump"):
            try:
                response = response.model_dump(mode="json")
            except:
                response = str(response)

        if not isinstance(response, dict):
            try:
                import json

                json.dumps(response)
                response = {"value": response}
            except:
                response = {"value": str(response)}

        if metadata and hasattr(metadata, "model_dump"):
            try:
                metadata = metadata.model_dump(mode="json")
            except:
                metadata = None

        async with self.async_session() as session:
            decision = DecisionLogDB(
                project_id=project_id,
                step=step,
                prompt=str(prompt)[:4000],
                response=response,
                reasoning=str(reasoning)[:2000],
                meta_data=metadata or {},
            )

            session.add(decision)
            await session.commit()

            return decision.id

    async def get_decisions(self, project_id: str) -> list:
        from sqlalchemy import select

        async with self.async_session() as session:
            result = await session.execute(
                select(DecisionLogDB)
                .where(DecisionLogDB.project_id == project_id)
                .order_by(DecisionLogDB.timestamp)
            )

            return result.scalars().all()

    async def get_decision_by_step(
        self, project_id: str, step: str
    ) -> Optional[DecisionLogDB]:
        from sqlalchemy import select

        async with self.async_session() as session:
            result = await session.execute(
                select(DecisionLogDB)
                .where(DecisionLogDB.project_id == project_id)
                .where(DecisionLogDB.step == step)
                .order_by(DecisionLogDB.timestamp.desc())
                .limit(1)
            )

            return result.scalar_one_or_none()

    async def update_decision_prompt(self, decision_id: str, new_prompt: str) -> bool:
        from sqlalchemy import update

        async with self.async_session() as session:
            await session.execute(
                update(DecisionLogDB)
                .where(DecisionLogDB.id == decision_id)
                .values(prompt=new_prompt)
            )
            await session.commit()

            return True

    def format_decision_for_rebuild(self, decision: DecisionLogDB) -> dict:
        return {
            "id": decision.id,
            "step": decision.step,
            "timestamp": decision.timestamp.isoformat() if decision.timestamp else None,
            "prompt": decision.prompt,
            "response": decision.response,
            "reasoning": decision.reasoning,
            "metadata": decision.meta_data,
        }
