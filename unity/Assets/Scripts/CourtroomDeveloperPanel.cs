using System.Linq;
using UnityEngine;
using UnityEngine.UI;

namespace NizamEQanoon.Unity
{
    // Deliberately excluded from non-development players; enables 3D presentation checks without backend calls.
    public sealed class CourtroomDeveloperPanel : MonoBehaviour
    {
        public void Initialize(CourtroomEventDispatcher dispatcher, CourtroomVoiceController voice = null)
        {
            // Fixtures are useful for developers but must never cover the player's turn controls.
            if ((!Debug.isDebugBuild && !Application.isEditor) || System.Environment.GetEnvironmentVariable("NQ_UNITY_SHOW_FIXTURES") != "1") return;
            var canvas = new GameObject("Courtroom Developer Panel", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster)).GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            var events = CourtroomEventFixtures.DemoSequence().ToArray();
            for (var index = 0; index < events.Length; index++) CreateButton(canvas.transform, font, events[index], index, dispatcher);
            if (voice != null) CreateDiagnostics(canvas.transform, font, voice);
        }

        private static void CreateDiagnostics(Transform parent, Font font, CourtroomVoiceController voice)
        {
            var label = new GameObject("Voice Diagnostics", typeof(Text)).GetComponent<Text>(); label.transform.SetParent(parent, false); label.rectTransform.anchorMin = label.rectTransform.anchorMax = new Vector2(0, 1); label.rectTransform.sizeDelta = new Vector2(520, 28); label.rectTransform.anchoredPosition = new Vector2(270, -24); label.font = font; label.fontSize = 13; label.color = Color.cyan; label.alignment = TextAnchor.MiddleLeft; StartUpdating(label, voice);
        }
        private static void StartUpdating(Text label, CourtroomVoiceController voice) { label.gameObject.AddComponent<VoiceDiagnosticsLabel>().Initialize(voice); }

        private sealed class VoiceDiagnosticsLabel : MonoBehaviour { private CourtroomVoiceController voice; private Text label; public void Initialize(CourtroomVoiceController value) { voice = value; label = GetComponent<Text>(); } private void Update() { label.text = voice.DevelopmentDiagnostics; } }

        private static void CreateButton(Transform parent, Font font, CourtroomEvent courtroomEvent, int index, CourtroomEventDispatcher dispatcher)
        {
            var root = new GameObject($"Debug {courtroomEvent.type}", typeof(Image), typeof(Button));
            root.transform.SetParent(parent, false);
            var rect = root.GetComponent<RectTransform>(); rect.anchorMin = rect.anchorMax = new Vector2(1, 1); rect.sizeDelta = new Vector2(160, 28); rect.anchoredPosition = new Vector2(-95, -30 - index * 32);
            root.GetComponent<Image>().color = new Color(.16f, .16f, .16f, .9f);
            var label = new GameObject("Label", typeof(Text)).GetComponent<Text>(); label.transform.SetParent(root.transform, false); label.rectTransform.anchorMin = Vector2.zero; label.rectTransform.anchorMax = Vector2.one; label.font = font; label.fontSize = 13; label.alignment = TextAnchor.MiddleCenter; label.color = Color.white; label.text = courtroomEvent.type.ToString();
            root.GetComponent<Button>().onClick.AddListener(() => dispatcher.Dispatch(courtroomEvent));
        }
    }
}
