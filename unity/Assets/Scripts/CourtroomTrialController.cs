using System;
using System.Collections;
using System.Linq;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The server decides what is legal and available; this component only renders and submits choices.
    public sealed class CourtroomTrialController : MonoBehaviour
    {
        private const string SessionKey = "NizamEQanoon.TrialSession";
        private ITrialBackend backend;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomPresentation presentation;
        private CourtroomPositions positions;
        private TrialState state;
        private string pendingTextAction;
        private bool choosingObjection;
        private bool reconnecting;
        private bool submitting;
        private bool loading;
        private Transform evidencePoints;

        public bool CanCaptureText => state != null && state.stage != "complete" && !submitting && !string.IsNullOrWhiteSpace(pendingTextAction);
        public TrialState CurrentState => state;
        // Fired once per successful action/load with the resulting state, so an observer (the
        // tutorial) can tell exactly which action just completed from state.events without this
        // controller needing to know anything about tutorials.
        public event Action<TrialState> StateChanged;

        private void OnApplicationPause(bool paused)
        {
            if (!paused && state != null) StartCoroutine(Reconnect());
        }

        public void Initialize(ITrialBackend value, CourtroomEventDispatcher eventDispatcher, CourtroomPresentation ui, CourtroomPositions courtroomPositions)
        {
            backend = value; dispatcher = eventDispatcher; presentation = ui; positions = courtroomPositions;
            presentation.ConfigureTrial(SubmitText, () => StartCoroutine(Create()));
            StartCoroutine(Create());
        }

        private IEnumerator Create()
        {
            if (loading) yield break;
            loading = true;
            presentation.SetTrialLoading();
            TrialState result = null; string error = null;
            var savedSession = PlayerPrefs.GetString(SessionKey, string.Empty);
            if (!string.IsNullOrWhiteSpace(savedSession)) yield return backend.LoadTrial(savedSession, value => result = value, value => error = value);
            if (result == null && !string.IsNullOrWhiteSpace(savedSession) && error != "Trial session not found")
            {
                loading = false;
                presentation.SetTrialUnavailable("Your saved hearing could not be loaded. Press Retry when the service is available. " + error);
                yield break;
            }
            if (result == null)
            {
                error = null;
                yield return backend.CreateTrial(CourtroomPresentation.SelectedDifficulty, value => result = value, value => error = value);
            }
            loading = false;
            if (result == null) { presentation.SetTrialUnavailable($"Could not connect to the hearing service. Start the service, then press Retry. {error}"); yield break; }
            PlayerPrefs.SetString(SessionKey, result.session_id); PlayerPrefs.Save();
            Apply(result, false);
        }

        private void SubmitText(string text)
        {
            if (string.IsNullOrWhiteSpace(pendingTextAction)) { presentation.SetTrialStatus("Choose an available action first."); return; }
            if (submitting) return;
            StartCoroutine(Act(new TrialAction { type = pendingTextAction, text = text }));
        }

        public void Choose(TrialAction action)
        {
            if (action == null || state == null || state.stage == "complete" || submitting) return;
            if (action.type == "OBJECTION_MENU") { choosingObjection = true; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "BACK") { choosingObjection = false; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING")
            {
                pendingTextAction = action.type;
                dispatcher.BeginAdvocateTurn();
                presentation.SetTrialPrompt(action.type == "ASK_QUESTION" ? "YOUR TURN — Ask Sana Tariq a question, then Submit or Speak." : "YOUR TURN — Deliver your closing submission, then Submit or Speak.");
                return;
            }
            if (action.type == "PRESENT_CUSTOM_EXHIBIT")
            {
                presentation.ShowExhibitUploadPanel((filename, caption) => StartCoroutine(Act(new TrialAction { type = "PRESENT_CUSTOM_EXHIBIT", filename = filename, text = caption })));
                return;
            }
            StartCoroutine(Act(action));
        }

        public void InspectEvidence(string evidenceId)
        {
            if (state == null || !state.available_actions.Any(item => item.type == "EXAMINE_EVIDENCE")) { presentation.SetTrialStatus("The court has not made evidence inspection available."); return; }
            StartCoroutine(Act(new TrialAction { type = "EXAMINE_EVIDENCE", evidence_id = evidenceId }));
        }

        public void CallWitness()
        {
            if (state == null || !state.available_actions.Any(item => item.type == "CALL_WITNESS")) { presentation.SetTrialStatus("Calling the witness is not available at this stage."); return; }
            StartCoroutine(Act(new TrialAction { type = "CALL_WITNESS" }));
        }

        private IEnumerator Act(TrialAction action)
        {
            if (state == null || state.stage == "complete") yield break;
            if (submitting) yield break;
            submitting = true;
            TrialState result = null; string error = null;
            presentation.SetTrialStatus("Sending action to the court…");
            presentation.SetTrialWaiting(action.type == "ASK_QUESTION" ? "WITNESS RESPONDING" : "COUNSEL ADDRESSING THE COURT");
            yield return backend.SubmitTrialAction(state.session_id, action, value => result = value, value => error = value);
            submitting = false;
            if (result == null && action.type == "ASK_QUESTION") { presentation.SetTrialPrompt("YOUR TURN — Witness response unavailable. Your question remains in the draft; retry when ready."); presentation.SetTrialStatus(error); yield break; }
            if (result == null) { presentation.SetTrialStatus($"Action was not accepted: {error}. Reconnecting to restore the case…"); StartCoroutine(Reconnect()); yield break; }
            pendingTextAction = null; choosingObjection = false; presentation.ClearTrialDraft(); Apply(result);
            if (action.type == "EXAMINE_EVIDENCE") presentation.ShowEvidence((result.evidence ?? Array.Empty<TrialEvidence>()).FirstOrDefault(item => item.id == action.evidence_id));
            if (action.type == "PRESENT_EVIDENCE") FindFirstObjectByType<EvidencePresentationController>()?.ShowExhibit((result.evidence ?? Array.Empty<TrialEvidence>()).FirstOrDefault(item => item.id == action.evidence_id));
        }

        private IEnumerator Reconnect()
        {
            if (reconnecting || state == null || backend == null || presentation == null) yield break;
            reconnecting = true;
            TrialState result = null; string error = null;
            yield return backend.LoadTrial(state.session_id, value => result = value, value => error = value);
            reconnecting = false;
            if (result == null) { if (presentation != null) presentation.SetTrialUnavailable($"Connection lost. Your saved hearing is preserved. Press Retry to reconnect. {error}"); yield break; }
            Apply(result, false);
            presentation.SetTrialStatus("Connection restored");
        }

        private void Apply(TrialState value, bool replayEvents = true)
        {
            state = value;
            if (state.stage == "complete") { pendingTextAction = null; presentation.ClearTrialDraft(); }
            presentation.SetTrialStage(state.stage);
            RenderInteractionPoints();
            if (replayEvents) foreach (var item in state.events ?? Array.Empty<TrialEvent>()) dispatcher.Dispatch(ToCourtroomEvent(item));
            else
            {
                var witness = FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None).FirstOrDefault(item => item.CharacterId == CourtroomCharacterIds.Witness);
                if (witness != null) witness.SettleAtPosition(state.witness_state == "under_examination" ? CourtroomPositionId.WitnessStand : CourtroomPositionId.WitnessSeat);
            }
            presentation.RestoreTrialHistory(state.history ?? state.events, state.history_truncated);
            if (!replayEvents) FindFirstObjectByType<EvidencePresentationController>()?.ShowExhibit(RestoredExhibit(state));
            presentation.ShowObjectives(state.objectives, state.performance, state.score, state.witness_state, state.feedback?.text, state.difficulty, state.witness_flagged, state.witness_flag_reason);
            presentation.ShowTrialActions(BuildChoices());
            if (state.current_turn == "player") dispatcher.BeginAdvocateTurn();
            if (state.stage != "complete" && !string.IsNullOrWhiteSpace(state.feedback?.text)) presentation.SetTrialStatus($"Procedure points {state.score}: {state.feedback.text}");
            StateChanged?.Invoke(state);
            if (state.stage == "complete") presentation.ReviewTrial(state.history, state.session_id);
        }

        public static TrialEvidence RestoredExhibit(TrialState saved)
        {
            var id = (saved.history ?? Array.Empty<TrialEvent>()).LastOrDefault(item => item.type == "EvidencePresented")?.metadata?.evidence_id;
            var exhibits = saved.evidence ?? Array.Empty<TrialEvidence>();
            return exhibits.FirstOrDefault(item => item.id == id) ?? exhibits.FirstOrDefault(item => item.presented);
        }

        private void RenderInteractionPoints()
        {
            if (evidencePoints == null) evidencePoints = new GameObject("Evidence Interaction Points").transform;
            foreach (Transform child in evidencePoints) Destroy(child.gameObject);
            var basePosition = positions.Get(CourtroomPositionId.EvidencePresentation).position;
            for (var index = 0; index < (state.evidence ?? Array.Empty<TrialEvidence>()).Length; index++)
            {
                var evidence = state.evidence[index]; var point = GameObject.CreatePrimitive(PrimitiveType.Cube);
                point.name = $"Evidence: {evidence.title}"; point.transform.SetParent(evidencePoints); point.transform.position = basePosition + new Vector3((index - 1) * .42f, .006f, .30f); point.transform.localScale = new Vector3(.3f, .012f, .24f);
                point.GetComponent<Renderer>().material.color = evidence.inspected ? new Color(.35f, .75f, .48f) : new Color(.85f, .76f, .45f);
                var item = point.AddComponent<CourtroomInteractable>(); var evidenceId = evidence.id; item.Initialize(evidenceId, () => InspectEvidence(evidenceId));
            }
            var witnessStand = GameObject.Find("Witness Stand") ?? GameObject.Find("WitnessStandTop");
            EnsureInteractionCollider(witnessStand);
            if (witnessStand != null && witnessStand.GetComponent<CourtroomInteractable>() == null) witnessStand.AddComponent<CourtroomInteractable>().Initialize("witness_stand", CallWitness);
            foreach (var objectName in new[] { "Judge Bench", "Defence Table", "Prosecution Table", "Court Entrance" })
            {
                var courtroomObject = GameObject.Find(objectName);
                if (courtroomObject == null) courtroomObject = GameObject.Find(objectName == "Judge Bench" ? "Approved_JudgeDais_LOD0" : objectName == "Defence Table" ? "Approved_CounselDesk_Left_LOD0" : objectName == "Prosecution Table" ? "Approved_CounselDesk_Right_LOD0" : "CourtEntrance");
                if (courtroomObject == null || courtroomObject.GetComponent<CourtroomInteractable>() != null) continue;
                EnsureInteractionCollider(courtroomObject);
                var label = objectName;
                courtroomObject.AddComponent<CourtroomInteractable>().Initialize(objectName.ToLowerInvariant().Replace(" ", "_"), () => presentation.OpenCourtroomPoint(label));
            }
        }

        private static void EnsureInteractionCollider(GameObject item)
        {
            if (item == null || item.GetComponent<Collider>() != null) return;
            var mesh = item.GetComponent<MeshFilter>();
            if (mesh != null) item.AddComponent<MeshCollider>().sharedMesh = mesh.sharedMesh;
        }

        private TrialChoice[] BuildChoices()
        {
            if (choosingObjection)
            {
                var objections = (state.available_actions ?? Array.Empty<TrialActionOption>()).FirstOrDefault(option => option.type == "OBJECTION");
                return (objections?.subtypes ?? Array.Empty<string>()).Select(subtype => new TrialChoice($"Objection: {subtype}", new TrialAction { type = "OBJECTION", subtype = subtype })).Append(new TrialChoice("Back", new TrialAction { type = "BACK" })).ToArray();
            }
            return (state.available_actions ?? Array.Empty<TrialActionOption>()).SelectMany(option =>
            {
                if (option.type == "OBJECTION") return new[] { new TrialChoice("Choose objection", new TrialAction { type = "OBJECTION_MENU" }) };
                if (option.type == "EXAMINE_EVIDENCE" || option.type == "PRESENT_EVIDENCE") return (state.evidence ?? Array.Empty<TrialEvidence>())
                    .Where(item => option.type == "EXAMINE_EVIDENCE" || item.inspected && !item.presented)
                    .Select(item => new TrialChoice($"{option.label}: {item.title}", new TrialAction { type = option.type, evidence_id = item.id })).ToArray();
                return new[] { new TrialChoice(option.label, new TrialAction { type = option.type }) };
            }).ToArray();
        }

        private static CourtroomEvent ToCourtroomEvent(TrialEvent item)
        {
            var type = Enum.TryParse(item.type, out CourtroomEventType parsed) ? parsed : CourtroomEventType.SystemNotice;
            var speaker = string.IsNullOrWhiteSpace(item.speaker_id) ? CourtroomCharacterIds.System : item.speaker_id;
            var camera = speaker == CourtroomCharacterIds.Judge ? CourtroomCameraTarget.Judge : speaker == CourtroomCharacterIds.Witness ? CourtroomCameraTarget.Witness : type == CourtroomEventType.EvidencePresented || type == CourtroomEventType.CustomExhibitPresented ? CourtroomCameraTarget.Evidence : speaker == CourtroomCharacterIds.Defence || type == CourtroomEventType.Objection ? CourtroomCameraTarget.Defence : speaker == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : speaker == CourtroomCharacterIds.Accused ? CourtroomCameraTarget.Accused : CourtroomCameraTarget.WideCourtroom; // speakers get close views; the wide shot introduces the room
            var animation = type == CourtroomEventType.JudgeRuling ? CourtroomAnimationAction.Gavel : type == CourtroomEventType.WitnessCalled ? CourtroomAnimationAction.Stand : type == CourtroomEventType.WitnessReturned ? CourtroomAnimationAction.Sit : type == CourtroomEventType.Objection ? CourtroomAnimationAction.Gesture : CourtroomAnimationAction.Speak;
            return new CourtroomEvent(type, speaker, item.text, camera, animation);
        }
    }

    public sealed class TrialChoice
    {
        public string Label { get; }
        public TrialAction Action { get; }
        public TrialChoice(string label, TrialAction action) { Label = label; Action = action; }
    }
}
