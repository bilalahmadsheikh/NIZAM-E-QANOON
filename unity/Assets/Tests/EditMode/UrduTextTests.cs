using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    // Run-time Urdu (the bench's replies, the recap and the verdict in an Urdu hearing) shaped and turned for TextMeshPro.
    // The same checks run outside Unity in unity/Tools/urdu-text-check.
    public class UrduTextTests
    {
        [Test]
        public void EveryFixedLabelIsShapedExactlyAsTheOfflineTool()
        {
            var labels = File.ReadAllLines(Path.Combine(Application.dataPath, "Scripts", "CourtroomUrduLabels.cs"))
                .Select(line => Regex.Match(line, "^\\s*\\[\"(.+?)\"\\] = \"(.+?)\", // (.+)$")).Where(match => match.Success).ToList();
            Assert.Greater(labels.Count, 50);
            foreach (var label in labels)
                Assert.AreEqual(Regex.Unescape(label.Groups[2].Value), UrduText.Visual(label.Groups[3].Value.Trim()), label.Groups[1].Value);
        }

        [Test]
        public void LatinNumbersAndMarkersKeepTheirOrderInsideAnUrduLine()
        {
            var line = UrduText.Visual("ضابطہ فوجداری کی دفعہ 161 کے تحت [CRPC-161] یہ بیان محدود ہے۔");
            StringAssert.Contains("[CRPC-161]", line);
            StringAssert.Contains("161", line);
            Assert.IsFalse(UrduText.HasUrdu(line));
        }

        [Test]
        public void AParagraphWrapsInReadingOrderAndAPanelIsTurnedOnce()
        {
            var lines = UrduText.Wrap("عدالت اس نتیجے پر پہنچی ہے کہ استغاثہ اپنا مقدمہ معقول شک سے بالاتر ثابت نہیں کر سکا۔", text => text.Length, 24);
            Assert.Greater(lines.Count, 1);
            StringAssert.EndsWith(UrduText.Visual("عدالت"), lines[0]);
            var panel = "<b>JUDGMENT</b>\n<color=#E88C7D><b>اپیل منظور کی جاتی ہے۔</b></color>";
            var once = UrduText.ForPanel(panel, text => text.Length, 200);
            Assert.AreEqual("<b>JUDGMENT</b>", once.Split('\n')[0]);
            Assert.AreEqual(once, UrduText.ForPanel(once, text => text.Length, 200));
        }

        [Test]
        public void AnUrduVerdictCarriesUrduHeadingsAndAnEnglishOneIsUnchanged()
        {
            var diary = new CaseDiaryData
            {
                status = "decided", user_side = "appellant",
                verdict = new VerdictData
                {
                    outcome = "acquittal", order = "اپیل منظور کی جاتی ہے۔", provision = "s. 423 CrPC", explanation = "شک کا فائدہ ملزم کو جاتا ہے۔",
                    reasons = new[] { new VerdictReasonData { issue_id = "identification", text = "شناخت ثابت نہیں ہوئی۔" } },
                    feedback = new[] { "ریکارڈ کا حوالہ دیں۔" },
                },
            };
            var text = CaseDiaryFormatter.Format(diary);
            StringAssert.Contains("<b>JUDGMENT</b>\n<b>فیصلہ</b>", text);
            StringAssert.Contains("<b>شناخت</b>\nشناخت ثابت نہیں ہوئی۔", text);
            StringAssert.Contains("<b>FEEDBACK</b>\n<b>رائے</b>", text);
        }
    }
}
