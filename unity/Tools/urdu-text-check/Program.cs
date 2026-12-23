using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NizamEQanoon.Unity;

// Checks UrduText and the Case Diary's Urdu verdict outside Unity. Exit code 0 when every check passes.
internal static class Program
{
    private static int failures;

    private static void Check(bool condition, string name, string detail = "")
    {
        if (condition) return;
        failures++;
        Console.WriteLine($"FAIL {name} {detail}");
    }

    private static string Codes(string text) => string.Join(" ", text.Select(c => ((int)c).ToString("x4")));

    private static int Main(string[] args)
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".."));
        if (args.Length > 0) root = args[0];
        // --label URDU...: print each label as CourtroomUrduLabels.cs holds it (presentation forms, visual order, escaped),
        // for a new fixed label when arabic_reshaper is not at hand; the fixed-label check below proves the two agree.
        if (args.Length > 2 && args[1] == "--label")
        {
            foreach (var text in args.Skip(2)) Console.WriteLine(string.Concat(UrduText.Visual(text).Select(c => c < 128 ? c.ToString() : $"\\u{(int)c:x4}")));
            return 0;
        }

        // 1. The offline shaping of every fixed label (arabic_reshaper + python-bidi, gen_urdu_labels.py) is the oracle.
        var labels = File.ReadAllLines(Path.Combine(root, "Assets", "Scripts", "CourtroomUrduLabels.cs"))
            .Select(line => Regex.Match(line, "^\\s*\\[\"(.+?)\"\\] = \"(.+?)\", // (.+)$")).Where(match => match.Success).ToList();
        Check(labels.Count >= 50, "labels read", labels.Count.ToString());
        var matched = 0;
        foreach (var label in labels)
        {
            var expected = Regex.Unescape(label.Groups[2].Value);
            var actual = UrduText.Visual(label.Groups[3].Value.Trim());
            if (actual == expected) matched++;
            else Check(false, "label " + label.Groups[1].Value, $"\n  expected {Codes(expected)}\n  actual   {Codes(actual)}");
        }
        Console.WriteLine($"fixed labels: {matched} of {labels.Count} identical to the offline shaping");

        // 2. Latin words, numbers and markers keep their order inside an Urdu line; brackets around them survive.
        var mixed = UrduText.Visual("ضابطہ فوجداری کی دفعہ 161 کے تحت [CRPC-161] یہ بیان محدود ہے۔");
        Check(mixed.Contains("161"), "number kept", mixed);
        Check(mixed.Contains("[CRPC-161]"), "marker kept left to right with its brackets", mixed);
        Check(UrduText.Visual("وکیل نے A-1 کا حوالہ دیا").Contains("A-1"), "record id kept");
        Check(UrduText.Visual("اپیل 247/2026 میں").Contains("247/2026"), "case number kept");
        Check(!UrduText.HasUrdu(mixed), "a turned line holds no unshaped letter");
        Check(UrduText.Visual("Section 161 CrPC") == "Section 161 CrPC", "an English line drawn as it is");

        // 3. Wrapping happens in reading order: the first line drawn holds the paragraph's first word.
        var paragraph = "عدالت اس نتیجے پر پہنچی ہے کہ استغاثہ اپنا مقدمہ معقول شک سے بالاتر ثابت نہیں کر سکا۔";
        var lines = UrduText.Wrap(paragraph, text => text.Length, 24);
        Check(lines.Count > 1, "wrapped", lines.Count.ToString());
        Check(lines.All(line => line.Length <= 24 || !line.Contains(' ')), "each line within width");
        Check(lines[0].EndsWith(UrduText.Visual("عدالت")), "first line drawn ends (at its right) with the first word", Codes(lines[0]));
        Check(lines[lines.Count - 1].StartsWith(UrduText.Visual("سکا۔")), "last line begins (at its left) with the last word", Codes(lines[lines.Count - 1]));
        Check(UrduText.Wrap(paragraph, null, 0).Count == 1, "no measure, no wrap");
        var izafat = UrduText.Visual("نقطۂ نظر");
        Check(!izafat.Contains('\u06C2') && izafat.Contains('\u0654') && izafat.Contains('\uFBA7'), "ۂ drawn as joined heh goal with its hamza after it", Codes(izafat));
        Check(izafat.IndexOf('\u0654') == izafat.IndexOf('\uFBA7') + 1, "the hamza follows its letter in drawing order", Codes(izafat));

        // 4. A panel: English lines untouched, Urdu lines right-aligned with their edge tags, and doing it twice changes nothing.
        var panel = "<b>JUDGMENT</b>\n<color=#E88C7D><b>اپیل منظور کی جاتی ہے۔</b></color>\nHearing 1: opened 2026-12-22";
        var once = UrduText.ForPanel(panel, text => text.Length, 200);
        var parts = once.Split('\n');
        Check(parts[0] == "<b>JUDGMENT</b>" && parts[2] == "Hearing 1: opened 2026-12-22", "English lines untouched", once);
        Check(parts[1].StartsWith(UrduText.RightAligned + "<color=#E88C7D><b>") && parts[1].EndsWith("</b></color></align>"), "edge tags kept", parts[1]);
        Check(UrduText.ForPanel(once, text => text.Length, 200) == once, "idempotent");
        Check(UrduText.ForPanel("No Urdu here.\nNone.", text => text.Length, 10) == "No Urdu here.\nNone.", "no Urdu, no change");

        // 5. The Case Diary: an Urdu verdict carries Urdu headings and issue names; an English one is as before.
        var english = Diary(new VerdictData
        {
            outcome = "acquittal", order = "Appeal allowed.", provision = "s. 423 CrPC", explanation = "The doubt goes to the accused.",
            reasons = new[] { new VerdictReasonData { issue_id = "identification", text = "Identification was not proved." } },
            feedback = new[] { "Cite the record." },
        });
        var englishText = CaseDiaryFormatter.Format(english);
        Check(englishText.Contains("<b>JUDGMENT</b>") && englishText.Contains("<b>Identification.</b> Identification was not proved."), "English verdict unchanged", englishText);
        Check(!UrduText.HasUrdu(englishText), "no Urdu in an English diary");
        var urdu = Diary(new VerdictData
        {
            outcome = "acquittal", order = "اپیل منظور کی جاتی ہے۔", provision = "s. 423 CrPC", explanation = "شک کا فائدہ ملزم کو جاتا ہے۔",
            reasons = new[] { new VerdictReasonData { issue_id = "identification", text = "شناخت ثابت نہیں ہوئی۔" }, new VerdictReasonData { issue_id = "custom_issue", text = "یہ ثابت نہیں ہوا۔" } },
            feedback = new[] { "ریکارڈ کا حوالہ دیں۔" },
        });
        var urduText = CaseDiaryFormatter.Format(urdu);
        Check(urduText.Contains("<b>JUDGMENT</b>\n<b>فیصلہ</b>"), "Urdu judgment heading", urduText);
        Check(urduText.Contains("<b>شناخت</b>\nشناخت ثابت نہیں ہوئی۔"), "Urdu issue name on its own line", urduText);
        Check(urduText.Contains("<b>Custom issue</b>\nیہ ثابت نہیں ہوا۔"), "an issue with no Urdu name keeps its English one", urduText);
        Check(urduText.Contains("<b>FEEDBACK</b>\n<b>رائے</b>"), "Urdu feedback heading", urduText);
        var drawn = UrduText.ForPanel(urduText, text => text.Length, 60);
        Check(!drawn.Split('\n').Any(line => UrduText.HasUrdu(line)), "every Urdu line of the diary is shaped", drawn);

        // 6. Optional: every Urdu string in a folder of hearing records (private; counts only are printed).
        if (args.Length > 1) Corpus(args[1]);

        Console.WriteLine(failures == 0 ? "all checks passed" : $"{failures} checks failed");
        return failures == 0 ? 0 : 1;
    }

    private static void Corpus(string folder)
    {
        var strings = new List<string>();
        void Walk(System.Text.Json.JsonElement element)
        {
            switch (element.ValueKind)
            {
                case System.Text.Json.JsonValueKind.Object: foreach (var property in element.EnumerateObject()) Walk(property.Value); break;
                case System.Text.Json.JsonValueKind.Array: foreach (var item in element.EnumerateArray()) Walk(item); break;
                case System.Text.Json.JsonValueKind.String: var value = element.GetString(); if (UrduText.HasUrdu(value)) strings.Add(value); break;
            }
        }
        foreach (var file in Directory.EnumerateFiles(folder, "*.json", SearchOption.AllDirectories))
            Walk(System.Text.Json.JsonDocument.Parse(File.ReadAllText(file)).RootElement);
        var left = new Dictionary<char, int>();
        var characters = 0;
        foreach (var text in strings)
        {
            var drawn = UrduText.ForPanel(text.Replace("<", "‹").Replace(">", "›"), line => line.Length, 70);
            characters += text.Length;
            foreach (var c in drawn.Where(c => c >= '\u0600' && c <= '\u06FF')) left[c] = left.TryGetValue(c, out var n) ? n + 1 : 1;
            Check(UrduText.ForPanel(drawn, line => line.Length, 70) == drawn, "corpus idempotent");
        }
        Console.WriteLine($"corpus: {strings.Count} Urdu strings, {characters} characters; unshaped Arabic-block characters left: " +
                          (left.Count == 0 ? "none" : string.Join(", ", left.OrderByDescending(pair => pair.Value).Select(pair => $"U+{(int)pair.Key:X4} x{pair.Value}"))));
    }

    private static CaseDiaryData Diary(VerdictData verdict) => new CaseDiaryData
    {
        status = "decided", user_side = "appellant", verdict = verdict,
        issues = Array.Empty<DiaryIssueData>(), hearings = Array.Empty<DiaryHearingData>(),
    };
}
