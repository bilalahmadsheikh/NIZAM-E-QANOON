"""Offences: a cybercrime complaint, the notice of a dishonoured cheque, the information to a police station, the application to the
Justice of the Peace when it is refused, and the two bail applications (D-464)."""
from common import AYESHA, IMRAN, NOT_KNOWN, by, fact, no, page, person, step

EVERYWHERE = ["punjab", "sindh", "kp", "balochistan"]
NCCIA = page("https://pid.gov.pk/site/press_detail/29307", note="Press Information Department, 3 June 2025: the 1799 helpline.")
NCCIA_PORTAL = page("https://thepakistanconnect.com/nccia-womens-online-safety/", "news",
                    "News report naming the complaint site; the site itself refused automated access on 2 January 2027.")
POLICE = page("https://punjabpolice.gov.pk/cms", note="Punjab Police Complaint Management System.")
LHC_PAPER = {"source_url": "https://lhc.gov.pk/system/files/volume4_0.pdf", "source_type": "court", "last_verified": "2026-12-08",
             "note": "Lahore High Court Rules and Orders, Vol. IV, Chapter 16-A, rules 1 and 2."}
PETITION_PAPER = step("It is written or printed on water-marked plain (petition) paper, foolscap size, sold at the treasury.", LHC_PAPER)
COURT_LAWYER = "It is filed in court, and the facts of the FIR decide which grounds can be taken."
CASE = [
    ("fir_number", "FIR number and year", "text", "412/2026"),
    ("fir_date", "Date of the FIR", "date", "2026-12-20"),
    ("police_station", "Police station and district", "text", "Samanabad, Lahore"),
    ("offences", "Offences in the FIR, as it states them", "text", "sections 406 and 420 of the Pakistan Penal Code", {"max": 300}),
]


def bail(heading: str, law: str, body: str, prayer: str) -> str:
    return f"""
# IN THE COURT OF {{{{ court_name }}}}

^ Criminal Miscellaneous No. ____________ of ________

{{{{ petitioner_name }}}}, son/daughter/wife of {{{{ petitioner_parent }}}}, CNIC No. {{{{ petitioner_cnic }}}}, resident of {{{{ petitioner_address }}}}

^ PETITIONER

^ versus

1. The State
2. {{{{ complainant_name }}}} (complainant)

^ RESPONDENTS

FIR No. {{{{ fir_number }}}} dated {{{{ fir_date }}}}, Police Station {{{{ police_station }}}}, {{{{ offences }}}}

# {heading}

^ ({law})

Respectfully submitted:

{body}

## Prayer

{prayer}

---
PETITIONER: ______________________________
Through: {{{{ advocate_name }}}}, Advocate
Date: {{{{ signing_date }}}}

## Certificate

Earlier bail applications in this case: {{{{ earlier_applications }}}}
"""


def bail_fields(court: str, grounds: str) -> list[tuple]:
    return [
        ("court_name", "The court, as it is styled", "text", court, {"help": "For example THE SESSIONS JUDGE, LAHORE"}),
        *person("petitioner", "The accused person's", IMRAN),
        ("complainant_name", "Name of the complainant in the FIR", "text", "Kashif Nadeem"),
        *CASE,
        ("story", "What the FIR says, in short", "multiline",
         "The complainant says that he gave the petitioner Rs 600,000 on 2 August 2026 to import goods, and that neither the goods nor the money were given.", {"max": 3000}),
        ("grounds", "Why bail is asked for: each ground on its own line", "multiline", grounds, {"max": 5000}),
    ]


BAIL_TAIL = [
    ("advocate_name", "Advocate's name", "text", "Rizwan Malik", {"required": False}),
    ("signing_date", "Date of signing", "date", "2027-01-06"),
    ("earlier_applications", "Earlier bail applications in this case, and what was decided", "text", "None",
     {"help": "Write None if there were none. A court must be told of each one", "max": 500}),
]

PAPERS = [
    {
        "id": "cybercrime-complaint", "category": "criminal_law", "kind": "complaint",
        "title": "Cybercrime Complaint to the NCCIA",
        "purpose": "Complaint to the National Cyber Crime Investigation Agency about blackmail, harassment, a fake account, leaked pictures, a "
                   "hacked account or online fraud",
        "keywords": ["cybercrime", "online harassment", "blackmail", "fake account", "fake id", "leaked pictures", "hacked account", "online fraud",
                     "fia cyber crime", "nccia", "whatsapp", "facebook", "photos", "threat online"],
        "provinces": EVERYWHERE,
        "fields": [
            ("nccia_office", "City of the NCCIA office", "text", "Lahore"),
            ("complaint_date", "Date of the complaint", "date", "2027-01-05"),
            *person("complainant", "Your", AYESHA, phone=True),
            ("complainant_email", "Your email address", "text", "ayesha@example.com", {"required": False}),
            ("matter", "What the complaint is about, in a few words", "text", "a fake account using my name and pictures, and threats to send them to my family"),
            ("platform", "Where it happened: app or site, links, account names, phone numbers", "multiline",
             "Instagram account example_account_01; WhatsApp messages from 0300-0000000", {"help": "Copy each link and account name exactly", "max": 2000}),
            ("incident_dates", "When it happened", "text", "from 28 December 2026 until today"),
            ("facts", "What happened, in order", "multiline",
             "On 28 December 2026 I found an account with my name and pictures. On 30 December its user wrote to me on WhatsApp, asked for Rs 50,000 and said that the pictures would otherwise be sent to my family.",
             {"max": 5000}),
            ("suspect", "Who you think did it, and why, if you know", "text", "Not known", {"required": False, "max": 500}),
            ("money_lost", "Money lost and how it was paid, if any", "text", "None", {"required": False, "max": 300}),
            ("evidence", "Evidence you have kept", "multiline", "Screenshots with date and time, the links, the WhatsApp chat on my phone, which I have not deleted", {"max": 2000}),
            ("relief", "What you ask for", "text", "investigation, and removal of the account and the pictures", {"max": 500}),
        ],
        "body": """
# COMPLAINT OF AN ELECTRONIC CRIME

To:
The Officer In-charge,
National Cyber Crime Investigation Agency (NCCIA),
{{ nccia_office }}

Date: {{ complaint_date }}

Subject: Complaint about {{ matter }}

I, {{ complainant_name }}, son/daughter/wife of {{ complainant_parent }}, CNIC No. {{ complainant_cnic }}, resident of {{ complainant_address }}, telephone {{ complainant_phone }}, email {{ complainant_email }}, state:

1. When it happened: {{ incident_dates }}.

2. Where it happened (app or site, links, accounts, numbers): {{ platform }}

3. What happened: {{ facts }}

4. Who I believe did it: {{ suspect }}.

5. Money lost: {{ money_lost }}.

6. The evidence I have kept: {{ evidence }}

7. What I ask for: {{ relief }}.

I request that this complaint be inquired into and investigated under the Prevention of Electronic Crimes Act 2016. I also ask that my name and the pictures or messages in this complaint be kept confidential.

The contents of this complaint are true to the best of my knowledge and belief.

---
Signature: ______________________________
{{ complainant_name }}
CNIC No. {{ complainant_cnic }}
""",
        "law": [
            (3592, "29", "National Cyber Crime Investigation Agency (NCCIA) for inquiry into, investigation and prosecution of the offences"),
            (3592, "30", "Only an authorized officer of the investigation agency shall have the powers to investigate an offence under this Act"),
            (3592, "20", "may apply to the Authority for removal, destruction of or blocking access to such information"),
            (3592, "21", "superimposes a photograph of the face of a natural person over any sexually explicit image or video"),
            (3592, "24", "coerce or intimidate or harass any person"),
            (3592, "16", "may apply to the Authority for securing, destroying, blocking access or preventing transmission of identity information"),
        ],
        "facts": {
            "advisory": fact(
                "Offences under this Act are investigated only by the NCCIA's officers, so this complaint goes to them and not to a police "
                "station. Keep the evidence on your phone: do not delete the chat, the account or the pictures.", by(3592, "sections 29 and 30")),
            "office": fact("The NCCIA's cyber crime reporting centre nearest to you, or its helpline 1799.", NCCIA),
            "portal": fact({"name": "NCCIA online complaint registration", "url": "https://complaint.nccia.gov.pk"}, NCCIA_PORTAL),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Take screenshots that show the account name, the link, the date and the time, and copy each link exactly."),
                step("Call the helpline 1799, or lodge the complaint at a reporting centre or on the complaint site.", NCCIA),
                step("For a picture, a false statement or identity details that are still online, you, or your guardian if you are under age, may also apply to "
                     "the Pakistan Telecommunication Authority to remove or block it.", by(3592, "sections 16(2), 20(2), 21(3) and 24(3)")),
                step("If money was taken, tell your bank or wallet at once and ask for a written complaint number."),
                step("Keep the complaint number you are given, and do not send money to the person who threatens you."),
            ],
            "procedure_note": "Which papers each centre asks for was not found on an official page; the CNIC and the evidence are the usual ones.",
        },
        "open": ["Which documents does an NCCIA centre require with a complaint?"],
    },
    {
        "id": "dishonoured-cheque-notice", "category": "criminal_law", "kind": "legal_notice",
        "title": "Notice of a Dishonoured Cheque",
        "purpose": "Notice to the person who gave a cheque that the bank has returned unpaid, holding them liable and asking for the money",
        "keywords": ["cheque bounce", "bounced cheque", "dishonoured cheque", "489-f", "cheque returned", "recover money", "unpaid cheque", "check bounce"],
        "fields": [
            ("notice_date", "Date of the notice", "date", "2027-01-05"),
            *person("drawer", "The cheque giver's", IMRAN, cnic_required=False),
            *person("holder", "Your", AYESHA, phone=True),
            ("cheque_number", "Cheque number", "text", "00451237"),
            ("cheque_date", "Date on the cheque", "date", "2026-12-28"),
            ("cheque_amount", "Amount of the cheque, in rupees", "number", 350000, {"min": 1}),
            ("cheque_bank", "Bank and branch of the cheque", "text", "Example Bank, Johar Town branch, Lahore"),
            ("given_for", "What the cheque was given for", "text", "repayment of the loan of Rs 350,000 that I gave you on 1 July 2026", {"max": 500}),
            ("return_date", "Date the bank returned it", "date", "2027-01-04"),
            ("return_reason", "Reason on the bank's return memo", "text", "insufficient funds"),
            ("pay_within_days", "Days you give to pay", "number", 7, {"min": 1, "max_value": 180}),
            ("pay_how", "How the money is to be paid", "text", "by bank transfer to my account 0123456789, Example Bank, Mall Road branch", {"max": 300}),
        ],
        "body": """
# NOTICE OF DISHONOUR OF CHEQUE

Date: {{ notice_date }}

To:
{{ drawer_name }}, son/daughter/wife of {{ drawer_parent }}, CNIC No. {{ drawer_cnic }}
{{ drawer_address }}

From:
{{ holder_name }}, son/daughter/wife of {{ holder_parent }}, CNIC No. {{ holder_cnic }}
{{ holder_address }}
Telephone: {{ holder_phone }}

Subject: Cheque No. {{ cheque_number }} for Rs {{ cheque_amount }}, returned unpaid

1. You gave me Cheque No. {{ cheque_number }} dated {{ cheque_date }} for Rs {{ cheque_amount }}, drawn on {{ cheque_bank }}. You gave it for {{ given_for }}.

2. I presented the cheque to the bank for payment. The bank returned it unpaid on {{ return_date }}, with this reason: {{ return_reason }}.

3. This letter is notice to you, under sections 93 and 94 of the Negotiable Instruments Act 1881, that the cheque has been dishonoured by non-payment and that I hold you liable on it. Section 30 of that Act makes the drawer of a dishonoured cheque liable to compensate its holder.

4. I ask you to pay me Rs {{ cheque_amount }} within {{ pay_within_days }} days of receiving this notice, {{ pay_how }}. On payment I will return the cheque to you.

5. Section 489-F of the Pakistan Penal Code makes it an offence to issue a cheque dishonestly, towards repayment of a loan or fulfilment of an obligation, which is dishonoured on presentation. I reserve every right the civil and the criminal law give me if the amount is not paid.

---
Signature: ______________________________
{{ holder_name }}

Attached: copy of the cheque and of the bank's return memo.
""",
        "law": [
            (4192, "30", "in the case of dishonour by the drawee he will compensate the holder"),
            (4192, "93", "must give notice that the instrument has been so dishonoured"),
            (4192, "94", "it must be given within a reasonable time after dishonour"),
            (4192, "106", "on the day next after the day of dishonour"),
            (4441, "489F", "Whoever dishonestly issues a cheque towards re-payment of a loan or fulfillment of an obligation which is dishonoured on presentation"),
        ],
        "facts": {
            "advisory": fact(
                "Send it at once. The Act asks for notice within a reasonable time after the cheque is returned: where the two of you live in "
                "different places, by the next post or the day after; where you live in the same place, in time to arrive the day after.",
                by(4192, "sections 94 and 106")),
            "applicability": {"filing": no("It is sent to the person who gave the cheque; nothing is filed.")},
            "office": {**NOT_KNOWN, "note": "It is sent to the person who gave the cheque, not filed."},
            "procedure": [
                step("Get the bank's written return memo with its reason and date."),
                step("Send the notice to the person's place of business, or to the home if there is none. It may go by post; if it is properly "
                     "addressed and then lost in the post, it is still good notice.", by(4192, "section 94")),
                step("Keep the original cheque, the memo, a copy of the notice and the postal receipt."),
                step("If it is not paid, the law gives two roads: a civil suit on the cheque, and information to the police under section 489-F "
                     "of the Pakistan Penal Code, where the cheque was given dishonestly for a loan or an obligation. The punishment is up to "
                     "three years, a fine, or both.", by(4441, "section 489-F")),
            ],
            "procedure_note": "Section 489-F does not ask for this notice first. The civil claim on the cheque rests on due notice of dishonour.",
        },
        "open": ["Which summary procedure and limitation period apply to a suit on a cheque in the plaintiff's district?"],
    },
    {
        "id": "fir-application", "category": "criminal_law", "kind": "application_or_letter",
        "title": "Application to Register an FIR",
        "purpose": "Written information to the officer in charge of a police station about a cognizable offence, such as theft, robbery, assault "
                   "or fraud, for registration of a First Information Report",
        "keywords": ["fir", "register fir", "police report", "theft", "chori", "robbery", "dakaiti", "snatching", "assault", "stolen motorcycle",
                     "stolen phone", "police station application", "parcha"],
        "fields": [
            ("police_station", "Police station", "text", "Samanabad"),
            ("district", "District", "text", "Lahore"),
            ("application_date", "Date of the application", "date", "2027-01-05"),
            *person("informant", "Your", AYESHA, phone=True),
            ("offence_short", "What happened, in a few words", "text", "theft of my motorcycle"),
            ("incident_date", "Date it happened", "date", "2027-01-04"),
            ("incident_time", "Time it happened", "text", "between 7:00 and 7:30 in the evening"),
            ("incident_place", "Where it happened", "text", "outside Example Plaza, Main Boulevard, Samanabad, Lahore", {"max": 300}),
            ("facts", "What happened, in order", "multiline",
             "I parked my motorcycle, LEK-1234, Honda CD-70, model 2022, black, outside the plaza at 7:00 pm and locked it. When I came back at 7:30 pm it was gone.",
             {"max": 5000}),
            ("accused", "Who did it: names, or a description if not known", "multiline", "Not known. The plaza's camera faces the parking place.", {"max": 2000}),
            ("witnesses", "Witnesses: names and phone numbers", "multiline", "Sajid Ali, guard of the plaza, 0300-1112223", {"required": False, "max": 2000}),
            ("loss", "What was taken or damaged, and its value", "text", "Motorcycle LEK-1234, about Rs 110,000", {"required": False, "max": 500}),
            ("evidence", "Evidence you have", "text", "Registration book; the camera recording is with the plaza's office", {"required": False, "max": 500}),
        ],
        "body": """
# APPLICATION FOR REGISTRATION OF AN FIR

^ (Section 154, Code of Criminal Procedure 1898)

To:
The Officer In-charge (SHO),
Police Station {{ police_station }},
{{ district }}

Date: {{ application_date }}

Subject: Information of a cognizable offence: {{ offence_short }}

Sir/Madam,

I, {{ informant_name }}, son/daughter/wife of {{ informant_parent }}, CNIC No. {{ informant_cnic }}, resident of {{ informant_address }}, telephone {{ informant_phone }}, give this information:

1. Date and time: {{ incident_date }}, {{ incident_time }}.

2. Place: {{ incident_place }}.

3. What happened: {{ facts }}

4. Who did it: {{ accused }}

5. Witnesses: {{ witnesses }}

6. What was taken or damaged: {{ loss }}

7. Evidence: {{ evidence }}

I request that this information be recorded under section 154 of the Code of Criminal Procedure 1898, that the case be registered and investigated, and that a copy of the record be given to me.

---
Signature or thumb impression: ______________________________
{{ informant_name }}
CNIC No. {{ informant_cnic }}
""",
        "law": [
            (4501, "154", "Every information relating to the commission of a cognizable offence if given orally to an officer in charge of a police-station, shall be reduced to writing"),
            (4501, "154", "shall be signed by the person giving it"),
            (4501, "154", "shall be recorded by an investigating officer in presence of a female police officer or a female family member"),
            (4501, "22A", "registration of a criminal case"),
        ],
        "facts": {
            "advisory": fact(
                "Information about a cognizable offence can also be given by word of mouth: the officer writes it down, reads it back, and the "
                "informant signs it. A woman reporting an assault of the kinds section 154 lists is heard in the presence of a female officer, "
                "a female relative or another person she agrees to.", by(4501, "section 154")),
            "office": fact("The officer in charge of the police station where it happened, at its front desk.", POLICE),
            "portal": fact({"name": "Punjab Police public complaint form", "url": "https://cms.punjabpolice.gov.pk/PublicComplaint/Register"}, POLICE),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Take two copies to the police station's front desk. The staff give an E-Tag to track it.", POLICE),
                step("The substance of the information is entered in the book the station keeps, and you sign it. Ask for the FIR number and a copy.", by(4501, "section 154")),
                step("If the station does not act, the Punjab Police complaint centre is 1787.", POLICE),
                step("If a case is still not registered, a complaint can be made to the Sessions Judge as ex-officio Justice of the Peace, who may "
                     "issue directions to the police. There is a separate paper for that.", by(4501, "sections 22-A(6) and 25")),
            ],
            "procedure_note": "Say only what you saw or know, and say when you are not sure: the first report is compared with everything said later.",
        },
    },
    {
        "id": "justice-of-peace-application", "category": "criminal_law", "kind": "petition_or_pleading",
        "title": "Application to the Justice of the Peace (FIR Refused)",
        "purpose": "Application to the Sessions Judge as ex-officio Justice of the Peace under section 22-A(6) of the Code of Criminal Procedure when "
                   "the police do not register an FIR, or neglect or exceed their duty",
        "keywords": ["22-a", "22a 22b", "fir refused", "police not registering fir", "police refuse", "justice of peace", "sessions judge",
                     "police neglect", "transfer of investigation", "parcha nahi kat raha", "thana fir nahi"],
        "lawyer": "It is filed before the Sessions Judge, who hears the police before giving a direction.",
        "profile": "civil-court",
        "fields": [
            ("district", "District", "text", "Lahore"),
            *person("petitioner", "Your", AYESHA, phone=True),
            ("police_station", "Police station that has not acted", "text", "Samanabad"),
            ("application_to_police_date", "Date you applied to the police station", "date", "2027-01-05"),
            ("offence_short", "The offence, in a few words", "text", "theft of the petitioner's motorcycle on 4 January 2027"),
            ("facts", "What happened", "multiline",
             "On 4 January 2027 between 7:00 and 7:30 pm the petitioner's motorcycle LEK-1234 was stolen from outside Example Plaza, Samanabad. The plaza's camera recorded two men taking it.",
             {"max": 5000}),
            ("police_response", "What the police did or said", "multiline",
             "The petitioner gave a written application on 5 January 2027 and again on 9 January. The station took the copies, gave no FIR number and told the petitioner to come back later.",
             {"max": 3000}),
            ("higher_officers", "Higher officers you wrote to, with dates, if any", "text", "Complaint to 1787 on 10 January 2027", {"required": False, "max": 500}),
            ("direction_wanted", "The direction you ask for", "text", "that the petitioner's statement be recorded and a case be registered according to law", {"max": 500}),
            ("advocate_name", "Advocate's name", "text", "Rizwan Malik", {"required": False}),
            ("signing_date", "Date of signing", "date", "2027-01-14"),
        ],
        "body": """
# BEFORE THE EX-OFFICIO JUSTICE OF THE PEACE / SESSIONS JUDGE, {{ district }}

^ Petition No. ____________ of ________

{{ petitioner_name }}, son/daughter/wife of {{ petitioner_parent }}, CNIC No. {{ petitioner_cnic }}, resident of {{ petitioner_address }}, telephone {{ petitioner_phone }}

^ PETITIONER

^ versus

The Station House Officer, Police Station {{ police_station }}, {{ district }}

^ RESPONDENT

# PETITION UNDER SECTION 22-A(6) OF THE CODE OF CRIMINAL PROCEDURE 1898

Respectfully submitted:

1. That this petition concerns {{ offence_short }}.

2. That the facts are these: {{ facts }}

3. That the petitioner gave this information to Police Station {{ police_station }} in writing on {{ application_to_police_date }}. A copy is attached.

4. That the police have not done what the law requires of them: {{ police_response }}

5. That the petitioner also approached: {{ higher_officers }}.

6. That information relating to a cognizable offence is to be recorded under section 154 of the Code of Criminal Procedure 1898, and that under section 22-A(6) an ex-officio Justice of the Peace may issue appropriate directions to the police authorities on a complaint of non-registration of a criminal case, or of neglect, failure or excess by a police authority in its functions and duties.

## Prayer

It is respectfully prayed that the respondent be directed {{ direction_wanted }}, and that any other order that is just be made.

---
PETITIONER: ______________________________
{{ petitioner_name }}
Through: {{ advocate_name }}, Advocate
Date: {{ signing_date }}

Attached: copies of the application to the police, of its receipt, and of the petitioner's CNIC.
""",
        "law": [
            (4501, "22A", "An ex-officio Justice of the Peace may issue appropriate directions to the police authorities concerned on a complaint regarding"),
            (4501, "22A", "neglect, failure or excess committed by a police authority in relation to its functions and duties"),
            (4501, "154", "Every information relating to the commission of a cognizable offence"),
            (4501, "25", "the Sessions Judges and on nomination by them, the Additional Sessions Judges, are Justices of the Peace"),
            (4501, "200", "shall at once examine the complainant upon oath"),
        ],
        "facts": {
            "advisory": fact("The Justice of the Peace can act on three complaints against the police: that a case is not registered, that an investigation should "
                             "go to another officer, and that the police neglected, failed in or exceeded their duty.", by(4501, "section 22-A(6)")),
            "office": fact("The Sessions Judge of the district, or an Additional Sessions Judge nominated for this work.", by(4501, "section 25")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("First give the police station a written application, and keep a copy with its receipt or E-Tag.", by(4501, "section 154")),
                PETITION_PAPER,
                step("File it in the office of the Sessions Judge. The police are usually asked for a report before an order is made."),
                step("The law keeps another way open: a complaint made directly to a Magistrate, who examines the complainant on oath.", by(4501, "section 200")),
            ],
            "procedure_note": "What the filing branch of each Sessions Court asks for was not found in an official source.",
        },
        "open": ["Is an affidavit required with a petition under section 22-A(6) in the Sessions Courts of Punjab?"],
    },
    {
        "id": "bail-after-arrest", "category": "criminal_law", "kind": "petition_or_pleading",
        "title": "Bail Application after Arrest",
        "purpose": "Application for the release on bail of a person arrested in a criminal case, under section 497 of the Code of Criminal Procedure",
        "keywords": ["bail", "zamanat", "post arrest bail", "bail after arrest", "in jail", "arrested", "497", "release on bail", "giraftar"],
        "lawyer": COURT_LAWYER, "profile": "civil-court",
        "fields": [
            *bail_fields("THE MAGISTRATE SECTION 30, LAHORE",
                         "The offences alleged do not carry death, imprisonment for life or imprisonment for ten years.\nThe dispute is about money between two traders and is of a civil nature.\nThe investigation is complete and the petitioner is not needed for it.\nThe petitioner has no earlier conviction and will attend every hearing."),
            ("arrest_date", "Date of arrest", "date", "2026-12-28"),
            ("held_at", "Where the accused is held", "text", "District Jail, Lahore"),
            ("special_position", "Age, sex or illness that matters for bail, if any", "text", "None", {"required": False,
             "help": "The law treats a woman, a person under sixteen and a sick or infirm person separately", "max": 500}),
            *BAIL_TAIL,
        ],
        "body": bail("APPLICATION FOR BAIL AFTER ARREST", "Section 497, Code of Criminal Procedure 1898", """
1. That the FIR stated above has been registered against the petitioner. In short it says: {{ story }}

2. That the petitioner was arrested on {{ arrest_date }} and is held at {{ held_at }}.

3. That the petitioner is innocent and has been falsely involved in this case.

4. That bail is sought on these grounds: {{ grounds }}

5. That the petitioner's age, sex or health, where it matters for bail: {{ special_position }}.

6. That there are no reasonable grounds for believing that the petitioner has committed the offence alleged, and in any case there are sufficient grounds for further inquiry into the petitioner's guilt.

7. That the petitioner is ready to furnish a bond with sureties to the satisfaction of this Court, and undertakes to attend it on every date.""".strip(),
                     "It is respectfully prayed that the petitioner be released on bail in this case till its final decision, on such bond as the Court thinks fit."),
        "law": [
            (4501, "497", "he shall not be so released if there appear reasonable grounds for believing that he has been guilty of"),
            (4501, "497", "any person under the age of sixteen years"),
            (4501, "497", "there are sufficient grounds for further inquiry into his guilt"),
            (4501, "497", "has been detained for such offence for a continuous period exceeding one year or in case of a woman exceeding six months"),
            (4501, "496", "is prepared at any time while in the custody of such officer or at any stage of the proceedings before such Court to give bail"),
            (4501, "499", "by one or more sufficient sureties"),
        ],
        "facts": {
            "advisory": fact(
                "In a bailable offence bail is a right: the person is released on giving bail, and this application is not needed. In a "
                "non-bailable offence the court decides. Delay counts too: for an offence not punishable with death, more than one year in "
                "custody with the trial not finished (six months for a woman), unless the accused caused the delay or the law's exceptions apply.",
                by(4501, "sections 496 and 497(1)")),
            "office": fact("The Court before which the accused is brought or that has the case. A refusal can be taken to the Court of Session and then the High Court.",
                           by(4501, "sections 497 and 498")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Get a copy of the FIR, and of the earlier bail orders if there are any."),
                PETITION_PAPER,
                step("The advocate files it with a vakalatnama signed by the accused; the jail attests the signature of a person held there."),
                step("If bail is granted, the accused and the sureties sign a bond for the amount the Court fixes, and the release order goes to the jail.", by(4501, "section 499")),
            ],
            "procedure_note": "Time matters here. A person who cannot afford an advocate can ask the court or the district legal aid office for one.",
        },
        "open": ["Which attachments does each court's filing branch ask for with a bail application?"],
    },
    {
        "id": "bail-before-arrest", "category": "criminal_law", "kind": "petition_or_pleading",
        "title": "Bail Application before Arrest",
        "purpose": "Application to the Court of Session or High Court for protection from arrest in a registered case, under section 498 of the Code of "
                   "Criminal Procedure",
        "keywords": ["pre arrest bail", "bail before arrest", "anticipatory bail", "zamanat qabl az giraftari", "interim bail", "498", "fear of arrest", "false fir"],
        "lawyer": COURT_LAWYER, "profile": "civil-court",
        "fields": [
            *bail_fields("THE SESSIONS JUDGE, LAHORE",
                         "The case was registered after the petitioner asked the complainant for money that the complainant owes.\nThe FIR was made four months after the event, and does not explain the delay.\nThe record is in documents, and nothing is to be recovered from the petitioner."),
            ("bad_faith", "Why the case or the arrest is in bad faith", "multiline",
             "The petitioner gave the complainant a written demand for Rs 250,000 on 10 December 2026. The FIR followed ten days later.", {"max": 3000}),
            *BAIL_TAIL,
        ],
        "body": bail("APPLICATION FOR BAIL BEFORE ARREST", "Section 498, Code of Criminal Procedure 1898", """
1. That the FIR stated above has been registered against the petitioner. In short it says: {{ story }}

2. That the petitioner has not been arrested and apprehends arrest in this case. The petitioner appears before this Court in person.

3. That the petitioner is innocent and has been falsely involved in this case.

4. That the case and the intended arrest are in bad faith: {{ bad_faith }}

5. That bail is sought on these further grounds: {{ grounds }}

6. That the petitioner is ready to join the investigation whenever called, to furnish a bond with sureties to the satisfaction of this Court, and to attend it on every date.""".strip(),
                     "It is respectfully prayed that the petitioner be admitted to bail before arrest in this case; that ad interim bail be granted until this application is decided; and that the police be restrained from arresting the petitioner in this case meanwhile."),
        "law": [
            (4501, "498", "the High Court or Court of Session may, in any case, whether there be an appeal on conviction or not, direct that any person be admitted to bail"),
            (4501, "499", "by one or more sufficient sureties"),
        ],
        "facts": {
            "advisory": fact("Only the Court of Session and the High Court can give it. The accused goes to court in person: this is not something to send by post or "
                             "leave to others.", by(4501, "section 498")),
            "office": fact("The Court of Session, or the High Court.", by(4501, "section 498")),
            "attachments": {**NOT_KNOWN},
            "procedure": [
                step("Get a copy of the FIR and go to an advocate at once. Arrest can come first."),
                PETITION_PAPER,
                step("The petitioner appears in person with the advocate. The Court may give interim protection until a date, on a bond, and hear the police and the complainant then."),
                step("The petitioner joins the investigation, and attends on every date. Missing a date can end the protection."),
            ],
            "procedure_note": "Section 498 states the power; how courts use it before arrest comes from judgments, which an advocate should argue on the facts.",
        },
        "open": ["Which attachments does each Sessions Court's filing branch ask for?"],
    },
]
