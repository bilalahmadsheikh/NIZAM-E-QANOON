"""Generates Assets/Scripts/CourtroomUrduLabels.cs with pre-shaped Urdu UI labels.

TextMeshPro does not join Arabic-script letters, so each Urdu label is shaped here (arabic_reshaper + python-bidi)
into presentation forms in visual order. Edit PAIRS and re-run:  python unity/Tools/gen_urdu_labels.py
"""
import os
import re
import arabic_reshaper
from bidi.algorithm import get_display

SHAPER = arabic_reshaper.ArabicReshaper({"delete_harakat": False})  # keep the zer of an izafat, as UrduText does (3.1.0 drops it)


def shaped(urdu):
    # Turned round, a vowel mark comes before its letter; TextMeshPro draws it on the letter it follows (as UrduText does).
    return re.sub("([\u064b-\u0652\u0670]+)(.)", r"\2\1", get_display(SHAPER.reshape(urdu)))


PAIRS = {
    "HEARING ADJOURNED": "سماعت ملتوی ہو گئی",
    "PREVIOUS": "پچھلا", "NEXT": "اگلا",
    "BEGIN HEARING": "سماعت شروع کریں", "OPEN CASE FILE": "مقدمے کی فائل کھولیں", "TUTORIAL": "رہنمائی",
    "SETTINGS": "ترتیبات", "Settings": "ترتیبات", "EXIT": "باہر نکلیں", "Court Actions": "عدالتی کارروائی",
    "COURT ACTIONS": "عدالتی کارروائی", "Case File": "مقدمے کی فائل", "Exit Case": "مقدمہ بند کریں",
    "Submit": "جمع کرائیں", "Speak": "بولیں", "Continue": "جاری رکھیں", "SKIP TUTORIAL": "رہنمائی چھوڑیں",
    "HEARING TRANSCRIPT": "سماعت کی کارروائی", "CASE OUTCOME": "مقدمے کا نتیجہ",
    "THE COURT IS CONVENING": "عدالت کا اجلاس شروع ہو رہا ہے", "HEARING COMPLETE": "سماعت مکمل ہو گئی",
    "YOUR TURN": "آپ کی باری", "COURT SPEAKING": "عدالت بول رہی ہے", "CONNECTION REQUIRED": "رابطہ درکار ہے",
    "REQUEST FAILED": "درخواست ناکام رہی",
    "Close": "بند کریں", "PRESENT YOUR OWN EXHIBIT": "اپنا ثبوت پیش کریں",
    "CLOSE": "بند کریں", "SUMMARY": "خلاصہ", "EVIDENCE": "شواہد", "WITNESSES": "گواہ",
    "FEEDBACK": "رائے", "PRACTICE HISTORY": "مشق کی تاریخ", "CONTINUE CASE": "مقدمہ جاری رکھیں",
    "PRACTISE AGAIN": "دوبارہ مشق کریں", "Submit question": "سوال جمع کرائیں", "Submit closing": "اختتامی دلائل جمع کرائیں",
    "ASK QUESTION": "سوال پوچھیں", "RAISE OBJECTION": "اعتراض کریں", "CONCLUDE EXAMINATION": "سوالات مکمل کریں",
    "Retry": "دوبارہ کوشش کریں", "Stop & transcribe": "روکیں اور متن بنائیں",
    # Opening of court (captions in CourtroomOpeningSequence).
    "LAHORE HIGH COURT, LAHORE": "لاہور ہائی کورٹ، لاہور",
    "CRIMINAL APPEAL No. 247/2026  ·  AHMED KHAN v. THE STATE": "فوجداری اپیل نمبر 247/2026 — احمد خان بنام سرکار",
    "COURT! ALL RISE.": "عدالت! سب کھڑے ہو جائیں",
    "The naib court announces the bench.": "نائب کورٹ جج صاحب کی آمد کا اعلان کرتے ہیں",
    "THE HON'BLE JUDGE TAKES THE BENCH": "معزز جج صاحب تشریف لا رہے ہیں",
    "Counsel remain standing until the court is seated.": "عدالت کے تشریف رکھنے تک وکلاء کھڑے رہتے ہیں",
    "SKIP INTRO": "تعارف چھوڑیں",
    # Case diary (appellate hearing kept across sessions).
    "Case Diary": "مقدمے کی ڈائری", "CASE DIARY": "مقدمے کی ڈائری",
    "ADJOURN HEARING": "سماعت ملتوی کریں", "RESUME HEARING": "سماعت دوبارہ شروع کریں",
    "DELIVER VERDICT": "فیصلہ سنائیں", "NEW CASE": "نیا مقدمہ",
    "SWITCH TO APPEAL HEARING": "اپیل کی سماعت پر جائیں", "SWITCH TO TRIAL PRACTICE": "ٹرائل کی مشق پر جائیں",
    # Case library (user-built practice cases).
    "CHOOSE CASE": "مقدمہ منتخب کریں", "PRACTICE CASES": "مشقی مقدمات", "BUILD A NEW CASE": "نیا مقدمہ تیار کریں", "REFRESH": "تازہ کریں",
    "LET IT STAND": "سوال رہنے دیں", "Exhibits": "شواہد", "YOUR MOVE": "آپ کا اقدام", "WHY?": "کیوں؟",
    "LESS": "کم", "State calls its witness": "سرکاری گواہ", "Back": "واپس",
    "NO OBJECTION": "کوئی اعتراض نہیں", "Objection: Leading": "اعتراض: جواب سجھانے والا سوال", "Objection: Hearsay": "اعتراض: سنی سنائی بات", "Objection: Speculation": "اعتراض: قیاس آرائی",
    "Objection: Irrelevant": "اعتراض: غیر متعلقہ", "Objection: Argumentative": "اعتراض: تنگ کرنے والا سوال", "Objection: Beyond the cross": "اعتراض: جرح سے باہر", "THE COURT IS RULING": "عدالت فیصلہ سنا رہی ہے", "WITNESS RESPONDING": "گواہ جواب دے رہا ہے",
    "OBJECTION!": "اعتراض!", "SUSTAINED": "اعتراض منظور", "OVERRULED": "اعتراض مسترد", "WRONG GROUND": "غلط بنیاد", "RESERVED": "فیصلہ محفوظ", "OBJECT?": "اعتراض؟",
    "Leading": "جواب سجھانے والا سوال", "Hearsay": "سنی سنائی بات", "Speculation": "قیاس آرائی", "Irrelevant": "غیر متعلقہ", "Argumentative": "تنگ کرنے والا سوال", "Beyond the cross": "جرح سے باہر",
    # The trial's hearing report (D-410).
    "HEARING REPORT": "سماعت کی رپورٹ", "KEY MOMENTS": "اہم لمحات", "PROCEDURE POINTS": "ضابطے کے نمبر", "Questioning": "سوالات", "Evidence Handling": "شواہد", "Procedure": "ضابطہ", "Argumentation": "دلائل", "MISSED": "اعتراض نہیں اٹھایا",
    # The judgment and the trial's prologue and opening of court (D-412).
    "JUDGMENT": "فیصلہ", "HEARING": "سماعت", "DOUBT RAISED": "پیدا کیا گیا شک", "WHAT DECIDED IT": "فیصلہ کن نکات", "AUTHORITIES": "حوالہ جات", "COURT OF THE ADDITIONAL SESSIONS JUDGE, LAHORE": "عدالت ایڈیشنل سیشن جج، لاہور", "SESSIONS TRIAL · TRAINING CASE · QATL-I-AMD  ·  THE STATE v. AHMED KHAN": "سیشن ٹرائل — تربیتی مقدمہ — قتلِ عمد — سرکار بنام احمد خان", "ORDER! THE COURT IS IN SESSION. ALL RISE.": "خاموش! عدالت کی کارروائی شروع ہے، سب کھڑے ہو جائیں",
    # The live courtroom (D-429): objections and rulings always in view, notes, the law panel, the parts and lengths.
    "Inadmissible": "ناقابلِ قبول شہادت", "OBJECT": "اعتراض", "YOUR RULING": "آپ کا حکم",
    "Sustain": "اعتراض منظور", "Overrule": "اعتراض مسترد", "Disallow it": "سوال کی اجازت نہیں", "Strike it out": "کارروائی سے حذف",
    "TOO LATE": "دیر ہو گئی", "STRUCK OUT": "کارروائی سے حذف", "DISALLOWED": "اجازت نہیں", "No objection": "کوئی اعتراض نہیں",
    "YOUR NOTES": "آپ کے نوٹس", "QUESTIONS IN YOUR FILE": "آپ کی فائل کے سوالات", "THE COURT MAY ASK": "عدالت پوچھ سکتی ہے",
    "THE ADVISER'S PLAN": "مشیر کی تجویز", "WHAT THE LAW ALLOWS": "قانون کیا اجازت دیتا ہے", "STILL TO DO": "باقی کام",
    "YOUR JUDGMENT": "آپ کا فیصلہ", "THE ACCUSED IS EXAMINED": "ملزم کا بیان", "Acquit": "بری", "Convict: life": "عمر قید", "Convict: death": "سزائے موت", "Convict: twenty years": "بیس سال قید",
    "Put them to the accused": "ملزم کے سامنے رکھیں", "ON APPEAL": "اپیل میں", "On Appeal": "اپیل میں",
    "YOUR PART": "آپ کا کردار", "THE HEARING": "سماعت", "THE COURT SPEAKS": "عدالت کی زبان", "Defence counsel": "وکیلِ صفائی", "State counsel": "سرکاری وکیل", "The Judge": "جج",
    "Short": "مختصر", "Medium": "درمیانی", "Long": "طویل", "Notes": "نوٹس", "Law": "قانون", "Transcript": "کارروائی", "Exit": "باہر", "Ask": "سوال کریں",
    "End cross-examination": "جرح مکمل", "Close the examination-in-chief": "بیان مکمل", "No further questions": "مزید سوال نہیں",
    "Move for acquittal now": "بریت کی درخواست", "Lead no evidence": "شہادت نہیں دیں گے", "Examine the accused": "ملزم کا بیان لیں",
    "Pronounce judgment": "فیصلہ سنائیں", "Call your first witness": "پہلا گواہ بلائیں", "THE WITNESS ANSWERS": "گواہ کا جواب",
}

# Single-line banners: the Urdu goes on the same line after a separator instead of underneath.
INLINE = {"OBJECT?", "YOUR TURN", "YOUR MOVE", "COURT SPEAKING", "HEARING COMPLETE", "HEARING ADJOURNED", "THE COURT IS CONVENING",
          "THE WITNESS ANSWERS", "REQUEST FAILED"}

TEMPLATE = '''using System.Collections.Generic;
using TMPro;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // GENERATED by unity/Tools/gen_urdu_labels.py - edit the table there, not here.
    // Bilingual UI (project rule: every user-facing string in English and Urdu). The Urdu is pre-shaped into
    // presentation forms in visual order and rendered with Noto Naskh Arabic (OFL), via the TMP font asset
    // Resources/Fonts & Materials/NotoNaskhArabic SDF. Fixed labels only; hearing dialogue is left as produced.
    public sealed class CourtroomUrduLabels : MonoBehaviour
    {
        private const string FontTag = "<font=\\"NotoNaskhArabic SDF\\">";
        private static readonly Dictionary<string, string> Urdu = new Dictionary<string, string>
        {
%s
        };
        private static readonly HashSet<string> Inline = new HashSet<string> { %s };
        private float nextScan;
        // For text shown for a moment (the court stamp): the label with its Urdu at once, not on the next scan.
        // The Urdu alone, in its font, for a control that lays the two languages out itself (the choice cards).
        public static string Shaped(string english) => Urdu.TryGetValue(english ?? string.Empty, out var urdu) ? FontTag + urdu + "</font>" : string.Empty;
        public static string Bilingual(string english) => Urdu.TryGetValue(english, out var urdu) ? Join(english, urdu) : english;
        private static string Join(string english, string urdu) => Inline.Contains(english)
            ? english + "  \\u00b7  " + FontTag + urdu + "</font>"
            : english + "\\n<size=78%%>" + FontTag + urdu + "</font></size>";

        private void LateUpdate()
        {
            if (Time.unscaledTime < nextScan) return;
            nextScan = Time.unscaledTime + .25f; // labels are set by the presentation code; re-check a few times a second
            foreach (var label in FindObjectsByType<TMP_Text>(FindObjectsSortMode.None))
            {
                if (label == null || string.IsNullOrEmpty(label.text) || label.name.StartsWith("Card ") || !Urdu.TryGetValue(label.text, out var urdu)) continue;
                label.richText = true;
                label.text = Join(label.text, urdu);
            }
        }
    }
}
'''


def escape(text):
    return "".join(c if ord(c) < 128 else "\\u%04x" % ord(c) for c in text)


rows = ['            ["%s"] = "%s", // %s' % (en, escape(shaped(ur)), ur) for en, ur in PAIRS.items()]
target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Scripts", "CourtroomUrduLabels.cs")
with open(target, "w", encoding="utf-8") as handle: handle.write(TEMPLATE % ("\n".join(rows), ", ".join('"%s"' % key for key in sorted(INLINE))))
print("generated", len(rows), "labels ->", os.path.normpath(target))
