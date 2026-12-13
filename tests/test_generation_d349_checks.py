"""D-349: T1's false rejections on golden dev, read claim by claim. Each rule is tested on the faithful claim it was
wrongly refusing (the claim and the law's words as served) and on a wrong claim it must still refuse."""
from nizam.generation.t1 import check, dropped_condition

PREEMPTION = ("6. Persons in whom the right of pre-emption vests.— (1) The right of pre-emption shall vest— (a) firstly, "
              "in Shafi Sharik; (2) Notwithstanding anything in sub-section (1), the right of pre-emption shall be "
              "exercisable only in case of 'Zaroorat' or to avoid 'Zarar'")
FAMILY_COURTS = ("6. The Court which shall have jurisdiction to try a suit will be that within the local limits of which- "
                 "(a) the cause of action wholly or in part has arisen, or (b) where the parties reside or last resided "
                 "together: Provided that in suits for dissolution of marriage or dower, the Court within the local "
                 "limits of which the wife ordinarily resides shall also have jurisdiction.")
S249A = ("249A. Power of magistrate to acquit accused at any stage Nothing in this Chapter shall be deemed to prevent a "
         "Magistrate from acquitting an accused at any stage of the case if, after hearing the prosecutor and the accused "
         "and for reasons to be recorded, he considers that the charge is groundless or that there is no probability of "
         "the accused being convicted of any offence.")
DISABILITY = ("10. Equity in the employment. (1) No person, institution, organization or entity, whether public or "
              "private, shall discriminate against a person on the ground of disability in the matters of employment, "
              "promotion, career development and enjoying fruits of his employment.")
HOSTEL = ("4. Guests other than students and staff.– (1) A person, not being student or staff of an organization or "
          "institution, shall not stay at a hostel exclusively managed and controlled by the organization or institution "
          "without prior permission in writing of the manager.")
ART113 = ("113. For specific performance of a contract. 1[Three years] The date fixed for the performance, or, if no such "
          "date is fixed, when the plaintiff has notice that performance is refused.")
CHILD_MARRIAGE = ("3. Registration of child marriages (1) No Nikah registrar shall register a marriage where one or both "
                  "the contracting parties are below the age of eighteen years.")
EDUCATION = ("25A. Right to education The State shall provide free and compulsory education to all children of the age "
             "of five to sixteen years in such manner as may be determined by law.")
S41 = ("41. Transfer by ostensible owner Where, with the consent, express or implied, of the persons interested in "
       "immoveable property, a person is the ostensible owner of such property and transfers the same for consideration, "
       "the transfer shall not be voidable on the ground that the transferor was not authorized to make it: provided that "
       "the transferee, after taking reasonable care to ascertain that the transferor had power to make the transfer, has "
       "acted in good faith.")
S13 = ("13. Retirement from service (1) A civil servant shall retire from service__ (i) on such date after he has "
       "completed 3[twenty] years of service qualifying for pension or other retirement benefits as the competent "
       "authority may, in public interest, direct; or (ii) where no direction is given under clause (i), on the completion "
       "of the sixtieth year of his age. (2) No direction under clause (i) of sub-section (1) shall be made until the civil "
       "servant has been informed in writing of the grounds on which it is proposed to make the direction, and has been "
       "given a reasonable opportunity of showing cause against the said direction.")
ART10 = ("10. Safeguards as to arrest and detention (1) No person who is arrested shall be detained in custody without being "
         "informed, as soon as may be, of the grounds for such arrest, nor shall he be denied the right to consult and be "
         "defended by a legal practitioner of his choice. (3) Nothing in clauses (1) and (2) shall apply to any person who "
         "is arrested or detained under any law providing for preventive detention. (4) No law providing for preventive "
         "detention shall be made except to deal with persons acting in a manner prejudicial to the integrity, security "
         "or defence of Pakistan.")
ARMS = ("9. Unlicensed possession of arms, etc. – No person shall have in his possession or under his control any arms, or "
        "any ammunition or military stores, except under a licence and in the manner and to the extent permitted thereby.")
S494 = ("494. Marrying again during lifetime of husband or wife Whoever, having a husband or wife living, marries in any "
        "case in which such marriage is void by reason of its taking place during the life of such husband or wife, shall "
        "be punished with imprisonment of either description for a term which may extend to seven years, and shall also "
        "be liable to fine. Exception __ This section does not extend to any person whose marriage with such husband or "
        "wife has been declared void by a Court of competent jurisdiction, nor to any person who contracts a marriage "
        "during the life of a former husband or wife.")
S120 = ("120. Rights and liabilities of parties Save as otherwise provided in this Chapter, each party has the rights and "
        "is subject to the liabilities of a seller as to that which he gives, and has the rights and is subject to the "
        "liabilities of a buyer as to that which he takes.")
S27 = ("27. Place of residence (1) Save as otherwise provided in this section, a person shall be deemed to be resident in "
       "an electoral area if his temporary or permanent address in the National Identity Card lies in the said electoral "
       "area. (2) A person who is in the service of Pakistan may apply for enrolment where he temporarily resides.")
SGA16 = ("16. Implied conditions as to quality or fitness Subject to the provisions of this Act, there is no implied "
         "warranty or condition as to the quality or fitness or any particular purpose of goods supplied under a contract "
         "of sale, except as follows :― (1) Where the buyer, expressly or by implication, makes known to the seller the "
         "particular purpose for which the goods are required, so as to show that the buyer relies on the seller’s skill "
         "or judgment, there is an implied condition that the goods shall be reasonably fit for such purpose.")
S60 = ("60. License when revocable A license may be revoked by the grantor, unless– (a) it is coupled with a transfer of "
       "property and such transfer is in force: (b) the licensee, acting upon the license, has executed a work of a "
       "permanent character and incurred expenses in the execution.")
LEAVE = ("13. Maternity leave.– (2) Such leave may not be granted for more than three times in the entire service of a "
         "female civil servant except in the case of a female civil servant employed in a vacation department who may be "
         "granted maternity leave without this restriction.")


def test_a_power_granted_without_may_supports_a_permission():
    assert check("The right of pre-emption can be exercised only in case of Zaroorat or to avoid Zarar.",
                 [PREEMPTION], {"gb"}, None) is None
    assert check("A suit for dissolution of marriage can be filed in a Family Court where the wife ordinarily resides.",
                 [FAMILY_COURTS], {"kp"}, None) is None
    assert check("A Magistrate may acquit an accused at any stage of the case if there is no probability of conviction.",
                 [S249A], {"fed"}, None) is None
    # a court that "shall not have jurisdiction", or a "Nothing ... shall apply" with no "prevent ... from", grants nothing
    assert check("A suit can be filed in that Court.", ["The Court shall not have jurisdiction to try such a suit."],
                 {"fed"}, None).startswith("T1_MODALITY")
    assert check("A Magistrate may acquit the accused.", ["Nothing in this section shall apply to a Magistrate."],
                 {"fed"}, None).startswith("T1_MODALITY")


def test_no_one_may_is_a_prohibition_not_a_permission():
    assert check("In Islamabad, no person, institution or entity, whether public or private, may discriminate against a "
                 "person on the ground of disability in employment.", [DISABILITY], {"fed"}, None) is None
    assert check("An employer may refuse to employ a person on the ground of disability.",
                 [DISABILITY], {"fed"}, None).startswith("T1_MODALITY")
    # a "no" before another clause does not turn that clause's permission into a prohibition
    assert check("No fee is charged, and an employer may refuse a disabled applicant.",
                 [DISABILITY], {"fed"}, None).startswith("T1_MODALITY")


def test_a_permission_bounded_by_only_restates_a_ban_with_its_exception():
    assert check("A person who is not a student or staff of an institution can stay at its hostel only with the "
                 "manager's prior written permission.", [HOSTEL], {"gb"}, None) is None
    assert check("A visitor can stay at an institution's hostel.", [HOSTEL], {"gb"}, None).startswith("T1_MODALITY")


def test_a_limitation_article_supports_must_be_filed_within_its_period():
    names = "Limitation Act, 1908, Art. 113 For specific performance of a contract"
    assert check("A suit for specific performance of a contract to sell property must be filed within three years.",
                 [ART113], {"fed"}, None, names=names) is None
    # the period is still checked, and the duty is read from that Act only
    assert check("A suit for specific performance must be filed within four years.",
                 [ART113], {"fed"}, None, names=names).startswith("T1_QUANTITY")
    assert check("A suit for specific performance must be filed within three years.", [ART113], {"fed"}, None,
                 names="Contract Act, 1872, s. 55").startswith("T1_MODALITY")


def test_the_readers_own_age_may_be_measured_against_the_laws():
    q = "Can a nikah registrar in Islamabad register the marriage of a 17-year-old?"
    assert check("No, a nikah registrar in Islamabad cannot register a marriage where one or both parties are below "
                 "eighteen, which includes a 17-year-old.", [CHILD_MARRIAGE], {"fed"}, None, question=q) is None
    q10 = "My son is 10 and we live in Larkana. Does the government have to give him free schooling?"
    assert check("Yes, the State shall provide free and compulsory education to every child aged five to sixteen, and a "
                 "ten-year-old falls within that range.", [EDUCATION], {"fed"}, None, question=q10) is None
    # not beside a value of the law's: the reader's number is all the claim states
    assert check("A ten-year-old has a right to free schooling.", [EDUCATION], {"fed"}, None,
                 question=q10).startswith("T1_QUANTITY")
    # the reader's number stated as the law's own value is refused, even beside one of the law's
    q16 = "Is the minimum age of marriage 16 in Islamabad?"
    assert check("The minimum age is sixteen for a girl and eighteen for a boy.", [CHILD_MARRIAGE], {"fed"}, None,
                 question=q16).startswith("T1_QUANTITY")
    # beside a term of punishment only, not the law's age, the reader's age is not measured against anything
    gb = ("2. (a) \"child\" means a person male or female who is under eighteen years of age; 4. Whoever performs any "
          "child marriage shall be punished with rigorous imprisonment which shall not be less than two years.")
    qgb = "In Gilgit a family is marrying off their 16-year-old daughter. Is that an offence there?"
    assert check("Yes, the marriage of a 16-year-old girl is an offence punishable by imprisonment of at least two years.",
                 [gb], {"gb"}, None, question=qgb).startswith("T1_QUANTITY")
    assert check("Yes, a child is a person under eighteen, so the marriage of a 16-year-old girl is a child marriage.",
                 [gb], {"gb"}, None, question=qgb) is None
    # an age the question never gave is the claim's invention
    assert check("A registrar cannot register the marriage of anyone below eighteen, such as a 15-year-old.",
                 [CHILD_MARRIAGE], {"fed"}, None, question=q).startswith("T1_QUANTITY")


def test_only_if_may_restate_the_proviso_the_claim_quotes():
    quote = ("provided that the transferee, after taking reasonable care to ascertain that the transferor had power to "
             "make the transfer, has acted in good faith")
    claim = ("The protection applies only if the transferee took reasonable care to check the transferor had power to "
             "transfer and acted in good faith.")
    assert check(claim, [S41], {"fed"}, None, quotes=(quote,)) is None
    assert check(claim, [S41], {"fed"}, None, quotes=()).startswith("T1_EXCLUSIVE")


def test_no_direction_shall_be_made_until_is_exclusive():
    assert check("The government can direct a civil servant to retire after twenty years of qualifying service, but only "
                 "in the public interest and after giving the civil servant a chance to respond.",
                 [S13], {"fed"}, None) is None


def test_islamabad_is_within_federal_law():
    claim = "Workers in Islamabad have the right to form and join a trade union of their own choice."
    src = ["3. Trade unions. Workers shall have the right to establish and join associations of their own choice."]
    assert check(claim, src, {"fed"}, None) is None
    assert check(claim, src, {"punjab"}, None).startswith("T1_PLACE")


def test_a_quote_ending_its_sentence_is_not_held_to_the_next():
    q = "Nothing in clauses (1) and (2) shall apply to any person who is arrested or detained under any law providing " \
        "for preventive detention."
    assert dropped_condition("The rights to be informed of grounds and to consult a lawyer do not apply to a person "
                             "arrested under any law providing for preventive detention.", [q], [ART10]) is None
    # a quote that is its whole sentence, stop included, keeps the conditions inside it to itself (Punjab Arms s. 9)
    assert dropped_condition("A person cannot keep a pistol at home without a licence.",
                             [ARMS[ARMS.index("No person"):]], [ARMS]) is None
    # the next sentence's own exception is still read when that sentence is quoted
    assert dropped_condition("No law providing for preventive detention shall be made.",
                             ["No law providing for preventive detention shall be made"], [ART10]) == "except"


def test_the_exception_heading_and_boilerplate_are_not_conditions():
    q = ("This section does not extend to any person whose marriage with such husband or wife has been declared void by "
         "a Court of competent jurisdiction")
    assert dropped_condition("The bigamy offence does not apply if the person's marriage has already been declared void "
                             "by a competent court.", [q], [S494]) is None
    q120 = ("each party has the rights and is subject to the liabilities of a seller as to that which he gives, and has "
            "the rights and is subject to the liabilities of a buyer as to that which he takes")
    assert dropped_condition("Each party to an exchange has the rights and liabilities of a seller for what he gives, "
                             "and of a buyer for what he takes.", [q120], [S120]) is None
    # "in this section" points at the section's own other sub-sections (Elections Act s. 27(2)): still a condition
    assert dropped_condition("A person is resident in an electoral area if the address on his identity card lies in it.",
                             ["a person shall be deemed to be resident in an electoral area if his temporary or permanent "
                              "address in the National Identity Card lies in the said electoral area"], [S27]) == "Save as"
    q16 = ("Where the buyer, expressly or by implication, makes known to the seller the particular purpose for which the "
           "goods are required, so as to show that the buyer relies on the seller’s skill or judgment")
    assert dropped_condition("A buyer who told the seller the particular purpose and relied on the seller's skill may "
                             "have an implied condition that the goods are fit for it.", [q16], [SGA16]) is None


def test_a_claim_naming_the_exceptions_keeps_them_and_a_real_drop_is_still_caught():
    q = "A license may be revoked by the grantor"
    assert dropped_condition("A licence can generally be taken back by the person who gave it, subject to certain "
                             "exceptions.", [q], [S60]) is None
    assert dropped_condition("A licence can be taken back by the person who gave it.", [q], [S60]) == "unless"
    leave = "Such leave may not be granted for more than three times in the entire service of a female civil servant"
    assert dropped_condition("Maternity leave may not be granted more than three times in a civil servant's service.",
                             [leave], [LEAVE]) == "except in"
