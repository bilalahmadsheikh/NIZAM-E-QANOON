/// D-465: where each reader starts (client domain: pure). One person has lost a job, another is revising for an exam, a third
/// has a bail hearing at nine: the home page offers each of them their own beginnings, in the order people bring them
/// (docs/DEMAND-RESEARCH.md §1). A starting point holds questions to ask, papers this app can make, laws to open and judgments to
/// look for. Only a question may name a section, as a person asking it would; no label does, and nothing here says what the
/// law is (INV-1): that is for the answer, the record and the source.
library;

import 'reading_mode.dart';

/// Who can be called, with the page that says so and the day it was read.
class HelpLine {
  final String number, name, says, source;
  const HelpLine(this.number, this.name, this.says, this.source);
  static const checkedOn = '2 January 2027';
}

class StartingPoint {
  final String id, title, line, icon;
  final List<String> questions;
  /// template id -> its name on the button
  final Map<String, String> papers;
  /// what the button says -> what the library looks for
  final Map<String, String> laws;
  final List<String> judgments;
  final List<HelpLine> help;
  final bool courtroom;
  /// the time limit this trouble most often turns on: a situation of the time-limits page, '' for the whole page, null for none
  final String? limit;
  /// the court or office it goes to: a trouble of the where-to-go page, '' for the whole page, null for none
  final String? where;
  /// how such a case goes, stage by stage (D-495): 'criminal' or 'civil'
  final String? course;
  const StartingPoint(this.id, this.title, this.line, this.icon,
      {required this.questions, this.papers = const {}, this.laws = const {}, this.judgments = const [], this.help = const [], this.courtroom = false, this.limit, this.where, this.course});
}

const emergencyLine = HelpLine('15', 'Police emergency', 'If someone is in danger now.', 'https://punjabpolice.gov.pk/cms');
const _police = HelpLine('1787', 'Punjab Police complaint centre', 'When a police station in Punjab does not act.', 'https://punjabpolice.gov.pk/cms');
const _court = HelpLine('1818', 'Supreme Court Legal Call Centre', 'Free legal guidance, and help in applying for legal aid.',
    'https://app.com.pk/national/1818-sc-inaugurates-call-center-for-legal-aid-and-advice');
const _slacc = HelpLine('0800-70806', 'Sindh Legal Advisory Call Centre', 'Free legal advice by phone from enrolled advocates, day and night.',
    'https://www.las.org.pk/accesstojustice/');
const _women = HelpLine('1043', 'Punjab Women\'s Helpline', 'Women answer, day and night: violence, harassment, inheritance, work. Legal advisors are on the team.',
    'https://pcsw.punjab.gov.pk/node/61');
const _cyber = HelpLine('1799', 'Cybercrime helpline (NCCIA)', 'Report blackmail, a fake account, a hacked account or online fraud.',
    'https://pid.gov.pk/site/press_detail/29307');
const _drf = HelpLine('0800-39393', 'Digital Rights Foundation', 'Support for online harassment, Monday to Friday, 9 to 5.',
    'https://digitalrightsfoundation.pk/what-is-a-helpline-and-when-you-should-call-one/');
const _mohtasib = HelpLine('1055', 'Wafaqi Mohtasib', 'Complaints against federal departments. No fee, no lawyer needed.', 'https://mohtasib.gov.pk/');

const _everyday = [
  StartingPoint('family', 'Marriage, divorce and children', 'Khula, maintenance, dower, custody', 'family',
      where: 'family', questions: ['How can a wife get khula?', 'My husband does not pay any maintenance. What can I do?', 'Who keeps the children after a divorce?'],
      papers: {'maintenance-application': 'Application for maintenance', 'khula-suit': 'Suit for khula', 'marriage-affidavit': 'Marriage affidavit'},
      laws: {'Muslim Family Laws Ordinance 1961': 'Muslim Family Laws Ordinance', 'Family Courts Act 1964': 'Family Courts Act'},
      help: [_women, _court, _slacc]),
  StartingPoint('inheritance', 'Inheritance and shared property', 'Shares, succession papers, dividing a house', 'house',
      where: 'succession', questions: ['My father has died. How do we get a succession certificate?', 'My brothers refuse to give me my share of the house. What can I do?',
                  'How can a jointly owned house be divided?'],
      papers: {'heirs-authorisation': 'Heirs\' authorisation', 'partition-notice': 'Notice to divide a property', 'heirship-affidavit': 'Heirship affidavit'},
      laws: {'Succession certificate laws, by province': 'Letters of Administration and Succession Certificates Act',
             'Punjab partition Act 2012': 'Partition of Immovable Property Act', 'Enforcement of Women\'s Property Rights': 'Women\'s Property Rights'},
      help: [_women, _court, _slacc]),
  StartingPoint('police', 'Police, an FIR or an arrest', 'Report a crime, a refused FIR, bail', 'police',
      where: 'fir', course: 'criminal', questions: ['The police refuse to register my FIR. What can I do?', 'My brother has been arrested. How can he get bail?', 'Can the police arrest without a warrant?'],
      papers: {'fir-application': 'Application for an FIR', 'justice-of-peace-application': 'Application when the FIR is refused',
               'bail-after-arrest': 'Bail after arrest', 'bail-before-arrest': 'Bail before arrest'},
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure', 'Pakistan Penal Code': 'Pakistan Penal Code'},
      help: [emergencyLine, _police, _court]),
  StartingPoint('work', 'Work and wages', 'Unpaid salary, dismissal, an injury at work', 'work',
      where: 'wages', questions: ['My employer has not paid my salary for three months. What can I do?', 'Can I be dismissed without notice?', 'I was hurt by a machine at work. Must my employer pay me?', 'What is a worker paid for overtime?'],
      papers: {'unpaid-wages-claim': 'Claim for unpaid wages', 'income-affidavit': 'Income affidavit'}, limit: 'wages',
      laws: {'Payment of Wages Act 1936': 'Payment of Wages Act', 'Punjab Labour Code': 'Labour Code'},
      help: [_court, _slacc]),
  StartingPoint('rent', 'Renting a home or a shop', 'Agreement, deposit, notice to leave', 'home',
      where: 'rent', questions: ['Can my landlord evict me without notice?', 'My landlord will not return my security deposit. What can I do?', 'Must a rent agreement be registered?'],
      papers: {'tenancy-agreement': 'Tenancy agreement'}, limit: 'rent_appeal',
      laws: {'Punjab Rented Premises Act 2009': 'Punjab Rented Premises Act', 'Sindh Rented Premises Ordinance 1979': 'Sindh Rented Premises Ordinance'},
      help: [_court, _slacc]),
  StartingPoint('online', 'Online blackmail or fraud', 'Pictures, threats, fake or hacked accounts', 'online',
      where: 'online', questions: ['Someone is blackmailing me with my pictures. What can I do?', 'Someone has made a fake account with my name. Is it a crime?', 'What is the punishment for cyber stalking?'],
      papers: {'cybercrime-complaint': 'Complaint to the NCCIA'},
      laws: {'Prevention of Electronic Crimes Act 2016': 'Prevention of Electronic Crimes Act'},
      help: [_cyber, _drf, _women]),
  StartingPoint('violence', 'Violence or threats at home', 'Protection, and who to call', 'shield',
      where: 'violence', questions: ['My husband beats me. What protection does the law give?', 'What is the punishment for acid throwing?', 'Can a woman stay in the house after violence by her husband?'],
      papers: {'fir-application': 'Application for an FIR', 'khula-suit': 'Suit for khula'},
      laws: {'Punjab Protection of Women against Violence Act 2016': 'Protection of Women against Violence Act'},
      help: [emergencyLine, _women, _court]),
  StartingPoint('money', 'A bounced cheque or money owed', 'Notice, recovery, the criminal law', 'money',
      where: 'money', course: 'civil', questions: ['A cheque given to me has bounced. What can I do?', 'How long do I have to sue for a loan?', 'Is a bounced cheque a crime?'],
      papers: {'dishonoured-cheque-notice': 'Notice of a dishonoured cheque', 'civil-suit-legal-notice': 'Legal notice for money owed'}, limit: 'money_lent',
      laws: {'Negotiable Instruments Act 1881': 'Negotiable Instruments Act', 'Limitation Act 1908': 'Limitation Act'},
      help: [_court, _slacc]),
  StartingPoint('offices', 'Bills and government offices', 'A wrong bill, a delayed file, records', 'offices',
      where: '', questions: ['My electricity bill is wrong and the office does not correct it. What can I do?', 'How do I ask a government office for information?',
                  'How do I complain to the Wafaqi Mohtasib?'],
      papers: {'mohtasib-complaint': 'Complaint to the Wafaqi Mohtasib', 'punjab-ombudsman-complaint': 'Complaint to the Punjab Ombudsman',
               'information-request-federal': 'Information request: federal', 'information-request-punjab': 'Information request: Punjab',
               'affidavit-for-cnic-loss': 'Affidavit for a lost CNIC'},
      laws: {'Right of Access to Information Act 2017': 'Right of Access to Information Act', 'Wafaqi Mohtasib Order 1983': 'Wafaqi Mohtasib'},
      help: [_mohtasib]),
  StartingPoint('consumer', 'Something I bought', 'Faulty goods, poor service, refunds', 'cart',
      where: 'consumer', questions: ['A shop sold me a faulty phone and refuses a refund. What can I do?', 'How do I go to a consumer court?', 'How many days do I have to file a consumer claim?'],
      papers: {'consumer-complaint': 'Consumer complaint'}, limit: 'consumer',
      laws: {'Punjab Consumer Protection Act 2005': 'Consumer Protection Act'},
      help: [_court, _slacc]),
];

const _student = [
  StartingPoint('constitution', 'The Constitution', 'Fundamental rights, writs, the federation', 'book',
      questions: ['What are the fundamental rights in the Constitution?', 'What can a High Court order under Article 199?', 'How can the Constitution be amended?'],
      laws: {'Constitution of Pakistan': 'Constitution of the Islamic Republic of Pakistan'},
      judgments: ['Article 199 alternate remedy', 'Article 10-A fair trial']),
  StartingPoint('crimes', 'Criminal law', 'Offences, intention, exceptions', 'gavel',
      questions: ['What is the difference between qatl-i-amd and qatl shibh-i-amd?', 'When does the right of private defence extend to causing death?', 'What is criminal breach of trust?'],
      laws: {'Pakistan Penal Code': 'Pakistan Penal Code'}, judgments: ['common intention section 34', 'private defence'], courtroom: true),
  StartingPoint('criminal-procedure', 'Criminal procedure', 'FIR to judgment, step by step', 'steps',
      course: 'criminal', questions: ['What happens after an FIR is registered?', 'When may bail be granted in a non-bailable offence?', 'What is the procedure for framing a charge?'],
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['further inquiry bail', 'delay in FIR'], courtroom: true),
  StartingPoint('evidence', 'Evidence', 'Confession, witnesses, documents', 'search',
      questions: ['When is a confession to the police admissible?', 'What questions may be asked in cross-examination?', 'What is a leading question?'],
      laws: {'Qanun-e-Shahadat Order 1984': 'Qanun-e-Shahadat'}, judgments: ['dying declaration', 'identification parade'], courtroom: true),
  StartingPoint('civil-procedure', 'Civil procedure', 'Plaint, res judicata, injunctions', 'balance',
      course: 'civil', questions: ['What is res judicata?', 'When is a plaint rejected?', 'When may a court grant a temporary injunction?'],
      laws: {'Code of Civil Procedure 1908': 'Code of Civil Procedure'}, judgments: ['rejection of plaint Order VII Rule 11', 'temporary injunction balance of convenience']),
  StartingPoint('contract', 'Contract and property', 'Offer, consideration, transfer, gift', 'paper',
      questions: ['When is an agreement a contract?', 'When is consent not free?', 'What makes a gift of property valid?'],
      laws: {'Contract Act 1872': 'Contract Act', 'Transfer of Property Act 1882': 'Transfer of Property Act'}, judgments: ['specific performance readiness and willingness']),
  StartingPoint('family-law', 'Family law', 'Marriage, dissolution, succession', 'family',
      questions: ['What are the grounds for dissolution of a Muslim marriage?', 'What must be done before a second marriage?', 'What matters may a Family Court decide?'],
      laws: {'Dissolution of Muslim Marriages Act 1939': 'Dissolution of Muslim Marriages Act', 'Muslim Family Laws Ordinance 1961': 'Muslim Family Laws Ordinance'},
      judgments: ['khula dower return', 'custody welfare of the minor']),
];

const _lawyer = [
  StartingPoint('bail', 'Bail', 'Grounds, statutory delay, the drafts', 'gavel',
      where: 'arrested', questions: ['When does delay in trial give a right to bail under section 497 CrPC?', 'What are the conditions for pre-arrest bail?', 'When may bail already granted be cancelled?'],
      papers: {'bail-after-arrest': 'Bail after arrest', 'bail-before-arrest': 'Bail before arrest', 'vakalatnama': 'Vakalatnama'},
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['bail further inquiry', 'pre-arrest bail mala fide', 'cancellation of bail'], courtroom: true),
  StartingPoint('fir', 'FIR and the Justice of the Peace', 'Refusal, quashing, private complaint', 'police',
      where: 'fir', questions: ['What may a Justice of the Peace direct under section 22-A(6) CrPC?', 'When can an FIR be quashed?', 'What is the procedure on a private complaint?'],
      papers: {'justice-of-peace-application': 'Petition to the Justice of the Peace', 'fir-application': 'Application for an FIR'},
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['quashing of FIR section 561-A', 'Justice of Peace second FIR']),
  StartingPoint('suits', 'Civil suits', 'Limitation, injunction, rejection of plaint', 'balance',
      where: '', course: 'civil', questions: ['What is the limitation period for a suit for specific performance?', 'On what grounds is a plaint rejected under Order VII Rule 11 CPC?', 'What must be shown for a temporary injunction?'],
      papers: {'civil-suit-legal-notice': 'Legal notice before suit', 'vakalatnama': 'Vakalatnama', 'special-power-of-attorney': 'Special power of attorney'}, limit: '',
      laws: {'Code of Civil Procedure 1908': 'Code of Civil Procedure', 'Limitation Act 1908': 'Limitation Act', 'Specific Relief Act 1877': 'Specific Relief Act'},
      judgments: ['specific performance time essence', 'temporary injunction prima facie case', 'condonation of delay']),
  StartingPoint('family-practice', 'Family cases', 'Khula, dower, maintenance, custody', 'family',
      where: 'family', questions: ['What may a Family Court order as to dower on khula?', 'How is interim maintenance fixed by a Family Court?', 'Where may a suit for dissolution of marriage be filed?'],
      papers: {'khula-suit': 'Suit with khula', 'maintenance-application': 'Maintenance before the Chairman'},
      laws: {'Family Courts Act 1964': 'Family Courts Act'}, judgments: ['khula dower return', 'maintenance of minor financial status of father', 'custody welfare of the minor']),
  StartingPoint('rent-practice', 'Rent and ejectment', 'Default, personal need, tribunal procedure', 'home',
      where: 'rent', questions: ['What are the grounds for eviction under the Punjab Rented Premises Act?', 'When is leave to contest granted in an eviction case?', 'What follows when a tenancy agreement is not registered with the Rent Registrar?'],
      papers: {'tenancy-agreement': 'Tenancy agreement'}, limit: 'rent_appeal',
      laws: {'Punjab Rented Premises Act 2009': 'Punjab Rented Premises Act'}, judgments: ['personal bona fide need landlord', 'default in payment of rent tender']),
  StartingPoint('cheques', 'Cheques and recovery', 'Notice, the criminal case, summary suits', 'money',
      where: 'money', questions: ['What must be proved under section 489-F PPC?', 'When may a summary suit be filed on a cheque?', 'When must notice of dishonour be given?'],
      papers: {'dishonoured-cheque-notice': 'Notice of dishonour'}, limit: 'cheque',
      laws: {'Negotiable Instruments Act 1881': 'Negotiable Instruments Act'}, judgments: ['489-F bail', 'Order XXXVII leave to defend']),
  StartingPoint('writs', 'Writs and service', 'Constitutional petitions, service appeals', 'book',
      where: 'writ', questions: ['When does an alternate remedy bar a writ petition?', 'Who may appeal to the Service Tribunal and within what time?', 'Who is an aggrieved person under Article 199?'],
      papers: {'constitutional-rights-petition': 'Constitutional petition'}, limit: 'civil_servant',
      laws: {'Constitution of Pakistan': 'Constitution of the Islamic Republic of Pakistan', 'Service Tribunals Act 1973': 'Service Tribunals Act'},
      judgments: ['alternate remedy writ', 'service tribunal jurisdiction terms and conditions', 'laches writ petition']),
];

const _judge = [
  StartingPoint('bail-orders', 'Bail orders', 'What is weighed, and what is recorded', 'gavel',
      questions: ['What must a court record when it grants bail under section 497 CrPC?', 'Who is released on bail whatever the offence, and on what condition?', 'When may bail be cancelled?'],
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['bail tentative assessment', 'cancellation of bail grounds', 'statutory delay hardened desperate criminal'], courtroom: true),
  StartingPoint('remand', 'Arrest, remand and charge', 'The first hearings of a case', 'steps',
      course: 'criminal', questions: ['For how long may an accused be remanded to police custody?', 'What does a court do before it frames a charge?', 'What follows if an accused pleads guilty?'],
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['physical remand reasons', 'defective charge prejudice']),
  StartingPoint('trial', 'Evidence and the judgment', 'Objections, the accused\'s examination, what a judgment holds', 'search',
      questions: ['What must a criminal judgment contain?', 'What questions must be put to the accused under section 342 CrPC?', 'When may a court disallow a question to a witness?'],
      laws: {'Qanun-e-Shahadat Order 1984': 'Qanun-e-Shahadat', 'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'},
      judgments: ['section 342 incriminating evidence not put', 'benefit of doubt', 'related witness corroboration'], courtroom: true),
  StartingPoint('interim', 'Injunctions and interim orders', 'Grant, conditions, duration', 'balance',
      questions: ['When may a court grant a temporary injunction?', 'For how long does a temporary injunction last under the Code of Civil Procedure?', 'What follows when an injunction is disobeyed?'],
      laws: {'Code of Civil Procedure 1908': 'Code of Civil Procedure', 'Specific Relief Act 1877': 'Specific Relief Act'},
      judgments: ['temporary injunction irreparable loss', 'disobedience of injunction Order XXXIX Rule 2']),
  StartingPoint('family-bench', 'The Family Court', 'Reconciliation, khula, interim maintenance', 'family',
      questions: ['What does a Family Court do if reconciliation fails in a suit for dissolution?', 'What may a Family Court order on the first appearance in a maintenance suit?', 'Does the Code of Civil Procedure apply to a Family Court?'],
      laws: {'Family Courts Act 1964': 'Family Courts Act'}, judgments: ['family court procedure Qanun-e-Shahadat not applicable', 'custody welfare of the minor']),
  StartingPoint('peace', 'The Justice of the Peace', 'Petitions against the police', 'police',
      questions: ['What may an ex-officio Justice of the Peace direct under section 22-A(6) CrPC?', 'Who is an ex-officio Justice of the Peace?', 'What are the duties of a Justice of the Peace?'],
      laws: {'Code of Criminal Procedure 1898': 'Code of Criminal Procedure'}, judgments: ['Justice of Peace section 22-A quasi-judicial']),
];

List<StartingPoint> startingPoints(ReadingMode mode) => switch (mode) {
      ReadingMode.everyday => _everyday,
      ReadingMode.student => _student,
      ReadingMode.lawyer => _lawyer,
      ReadingMode.judge => _judge,
    };

/// The heading over them, in each reader's own terms.
String startingHeading(ReadingMode mode) => switch (mode) {
      ReadingMode.everyday => 'What has happened?',
      ReadingMode.student => 'What are you studying?',
      ReadingMode.lawyer => 'What is on your desk?',
      ReadingMode.judge => 'What is before you?',
    };

/// A question of the kind this reader asks, short enough for a phone's question box.
String exampleQuestion(ReadingMode mode) => switch (mode) {
      ReadingMode.everyday => 'Can my landlord evict me?',
      ReadingMode.student => 'What is res judicata?',
      ReadingMode.lawyer => 'When is a plaint rejected?',
      ReadingMode.judge => 'When may bail be cancelled?',
    };

/// What the Ask page offers a reader to tap: the first question of each of their first starting points.
List<String> examplesFor(ReadingMode mode, [int count = 4]) => [for (final s in startingPoints(mode).take(count)) s.questions.first];

/// What the Judgments page offers a reader to search: the searches their starting points name.
List<String> judgmentsFor(ReadingMode mode, [int count = 8]) {
  final named = {for (final s in startingPoints(mode)) ...s.judgments}.take(count).toList();
  return named.isNotEmpty ? named : const ['khula', 'eviction of a tenant', 'bail', 'a daughter\'s share in inheritance', 'custody of a child', 'unpaid wages'];
}

StartingPoint? startingPoint(String id) {
  for (final m in ReadingMode.values) {
    for (final s in startingPoints(m)) {
      if (s.id == id) return s;
    }
  }
  return null;
}
