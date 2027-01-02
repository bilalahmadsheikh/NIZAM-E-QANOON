"""What the papers share: the addresses the laws were read at, people's details, and the shapes of a sourced fact."""
from __future__ import annotations

READ_ON = "2027-01-02"
_PC = "https://pakistancode.gov.pk/pdffiles/administrator"
_PB = "https://punjabcode.punjab.gov.pk/uploads/articles/"
LAW = {                                                     # corpus document -> (the law, where its text was read)
    2042: ("Punjab Letters of Administration and Succession Certificates Rules 2021",
           _PB + "punjab-letters-of-administration-and-succession-certificates-rules-2021-pdf1.pdf"),
    2213: ("Right of Access to Information Act 2017", _PC + "3599d65bc5ecb2dd1915d04c7db91e8f.pdf"),
    2265: ("Payment of Wages Act 1936 (Punjab)", _PB + "16-payment-of-wages-act-1936-pdf.pdf"),
    2721: ("Payment of Wages (Procedure) Rules 1937", _PB + "payment-of-wages-procedure-rules-1937-pdf.pdf"),
    3100: ("Dissolution of Muslim Marriages Act 1939", _PC + "fb32d6015ae887e6d6b85018961842ea.pdf"),
    3305: ("Punjab Letters of Administration and Succession Certificates Act 2021",
           _PB + "punjab-letters-of-administration-and-succession-certificates-act-2021-docx-pdf.pdf"),
    3477: ("Establishment of the Office of Wafaqi Mohtasib (Ombudsman) Order 1983", _PC + "012621ac4e2ae2f63a4871b5325c9e60.pdf"),
    3592: ("Prevention of Electronic Crimes Act 2016", _PC + "6a061efe0ed5bd153fa8b79b8eb4cba7.pdf"),
    3910: ("Muslim Family Laws Ordinance 1961 (Punjab)", _PB + "54-muslim-family-laws-ordinance-1961-viii-of-1961-pdf.pdf"),
    4081: ("Family Courts Act 1964 (Punjab)", _PB + "family-courts-act-1964-xxxv-of-1964-pdf.pdf"),
    4192: ("Negotiable Instruments Act 1881", _PC + "2bbb145adb573172ec68151f4e70dfb5.pdf"),
    4261: ("Registration Act 1908 (Punjab)", _PB + "registration-act-1908-pdf.pdf"),
    4331: ("Stamp Act 1899 (Punjab)", _PB + "stamp-act-1899-doc1-doc-pdf.pdf"),
    4389: ("Punjab Land Revenue Act 1967", _PB + "36-punjab-land-revenue-act-1967-xvii-of-1967-doc-1-pdf.pdf"),
    4441: ("Pakistan Penal Code 1860", _PC + "d5622ea3f15bfa00b17d2cf7770a8434.pdf"),
    4490: ("Code of Civil Procedure 1908 (Punjab)", _PB + "code-of-civil-procedure-1908-dated-15-02-2021-doc-1-1-pdf.pdf"),
    4501: ("Code of Criminal Procedure 1898", _PC + "7db1e56f0f1d39a6e67573ec6b0944e2.pdf"),
    4727: ("West Pakistan Family Courts Rules 1965", "https://kpcode.kp.gov.pk/uploads/Family_Courts_Rules%2C_19653.pdf"),
    6137: ("Punjab Partition of Immovable Property Act 2012", _PB + "PUNJAB_PARTITION_OF_IMMOVABLE_PROPERTY_ACT%2C_2012.doc.pdf"),
    6183: ("Punjab Information of Temporary Residents Act 2015", _PB + "PUNJAB_INFORMATION_OF_TEMPORARY_RESIDENTS_ACT_2015.pdf"),
    6185: ("Punjab Transparency and Right to Information Act 2013", _PB + "punjab-transparency-and-right-to-information-act-2013-pdf1.pdf"),
    6269: ("Punjab Rented Premises Act 2009", _PB + "THE_PUNJAB_RENTED_PREMISES_ACT_2009.doc.pdf"),
    6330: ("Punjab Office of the Ombudsman Act 1997", _PB + "THE_PUNJAB_OFFICE_OF_THE_OMBUDSMAN_ACT_1997.doc.pdf"),
}
NOT_KNOWN = {"value": None, "source_url": None, "last_verified": None}


def by(document: int, where: str) -> dict:
    """the source lines of a fact read in a law: where its text was read, and the section"""
    name, url = LAW[document]
    return {"source_url": url, "source_type": "government", "last_verified": READ_ON, "note": f"{name}, {where}."}


def page(url: str, kind: str = "government", note: str | None = None) -> dict:
    return {"source_url": url, "source_type": kind, "last_verified": READ_ON, **({"note": note} if note else {})}


def fact(value, source: dict) -> dict:
    return {"value": value, **source}


def step(text: str, source: dict | None = None) -> dict:
    return {"text": text, **(source or {})}


def no(reason: str) -> dict:
    return {"value": "not_required", "reason": reason}


def person(key: str, who: str, sample: tuple, phone: bool = False, cnic: bool = True, address: bool = True,
           cnic_required: bool = True) -> list[tuple]:
    """name, father's or husband's name, CNIC, address and perhaps a phone number of one person. who: "Your", "Landlord's" """
    name, parent, number, home, mobile = sample
    out = [(f"{key}_name", f"{who} full name", "text", name),
           (f"{key}_parent", f"{who} father's or husband's name", "text", parent)]
    if cnic:
        out.append((f"{key}_cnic", f"{who} CNIC number", "cnic", number, {"required": cnic_required}))
    if address:
        out.append((f"{key}_address", f"{who} address", "text", home, {"max": 300}))
    if phone:
        out.append((f"{key}_phone", f"{who} phone number", "phone", mobile))
    return out


AYESHA = ("Ayesha Tariq", "Tariq Mehmood", "35202-1234567-8", "House 12, Street 4, Samanabad, Lahore", "03001234567")
IMRAN = ("Imran Saeed", "Saeed Ahmad", "35201-7654321-3", "House 45, Block C, Johar Town, Lahore", "03017654321")
NADIA = ("Nadia Bibi", "Ghulam Rasool", "36302-2345678-4", "House 9, Mohalla Islampura, Multan", "03021112233")
