"""Family and inheritance: maintenance before the Chairman, a suit for dissolution with khula, and the heirs' authorisation that
NADRA's succession units ask for, in the words of the Rules' own form (D-464)."""
from common import AYESHA, IMRAN, NADIA, NOT_KNOWN, by, fact, no, page, person, step

COURT = "filed in a Family Court, where the facts, the claims joined to it and the witnesses' schedule decide the case"

PAPERS = [
    {
        "id": "maintenance-application", "category": "family_and_inheritance", "kind": "application_or_letter",
        "title": "Application to the Chairman for Maintenance (Wife or Child)",
        "purpose": "Application to the Chairman of the Union Council for a certificate fixing the maintenance a husband or father must pay, "
                   "under section 9 of the Muslim Family Laws Ordinance 1961",
        "keywords": ["maintenance", "nan nafqa", "nafqa", "kharcha", "husband not paying", "child maintenance", "children expenses",
                     "union council", "arbitration council", "wife", "father"],
        "fields": [
            ("application_date", "Date of the application", "date", "2027-01-05"),
            ("union_council", "Union Council and its city", "text", "Union Council 74, Islampura, Multan"),
            *person("applicant", "Your", NADIA, phone=True),
            ("applicant_is", "You apply as", "text", "wife, and mother of the children", {"help": "Wife, mother of the child, or grandmother of the child"}),
            *person("respondent", "The husband's or father's", ("Waqas Ahmed", "Nazir Ahmed", "36302-8765432-1", "House 3, Gulgasht Colony, Multan", ""),
                    cnic_required=False),
            ("marriage_date", "Date of the marriage", "date", "2018-04-14"),
            ("children", "Children: names and ages", "multiline", "Hamza Waqas, 7 years\nZoya Waqas, 4 years",
             {"required": False, "help": "One on each line", "max": 1000}),
            ("since_when", "Since when has nothing, or not enough, been paid", "text", "March 2026"),
            ("facts", "What happened", "multiline",
             "In March 2026 the respondent sent me and the children to my parents' house and has paid nothing for us since, although he works as a supervisor in a textile mill.",
             {"max": 3000}),
            ("his_income", "What you know of his work and income", "text", "supervisor in a textile mill, about Rs 90,000 a month", {"required": False, "max": 300}),
            ("monthly_amount", "The amount you ask for each month, in rupees", "number", 40000, {"min": 1}),
            ("amount_covers", "What that amount is for", "text", "food, clothing, medicines, rent and the children's school fees", {"max": 400}),
        ],
        "body": """
# APPLICATION FOR MAINTENANCE

^ (Section 9 of the Muslim Family Laws Ordinance 1961)

To:
The Chairman,
{{ union_council }}

Date: {{ application_date }}

APPLICANT: {{ applicant_name }}, son/daughter/wife of {{ applicant_parent }}, CNIC No. {{ applicant_cnic }}, resident of {{ applicant_address }}, telephone {{ applicant_phone }}

RESPONDENT: {{ respondent_name }}, son/daughter/wife of {{ respondent_parent }}, CNIC No. {{ respondent_cnic }}, resident of {{ respondent_address }}

The applicant states:

1. The applicant applies as {{ applicant_is }}.

2. The marriage with the respondent took place on {{ marriage_date }}.

3. Children of the marriage: {{ children }}

4. The respondent has failed to maintain them adequately since {{ since_when }}. What happened: {{ facts }}

5. The respondent's work and income, so far as the applicant knows: {{ his_income }}.

6. The applicant asks for Rs {{ monthly_amount }} for each month, for {{ amount_covers }}.

7. The applicant therefore requests that an Arbitration Council be constituted under section 9 of the Muslim Family Laws Ordinance 1961 to determine the matter, and that a certificate be issued specifying the amount the respondent shall pay as maintenance.

8. This application is made in addition to, and without giving up, any other legal remedy.

The contents of this application are true to the best of the applicant's knowledge and belief.

---
Signature or thumb impression: ______________________________
{{ applicant_name }}
CNIC No. {{ applicant_cnic }}
""",
        "law": [
            (3910, "9", "apply to the Chairman who shall constitute an Arbitration Council to determine the matter"),
            (3910, "9", "the mother or grandmother of the child may, in addition to seeking any other legal remedy, apply to the Chairman"),
            (3910, "9", "shall be recoverable as arrears of land revenue"),
            (4081, "17-A", "on the date of the first appearance of the defendant, fix interim monthly maintenance for wife or a child"),
        ],
        "facts": {
            "advisory": fact(
                "This is one of two ways. The Chairman can issue a certificate for maintenance; a Family Court can decree it, and there the "
                "court fixes interim monthly maintenance on the first date the defendant appears. Applying to the Chairman does not take away the other.",
                by(3910, "section 9(1) and (1A); Family Courts Act 1964, section 17-A(1)")),
            "office": fact("The Chairman of the Union Council, or the officer the Government has authorised to act as the Chairman under the Ordinance.",
                           by(3910, "sections 2(b) and 9")),
            "attachments": {**NOT_KNOWN, "note": "Not listed in the Ordinance."},
            "procedure": [
                step("Give the application to the Chairman of the Union Council where the wife is living, and ask for a dated receipt on your copy.",
                     page("https://joshandmakinternational.com/resources/laws-of-pakistan/general-category/family-laws-of-pakistan/the-west-pakistan-rules-under-muslim-family-laws-ordinance-1961-10th-july-1961/",
                          "news", "Rules under the Ordinance, 1961, as printed by a law firm; the official print was not found.")),
                step("The Chairman constitutes an Arbitration Council: the Chairman and one representative of each side.", by(3910, "sections 2(a) and 9(1)")),
                step("The Council may issue a certificate specifying the amount to be paid.", by(3910, "section 9(1) and (1A)")),
                step("An amount under the certificate that is not paid in time is recovered as arrears of land revenue.", by(3910, "section 9(3)")),
                step("Either side may ask the Collector to revise the certificate, within the time and in the manner the rules prescribe.", by(3910, "section 9(2)")),
                step("It helps to take the nikahnama, the children's birth certificates or B-Forms, both CNIC copies and proof of expenses."),
            ],
            "procedure_note": "The Ordinance sets the steps; what each Union Council asks to see with the application was not found on an official page.",
        },
        "open": ["Which fee, if any, does a Union Council charge for this application?", "Which papers does it ask for with the application?"],
    },
    {
        "id": "khula-suit", "category": "family_and_inheritance", "kind": "petition_or_pleading",
        "title": "Suit for Dissolution of Marriage, with Khula",
        "purpose": "Plaint for a wife in the Family Court asking for dissolution of her marriage on the grounds the law gives, and in the "
                   "alternative by khula",
        "keywords": ["khula", "divorce by wife", "dissolution of marriage", "talaq", "family court", "separation", "cruelty", "leave husband"],
        "lawyer": f"It is {COURT}.",
        "profile": "civil-court", "witnesses": 0, "signatures": 2,
        "fields": [
            ("court_city", "City of the Family Court", "text", "Multan"),
            *person("plaintiff", "The wife's", NADIA, phone=True),
            *person("defendant", "The husband's", ("Waqas Ahmed", "Nazir Ahmed", "36302-8765432-1", "House 3, Gulgasht Colony, Multan", ""), cnic_required=False),
            ("marriage_date", "Date of the marriage", "date", "2018-04-14"),
            ("marriage_place", "Where the marriage took place", "text", "Multan"),
            ("dower", "Dower (haq mehr): how much, and what has been paid", "text", "Rs 200,000, of which nothing has been paid", {"max": 400}),
            ("children", "Children: names, ages and with whom they live", "multiline", "Hamza Waqas, 7 years, and Zoya Waqas, 4 years, both living with the plaintiff",
             {"required": False, "max": 1000}),
            ("living_apart_since", "Living apart since", "text", "March 2026"),
            ("grounds", "What the husband has done or failed to do", "multiline",
             "The defendant has paid nothing for the maintenance of the plaintiff since January 2025. He has beaten her on several occasions, the last in March 2026, when he turned her out of the house.",
             {"help": "With dates and places. Plain facts, no legal words", "max": 5000}),
            ("other_claims", "Other claims joined to the suit", "multiline", "Dower of Rs 200,000 and the return of the dowry articles in the attached list",
             {"required": False, "help": "Dower, dowry, maintenance, personal property, custody", "max": 2000}),
            ("witness_list", "Witnesses: name, address and what each will say", "multiline",
             "1. Ghulam Rasool, House 9, Mohalla Islampura, Multan: the plaintiff's return to her parents' house and the absence of maintenance\n2. Rukhsana Bibi, same address: the injuries she saw in March 2026", {"max": 3000}),
            ("document_list", "Documents attached", "multiline", "1. Nikahnama\n2. CNIC copy of the plaintiff\n3. B-Forms of the children\n4. List of dowry articles", {"max": 2000}),
            ("signing_date", "Date of signing", "date", "2027-01-08"),
            ("advocate_name", "Advocate's name", "text", "Rizwan Malik", {"required": False}),
        ],
        "body": """
# IN THE COURT OF THE JUDGE, FAMILY COURT, {{ court_city }}

^ Family Suit No. ____________ of ________

{{ plaintiff_name }}, son/daughter/wife of {{ plaintiff_parent }}, CNIC No. {{ plaintiff_cnic }}, resident of {{ plaintiff_address }}, telephone {{ plaintiff_phone }}

^ PLAINTIFF

^ versus

{{ defendant_name }}, son/daughter/wife of {{ defendant_parent }}, CNIC No. {{ defendant_cnic }}, resident of {{ defendant_address }}

^ DEFENDANT

# SUIT FOR DISSOLUTION OF MARRIAGE, AND IN THE ALTERNATIVE BY KHULA

Respectfully submitted:

1. That the plaintiff was married to the defendant on {{ marriage_date }} at {{ marriage_place }}. The nikahnama is attached.

2. That the dower was fixed as follows: {{ dower }}.

3. That the children of the marriage are: {{ children }}.

4. That the parties have lived apart since {{ living_apart_since }}.

5. That the facts on which the plaintiff seeks dissolution of the marriage are these: {{ grounds }}

6. That on these facts the plaintiff is entitled to a decree for the dissolution of her marriage under section 2 of the Dissolution of Muslim Marriages Act 1939.

7. That in the alternative the plaintiff seeks dissolution of the marriage by khula. She has come to a settled dislike of living with the defendant, and believes that they can no longer live together within the limits prescribed by Almighty Allah.

8. That the plaintiff joins these claims to the suit, as section 7(2) of the Family Courts Act 1964 allows: {{ other_claims }}

9. That the cause of action arose at the place and on the dates stated above, and continues. The plaintiff ordinarily resides within the limits of this Court, which has jurisdiction.

## Prayer

It is respectfully prayed that a decree be passed for the dissolution of the marriage between the parties, on the grounds stated above or in the alternative by khula; that the other claims stated above be decreed; and that any other relief the Court finds just be granted, with costs.

---
PLAINTIFF: ______________________________
{{ plaintiff_name }}
Through: {{ advocate_name }}, Advocate

## Verification

Verified on oath at {{ court_city }} on {{ signing_date }} that the contents of this plaint are true and correct to the best of my knowledge and belief, and that nothing has been concealed.

---
PLAINTIFF: ______________________________

## Schedule of witnesses (section 7(2) of the Family Courts Act 1964)

{{ witness_list }}

## Documents attached

{{ document_list }}
""",
        "law": [
            (3100, "2", "shall be entitled to obtain a decree for the dissolution of her marriage on any one or more of the following grounds"),
            (4081, "7", "shall contain a Schedule giving the number of witnesses intended to be produced in support of the plaint"),
            (4081, "7", "a plaint for dissolution of marriage may contain all claims relating to dowry, maintenance, dower"),
            (4081, "10", "if reconciliation fails, the Family Court shall immediately pass a decree for dissolution of marriage"),
            (4081, "10", "may direct the wife to surrender up to fifty percent of her deferred dower or up to twenty-five percent of her admitted prompt dower"),
            (4727, "6", "the Court within the local limits of which the wife ordinarily resides shall also have jurisdiction"),
        ],
        "facts": {
            "advisory": fact(
                "In a khula the court may direct the wife to give up as much as half of her deferred dower, or a quarter of her admitted prompt "
                "dower. That rule is for khula; the grounds of section 2 of the 1939 Act, such as two years without maintenance or cruelty, are separate. "
                "Which ground fits is for an advocate to say.", by(4081, "section 10(5); Dissolution of Muslim Marriages Act 1939, section 2")),
            "office": fact("The Family Court. In a suit for dissolution of marriage, the court of the place where the wife ordinarily lives also has jurisdiction.",
                           by(4727, "rule 6, proviso")),
            "attachments": fact(["The documents you hold and rely on, such as the nikahnama",
                                 "A list of documents you rely on but do not hold, with why each matters",
                                 "The schedule of witnesses, with addresses and what each will say",
                                 "As many copies of the plaint as there are defendants"], by(4081, "section 7(2) to (4)")),
            "procedure": [
                step("The plaint gives all the material facts and a schedule of the witnesses. Claims for dower, dowry, maintenance and "
                     "custody can be joined to it.", by(4081, "section 7(2)")),
                step("It is filed in the Family Court where the wife lives, or where the cause of action arose, or where the couple last lived together.", by(4727, "rule 6")),
                step("The husband files a written statement; the court then tries to reconcile the parties at the pre-trial hearing.", by(4081, "sections 9 and 10(3)")),
                step("If reconciliation fails, the court passes the decree for dissolution at once.", by(4081, "section 10(5)")),
                step("After the decree, ask the court and the Union Council how it is entered and when it takes effect."),
            ],
            "procedure_note": "How a particular court's filing branch receives plaints was not found in an official source.",
        },
        "open": ["What court fee applies to the claims joined to the suit?", "How is the decree sent to the Union Council, and by whom?"],
    },
    {
        "id": "heirs-authorisation", "area": "punjab", "category": "family_and_inheritance", "kind": "affidavit",
        "title": "Heirs' Authorisation for a Succession Certificate",
        "purpose": "The Letter of Authorization of Schedule I of the Punjab succession rules: the heirs name one of them to apply at NADRA for a "
                   "succession certificate or letter of administration",
        "keywords": ["succession certificate", "letter of administration", "heirs", "legal heirs", "nadra succession", "inheritance", "wirasat",
                     "virasat", "authorisation", "deceased bank account", "father died property"],
        "attested": True, "thumb": True, "stamp_rule": "punjab-affidavit",
        "fields": [
            *person("applicant", "Your", AYESHA, address=False),
            ("paper_wanted", "What is being applied for", "text", "Succession Certificate",
             {"help": "Succession Certificate for movable property such as a bank account; Letter of Administration for land or a house"}),
            ("property_kind", "Movable or immovable property", "text", "movable", {"help": "movable, immovable, or both"}),
            ("deceased_name", "Name of the person who died", "text", "Tariq Mehmood"),
            ("deceased_parent", "Father's or husband's name of the person who died", "text", "Fazal Mehmood"),
            ("deceased_cnic", "CNIC number of the person who died", "cnic", "35202-9876543-5", {"required": False}),
            ("assets", "The property left: each item in full", "multiline",
             "1. Account No. 0123456789, Example Bank, Mall Road branch, Lahore, sole owner",
             {"help": "For land or a house its address and area; for a bank account its number; if co-owned, the share", "max": 3000}),
            ("heirs", "Every heir: name, CNIC number, relation to the one who died and to you, religion and sect, share, mobile number, address",
             "multiline",
             "1. Rubina Tariq, 35202-1111111-2, widow, mother of the applicant, Islam (Sunni), 1/8, 03005556667, House 12, Street 4, Samanabad, Lahore\n"
             "2. Ayesha Tariq, 35202-1234567-8, daughter, the applicant, Islam (Sunni), share of the remainder with the brother, 03001234567, same address\n"
             "3. Usman Tariq, 35202-2222222-3, son, brother of the applicant, Islam (Sunni), share of the remainder with the sister, 03007778889, same address",
             {"help": "All of them, one on each line", "max": 5000}),
            ("signing_date", "Date of signing", "date", "2027-01-06"),
            ("signing_place", "Place of signing", "text", "Lahore"),
        ],
        "body": """
# LETTER OF AUTHORIZATION FOR LETTER OF ADMINISTRATION / SUCCESSION CERTIFICATE

^ (Schedule I, rule 3, Punjab Letters of Administration and Succession Certificates Rules 2021)

1. I, {{ applicant_name }}, S/D/W of {{ applicant_parent }}, bearing CNIC/NICOP No. {{ applicant_cnic }}, do hereby state on oath that the legal heirs mentioned below have authorized the undersigned to act on their behalf for the purpose of filing the application for the grant of {{ paper_wanted }} in respect of {{ property_kind }} properties (mentioned below) of the deceased {{ deceased_name }}, S/D/W of {{ deceased_parent }}, bearing CNIC/NICOP No. {{ deceased_cnic }}.

2. The details of movable/immovable properties and the legal heirs are given below:

## (a) Details of movable/immovable properties

{{ assets }}

## (b) Legal heirs details (all legal heirs)

{{ heirs }}

Signatures of the legal heirs:

| Sr No. | Name | CNIC/NICOP No. | Signature |
| 1 |  |  |  |
| 2 |  |  |  |
| 3 |  |  |  |
| 4 |  |  |  |
| 5 |  |  |  |
| 6 |  |  |  |

3. I, {{ applicant_name }}, the above named applicant, do hereby state on oath and declare that the list of legal heirs and details of the assets provided by me are true and correct to the best of my knowledge and belief and nothing has been concealed.

Dated {{ signing_date }} at {{ signing_place }}.

---
Sign / Thumb impression of Applicant: ______________________________
{{ applicant_name }}

---
Attested by Oath Commissioner: ______________________________
""",
        "law": [
            (2042, "3", "an authorization in the form set out in Schedule I by the legal heirs in favour of the applicant"),
            (2042, "3", "documentary evidence of ownership of immovable and movable properties"),
            (2042, "5", "within fourteen days of the publication of notice"),
            (3305, "2", "where at least one of the legal heirs is a minor"),
            (3305, "5", "in case of any factual controversy amongst the legal heirs decline to assess the applications"),
        ],
        "facts": {
            "advisory": fact(
                "NADRA takes the application only where nothing is disputed. If an heir objects, or any heir is under age, the law counts it as a "
                "factual controversy and the application goes to the civil court under the Succession Act 1925 instead.",
                by(3305, "sections 2(b) and 5(b)")),
            "attestation": fact("The form is signed on oath by the applicant and attested by an Oath Commissioner.", by(2042, "Schedule I")),
            "thumb_impression": {**NOT_KNOWN, "note": "The form takes a signature or a thumb impression."},
            "office": fact("A Succession Facilitation Unit: an office that NADRA has notified for these applications.", by(3305, "sections 2(a) and 4")),
            "attachments": fact(["Death certificate of the person who died", "List of the legal heirs and copies of their CNICs or NICOPs",
                                 "This authorisation, signed by the heirs", "Papers that prove the ownership of each property or account"], by(2042, "rule 3")),
            "procedure": [
                step("Every heir signs the list, and the applicant signs on oath before an Oath Commissioner.", by(2042, "Schedule I")),
                step("Hand it in with the application at a notified NADRA office. The rules set the fee at Rs 20,000, or Rs 10,000 where the "
                     "property is worth less than Rs 100,000; ask the office whether it has changed.", by(2042, "rules 3 and 7 and Schedule IV")),
                step("If nothing is disputed, a notice is published on NADRA's site and in one English and one Urdu newspaper.", by(2042, "rule 5(1)")),
                step("If no one objects within fourteen days, the applicant and all the heirs go in person to a notified office for their "
                     "fingerprints, and the certificate is then issued.", by(2042, "rule 5(2) to (4)")),
                step("If the application is declined, Rs 5,000 is refunded.", by(2042, "Schedule IV, paragraph 3")),
            ],
            "procedure_note": "The shares are worked out under the personal law of the person who died. Check them with an advocate or scholar before signing.",
        },
        "open": ["Have the fees of Schedule IV been changed since 2021? News reports give other figures."],
    },
]
