using NUnit.Framework;
using System;
using System.Linq;

namespace NizamEQanoon.Unity.Tests
{
    public class VoiceConfigTests
    {
        [Test]
        public void VoiceDefaultsKeepServicesOptionalAndProvidePakistaniEnglish()
        {
            var config = CourtroomVoiceConfig.Load();

            Assert.AreEqual("en-PK", config.language);
            Assert.Greater(config.timeoutSeconds, 0);
            Assert.IsNotEmpty(config.characterVoices);
            CollectionAssert.AreEquivalent(new[] { "judge_01", "defence_01", "prosecutor_01", "witness_01", "narrator_01", "clerk_01", "accused_01" }, config.characterVoices.Select(profile => profile.characterId));
            // Each part is voiced by the service's casting (simulation/service/app/voice_cast.py, D-411), not a named file.
            Assert.IsTrue(config.characterVoices.All(profile => profile.voice == "cast" && profile.pitch == 1f));
            Assert.IsFalse(config.sttUrl != null && config.sttUrl.Contains("key="));
            Assert.IsFalse(config.ttsUrl != null && config.ttsUrl.Contains("key="));
        }

        [Test]
        public void RecordingWindowAndNetworkTimeoutAreDistinctPositiveSettings()
        {
            // Regression: Microphone.Start length and UnityWebRequest.timeout used to share timeoutSeconds.
            // They cover different phases (record, then request) so they are just two independent values.
            var config = CourtroomVoiceConfig.Load();

            Assert.Greater(config.recordingSeconds, 0);
            Assert.Greater(config.timeoutSeconds, 0);
            Assert.GreaterOrEqual(config.timeoutSeconds, 30,
                "The HTTP timeout must cover a cold STT model load plus transcription of a full window.");
            Assert.LessOrEqual(config.recordingSeconds, 120);
        }

        [Test]
        public void EachTimingSettingHonoursItsOwnEnvironmentOverride()
        {
            // The two windows are set independently; NQ_UNITY_TIMEOUT_SECONDS does not touch the mic
            // window and NQ_UNITY_RECORDING_SECONDS does not touch the request timeout (see the floor
            // guard test for the one intentional interaction).
            var previousRecording = Environment.GetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS");
            var previousTimeout = Environment.GetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS");
            try
            {
                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", "12");
                Environment.SetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS", "70");
                var config = CourtroomVoiceConfig.Load();
                Assert.AreEqual(12, config.recordingSeconds);
                Assert.AreEqual(70, config.timeoutSeconds);
            }
            finally
            {
                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", previousRecording);
                Environment.SetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS", previousTimeout);
            }
        }

        [Test]
        public void RecordingWindowIsClampedAndTheTimeoutFloorTracksAMisconfiguredWindow()
        {
            var previousRecording = Environment.GetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS");
            var previousTimeout = Environment.GetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS");
            try
            {
                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", "7");
                Assert.AreEqual(7, CourtroomVoiceConfig.Load().recordingSeconds);

                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", "600");
                Assert.AreEqual(120, CourtroomVoiceConfig.Load().recordingSeconds, "A huge window is clamped below the server audio cap.");

                // Guard: a hand-set timeout below the mic window is raised to it (a smaller timeout
                // cannot carry a full-length upload). It is a floor, not a coupling of equal values.
                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", "30");
                Environment.SetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS", "10");
                Assert.AreEqual(30, CourtroomVoiceConfig.Load().timeoutSeconds);
            }
            finally
            {
                Environment.SetEnvironmentVariable("NQ_UNITY_RECORDING_SECONDS", previousRecording);
                Environment.SetEnvironmentVariable("NQ_UNITY_TIMEOUT_SECONDS", previousTimeout);
            }
        }
    }
}
