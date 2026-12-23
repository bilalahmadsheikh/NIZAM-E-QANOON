using NUnit.Framework;
using System.IO;
using System.Linq;
using UnityEngine;

namespace NizamEQanoon.Unity.Tests
{
    public class SpeechChunksTests
    {
        [Test]
        public void ALineIsSpokenInItsSentences()
        {
            var pieces = SpeechChunks.Split("I saw a man leave the building at night. He walked quickly towards the car park. I did not see where he went after that.");
            Assert.AreEqual(3, pieces.Count);
            Assert.AreEqual("He walked quickly towards the car park.", pieces[1]);
        }

        [Test]
        public void ALegalAbbreviationANumberOrAnInitialNeverEndsASentence()
        {
            var text = "The accused is examined under s. 342 of the Code, and Art. 133 of the Order gives counsel the right to cross-examine. Mr. Khan was told of it by A. Rashid on the same day.";
            var pieces = SpeechChunks.Split(text);
            Assert.AreEqual(2, pieces.Count, string.Join(" | ", pieces));
            Assert.That(pieces[0], Does.StartWith("The accused is examined under s. 342"));
            Assert.That(pieces[1], Does.StartWith("Mr. Khan was told of it by A. Rashid"));
        }

        [Test]
        public void AShortSentenceJoinsItsNeighbourAndNothingIsLost()
        {
            var text = "Yes. I was there that night, standing near the stairs on the first floor. No.";
            var pieces = SpeechChunks.Split(text);
            Assert.That(pieces.All(p => p.Length >= SpeechChunks.ShortestPiece), string.Join(" | ", pieces));
            Assert.AreEqual(text, string.Join(" ", pieces));
        }

        [Test]
        public void UrduSentencesSplitAtTheirOwnFullStop()
        {
            var text = "میں اس رات عمارت کی سیڑھیوں کے پاس کھڑی تھی اور میں نے ایک آدمی کو دیکھا۔ میں اس کا چہرہ نہیں دیکھ سکی کیونکہ وہاں بہت اندھیرا تھا۔";
            Assert.AreEqual(2, SpeechChunks.Split(text).Count);
        }

        [Test]
        public void ALongSentenceIsSaidInItsClausesWithNothingLostOrReordered()
        {
            var charge = "Ahmed Khan, hear the charge. That on the fourteenth of January 2026, between ten past eight and twenty-five to nine in the evening, at his office in Lahore, you committed qatl-i-amd of Bilal Hussain, by inflicting on him a stab wound of which he died: an offence punishable under section 302 of the Pakistan Penal Code, 1860. Do you plead guilty, or have you a defence to make?";
            var pieces = SpeechChunks.Split(charge);
            Assert.That(pieces.All(p => p.Length <= SpeechChunks.LongestPiece && p.Length >= SpeechChunks.ShortestPiece), string.Join(" | ", pieces));
            Assert.AreEqual(charge, string.Join(" ", pieces));
            Assert.That(pieces.Take(pieces.Count - 1).All(p => ",;:.?!".Contains(p[p.Length - 1])), "every piece ends at a boundary");
            Assert.AreEqual("section 302 of the Pakistan Penal Code, 1860.", pieces.First(p => p.Contains("302")).Substring(pieces.First(p => p.Contains("302")).IndexOf("section")), "a number is never cut from its section");
        }

        [Test]
        public void AnEmptyLineHasNothingToSay()
        {
            Assert.IsEmpty(SpeechChunks.Split("  "));
        }

        [System.Serializable] private class ChunkCase { public string text; public string[] pieces; }
        [System.Serializable] private class ChunkFixture { public ChunkCase[] cases; }

        // D-415: the voice service prepares the case file's sentences before a hearing asks for them, so it must split a line
        // exactly as the client does; app/speech_chunks.py is held to the same file (tests/test_voice_cast.py).
        [Test]
        public void TheClientSplitsEveryLineExactlyAsTheVoiceServiceDoes()
        {
            var path = Path.Combine(Application.dataPath, "..", "..", "simulation", "service", "tests", "fixtures", "speech_chunks.json");
            if (!File.Exists(path)) Assert.Ignore("the service's fixture is not beside this project: " + path);
            var fixture = JsonUtility.FromJson<ChunkFixture>(File.ReadAllText(path));
            Assert.That(fixture.cases.Length, Is.GreaterThan(10));
            foreach (var item in fixture.cases)
                CollectionAssert.AreEqual(item.pieces, SpeechChunks.Split(item.text), item.text);
        }
    }
}
