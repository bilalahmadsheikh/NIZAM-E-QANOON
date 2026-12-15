"""D-367: a reader who asks for Urdu gets the same verified answer, each claim and question explained in Urdu and
checked against its English before it is shown (docs/13 §9.1, docs/05 §12.2, docs/08 §6.1).

The writer's own prompt is unchanged by the language (it writes the English payload, as trained). The Urdu is one more
call on the base model, and every text faces parity(): a lost or added number, unit, negation, duty, permission,
exception, "only" or condition, advice to the reader, an INV-1 breach, or English left in English withholds that one
text; its claim is then shown in its verified English. A model that is down is the writer down (D-364)."""
from __future__ import annotations

import json
import uuid

import pytest

from nizam.generation import t4, urdu
from nizam.generation.contracts import GenerationFailure, GenerationRequest, ProviderCompletion, ProviderFailure
from nizam.generation.generate import generate
from nizam.generation.prompt import compile_prompt
from nizam.generation.providers.fake import ScriptedProvider

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d, _verify  # noqa: E402

GOOD_UR = {"B1.C1": "جو شخص کوئی رشوت قبول کرے اسے سزا دی جائے گی۔",
           "B2.C2": "جو شخص کوئی رشوت قبول کرے اسے جرمانے کی سزا دی جائے گی۔",
           "B3.C3": "ایک عدالت نے قرار دیا ہے کہ جب ادائیگی انعام کے طور پر قبول کر لی جائے تو جرم مکمل ہو جاتا ہے۔",
           "F1": "ادائیگی کس نے وصول کی: کسی سرکاری افسر نے یا کسی ووٹر نے؟"}


def _reply(over=None, ids=("B1.C1", "B2.C2", "F1")):
    """the Urdu step's reply for the answer's ids (with T2 off, generate() keeps the interpretation claim B3.C3)"""
    m = dict(GOOD_UR, **(over or {}))
    return json.dumps({"items": [{"id": k, "ur": m[k]} for k in ids]}, ensure_ascii=False)


ALL = ("B1.C1", "B2.C2", "B3.C3", "F1")


def _answer():
    ans, _ = _verify(_d())
    assert isinstance(ans, t4.VerifiedAnswer)
    return ans


# ------------------------------------------------------------------------------------------------ parity, one marker each

@pytest.mark.parametrize("en,ur", [
    ("The punishment may extend to three years' imprisonment, or a fine, or both.",
     "سزا 3 سال تک قید، یا جرمانہ، یا دونوں ہو سکتی ہے۔"),
    ("The tenant must pay the rent within fifteen days.", "کرایہ دار 15 دن کے اندر کرایہ ادا کرے گا۔"),
    ("The court may grant bail.", "عدالت ضمانت دے سکتی ہے۔"),
    ("No suit shall be filed unless notice is given.", "جب تک نوٹس نہ دیا جائے کوئی مقدمہ دائر نہیں کیا جائے گا۔"),
    ("A marriage without consent is void.", "رضامندی کے بغیر نکاح باطل ہے۔"),
    ("A fine of five thousand rupees may be imposed.", "پانچ ہزار روپے جرمانہ عائد کیا جا سکتا ہے۔"),
    ("The fine may extend to Rs. 500,000.", "جرمانہ 5 لاکھ روپے تک ہو سکتا ہے۔"),
    ("The appeal shall be filed within thirty days.", "اپیل ۳۰ دن کے اندر دائر کی جائے گی۔"),
    ("The court may not only fine but also imprison.", "عدالت نہ صرف جرمانہ بلکہ قید بھی کر سکتی ہے۔"),
    ("If the tenant fails to pay rent, the landlord may apply for eviction.",
     "اگر کرایہ دار کرایہ ادا نہ کرے تو مالک مکان بے دخلی کی درخواست دے سکتا ہے۔"),
    ("The appeal lies only to the High Court.", "اپیل صرف High Court میں ہو سکتی ہے۔"),
    ("Every person may appeal, except a minor.", "نابالغ کے سوائے ہر شخص اپیل کر سکتا ہے۔"),
    ("Half of the property goes to the widow.", "جائیداد کا نصف حصہ بیوہ کو ملتا ہے۔"),
])
def test_a_faithful_urdu_text_passes(en, ur):
    assert urdu.parity(en, ur) is None


@pytest.mark.parametrize("en,ur,why", [
    ("The punishment may extend to three years' imprisonment.", "سزا 5 سال تک قید ہو سکتی ہے۔", "number_missing"),
    ("The court may grant bail.", "عدالت 7 دن میں ضمانت دے سکتی ہے۔", "number_added"),
    ("The period is three months.", "اس کی مدت 3 سال ہے۔", "unit_changed"),
    ("The tenant must pay the rent within fifteen days.", "کرایہ دار 15 دن کے اندر کرایہ ادا کر سکتا ہے۔", "duty_lost"),
    ("The court may grant bail.", "عدالت پر ضمانت دینا لازم ہے۔", "duty_added"),
    ("The court may grant bail.", "عدالت ضمانت دے گی۔", "permission_lost"),
    ("A police officer shall not arrest a woman at night.", "پولیس افسر رات کو کسی عورت کو گرفتار کرے گا۔",
     "negation_lost"),
    ("The landlord may evict the tenant.", "مالک مکان کرایہ دار کو بے دخل نہیں کر سکتا۔", "negation_added"),
    ("A marriage without consent is void.", "رضامندی کے بغیر نکاح ہو جاتا ہے۔", "invalidity_lost"),
    ("Every person may appeal, except a minor.", "ہر شخص اپیل کر سکتا ہے۔", "exception_lost"),
    ("Every person may appeal.", "نابالغ کے سوائے ہر شخص اپیل کر سکتا ہے۔", "exception_added"),
    ("The appeal lies only to the High Court.", "اپیل High Court میں ہو سکتی ہے۔", "only_lost"),
    ("The appeal lies to the High Court.", "اپیل صرف High Court میں ہو سکتی ہے۔", "only_added"),
    ("If the rent is unpaid, the landlord may apply to the Rent Controller.",
     "مالک مکان Rent Controller کو درخواست دے سکتا ہے۔", "condition_lost"),
    ("The tenant may apply to the Rent Controller.", "آپ کو Rent Controller کو درخواست دینی چاہیے۔", "advice"),
    ("Murder is punishable with death.", "دفعہ 302 کے تحت قتل کی سزا موت ہے۔", "inv1"),
    ("The court may grant bail.", "The court may grant bail.", "not_urdu"),
])
def test_each_change_of_legal_force_withholds_the_urdu(en, ur, why):
    got = urdu.parity(en, ur)
    assert got is not None and got.startswith(why), got


# ------------------------------------------------------------- bilingual/2 (D-377): urdu1's refusals, read pair by pair
# each faithful pair below was withheld by bilingual/1; each is the writer's own Urdu from the urdu1 run

@pytest.mark.parametrize("en,ur", [
    # a prohibition is a negated duty, and the Urdu negation carries it
    ("No person shall give or accept, or agree to give or accept, dowry, bridal gifts or presents above that limit.",
     "کوئی شخص اس حد سے زیادہ دہج، دولہے کے تحفے یا عطیات نہ دے، نہ لے، اور نہ دینے یا لینے پر رضامند ہو۔"),
    ("Under the Payment of Wages Act, no wage period shall exceed one month.",
     "Payment of Wages Act کے مطابق، کوئی بھی اجرت کا دور 1 مہینے سے زیادہ نہیں ہو سکتا۔"),
    # a noun is no duty; "ذمہ داریاں" and "چاہیے" carry one
    ("A ground is that the husband has failed to perform his marital obligations without reasonable cause for a period "
     "of three years.",
     "ایک وجہ یہ ہے کہ شوہر نے بغیر کسی معقول وجہ کے 3 سال کے عرصے تک اپنی ازدواجی ذمہ داریاں ادا کرنے میں ناکام رہا ہے۔"),
    ("Both parties must enter into the marriage contract with their free and full consent.",
     "دونوں فریقین کو نکاح کا معاہدہ اپنی آزادانہ اور مکمل رضامندی سے کرنا چاہیے۔"),
    ("It is the obligation of the Government under the Sindh law to provide free education to every child.",
     "سندھ کے قانون کے مطابق حکومت پر لازم ہے کہ ہر بچے کو مفت تعلیم فراہم کرے۔"),
    # "not less than" is "کم از کم"
    ("The punishment is rigorous imprisonment of not less than two years and up to three years.",
     "سزا کم از کم 2 سال اور زیادہ سے زیادہ 3 سال کی سخت قید ہے۔"),
    # "cannot ... except" said as "only"
    ("Under the Islamabad Rent Restriction Ordinance, a tenant cannot be evicted except in accordance with the "
     "eviction provisions of that Ordinance.",
     "قانون Islamabad Rent Restriction Ordinance کے مطابق کرایہ دار کو صرف اسی قانون کی نکالنے (eviction) کی دفعات کے"
     " مطابق ہی نکالا جا سکتا ہے، اس کے سوا کسی صورت میں نہیں۔"),
    # a prohibition said as a restraint
    ("The Federal Government may prohibit any person or class of persons from leaving Pakistan, even if they have "
     "valid travel documents.",
     "قانون کے مطابق وفاقی حکومت کسی شخص یا اشخاص کے کسی گروہ کو پاکستان سے باہر جانے سے روک سکتی ہے، چاہے ان کے پاس"
     " جائز سفری دستاویزات موجود ہوں۔"),
    # a law's title kept in English is a name: its words are no marker, its letters do not make the Urdu English
    ("The Punjab Prohibition of Interest on Private Loans Act applies to the whole of Punjab, which includes Lahore.",
     "Punjab Prohibition of Interest on Private Loans Act پورے پنجاب پر لاگو ہوتا ہے، جس میں لاہور بھی شامل ہے۔"),
    ("Was the arrest under the Anti-terrorism Act or the Prevention of Electronic Crimes Act?",
     "کیا گرفتاری Anti-terrorism Act کے تحت ہوئی تھی یا Prevention of Electronic Crimes Act کے تحت؟"),
    # "the evidence provided" sets no condition; "When did ...?" asks, it sets none
    ("The evidence provided does not include the criminal procedure for filing a criminal defamation case.",
     "دی گئی شہادت میں فوجداری بدنامی کا مقدمہ دائر کرنے کی فوجداری کارروائی شامل نہیں ہے۔"),
    ("When did you first learn of the cause of action for the complaint?",
     "آپ کو شکایت کی کارروائی کی وجہ (cause of action) سب سے پہلے کب معلوم ہوئی؟"),
    # "even if" is "چاہے"; "other than" is "کسی اور"; "subject to conditions" is "شرائط"
    ("A recognized consumers association can file a complaint even if the affected consumer is not a member of that "
     "association.",
     "قانون کے مطابق کوئی تسلیم شدہ صارفین کی تنظیم شکایت دائر کر سکتی ہے، چاہے متاثرہ صارف اُس تنظیم کا رکن نہ ہو۔"),
    ("The Arbitration Council may grant permission if it is satisfied the proposed marriage is necessary and just, "
     "subject to any conditions it deems fit.",
     "قانون کے مطابق Arbitration Council اجازت دے سکتی ہے اگر وہ اس پر مطمئن ہو کہ تجویز کردہ شادی ضروری اور منصفانہ ہے،"
     " اور وہ اپنی مرضی کی شرائط عائد کر سکتی ہے۔"),
    # "on the ground of" (بنا پر) and a gloss's own "نہ" add no negation; "due" is "واجب الادا"
    ("Moveable property means property of every description except immoveable property.",
     "قانون کے مطابق، منقولہ جائیداد سے مراد ہر قسم کی وہ جائیداد ہے جو غیر منقولہ جائیداد (یعنی وہ جو نقل نہ کی جا سکے،"
     " مثلاً زمین) کے سوا ہو۔"),
    ("The guarantor can be liable for the principal amount as well as any interest and charges that have become due.",
     "قانون کے مطابق ضمانت دینے والا (گارنٹر) اصل رقم کے ساتھ ساتھ جو سود اور فیس یا چارجز بھی واجب الادا ہو چکے ہیں"
     " ان کے لیے بھی ذمہ دار ہو سکتا ہے۔"),
    # "as may be prescribed" grants no permission
    ("The application shall be subject to the payment of the application fee as may be prescribed.",
     "درخواست مقررہ درخواستی فیس کی ادائیگی کے تابع ہوگی۔"),
    # a term the English has, the space before it left out
    ("The specific performance of any contract may, in the discretion of the court, be enforced.",
     "کسی بھی معاہدے کیspecific performance عدالت کے صوابدیدی اختیار سے لاگو کی جا سکتی ہے۔"),
    # an English word with a negative's sense said with an Urdu negation, one for one
    ("Unauthorised access to an information system is an offence.",
     "کسی معلوماتی نظام میں بغیر اجازت رسائی حاصل کرنا جرم ہے۔"),
    ("A party aggrieved by the order may appeal to the District Judge within thirty days.",
     "جو فریق حکم سے راضی نہیں ہے وہ 30 دنوں کے اندر District Judge کے پاس اپیل کر سکتا ہے۔"),
    ("Such statements are relevant whether or not the person was under expectation of death.",
     "ایسی باتیں متعلقہ ہوں گی چاہے اُس شخص کو موت کا اندیشہ ہو یا نہ ہو۔"),
    ("Corporal punishment means any punishment intended to cause pain, however light.",
     "جسمانی سزا سے مراد وہ سزا ہے جس کا مقصد تکلیف پہنچانا ہو، چاہے وہ کتنی ہی ہلکی کیوں نہ ہو۔"),
    ("If the minor is old enough to form an intelligent preference, the Court may consider that preference.",
     "اگر نابالغ اتنا بڑا ہو کہ سمجھ بوجھ سے اپنی پسند بنا سکے، تو عدالت اُس پسند پر غور کر سکتی ہے۔"),
    ("Before investigation is authorised, the person may offer to return the assets.",
     "جب تک تفتیش کی اجازت نہیں ہوئی، وہ شخص جائیداد واپس کرنے کی پیشکش کر سکتا ہے۔"),
    # a requirement in the Urdu subjunctive or as "has to"; a liability or a right, not a duty
    ("Anyone who wants to recruit a person to emigrate shall apply for a licence.",
     "کوئی بھی شخص جو کسی کو ہجرت کے لیے بھرتی کرنا چاہے، وہ لائسنس کے لیے درخواست دے۔"),
    ("A Magistrate taking cognizance of an offence on a complaint shall at once examine the complainant on oath.",
     "ایک مجسٹریٹ جب کسی شکایت پر جرم کی کارروائی شروع کرے تو اسے فوراً شکایت کنندہ کو حلف پر جانچنا ہے۔"),
    ("Whoever forges a document for emigration shall be punishable with imprisonment up to fourteen years.",
     "جو شخص ہجرت سے متعلق کوئی دستاویز جعلی بناتا ہے، اس کو 14 سال تک قید کی سزا ہو سکتی ہے۔"),
    ("Each party shall be entitled to cross-examine the witnesses against him.",
     "ہر فریق یہ حق رکھتا ہے کہ وہ اس کے خلاف گواہی دینے والوں سے جرح (cross-examination) کرے۔"),
    # numbers as Urdu writes them: "ملین", "ایک ہزار پانچ سو", "تیس ہزار 630", "صفر", ordinals, "twice"
    ("The punishment is imprisonment up to ten years and a fine up to one million rupees.",
     "سزا دس سال تک کی قید اور ایک ملین روپے تک جرمانہ ہے۔"),
    ("The offence is punishable by a fine which may extend up to one thousand five hundred rupees.",
     "اس جرم کی سزا جرمانہ ہے جو ایک ہزار پانچ سو روپے تک ہو سکتا ہے۔"),
    ("The value shall not be less than the value of thirty thousand six hundred and thirty grams of silver.",
     "یہ قیمت تیس ہزار 630 گرام چاندی کی قیمت سے کم نہیں ہو گی۔"),
    ("Exported goods are charged at zero per cent.", "برآمد شدہ اشیاء پر صفر فیصد ٹیکس لگتا ہے۔"),
    ("Every child has a right to free education from class one to class ten.",
     "ہر بچے کو پہلی جماعت سے دسویں جماعت تک مفت تعلیم کا حق ہے۔"),
    ("A person attains majority at the beginning of the twenty-first anniversary of that day.",
     "شخص کو اُس دن کی اکیسویں سالگرہ کے آغاز پر سنِ بلوغ حاصل ہوتا ہے۔"),
    ("An adult means a person who has completed his seventeenth year.",
     "بالغ سے مراد وہ شخص ہے جس نے اپنا 17واں سال مکمل کر لیا ہو۔"),
    ("The return is due on or before the thirty-first day of December.", "واپسی 31 دسمبر تک جمع کرانا لازم ہے۔"),
    ("The vacancies are treated as non-reserved after the post has been advertised twice.",
     "عہدے کا اعلان 2 بار کرنے کے بعد خالی نشستوں کو غیر محفوظ سمجھا جائے گا۔"),
])
def test_bilingual_2_passes_what_bilingual_1_withheld_in_error(en, ur):
    assert urdu.parity(en, ur) is None


@pytest.mark.parametrize("en,ur,why", [
    # the numbers urdu1 refused stay refused: forty-eight is not چوالیس (44), sixty is not چھپن (56)
    ("The landlord shall provide information about the tenant to the police within forty-eight hours of delivering "
     "possession.",
     "مکیرہ دینے والا قبضہ دینے کے چوالیس گھنٹوں کے اندر ٹیننٹ (کرایہ دار) کی معلومات پولیس کو فراہم کرے گا۔",
     "number_missing"),
    ("A senior citizen is defined as an elderly person who has attained sixty years of age or more.",
     "قانون کے مطابق بزرگ شہری سے مراد وہ بزرگ شخص ہے جس کی عمر چھپن سال یا اس سے زیادہ ہو۔", "number_missing"),
    # a word in a third script, a word broken between scripts, a place garbled into another word
    ("No money lender shall lend money or advance a loan to any person for the purpose of receiving interest.",
     "کوئی بھی ساہوکار کسی شخص کو سود حاصل کرنے کے لیے پیسے उधार نہیں دے سکتا یا قرض نہیں دے سکتا۔",
     "foreign_script"),
    ("The court shall issue summons to the defendant.", "عدالت defendant کو سمmons جاری کرے گی۔", "garbled"),
    ("The Act extends to the whole of the Province of Sindh, which includes Karachi.",
     "یہ قانون پورے صندلی صوبے پر لاگو ہوتا ہے، جس میں کراچی بھی شامل ہے۔", "place_lost"),
    # the bilingual/2 readings do not excuse a lost force
    ("No person shall give dowry above that limit.", "کوئی شخص اس حد سے زیادہ جہیز دے سکتا ہے۔", "negation_lost"),
    ("The punishment is imprisonment of not less than two years.", "سزا 2 سال سے کم قید ہے۔", "negation_lost"),
    ("A tenant cannot be evicted except by order of the Controller.", "کرایہ دار کو بے دخل کیا جا سکتا ہے۔",
     "negation_lost"),
    ("The tenant may apply to the Controller, subject to such conditions as may be prescribed.",
     "کرایہ دار Controller کو درخواست دے سکتا ہے۔", "exception_lost"),
    ("No court other than an Environmental Tribunal shall exercise jurisdiction over these matters.",
     "ان معاملات پر ماحولیاتی ٹریبونل کا اختیار ہو گا۔", "negation_lost"),
    ("The tenant may pay the rent that has become due.", "کرایہ دار پر لازم ہے کہ واجب الادا کرایہ ادا کرے۔",
     "permission_lost"),
    ("The court may grant bail.", "عدالت پر ضمانت دینا لازم ہے (یعنی عدالت کو ضمانت دینی ہوگی)۔", "duty_added"),
    # a negative-sense word excuses one Urdu negation, not two
    ("Unauthorised access to an information system is an offence.",
     "کسی معلوماتی نظام میں بغیر اجازت رسائی حاصل کرنا جرم نہیں ہے۔", "negation_added"),
    # "show cause why it should not be made": "کیوں نہ" here denies, and losing it loses the "not"
    ("The board shall give notice to show cause why the order should not be made.",
     "بورڈ نوٹس دے گا کہ حکم کیوں دیا جائے۔", "negation_lost"),
    # the subjunctive carries "shall" only where no "سکنا" makes it a permission
    ("Anyone who wants to recruit a person to emigrate shall apply for a licence.",
     "کوئی بھی شخص جو کسی کو ہجرت کے لیے بھرتی کرنا چاہے، وہ لائسنس کے لیے درخواست دے سکتا ہے۔", "duty_lost"),
    # "shall be punished" is a duty; only "punishable" and "liable" are liabilities
    ("Whoever forges a document shall be punished with imprisonment up to fourteen years.",
     "جو شخص کوئی دستاویز جعلی بناتا ہے، اس کو 14 سال تک قید کی سزا ہو سکتی ہے۔", "duty_lost"),
    # the number reader's new forms still catch a wrong number
    ("The Authority may impose a fine of up to one hundred thousand rupees.",
     "Authority ایک لاکھ 3 روپے تک جرمانہ عائد کر سکتی ہے۔", "number_missing"),
    ("The fine may extend to one million rupees.", "جرمانہ دس ملین روپے تک ہو سکتا ہے۔", "number_missing"),
    ("An adult means a person who has completed his seventeenth year.",
     "بالغ سے مراد وہ شخص ہے جس نے اپنا 18واں سال مکمل کر لیا ہو۔", "number_missing"),
    ("A person attains majority at the beginning of the twenty-first anniversary.",
     "شخص کو بیسویں سالگرہ کے آغاز پر سنِ بلوغ حاصل ہوتا ہے۔", "number_missing"),
    # "may extend to" is a ceiling only where the Urdu says "تک"
    ("The court may extend the period to thirty days.", "عدالت مدت 30 دن کر دیتی ہے۔", "permission_lost"),
    # an English word of the sentence left inside the Urdu
    ("The person shall be liable to a fine not exceeding one million rupees.",
     "اس پر ایک ملین روپے سے زیادہ نہ exceeding جرمانہ ہو گا۔", "garbled"),
])
def test_bilingual_2_still_withholds_a_change_of_force(en, ur, why):
    got = urdu.parity(en, ur)
    assert got is not None and got.startswith(why), got


def test_a_question_to_the_reader_stays_a_question():
    assert urdu.parity("Was the payment made in cash?", "کیا ادائیگی نقد کی گئی تھی؟", question=True) is None
    assert urdu.parity("Was the payment made in cash?", "ادائیگی نقد کی گئی تھی۔", question=True) == \
        "question_not_kept"


@pytest.mark.parametrize("text,want", [
    ("۳ سال", {(3.0, "year")}), ("پانچ ہزار روپے", {(5000.0, "money")}), ("10,000 روپے", {(10000.0, "money")}),
    ("ایک شخص", set()), ("نصف", {(0.5, "fraction")}), ("دو تہائی", {(0.6667, "fraction")}),
    ("50% حصہ", {(50.0, "percent")}), ("پانچ سو روپے", {(500.0, "money")}), ("2 لاکھ", {(200000.0, None)}),
])
def test_urdu_numbers_are_read_as_t1_reads_english(text, want):
    assert urdu.urdu_quantities(text) == want


# ------------------------------------------------------------------------------------------------ the call

def test_every_verified_claim_and_question_is_explained_and_checked():
    ans = _answer()
    p = ScriptedProvider(_reply())
    u = urdu.explain(ans, p, "citizen")
    assert u.failure is None and [i.verdict for i in u.items] == ["pass", "pass", "pass"]
    assert u.shown("B2.C2") == GOOD_UR["B2.C2"] and u.shown("F1") == GOOD_UR["F1"]
    req = p.seen[0]
    assert req.json_schema["properties"]["items"]["items"]["properties"]["id"]["enum"] == ["B1.C1", "B2.C2", "F1"]
    assert req.max_tokens == urdu.URDU_MAX_TOKENS and req.temperature == 0.0
    sent = req.messages[1]["content"]
    assert all(en in sent for _, en in urdu.sources(ans))          # the verified English, and nothing of the packet
    assert "Pakistan Penal Code" not in sent
    rec = u.record()
    assert rec["completion"]["text"] == _reply() and rec["check"] == urdu.BILINGUAL_VERSION


def test_a_text_that_fails_is_withheld_alone():
    u = urdu.explain(_answer(), ScriptedProvider(_reply({"B2.C2": "جو شخص رشوت قبول کرے اسے سزا نہیں دی جائے گی۔"})))
    assert [(i.id, i.verdict) for i in u.items] == [("B1.C1", "pass"), ("B2.C2", "reject"), ("F1", "pass")]
    assert u.shown("B2.C2") is None and u.items[1].reason.startswith("negation_added")


@pytest.mark.parametrize("reply,code", [
    ("not json", "SCHEMA_INVALID"),
    (json.dumps({"items": [{"id": "B1.C1", "ur": "ا"}, {"id": "B9.C9", "ur": "ب"}, {"id": "F1", "ur": "ج"}]}),
     "SCHEMA_INVALID"),
    (ProviderCompletion(text="{", finish="length", model="m"), "TRUNCATED"),
    (ProviderFailure("PROVIDER_UNAVAILABLE", "HTTP 502"), "PROVIDER_UNAVAILABLE"),
])
def test_an_unreadable_reply_withholds_every_text(reply, code):
    u = urdu.explain(_answer(), ScriptedProvider(reply))
    assert u.failure == code and all(i.verdict == "reject" and i.ur is None for i in u.items)


def _items(*pairs):
    return json.dumps({"items": [{"id": i, "ur": t} for i, t in pairs]}, ensure_ascii=False)


def test_bilingual_2_an_id_written_twice_withholds_that_id_alone():
    """D-378: urdu1 lost three whole answers (24 statements) to one repeated id each"""
    g = GOOD_UR
    # the same text twice is one item
    u = urdu.explain(_answer(), ScriptedProvider(_items(("B1.C1", g["B1.C1"]), ("B2.C2", g["B2.C2"]),
                                                        ("F1", g["F1"]), ("F1", g["F1"]))))
    assert u.failure is None and [i.verdict for i in u.items] == ["pass", "pass", "pass"]
    # one id, two texts: which is its own cannot be told; the item asked for at that place is not written
    u = urdu.explain(_answer(), ScriptedProvider(_items(("B1.C1", g["B1.C1"]), ("B1.C1", g["B2.C2"]),
                                                        ("F1", g["F1"]))))
    assert u.failure is None
    assert [(i.id, i.verdict, i.reason) for i in u.items] == [
        ("B1.C1", "reject", "id_repeated"), ("B2.C2", "reject", "not_written"), ("F1", "pass", None)]
    # with a repeated id, an item away from its own place may be a slipped label: refused, never matched by guess
    u = urdu.explain(_answer(), ScriptedProvider(_items(("B2.C2", g["B2.C2"]), ("B1.C1", g["B1.C1"]),
                                                        ("B1.C1", g["B2.C2"]), ("F1", g["F1"]))))
    assert [(i.id, i.reason) for i in u.items] == [
        ("B1.C1", "id_repeated"), ("B2.C2", "id_misplaced"), ("F1", "id_misplaced")]
    assert all(i.verdict == "reject" and u.shown(i.id) is None for i in u.items)
    # replay reads the recorded reply the same way
    rec = u.record()
    assert urdu.rejudge(rec) == [(i.id, i.verdict, i.reason) for i in u.items]


# ------------------------------------------------------------------------------------------------ in the pipeline

def _ur_req(anonymous=True):
    return GenerationRequest(request_id=f"ur-{uuid.uuid4().hex}", task="legal_answer", packet=_packet(),
                             language="ur", anonymous=anonymous)


def test_the_writer_sees_the_same_prompt_whatever_the_readers_language():
    en = GenerationRequest(request_id="x", task="legal_answer", packet=_packet())
    ur = GenerationRequest(request_id="x", task="legal_answer", packet=_packet(), language="ur")
    assert compile_prompt(en).sha256 == compile_prompt(ur).sha256


def test_an_urdu_request_runs_the_english_answer_then_the_urdu_on_its_own_model():
    writer, base = ScriptedProvider(json.dumps(_d())), ScriptedProvider(_reply(ids=ALL))
    out = generate(_ur_req(), writer, retrieval={}, reader=FakeReader(), urdu_provider=base)
    assert isinstance(out, t4.VerifiedAnswer) and len(writer.seen) == 1 and len(base.seen) == 1
    assert [b.claims[0].text for b in out.blocks][0] == "whoever accepts any gratification shall be punished"
    assert out.urdu.shown("B1.C1") == GOOD_UR["B1.C1"]


def test_an_english_request_makes_no_urdu_call():
    p = ScriptedProvider(json.dumps(_d()))
    out = generate(GenerationRequest(request_id="e", task="legal_answer", packet=_packet(), anonymous=True), p,
                   retrieval={}, reader=FakeReader())
    assert isinstance(out, t4.VerifiedAnswer) and out.urdu is None and len(p.seen) == 1


def test_the_urdu_model_down_is_the_writer_down():
    out = generate(_ur_req(), ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(),
                   urdu_provider=ScriptedProvider(ProviderFailure("PROVIDER_UNAVAILABLE", "HTTP 502")))
    assert isinstance(out, GenerationFailure) and out.code == "PROVIDER_UNAVAILABLE"


def test_the_answer_carries_each_texts_urdu_or_none():
    from nizam.api.answers import answer_out
    out = generate(_ur_req(), ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(),
                   urdu_provider=ScriptedProvider(_reply({"B2.C2": "The court may grant bail."}, ids=ALL)))
    a = answer_out(out, {}, {})
    assert [c["ur"] for b in a["blocks"] for c in b["claims"]] == [GOOD_UR["B1.C1"], None, GOOD_UR["B3.C3"]]
    assert a["blocks"][1]["claims"][0]["text"] == "whoever accepts any gratification shall be punished with fine"
    assert a["missing_facts"][0]["question_ur"] == GOOD_UR["F1"]
    assert a["urdu"]["shown"] == 3 and a["urdu"]["withheld"] == 1 and "English only" in a["urdu"]["note"]
    en = answer_out(_answer(), {}, {})
    assert "urdu" not in en and "ur" not in en["blocks"][0]["claims"][0]


def test_an_urdu_run_is_recorded_and_replays_with_every_verdict():
    try:
        from nizam.storage.db import connect
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT 1 FROM generation_run LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"generation record not reachable: {type(exc).__name__}")
    from nizam.generation.record import replay
    from nizam.storage.generation_record import read_run
    from test_generation_g1_record import _erase, _reader, _uuid_packet
    rid = f"test-{uuid.uuid4()}"
    req = GenerationRequest(request_id=rid, task="legal_answer", packet=_uuid_packet(), language="ur")
    try:
        out = generate(req, ScriptedProvider(json.dumps(_d())), retrieval={"gate": {"decision": "pass"}},
                       reader=_reader(),
                       urdu_provider=ScriptedProvider(_reply({"B2.C2": "The court may grant bail."}, ids=ALL)))
        assert isinstance(out, t4.VerifiedAnswer), out
        run = read_run(rid)
        rec = run["pipeline"]["urdu"]
        assert [i["verdict"] for i in rec["items"]] == ["pass", "reject", "pass", "pass"]
        assert "urdu" in run["pipeline"]["timing_ms"]
        again = replay(rid, reader=_reader())
        assert again.exact, again.mismatches
    finally:
        _erase(connect, rid)
