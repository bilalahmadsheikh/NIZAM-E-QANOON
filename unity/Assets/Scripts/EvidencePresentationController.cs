using UnityEngine;
using TMPro;

namespace NizamEQanoon.Unity
{
    // Receives already-adjudicated evidence events; it never decides admissibility.
    public sealed class EvidencePresentationController : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomEventDispatcher dispatcher;
        private GameObject evidence;
        private TextMeshPro exhibitLabel;
        public bool IsVisible => evidence != null && evidence.activeSelf;
        public void Initialize(CourtroomSimulation value, CourtroomPositions positions)
        {
            simulation = value; simulation.EventRaised += Present;
            CreateEvidence(positions);
        }
        public void Initialize(CourtroomSimulation value, CourtroomEventDispatcher eventDispatcher, CourtroomPositions positions)
        {
            Initialize(value, positions); dispatcher = eventDispatcher; dispatcher.Dispatched += Present;
        }
        private void CreateEvidence(CourtroomPositions positions)
        {
            evidence = GameObject.CreatePrimitive(PrimitiveType.Cube); evidence.name = "Presented Evidence";
            evidence.transform.position = positions.Get(CourtroomPositionId.EvidencePresentation).position + Vector3.up * .006f;
            evidence.transform.localScale = new Vector3(.42f, .008f, .30f); evidence.GetComponent<Renderer>().material.color = new Color(.85f, .76f, .45f); evidence.SetActive(false);
        }
        private void OnDestroy() { if (simulation != null) simulation.EventRaised -= Present; if (dispatcher != null) dispatcher.Dispatched -= Present; }
        public void Present(CourtroomEvent courtroomEvent) { if (courtroomEvent.type == CourtroomEventType.EvidencePresented) evidence.SetActive(true); }
        public void ShowExhibit(TrialEvidence item)
        {
            if (item == null || evidence == null) return;
            evidence.SetActive(true);
            evidence.GetComponent<Renderer>().material.color = item.kind == "image" ? new Color(.72f, .81f, .86f) : new Color(.92f, .88f, .73f);
            if (exhibitLabel == null)
            {
                var root = new GameObject("Exhibit title", typeof(TextMeshPro));
                root.transform.SetParent(transform, false);
                exhibitLabel = root.GetComponent<TextMeshPro>();
                exhibitLabel.enableAutoSizing = true; exhibitLabel.fontSizeMin = .08f; exhibitLabel.fontSizeMax = .22f; exhibitLabel.overflowMode = TextOverflowModes.Ellipsis; exhibitLabel.color = Color.black;
                exhibitLabel.alignment = TextAlignmentOptions.Center;
                exhibitLabel.rectTransform.sizeDelta = new Vector2(.39f, .27f);
                exhibitLabel.richText = false;
            }
            exhibitLabel.transform.SetPositionAndRotation(evidence.transform.position + Vector3.up * .006f, Quaternion.Euler(90, 0, 0));
            exhibitLabel.text = item.title + "\n\n" + item.summary;
        }
    }
}
