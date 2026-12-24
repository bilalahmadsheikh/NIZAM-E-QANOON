"""D-419: headings as a reader sees them (D-418 F6); the record is never changed"""
from nizam.shared.reader_heading import reader_heading


def test_an_amendment_marker_and_its_bracket_are_left_out():
    assert reader_heading("4[Rent of immoveable] property") == "Rent of immoveable property"
    assert reader_heading("Powers of the 4[Ombudsperson].") == "Powers of the Ombudsperson."
    assert reader_heading("SECTION 2 1[CLAUSE (m)]") == "SECTION 2 CLAUSE (m)"
    assert reader_heading("Directorate General 432[...] Internal Audit") == "Directorate General ... Internal Audit"
    assert reader_heading("1[Chancellor.") == "Chancellor."
    assert reader_heading("4[Repealed].") == "Repealed."


def test_the_laws_own_brackets_and_numbers_stay():
    assert reader_heading("Eviction.") == "Eviction."
    assert reader_heading("Offences under section 3 [as amended]") == "Offences under section 3 [as amended]"
    assert reader_heading("Rule 26.1 [General powers]") == "Rule 26.1 [General powers]"
    assert reader_heading("Article 25A") == "Article 25A"
    assert reader_heading("Rule 26.1[a] applies") == "Rule 26.1[a] applies"
    assert reader_heading(None) is None


def test_a_closing_bracket_whose_marker_was_cut_off_goes():
    assert reader_heading("Deleted]") == "Deleted"


def test_a_gazette_page_head_is_no_heading():
    assert reader_heading("] THE GAZETTE OF PAKISTAN, EXTRA., JUNE 30, 2021 331") is None
    assert reader_heading("]") is None
    assert reader_heading("THE GAZETTE OF PAKISTAN, EXTRA., MAY 6, 2025 1261(21)") is None


def test_the_api_serves_the_reader_heading():
    from nizam.api.search import ResolvedCitation
    c = ResolvedCitation(raw="s.155 ITO", resolved=True, provision_id="p", version_id="v", citation="s. 155",
                         heading="4[Rent of immoveable] property", law="Income Tax Ordinance, 2001", unresolved=None,
                         candidates=[], alternates=[])
    assert c.heading == "Rent of immoveable property"
