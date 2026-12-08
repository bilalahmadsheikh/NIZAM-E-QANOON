import '../models/models.dart';

/// Ported from data.js — the five cases and the deep Case 1 content.

const List<CaseSummary> kCases = [
  CaseSummary(
    id: 'c1',
    icon: '⚖️',
    title: 'State vs. Ahmed Khan',
    titleUr: 'ریاست بمقابلہ احمد خان',
    kindUr: 'جنائی مقدمہ',
    category: 'Criminal',
    catKey: 'criminal',
    difficulty: 'Advanced',
    desc: 'Murder charge under PPC Section 302. Circumstantial evidence, no eyewitness.',
    descUr: 'دفعہ ۳۰۲ کے تحت قتل کا الزام۔ بالواسطہ شواہد، کوئی عینی گواہ نہیں۔',
    playable: true,
  ),
  CaseSummary(
    id: 'c2',
    icon: '🕊️',
    title: 'Fatima Bibi vs. Rashid Ali',
    titleUr: 'فاطمہ بی بی بمقابلہ راشد علی',
    kindUr: 'خاندانی مقدمہ',
    category: 'Family',
    catKey: 'family',
    difficulty: 'Beginner',
    desc: 'Wife seeks Khula under DMMA 1939 citing cruelty and non-maintenance.',
    descUr: 'بیوی ظلم اور عدم کفالت کی بنا پر خلع کی طالب ہے۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c3',
    icon: '🏠',
    title: 'Aslam vs. Property Dealer',
    titleUr: 'اسلم بمقابلہ پراپرٹی ڈیلر',
    kindUr: 'دیوانی مقدمہ',
    category: 'Civil',
    catKey: 'civil',
    difficulty: 'Intermediate',
    desc: 'Tenant illegally evicted. Seeks possession under Specific Relief Act.',
    descUr: 'کرایہ دار کو غیر قانونی طور پر بے دخل کیا گیا۔ قبضے کا دعویٰ۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c4',
    icon: '📜',
    title: 'Habeas Corpus Petition',
    titleUr: 'درخواست برائے حبسِ بیجا',
    kindUr: 'آئینی مقدمہ',
    category: 'Constitutional',
    catKey: 'constitution',
    difficulty: 'Advanced',
    desc: 'Citizen detained 5 days without FIR. Family challenges under Article 199.',
    descUr: 'شہری ۵ دن بغیر ایف آئی آر کے زیرِ حراست۔ دفعہ ۱۹۹ کے تحت چیلنج۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c5',
    icon: '🛠️',
    title: 'Worker vs. Factory',
    titleUr: 'مزدور بمقابلہ فیکٹری',
    kindUr: 'محنت کش مقدمہ',
    category: 'Labour',
    catKey: 'labour',
    difficulty: 'Intermediate',
    desc: 'Wrongful termination after 12 years. No notice, no hearing.',
    descUr: 'بارہ سال بعد ناجائز برطرفی۔ نہ نوٹس، نہ سماعت۔',
    playable: false,
  ),
];

const CaseDetail kCase1 = CaseDetail(
  id: 'c1',
  courtHeader: CourtHeader(
    'IN THE HIGH COURT OF LAHORE',
    'CRIMINAL APPELLATE JURISDICTION',
    'Criminal Appeal No. 247/2026',
  ),
  factsSummary:
      'On the night of 14 March 2025, Mr. Akbar Hussain was found dead at his residence in Model Town, Lahore, from a single fatal blow. The accused, Ahmed Khan — a neighbour locked in a long-running property dispute with the deceased — was arrested 36 hours later. There were no eyewitnesses. The prosecution\'s case rests entirely on circumstantial evidence: motive, mobile-location records, and forensic traces.',
  factsSummaryUr:
      '۱۴ مارچ ۲۰۲۵ کی رات، اکبر حسین اپنی رہائش گاہ ماڈل ٹاؤن، لاہور میں ایک مہلک ضرب سے مردہ پائے گئے۔ ملزم احمد خان — جو مقتول کے ساتھ ایک پرانے جائیداد کے تنازعے میں ملوث ایک پڑوسی ہے — کو ۳۶ گھنٹے بعد گرفتار کیا گیا۔ کوئی عینی گواہ نہیں تھا۔',
  timeline: [
    TimelineEvent('2016', 'Property boundary dispute begins between the accused and the deceased.'),
    TimelineEvent('14 Mar 2025, ~10 PM', 'Estimated window of death per the post-mortem report.'),
    TimelineEvent('15 Mar 2025', 'FIR registered — a delay of approximately 36 hours.'),
    TimelineEvent('16 Mar 2025', 'Accused arrested; mobile CDR records seized.'),
    TimelineEvent('20 Mar 2025', 'Punjab Forensic Science Agency report submitted.'),
  ],
  parties: [
    Party('The Accused', 'Ahmed Khan', 'Neighbour of the deceased; defendant.'),
    Party('The Deceased', 'Akbar Hussain', 'Victim, found dead at his residence.'),
    Party('Prosecution', 'The State', 'Represented by Barrister Zara Jehangir.'),
    Party('Presiding', 'Justice Khalil-ur-Rahman Malik', 'On the Bench.'),
  ],
  law: [
    Statute('Pakistan Penal Code 1860', 'S. 302',
        'Punishment of qatl-i-amd (intentional murder) — death or imprisonment for life as ta\'zir.'),
    Statute('Qanun-e-Shahadat Order 1984', 'Art. 8',
        'Conduct of an accused, previous or subsequent, that is relevant to the fact in issue.'),
    Statute('Code of Criminal Procedure 1898', 'S. 161',
        'Examination of witnesses by police; recording of statements during investigation.'),
    Statute('Code of Criminal Procedure 1898', 'S. 154',
        'Information in cognizable cases — the basis of the First Information Report (FIR).'),
    Statute('Punjab Forensic Science Agency Act 2007', '—',
        'Governs the chain of custody and admissibility of forensic evidence.'),
  ],
  evidence: [
    Evidence('Mobile CDR placing the accused\'s device within 2 km of the scene.', 'Documentary', 'Strong'),
    Evidence('PFSA forensic report — trace evidence linking accused to the scene.', 'Physical', 'Strong'),
    Evidence('Testimony of PW-3, who saw the accused in the vicinity.', 'Testimonial', 'Moderate'),
    Evidence('Documented 9-year property dispute establishing motive.', 'Documentary', 'Moderate'),
    Evidence('Accused\'s three contradictory statements under S. 161 CrPC.', 'Testimonial', 'Moderate'),
    Evidence('36-hour delay in FIR registration (defence point).', 'Documentary', 'Weak'),
  ],
  strategy: [
    'Focus on the lack of any direct eyewitness testimony — the entire case is circumstantial. (Ref: Ghulam Qadir v. State, PLD 2008 SC 66)',
    'Press the Naveed Asghar principle: circumstantial evidence must form a single, unbroken chain pointing only to the accused. (PLD 2021 SC 600)',
    'Attack the chain of custody of the forensic sample under the PFSA Act 2007 — not the science, the procedure.',
    'Exploit the 36-hour FIR delay, but be ready for the rebuttal that delay alone does not discredit the prosecution.',
  ],
  keyPrecedents: [
    'Ghulam Qadir v. State, PLD 2008 SC 66',
    'Naveed Asghar v. State, PLD 2021 SC 600',
    'Tariq Mehmood v. State, PLD 2017 Lahore 412',
    'Muhammad Akram v. State, 2019 SCMR 2014',
    'Muhammad Akhtar v. State, 2021 SCMR 1834',
  ],
  witness: Witness(
    id: 'forensic',
    img: 'assets/img/wit-forensic.png',
    name: 'Dr. Sohail Raza',
    role: 'Analyst, Punjab Forensic Science Agency',
    nameUr: 'ڈاکٹر سہیل رضا',
    roleUr: 'تجزیہ کار، پنجاب فرانزک سائنس ایجنسی',
    forSide: 'prosecution',
    brief:
        'Dr. Raza authored the PFSA report linking trace evidence to the accused. He is professional and confident in his science, but the sample was logged into the PFSA system roughly 18 hours after collection — a gap in the chain of custody he will concede only under precise questioning. He defends his methodology firmly and dislikes vague or compound questions.',
  ),
);

const List<RoundDef> kRounds = [
  RoundDef(1, 'Opening Statements', 'ابتدائی بیانات', 'opening'),
  RoundDef(2, 'Substantive Arguments', 'بنیادی دلائل', 'substantive'),
  RoundDef(3, 'Arguments & Judicial Probing', 'دلائل و عدالتی استفسار', 'probing'),
  RoundDef(4, 'Witness Examination', 'گواہ کی جانچ', 'cross'),
  RoundDef(5, 'Closing Statements', 'اختتامی بیانات', 'closing'),
];

const List<String> kChips = [
  'My Lord, the defence submits…',
  'The prosecution\'s case is built on sand…',
  'I humbly submit that the burden of proof…',
  'I refer the Court to Ghulam Qadir v. State…',
  'My Lord, with respect, the chain of evidence is broken.',
  'The forensic chain of custody is fatally flawed.',
];

const List<String> kWitnessChips = [
  'Dr. Raza, when exactly was the sample logged into PFSA custody?',
  'Isn\'t it correct the sample sat un-logged for several hours?',
  'Can you rule out contamination during that gap?',
  'Who had access to the sample before it reached your lab?',
  'No further questions, My Lord.',
];
