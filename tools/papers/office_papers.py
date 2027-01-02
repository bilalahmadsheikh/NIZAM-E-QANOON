"""Wages and public offices: the wages claim in the Rules' own Form A, complaints to the two ombudsmen, and requests for information
under the federal and the Punjab Acts (D-464)."""
from common import AYESHA, IMRAN, NOT_KNOWN, by, fact, no, page, person, step

EVERYWHERE = ["punjab", "sindh", "kp", "balochistan"]
MOHTASIB = page("https://mohtasib.gov.pk/", note="Wafaqi Mohtasib's site, read through a search result: the site itself did not open on 2 January 2027.")
COMPLAINT_FIELDS = [
    ("complaint_date", "Date of the complaint", "date", "2027-01-05"),
    *person("complainant", "Your", AYESHA, phone=True),
]


def ombudsman(office: str, law: str, ground: str) -> str:
    return f"""
# COMPLAINT TO THE {office.upper()}

^ ({law})

To:
The {office},
{{{{ office_city }}}}

Date: {{{{ complaint_date }}}}

COMPLAINANT: {{{{ complainant_name }}}}, son/daughter/wife of {{{{ complainant_parent }}}}, CNIC No. {{{{ complainant_cnic }}}}, resident of {{{{ complainant_address }}}}, telephone {{{{ complainant_phone }}}}

AGENCY COMPLAINED OF: {{{{ agency }}}}

Reference, account or consumer number: {{{{ reference_number }}}}

1. What happened: {{{{ facts }}}}

2. I first had notice of this matter on {{{{ first_notice_date }}}}.

3. What I have already done about it with the agency, and its reply: {{{{ steps_taken }}}}

4. I believe that this is maladministration by the agency or its officers, {ground}.

5. What I ask for: {{{{ relief }}}}

6. This matter is not pending before any court, tribunal or board, and it is not about my own service in the agency.

7. Documents attached: {{{{ documents }}}}

## Solemn affirmation

I, {{{{ complainant_name }}}}, solemnly affirm that the contents of this complaint are true to the best of my knowledge and belief, and that nothing has been concealed.

---
Signature: ______________________________
{{{{ complainant_name }}}}
CNIC No. {{{{ complainant_cnic }}}}
"""


def ombudsman_fields(agency: str, number: str, facts: str, done: str, relief: str) -> list[tuple]:
    return [
        ("office_city", "City of the ombudsman's office it goes to", "text", "Lahore"),
        *COMPLAINT_FIELDS,
        ("agency", "The department or body you complain about, and its office", "text", agency, {"max": 300}),
        ("reference_number", "Your reference, account or consumer number with it", "text", number, {"required": False}),
        ("facts", "What happened", "multiline", facts, {"help": "In order, with dates and the names of officers if you know them", "max": 5000}),
        ("first_notice_date", "The day you first came to know of it", "date", "2026-11-20",
         {"help": "The complaint is to be made within three months of this day"}),
        ("steps_taken", "What you have already asked the agency to do, and its answer", "multiline", done, {"max": 2000}),
        ("relief", "What you want done", "text", relief, {"max": 500}),
        ("documents", "Documents you attach", "text", "CNIC copy, the bill, my application of 25 November 2026", {"max": 500}),
    ]


PAPERS = [
    {
        "id": "unpaid-wages-claim", "category": "work_and_wages", "kind": "form",
        "title": "Claim for Unpaid or Deducted Wages",
        "purpose": "Application of an employed person to the Authority under the Payment of Wages Act 1936 for delayed wages or an unlawful "
                   "deduction, following Form A of the Rules",
        "keywords": ["unpaid wages", "salary not paid", "tankhwah", "mazdoori", "deduction from salary", "employer", "labour", "worker",
                     "final settlement", "gratuity", "provident fund", "job dues"],
        "fields": [
            ("area", "Area or district of the Authority", "text", "Lahore"),
            *person("worker", "Your", ("Kashif Nadeem", "Nadeem Akhtar", "35202-3456789-1", "House 22, Kot Lakhpat, Lahore", "03009998887"), phone=True),
            ("workplace", "Factory, shop or establishment where you work or worked", "text", "Example Textile Mills, Kot Lakhpat, Lahore", {"max": 300}),
            ("job", "Your job there, and since when", "text", "machine operator since 1 June 2023", {"max": 300}),
            ("employer", "Who is responsible for paying you: name, post and address", "text", "Asim Raza, Manager, Example Textile Mills, Kot Lakhpat, Lahore", {"max": 400}),
            ("claim_facts", "The wage periods not paid, or the sum deducted, with dates", "multiline",
             "The applicant's wages for September, October and November 2026, at Rs 42,000 a month, have not been paid.", {"max": 3000}),
            ("explanation", "Anything more: dues of provident fund or gratuity, reasons for a delay in applying", "multiline",
             "The applicant asked the manager for these wages on 5 December 2026 and was told to wait.", {"required": False, "max": 2000}),
            ("amount_claimed", "Total of what you claim, in rupees", "number", 126000, {"min": 1}),
            ("compensation", "Compensation you ask for, in rupees", "number", 10000, {"required": False}),
            ("signing_date", "Date of signing", "date", "2027-01-05"),
        ],
        "thumb": True,
        "body": """
# APPLICATION FOR UNPAID OR DEDUCTED WAGES

^ (Form A, Payment of Wages (Procedure) Rules 1937; section 15(2) of the Payment of Wages Act 1936)

In the Court of the Authority appointed under the Payment of Wages Act (IV of 1936) for {{ area }} area.

^ Application No. ____________ of ________

Between

{{ worker_name }}, son/daughter/wife of {{ worker_parent }}, CNIC No. {{ worker_cnic }}, telephone {{ worker_phone }}, Applicant

and

{{ employer }}, Opposite party.

The applicant states as follows:

1. {{ worker_name }} is a person employed in or on {{ workplace }}, as {{ job }}, and resides at {{ worker_address }}. The address of the applicant for the service of all notices and processes is the same.

2. {{ employer }}, the opposite party, is the person responsible for the payment of the applicant's wages under section 3 of the Act, and that address is the address for the service of all notices and processes.

3. The claim: {{ claim_facts }}

4. Further claim or explanation: {{ explanation }}

5. The applicant estimates the value of the relief sought at the sum of Rs {{ amount_claimed }}.

6. The applicant prays that a direction may be issued under sub-section (3) of section 15 for:

(a) payment of the delayed wages as estimated, or such greater or lesser amount as the Authority may find to be due, or refund of the amount illegally deducted; and

(b) compensation amounting to Rs {{ compensation }}.

The applicant certifies that the statement of facts contained in this application is to the best of the applicant's knowledge and belief accurate.

Date: {{ signing_date }}

---
Signature or thumb impression of the employed person: ______________________________
{{ worker_name }}
""",
        "law": [
            (2265, "15", "every such application shall be presented within"),
            (2265, "15", "three years"),
            (2265, "5", "shall be paid before the expiry of the second working day from the day on which his employment is terminated"),
            (2265, "3", "shall be responsible for the payment to persons employed by him of all wages"),
            (2721, "3", "shall be made in duplicate in Form A, Form B or Form C"),
        ],
        "facts": {
            "advisory": fact(
                "The application is made within three years of the day the wages were due or the deduction was made; a later one is admitted "
                "only if the Authority accepts the reason. Wages fall due by the seventh day after the wage period, or the tenth where a "
                "thousand or more people work; on dismissal, by the second working day.",
                by(2265, "sections 5 and 15(2)")),
            "office": fact("The Authority appointed for your area under section 15 of the Payment of Wages Act.", by(2265, "section 15(1)")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Make two copies. One of them bears the court fee that is prescribed.", by(2721, "rule 3")),
                step("The worker may apply, or a legal practitioner, an official of a registered trade union authorised in writing, an "
                     "Inspector, or the heirs of a worker who has died.", by(2265, "section 15(2)")),
                step("If someone else acts for you, give them a certificate of authorisation in Form D of the Rules.", by(2721, "rule 4")),
                step("Present it to the Authority for your area. The district labour office can tell you who that is."),
                step("It helps to take your appointment letter or card, pay slips, bank statement, attendance record and any messages about the pay."),
            ],
            "procedure_note": "The name and address of the Authority in each district was not found on an official page.",
        },
        "open": ["Who is the Authority under section 15 in each district of Punjab today?", "What court fee does one copy bear?"],
    },
    {
        "id": "mohtasib-complaint", "category": "government_and_information", "kind": "complaint",
        "title": "Complaint to the Wafaqi Mohtasib (Federal Ombudsman)",
        "purpose": "Complaint against a federal department or body, such as an electricity or gas company, NADRA, the passport office or the post "
                   "office, for delay, neglect or unfair treatment",
        "keywords": ["mohtasib", "wafaqi mohtasib", "ombudsman", "electricity bill", "wrong bill", "gas bill", "nadra delay", "passport",
                     "government office", "maladministration", "federal department", "bijli ka bill"],
        "provinces": EVERYWHERE,
        "fields": ombudsman_fields(
            "Lahore Electric Supply Company, Samanabad sub-division", "Consumer No. 01234567890",
            "The bill for October 2026 charges 1,450 units. The meter shows 430 units for that month. The sub-division office has not corrected the bill and has warned of disconnection.",
            "I gave a written application at the sub-division office on 25 November 2026. I have had no answer.",
            "Correction of the October 2026 bill to the units the meter shows, and no disconnection meanwhile"),
        "body": ombudsman("Wafaqi Mohtasib", "Articles 9 and 10, Establishment of the Office of Wafaqi Mohtasib (Ombudsman) Order 1983",
                          "which the Order lets the Mohtasib investigate"),
        "law": [
            (3477, "10", "A complaint shall be made on solemn affirmation or oath and in writing addressed to the Mohtasib by the person aggrieved"),
            (3477, "10", "No anonymous or pseudonymous complaints shall be entertained"),
            (3477, "10", "not later than three months from the day on which the person aggrieved first had the notice of the matter"),
            (3477, "9", "sub judice before a Court of competent jurisdiction"),
            (3477, "9", "in respect of any personal grievance relating to his service"),
        ],
        "facts": {
            "advisory": fact(
                "A complaint is made within three months of the day you first came to know of the matter, though the Mohtasib can accept a later "
                "one for special circumstances. It cannot be anonymous, cannot be about a matter already before a court, and cannot be about "
                "your own service in that department.", by(3477, "Articles 9(1), 9(2) and 10(1) to (3)")),
            "office": fact("The Wafaqi Mohtasib's head office or a regional office. It can be lodged in person or sent by any other means of communication.",
                           by(3477, "Article 10(1)")),
            "portal": fact({"name": "Wafaqi Mohtasib", "url": "https://mohtasib.gov.pk/"}, MOHTASIB),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Ask the department in writing first, and keep a copy with the date."),
                step("Write the complaint, affirm it and sign it. The form does this at its end.", by(3477, "Article 10(1)")),
                step("Hand it in, post it or lodge it online. The helpline is 1055, and the office says there is no fee and no lawyer is needed.", MOHTASIB),
                step("The Mohtasib sends the head of the department a notice to answer. If there is no answer within thirty days, the "
                     "investigation can go on without it.", by(3477, "Article 10(4)")),
                step("You may appear in person or be represented.", by(3477, "Article 10(6)")),
            ],
            "procedure_note": "For a department of the Punjab Government, use the complaint to the Punjab Ombudsman instead.",
        },
        "open": ["Do the electricity companies still fall under the Mohtasib for billing disputes, or must NEPRA be asked first?"],
    },
    {
        "id": "punjab-ombudsman-complaint", "area": "punjab", "category": "government_and_information", "kind": "complaint",
        "title": "Complaint to the Punjab Ombudsman",
        "purpose": "Complaint against a department or body of the Punjab Government, such as a hospital, school office, land record centre, "
                   "development authority or local council, for delay, neglect or unfair treatment",
        "keywords": ["punjab ombudsman", "mohtasib punjab", "provincial department", "patwari", "land record", "pension delay", "hospital",
                     "school", "municipal", "maladministration", "government office punjab"],
        "fields": ombudsman_fields(
            "District Education Authority, Lahore", "Application No. 1187 of 15 September 2026",
            "My late husband taught at a government school. I applied for the family pension on 15 September 2026 with every paper asked for. On 20 November 2026 the office told me that the file cannot be found.",
            "I gave a second written application on 24 November 2026 and have its receipt. Nothing has been done.",
            "That the file be traced or rebuilt and the family pension be decided without more delay"),
        "body": ombudsman("Ombudsman Punjab", "Sections 9 and 10, Punjab Office of the Ombudsman Act 1997",
                          "which the Act lets the Ombudsman investigate"),
        "law": [
            (6330, "10", "A complaint shall be made on solemn affirmation or oath and in writing addressed to the Ombudsman by the person aggrieved"),
            (6330, "10", "not later than three months from the day on which the person aggrieved first had the notice of the matter"),
            (6330, "9", "sub judice before a Court of competent jurisdiction"),
        ],
        "facts": {
            "advisory": fact(
                "A complaint is made within three months of the day you first came to know of the matter, though the Ombudsman can accept a later "
                "one for special circumstances. It cannot be anonymous, cannot be about a matter already before a court, and cannot be about "
                "your own service in that department.", by(6330, "sections 9(1), 9(2) and 10(1) to (3)")),
            "office": fact("The office of the Ombudsman Punjab. It can be lodged in person or sent by any other means of communication.", by(6330, "section 10(1)")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Ask the department in writing first, and keep a copy with the date."),
                step("Write the complaint, affirm it and sign it. The form does this at its end.", by(6330, "section 10(1)")),
                step("Hand it in at the Ombudsman's office or send it."),
                step("The Ombudsman sends the head of the department a notice to answer. If there is no answer within thirty days, the "
                     "investigation can go on without it.", by(6330, "section 10(4)")),
            ],
            "procedure_note": "For a federal body such as NADRA or an electricity company, use the complaint to the Wafaqi Mohtasib instead.",
        },
        "open": ["Which regional offices does the Ombudsman Punjab have, and what is its online address for complaints?"],
    },
    {
        "id": "information-request-federal", "category": "government_and_information", "kind": "application_or_letter",
        "title": "Request for Information from a Federal Body",
        "purpose": "Request to a ministry, department or body of the Federal Government for information or records under the Right of Access to "
                   "Information Act 2017",
        "keywords": ["right to information", "rti", "information request", "records", "maloomat", "federal ministry", "access to information", "transparency"],
        "provinces": EVERYWHERE,
        "fields": [
            ("request_date", "Date of the request", "date", "2027-01-05"),
            ("public_body", "The ministry or body, and its address", "text", "Ministry of Education, Islamabad", {"max": 300}),
            *person("applicant", "Your", AYESHA, phone=True),
            ("applicant_email", "Your email address", "text", "ayesha@example.com", {"required": False}),
            ("information_wanted", "The information or record you want", "multiline",
             "The number of scholarships awarded to students from Lahore in the years 2024-25 and 2025-26, with the criteria used.",
             {"help": "Exact enough for the office to find it: what, which office, which years", "max": 4000}),
            ("form_wanted", "How you want to receive it", "text", "copies by email", {"help": "Copies, by email, or to inspect it"}),
        ],
        "body": """
# REQUEST FOR INFORMATION

^ (Section 11, Right of Access to Information Act 2017)

To:
The Designated Official,
{{ public_body }}

Date: {{ request_date }}

Subject: Request for information under the Right of Access to Information Act 2017

I, {{ applicant_name }}, son/daughter/wife of {{ applicant_parent }}, CNIC No. {{ applicant_cnic }}, a citizen of Pakistan, request the following information or record:

{{ information_wanted }}

I wish to receive it in this form: {{ form_wanted }}.

Under section 14 of the Act a request is answered as soon as possible and in any case within ten working days of its receipt. Section 11(5) provides that an applicant is not required to give reasons for the request.

If any part of the information is refused, please state the exact exception relied on and the right of appeal, as section 13 requires, and provide the rest. If a fee is payable, please tell me its amount and how to pay it.

Please send a written acknowledgement of this request.

My address and contact details for delivery:
{{ applicant_address }}
Telephone: {{ applicant_phone }}
Email: {{ applicant_email }}

---
Signature: ______________________________
{{ applicant_name }}
""",
        "law": [
            (2213, "11", "a citizen of the Islamic Republic of Pakistan may make a request to a public body through the designated official"),
            (2213, "11", "includes a complete address and contact details for delivery"),
            (2213, "11", "In no case shall an applicant be required to provide reasons for his request"),
            (2213, "13", "shall specify the exact exception relied upon"),
            (2213, "14", "within ten working days of receipt of the request"),
            (2213, "17", "within a period not exceeding thirty days"),
            (2213, "17", "An appeal under sub-section (1) shall be free of charge"),
        ],
        "facts": {
            "advisory": fact("This Act is for bodies of the Federal Government. For a department of the Punjab Government use the request under "
                             "the Punjab Act of 2013.", by(2213, "section 11(1)")),
            "office": fact("The designated official of the public body. The request can go in person, by post, by fax, online or by email.", by(2213, "section 11(1) and (2)")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Describe the record exactly enough to be found, and give a complete address and contact details.", by(2213, "section 11(3)")),
                step("Send it to the designated official and keep the written acknowledgement the Act entitles you to.", by(2213, "sections 11(2) and 13(1)")),
                step("The answer is due within ten working days. It can be extended by ten more, and is three working days where life or "
                     "liberty is at stake.", by(2213, "section 14")),
                step("If it is refused, or there is no answer, an appeal goes to the Information Commission within thirty days. It is free, "
                     "and the public body must show that it followed the Act.", by(2213, "section 17")),
            ],
            "procedure_note": "The Act sets these steps. The Commission decides an appeal within sixty days.",
        },
    },
    {
        "id": "information-request-punjab", "area": "punjab", "category": "government_and_information", "kind": "application_or_letter",
        "title": "Request for Information from a Punjab Government Body",
        "purpose": "Request to a department or body of the Punjab Government for information or records under the Punjab Transparency and Right to "
                   "Information Act 2013",
        "keywords": ["right to information", "rti punjab", "information request", "records", "maloomat", "punjab government", "provincial department", "transparency"],
        "fields": [
            ("request_date", "Date of the request", "date", "2027-01-05"),
            ("public_body", "The department or body, and its address", "text", "Lahore Development Authority, Johar Town, Lahore", {"max": 300}),
            *person("applicant", "Your", AYESHA, phone=True),
            ("applicant_email", "Your email address", "text", "ayesha@example.com", {"required": False}),
            ("information_wanted", "The information or record you want", "multiline",
             "Copies of the approved map and the completion certificate of the housing scheme named Example Gardens, Lahore.",
             {"help": "Exact enough for the office to find it: what, which office, which years", "max": 4000}),
            ("form_wanted", "How you want to receive it", "text", "paper copies", {"help": "Paper copies, by email, or to inspect it"}),
        ],
        "body": """
# REQUEST FOR INFORMATION

^ (Section 10, Punjab Transparency and Right to Information Act 2013)

To:
The Public Information Officer,
{{ public_body }}

Date: {{ request_date }}

Subject: Request for information under the Punjab Transparency and Right to Information Act 2013

I, {{ applicant_name }}, son/daughter/wife of {{ applicant_parent }}, CNIC No. {{ applicant_cnic }}, request the following information or record:

{{ information_wanted }}

I wish to receive it in this form: {{ form_wanted }}.

Under section 10 of the Act an application may be made on plain paper, no reasons need be given for it, and it is answered as soon as possible and in any case within fourteen working days. No fee is charged for the request itself, only the cost of copying or sending the information.

If any part of the information is refused, please give the reasons and provide the rest. If copying has a cost, please tell me its amount and how to pay it.

Please acknowledge receipt of this application.

My address and contact details:
{{ applicant_address }}
Telephone: {{ applicant_phone }}
Email: {{ applicant_email }}

---
Signature: ______________________________
{{ applicant_name }}
""",
        "law": [
            (6185, "10", "on an information request form or on plain paper"),
            (6185, "10", "shall not be required to provide reasons for request for information"),
            (6185, "10", "shall not charge any fee for making a request other than cost of reproducing or sending the information"),
            (6185, "10", "in any case within fourteen working days"),
            (6185, "12", "within sixty days from the date of communication of the decision"),
        ],
        "facts": {
            "advisory": fact("This Act is for bodies of the Punjab Government. For a federal ministry or body use the request under the federal "
                             "Act of 2017.", by(6185, "section 10")),
            "office": fact("The public information officer of the department or body that holds the record.", by(6185, "section 10(1)")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Describe the information well enough to be found. If that is hard, the public information officer must help you.", by(6185, "section 10(3) and (4)")),
                step("Hand it in or send it, and keep the acknowledgement.", by(6185, "section 10(1)")),
                step("The answer is due within fourteen working days, and can be extended by fourteen more.", by(6185, "section 10(7)")),
                step("If it is refused or not answered, you may ask the head of the body for an internal review within sixty days, which is "
                     "decided in fourteen days, or complain to the Punjab Information Commission.", by(6185, "sections 6 and 12")),
            ],
            "procedure_note": "The Act sets these steps.",
        },
    },
]
