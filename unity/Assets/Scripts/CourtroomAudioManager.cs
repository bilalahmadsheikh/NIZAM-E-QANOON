using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // One owner for mix levels; new ambience/music/SFX can use these channels without changing voice code.
    public sealed class CourtroomAudioManager : MonoBehaviour
    {
        private AudioSource voice; private AudioSource music; private AudioSource sfx; private AudioSource ambient;
        public bool IsVoicePlaying => voice != null && voice.isPlaying;
        public float VoiceVolume { get => voice.volume; set => SetVolume(voice, value); }
        // The player's music level (Settings) times the scene's own gain, so a fade never touches the saved setting (D-414).
        private float musicLevel = 1f, musicGain;
        private Coroutine musicFade;
        public float MusicVolume
        {
            get => musicLevel;
            set { musicLevel = Mathf.Clamp01(value); PlayerPrefs.SetFloat("NizamEQanoon." + music.name, musicLevel); PlayerPrefs.Save(); music.volume = musicLevel * musicGain; }
        }
        public bool IsMusicPlaying => music != null && music.isPlaying;
        /// <summary>Loop a clip on the music channel, fading in to `gain` (D-414: the prologue's drone).</summary>
        public void PlayMusic(AudioClip clip, float gain, float fadeSeconds)
        {
            if (clip == null) return;
            if (music.clip != clip || !music.isPlaying) { music.clip = clip; music.loop = true; musicGain = 0f; music.volume = 0f; music.Play(); }
            FadeMusic(gain, fadeSeconds);
        }
        /// <summary>Fade the music to `gain`; at zero it stops.</summary>
        public void FadeMusic(float gain, float seconds)
        {
            if (music == null) return;
            if (musicFade != null) StopCoroutine(musicFade);
            musicFade = StartCoroutine(Fade(Mathf.Clamp01(gain), Mathf.Max(.01f, seconds)));
        }
        private IEnumerator Fade(float target, float seconds)
        {
            var from = musicGain; var began = Time.unscaledTime;
            while (Time.unscaledTime - began < seconds)
            {
                musicGain = Mathf.Lerp(from, target, (Time.unscaledTime - began) / seconds);
                music.volume = musicLevel * musicGain;
                yield return null;
            }
            musicGain = target; music.volume = musicLevel * musicGain;
            if (target <= 0f) music.Stop();
            musicFade = null;
        }
        public float SfxVolume { get => sfx.volume; set => SetVolume(sfx, value); }
        public float AmbientVolume { get => ambient.volume; set => SetVolume(ambient, value); }

        public void Initialize()
        {
            voice = CreateChannel("Voice"); music = CreateChannel("Music"); sfx = CreateChannel("SFX"); ambient = CreateChannel("Ambient");
            musicLevel = music.volume; music.volume = 0f; // silent until a scene asks for music
        }
        public void PlayVoice(AudioClip clip, float pitch)
        {
            if (clip == null) return; voice.pitch = Mathf.Clamp(pitch, .5f, 2f); voice.PlayOneShot(clip);
        }
        public void StopVoice() { voice.Stop(); }
        private static void SetVolume(AudioSource source, float value)
        {
            source.volume = Mathf.Clamp01(value);
            PlayerPrefs.SetFloat("NizamEQanoon." + source.name, source.volume);
            PlayerPrefs.Save();
        }
        private AudioSource CreateChannel(string name)
        {
            var source = new GameObject("Audio " + name).AddComponent<AudioSource>(); source.transform.SetParent(transform, false);
            source.playOnAwake = false; source.mute = false; source.spatialBlend = 0f; source.volume = PlayerPrefs.GetFloat("NizamEQanoon." + source.name, 1f);
            return source;
        }
    }
}
