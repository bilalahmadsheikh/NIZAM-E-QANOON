"""docs/06 §8 against the released corpus: every line of fees.yaml is printed in the law today (D-476)."""
from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("NIZAM_DB_TESTS", "1") == "1", reason="database tests are off")
DAY = date.today()


@pytest.fixture(scope="module")
def fees():
    from nizam.domain.court_fee.service import CourtFee
    from nizam.storage.library_read import LibraryRead
    repo = LibraryRead()
    try:
        repo.open()
        with repo.transaction() as conn:
            conn.execute("SELECT 1")
    except Exception as error:                                       # noqa: BLE001
        pytest.skip(f"no database: {type(error).__name__}")
    yield CourtFee(repo.transaction)
    repo.close()


def test_every_word_the_table_reads_is_printed_in_the_law(fees):
    from nizam.domain.court_fee.service import table
    t, lost = table(), []
    for e in t["free"]:
        lost += [(e["document"], w) for w in (e["criminal"], e["small"]) if not fees._says(e, e["unit"], w, DAY)]
        lost += [(e["document"], e["unless"])] if e.get("unless") and not fees._unit(e["document"], e["unless"], DAY) else []
    for e in t["claim"]:
        lost += [(e["document"], w) for w in (e["rate"], e["most"], e.get("least", "")) if not fees._says(e, e["unit"], w, DAY)]
        lost += [] if fees._says(e, e["half"]["unit"], e["half"]["words"], DAY) and fees._unit(e["document"], e["valued"], DAY) else [(e["document"], "half or valued")]
    lost += [(e["document"], e["unit"]) for e in t["family"] if not fees._says(e, e["unit"], e.get("none") or e["fee"], DAY)]
    assert not lost and fees._unit(t["scale"]["document"], t["scale"]["unit"], DAY)


@pytest.mark.parametrize("kind,area,amount,status,fee", [
    ("claim", "punjab", 150000, "fee", "11250"), ("claim", "kp", 400000, "fee", "15000"), ("claim", "sindh", 20000, "none", None),
    ("claim", "sindh", 400000, "not_settled", None), ("criminal", "ajk", None, "none", None), ("family", "balochistan", None, "fee", "15"),
    ("family", "ajk", None, "none", None), ("possession", "punjab", 100000, "fee", "3750")])
def test_the_law_as_held(fees, kind, area, amount, status, fee):
    got = fees.fee(kind, area=area, day=DAY, amount=amount and Decimal(amount))
    assert got["status"] == status and got["amount"] == (fee and Decimal(fee))
    assert all(line["rests_on"]["citation"] for line in got["lines"])
