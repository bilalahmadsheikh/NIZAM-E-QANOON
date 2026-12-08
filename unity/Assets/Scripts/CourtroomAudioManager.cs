using UnityEngine;

namespace NizamEQanoon.Unity
{
    // One owner for mix levels; new ambience/music/SFX can use these channels without changing voice code.
    public sealed class CourtroomAudioManager : MonoBehaviour
    {
        private AudioSource voice; private AudioSource music; private AudioSource sfx; private AudioSource ambient;
        public bool IsVoicePlaying => voice != null && voice.isPlaying;
        public float VoiceVolume { get => voice.volume; set => SetVolume(voice, value); }
        public float MusicVolume { get => music.volume; set => SetVolume(music, value); }
        public float SfxVolume { get => sfx.volume; set => SetVolume(sfx, value); }
        public float AmbientVolume { get => ambient.volume; set => SetVolume(ambient, value); }

        public void Initialize()
        {
            voice = CreateChannel("Voice"); music = CreateChannel("Music"); sfx = CreateChannel("SFX"); ambient = CreateChannel("Ambient");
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
