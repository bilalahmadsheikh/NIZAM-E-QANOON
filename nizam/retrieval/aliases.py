"""The legal alias index (D-105; docs/04 R0 "Roman Urdu is first-class"): Urdu-script and Roman Urdu legal terms ->
the English words the statute book uses, added to the lexical query so BM25 can match a question it otherwise cannot
read. A Roman Urdu question ("Talaq ke baad shohar ko kis ko notice dena zaroori hai?") shares almost no words with
the English text of the law; an Urdu-script question shares none.

    gloss("Na-qabil-e-zamanat jurm mein zamanat kab mil sakti hai?") -> ['non-bailable', 'offence', 'bail', ...]

Rules:
  * it applies only to a question written in Urdu -- Urdu script, or Roman Urdu recognised by its function words
    (hai, mein, kya, ka, ki, ke ...); an English question is never changed;
  * general legal vocabulary across family, property, criminal, labour, money, procedure and public law -- written
    from the statute book's own terms, not from any golden question;
  * Roman Urdu matching is on whole words, after folding common spelling variants (k/q, doubled letters, aa/a,
    ee/i, oo/u, a trailing h): 'tallaq', 'talak' and 'talaaq' meet 'talaq';
  * Urdu-script matching is on the exact word, diacritics and the zero-width non-joiner removed;
  * multi-word terms ('haq mehr', 'makan malik', 'nan nafqa') are matched before their parts;
  * the gloss only ADDS words: the question's own words stay in the lexical query.
The table is data; growing it toward docs/04's 400-600 concepts is curation, measured on dev each time.

D-417 (24 Dec 2026): 'ضمانت قبل از گرفتاری' (pre-arrest bail) is glossed with the words of CrPC s.498's own heading
("Power to direct admission to bail or reduction of bail") and its "High Court or Court of Session": without it the
Urdu question passed the gate on the Security of Pakistan Act; with it every lead is a CrPC bail section, s.498 among
them. The English and Roman Urdu forms were measured and are NOT glossed: no gain at the reranker, which reads the
question as asked (letting it read the gloss passed English questions on the wrong law; rejected).
"""
from __future__ import annotations

import re
import unicodedata

# English gloss  <-  Roman Urdu forms, comma-separated  |  Urdu-script forms, comma-separated
_TABLE = """
divorce talaq                    <- talaq, talak, tilaq                      | طلاق
khula dissolution marriage       <- khula                                     | خلع
marriage nikah                   <- nikah, shadi, biyah                       | نکاح, شادی
nikahnama marriage contract      <- nikahnama, nikah-nama, nikah nama         | نکاح نامہ, نکاحنامہ
dower                            <- mehr, mahr, haq mehr, haq-mehr, haqmehr   | مہر, حق مہر
maintenance                      <- nafqa, nafaqa, nan nafqa, kharcha         | نفقہ, نان نفقہ, خرچہ
husband                          <- shohar, shauhar, khawind                  | شوہر, خاوند
wife                             <- biwi, bivi, zauja                         | بیوی, زوجہ
second marriage polygamy         <- dusri shadi                               | دوسری شادی
guardian guardianship            <- wali, sarparast                           | ولی, سرپرست
custody guardianship minor       <- tahwil, hizanat                           | تحویل, حضانت
child children minor             <- bacha, bache, bachon, bachay, bachi        | بچہ, بچے, بچوں, بچی
child marriage                   <- kam umri ki shadi                         | کم عمری کی شادی
inheritance succession           <- wirasat, virasat, wirsa, warasat, tarka, walid ki wafat, walida ki wafat, baap ki wafat, walid ke inteqal, walid ke intiqal | وراثت, ورثہ, ترکہ
heir heirs                       <- waris, warisan                            | وارث, ورثاء
share                            <- hissa                                     | حصہ
daughter sister women            <- beti, behan, behn, bahan, behen, aurat, khawatin | بیٹی, بہن, عورت, خواتین
property                         <- jaidad, jaedad, jaydad, jaidaad, milkiyat | جائیداد, ملکیت
land                             <- zamin, zameen, zamein                     | زمین
guarantor surety                 <- ka zamin, ki zamin, ke zamin, zamin bana, zamin hun | ضامن
possession dispossession         <- kabza, najaiz kabza                       | قبضہ, ناجائز قبضہ
girl female minor                <- larki, larkiyan                           | لڑکی, لڑکیوں
boy male minor                   <- larka, larke                              | لڑکا, لڑکے
age years                        <- umar, umr, sal                            | عمر, سال
ten years                        <- das sal                                   | دس سال
twelve years                     <- barah sal, bara sal                       | بارہ سال
fourteen years                   <- chaudah sal, chauda sal                   | چودہ سال
fifteen years                    <- pandrah sal, pandra sal                   | پندرہ سال
sixteen years                    <- solah sal, sola sal                       | سولہ سال
seventeen years                  <- satrah sal, satra sal                     | سترہ سال
eighteen years                   <- athara sal, atharah sal                   | اٹھارہ سال
exit control                     <- ecl, exit control list                    | ای سی ایل
grounds reasons                  <- wajah, wajuhat                            | وجہ, وجوہات
lawful                           <- jaiz                                      | جائز
unlawful illegal                 <- najaiz, na-jaiz                           | ناجائز, غیر قانونی
badla-e-sulh wanni swara         <- swara, vani, wani, wanni                  | سوارہ, ونی
jirga panchayat                  <- jirga, panchayat                          | جرگہ, پنچایت
birth                            <- paidaish, paidaesh                        | پیدائش
magistrate                       <- majistret                                 | مجسٹریٹ
produced before                  <- pesh                                      | پیش
deprived depriving               <- mehrum                                    | محروم
electronic information system    <- online, internet, social media, facebook  | آن لائن, انٹرنیٹ, سوشل میڈیا
dishonour                        <- bauns, bounce                             | باؤنس
ban prohibition                  <- pabandi, mumaniat                         | پابندی, ممانعت
liable liability responsible     <- zimedar, zimedari                         | ذمہ دار, ذمہ داری
reputation defamation            <- izat, badnami, izat kharab                | عزت, بدنامی
false                            <- jhuti, jhoti                              | جھوٹی, جھوٹا
permission consent               <- ijazat, razamandi                         | اجازت, رضامندی
decision order judgment          <- faisla, faisle                            | فیصلہ, فیصلے
compensation damages             <- muawza, harjana                           | معاوضہ, ہرجانہ
loss damage                      <- nuksan                                    | نقصان
right                            <- hak                                       | حق
lawful legal                     <- kanuni                                    | قانونی
law                              <- kanun                                     | قانون
missing                          <- lapata                                    | لاپتہ
appeal                           <- apil                                      | اپیل
case suit                        <- mukadma                                   | مقدمہ, کیس
voter electoral roll             <- voter list                                | ووٹر, ووٹر لسٹ
rent controller                  <- rent kantrolar                            | رینٹ کنٹرولر, رینٹ
court                            <- kort                                      | کورٹ
police                           <- polis                                     | پولیس
days limitation                  <- din                                       | دن
period                           <- muddat                                    | مدت
house premises                   <- ghar, makan                               | گھر, مکان
plot                             <- plat                                      | پلاٹ
rent tenant tenancy              <- kiraya, kirayedar, kirayadar              | کرایہ, کرایہ دار
landlord                         <- makan malik                               | مالک مکان
eviction                         <- bedakhli, be-dakhli                       | بے دخلی
sale                             <- farokht, bechna                           | فروخت
purchase buyer                   <- kharid, kharidar                          | خرید, خریدار
registration registered          <- registri, indraj                          | رجسٹری, اندراج
agreement contract               <- muahida, iqrarnama, iqrar nama            | معاہدہ, اقرارنامہ
gift                             <- hiba, tohfa                               | ہبہ, تحفہ
mortgage                         <- girvi, rehan                              | گروی, رہن
record of rights                 <- fard, jamabandi                           | فرد, جمع بندی
mutation                         <- intikal, intekal                          | انتقال
pre-emption                      <- shufa, haq shufa                          | شفعہ
neighbour                        <- hamsaya, hamsaye, padosi                  | ہمسایہ, پڑوسی
way easement                     <- rasta                                     | راستہ
direct admission bail reduction High Court Session <-                       | ضمانت قبل از گرفتاری, قبل از گرفتاری
bail                             <- zamanat                                   | ضمانت
non-bailable offence             <- na-kabil-e-zamanat, nakabil-e-zamanat     | ناقابل ضمانت
arrest                           <- giraftar, giraftari, pakra, pakar         | گرفتار, گرفتاری
first information report         <- parcha                                    | پرچہ
police station                   <- thana                                     | تھانہ
court                            <- adalat, kachehri                          | عدالت, کچہری
lawyer advocate                  <- wakil, vakil                              | وکیل
complaint application            <- shikayat, darkhwast                       | شکایت, درخواست
punishment sentence              <- saza                                      | سزا
offence crime                    <- jurm, jurum                               | جرم
murder qatl                      <- katl                                      | قتل
theft                            <- chori                                     | چوری
robbery dacoity                  <- dakaiti                                   | ڈکیتی
cheating fraud                   <- dhoka, dhokha, dhoke, dhokhe              | دھوکہ, دھوکے, دھوکا, دھوکہ دہی
forgery forged                   <- jali, jalsazi                             | جعلی, جعلسازی
bribery gratification            <- rishwat, rishvat, rishwat khori, rishwatkhori | رشوت, رشوت خوری, رشوت خور
signature                        <- dastakhat, dastkhat                       | دستخط
threat intimidation              <- dhamki                                    | دھمکی
hurt injury                      <- zakhm, zakhmi, chot                       | زخم, چوٹ
harassment                       <- hirasani                                  | ہراسانی
kidnapping abduction             <- aghwa                                     | اغوا
confession                       <- ikbal-e-jurm, ikbal e jurm                | اقبال جرم, اقبالِ جرم
evidence witness                 <- sabut, gawah, gawahi                      | ثبوت, گواہ, گواہی
custody remand                   <- hirasat                                   | حراست, ریمانڈ
imprisonment jail                <- kaid                                      | قید, جیل
fine                             <- jurmana                                   | جرمانہ
narcotics drugs                  <- manshiyat, charas, bhang                  | منشیات, چرس, بھنگ
domestic violence                <- gharelu tashadud                          | گھریلو تشدد
violence assault                 <- tashadud, mar pit                         | تشدد
dowry                            <- jahez, jahaiz                             | جہیز
loan debt                        <- karz, karza                               | قرض
interest                         <- sud                                       | سود
guarantor surety                 <- zamin dar                                 | ضامن
cheque                          <- chaik, chek                               | چیک
salary wages                     <- tankhwa, tankha, ujrat                    | تنخواہ, اجرت
employment worker                <- naukri, mulazmat, mulazim, mazdur         | ملازمت, ملازم, مزدور, نوکری
minimum wage                     <- kam az kam ujrat                          | کم از کم اجرت
factory                          <- karkhana                                  | کارخانہ
maternity                        <- zachgi                                    | زچگی
leave                            <- chuti                                     | چھٹی
tax                              <- mehsul                                    | ٹیکس, محصول
income tax return                <- income tax return                         | انکم ٹیکس, ریٹرن
identity card NADRA              <- shanakhti card                            | شناختی کارڈ, نادرا
vote election                    <- intikhab, intikhabat                      | ووٹ, انتخابات, انتخاب
right rights                     <- huquq                                     | حق, حقوق
constitution                     <- ain, dastur                               | آئین, دستور
government                       <- hukumat, sarkar                           | حکومت, سرکار
consumer                         <- sarif, sarifin                            | صارف
shop                             <- dukan                                     | دکان
insurance                        <- bima                                      | بیمہ
partnership partner              <- shirakat, sharik                          | شراکت, شریک
disability                       <- mazuri, mazur                             | معذوری, معذور
environment pollution            <- mahol, aludgi                             | ماحول, آلودگی
negligence                       <- laparwahi                                 | لاپرواہی
hospital                         <- haspatal                                  | ہسپتال
education                        <- talim                                     | تعلیم
protest assembly                 <- ehtijaj                                   | احتجاج
"""

# D-189: English lay words the statute book does not use for the thing they name. Applied to every Latin-script
# question (English or Roman Urdu); only ADDS the statute's word to the lexical query. Each row is read against the
# corpus's own text before it is added, and the table is measured on dev:
#   bribe / bribery: the PPC uses "bribery" only for elections (ss.171B, 171E); a bribe to an official is
#   "gratification" (ss.161-165A, and the Prevention of Corruption Act 1947 ss.3-5). Without it, "what is the
#   punishment for bribery" found s.161 nowhere in the top 150 (29 Nov 2026).
#   age of marriage (D-236, legalcmp smoke-04): the provinces' laws on the age of marriage are named and worded as
#   "child marriage" (Sindh Child Marriages Restraint Act 2013 s.2: a child is under eighteen; ss.3-5 punish it).
#   "What is the minimum age of marriage for a girl in Sindh?" retrieved only the Sindh Hindus Marriage Act, and the
#   writer stated its age for everyone.
#   registering an FIR (D-455): the remedy when the police refuse one, CrPC s.22-A(6), speaks of "non-registration of a
#   criminal case" and a Justice of the Peace, and never of an FIR; the question found s.154 and never s.22-A.
#   a share in a house (D-493): a brother or sister kept out of a family house is a co-owner, whose remedy is a suit for partition.
#   a deposit not returned (D-493): the rent laws speak of advance rent and security, and of an application to the Rent Tribunal.
#   statute words   <-   lay forms (whole words, lower case; each inflection listed)
_LAY_TABLE = """
gratification    <- bribe, bribes, bribed, bribing, bribery, briber, bribers, kickback, kickbacks
registration criminal case justices peace <- register fir, register my fir, register the fir, register an fir, register a fir, register his fir, register her fir, register our fir, registering fir, registering my fir, registering the fir, registering an fir, lodge fir, lodge my fir, lodge the fir, lodge an fir, lodging my fir, lodging an fir, file my fir, file an fir, file the fir, fir not registered, fir is not registered, fir darj, parcha darj
custody guardian minor welfare <- keep my children, keep my child, keep my kids, keep my son, keep my daughter, keep my baby, keep the children, keep the child, keep the kids, keep the son, keep the daughter, keep the baby, keep our children, keep our child, keep our kids, keep our son, keep our daughter, keep our baby, raise my children, raise my child, raise my kids, raise my son, raise my daughter, raise my baby, raise the children, raise the child, raise the kids, raise the son, raise the daughter, raise the baby, raise our children, raise our child, raise our kids, raise our son, raise our daughter, raise our baby, get my children, get my child, get my kids, get my son, get my daughter, get my baby, get the children, get the child, get the kids, get the son, get the daughter, get the baby, get our children, get our child, get our kids, get our son, get our daughter, get our baby, see my children, see my child, see my kids, see my son, see my daughter, see my baby, see the children, see the child, see the kids, see the son, see the daughter, see the baby, see our children, see our child, see our kids, see our son, see our daughter, see our baby, meet my children, meet my child, meet my kids, meet my son, meet my daughter, meet my baby, meet the children, meet the child, meet the kids, meet the son, meet the daughter, meet the baby, meet our children, meet our child, meet our kids, meet our son, meet our daughter, meet our baby, visit my children, visit my child, visit my kids, visit my son, visit my daughter, visit my baby, visit the children, visit the child, visit the kids, visit the son, visit the daughter, visit the baby, visit our children, visit our child, visit our kids, visit our son, visit our daughter, visit our baby, took my children, took my child, took my kids, took my son, took my daughter, took my baby, took our children, took our child, took our kids, took our son, took our daughter, took our baby, taken my children, taken my child, taken my kids, taken my son, taken my daughter, taken my baby, taken our children, taken our child, taken our kids, taken our son, taken our daughter, taken our baby, take my children, take my child, take my kids, take my son, take my daughter, take my baby, take our children, take our child, take our kids, take our son, take our daughter, take our baby, custody of the children, custody of my children, custody of our children, custody of children, custody of the child, custody of my child, custody of my son, custody of my daughter, child custody, gets the children, bachon ki custody, bachay kis ko, bachon se milne
statement of person who is dead as to the cause of his death relevant <- dying declaration, dying declarations, nazai bayan
oral evidence must be direct witness who says he heard it <- hearsay, hearsay evidence, hearsay statement
definition void agreement voidable contract <- void and a voidable contract, void and voidable contract, void and voidable contracts, void and voidable agreements, voidable contract, voidable contracts, void contract, void contracts, void agreement, void agreements
child marriage   <- age of marriage, marriage age, marriageable age, age to marry, age for marriage, underage marriage, under age marriage, early marriage
advance rent security tenant landlord tribunal <- return my security deposit, return my rent deposit, return my security money, return my advance rent, return my security and advance, return the security deposit, return the rent deposit, return the security money, return the advance rent, return the security and advance, give back my security deposit, give back my rent deposit, give back my security money, give back my advance rent, give back my security and advance, give back the security deposit, give back the rent deposit, give back the security money, give back the advance rent, give back the security and advance, refund my security deposit, refund my rent deposit, refund my security money, refund my advance rent, refund my security and advance, refund the security deposit, refund the rent deposit, refund the security money, refund the advance rent, refund the security and advance, keeping my security deposit, keeping my rent deposit, keeping my security money, keeping my advance rent, keeping my security and advance, not returned my security deposit, not returned my rent deposit, not returned my security money, not returned my advance rent, not returned my security and advance, kept my security deposit, kept my rent deposit, kept my security money, kept my advance rent, kept my security and advance
partition immovable property owner suit <- my share of the house, my share in the house, our share of the house, our share in the house, her share of the house, her share in the house, his share of the house, his share in the house, share of our house, share in our house, my share of the home, my share in the home, our share of the home, our share in the home, her share of the home, her share in the home, his share of the home, his share in the home, share of our home, share in our home, my share of the property, my share in the property, our share of the property, our share in the property, her share of the property, her share in the property, his share of the property, his share in the property, share of our property, share in our property, my share of the land, my share in the land, our share of the land, our share in the land, her share of the land, her share in the land, his share of the land, his share in the land, share of our land, share in our land, my share of the plot, my share in the plot, our share of the plot, our share in the plot, her share of the plot, her share in the plot, his share of the plot, his share in the plot, share of our plot, share in our plot, my share of the shop, my share in the shop, our share of the shop, our share in the shop, her share of the shop, her share in the shop, his share of the shop, his share in the shop, share of our shop, share in our shop, my share of the family house, my share in the family house, our share of the family house, our share in the family house, her share of the family house, her share in the family house, his share of the family house, his share in the family house, share of our family house, share in our family house, my share of the family property, my share in the family property, our share of the family property, our share in the family property, her share of the family property, her share in the family property, his share of the family property, his share in the family property, share of our family property, share in our family property
"""


def _build_lay():
    table: dict[tuple[str, ...], str] = {}
    for line in _LAY_TABLE.strip().splitlines():
        words, _, forms = line.partition("<-")
        for form in (f.strip() for f in forms.split(",")):
            if form:
                table.setdefault(tuple(form.lower().split()), " ".join(words.split()))
    return table


_LAY = _build_lay()
_LAY_MAX = max(len(k) for k in _LAY)


def lay_gloss(text: str) -> list[str]:
    """the statute's words for the lay terms a Latin-script question uses (D-189), in order, no repeats, none the
    question already holds; [] for a question in Urdu script"""
    have = {t.lower() for t in re.findall(r"[A-Za-z]+", text or "")}
    return list(dict.fromkeys(w for g in _lay_hits(text) for w in g.split() if w not in have))


def lay_words(text: str) -> list[frozenset]:
    """for each lay term of the question whose statute words are four or more: those words (D-483). Fewer are too common to
    tell one section from another"""
    return [w for g in dict.fromkeys(_lay_hits(text)) if len(w := frozenset(g.split())) >= 4]


def holds_lay_words(passage: str, rows: list[frozenset]) -> bool:
    """the passage has at least three in four of one row's words ('guardian', 'minor' and 'welfare' of the custody row)"""
    have = {t for t in re.findall(r"[a-z]+", (passage or "").lower())}
    have |= {t[:-1] for t in have if t.endswith("s")}
    return any(4 * len(row & have) >= 3 * len(row) for row in rows)


def _lay_hits(text: str) -> list[str]:
    """the table's statute words for each lay term of a Latin-script question, longest form first"""
    if re.search(r"[؀-ۿ]", text or ""):
        return []
    toks = [t.lower() for t in re.findall(r"[A-Za-z]+", text or "")]
    out: list[str] = []
    i = 0
    while i < len(toks):
        for n in range(min(_LAY_MAX, len(toks) - i), 0, -1):
            g = _LAY.get(tuple(toks[i:i + n]))
            if g:
                out.append(g)
                i += n
                break
        else:
            i += 1
    return out


# words that mark a Latin-script question as Roman Urdu (none is an English word a legal question would use)
_ROMAN_MARKERS = frozenset("""hai hain mein mujhe mera meri mere hum humara kya kia ka ki ke ko se ne kar karna karein
karoon karun kaise kahan kab kitne kitna nahi nahin aur ya agar lekin bhi tak wala wali wale sakta sakti sakte hoon
hun raha rahi rahe diya diye gaya gayi tha thi apna apni apne unka unki iska uski koi kuch""".split())


# Roman Urdu function words beyond the markers: the frame of a Roman Urdu sentence, as query.FRAME is of an English
# one. They match nothing in the English statute book, so in the lexical query they only dilute its content words
# (D-109); the markers and these are dropped from a Roman Urdu question's lexical query, never from its text.
_ROMAN_FRAME = _ROMAN_MARKERS | frozenset("""yeh ye woh wo us is un in jo jab tab phir sirf bas abhi ab pehle baad
liye lie wala wali wale par pe per ka ki ke ko ki kis kisi kaun kon kyun kyon kyunke kaisa kaisi hota hoti hote hua
hui hue karta karti karte kiya kiye kartay de dena deta deti dete le lena leta leti mil milta milti milna sak saka
saki chahiye chahye zaroori zaruri hona hoga hogi honge tou to ji sahab""".split())


def roman_frame(word: str) -> bool:
    return word.lower() in _ROMAN_FRAME


def _fold(word: str) -> str:
    w = word.lower().replace("q", "k")
    w = re.sub(r"aa+", "a", w)
    w = re.sub(r"ee+", "i", w)
    w = re.sub(r"oo+", "u", w)
    w = re.sub(r"(.)\1+", r"\1", w)
    return w[:-1] if len(w) > 3 and w.endswith("h") else w


def _clean_ur(word: str) -> str:
    """diacritics, the zero-width non-joiner and Urdu punctuation (، ؛ ؟ ۔) removed"""
    w = unicodedata.normalize("NFC", word).replace("‌", "")
    return "".join(ch for ch in w if not unicodedata.category(ch).startswith("M") and ch not in "،؛؟۔")


def _build():
    latin: dict[tuple[str, ...], str] = {}
    urdu: dict[tuple[str, ...], str] = {}
    for line in _TABLE.strip().splitlines():
        gloss_words, _, rest = line.partition("<-")
        roman, _, ur = rest.partition("|")
        g = " ".join(gloss_words.split())
        for form in (f.strip() for f in roman.split(",")):
            if form:
                latin.setdefault(tuple(_fold(p) for p in form.split()), g)
        for form in (f.strip() for f in ur.split(",")):
            if form:
                urdu.setdefault(tuple(_clean_ur(p) for p in form.split()), g)
    return latin, urdu


_LATIN, _URDU = _build()
_MAXLEN = max(len(k) for k in list(_LATIN) + list(_URDU))
_WORD = re.compile(r"[A-Za-z][A-Za-z-]*|[؀-ۿ‌]+")


def lay_lines(text: str) -> list[tuple[str, ...]]:
    """for a Latin-script question, the statute's words of each lay term it uses, one tuple per term (D-455). The reranker
    reads a section's first 800 characters; where these words stand only further on (CrPC s.22-A(6), the sixteenth line of a
    long section), `unit_passages` shows it that line as well. Empty for every question without a lay term"""
    return [tuple(g.split()) for g in _lay_hits(text)]


def term_words(text: str) -> list[str]:
    """the English words of the Urdu and lay terms in a short text, whatever language it reads as: 'haq mehr' -> dower.
    For a browse box that found nothing under the words as typed (D-455); retrieval uses `gloss` and `lay_gloss`."""
    return list(dict.fromkeys(_glossed(text) + lay_gloss(text)))


def is_urdu(text: str) -> bool:
    """Urdu script, or Roman Urdu: at least two of its function words"""
    if re.search(r"[؀-ۿ]", text or ""):
        return True
    words = re.findall(r"[a-z]+", (text or "").lower())
    return sum(1 for w in words if w in _ROMAN_MARKERS) >= 2


def gloss(text: str) -> list[str]:
    """English words for the legal terms an Urdu-language question uses (longest phrase first), in order, no repeats;
    [] for an English question"""
    return _glossed(text) if is_urdu(text) else []


def _glossed(text: str) -> list[str]:
    toks = _WORD.findall(text or "")
    keys = [(_fold(t), "l") if t[0].isascii() else (_clean_ur(t), "u") for t in toks]
    out: list[str] = []
    i = 0
    while i < len(keys):
        for n in range(min(_MAXLEN, len(keys) - i), 0, -1):
            span = keys[i:i + n]
            if len({kind for _, kind in span}) != 1:
                continue
            table = _LATIN if span[0][1] == "l" else _URDU
            g = table.get(tuple(w for w, _ in span))
            if g:
                for w in g.split():
                    if w not in out:
                        out.append(w)
                i += n
                break
        else:
            i += 1
    return out
