from pydantic import BaseModel, ConfigDict, Field


class PracticeSetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    course_id: str = Field(min_length=1, max_length=120)
    topic: str = Field(min_length=2, max_length=120)


class PracticeAnswerItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question_id: str = Field(min_length=1, max_length=120)
    selected_index: int = Field(ge=0, le=3)


class PracticeSetSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[PracticeAnswerItem] = Field(min_length=1, max_length=10)
