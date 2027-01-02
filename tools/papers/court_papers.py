"""Acting for another: the document that appoints an advocate, and a special power of attorney (D-464)."""
from common import AYESHA, IMRAN, NOT_KNOWN, by, fact, no, person, step

PAPERS = [
    {
        "id": "vakalatnama", "category": "court_documents", "kind": "application_or_letter",
        "title": "Vakalatnama (Appointment of an Advocate)",
        "purpose": "The signed document that appoints an advocate to act and plead in a case, as Order III rule 4 of the Code of Civil Procedure requires",
        "keywords": ["vakalatnama", "wakalatnama", "appoint lawyer", "appoint advocate", "power to lawyer", "lawyer authority", "hire advocate", "pleader"],
        "profile": "civil-court", "signatures": 2,
        "fields": [
            ("court_name", "The court, as it is styled", "text", "THE CIVIL JUDGE, LAHORE"),
            ("case_title", "Names of the parties in the case", "text", "Ayesha Tariq versus Imran Saeed", {"max": 300}),
            ("case_number", "Case number, if it has one", "text", "Civil Suit No. 218 of 2027", {"required": False}),
            *person("client", "Your", AYESHA, phone=True),
            ("client_is", "Your place in the case", "text", "plaintiff", {"help": "Plaintiff, defendant, petitioner, respondent, accused"}),
            ("advocate_name", "Advocate's name", "text", "Rizwan Malik"),
            ("advocate_address", "Advocate's chamber address and licence number", "text", "Chamber 4, District Courts, Lahore; licence No. 00000", {"max": 300}),
            ("fee_agreed", "Fee agreed, and how it is paid", "text", "as stated in the separate fee agreement", {"required": False, "max": 300}),
            ("signing_date", "Date of signing", "date", "2027-01-06"),
        ],
        "body": """
# VAKALATNAMA

^ (Order III, rule 4, Code of Civil Procedure 1908)

^ IN THE COURT OF {{ court_name }}

^ {{ case_title }}

^ {{ case_number }}

I, {{ client_name }}, son/daughter/wife of {{ client_parent }}, CNIC No. {{ client_cnic }}, resident of {{ client_address }}, telephone {{ client_phone }}, the {{ client_is }} in this case, appoint

{{ advocate_name }}, Advocate, {{ advocate_address }},

as my advocate in this case, and authorise the advocate:

1. to appear, act and plead for me in this case in this Court, and in any Court to which it is transferred;

2. to sign, verify and file pleadings, applications and other papers in it, and to receive notices for me;

3. to produce and take back documents, and to apply for and receive copies;

4. to deposit and withdraw court money in the case, giving me an account of it.

The advocate shall not compromise, withdraw or refer this case to arbitration, or admit the other side's claim, without my written instructions given for that purpose.

Fee: {{ fee_agreed }}.

This appointment remains in force until it is ended with the leave of the Court by a writing signed by me or by the advocate, or until the proceedings in the case are ended.

---
CLIENT: ______________________________
{{ client_name }}
CNIC No. {{ client_cnic }}
Date: {{ signing_date }}

---
ACCEPTED: ______________________________
{{ advocate_name }}, Advocate
""",
        "law": [
            (4490, "4", "unless he has been appointed for the purpose by such person by a document in writing signed by such person"),
            (4490, "4", "determined with the leave of the Court by a writing signed by the client or the pleader"),
        ],
        "facts": {
            "advisory": fact("Read it before you sign. An advocate can act in a court only by a written appointment that you have signed, and it lasts until the "
                             "case ends, unless the court allows it to be ended sooner.", by(4490, "Order III, rule 4")),
            "office": fact("The court that hears the case: the advocate files it there.", by(4490, "Order III, rule 4(2)")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Fill in the names exactly as they are in the case, and sign. Do not sign a blank form."),
                step("The advocate accepts it by signing, puts the stamps it needs on it and files it in the court.", by(4490, "Order III, rule 4(2)")),
                step("Keep a copy, and a written record of the fee that was agreed and of each payment."),
            ],
            "procedure_note": "The bar association's own printed form is often used instead. Read its terms: many let the advocate compromise the case, which this one does not.",
        },
        "open": ["Which court fee and bar welfare stamps does a vakalatnama bear in each court of Punjab?"],
    },
    {
        "id": "special-power-of-attorney", "category": "civil_law", "kind": "declaration_undertaking",
        "title": "Special Power of Attorney (Not for Selling Land)",
        "purpose": "Authority to another person to do named things for you, such as attending an office, receiving papers, looking after a house or "
                   "following a case; not for selling or gifting land or a house",
        "keywords": ["power of attorney", "mukhtar nama", "mukhtarnama", "special power", "authorise someone", "overseas pakistani", "act on my behalf",
                     "attorney", "authority letter"],
        "stamp_rule": "punjab-power-of-attorney", "witnesses": 2, "signatures": 2, "attested": True,
        "fields": [
            *person("principal", "Your", AYESHA, phone=True),
            *person("attorney", "The attorney's", IMRAN, phone=True),
            ("relation", "The attorney's relation to you", "text", "brother-in-law"),
            ("reason", "Why you need someone to act", "text", "I am going abroad for work on 20 January 2027", {"max": 500}),
            ("powers", "What the attorney may do: each thing on its own line", "multiline",
             "(a) let my flat at 21-B Faisal Town, Lahore, for not more than eleven months at a time, and receive its rent\n"
             "(b) pay its electricity, gas and water bills and apply for their correction\n"
             "(c) appear for me before the Rent Registrar and the Rent Tribunal in matters about that flat",
             {"help": "Name the property, office or case. What is not written is not given", "max": 5000}),
            ("not_allowed", "What the attorney may not do", "text", "sell, gift, mortgage or exchange any property of mine, or borrow money in my name", {"max": 500}),
            ("start_date", "From", "date", "2027-01-15"),
            ("end_date", "Until", "date", "2028-01-14"),
            ("signing_date", "Date of signing", "date", "2027-01-12"),
            ("signing_place", "Place of signing", "text", "Lahore"),
            ("witness_1", "First witness: name and CNIC number", "text", "Kashif Nadeem, 35202-3456789-1", {"required": False}),
            ("witness_2", "Second witness: name and CNIC number", "text", "Sana Javed, 35201-4567891-6", {"required": False}),
        ],
        "body": """
# SPECIAL POWER OF ATTORNEY

I, {{ principal_name }}, son/daughter/wife of {{ principal_parent }}, CNIC No. {{ principal_cnic }}, resident of {{ principal_address }}, telephone {{ principal_phone }} (the principal), appoint

{{ attorney_name }}, son/daughter/wife of {{ attorney_parent }}, CNIC No. {{ attorney_cnic }}, resident of {{ attorney_address }}, telephone {{ attorney_phone }}, my {{ relation }} (the attorney),

to act for me in the matters stated below and in no other.

1. Reason: {{ reason }}.

2. The attorney may, in my name and on my behalf:

{{ powers }}

3. The attorney may not {{ not_allowed }}. Nothing in this document gives a power to sell, gift or otherwise transfer land or a building.

4. The attorney may not pass these powers on to another person.

5. The attorney keeps an account of all money received and spent for me, and gives it to me when I ask.

6. This power of attorney has effect from {{ start_date }} until {{ end_date }}. I may end it earlier by a written notice to the attorney.

7. What the attorney lawfully does under this document, while it has effect, binds me as if I had done it myself.

Signed at {{ signing_place }} on {{ signing_date }}.

---
PRINCIPAL: ______________________________
{{ principal_name }}

---
ATTORNEY (accepted): ______________________________
{{ attorney_name }}

---
WITNESS 1: ______________________________
{{ witness_1 }}

---
WITNESS 2: ______________________________
{{ witness_2 }}

---
Executed before me and authenticated:
Name, office and seal: ______________________________
""",
        "law": [
            (2863, "2", "by the authority of the donor of the power"),
            (4261, "17", "an instrument which grants power to an attorney"),
            (4261, "33", "a power-of-attorney executed before and authenticated by the Registrar or Sub-Registrar within whose district or sub-district the principal resides"),
            (4261, "33", "a power-of-attorney executed before and authenticated by a Notary Public, or any Court, Judge, Magistrate"),
            (4331, "48", "when executed for authorizing not more than ten persons"),
        ],
        "facts": {
            "advisory": fact(
                "Give only the powers that are needed. A power of attorney for selling or otherwise transferring immovable property is another "
                "document: it must be registered, and it carries a different duty.", by(4261, "section 17(1)(bb); Stamp Act 1899, Schedule I, Article 48")),
            "attestation": fact(
                "If the attorney will present documents for registration, it must be executed before and authenticated by the Registrar or "
                "Sub-Registrar of the place where you live. If you live outside Pakistan, a notary public, a court or the Pakistan consul does it. "
                "For other uses ask the office that will receive it whether a notary's attestation is enough.", by(4261, "section 33(1)")),
            "office": {**NOT_KNOWN, "note": "It is shown to each office where the attorney acts for you."},
            "applicability": {"filing": {"value": "depends", "reason": "The attorney shows it to each office where they act for you."}},
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Write each power in plain words, with the property, office or case it is about."),
                step("Print it on stamp paper of the right value and sign it before two witnesses, with the attorney."),
                step("Have it authenticated as the attestation step says. Abroad, the Pakistan consulate does this.", by(4261, "section 33(1)(c)")),
                step("Give the attorney the original, and keep a copy. To end it, write to the attorney and to every office where it was used."),
            ],
            "procedure_note": "A general power of attorney covers everything and is easily misused; this one names what it covers.",
        },
        "open": ["Which offices accept a notarised power of attorney, and which ask for the Sub-Registrar's?"],
    },
]
