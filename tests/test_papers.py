"""D-464: the papers this project wrote (tools/papers): each one is found by the words people use for it, and its files are what its
definition builds. tests/test_papers_law_db.py reads the sections they rest on."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("docx")
pytest.importorskip("docxtpl")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "papers"))
import build as papers_build  # noqa: E402

from nizam.domain.documents import assist  # noqa: E402
from nizam.domain.documents.catalog import Catalog  # noqa: E402

DATA = ROOT / "data" / "documents"
ALL = Catalog(DATA).all()
PAPERS = papers_build.papers()


@pytest.mark.parametrize("said,wanted", [
    ("make me a rent agreement", "tenancy-agreement"),
    ("kiraya nama bana do", "tenancy-agreement"),
    ("کرایہ نامہ بنا دیں", "tenancy-agreement"),
    ("I want a notice to my brothers for partition of our house", "partition-notice"),
    ("write an application for maintenance, my husband pays nothing", "maintenance-application"),
    ("nan nafqa ki darkhwast likh do", "maintenance-application"),
    ("khula ka case likhna hai", "khula-suit"),
    ("خلع کی درخواست بنائیں", "khula-suit"),
    ("make the heirs authorisation for a succession certificate", "heirs-authorisation"),
    ("make a claim for my unpaid wages", "unpaid-wages-claim"),
    ("meri tankhwah nahi mili, application bana do", "unpaid-wages-claim"),
    ("write a complaint to the wafaqi mohtasib", "mohtasib-complaint"),
    ("write a complaint to the punjab ombudsman", "punjab-ombudsman-complaint"),
    ("draft an RTI application to a federal ministry", "information-request-federal"),
    ("prepare a right to information request to a punjab government department", "information-request-punjab"),
    ("write a cybercrime complaint, someone made a fake account of me", "cybercrime-complaint"),
    ("blackmail ki complaint likh do", "cybercrime-complaint"),
    ("make a notice for a bounced cheque", "dishonoured-cheque-notice"),
    ("check bounce ka notice banao", "dishonoured-cheque-notice"),
    ("write an application to register an FIR for theft", "fir-application"),
    ("fir ki darkhwast likh do chori hui hai", "fir-application"),
    ("make a 22-A petition, the police are not registering my FIR", "justice-of-peace-application"),
    ("draft a bail application after arrest", "bail-after-arrest"),
    ("draft a pre-arrest bail application", "bail-before-arrest"),
    ("make a vakalatnama", "vakalatnama"),
    ("وکالت نامہ بنا دیں", "vakalatnama"),
    ("make a power of attorney for my brother", "special-power-of-attorney"),
    ("mukhtar nama bana do", "special-power-of-attorney"),
])
def test_a_paper_is_found_by_the_words_people_use(said, wanted):
    assert assist.asks_for_document(said), said
    found = assist.match(ALL, said)
    assert found.templates and found.templates[0].id == wanted, [t.id for t in found.templates]


@pytest.mark.parametrize("paper", PAPERS, ids=lambda p: p["id"])
def test_the_files_are_what_the_definition_builds(paper):
    """an edit goes into tools/papers and is built; a file changed by hand would be lost at the next build"""
    folder = DATA / "templates" / paper["category"] / paper["id"]
    meta = json.loads((folder / "template.json").read_text(encoding="utf-8"))
    if meta["review"]["status"] != "draft":
        pytest.skip("reviewed by a person: its files stand on their own")
    docx = papers_build.docx_of(paper)
    built, sample = papers_build.record(paper, docx)
    assert built == meta and sample == json.loads((folder / "sample.json").read_text(encoding="utf-8"))


def test_no_paper_claims_a_review_it_has_not_had():
    for paper in PAPERS:
        review = papers_build.record(paper, b"")[0]["review"]
        assert review["status"] == "draft" and review["reviewed_by"] is None


def test_every_section_a_paper_prints_is_one_it_checks():
    """a section or article number in the words of a paper must be among the sections read for it"""
    for paper in PAPERS:
        checked = {re.sub(r"[^0-9A-Z]", "", str(unit).upper()) for _, unit, _ in paper["law"]}
        words = re.sub(r"\{\{.*?\}\}", "", paper["body"])
        for m in re.finditer(r"\b(?:sections?|articles?|rules?)\s+(\d+(?:-?[A-Z])?)(?:\(\w+\))*(?:\s+and\s+(\d+(?:-?[A-Z])?))?", words, re.I):
            for number in (n for n in m.groups() if n and len(n) < 4):        # a year is not a section
                assert re.sub(r"[^0-9A-Z]", "", number.upper()) in checked, (paper["id"], m.group(0))


def test_an_amount_prints_with_commas_and_a_year_does_not():
    from nizam.domain.documents.rendering import _display
    assert _display(350000, "number") == "350,000" and _display("45000", "number") == "45,000" and _display(90000.0, "number") == "90,000"
    assert _display(2019, "number") == "2019" and _display(0, "number") == "0" and _display("0123456789", "text") == "0123456789"
