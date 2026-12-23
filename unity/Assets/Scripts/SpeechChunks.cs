using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace NizamEQanoon.Unity
{
    /// <summary>
    /// Splits a line into the sentences it is spoken in (D-415), so the next sentence is synthesised while this one plays
    /// and a long line starts after its first sentence, not after the whole of it. Never splits after a legal or courtesy
    /// abbreviation ("s.", "Art.", "Mr.", "v."), before a number or a lower-case word, or into a piece too short to say.
    /// </summary>
    public static class SpeechChunks
    {
        public const int ShortestPiece = 20;   // characters; a shorter piece ("Yes.", "No, sir.") joins its neighbour
        public const int LongestPiece = 140;   // a longer sentence is said in its clauses, so one long sentence (the charge
                                               // is 296 characters) does not leave the court silent while it is made
        private static readonly Regex ClauseEnd = new Regex(@"(?<=[,;:—–])\s+", RegexOptions.Compiled);

        private static readonly Regex SentenceEnd = new Regex(@"(?<=[.!?۔؟])[""'”’)]*\s+", RegexOptions.Compiled);
        private static readonly HashSet<string> Abbreviations = new HashSet<string>(System.StringComparer.OrdinalIgnoreCase)
        {
            "mr.", "mrs.", "ms.", "dr.", "no.", "nos.", "s.", "ss.", "art.", "arts.", "v.", "vs.", "st.", "rs.", "pw.", "cr.",
            "p.c.", "cr.p.c.", "i.e.", "e.g.", "etc.", "para.", "paras.", "sub.", "cl.", "ord.", "sec.", "o.", "r.", "j.", "c.j.",
        };

        public static List<string> Split(string text)
        {
            var pieces = new List<string>();
            if (string.IsNullOrWhiteSpace(text)) return pieces;
            var start = 0;
            foreach (Match match in SentenceEnd.Matches(text))
            {
                var end = match.Index + match.Length;
                var sentence = text.Substring(start, match.Index - start).Trim();
                var next = end < text.Length ? text[end] : ' ';
                if (EndsWithAbbreviation(sentence) || char.IsDigit(next) || char.IsLower(next)) continue;  // not a sentence end
                if (sentence.Length > 0) pieces.Add(sentence);
                start = end;
            }
            var last = text.Substring(start).Trim();
            if (last.Length > 0) pieces.Add(last);

            // join pieces too short to say on their own: forward, and the last one back
            var joined = new List<string>();
            foreach (var piece in pieces)
            {
                if (joined.Count > 0 && joined[joined.Count - 1].Length < ShortestPiece) joined[joined.Count - 1] += " " + piece;
                else joined.Add(piece);
            }
            if (joined.Count > 1 && joined[joined.Count - 1].Length < ShortestPiece)
            {
                joined[joined.Count - 2] += " " + joined[joined.Count - 1];
                joined.RemoveAt(joined.Count - 1);
            }
            var spoken = new List<string>();
            foreach (var piece in joined) spoken.AddRange(Clauses(piece));
            return spoken;
        }

        // A sentence longer than LongestPiece, cut at the clause boundary (after , ; : or a dash) nearest the limit; each
        // part keeps its punctuation, and no part is shorter than ShortestPiece. A sentence with no boundary stays whole.
        private static IEnumerable<string> Clauses(string sentence)
        {
            var rest = sentence;
            while (rest.Length > LongestPiece)
            {
                var cut = -1;
                foreach (Match boundary in ClauseEnd.Matches(rest))
                {
                    if (boundary.Index < ShortestPiece * 2 || rest.Length - boundary.Index - boundary.Length < ShortestPiece) continue;
                    if (boundary.Index <= LongestPiece || cut < 0) cut = boundary.Index;
                    if (boundary.Index > LongestPiece) break;
                }
                if (cut < 0) break;
                yield return rest.Substring(0, cut).Trim();
                rest = rest.Substring(cut).Trim();
            }
            if (rest.Length > 0) yield return rest;
        }

        private static bool EndsWithAbbreviation(string sentence)
        {
            var space = sentence.LastIndexOf(' ');
            var word = (space < 0 ? sentence : sentence.Substring(space + 1)).TrimStart('(', '"', '\'');
            if (Abbreviations.Contains(word)) return true;
            return word.Length == 2 && char.IsUpper(word[0]) && word[1] == '.';  // an initial: "A. Khan"
        }
    }
}
