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
        private bool choosingExhibits;
        private bool reconnecting;
        private bool submitting;
        private bool loading;
        private Transform evidencePoints;
        private Coroutine objectionClock;
        // Holds the objection clock while something the player must read is open (the tutorial sets it).
        public Func<bool> ClockHeld;

        public bool CanCaptureText => state != null && state.stage != "complete" && !submitting && beats == null && !string.IsNullOrWhiteSpace(pendingTextAction);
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
            if (action == null || state == null || state.stage == "complete" || submitting || beats != null) return;
            if (action.type == "EXHIBITS_MENU") { choosingExhibits = true; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "BACK") { choosingExhibits = false; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING")
            {
                pendingTextAction = action.type;
                dispatcher.BeginAdvocateTurn();
                FrameDecision();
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
            presentation.SetTrialWaiting(action.type == "OBJECTION" ? "THE COURT IS RULING" : action.type == "ASK_QUESTION" || action.type == "NO_OBJECTION" ? "WITNESS RESPONDING" : "COUNSEL ADDRESSING THE COURT");
            yield return backend.SubmitTrialAction(state.session_id, action, value => result = value, value => error = value);
            submitting = false;
            if (result == null && action.type == "ASK_QUESTION") { presentation.SetTrialPrompt("YOUR TURN — Witness response unavailable. Your question remains in the draft; retry when ready."); presentation.SetTrialStatus(error); yield break; }
            // The question is still before the witness: no clock restarts, the player chooses again when the court is back.
            if (result == null && (action.type == "OBJECTION" || action.type == "NO_OBJECTION")) { choosingExhibits = false; presentation.ShowTrialActions(BuildChoices()); presentation.SetObjectionWindow("The court is unavailable. The question is still pending: object or let it stand when ready."); presentation.SetTrialStatus(error); yield break; }
            if (result == null) { presentation.SetTrialStatus($"Action was not accepted: {error}. Reconnecting to restore the case…"); StartCoroutine(Reconnect()); yield break; }
            pendingTextAction = null; choosingExhibits = false; presentation.ClearTrialDraft(); Apply(result);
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
            presentation.SetTrialReport(state);
            if (dispatcher != null) { dispatcher.Stage = state.stage; dispatcher.ExaminationPhase = state.examination_phase; }
            if (beats != null) { StopCoroutine(beats); beats = null; voice?.SkipCurrentLine(); }
            if (state.stage == "complete") { pendingTextAction = null; presentation.ClearTrialDraft(); }
            presentation.ShowPhase(state.stage, state.examination_phase);
            RenderInteractionPoints();
            var events = state.events ?? Array.Empty<TrialEvent>();
            if (replayEvents && events.Length > 0) beats = StartCoroutine(PlayBeats(value, events));
            else Settle(value, replayEvents);
        }

        // What follows the court's reply: the record, the score, and the player's move, shown only once every line has played.
        private void Settle(TrialState value, bool replayEvents)
        {
            if (state != value) return;
            presentation.SetTrialStage(state.stage);
            if (!replayEvents)
            {
                var witness = FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None).FirstOrDefault(item => item.CharacterId == CourtroomCharacterIds.Witness);
                if (witness != null) witness.SettleAtPosition(state.witness_state == "under_examination" ? CourtroomPositionId.WitnessStand : CourtroomPositionId.WitnessSeat);
            }
            presentation.RestoreTrialHistory(state.history ?? state.events, state.history_truncated);
            if (!replayEvents) FindFirstObjectByType<EvidencePresentationController>()?.ShowExhibit(RestoredExhibit(state));
            presentation.ShowObjectives(state.objectives, state.performance, state.score, state.witness_state, state.feedback?.text, state.difficulty, state.witness_flagged, state.witness_flag_reason);
            presentation.ShowTrialActions(BuildChoices());
            if (state.current_turn == "player") { dispatcher.BeginAdvocateTurn(); FrameDecision(); }
            StartObjectionWindow();
            if (state.stage != "complete" && !string.IsNullOrWhiteSpace(state.feedback?.text)) presentation.SetTrialStatus($"Procedure points {state.score}: {state.feedback.text}");
            StateChanged?.Invoke(state);
            if (state.stage == "complete") presentation.ReviewTrial(state.history, state.session_id);
            if (state.stage == "complete" && !replayEvents) presentation.ShowHearingReport(); // a finished hearing reopened: its report, as it ended
        }

        // ---- the director (D-410) -------------------------------------------------------------------------------
        // A reply arrives as several events (counsel's objection, the ruling, the witness's answer, the next question). They are
        // played one at a time, as a hearing is watched: a hard cut to whoever speaks, a slow push-in while they speak, held for the
        // spoken line or its reading time, an OBJECTION / SUSTAINED / OVERRULED stamp, and a cut to the objector as the ruling lands.
        // Space, Enter or a click on the room skips a line. The player's move comes up only after the last line.
        private Coroutine beats;
        private bool skipBeat;
        private CourtroomCameraController cameras;
        private CourtroomVoiceController voice;
        public bool IsDirecting => beats != null;
        public void SkipBeat() { if (beats != null) skipBeat = true; }

        private void Update()
        {
            if (beats == null || !Application.isFocused) return; // keys typed in another window must not skip the court (D-410)
            var overUi = UnityEngine.EventSystems.EventSystem.current != null && UnityEngine.EventSystems.EventSystem.current.IsPointerOverGameObject();
            if (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.Return) || Input.GetMouseButtonDown(0) && !overUi) skipBeat = true;
        }

        private IEnumerator PlayBeats(TrialState value, TrialEvent[] events)
        {
            if (cameras == null) cameras = FindFirstObjectByType<CourtroomCameraController>();
            if (voice == null) voice = FindFirstObjectByType<CourtroomVoiceController>();
            presentation.SetTrialWaiting("COURT SPEAKING");
            string previousSpeaker = null;
            foreach (var item in events)
            {
                skipBeat = false;
                var courtroomEvent = ToCourtroomEvent(item);
                dispatcher.Dispatch(courtroomEvent);
                Cut(item, courtroomEvent);
                presentation.RefreshCameraLabel();
                var hold = BeatSeconds(item); var waited = 0f;
                yield return null; // let the voice queue take the line before asking whether it is speaking
                while (!skipBeat && (waited < hold || voice != null && voice.IsNpcSpeaking && waited < 40f)) { waited += Time.deltaTime; yield return null; }
                if (skipBeat) voice?.SkipCurrentLine();
                else if (item.type == "JudgeRuling" && Reaction(previousSpeaker) is CourtroomCameraTarget objector)
                {
                    cameras?.SnapFocus(objector, true); presentation.RefreshCameraLabel();
                    for (waited = 0f; waited < 1.1f && !skipBeat; waited += Time.deltaTime) yield return null;
                }
                previousSpeaker = item.speaker_id;
            }
            skipBeat = false; beats = null;
            Settle(value, true);
        }

        private void Cut(TrialEvent item, CourtroomEvent courtroomEvent)
        {
            if (cameras == null || courtroomEvent.type == CourtroomEventType.SystemNotice) return; // examined exhibits and feedback arrive as notices
            cameras.SnapFocus(courtroomEvent.camera, true);
            if (item.type == "Objection") { presentation.ShowStamp("OBJECTION!", new Color(.83f, .65f, .34f)); cameras.Punch(7f); }
            else if (item.type == "JudgeRuling")
            {
                var outcome = item.metadata?.outcome;
                if (outcome == "sustained") presentation.ShowStamp("SUSTAINED", new Color(.55f, .82f, .62f));
                else if (outcome == "overruled") presentation.ShowStamp("OVERRULED", new Color(.88f, .54f, .48f));
                else if (outcome == "wrong_ground") presentation.ShowStamp("WRONG GROUND", new Color(.88f, .54f, .48f));
                else if (outcome == "reserved") presentation.ShowStamp("RESERVED", new Color(.82f, .86f, .83f));
                if (!string.IsNullOrEmpty(outcome)) cameras.Punch(4f);
            }
            else if (item.type == "Verdict") // the judgment's last word (D-412): the bench, the gavel, and the verdict across the screen
            {
                var acquitted = item.metadata?.outcome == "acquitted";
                presentation.ShowStamp((item.metadata?.headline ?? (acquitted ? "Not guilty" : "Guilty")).ToUpperInvariant(), acquitted ? new Color(.55f, .82f, .62f) : new Color(.88f, .42f, .36f));
                cameras.Punch(9f);
            }
        }

        // A ruling lands on the counsel who objected: their face is the reaction shot.
        private static CourtroomCameraTarget? Reaction(string objector) => objector == CourtroomCharacterIds.Defence ? CourtroomCameraTarget.Defence : objector == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : (CourtroomCameraTarget?)null;

        // A line holds for its spoken length when there is a voice, otherwise for a comfortable reading time.
        public static float BeatSeconds(TrialEvent item)
        {
            if (item.type == "EvidenceExamined" || item.type == "Feedback") return .6f;
            if (item.type == "WitnessCalled" || item.type == "WitnessReturned") return 2.4f;
            if (item.type == "Verdict") return Mathf.Clamp(2.5f + (item.text ?? string.Empty).Split((char[])null, StringSplitOptions.RemoveEmptyEntries).Length / 3.2f, 6f, 24f);
            var words = (item.text ?? string.Empty).Split((char[])null, StringSplitOptions.RemoveEmptyEntries).Length;
            return Mathf.Clamp(.7f + words / 3.2f, 1.8f, 9f);
        }

        // The shot the player decides from (framed on the built player, D-410): the witness about to answer, seen over State
        // counsel's shoulder while his question waits; in cross, the witness from the well with State counsel watching. Faces sit
        // in the upper third, clear of the dock and the dialogue.
        private void FrameDecision()
        {
            if (cameras == null) cameras = FindFirstObjectByType<CourtroomCameraController>();
            if (cameras == null || state == null) return;
            if (state.HasPendingQuestion && state.pending_question.asked_by != "judge") cameras.Frame("Witness - Over State Counsel", ChiefShot, ChiefLook, true);
            else if (state.HasPendingQuestion) cameras.SnapFocus(CourtroomCameraTarget.Judge, true);
            else if (state.examination_phase == "cross" && state.stage != "closing") cameras.Frame("Witness - From the Well", CrossShot, CrossLook, true);
            else return;
            presentation.RefreshCameraLabel();
        }
        public static readonly Vector3 ChiefShot = new Vector3(2.0f, 2.1f, -.9f), ChiefLook = new Vector3(3.7f, 1.65f, 1.5f);
        // Over the defence counsel's shoulder from the well (CourtroomPositionId.CrossExamination), D-410.
        public static readonly Vector3 CrossShot = new Vector3(.15f, 1.8f, -.45f), CrossLook = new Vector3(3.7f, 1.5f, 1.5f);

        public static TrialEvidence RestoredExhibit(TrialState saved)
        {
            var id = (saved.history ?? Array.Empty<TrialEvent>()).LastOrDefault(item => item.type == "EvidencePresented")?.metadata?.evidence_id;
            var exhibits = saved.evidence ?? Array.Empty<TrialEvidence>();
            return exhibits.FirstOrDefault(item => item.id == id) ?? exhibits.FirstOrDefault(item => item.presented);
        }

        // State counsel (or the Court) has put a question: the player objects or lets it stand, against a clock
        // on medium and hard as in a real courtroom, where the witness answers unless counsel is on his feet.
        private void StartObjectionWindow()
        {
            if (objectionClock != null) { StopCoroutine(objectionClock); objectionClock = null; }
            if (liveShots != null) { StopCoroutine(liveShots); liveShots = null; }
            if (state == null || !state.HasPendingQuestion) { presentation.SetObjectionWindow(null); return; }
            var asker = state.pending_question.asked_by == "judge" ? "THE COURT ASKS" : "STATE COUNSEL ASKS";
            var prompt = $"{asker} — \u201c{state.pending_question.text}\u201d";
            presentation.SetObjectionWindow(prompt);
            var seconds = CourtroomPresentation.ObjectionSeconds(state.pending_question.window_seconds); // the player's own setting (D-412)
            presentation.SetDecisionClock(seconds > 0 ? 1f : -1f);
            liveShots = StartCoroutine(LiveShots(state.pending_question.id, state.pending_question.asked_by == "judge", seconds));
            if (seconds > 0) objectionClock = StartCoroutine(ObjectionClock(state.pending_question.id, prompt, seconds));
        }

        // The window runs as live court does (D-410): a bar drains, and silence is an answer - when it empties the witness answers.
        private IEnumerator ObjectionClock(string questionId, string prompt, int seconds)
        {
            var held = false;
            for (var elapsed = 0f; elapsed < seconds;)
            {
                var holding = ClockHeld != null && ClockHeld();
                if (holding != held) { held = holding; presentation.TickObjectionWindow(holding ? $"{prompt}  (the clock waits while the guide is open)" : prompt); }
                if (!holding) elapsed += Time.deltaTime;
                presentation.SetDecisionClock(1f - elapsed / seconds);
                yield return null;
                if (state == null || !state.HasPendingQuestion || state.pending_question.id != questionId) yield break;
            }
            objectionClock = null;
            if (submitting || state == null || !state.HasPendingQuestion || state.pending_question.id != questionId) yield break;
            presentation.SetDecisionClock(0f);
            presentation.SetTrialStatus("No objection: the witness answers.");
            StartCoroutine(Act(new TrialAction { type = "NO_OBJECTION" }));
        }

        // While a question waits, the room stays alive (D-410): the witness about to answer, the one who asked, the bench, and
        // in the last two seconds the witness drawing breath. The first shot holds longest, while the player reads the rail.
        private Coroutine liveShots;
        private IEnumerator LiveShots(string questionId, bool byCourt, int seconds)
        {
            if (cameras == null) cameras = FindFirstObjectByType<CourtroomCameraController>();
            if (cameras == null) yield break;
            var cycle = byCourt
                ? new[] { CourtroomCameraTarget.Judge, CourtroomCameraTarget.Prosecution, CourtroomCameraTarget.Witness }
                : new[] { CourtroomCameraTarget.Prosecution, CourtroomCameraTarget.Judge, CourtroomCameraTarget.Witness };
            var started = Time.time; var shot = -1; var nextCut = started + 3.6f; var finalShot = false;
            while (state != null && state.HasPendingQuestion && state.pending_question.id == questionId && !submitting && beats == null)
            {
                var left = seconds > 0 ? seconds - (Time.time - started) : float.MaxValue;
                if (!finalShot && left < 2.3f && (ClockHeld == null || !ClockHeld())) { finalShot = true; cameras.SnapFocus(CourtroomCameraTarget.Witness, true); presentation.RefreshCameraLabel(); }
                else if (!finalShot && Time.time >= nextCut)
                {
                    shot = (shot + 1) % cycle.Length;
                    if (cycle[shot] == CourtroomCameraTarget.Witness) FrameDecision(); else cameras.SnapFocus(cycle[shot], true);
                    presentation.RefreshCameraLabel(); nextCut = Time.time + 2.7f;
                }
                yield return null;
            }
            liveShots = null;
        }

        public static string GroundLabel(string ground) => ground == "LEADING" ? "Leading" : ground == "HEARSAY" ? "Hearsay" : ground == "SPECULATION" ? "Speculation" : ground == "IRRELEVANT" ? "Irrelevant" : ground == "ARGUMENTATIVE" ? "Argumentative" : ground == "BEYOND_SCOPE" ? "Beyond the cross" : ground;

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

        // The dock shows what counsel can do now, in plain verbs (D-410): a pending question offers its grounds directly, as
        // counsel rises with "Objection, leading", and every exhibit action sits behind one Exhibits button.
        private static bool IsExhibitAction(TrialActionOption option) => option.type == "EXAMINE_EVIDENCE" || option.type == "PRESENT_EVIDENCE" || option.type == "PRESENT_CUSTOM_EXHIBIT";

        private TrialChoice[] BuildChoices()
        {
            var options = state.available_actions ?? Array.Empty<TrialActionOption>();
            if (choosingExhibits)
                return options.Where(IsExhibitAction).SelectMany(ExhibitChoices).Append(new TrialChoice("Back", new TrialAction { type = "BACK" })).ToArray();
            var choices = new System.Collections.Generic.List<TrialChoice>();
            var exhibitsAdded = false;
            foreach (var option in options)
            {
                if (option.type == "OBJECTION") choices.AddRange((option.subtypes ?? Array.Empty<string>()).Select(subtype => new TrialChoice($"Objection: {GroundLabel(subtype)}", new TrialAction { type = "OBJECTION", subtype = subtype })));
                else if (IsExhibitAction(option)) { if (state.HasPendingQuestion) continue; // the question is answered first
                    if (!exhibitsAdded) choices.Add(new TrialChoice("Exhibits", new TrialAction { type = "EXHIBITS_MENU" })); exhibitsAdded = true; }
                else choices.Add(new TrialChoice(option.label, new TrialAction { type = option.type }));
            }
            return choices.ToArray();
        }

        private TrialChoice[] ExhibitChoices(TrialActionOption option)
        {
            if (option.type == "PRESENT_CUSTOM_EXHIBIT") return new[] { new TrialChoice(option.label, new TrialAction { type = option.type }) };
            return (state.evidence ?? Array.Empty<TrialEvidence>())
                .Where(item => option.type == "EXAMINE_EVIDENCE" || item.inspected && !item.presented)
                .Select(item => new TrialChoice($"{option.label}: {item.title}", new TrialAction { type = option.type, evidence_id = item.id })).ToArray();
        }

        private static CourtroomEvent ToCourtroomEvent(TrialEvent item)
        {
            var type = Enum.TryParse(item.type, out CourtroomEventType parsed) ? parsed : CourtroomEventType.SystemNotice;
            var speaker = string.IsNullOrWhiteSpace(item.speaker_id) ? CourtroomCharacterIds.System : item.speaker_id;
            if (item.type == "SystemNotice" && speaker == CourtroomCharacterIds.System) speaker = CourtroomCharacterIds.Narrator; // the court's notices are narrated (D-412)
            var camera = speaker == CourtroomCharacterIds.Judge ? CourtroomCameraTarget.Judge : speaker == CourtroomCharacterIds.Witness ? CourtroomCameraTarget.Witness : speaker == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : type == CourtroomEventType.EvidencePresented || type == CourtroomEventType.CustomExhibitPresented ? CourtroomCameraTarget.Evidence : speaker == CourtroomCharacterIds.Defence || type == CourtroomEventType.Objection ? CourtroomCameraTarget.Defence : speaker == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : speaker == CourtroomCharacterIds.Accused ? CourtroomCameraTarget.Accused : CourtroomCameraTarget.WideCourtroom; // speakers get close views; the wide shot introduces the room
            var animation = type == CourtroomEventType.JudgeRuling ? CourtroomAnimationAction.Gavel : type == CourtroomEventType.WitnessCalled ? CourtroomAnimationAction.Stand : type == CourtroomEventType.WitnessReturned ? CourtroomAnimationAction.Sit : type == CourtroomEventType.Objection ? CourtroomAnimationAction.Gesture : CourtroomAnimationAction.Speak;
            var beat = item.metadata?.beat;
            return new CourtroomEvent(type, speaker, item.text, camera, animation,
                string.IsNullOrEmpty(beat) ? null : new System.Collections.Generic.Dictionary<string, string> { ["beat"] = beat });
        }
    }

    public sealed class TrialChoice
    {
        public string Label { get; }
        public TrialAction Action { get; }
        public TrialChoice(string label, TrialAction action) { Label = label; Action = action; }
    }
}
