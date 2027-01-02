"""Homes and land: a tenancy agreement for Punjab, and the letter that asks co-owners to divide a property (D-464)."""
from common import AYESHA, IMRAN, LAW, NOT_KNOWN, by, fact, no, page, person, step

POLICE = page("https://punjabpolice.gov.pk/trs", note="Punjab Police, Tenant Registration System.")
LAHORE_POLICE = page("https://lahorepolice.punjab.gov.pk/node/44", note="Lahore Police, tenant registration.")

PAPERS = [
    {
        "id": "tenancy-agreement", "area": "punjab", "category": "property_and_tenancy", "kind": "agreement",
        "title": "Tenancy Agreement (Punjab)",
        "purpose": "Written agreement between a landlord and a tenant for a house, flat, shop or office in Punjab, with what section 6 "
                   "of the Punjab Rented Premises Act 2009 asks it to contain",
        "keywords": ["rent agreement", "tenancy agreement", "kiraya nama", "rent deed", "lease", "landlord", "tenant", "security deposit",
                     "advance rent", "house for rent", "shop for rent"],
        "signatures": 2, "witnesses": 2, "stamp_rule": "punjab-lease",
        "fields": [
            ("agreement_date", "Date of the agreement", "date", "2027-01-05"),
            ("agreement_place", "City where it is signed", "text", "Lahore"),
            *person("landlord", "Landlord's", IMRAN, phone=True),
            *person("tenant", "Tenant's", AYESHA, phone=True),
            ("premises", "The house, flat or shop: its full address", "text", "Flat 6, second floor, 21-B Faisal Town, Lahore", {"max": 300}),
            ("premises_details", "What it consists of", "multiline", "Two bedrooms with attached baths, drawing room, kitchen and one parking space.",
             {"help": "Rooms, floor, parking, fittings left with it", "max": 1000}),
            ("purpose_of_letting", "What it is let for", "text", "residence of the tenant and the tenant's family",
             {"help": "For example residence, a shop, an office"}),
            ("start_date", "First day of the tenancy", "date", "2027-01-15"),
            ("end_date", "Last day of the tenancy", "date", "2027-12-14"),
            ("monthly_rent", "Rent for one month, in rupees", "number", 45000, {"min": 1}),
            ("rent_due_day", "Day of the month the rent is due by", "text", "5th"),
            ("rent_mode", "How the rent is paid", "text", "bank transfer", {"help": "Cash with a receipt, bank transfer or cheque"}),
            ("rent_account", "Landlord's bank account, if the rent is paid into one", "text", "Imran Saeed, Example Bank, Johar Town branch, account 0123456789",
             {"required": False, "max": 300}),
            ("rent_increase", "How much the rent rises, and when", "text", "10 percent after each completed year",
             {"help": "Write \"no increase during this tenancy\" if there is none"}),
            ("security_amount", "Security deposit, in rupees", "number", 90000, {"help": "0 if none"}),
            ("advance_amount", "Advance rent, in rupees", "number", 45000, {"help": "0 if none"}),
            ("bills_paid_by", "Who pays electricity, gas, water and service charges", "text", "the tenant"),
            ("notice_months", "Notice either side gives to end it early", "text", "one month"),
            ("witness_1", "First witness: name and CNIC number", "text", "Kashif Nadeem, 35202-3456789-1", {"required": False}),
            ("witness_2", "Second witness: name and CNIC number", "text", "Sana Javed, 35201-4567891-6", {"required": False}),
        ],
        "body": """
# TENANCY AGREEMENT

^ (Punjab Rented Premises Act 2009, sections 5 and 6)

This tenancy agreement is made at {{ agreement_place }} on {{ agreement_date }} between:

THE LANDLORD: {{ landlord_name }}, son/daughter/wife of {{ landlord_parent }}, CNIC No. {{ landlord_cnic }}, resident of {{ landlord_address }}, telephone {{ landlord_phone }}; and

THE TENANT: {{ tenant_name }}, son/daughter/wife of {{ tenant_parent }}, CNIC No. {{ tenant_cnic }}, resident of {{ tenant_address }}, telephone {{ tenant_phone }}.

The landlord lets the premises described below to the tenant, and the tenant takes them, on these terms:

1. The premises. {{ premises }}. They consist of: {{ premises_details }}

2. Purpose. The premises are let for this purpose only: {{ purpose_of_letting }}.

3. Period. The tenancy begins on {{ start_date }} and ends on {{ end_date }}. It may be renewed by another written agreement presented to the Rent Registrar.

4. Rent. The rent is Rs {{ monthly_rent }} for each month, payable by the {{ rent_due_day }} day of the month by {{ rent_mode }}. Landlord's bank account, where the rent is paid through a bank: {{ rent_account }}. The landlord gives the tenant a receipt or other written proof of each payment.

5. Increase of rent. {{ rent_increase }}.

6. Security and advance. The tenant has paid the landlord Rs {{ security_amount }} as security and Rs {{ advance_amount }} as advance rent. When the tenancy ends and the premises are handed back, the landlord returns the security after taking from it only unpaid rent, unpaid bills and the cost of damage beyond normal wear and tear, each shown in writing.

7. Bills. Electricity, gas, water and service charges for the period of the tenancy are paid by {{ bills_paid_by }}.

8. Use and care. The tenant keeps the premises in the condition in which they were let, except for normal wear and tear; uses them only for the purpose stated above; causes no nuisance to the neighbours; makes no structural change without the landlord's written consent; and allows the landlord to enter to inspect or repair them, at a reasonable time and after telling the tenant.

9. Subletting. The tenant does not sublet the premises or hand them to another person without the landlord's written consent.

10. Repairs. The landlord keeps the structure, the roof and the main water, gas and electrical lines in repair. The tenant repairs what the tenant or the tenant's visitors damage.

11. Ending the tenancy. Either party may end this tenancy before its last day by giving the other {{ notice_months }} notice in writing. When the tenancy ends, the tenant hands over vacant possession of the premises to the landlord.

12. Rent Registrar. The landlord presents this agreement to the Rent Registrar, who enters it, seals it, keeps a copy and returns the original.

13. Information to the police. The parties give the police the information about this tenancy that the Punjab Information of Temporary Residents Act 2015 asks for.

Both parties have read this agreement, or have had it read to them, and sign it of their own free will.

---
LANDLORD: ______________________________
{{ landlord_name }}
CNIC No. {{ landlord_cnic }}

---
TENANT: ______________________________
{{ tenant_name }}
CNIC No. {{ tenant_cnic }}

---
WITNESS 1: ______________________________
{{ witness_1 }}

---
WITNESS 2: ______________________________
{{ witness_2 }}
""",
        "law": [
            (6269, "5", "A landlord shall present the tenancy agreement before the Rent Registrar"),
            (6269, "5", "affix his official seal on the tenancy agreement, retain a copy thereof and return the original tenancy agreement to the landlord"),
            (6269, "6", "rate of rent, rate of enhancement, due date and mode of payment of rent"),
            (6269, "6", "amount of advance rent, security or pagri, if any"),
            (6269, "13", "not make a structural change in the premises without the prior written consent of the landlord"),
            (6183, "3", "within fifteen days from the time of delivery of possession of the rented premises to the tenant"),
            (6183, "5", "shall obtain a copy of the computerized national identity card or passport of the tenant"),
            (4261, "17", "leases of immoveable property from year to year, or for any term exceeding one year, or reserving a yearly rent"),
        ],
        "facts": {
            "advisory": fact(
                "In Punjab a landlord may not let premises except by a tenancy agreement, and presents it to the Rent Registrar. A lease "
                "for more than one year, from year to year, or at a yearly rent must also be registered with the Sub-Registrar.",
                by(6269, "section 5; Registration Act 1908, section 17(1)(d)")),
            "registration": fact(
                "The Rent Registrar enters the agreement, seals it, keeps a copy and returns the original. That entry is separate from "
                "registration with the Sub-Registrar, which the law requires for a lease of more than one year, from year to year, or at a yearly rent.",
                by(6269, "section 5(2) to (5)")),
            "office": fact("The Rent Registrar of the area where the premises are; and the police, for the information about the tenant.",
                           by(6269, "section 5(2)")),
            "attachments": fact(["Copies of the CNIC of the landlord and of the tenant", "Photographs of both, which the police ask for",
                                 "The signed tenancy agreement"], POLICE),
            "portal": fact({"name": "Punjab Police tenant registration", "url": "https://punjabpolice.gov.pk/trs"}, POLICE),
            "procedure": [
                step("Fill in the agreement. Section 6 asks it to give the parties' particulars, the premises, the period, the rent with its "
                     "increase, due date and mode of payment, the landlord's bank account if rent goes through a bank, the purpose, and any "
                     "advance, security or pagri.", by(6269, "section 6(1)")),
                step("Print it on stamp paper of the right value, and sign it before two witnesses."),
                step("The landlord presents it to the Rent Registrar, who seals it and returns the original. An agreement entered there is "
                     "proof that the two are landlord and tenant.", by(6269, "section 5(2), (3) and (5)")),
                step("Within fifteen days of the tenant getting possession, the landlord, the tenant or the property dealer gives the police "
                     "the tenant's information. When one of them has done it, the others are not liable.",
                     by(6183, "section 3(1) and (3)")),
                step("That is done at a police station or a Police Khidmat Markaz, or in the Punjab Police Pakistan App; the helpline is 1787.", POLICE),
                step("Keep the original agreement, the rent receipts and a list of the fittings with their condition."),
            ],
            "procedure_note": "Where the Rent Registrar of each area sits was not found on an official page; the office of the Senior Civil "
                              "Judge or the Rent Tribunal of the district can say.",
        },
        "open": ["Where does the Rent Registrar of each tehsil sit, and what fee is charged for entering an agreement?",
                 "Lahore Police's page also asks for an affidavit with the tenant's registration: is it needed everywhere?"],
    },
    {
        "id": "partition-notice", "category": "property_and_tenancy", "kind": "legal_notice",
        "title": "Notice to Co-owners to Divide a Property",
        "purpose": "Letter asking brothers, sisters or other co-owners to divide a jointly owned or inherited house, shop or plot before a "
                   "partition suit is filed",
        "keywords": ["partition", "co-owner", "inherited house", "joint property", "share in property", "brother sister share", "taqseem",
                     "batwara", "division of property", "sale of joint house"],
        "fields": [
            ("notice_date", "Date of the letter", "date", "2027-01-05"),
            ("co_owners", "The co-owners it is sent to: names and addresses", "multiline",
             "1. Imran Saeed, House 45, Block C, Johar Town, Lahore\n2. Farah Saeed, Flat 2, Askari 10, Lahore", {"help": "One on each line", "max": 2000}),
            *person("sender", "Your", AYESHA, phone=True),
            ("property", "The property: address and area", "text", "House 12, Street 4, Samanabad, Lahore, measuring 10 marlas", {"max": 300}),
            ("how_owned", "How it came to be jointly owned", "multiline",
             "The house belonged to our father, Saeed Ahmad, who died on 3 March 2024 and left us as his heirs.", {"max": 1500}),
            ("your_share", "The share you claim", "text", "one fourth"),
            ("who_holds_it", "Who lives in it, uses it or collects its rent now", "text", "Imran Saeed lives on the ground floor and collects the rent of the first floor"),
            ("proposal", "How you propose to divide it", "multiline",
             "That the house be valued by an agreed valuer, that any co-owner who wishes to keep it buy my share at that value, and that otherwise "
             "it be sold and the price divided by our shares.", {"max": 2000}),
            ("reply_days", "Days you give for a reply", "number", 15, {"min": 1, "max_value": 180}),
        ],
        "body": """
# NOTICE TO CO-OWNERS FOR THE DIVISION OF JOINT PROPERTY

Date: {{ notice_date }}

To:
{{ co_owners }}

Subject: Division of the jointly owned property at {{ property }}

I, {{ sender_name }}, son/daughter/wife of {{ sender_parent }}, CNIC No. {{ sender_cnic }}, resident of {{ sender_address }}, write to you as follows:

1. We are co-owners of this property: {{ property }}.

2. How it came to be jointly owned: {{ how_owned }}

3. My share in it is {{ your_share }}.

4. Its present use: {{ who_holds_it }}.

5. I wish to have the property divided, and to receive my share. I propose: {{ proposal }}

6. I ask each of you to reply in writing within {{ reply_days }} days of receiving this letter, saying whether you agree or what you propose instead.

7. An owner of jointly owned immovable property may file a suit for its partition under section 4 of the Punjab Partition of Immovable Property Act 2012, citing all the other co-owners as defendants. If we cannot agree within the time above, I reserve the right to do so, and every other right I have in the property and in its rents.

8. Please do not sell, mortgage or otherwise deal with my share, or change the property, while this is being settled.

---
Signature: ______________________________
{{ sender_name }}
CNIC No. {{ sender_cnic }}
Telephone: {{ sender_phone }}
""",
        "law": [
            (6137, "3", "other than agricultural land or land subservient to agriculture, jointly owned by two or more persons"),
            (6137, "4", "citing all other co- owners as defendants and attaching all the relevant documents in his reach or possession"),
            (4389, "135", "may apply to a Revenue Officer for partition of his share in the land"),
        ],
        "facts": {
            "advisory": fact(
                "The Punjab Partition of Immovable Property Act 2012 covers jointly owned property other than agricultural land. Agricultural "
                "land is divided on an application to a Revenue Officer instead.",
                by(6137, "section 3(1)(c); Punjab Land Revenue Act 1967, section 135")),
            "applicability": {"filing": no("It is sent to the co-owners; nothing is filed."),
                              "stamp_paper": no("A letter is not usually on stamp paper.")},
            "office": {**NOT_KNOWN, "note": "It is sent to the co-owners, not filed."},
            "procedure": [
                step("Sign the letter and make one copy for each co-owner and one for yourself."),
                step("Send each copy in a way that proves delivery, for example registered post with acknowledgement due, and keep the receipts."),
                step("If nothing is agreed, a co-owner may file a suit for partition, giving the details of the property, naming all the other "
                     "co-owners as defendants and attaching the documents.", by(6137, "section 4")),
                step("The court gives the defendants notice to appear on a date not more than ten days away.", by(6137, "section 5(1)")),
            ],
            "procedure_note": "The Act does not ask for a letter before the suit; it is a way to settle first and to show that you asked. "
                              "An inherited property usually needs the heirs' names entered or a succession paper first.",
        },
        "open": ["Which court receives partition suits in each district, and what court fee applies to the share claimed?"],
    },
]
