"""How a case goes, stage by stage (docs/06 §10, D-495).

    GET /v1/courses                          the courses there are
    GET /v1/courses/criminal?area=punjab      its stages in that area, each with the law's own printed words
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import HTTPException, Path, Query
from pydantic import BaseModel, Field

from nizam.api.forum import Words
from nizam.api.limitation import AREA
from nizam.domain.course import service as S

NOTE = "This is what the law prints, in the order it happens. It is legal information, not advice. A case can skip a stage, or come back to one."


class About(BaseModel):
    key: str
    say: str
    say_ur: str
    line: str


class Courses(BaseModel):
    courses: list[About]


class Stage(BaseModel):
    say: str
    court: Literal["session", "magistrate"] | None = Field(None, description="The court this stage is for; none means both, or a civil court.")
    law: Words


class Part(BaseModel):
    say: str
    steps: list[Stage]
    where: str | None = Field(None, description="A trouble of the where-to-go page (`/v1/forum`).")
    limit: str | None = Field(None, description="A time-limit situation (`/v1/limitation/cases`).")
    fee: str | None = Field(None, description="A court-fee kind (`/v1/court-fee`).")
    courtroom: bool = Field(False, description="The courtroom shows this part being played.")


class CourseOut(BaseModel):
    key: str
    say: str
    parts: list[Part]
    why: str | None = Field(None, description="Why there are no stages.")
    notes: list[str] = []
    note: str = NOTE


def register(app, repo, resolved):
    course = S.Course(repo.transaction)

    @app.get("/v1/courses", response_model=Courses)
    def courses():
        return {"courses": S.courses()}

    @app.get("/v1/courses/{key}", response_model=CourseOut)
    def one(key: Annotated[str, Path(max_length=20)], area: AREA, as_of: Annotated[date | None, Query()] = None):
        try:
            return course.course(key, area=area, day=resolved(as_of))
        except S.Unknown:
            raise HTTPException(404, "No such course.") from None
