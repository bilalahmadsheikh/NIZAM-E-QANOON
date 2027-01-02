"""Time-limit routes (docs/06 §7).

    GET  /v1/limitation/situations                         what people ask a time limit for, grouped
    GET  /v1/limitation/cases?area=&situation=|q=&as_of=   the cases the law prints for it, each in the law's own words
    POST /v1/limitation/last-day                           the last day for one of them, with every step and what it rests on

The reader chooses the case; the service never does (LIM-0). Dates typed here say when something happened to a person: they are
used for the reply and are not stored or logged (docs/11 §3).
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from nizam.domain.limitation import compute as C
from nizam.domain.limitation import service as S

AREA = Literal["punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb"]
KIND = Literal["suit", "appeal", "application", "notice"]
NOTE = ("This is what the law prints, counted from the date you gave. It is legal information, not advice. File well before the last "
        "day, and have a lawyer check it: other facts can move it either way.")


class Situation(BaseModel):
    key: str
    say: str
    say_ur: str


class SituationGroup(BaseModel):
    key: str
    say: str
    ur: str
    situations: list[Situation]


class Situations(BaseModel):
    groups: list[SituationGroup]


class Record(BaseModel):
    provision_id: str
    citation: str | None


class OtherPrint(Record):
    period: str
    of: Literal["federal", "punjab"]


class Clause(BaseModel):
    label: str | None
    text: str


class Case(Record):
    kind: KIND
    special: bool = Field(description="A law of its own sets this time, so the general Schedule's does not apply.")
    what: str = Field(description="What the case is for, as printed. Empty for a law of its own: read `begins`.")
    period: str | None
    begins: str = Field(description="When the time begins, as printed.")
    text: str
    clauses: list[Clause] = []
    copies: bool = Field(description="Days spent waiting for a certified copy are left out.")
    why_not: Literal["no_single_period", "print_looks_wrong"] | None = Field(None, description="Why no date is worked out for it.")
    other_print: OtherPrint | None = Field(None, description="The federal or the Punjab print, where it gives another period.")
    held_from: str | None = Field(None, description="The province whose print of a shared law this is.")


class Cases(BaseModel):
    as_of: date
    cases: list[Case]
    adopted: bool = Field(description="AJK and Gilgit-Baltistan: the federal print is shown; local changes are not held.")


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provision_id: str = Field(max_length=60)
    area: AREA
    begins: date
    as_of: date | None = None
    copy_asked: date | None = None
    copy_ready: date | None = None
    disability_ended: date | None = None
    acknowledged: date | None = None
    elsewhere_from: date | None = None
    elsewhere_to: date | None = None


class Step(BaseModel):
    code: str
    say: str
    days: int | None
    day: date | None
    rests_on: Record | None


class Said(BaseModel):
    code: str
    say: str
    rests_on: Record | None = None


class LastDay(BaseModel):
    status: Literal["complete", "conditional", "not_covered"]
    case: Case
    note: str
    begins: date | None = None
    base: date | None = Field(None, description="The period alone: the date that stands if nothing else is proved.")
    last_day: date | None = None
    sunday: bool = False
    passed: bool = False
    days_left: int = 0
    steps: list[Step] = []
    conditions: list[Said] = []
    rules: list[Said] = []
    may_change: list[Said] = []


def register(app, repo, resolved):
    engine = S.Limitation(repo.transaction)

    @app.get("/v1/limitation/situations", response_model=Situations)
    def situations():
        return S.situations()

    @app.get("/v1/limitation/cases", response_model=Cases)
    def cases(area: AREA, situation: str | None = Query(None, max_length=40), q: str = Query("", max_length=160), as_of: date | None = None):
        day = resolved(as_of)
        if not situation and not q.strip():
            raise HTTPException(422, "Choose a situation or type a few words.")
        try:
            return {"as_of": day} | engine.cases(area=area, day=day, situation=situation, q=q)
        except S.Unknown:
            raise HTTPException(404, "No such situation.") from None

    @app.post("/v1/limitation/last-day", response_model=LastDay)
    def last_day(body: Ask):
        day = resolved(body.as_of)
        facts = body.model_dump(exclude={"provision_id", "area", "begins", "as_of"})
        if body.begins.year < 1900 or any(v and v.year > 2200 for v in [body.begins, *facts.values()]):
            raise HTTPException(422, {"field": "begins", "message": "Look at the year again."})
        try:
            return {"note": NOTE} | engine.last_day(body.provision_id, body.begins, area=body.area, day=day, **facts)
        except S.Unknown:
            raise HTTPException(404, "That case is not in the law held for this area on this date.") from None
        except C.NotPossible as wrong:
            raise HTTPException(422, {"field": wrong.field, "message": str(wrong)}) from None
