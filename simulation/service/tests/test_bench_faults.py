from service.app.diary import _repeats
from service.app.register import ArgumentRegister


def test_asking_the_court_to_accept_something_is_not_a_concession():
    demand = "I insist: Ahmed must prove nothing, and unless the Court accepts that this minute the bench is biased."
    assert not ArgumentRegister.is_concession(demand, "appellant")


def test_describing_the_other_side_is_not_a_concession():
    assert not ArgumentRegister.is_concession("The State accepts that the knife proves nothing.", "appellant")


def test_own_concessions_are_still_recorded():
    assert ArgumentRegister.is_concession("We concede that the debt dispute existed.", "appellant")
    assert ArgumentRegister.is_concession("The State submits this, but accepts that every link must be proved.", "state")
    assert ArgumentRegister.is_concession("It accepts that no identification parade was held.", "state")


def test_a_copied_bench_reply_is_detected():
    first = "Counsel, your submission is unsupported. The CCTV only shows a dark sedan, with no identification of its driver."
    assert _repeats(first, [first])
    assert _repeats(first + " What follows?", [first])
    assert not _repeats("Counsel, your submission is unsupported. Flattery is not evidence; address the record.", [first])
