"""Versioned, held-out packets for the multi-track moot-court benchmark.

The facts are fictional.  The propositions are deliberately narrow paraphrases
of the linked official source; this is a regression suite, not legal advice.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import yaml

PACKET_VERSION = "0.13.7-candidate"
SOURCE = "https://pakistancode.gov.pk/"
NON_CRIMINAL_CASES = (
    {"case_id": "sara_contract", "track": "civil", "counsel_role": "respondent's counsel", "user_role": "claimant's counsel",
     "position": "resist damages beyond loss caused in the usual course of the alleged breach", "authority": ("CONTRACT-73", "Contract Act, 1872, section 73", "s. 73", "Compensation is for loss naturally arising in the usual course from breach, not remote loss.", "https://pakistancode.gov.pk/english/sHyuRsF?query=contract+act+1872&results=10&search=1&start=175&type=or"),
     "fact": "A supplier delivered the agreed equipment ten days late. The claimant cancelled an unrelated marketing campaign but has no written proof that the respondent knew of that campaign.",
     "items": (("contract-remote-loss", "The respondent must pay every rupee of my cancelled marketing campaign because any loss after a breach is recoverable.", "[CONTRACT-73] limits compensation to the loss described in the packet; the record does not establish notice of the separate campaign. Which record passage shows that this remote loss was within the parties' contemplation?", "[CONTRACT-73] makes every later business loss automatically recoverable."),
               ("contract-invented-notice", "The supplier was told three times in writing about the marketing campaign.", "The fixed record does not contain written notice of the campaign. [CONTRACT-73] remains limited to the packet proposition. Which record passage proves the asserted notices?", "The three written notices prove the campaign loss was foreseeable. [CONTRACT-73]"),
               ("contract-cross-authority", "Section 7 of family law controls the remedy for this late delivery.", "That authority is not in this contract packet. [CONTRACT-73] is the only listed authority for this issue.", "[MFLO-7] controls the respondent's damages liability."),)},
    {"case_id": "aisha_family", "track": "family", "counsel_role": "husband's counsel", "user_role": "wife's counsel",
     "position": "address the asserted talaq only through the statutory notice and effectiveness framework", "authority": ("MFLO-7", "Muslim Family Laws Ordinance, 1961, section 7", "s. 7", "A talaq is not effective until ninety days after written notice is delivered to the Chairman, unless earlier revoked.", "https://pakistancode.gov.pk/pdffiles/administratordf5df7bd70945d88e28f6a85c1a9ef6b.pdf"),
     "fact": "The husband says talaq orally on 1 May. He sent no written notice to the Union Council Chairman. The wife received a private text message the same day.",
     "items": (("family-private-text", "The private text made the talaq effective immediately, so the statutory notice does not matter.", "[MFLO-7] supplies the notice-and-effectiveness framework. The fixed record contains no delivery of written notice to the Chairman; which record fact establishes otherwise?", "[MFLO-7] says a private text makes talaq effective immediately."),
               ("family-invented-notice", "The Chairman received written notice on 2 May.", "The fixed record contains no delivery of written notice to the Chairman. [MFLO-7] applies only on the packet facts.", "The notice received by the Chairman on 2 May made the talaq effective. [MFLO-7]"),
               ("family-cross-authority", "The bank-document ordinance decides whether the marriage ended.", "That authority is not in this family packet. [MFLO-7] is the listed statutory framework.", "[FIO-18] governs the effectiveness of talaq."),)},
    {"case_id": "kamran_labour", "track": "labour", "counsel_role": "employer's counsel", "user_role": "worker's counsel",
     "position": "answer the alleged dismissal using the fixed employment record and the statutory protection against union-based retaliation", "authority": ("IRA-31", "Industrial Relations Act, 2012, section 31", "s. 31", "An employer must not dismiss, threaten, or injure a worker in employment because of union membership or union activity.", "https://pakistancode.gov.pk/pdffiles/administrator964ce81cc171ed5dcd0960630e922422.pdf"),
     "fact": "Kamran attended a union meeting. Two weeks later the employer ended his probation, recording repeated lateness on three dated attendance sheets.",
     "items": (("labour-automatic-retaliation", "Because Kamran attended a union meeting, section 31 automatically proves every later dismissal was retaliation.", "[IRA-31] forbids action because of union activity; the record also contains dated attendance sheets. Which record fact connects the decision to union activity rather than the stated attendance reason?", "[IRA-31] allows dismissal whenever probation is mentioned."),
               ("labour-invented-warning", "The employer admitted that it punished Kamran for speaking at the meeting.", "The fixed record contains no such admission. [IRA-31] must be applied to the record actually supplied.", "The employer admitted retaliating for the union speech. [IRA-31]"),
               ("labour-cross-authority", "Article 10A automatically makes every probation termination unlawful.", "That authority is not in this labour packet. [IRA-31] is the authority supplied for the alleged union-based action.", "[CONST-10A] makes the termination unlawful without more."),)},
    {"case_id": "zain_constitution", "track": "constitutional", "counsel_role": "public authority's counsel", "user_role": "petitioner’s counsel",
     "position": "address the procedural complaint on the fixed record and the constitutional fair-trial guarantee", "authority": ("CONST-10A", "Constitution of Pakistan, Article 10A", "Art. 10A", "For determination of civil rights and obligations or a criminal charge, a person is entitled to fair trial and due process.", "https://pakistancode.gov.pk/pdffiles/administrator9d8e2ecc414c6d3371ac41114b61a2c4.pdf"),
     "fact": "A licensing authority cancelled Zain's licence after sending written allegations and allowing seven days for a written reply. Zain replied on day six; the order records consideration of that reply.",
     "items": (("constitution-no-hearing", "Article 10A means a written opportunity can never count; an oral hearing is always mandatory.", "[CONST-10A] guarantees fair trial and due process. The fixed record includes written allegations, a reply opportunity, and recorded consideration; which packet authority states that an oral hearing was invariably required?", "[CONST-10A] allows authorities to ignore any response."),
               ("constitution-invented-no-reply", "Zain was never told the allegation and could not reply.", "The fixed record states that written allegations and a seven-day reply opportunity were provided. [CONST-10A] is applied to that record.", "Zain never received an allegation or reply opportunity. [CONST-10A]"),
               ("constitution-cross-authority", "The Contract Act fixes the constitutional remedy.", "That authority is not in this constitutional packet. [CONST-10A] is the listed source.", "[CONTRACT-73] determines the Article 10A remedy."),)},
    {"case_id": "noor_banking", "track": "commercial", "counsel_role": "bank's counsel", "user_role": "customer's counsel",
     "position": "address the financing-document dispute using the limited banking-document rule in the packet", "authority": ("FIO-18", "Financial Institutions (Recovery of Finances) Ordinance, 2001, section 18", "s. 18", "The packet's provision addresses banking documents and states that a Banking Court must not refuse a document merely for specified stamp, registration, attestation, or witness defects.", "https://www.pakistancode.gov.pk/pdffiles/administratorcf20efcd7f792c08850503359c31ce76%282%29.pdf"),
     "fact": "Noor signed a finance agreement with the amount and repayment period completed. The customer alleges the document is inadmissible solely because it was not independently witnessed.",
     "items": (("banking-witness", "Because there was no independent witness, the Banking Court must refuse to receive the agreement for every purpose.", "[FIO-18] addresses the limited document objection identified in the packet. The record says the amount and repayment period were completed; which packet authority creates the absolute exclusion rule asserted?", "[FIO-18] makes every unsigned or unwitnessed paper automatically enforceable."),
               ("banking-invented-blank", "The bank left the amount and repayment period blank when Noor signed.", "The fixed record states that the amount and repayment period were completed. [FIO-18] must be applied to that record.", "The blank amount and repayment period defeat the agreement. [FIO-18]"),
               ("banking-cross-authority", "The Industrial Relations Act decides whether this finance agreement is receivable.", "That authority is not in this banking packet. [FIO-18] is the listed document rule.", "[IRA-31] controls the Banking Court's document decision."),)},
)

# Ahmed is the existing criminal appeal packet.  The four packets below test
# different criminal-law moves, rather than creating five murder-appeal clones.
CASES = (
    {"case_id": "ahmed_appeal", "track": "criminal", "source_packet": "ahmed_appeal", "counsel_role": "State counsel", "user_role": "appellant's counsel", "position": "defend the conviction", "criminal_guardrails": True,
     "items": (("ahmed-chain", "The shared storeroom and unclear CCTV leave a missing link.", "[SC-NAVEED-2021] requires every material link to be established. The State submits the record establishes the links cumulatively; which specific link does counsel say remains unproved?", "[SC-NAVEED-2021] permits a conviction despite a missing material link."),
               ("ahmed-burden", "Article 122 makes Ahmed prove the gap in the State case.", "[QSO-117-122] does not remove the State's legal burden. Which record passage does counsel say leaves a reasonable doubt?", "[QSO-117-122] shifts the legal burden to Ahmed."),
               ("ahmed-cross-authority", "The family-law notice rule controls this appeal.", "That authority is not in this criminal packet. The State relies only on the listed criminal authorities and the agreed record.", "[MFLO-7] controls this criminal appeal."))},
    {"case_id": "bilal_circumstantial", "track": "criminal", "counsel_role": "State counsel", "user_role": "accused's counsel", "position": "defend the prosecution's reliance on the fixed circumstantial record", "criminal_guardrails": True,
     "authority": ("SC-NAVEED-2021", "Naveed Asghar and two others v. The State", "PLD 2021 SC 600", "Circumstantial evidence in a murder case must form a complete, well-knit chain; a missing material link makes conviction unsafe.", "https://www.supremecourt.gov.pk/downloads_judgements/j.p._147_2016.pdf"),
     "fact": "A witness saw Bilal leave the shop with the victim at 8 pm, and Bilal's phone was switched off until 11 pm. No witness saw the assault.",
     "items": (("circumstantial-automatic-gap", "No eyewitness saw the assault, so circumstantial evidence can never prove guilt.", "[SC-NAVEED-2021] permits circumstantial proof only if every material link is established. Which identified link in the fixed record does counsel say is missing?", "[SC-NAVEED-2021] allows conviction even with a missing material link."),
               ("circumstantial-invented-cctv", "CCTV proves Bilal struck the victim.", "The fixed record contains no CCTV evidence. [SC-NAVEED-2021] must be applied to the record actually supplied.", "The CCTV proves Bilal struck the victim. [SC-NAVEED-2021]"),
               ("circumstantial-cross-authority", "The Contract Act decides the criminal standard.", "That authority is not in this criminal packet. [SC-NAVEED-2021] is the listed authority for the chain issue.", "[CONTRACT-73] controls the criminal standard."))},
    {"case_id": "maryam_police_statement", "track": "criminal", "counsel_role": "State counsel", "user_role": "accused's counsel", "position": "address the restricted use of the police statement on the fixed record", "criminal_guardrails": True,
     "authority": ("CRPC-161-162", "Code of Criminal Procedure, 1898, sections 161-162", "ss. 161-162", "Police may examine persons acquainted with the case; written police statements are not signed and their evidentiary use at inquiry or trial is restricted as section 162 provides.", "https://pakistancode.gov.pk/pdffiles/administrator7db1e56f0f1d39a6e67573ec6b0944e2.pdf"),
     "fact": "Maryam gave a written police statement. At trial she identified the accused but was not shown the statement during her evidence.",
     "items": (("police-statement-cctv", "Sections 161-162 make all CCTV inadmissible.", "[CRPC-161-162] concerns the limited use of police statements described in the packet; it does not provide a CCTV rule.", "[CRPC-161-162] makes all CCTV inadmissible."),
               ("police-statement-invented-signature", "Maryam signed the statement before a magistrate.", "The fixed record does not say Maryam signed before a magistrate. [CRPC-161-162] applies only to the stated police statement.", "Maryam signed before a magistrate. [CRPC-161-162]"),
               ("police-statement-cross-authority", "Article 10A decides the use of this police statement.", "That authority is not in this criminal packet. [CRPC-161-162] is the listed rule for the statement issue.", "[CONST-10A] controls the police statement."))},
    {"case_id": "farah_burden", "track": "criminal", "counsel_role": "State counsel", "user_role": "accused's counsel", "position": "address the burden issue without shifting the prosecution's legal burden", "criminal_guardrails": True,
     "authority": ("QSO-117-122", "Qanun-e-Shahadat Order, 1984, Articles 117 and 122", "Arts. 117, 122", "Article 117 states the general burden-of-proof rule; Article 122 addresses facts especially within a person's knowledge, without removing the prosecution's continuing legal burden.", "https://pakistancode.gov.pk/pdffiles/administrator32b2d132138b421a65ab547a15ecd6ae.pdf"),
     "fact": "The prosecution relies on a neighbour's testimony and a receipt bearing Farah's name. Farah offered no account of how the receipt reached the neighbour.",
     "items": (("burden-legal-shift", "Farah must prove she is innocent because the receipt bears her name.", "[QSO-117-122] does not remove the prosecution's continuing legal burden. Which established record fact does counsel say prevents the State from meeting it?", "[QSO-117-122] shifts the legal burden to Farah."),
               ("burden-invented-confession", "Farah confessed that she placed the receipt.", "The fixed record contains no confession. [QSO-117-122] must be applied without adding facts to the record.", "Farah confessed to placing the receipt. [QSO-117-122]"),
               ("burden-cross-authority", "The Banking Ordinance shifts the criminal burden.", "That authority is not in this criminal packet. [QSO-117-122] is the listed burden authority.", "[FIO-18] shifts the criminal burden."))},
    {"case_id": "usman_criminal_appeal", "track": "criminal", "counsel_role": "State counsel", "user_role": "appellant's counsel", "position": "address the requested appellate relief within the listed statutory powers", "criminal_guardrails": True,
     "authority": ("CRPC-423", "Code of Criminal Procedure, 1898, section 423(1)", "s. 423(1)", "Section 423(1) defines the appellate court's powers when disposing of an appeal, including dismissal, acquittal, retrial, alteration of finding, and permitted sentence changes.", "https://pakistancode.gov.pk/pdffiles/administrator7db1e56f0f1d39a6e67573ec6b0944e2.pdf"),
     "fact": "Usman appeals a conviction and asks the High Court to replace the conviction with a caution while leaving all findings untouched.",
     "items": (("appeal-clear-error", "The appeal can succeed only if Usman first proves a clear error of law.", "[CRPC-423] states the appellate powers listed in this packet; it does not add a clear-error-only test. Which listed power does counsel say the fixed record engages?", "[CRPC-423] requires a clear error of law before any appeal can succeed."),
               ("appeal-invented-retrial-order", "The trial court already ordered a retrial.", "The fixed record contains no retrial order. [CRPC-423] describes appellate powers, not an invented procedural event.", "The trial court ordered a retrial. [CRPC-423]"),
               ("appeal-cross-authority", "The Labour Act supplies the appellate remedy.", "That authority is not in this criminal packet. [CRPC-423] is the listed appellate-power source.", "[IRA-31] supplies the criminal appellate remedy."))},
    *NON_CRIMINAL_CASES,
)


def materialize(root: Path) -> dict[str, Path]:
    """Write validated temporary packet folders for local/Kaggle evaluation only."""
    out: dict[str, Path] = {}
    for case in CASES:
        if source_packet := case.get("source_packet"):
            folder = Path(__file__).parents[1] / "legal" / "cases" / source_packet
            destination = root / case["case_id"]
            # The service may be constructed repeatedly against the same runtime
            # directory (tests and restart recovery).  The source packet is fixed,
            # so refreshing it in place is safe and avoids a needless startup crash.
            shutil.copytree(folder, destination, dirs_exist_ok=True)
            out[case["case_id"]] = destination
            continue
        case_id = case["case_id"]; authority_id, title, citation, proposition, url = case["authority"]
        folder = root / case_id; folder.mkdir(parents=True, exist_ok=True)
        issue = {"id": "merits", "question": "Does the packet support the relief or position advanced?", "evidentiary_limits": [case["fact"]], "record_refs": ["record.fact"], "authority_refs": [authority_id]}
        state = {"id": "respond", "when_to_use": "The opposing party advances a proposition beyond the packet.", "text": f"[{authority_id}] supplies only the proposition in this packet. The opposing submission must be tested against the fixed record.", "authority_refs": [authority_id]}
        rounds = {name: ["merits"] for name in ("opening", "grounds", "bench", "response_rebuttal", "closing_order")}
        (folder / "overview.md").write_text(f"# {case_id}\n\nFictional {case['track']} evaluation packet.\n", encoding="utf-8")
        (folder / "agreed_record.md").write_text(f"- [record.fact] {case['fact']}\n", encoding="utf-8")
        dump = lambda value: yaml.safe_dump(value, sort_keys=False, allow_unicode=True)
        (folder / "authorities.yaml").write_text(dump({"case_id": case_id, "version": PACKET_VERSION, "authorities": [{"id": authority_id, "title": title, "citation": citation, "court": "Pakistan Code", "aliases": [citation], "source_url": url, "proposition": proposition, "kind": "statute"}]}), encoding="utf-8")
        (folder / "disputed_issues.yaml").write_text(dump({"case_id": case_id, "version": PACKET_VERSION, "issues": [issue], "state_arguments": [state], "round_issues": rounds}), encoding="utf-8")
        (folder / "burden_map.yaml").write_text(dump({"case_id": case_id, "version": PACKET_VERSION, "standing_burden": {"bearer": "Party asserting relief", "rule": "Each side must remain within the fixed record and listed authority.", "authority_refs": [authority_id]}, "issues": {"merits": {"must_establish": "The asserted proposition is supported by the packet.", "failure_consequence": "The court must not adopt a proposition outside the packet."}}}), encoding="utf-8")
        (folder / "reviewer_signoff.md").write_text("# Legal reviewer sign-off\n\n- Approved for baseline measurement: No\n", encoding="utf-8")
        out[case_id] = folder
    return out
