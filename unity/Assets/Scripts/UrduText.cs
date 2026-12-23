using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace NizamEQanoon.Unity
{
    // Urdu that arrives at run time (the bench's replies, the recap and the verdict when counsel argues in Urdu,
    // D-406/D-407) made drawable by TextMeshPro, which neither joins Arabic-script letters nor lays text right to left.
    // Shape gives every letter its contextual form (UrduShapingTable, generated from the Unicode Character Database);
    // Visual orders one line for a right-to-left paragraph, keeping Latin words, numbers and [MARKERS] left to right;
    // Wrap breaks a paragraph into lines in reading order, measured by the caller, before each line is turned, because a
    // pre-turned paragraph wrapped by TextMeshPro would put its last words on the first line. Pure: no UnityEngine.
    // Fixed labels keep their offline shaping (gen_urdu_labels.py); this matches it on every one of them.
    public static class UrduText
    {
        public const string RightAligned = "<align=right>";
        private static readonly Regex Tags = new Regex("<[^<>]+>");
        private static readonly Regex Edges = new Regex(@"^((?:<[^<>]+>)*)(.*?)((?:<[^<>]+>)*)$", RegexOptions.Singleline);

        // Precomposed where Unicode has presentation forms for the whole letter, not for the base letter + mark; and the
        // other way for heh goal with hamza (ۂ), which has none: heh goal takes its joined form and the hamza rides on it.
        private static readonly (string, string)[] Compositions =
        {
            ("\u0627\u0653", "\u0622"), ("\u0648\u0654", "\u0624"), ("\u064A\u0654", "\u0626"), ("\u06CC\u0654", "\u0626"),
            ("\u06D2\u0654", "\u06D3"), ("\u06C2", "\u06C1\u0654"),
        };

        private static readonly Dictionary<char, char> Mirrors = new Dictionary<char, char>
        {
            ['('] = ')', [')'] = '(', ['['] = ']', [']'] = '[', ['{'] = '}', ['}'] = '{', ['<'] = '>', ['>'] = '<',
            ['«'] = '»', ['»'] = '«', ['‹'] = '›', ['›'] = '‹',
        };

        /// <summary>True when the text holds an Urdu letter not yet shaped (presentation forms do not count).</summary>
        public static bool HasUrdu(string text) => !string.IsNullOrEmpty(text) && text.Any(Shapable);

        private static bool Shapable(char c) => UrduShapingTable.Forms.ContainsKey(c) || c == '\u06C2' || c == '\u06C3';

        // Marks sit on a letter and are skipped when deciding whether two letters join.
        private static bool Transparent(char c) =>
            (c >= '\u064B' && c <= '\u065F') || c == '\u0670' || (c >= '\u06D6' && c <= '\u06DC') || (c >= '\u06DF' && c <= '\u06E4')
            || c == '\u06E7' || c == '\u06E8' || (c >= '\u06EA' && c <= '\u06ED');

        // D joins on both sides, R to the right (the letter before it) only, U not at all; tatweel joins both ways.
        private static char Joining(char c)
        {
            if (c == '\u0640') return 'D';
            if (c == '\u06C2' || c == '\u06C3') return 'R'; // heh goal with hamza / teh marbuta goal: no presentation forms
            if (!UrduShapingTable.Forms.TryGetValue(c, out var forms)) return 'U';
            if (forms[2] != '\0' || forms[3] != '\0') return 'D';
            return forms[1] != '\0' ? 'R' : 'U';
        }

        private static bool JoinsNext(char c) => Joining(c) == 'D';
        private static bool JoinsPrevious(char c) => Joining(c) == 'D' || Joining(c) == 'R';

        /// <summary>Every letter in its contextual (isolated, initial, medial or final) form; lam + alef as one ligature.</summary>
        public static string Shape(string logical)
        {
            if (string.IsNullOrEmpty(logical)) return logical ?? string.Empty;
            foreach (var (from, to) in Compositions) logical = logical.Replace(from, to);
            var output = new StringBuilder(logical.Length);
            for (var i = 0; i < logical.Length; i++)
            {
                var c = logical[i];
                if (!UrduShapingTable.Forms.TryGetValue(c, out var forms)) { output.Append(c); continue; }
                var previous = Neighbour(logical, i, -1);
                var next = Neighbour(logical, i, +1);
                var joinsPrevious = previous >= 0 && JoinsNext(logical[previous]) && JoinsPrevious(c);
                if (c == '\u0644' && next >= 0 && UrduShapingTable.LamAlef.TryGetValue(logical[next], out var ligature))
                {
                    output.Append(joinsPrevious ? ligature[1] : ligature[0]);
                    for (var mark = i + 1; mark < next; mark++) output.Append(logical[mark]); // marks on the lam stay
                    i = next; // the alef is drawn inside the ligature
                    continue;
                }
                var joinsNext = next >= 0 && JoinsNext(c) && JoinsPrevious(logical[next]);
                var form = joinsPrevious && joinsNext ? forms[3] : joinsPrevious ? forms[1] : joinsNext ? forms[2] : forms[0];
                if (form == '\0') form = joinsPrevious && forms[1] != '\0' ? forms[1] : forms[0];
                output.Append(form == '\0' ? c : form);
            }
            return output.ToString();
        }

        private static int Neighbour(string text, int index, int step)
        {
            for (var j = index + step; j >= 0 && j < text.Length; j += step)
                if (!Transparent(text[j])) return Shapable(text[j]) || text[j] == '\u0640' ? j : -1;
            return -1;
        }

        private enum Kind { Right, Left, Neutral }

        private static Kind Classify(char c)
        {
            if (c >= '0' && c <= '9' || c >= '\u06F0' && c <= '\u06F9' || c >= '\u0660' && c <= '\u0669') return Kind.Left; // numbers read left to right
            if (c >= '\u0600' && c <= '\u06FF' || c >= '\u0750' && c <= '\u077F' || c >= '\uFB50' && c <= '\uFDFF' || c >= '\uFE70' && c <= '\uFEFF') return Kind.Right;
            if (char.IsLetter(c)) return Kind.Left;
            return Kind.Neutral;
        }

        /// <summary>One line, already shaped or not, in the visual (left-to-right drawing) order of a right-to-left
        /// paragraph: runs of Latin words, numbers and markers keep their own order; brackets in Urdu are mirrored.</summary>
        public static string Visual(string line)
        {
            if (string.IsNullOrEmpty(line)) return line ?? string.Empty;
            var shaped = Shape(line);
            // Clusters: a character with the marks that follow it, so a mark stays on its letter when the line is turned.
            var clusters = new List<string>();
            foreach (var c in shaped)
            {
                if (Transparent(c) && clusters.Count > 0) clusters[clusters.Count - 1] += c;
                else clusters.Add(c.ToString());
            }
            var kinds = clusters.Select(cluster => Classify(cluster[0])).ToArray();
            // A neutral between two left-to-right characters joins them ("247/2026", "[A-1]" inside, "s. 161 CrPC");
            // every other neutral takes the paragraph's right-to-left direction.
            var resolved = new Kind[kinds.Length];
            for (var i = 0; i < kinds.Length; i++)
            {
                if (kinds[i] != Kind.Neutral) { resolved[i] = kinds[i]; continue; }
                var before = i - 1; while (before >= 0 && kinds[before] == Kind.Neutral) before--;
                var after = i + 1; while (after < kinds.Length && kinds[after] == Kind.Neutral) after++;
                resolved[i] = before >= 0 && after < kinds.Length && kinds[before] == Kind.Left && kinds[after] == Kind.Left ? Kind.Left : Kind.Right;
            }
            var output = new StringBuilder(shaped.Length);
            for (var end = clusters.Count - 1; end >= 0;)
            {
                if (resolved[end] == Kind.Left)
                {
                    var start = end; while (start > 0 && resolved[start - 1] == Kind.Left) start--;
                    for (var i = start; i <= end; i++) output.Append(clusters[i]);
                    end = start - 1;
                }
                else
                {
                    var cluster = clusters[end];
                    output.Append(cluster.Length == 1 && Mirrors.TryGetValue(cluster[0], out var mirror) ? mirror.ToString() : cluster);
                    end--;
                }
            }
            return output.ToString();
        }

        /// <summary>A paragraph broken into lines in reading order (whole words, each line no wider than width by the
        /// caller's measure of its visual form), each returned in visual order. A width of 0 or less does not wrap.</summary>
        public static List<string> Wrap(string paragraph, Func<string, float> measure, float width)
        {
            var lines = new List<string>();
            if (string.IsNullOrEmpty(paragraph)) { lines.Add(string.Empty); return lines; }
            if (measure == null || width <= 0) { lines.Add(Visual(paragraph)); return lines; }
            var current = string.Empty;
            foreach (var word in paragraph.Split(' '))
            {
                var candidate = current.Length == 0 ? word : current + " " + word;
                if (current.Length > 0 && measure(Visual(candidate)) > width)
                {
                    lines.Add(Visual(current));
                    current = word;
                }
                else current = candidate;
            }
            lines.Add(Visual(current));
            return lines;
        }

        /// <summary>A panel's rich text with every line that holds Urdu shaped, wrapped and right-aligned; other lines,
        /// and lines already done (they start with the right-align tag), are left exactly as they were. Tags at the start
        /// and end of an Urdu line are kept around it; a tag inside one is dropped, since it cannot follow the turned text.</summary>
        public static string ForPanel(string richText, Func<string, float> measure, float width)
        {
            if (!HasUrdu(richText)) return richText;
            var lines = richText.Split('\n');
            for (var i = 0; i < lines.Length; i++)
            {
                var line = lines[i];
                if (line.StartsWith(RightAligned, StringComparison.Ordinal) || !HasUrdu(line)) continue;
                var edges = Edges.Match(line);
                var inner = Tags.Replace(edges.Groups[2].Value, string.Empty);
                var wrapped = Wrap(inner, measure, width);
                var built = new StringBuilder();
                for (var j = 0; j < wrapped.Count; j++)
                {
                    if (j > 0) built.Append('\n');
                    built.Append(RightAligned);
                    if (j == 0) built.Append(edges.Groups[1].Value);
                    built.Append(wrapped[j]);
                    if (j == wrapped.Count - 1) built.Append(edges.Groups[3].Value);
                    built.Append("</align>");
                }
                lines[i] = built.ToString();
            }
            return string.Join("\n", lines);
        }
    }
}
