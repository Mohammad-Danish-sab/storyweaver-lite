from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.auth import get_current_account
from app.core.generative_ai import generate_story
from app.models.account import ParentAccountModel

router = APIRouter()


class StoryGenerationRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=200)
    age_band: Literal["under-6", "6-8", "9-12"] = "6-8"
    language: Literal["en", "kn"] = "en"


@router.post("/ai/story")
async def create_ai_story(
    request: StoryGenerationRequest,
    _: ParentAccountModel = Depends(get_current_account),
):
    story = await generate_story(request.topic.strip(), request.age_band, request.language)
    return {**story, "language": request.language}
