"""From a period and a date to the last day (docs/06 §7, LIM-2 to LIM-5). Pure: no database, no clock.

Each step names the section of the Limitation Act it applies, and the caller shows that section from its record. What a court
must be satisfied of (sufficient cause, good faith, fraud, due diligence) is never decided: those are returned as conditions.
Dates are calendar dates in Pakistan; no time of day is used.
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta

from nizam.domain.limitation.periods import Period


@dataclass(frozen=True)
class Step:
    section: str                    # the unit of the Limitation Act the step rests on, e.g. '12(1)'
    code: str                       # what happened; the words for it are the app's
    days: int | None = None
    day: date | None = None


@dataclass
class Result:
    status: str                     # complete | conditional
    base: date                      # the period alone, counted the safest way
    last_day: date                  # with what the person entered
    steps: list[Step] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)   # codes of what must still be shown to a court


def add(start: date, period: Period) -> date:
    """The last day of a period that begins after `start` (the first day is left out, s. 12(1)): three years from 15 March
    2024 end on 15 March 2027. A month with no such day ends on its last day, which is the earlier and safer reading."""
    if period.unit in ("day", "week"):
        return start + timedelta(days=period.count * (7 if period.unit == "week" else 1))
    months = start.year * 12 + start.month - 1 + period.count * (12 if period.unit == "year" else 1)
    year, month = divmod(months, 12)
    return date(year, month + 1, min(start.day, monthrange(year, month + 1)[1]))


class NotPossible(ValueError):
    """Dates that cannot be true together. `field` names the one to look at again."""
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def compute(period: Period, begins: date, *, kind: str, copies: bool = False, special: bool = False, pre_emption: bool = False,
            copy_asked: date | None = None, copy_ready: date | None = None,
            disability_ended: date | None = None,
            acknowledged: date | None = None,
            elsewhere_from: date | None = None, elsewhere_to: date | None = None) -> Result:
    """The last day for one row of the law.

    copies             an appeal, or an application for review or for leave to appeal: the cases s. 12(2) names
    special            the period is set by another law: only ss. 4, 9 to 18 and 22 of the Limitation Act help it, so a
                       disability (s. 6) and an acknowledgment (s. 19) are not applied (s. 29(2))
    copy_asked/ready   when a certified copy was applied for and when it was said to be ready (s. 12(2), (3), (5))
    disability_ended   the day a person who was a minor or of unsound mind when time began came out of it (ss. 6, 8)
    acknowledged       the day the other side signed a written acknowledgment (s. 19)
    elsewhere          a case brought in good faith in a court that could not hear it (s. 14): both days are counted
    """
    base = add(begins, period)
    steps = [Step("12(1)", "first_day_left_out", day=begins), Step("", "period_ends", day=base)]
    last, conditions = base, []

    if copy_asked or copy_ready:
        if not copies:
            raise NotPossible("copy_asked", "Time taken for a copy is left out of an appeal, a review or a request for leave to appeal only.")
        if not (copy_asked and copy_ready):
            raise NotPossible("copy_ready" if copy_asked else "copy_asked", "Both dates of the copy are needed.")
        if copy_ready < copy_asked:
            raise NotPossible("copy_ready", "The copy cannot be ready before it was asked for.")
        if copy_asked < begins:
            raise NotPossible("copy_asked", "The copy cannot be asked for before the decision.")
        if copy_asked > base:
            conditions.append("copy_asked_late")                    # nothing of the period was left to save
        else:
            between = max((copy_ready - copy_asked).days - 1, 0)    # the days between the two, neither of them counted
            last += timedelta(days=between)
            steps.append(Step("12(5)", "copy_time_left_out", days=between, day=last))

    if elsewhere_from or elsewhere_to:
        if kind == "appeal":
            raise NotPossible("elsewhere_from", "Time in another court is left out of a suit or an application only.")
        if not (elsewhere_from and elsewhere_to):
            raise NotPossible("elsewhere_to" if elsewhere_from else "elsewhere_from", "Both dates in the other court are needed.")
        if elsewhere_to < elsewhere_from:
            raise NotPossible("elsewhere_to", "The other case cannot end before it began.")
        if elsewhere_from < begins:
            raise NotPossible("elsewhere_from", "The other case cannot begin before time began to run.")
        if elsewhere_from > last:
            conditions.append("elsewhere_late")
        else:
            days = (elsewhere_to - elsewhere_from).days + 1
            last += timedelta(days=days)
            steps.append(Step("14", "other_court_left_out", days=days, day=last))
            conditions.append("good_faith")

    if acknowledged:
        if special:
            conditions.append("special_no_acknowledgment")
        elif kind == "appeal":
            raise NotPossible("acknowledged", "An acknowledgment gives fresh time for a suit or an application only.")
        elif acknowledged < begins:
            raise NotPossible("acknowledged", "The acknowledgment cannot be signed before time began to run.")
        elif acknowledged > base:                                   # "before the expiration of the period prescribed"
            conditions.append("acknowledged_late")
        else:
            last = max(last, add(acknowledged, period))
            steps.append(Step("19(1)", "fresh_time", day=last))
            conditions.append("signed_by_them")

    if disability_ended:
        if special or pre_emption:
            conditions.append("special_no_disability" if special else "pre_emption_no_disability")
        elif kind != "suit":
            raise NotPossible("disability_ended", "This extra time is for a suit, or for an application to carry out a decree: ask a lawyer about that one.")
        elif disability_ended < begins:
            conditions.append("disability_before")                  # it had ended when time began: nothing to add
        else:
            # s. 6: the same period again once it has ended; s. 8: never more than three years from that day
            longer = min(add(disability_ended, period), add(disability_ended, Period(3, "year", "three years")))
            if longer > last:
                last = longer
                steps.append(Step("6(1)", "after_disability", day=last))
            else:
                steps.append(Step("8", "disability_adds_nothing", day=last))
            conditions.append("disability_proved")

    status = "conditional" if conditions else "complete"
    return Result(status, base, last, steps, conditions)
