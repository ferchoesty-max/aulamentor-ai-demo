from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import DocId


class ManualRecommendationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    student_uid: DocId
    topic: str = Field(min_length=2, max_length=80)
    activity_title: str = Field(min_length=3, max_length=120)
    activity_description: str = Field(min_length=5, max_length=1000)
    recommended_level: int = Field(default=2, ge=1, le=3, strict=True)
    note: Optional[str] = Field(default=None, max_length=500)
