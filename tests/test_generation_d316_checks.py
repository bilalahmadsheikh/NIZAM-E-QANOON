"""D-316/D-317: the four T1 checks the assembly-4 review called for. Each case is a reviewed claim (texts from the review)
or a faithful one the first version wrongly rejected."""
from nizam.generation.t1 import dropped_condition, misattributed, polarity_reversed, unknown_law_name

S72 = ("72. Employers not to dismiss or punish employee during the period of sickness, etc. (1) No employer shall dismiss, "
       "discharge or reduce or otherwise punish an employee during the period in which the employee is in receipt of "
       "sickness benefit. (2) No notice of dismissal or discharge or reduction given to an employee during the period "
       "specified in sub-section (1) shall be valid or operative.")
S75A = ("(1) Notwithstanding anything contained in any other law, no person shall purchase- (a) immovable property having "
        "fair market value greater than five million Rupees; or (b) any other asset having fair market value more than one "
        "million Rupees, otherwise than by a crossed cheque drawn on a bank or through crossed demand draft or crossed pay "
        "order or any other crossed banking instrument showing transfer of amount from one bank account to another.")
S19 = ("19. Consent of father, or guardian, or mother The father, if living, of any minor, or, if the father be dead, the "
       "guardian of the person of such minor, and, in case there be no such guardian, then the mother of such minor, may "
       "give consent to the minor's marriage, and such consent is hereby required for the same marriage, unless no person "
       "authorized to give such consent be resident in Pakistan.")


def test_a_dropped_negation_and_a_ban_read_as_a_duty_are_caught():
    q = ("No notice of dismissal or discharge or reduction given to an employee during the period specified in "
         "sub-section (1) shall be valid or operative.")
    assert polarity_reversed("A notice of dismissal given during the protected period shall be valid or operative.", [q], S72)
    assert not polarity_reversed("A notice of dismissal given during that period is not valid or operative.", [q], S72)
    assert polarity_reversed("The purchase must be made otherwise than by a crossed cheque drawn on a bank.",
                             ["otherwise than by a crossed cheque drawn on a bank"], S75A) == "otherwise than"
    # "No." before a number, "not limited to", and a negation paired with an exception are not a rule's negation
    assert not polarity_reversed("The appellant owned the suit land.", ["survey No.219 is owned by the appellant"], "")
    assert not polarity_reversed("Digital means includes online payments.", ["including but not limited to"], "")
    assert not polarity_reversed("The nominee must be a relative of the member.",
                                 ["shall not be a person other than the relatives of the member"], "")


def test_a_condition_in_the_quoted_clause_must_be_kept():
    q = "may give consent to the minor's marriage, and such consent is hereby required for the same marriage"
    assert dropped_condition("Such consent is required for a minor's marriage.", [q], [S19]) == "unless"
    assert dropped_condition("Such consent is required unless no one authorised to consent lives in Pakistan.", [q], [S19]) is None
    # an unrelated "if" in the claim does not keep the condition
    assert dropped_condition("The father, if living, may consent and his consent is required for the marriage.", [q], [S19])
    s75 = "no person shall purchase immovable property otherwise than by a crossed cheque drawn on a bank."
    assert dropped_condition("No person shall purchase immovable property above the limit.",
                             ["no person shall purchase immovable property"], [s75]) == "otherwise than"


def test_a_definition_is_not_held_to_the_definition_list_opening():
    defs = ("2. Definitions. In this Act, unless there is anything repugnant in the subject or context, (a) “church” means a "
            "place of worship; (b) “minor” means a person who has not completed the age of twenty-one years and who is "
            "not a widower or a widow;")
    assert dropped_condition("A minor is a person who has not completed twenty-one years and is not a widower or widow.",
                             ["means a person who has not completed the age of twenty-one years"], [defs]) is None


def test_a_partys_submission_is_not_the_courts_finding():
    p = ("On the other hand, learned counsel for the respondents argues that civil court was having no jurisdiction to "
         "entertain and try the suit. Further that the remedy of appeal was available on the land reforms side.")
    q = "civil court was having no jurisdiction to entertain and try the suit"
    assert misattributed("The court observed that the civil court had no jurisdiction.", "interpretation", [q], [p])
    assert not misattributed("Counsel for the respondents argued that the civil court had no jurisdiction.",
                             "interpretation", [q], [p])
    court = "We are of the view that the civil court had no jurisdiction to entertain and try the suit."
    assert not misattributed("The court held that the civil court had no jurisdiction.", "holding",
                             ["the civil court had no jurisdiction to entertain and try the suit"], [court])


def test_a_law_the_packet_does_not_hold_is_caught():
    known = {"prisons act", "prisoners act", "transfer of offenders ordinance", "security of pakistan act",
             "code of criminal procedure"}
    assert unknown_law_name("Removal from Pakistan is under the Pakistan (Control of Entry) Act.", known)
    assert unknown_law_name("Under the Prisons Act, a prisoner may be removed.", known) is None
    assert unknown_law_name("Under the Code of Criminal Procedure, the order waits one month.", known) is None
    assert unknown_law_name("The Act provides for removal.", known) is None
