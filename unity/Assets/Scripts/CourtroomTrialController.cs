using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // The server decides what is legal and available; this component only renders and submits choices.
    public sealed class CourtroomTrialController : MonoBehaviour
    {
        private static string SessionKey => TrialCases.SessionKey;
        private ITrialBackend backend;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomPresentation presentation;
        private CourtroomPositions positions;
        private TrialState state;
        private bool choosingExhibits;
        private bool reconnecting;
        private bool submitting;
        private bool loading;
        private Transform evidencePoints;

        // A move the player makes while the court is speaking waits for the lines to end; an objection never waits (D-429).
        private readonly List<TrialEvent> lines = new List<TrialEvent>();
        private readonly HashSet<string> heard = new HashSet<string>();
        private readonly Dictionary<string, LawCardData> laws = new Dictionary<string, LawCardData>();
        private TrialAction waitingMove, waitingInterruption;
        private Coroutine letItStand;
        // What the player has just said, already shown and spoken while the court works on its reply (D-454).
        private TrialEvent said;
        private string working;

        /// <summary>What the player may write or say now: a question, the Court's question, or a closing.</summary>
        private string TextAction => state == null || state.stage == "complete" ? null
            : state.Option("SUBMIT_CLOSING") != null ? "SUBMIT_CLOSING" : state.Option("ASK_QUESTION") is TrialActionOption ask && ask.enabled ? "ASK_QUESTION" : null;
        public bool CanCaptureText => TextAction != null && !submitting;
        /// <summary>Counsel may speak whenever the hearing has something they could say, whoever holds the floor (D-431).</summary>
        public bool CanSpeak => state != null && state.stage != "complete" && (TextAction != null || state.Option("OBJECTION") != null || state.Option("RULE") != null);
        public bool SpeaksAsJudge => state != null && state.IsJudge;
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
            presentation.ConfigureLive(Object, Rule, Ask, ReadLaw, () => StartCoroutine(AskAdviser()));
            CourtLanguage.Changed -= SpeakAnew; CourtLanguage.Changed += SpeakAnew;
            StartCoroutine(Create());
        }
        private void OnDestroy() => CourtLanguage.Changed -= SpeakAnew;

        // The court's language can be changed at any moment (D-435): the record is read again in it, or, while someone is
        // speaking, they finish and everything from the next line is in it.
        private void SpeakAnew()
        {
            if (state == null || presentation == null) return;
            if (submitting || beats != null) { presentation.SetTrialStatus("The court will speak it from the next line."); return; }
            StartCoroutine(Reconnect("The court now speaks " + new[] { "Urdu and English together", "Urdu", "English" }[CourtLanguage.Index] + "."));
        }

        public static string SetupKey => TrialCases.SetupKey;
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
                yield return backend.CreateTrial(TrialSetup.Selected(), value => result = value, value => error = value);
            }
            loading = false;
            if (result == null) { presentation.SetTrialUnavailable($"Could not connect to the hearing service. Start the service, then press Retry. {error}"); yield break; }
            PlayerPrefs.SetString(SessionKey, result.session_id); PlayerPrefs.SetString(SetupKey, $"{result.role}|{result.length}"); PlayerPrefs.Save();
            CourtroomCharacterIds.Player = result.PlayerId; CourtroomCharacterIds.UseCast(result.cast); dispatcher.SeatPlayer(result.PlayerId);
            Apply(result, false);
        }

        private void SubmitText(string text)
        {
            var type = TextAction;
            if (type == null) { presentation.SetTrialStatus("There is nothing to say at this moment."); return; }
            if (string.IsNullOrWhiteSpace(text)) { presentation.SetTrialStatus(type == "SUBMIT_CLOSING" ? "Write or speak your closing first." : "Write or speak your question first."); return; }
            Move(new TrialAction { type = type, text = text });
        }

        /// <summary>A question from the player's own file, put as it stands (D-429).</summary>
        public void Ask(TrialQuestion question)
        {
            if (question == null) return;
            if (TextAction != "ASK_QUESTION") { presentation.SetTrialStatus("You can put a question when the witness is yours."); return; }
            Move(new TrialAction { type = "ASK_QUESTION", question_id = question.id, text = question.text });
        }

        // The player's own move: sent at once in a silence, or as soon as the lines now being spoken end.
        private void Move(TrialAction action)
        {
            if (state == null || state.stage == "complete") return;
            if (submitting || beats != null) { waitingMove = action; presentation.SetTrialStatus("You will be heard when the speaker finishes. " + CourtroomTouch.Hurry); return; }
            StartCoroutine(Act(action));
        }

        public void Choose(TrialAction action)
        {
            if (action == null || state == null || state.stage == "complete") return;
            if (action.type == "EXHIBITS_MENU") { choosingExhibits = true; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "BACK") { choosingExhibits = false; presentation.ShowTrialActions(BuildChoices()); return; }
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING") { presentation.FocusDraft(); return; }
            if (action.type == "PUT_CIRCUMSTANCES" || action.type == "PRONOUNCE")
            {
                var option = state.Option(action.type);
                presentation.ShowDecision(option, (subtype, choices) => Move(new TrialAction { type = option.type, subtype = subtype, choices = choices }));
                return;
            }
            if (action.type == "PRESENT_CUSTOM_EXHIBIT")
            {
                presentation.ShowExhibitUploadPanel((filename, caption) => Move(new TrialAction { type = "PRESENT_CUSTOM_EXHIBIT", filename = filename, text = caption }));
                return;
            }
            Move(action);
        }

        public void InspectEvidence(string evidenceId)
        {
            if (state == null || state.Option("EXAMINE_EVIDENCE") == null) { presentation.SetTrialStatus("The court has not made evidence inspection available."); return; }
            Move(new TrialAction { type = "EXAMINE_EVIDENCE", evidence_id = evidenceId });
        }

        public void CallWitness()
        {
            if (state == null || state.Option("CALL_WITNESS") == null) { presentation.SetTrialStatus("Calling the witness is not available at this stage."); return; }
            Move(new TrialAction { type = "CALL_WITNESS" });
        }

        // ---- live objections and rulings (D-429) -----------------------------------------------------------------
        // Counsel rise the moment they hear something wrong. The grounds are on screen all through a witness; one pressed
        // while the question is being asked is in time, one pressed during the answer is ruled on as late, as in court.

        /// <summary>The question an objection made now would be taken to: the one last heard in the room, or null.</summary>
        private string QuestionInTheAir()
        {
            if (state == null) return null;
            if (state.HasPendingQuestion && heard.Contains(state.pending_question.id)) return state.pending_question.id;
            var last = state.last_question;
            return last != null && !string.IsNullOrEmpty(last.id) && !last.objected && heard.Contains(last.id) ? last.id : null;
        }

        public bool CanObject => state != null && !state.IsJudge && state.Option("OBJECTION") is TrialActionOption option && option.enabled && QuestionInTheAir() != null && waitingInterruption == null;

        /// <summary>Which rulings the Judge can make now: on an objection, or stepping in on counsel's question or an answer.</summary>
        public string[] OpenRulings()
        {
            if (state == null || !state.IsJudge || waitingInterruption != null || !(state.Option("RULE") is TrialActionOption option)) return Array.Empty<string>();
            var aloud = state.HasPendingQuestion && heard.Contains(state.pending_question.id);
            var answered = state.last_question != null && heard.Contains(state.last_question.id ?? string.Empty);
            return (option.subtypes ?? Array.Empty<string>()).Where(item => item == "STRIKE" ? answered : aloud && (!state.HasRulingRequest || beats == null)).ToArray();
        }

        public void Object(string ground)
        {
            if (!CanObject) { presentation.SetTrialStatus("There is no question before the witness to object to."); return; }
            groundAwaitedUntil = 0f;
            Interrupt(new TrialAction { type = "OBJECTION", subtype = ground, question_id = QuestionInTheAir() }, "OBJECTION!", CourtroomPresentation.StampBrass);
        }

        // "Objection!" and no more: the Court asks on what ground, and the witness waits for the answer.
        private float groundAwaitedUntil;
        public bool GroundAwaited => Time.time < groundAwaitedUntil;

        public bool CanCall(string call) => state != null && (state.IsJudge ? Array.IndexOf(OpenRulings(), call) >= 0
            : CanObject && (state.Option("OBJECTION").subtypes ?? Array.Empty<string>()).Contains(call));

        /// <summary>Act on an objection or a ruling said aloud. False when it can bite on nothing now, so the words are kept as words.</summary>
        public bool Call(string call)
        {
            if (string.IsNullOrEmpty(call) || state == null) return false;
            if (call == "OBJECTION" && CanObject) { groundAwaitedUntil = Time.time + 8f; presentation.ShowStamp("OBJECTION!", CourtroomPresentation.StampBrass); presentation.SetTrialStatus("On what ground? Say it, or press one."); return true; }
            if (!CanCall(call)) return false;
            if (state.IsJudge) Rule(call); else Object(call);
            return true;
        }

        public void Rule(string ruling)
        {
            if (Array.IndexOf(OpenRulings(), ruling) < 0) { presentation.SetTrialStatus("There is nothing before you to rule on in that way."); return; }
            Interrupt(new TrialAction { type = "RULE", subtype = ruling }, null, default);
        }

        // Whoever is speaking stops, the player is on their feet, and the ruling is played before what was left unsaid.
        private void Interrupt(TrialAction action, string stamp, Color color)
        {
            StopWaiting();
            if (beats != null) { StopCoroutine(beats); beats = null; }
            FindVoice()?.ClearQueue();
            if (stamp != null) { presentation.ShowStamp(stamp, color); stamped = true; FindCameras()?.SnapFocus(TargetFor(state.PlayerId), true); cameras?.Punch(7f); presentation.RefreshCameraLabel(); }
            if (submitting) { waitingInterruption = action; RefreshLive(); return; } // the witness was already being answered to the Court
            StartCoroutine(Act(action));
        }

        // Nobody objected: the question has been heard, a breath passes, and the witness answers. No clock is shown and nothing waits
        // on the player, except a guide that is teaching them, a question the Judge is writing, or a window that is not in front.
        public const float Breath = .8f, JudgeBreath = 1.5f;
        /// <summary>Holds the witness's answer while something is being taught (the tutorial sets it).</summary>
        public Func<bool> Held;
        private bool Holding => Held != null && Held() || state.IsJudge && presentation.IsDrafting || voice != null && (voice.IsRecording || voice.IsReading) || GroundAwaited || !Application.isFocused && !CourtroomAutomation.Active;
        private void StopWaiting() { if (letItStand != null) { StopCoroutine(letItStand); letItStand = null; } }
        private IEnumerator LetItStand(string questionId)
        {
            for (var waited = 0f; waited < (state.IsJudge ? JudgeBreath : Breath);) { if (!Holding) waited += Time.deltaTime; yield return null; }
            letItStand = null;
            if (submitting || state == null || !state.HasPendingQuestion || state.pending_question.id != questionId || state.HasRulingRequest) yield break;
            StartCoroutine(Act(new TrialAction { type = "NO_OBJECTION" }));
        }

        private int failures;
        private IEnumerator Act(TrialAction action)
        {
            if (state == null || state.stage == "complete" || submitting) yield break;
            submitting = true; StopWaiting(); RefreshLive();
            TrialState result = null; string error = null;
            if (action.type != "NO_OBJECTION") // an answer nobody objected to simply follows
            {
                presentation.SetTrialStatus("Sending action to the court…");
                presentation.SetTrialWaiting(working = action.type == "OBJECTION" ? "THE COURT IS RULING" : action.type == "ASK_QUESTION" ? "WITNESS RESPONDING" : "THE COURT IS HEARING YOU");
            }
            SayOwn(action);
            yield return backend.SubmitTrialAction(state.session_id, action, value => result = value, value => error = value);
            submitting = false;
            if (result == null) { yield return Failed(action, error); yield break; }
            failures = 0; choosingExhibits = false;
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING") presentation.ClearTrialDraft();
            Apply(result);
            if (action.type == "EXAMINE_EVIDENCE") presentation.ShowEvidence((result.evidence ?? Array.Empty<TrialEvidence>()).FirstOrDefault(item => item.id == action.evidence_id));
            if (action.type == "PRESENT_EVIDENCE") FindFirstObjectByType<EvidencePresentationController>()?.ShowExhibit((result.evidence ?? Array.Empty<TrialEvidence>()).FirstOrDefault(item => item.id == action.evidence_id));
        }

        // Counsel's own words need nobody's leave: they are heard as they are sent, and the reply is prepared meanwhile (D-454).
        private void SayOwn(TrialAction action)
        {
            if (beats != null || action.type != "ASK_QUESTION" && action.type != "SUBMIT_CLOSING" || string.IsNullOrWhiteSpace(action.text)) return;
            said = new TrialEvent { type = state.IsJudge ? "JudgeSpeak" : "StudentSpeak", speaker_id = state.PlayerId, text = action.text.Trim(), metadata = new TrialEventMetadata() };
            lines.Insert(0, said); ownFrame = Time.frameCount;
            beats = StartCoroutine(PlayLines());
        }

        /// <summary>Where a reply repeats the line the player has already been heard to say; -1 when it does not.</summary>
        public static int SaidAlready(TrialEvent[] events, TrialEvent own) => own == null ? -1
            : Array.FindIndex(events, item => item.type == own.type && item.speaker_id == own.speaker_id && (item.text ?? string.Empty).Trim() == own.text);

        private IEnumerator Failed(TrialAction action, string error)
        {
            waitingInterruption = null;
            if (said != null) { lines.Remove(said); said = null; if (beats != null) { StopCoroutine(beats); beats = null; } voice?.ClearQueue(); }
            if (action.type == "ASK_QUESTION" || action.type == "SUBMIT_CLOSING")
            {
                Settle(state, true);
                presentation.SetTrialPrompt("The court could not answer. Your words are still in the draft; send them again when ready."); presentation.SetTrialStatus(error);
                yield break;
            }
            if (action.type == "OBJECTION" || action.type == "RULE" || action.type == "NO_OBJECTION")
            {
                if (lines.Count > 0) { beats = StartCoroutine(PlayLines()); presentation.SetTrialStatus($"The court could not hear that. {error}"); yield break; }
                // The question is still before the witness. The court is tried again, a little later each time.
                Settle(state, true); StopWaiting(); failures++;
                presentation.SetTrialStatus($"The court is unavailable; trying again shortly. {error}");
                yield return new WaitForSeconds(Mathf.Min(20f, 3f * failures));
                if (!submitting && beats == null && state.HasPendingQuestion && !state.HasRulingRequest) Settle(state, true);
                yield break;
            }
            presentation.SetTrialStatus($"Not accepted: {error}"); StartCoroutine(Reconnect($"Not accepted: {error}"));
        }

        private IEnumerator Reconnect(string reason = null)
        {
            if (reconnecting || state == null || backend == null || presentation == null) yield break;
            reconnecting = true;
            TrialState result = null; string error = null;
            yield return backend.LoadTrial(state.session_id, value => result = value, value => error = value);
            reconnecting = false;
            if (result == null) { if (presentation != null) presentation.SetTrialUnavailable($"Connection lost. Your saved hearing is preserved. Press Retry to reconnect. {error}"); yield break; }
            Apply(result, false);
            presentation.SetTrialStatus(reason ?? "Connection restored"); // the hearing is back; why a move was refused is what the player needs
        }

        private void Apply(TrialState value, bool replayEvents = true)
        {
            state = value;
            presentation.SetTrialReport(state);
            foreach (var card in state.law_cards ?? Array.Empty<LawCardData>()) if (!string.IsNullOrEmpty(card?.id)) laws[card.id] = card;
            if (dispatcher != null) { dispatcher.Stage = state.stage; dispatcher.ExaminationPhase = state.examination_phase; }
            if (state.stage == "complete") presentation.ClearTrialDraft();
            presentation.ShowPhase(state.stage, state.examination_phase);
            RenderInteractionPoints();
            StopWaiting();
            var events = state.events ?? Array.Empty<TrialEvent>();
            if (!replayEvents)
            {
                if (beats != null) { StopCoroutine(beats); beats = null; voice?.ClearQueue(); }
                lines.Clear(); waitingMove = null; said = null;
                if (state.HasPendingQuestion) heard.Add(state.pending_question.id);
                presentation.ListLaws(laws.Values.ToArray());
                Settle(value, false);
                return;
            }
            var own = SaidAlready(events, said); said = null;
            if (own >= 0) // heard already: only the law it names and the question it became are new
            {
                NameLaws(events[own]);
                if (!string.IsNullOrEmpty(events[own].metadata?.question_id)) heard.Add(events[own].metadata.question_id);
            }
            lines.InsertRange(0, events.Where((item, index) => index != own)); // a ruling comes before the lines the objection cut short
            if (beats != null && lines.Count > 0) voice?.Expect(ToCourtroomEvent(lines[0]));
            if (waitingInterruption != null)
            {
                // Pressed a moment before the answer came back: it is taken to the question the player heard.
                var action = waitingInterruption; waitingInterruption = null;
                if (Array.Exists(state.available_actions ?? Array.Empty<TrialActionOption>(), item => item.type == action.type && item.enabled)) { StartCoroutine(Act(action)); return; }
            }
            if (beats == null && lines.Count > 0) beats = StartCoroutine(PlayLines());
            else if (beats == null) Settle(value, true);
            RefreshLive();
        }

        // What follows the court's reply: the record, the score, and the player's move, shown only once every line has played.
        private void Settle(TrialState value, bool replayEvents)
        {
            if (state != value) return;
            presentation.SetTrialStage(state.stage);
            if (!replayEvents) dispatcher?.SettleWitnesses(state);
            presentation.RestoreTrialHistory(state.history ?? state.events, state.history_truncated);
            if (!replayEvents) FindFirstObjectByType<EvidencePresentationController>()?.ShowExhibit(RestoredExhibit(state));
            presentation.ShowObjectives(state.objectives, state.performance, state.score, state.witness_state, state.feedback?.text, state.difficulty, state.witness_flagged, state.witness_flag_reason);
            presentation.ShowTrialActions(BuildChoices());
            var writing = TextAction;
            var ownTurn = state.current_turn == "player" && !state.HasPendingQuestion;
            if (ownTurn && state.IsJudge && state.stage != "complete") dispatcher.BeginAdvocateTurn(); // the Bench looks out over the whole court
            else if (ownTurn && (state.stage == "examination" || state.stage == "closing" || state.stage == "preparation")) { dispatcher.BeginAdvocateTurn(); FrameDecision(); }
            if (writing != null) presentation.SetTrialPrompt(DraftPrompt(writing));
            if (state.HasRulingRequest) presentation.SetObjectionWindow($"RULE — {(state.ruling_request.by == "prosecution" ? "State counsel" : "Defence counsel")} objects: {GroundLabel(state.ruling_request.ground).ToLowerInvariant()}. Sustain it, or overrule it.");
            else if (state.HasPendingQuestion && writing == null) presentation.SetObjectionWindow("The witness is about to answer. Object at any moment.");
            else if (state.stage != "complete" && !string.IsNullOrWhiteSpace(state.feedback?.text)) presentation.SetTrialStatus($"Procedure points {state.score}: {state.feedback.text}");
            presentation.ShowNotes(state); StartCoroutine(ReadHints(state));
            StateChanged?.Invoke(state);
            RefreshLive();
            if (state.stage == "complete") { if (!state.IsJudge) presentation.ReviewTrial(state.history, state.session_id); if (!replayEvents) presentation.ShowHearingReport(); return; } // a finished hearing reopened: its report, as it ended
            if (waitingMove != null) { var move = waitingMove; waitingMove = null; if (state.Option(move.type) is TrialActionOption open && open.enabled) { StartCoroutine(Act(move)); return; } }
            if (state.HasPendingQuestion && !state.HasRulingRequest && !submitting) { StopWaiting(); letItStand = StartCoroutine(LetItStand(state.pending_question.id)); }
        }

        private string DraftPrompt(string type) => type == "SUBMIT_CLOSING" ? "YOUR CLOSING — Address the Court on the evidence. Type it, or press Speak."
            : state.IsJudge ? "THE COURT MAY ASK — Put your own question, or let counsel go on."
            : $"YOUR WITNESS — Ask {WitnessName()} a question. Type it, press Speak, or take one from your notes.";
        private string WitnessName() => (state.cast ?? Array.Empty<TrialCastMember>()).FirstOrDefault(item => item.id == state.witness_id)?.name ?? "the witness";

        /// <summary>Show again what the player can do now (the tutorial calls it when it ends).</summary>
        public void RefreshMoves() { if (state != null && beats == null && !submitting) Settle(state, true); }
        private void RefreshLive() => presentation.RefreshLive(state, CanObject, OpenRulings());

        // ---- the law and the player's notes (D-429) -----------------------------------------------------------------
        private void NameLaws(TrialEvent item)
        {
            foreach (var id in Ids(item.metadata?.law_ids)) if (laws.TryGetValue(id, out var card)) { if (string.IsNullOrEmpty(card.named_by)) card.named_by = item.speaker_id; presentation.ShowLaw(card); }
            foreach (var reference in Ids(item.metadata?.law_lookup)) ReadLaw(reference);
        }
        private static IEnumerable<string> Ids(string value) => (value ?? string.Empty).Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries).Select(id => id.Trim());
        private void ReadLaw(string reference)
        {
            if (laws.TryGetValue(reference, out var known)) { presentation.ShowLaw(known); return; }
            StartCoroutine(backend.GetLaw(reference, card => { if (string.IsNullOrEmpty(card?.id)) return; laws[card.id] = card; presentation.ShowLaw(card); },
                error => Debug.LogWarning($"No text for {reference}: {error}"))); // a law the corpus does not hold is not guessed at (INV-1)
        }

        private IEnumerator ReadHints(TrialState forState)
        {
            if (forState.stage == "complete" || !presentation.NotesOpen) yield break;
            HintSheetData sheet = null;
            yield return backend.GetHints(forState.session_id, false, value => sheet = value, error => Debug.LogWarning($"No hints: {error}"));
            if (sheet != null && state == forState) { KeepLaws(sheet); presentation.ShowHints(sheet, null); }
        }
        public void ReadHintsNow() { if (state != null) StartCoroutine(ReadHints(state)); }

        private bool advising;
        private IEnumerator AskAdviser()
        {
            if (advising || state == null) yield break;
            advising = true; presentation.ShowHints(null, "The adviser is reading the record…");
            HintSheetData sheet = null; string error = null; var asked = state;
            yield return backend.GetHints(asked.session_id, true, value => sheet = value, value => error = value);
            advising = false;
            if (sheet != null) { KeepLaws(sheet); presentation.ShowHints(sheet, null); } else presentation.ShowHints(null, error ?? "The adviser is unavailable.");
        }
        private void KeepLaws(HintSheetData sheet) { foreach (var hint in sheet.hints ?? Array.Empty<TrialHint>()) foreach (var card in hint.law ?? Array.Empty<LawCardData>()) if (!string.IsNullOrEmpty(card?.id) && !laws.ContainsKey(card.id)) laws[card.id] = card; }

        // ---- the director (D-410) -------------------------------------------------------------------------------
        // A reply arrives as several events (counsel's objection, the ruling, the witness's answer, the next question). They are
        // played one at a time, as a hearing is watched: a hard cut to whoever speaks, a slow push-in while they speak, held for the
        // spoken line or its reading time, an OBJECTION / SUSTAINED / OVERRULED stamp, and a cut to the objector as the ruling lands.
        // Space, Enter or a click on the room skips a line.
        private Coroutine beats;
        private bool skipBeat, stamped;
        private int ownFrame = -1; // the key or click that sent the player's words does not also skip them
        private CourtroomCameraController cameras;
        private CourtroomVoiceController voice;
        private CourtroomCameraController FindCameras() => cameras != null ? cameras : cameras = FindFirstObjectByType<CourtroomCameraController>();
        private CourtroomVoiceController FindVoice() => voice != null ? voice : voice = FindFirstObjectByType<CourtroomVoiceController>();
        public bool IsDirecting => beats != null;
        private void OnEnable() => CourtroomInteractable.Speaking = () => beats != null; // a click then hurries the speaker and opens nothing
        private void OnDisable() => CourtroomInteractable.Speaking = null;
        public void SkipBeat() { if (beats != null) skipBeat = true; }

        private void Update()
        {
            if (beats == null || !Application.isFocused || Time.frameCount == ownFrame) return; // keys typed in another window must not skip the court (D-410)
            var typing = presentation != null && presentation.IsTyping;
            if (!typing && (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.Return)) || CourtroomTouch.PressedCourt) skipBeat = true;
        }

        private IEnumerator PlayLines()
        {
            FindCameras(); FindVoice();
            presentation.SetTrialWaiting("COURT SPEAKING");
            string previousSpeaker = null;
            while (lines.Count > 0)
            {
                var item = lines[0]; lines.RemoveAt(0);
                yield return PlayLine(item, previousSpeaker);
                previousSpeaker = item.speaker_id;
            }
            skipBeat = false; beats = null;
            if (submitting) { presentation.SetTrialWaiting(working); RefreshLive(); yield break; } // the player has spoken; the reply is on its way
            Settle(state, true);
        }

        private IEnumerator PlayLine(TrialEvent item, string previousSpeaker)
        {
            skipBeat = false;
            if (!string.IsNullOrEmpty(item.metadata?.phase)) dispatcher.ExaminationPhase = item.metadata.phase; // the phase this line was said in
            var courtroomEvent = ToCourtroomEvent(item);
            dispatcher.Dispatch(courtroomEvent);
            if (lines.Count > 0) voice?.Expect(ToCourtroomEvent(lines[0]));
            Cut(item, courtroomEvent);
            presentation.RefreshCameraLabel();
            NameLaws(item);
            if (!string.IsNullOrEmpty(item.metadata?.question_id) && item.type != "Objection" && item.type != "JudgeRuling") heard.Add(item.metadata.question_id);
            RefreshLive();
            var hold = BeatSeconds(item); var waited = 0f;
            yield return null; // let the voice queue take the line before asking whether it is speaking
            while (!skipBeat && (waited < hold || voice != null && voice.IsNpcSpeaking && waited < 60f)) { waited += Time.deltaTime; yield return null; }
            if (skipBeat) voice?.SkipCurrentLine();
            else if (item.type == "WitnessCalled") // the room watches the witness come to the box
            {
                if (dispatcher.WitnessWalking) { cameras?.SnapFocus(CourtroomCameraTarget.WideCourtroom, true); presentation.RefreshCameraLabel(); }
                for (waited = 0f; waited < 9f && !skipBeat && dispatcher.WitnessWalking; waited += Time.deltaTime) yield return null;
            }
            else if (item.type == "JudgeRuling" && Reaction(previousSpeaker) is CourtroomCameraTarget objector)
            {
                cameras?.SnapFocus(objector, true); presentation.RefreshCameraLabel();
                for (waited = 0f; waited < 1.1f && !skipBeat; waited += Time.deltaTime) yield return null;
            }
        }

        private void Cut(TrialEvent item, CourtroomEvent courtroomEvent)
        {
            if (cameras == null || courtroomEvent.type == CourtroomEventType.SystemNotice) return; // examined exhibits and feedback arrive as notices
            cameras.SnapFocus(courtroomEvent.camera, true);
            if (item.type == "Objection") { if (!stamped) { presentation.ShowStamp("OBJECTION!", CourtroomPresentation.StampBrass); cameras.Punch(7f); } stamped = false; } // the player's own is stamped as they press it
            else if (item.type == "JudgeRuling")
            {
                var outcome = item.metadata?.outcome;
                if (outcome == "sustained") presentation.ShowStamp("SUSTAINED", new Color(.55f, .82f, .62f));
                else if (outcome == "overruled") presentation.ShowStamp("OVERRULED", new Color(.88f, .54f, .48f));
                else if (outcome == "wrong_ground") presentation.ShowStamp("WRONG GROUND", new Color(.88f, .54f, .48f));
                else if (outcome == "too_late") presentation.ShowStamp("TOO LATE", new Color(.88f, .54f, .48f));
                else if (outcome == "struck") presentation.ShowStamp("STRUCK OUT", new Color(.55f, .82f, .62f));
                else if (outcome == "disallowed") presentation.ShowStamp("DISALLOWED", new Color(.88f, .54f, .48f));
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
            if (state.stage != "examination") return;
            if (state.role == "prosecution") cameras.Frame("Witness - Over State Counsel", ChiefShot, ChiefLook, true);
            else if (state.role == "defence" && !state.HasPendingQuestion) cameras.Frame("Witness - From the Well", CrossShot, CrossLook, true);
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

        public static string GroundLabel(string ground) => ground == "LEADING" ? "Leading" : ground == "HEARSAY" ? "Hearsay" : ground == "SPECULATION" ? "Speculation" : ground == "IRRELEVANT" ? "Irrelevant" : ground == "ARGUMENTATIVE" ? "Argumentative" : ground == "BEYOND_SCOPE" ? "Beyond the cross" : ground == "INADMISSIBLE" ? "Inadmissible" : ground;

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
        }

        private static void EnsureInteractionCollider(GameObject item)
        {
            if (item == null || item.GetComponent<Collider>() != null) return;
            // A built player joins the still scenery and does not keep its meshes, so there the box around the thing is what is clicked.
            var mesh = item.GetComponent<MeshFilter>(); if (mesh == null || mesh.sharedMesh == null) return;
            if (mesh.sharedMesh.isReadable) { item.AddComponent<MeshCollider>().sharedMesh = mesh.sharedMesh; return; }
            var box = item.AddComponent<BoxCollider>(); box.isTrigger = true; var around = item.GetComponent<Renderer>().localBounds; box.center = around.center; box.size = around.size;
        }

        // The dock shows what counsel can do now, in plain verbs (D-410): a pending question offers its grounds directly, as
        // counsel rises with "Objection, leading", and every exhibit action sits behind one Exhibits button.
        private static bool IsExhibitAction(TrialActionOption option) => option.type == "EXAMINE_EVIDENCE" || option.type == "PRESENT_EVIDENCE" || option.type == "PRESENT_CUSTOM_EXHIBIT";

        private TrialChoice[] BuildChoices()
        {
            var options = state.available_actions ?? Array.Empty<TrialActionOption>();
            if (choosingExhibits)
                return options.Where(IsExhibitAction).SelectMany(ExhibitChoices).Append(new TrialChoice("Back", new TrialAction { type = "BACK" })).ToArray();
            var choices = new List<TrialChoice>();
            var exhibitsAdded = false;
            foreach (var option in options)
            {
                // Objections and rulings are the bar at the foot of the screen, and words are the writing row: neither is a card (D-429).
                if (option.type == "OBJECTION" || option.type == "RULE" || option.type == "ASK_QUESTION" || option.type == "SUBMIT_CLOSING") continue;
                if (option.type == "NO_OBJECTION" && (Held == null || !Held())) continue; // silence says it, unless the guide is holding the witness
                if (IsExhibitAction(option)) { if (!exhibitsAdded) choices.Add(new TrialChoice("Exhibits", new TrialAction { type = "EXHIBITS_MENU" })); exhibitsAdded = true; }
                else choices.Add(new TrialChoice(option.label, new TrialAction { type = option.type }, option.note, option.enabled));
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

        private static CourtroomCameraTarget TargetFor(string speaker) => speaker == CourtroomCharacterIds.Judge ? CourtroomCameraTarget.Judge : CourtroomCharacterIds.IsWitness(speaker) ? CourtroomCameraTarget.Witness
            : speaker == CourtroomCharacterIds.Prosecution ? CourtroomCameraTarget.Prosecution : speaker == CourtroomCharacterIds.Defence ? CourtroomCameraTarget.Defence
            : speaker == CourtroomCharacterIds.Accused ? CourtroomCameraTarget.Accused : CourtroomCameraTarget.WideCourtroom; // speakers get close views; the wide shot introduces the room

        private static CourtroomEvent ToCourtroomEvent(TrialEvent item)
        {
            var type = Enum.TryParse(item.type, out CourtroomEventType parsed) ? parsed : CourtroomEventType.SystemNotice;
            var speaker = string.IsNullOrWhiteSpace(item.speaker_id) ? CourtroomCharacterIds.System : item.speaker_id;
            if (item.type == "SystemNotice" && speaker == CourtroomCharacterIds.System) speaker = CourtroomCharacterIds.Narrator; // the court's notices are narrated (D-412)
            var camera = type == CourtroomEventType.EvidencePresented || type == CourtroomEventType.CustomExhibitPresented ? CourtroomCameraTarget.Evidence : TargetFor(speaker);
            var animation = type == CourtroomEventType.JudgeRuling ? CourtroomAnimationAction.Gavel : type == CourtroomEventType.WitnessCalled ? CourtroomAnimationAction.Stand : type == CourtroomEventType.WitnessReturned ? CourtroomAnimationAction.Sit : type == CourtroomEventType.Objection ? CourtroomAnimationAction.Gesture : CourtroomAnimationAction.Speak;
            var metadata = new Dictionary<string, string>();
            if (!string.IsNullOrEmpty(item.metadata?.beat)) metadata["beat"] = item.metadata.beat;
            if (!string.IsNullOrEmpty(item.metadata?.witness_id)) metadata["witness_id"] = item.metadata.witness_id;
            return new CourtroomEvent(type, speaker, item.text, camera, animation, metadata.Count == 0 ? null : metadata);
        }
    }

    public sealed class TrialChoice
    {
        public string Label { get; }
        public TrialAction Action { get; }
        public string Note { get; }
        /// <summary>Whether it can be taken now. One that cannot stays on the rail, quiet, with its reason as the note.</summary>
        public bool Enabled { get; }
        public TrialChoice(string label, TrialAction action, string note = null, bool enabled = true) { Label = label; Action = action; Note = note; Enabled = enabled; }
    }
}
