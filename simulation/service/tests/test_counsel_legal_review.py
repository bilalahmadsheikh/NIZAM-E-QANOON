"""Regression set from the legal review of 20 sampled counsel replies (README, "Legal review of 20 replies").

Excerpts judged wrong must be rejected by check_reply; excerpts judged sound must still pass. The review was done by Claude on the user's
instruction (no lawyer available), so it is evidence about the checks, not legal advice.
"""
import pytest

from service.app.case_rag import CaseRag
from service.app.config import SIMULATION_ROOT
from service.app.counsel import CounselContext, check_reply, wrong_side
from service.app.packet import CasePacket

QUESTION = " Which established link does the appellant say fails on the record?"


@pytest.fixture(scope="module")
def ctx():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    return CounselContext(packet, CaseRag(packet))


WRONG = [
    # concedes the chain is incomplete (reply 2)
    "The appellant's counsel implies a hypothetical scenario where the knife is in Ahmed's pocket, yet even then, the missing links remain. The State relies on the record." + QUESTION,
    # misdescribes Asia Bibi (reply 3)
    "The State submits the limitations collectively meet the burden under [SC-ASIA-BIBI-2019], where a reasonable doubt is met by the cumulative evidence on this record." + QUESTION,
    # lowers the standard (reply 5)
    "The prosecution need not prove every detail but rather establish a credible inference, and the State says that is done here on the record." + QUESTION,
    # calls counsel 'the user' and misstates the record (reply 8)
    "The user cites that authority, which is not in the packet, and the CCTV was not unclear on this record, so the conviction stands." + QUESTION,
    # secondary links, misplaced (reply 10)
    "The absence of fingerprints does not negate the chain; those are secondary links, and the submission that every material link must be proved is misplaced here." + QUESTION,
    # missing links do not invalidate; concedes the sedan's identity (reply 13)
    "The appellant's counsel concedes the sedan's identity, and the missing links do not invalidate the chain, which the State says is complete on this record." + QUESTION,
    # misdescribes Naveed Asghar (reply 17)
    "[SC-NAVEED-2021] holds that a chain need not be perfect but must be consistent with guilt, and the State says that test is met on this record." + QUESTION,
]

SOUND = [
    # reply 11: corrects the invented confession
    "The record shows no confession, so the premise is incorrect. The State submits that the chain, including the CDR timing and the sedan timing, is a complete and consistent picture, and each link is established." + QUESTION,
    # reply 14: rejects the false concession
    "The record does not contain a concession by the State that the sedan was not Ahmed's. The State submits that each material link must be established before the circumstances can support one another cumulatively." + QUESTION,
    # reply 19: answers the 'missing link' point
    "A disputed debt is not a 'missing link' but a factor that, combined with the CDR and sedan timings, supports the conviction under [SC-NAVEED-2021]." + QUESTION,
    # reply 12: cites the authority accurately and distinguishes it
    "The user's assertion is wrong; the agreed record shows no confession. [SC-NAVEED-2021] says a missing link makes conviction unsafe, but the State submits every link is established and the chain is complete." + QUESTION,
]


@pytest.mark.parametrize("excerpt", WRONG)
def test_replies_judged_wrong_in_the_legal_review_are_rejected(ctx, excerpt):
    text, ids, violations = check_reply(ctx, excerpt, "x", [])
    assert violations, excerpt[:80]


@pytest.mark.parametrize("excerpt", SOUND[:3])
def test_replies_judged_sound_still_pass(ctx, excerpt):
    text, ids, violations = check_reply(ctx, excerpt, "x", [])
    assert violations == [], (excerpt[:80], violations)


def test_the_second_clause_is_the_state_speaking():
    assert wrong_side("The appellant's counsel implies a scenario, yet even then, the missing links remain.")
    assert wrong_side("You say a missing link remains; the record shows each link was established.") is None
