"""Where to go (docs/06 §8, D-477) and what happens in order (§10, D-478).

    GET /v1/forum/troubles                   what people need a court or an office for, in plain words
    GET /v1/forum?trouble=rent&area=punjab    the court or office the law names for it there, in the law's own printed words
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import HTTPException, Query
from pydantic import BaseModel, Field

from nizam.api.limitation import AREA, Record
from nizam.domain.forum import service as S

NOTE = ("This is what the law prints. It is legal information, not advice. A court can send a case elsewhere, and more than one place may be open "
        "for the same trouble.")


class Trouble(BaseModel):
    key: str
    say: str
    say_ur: str
    emergency: bool = Field(False, description="Somebody may be in danger: show the emergency line first.")


class Group(BaseModel):
    key: str
    say: str
    troubles: list[Trouble]


class Troubles(BaseModel):
    groups: list[Group]


class Words(BaseModel):
    quote: str = Field(description="The words as the law prints them, taken from the record.")
    rests_on: Record


class Place(BaseModel):
    go: str
    when: str | None = Field(None, description="The case this place is for, where the trouble has more than one.")
    law: list[Words]
    note: str | None = None


class Step(BaseModel):
    stage: Literal["first", "then", "after"] = Field(description="Before filing, what the court or office does, or where a decision is taken next.")
    say: str
    law: Words


class Where(BaseModel):
    key: str
    say: str
    places: list[Place]
    steps: list[Step] = Field([], description="What the law sets down, in order; only what the area's law prints.")
    why: str | None = Field(None, description="Why no place is given.")
    limit: str | None = Field(None, description="The time-limit situation for it (`/v1/limitation/cases`).")
    fee: str | None = Field(None, description="The court-fee kind for it (`/v1/court-fee`).")
    course: str | None = Field(None, description="How such a case goes, stage by stage (`/v1/courses`).")
    papers: list[str] = Field([], description="Templates for it (`/v1/documents`); one may not be served.")
    note: str = NOTE


def register(app, repo, resolved):
    forum = S.Forum(repo.transaction)

    @app.get("/v1/forum/troubles", response_model=Troubles)
    def troubles():
        return {"groups": S.troubles()}

    @app.get("/v1/forum", response_model=Where)
    def where(trouble: Annotated[str, Query(max_length=30)], area: AREA, as_of: Annotated[date | None, Query()] = None):
        try:
            return forum.where(trouble, area=area, day=resolved(as_of))
        except S.Unknown:
            raise HTTPException(404, "No such trouble.") from None
