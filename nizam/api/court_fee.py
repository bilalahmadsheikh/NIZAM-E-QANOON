"""Court-fee routes (docs/06 §8, D-476).

    GET  /v1/court-fee/kinds      what can be filed, in plain words
    POST /v1/court-fee            the fee for one of them, every figure with the law it is read from; or why none is given

Only the court's own fee. Process fees, copies, stamps and a lawyer's fee are named as separate and never added in (docs/06 §8).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from nizam.api.limitation import AREA, Record
from nizam.domain.court_fee import service as S

NOTE = ("This is the court's own fee as the law prints it. Serving notices, copies, stamps and a lawyer's fee are separate. It is legal "
        "information, not advice: the court's filing counter has the last word.")


class Kind(BaseModel):
    key: str
    say: str
    say_ur: str
    about: str
    amount: bool = Field(description="The fee turns on how much is claimed.")


class Kinds(BaseModel):
    kinds: list[Kind]


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(max_length=20)
    area: AREA
    amount: Decimal | None = Field(None, gt=0, le=Decimal("1e12"), max_digits=15, decimal_places=2, description="Rupees claimed.")
    as_of: date | None = None


class Line(BaseModel):
    say: str
    rests_on: Record


class Fee(BaseModel):
    status: Literal["none", "fee", "amount_needed", "not_settled"] = Field(
        description="none: no fee is payable. fee: `amount`. not_settled: the law held does not settle it, and `why`.")
    amount: Decimal | None = None
    lines: list[Line] = []
    why: str | None = None
    notes: list[str] = []
    valued_by: Record | None = Field(None, description="The section that says how the claim is valued.")
    note: str = NOTE


def register(app, repo, resolved):
    fees = S.CourtFee(repo.transaction)

    @app.get("/v1/court-fee/kinds", response_model=Kinds)
    def kinds():
        return {"kinds": S.kinds()}

    @app.post("/v1/court-fee", response_model=Fee)
    def fee(body: Ask):
        try:
            return fees.fee(body.kind, area=body.area, day=resolved(body.as_of), amount=body.amount)
        except S.Unknown:
            raise HTTPException(404, "No such filing.") from None
