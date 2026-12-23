using System;
using System.Collections;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Opening of court, staged the way a Lahore High Court bench convenes: an establishing shot of the courtroom with
    // the case caption, the naib court's call ("Court! All rise."), the accused rising, the judge entering along the
    // dais and taking the presiding chair, then the judge calling on the appellant's counsel. The cinematic part hides
    // the hearing HUD behind letterbox bars; the SKIP INTRO button (or Space, Enter, Escape) jumps to the judge's line.
    public sealed class CourtroomOpeningSequence : MonoBehaviour
    {
        public const string OpeningLine = "Please be seated. Criminal Appeal number 247 of 2026, Ahmed Khan versus The State. Learned counsel for the appellant, you may begin.";
        public const string CaseTitle = "LAHORE HIGH COURT, LAHORE\nCRIMINAL APPEAL No. 247/2026\nAHMED KHAN v. THE STATE";
        private const string CourtCaption = "LAHORE HIGH COURT, LAHORE";
        private const string CaseCaption = "CRIMINAL APPEAL No. 247/2026  ·  AHMED KHAN v. THE STATE";

        // Judge's entrance along the dais in front of the chairs (feet hidden by the bench front), then the seat.
        private static readonly Vector3 JudgeEntry = new Vector3(-3.45f, 1.71f, 5.5f);
        private static readonly Vector3 JudgeArrival = new Vector3(0f, 1.71f, 5.5f);
        private static readonly Vector3 Offstage = new Vector3(-3.45f, -20f, 5.5f); // below the floor, out of every shot
        private static readonly Vector3 AccusedRisen = new Vector3(-3.25f, 0f, -2.0f);

        private CourtroomPresentation presentation;
        private CourtroomEventDispatcher dispatcher;
        private CourtroomCameraController cameraController;
        private CourtroomVoiceController voice;
        private CourtroomChoreographyController choreography;
        private Action completed;
        private bool started, skipRequested;
        // The built-in appeal's words unless a user-built practice case is being heard (UseCase).
        private string openingLine = OpeningLine, caseTitle = CaseTitle, caseCaption = CaseCaption, courtCaption = CourtCaption;
        private string clerkLine = "Court! All rise.", clerkCaption = "COURT! ALL RISE.";
        private TrialStory story;
        public string SpokenOpening => openingLine;
        public bool TellsStory => story != null && story.IsTold;
        public int StoryBeatsShown { get; private set; }

        /// <summary>Open a sessions trial with its prologue and its own court (D-412): the narrator tells the case over the
        /// darkened courtroom, the naib court calls the court to order, and the judge's first line comes from the story.</summary>
        public void UseStory(TrialStory told)
        {
            if (told == null || string.IsNullOrWhiteSpace(told.court)) return;
            story = told;
            courtCaption = told.court.Trim();
            caseCaption = $"{told.caption}  ·  {told.title}".Trim();
            caseTitle = $"{courtCaption}\n{told.caption}\n{told.title}";
            if (!string.IsNullOrWhiteSpace(told.opening)) openingLine = told.opening.Trim();
            if (!string.IsNullOrWhiteSpace(told.clerk)) { clerkLine = told.clerk.Trim(); clerkCaption = clerkLine.ToUpperInvariant(); }
        }

        /// <summary>Open the court on a user-built practice case instead of the built-in appeal.</summary>
        public void UseCase(string title)
        {
            if (string.IsNullOrWhiteSpace(title)) return;
            var plain = title.Replace("<", "‹").Replace(">", "›").Trim();
            openingLine = $"Please be seated. This is a practice hearing in {plain}. Learned counsel for the appellant, you may begin.";
            caseTitle = $"{CourtCaption}\nPRACTICE CASE\n{plain.ToUpperInvariant()}";
            caseCaption = $"PRACTICE CASE  ·  {plain.ToUpperInvariant()}";
        }
        public bool HasStarted => started;
        public string Diagnostics { get; private set; } = "Waiting to begin.";

        public void Initialize(CourtroomPresentation ui, CourtroomEventDispatcher eventDispatcher, CourtroomCameraController camera, CourtroomVoiceController voiceController, Action onCompleted, CourtroomChoreographyController choreographyController = null)
        {
            presentation = ui;
            presentation.OpeningSkipRequested += () => { if (started) skipRequested = true; };
            dispatcher = eventDispatcher;
            cameraController = camera;
            voice = voiceController;
            completed = onCompleted;
            choreography = choreographyController;
        }

        public void Begin()
        {
            if (started) return;
            started = true;
            Diagnostics = "Beginning opening sequence.";
            StartCoroutine(Play());
        }

        private void Update()
        {
            if (started && Application.isFocused && Diagnostics != "Opening completed." && (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.Escape))) skipRequested = true;
        }

        private IEnumerator Play()
        {
            var judge = Find(CourtroomCharacterRole.Judge); var accused = Find(CourtroomCharacterRole.Accused);
            var judgeHome = judge != null ? judge.transform.position : Vector3.zero; var judgeFacing = judge != null ? judge.transform.rotation : Quaternion.identity;
            var cinematic = cameraController != null && Camera.main != null;

            presentation.SetOpeningActive(true);
            presentation.SetOpeningOverlay(1f, string.Empty);
            if (cinematic) { presentation.SetCinematic(true); presentation.SetOpeningLetterbox(1f); }
            if (judge != null) judge.transform.position = Offstage; // the presiding chair is empty until the bench is announced
            if (cinematic) cameraController.HardLock(new Vector3(0f, 5.0f, -14.5f), new Vector3(0f, 3.0f, 5f));
            dispatcher.BeginAdvocateTurn(); // counsel to the rostrum side; the camera cut is held by the cinematic lock

            // 0. The prologue (D-412): the narrator tells the dilemma over the darkened courtroom, one card a beat.
            if (TellsStory) yield return Prologue(cinematic);

            // 1. Establishing shot: the courtroom settles while the camera travels up the aisle towards the bench.
            Diagnostics = "Establishing the courtroom.";
            var staging = choreography != null ? StartCoroutine(choreography.StageCourt()) : null;
            if (cinematic)
            {
                StartCoroutine(Fade(1f, 0f, 1.2f, string.Empty));
                presentation.SetOpeningCaption(courtCaption, caseCaption);
                yield return Dolly(new Vector3(0f, 5.0f, -14.5f), new Vector3(0f, 3.0f, 5f), new Vector3(0f, 3.9f, -9.8f), new Vector3(0f, 2.5f, 4.5f), 7f);
            }
            else yield return Fade(1f, 0f, .6f, string.Empty);
            var stagingDeadline = Time.realtimeSinceStartup + 6f;
            while (staging != null && choreography.IsRunning && Time.realtimeSinceStartup < stagingDeadline && !skipRequested) yield return null;

            if (cinematic && !skipRequested)
            {
                // 2. The naib court calls the court to order; the accused rises (counsel are already on their feet).
                Diagnostics = "Court! All rise.";
                presentation.SetOpeningCaption(clerkCaption, "The naib court announces the bench.");
                if (TellsStory) voice?.SpeakLine(CourtroomCharacterIds.Clerk, clerkLine);
                if (accused != null) { accused.SettleAt(AccusedRisen, AccusedRisen + Vector3.forward * 5f, true); accused.Play(CourtroomAnimationAction.Stand); }
                yield return Dolly(new Vector3(-5.6f, 2.3f, -5.0f), new Vector3(.5f, 1.9f, 3.0f), new Vector3(-5.1f, 2.3f, -4.3f), new Vector3(.3f, 2.0f, 3.2f), 3.6f);

                // 3. The judge enters along the dais and walks to the presiding chair.
                if (!skipRequested && judge != null)
                {
                    Diagnostics = "The judge takes the bench.";
                    presentation.SetOpeningCaption("THE HON'BLE JUDGE TAKES THE BENCH", "Counsel remain standing until the court is seated.");
                    judge.transform.SetPositionAndRotation(JudgeEntry, Quaternion.LookRotation(JudgeEntry - JudgeArrival)); // model is authored facing -z
                    judge.Play(CourtroomAnimationAction.Walk);
                    const float walkSeconds = 4.2f; var began = Time.realtimeSinceStartup;
                    while (Time.realtimeSinceStartup - began < walkSeconds && !skipRequested)
                    {
                        var t = (Time.realtimeSinceStartup - began) / walkSeconds;
                        judge.transform.position = Vector3.Lerp(JudgeEntry, JudgeArrival, t);
                        cameraController.HardLock(new Vector3(-.6f, 3.3f, -4.2f), new Vector3(Mathf.Lerp(-1.9f, -.2f, t), 2.75f, 5.6f));
                        yield return null;
                    }
                }
            }

            // 4. The judge sits; the accused sits back down behind his counsel.
            if (judge != null)
            {
                judge.transform.SetPositionAndRotation(judgeHome, judgeFacing);
                judge.Play(CourtroomAnimationAction.Sit);
            }
            if (accused != null) { accused.SettleAtPosition(CourtroomPositionId.AccusedSeat); accused.Play(CourtroomAnimationAction.Sit); }
            if (cinematic && !skipRequested)
            {
                presentation.SetOpeningCaption(null, null);
                cameraController.HardLock(new Vector3(0f, 2.6f, .9f), new Vector3(0f, 2.25f, 5.95f));
                yield return Hold(1.6f);
                yield return Letterbox(1f, 0f, .5f);
            }
            if (cinematic) { cameraController.ClearHardLock(); presentation.SetCinematic(false); }
            presentation.SetOpeningOverlay(0f, string.Empty);
            if (skipRequested) voice?.ClearQueue(); // a skipped prologue or call is not read on over the judge

            // 5. The judge calls the case and invites the appellant's counsel.
            dispatcher.Dispatch(new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, openingLine, CourtroomCameraTarget.Judge, CourtroomAnimationAction.Speak));
            Diagnostics = "Waiting for opening narration.";
            yield return new WaitForSeconds(1.8f);
            // A cold local voice model (first synthesis call on a freshly started backend) can take
            // 20-30+ seconds on this hardware - far longer than a silent wait looks intentional. Swap
            // to a visible "preparing" message rather than leaving the court frozen.
            var waitStarted = Time.realtimeSinceStartup;
            var speechDeadline = waitStarted + 40f;
            var showedPreparingTitle = false;
            while (voice != null && voice.IsNpcSpeaking && Time.realtimeSinceStartup < speechDeadline)
            {
                if (!showedPreparingTitle && voice.CurrentLine == null && Time.realtimeSinceStartup - waitStarted > 1.5f) // still being synthesised, not speaking
                {
                    showedPreparingTitle = true;
                    presentation.SetOpeningOverlay(.38f, "THE JUDGE IS PREPARING TO BEGIN");
                }
                yield return null;
            }
            if (voice != null && voice.IsNpcSpeaking) Debug.LogWarning("Opening voice did not complete in time; continuing the hearing so player controls are not blocked.");
            Diagnostics = "Completing opening sequence.";
            // Title card as the hand-over to the player's first submission.
            yield return Fade(showedPreparingTitle ? .38f : 0f, .38f, .35f, caseTitle);
            yield return new WaitForSeconds(1.2f);
            yield return Fade(.38f, 0f, .45f, caseTitle);
            presentation.SetOpeningActive(false);
            dispatcher.BeginAdvocateTurn();
            completed?.Invoke();
            Diagnostics = "Opening completed.";
        }

        // The narrator reads each beat; its card is revealed at his pace and stays until he finishes. With no voice (muted
        // service, no TTS) each card stays for its reading time instead, so the story never races past the reader.
        private IEnumerator Prologue(bool cinematic)
        {
            Diagnostics = "Telling the story.";
            presentation.SetOpeningOverlay(1f, string.Empty);
            if (cinematic) { presentation.SetCinematic(true); presentation.SetOpeningLetterbox(1f); }
            var drifting = true;
            if (cinematic) StartCoroutine(Drift(() => drifting));
            yield return Fade(1f, .78f, 1.4f, string.Empty);
            var beats = story.beats;
            for (var i = 0; i < beats.Length && !skipRequested; i++)
            {
                var text = beats[i].text ?? string.Empty;
                var words = text.Split((char[])null, StringSplitOptions.RemoveEmptyEntries).Length;
                var reading = Mathf.Clamp(words / 2.6f, 3.5f, 16f);
                presentation.SetStoryBeat(beats[i].kicker, text, i, beats.Length, reading * .9f);
                StoryBeatsShown = i + 1; Diagnostics = $"Story beat {i + 1} of {beats.Length}.";
                var began = Time.realtimeSinceStartup;
                voice?.SpeakLine(CourtroomCharacterIds.Narrator, text);
                var voiced = voice != null && voice.IsNpcSpeaking;
                var heard = false;
                while (!skipRequested)
                {
                    var elapsed = Time.realtimeSinceStartup - began;
                    if (voiced && voice.CurrentLine == text) heard = true;
                    if (voiced ? !voice.IsNpcSpeaking && elapsed >= 2.5f : elapsed >= reading) break;
                    if (elapsed > 60f) break; // a voice that never finishes must not hold the court
                    yield return null;
                }
                if (heard || !voiced) presentation.CompleteStoryBeat();
                yield return Hold(i == beats.Length - 1 ? 1.6f : .7f);
                yield return presentation.FadeStoryBeat(.35f);
            }
            presentation.SetStoryBeat(null, null, 0, 0, 0f);
            drifting = false;
            if (skipRequested) voice?.ClearQueue();
            yield return Fade(.78f, 1f, .5f, string.Empty);
        }

        // A slow pass across the empty courtroom behind the narration.
        private IEnumerator Drift(Func<bool> running)
        {
            var from = new Vector3(-7.5f, 5.4f, -12.5f); var to = new Vector3(6.5f, 4.6f, -11.0f);
            var began = Time.realtimeSinceStartup;
            while (running() && !skipRequested)
            {
                var t = Mathf.Clamp01((Time.realtimeSinceStartup - began) / 70f);
                cameraController.HardLock(Vector3.Lerp(from, to, t), Vector3.Lerp(new Vector3(-1.5f, 2.4f, 5f), new Vector3(1.5f, 2.2f, 5f), t));
                yield return null;
            }
        }

        private static CourtroomCharacterController Find(CourtroomCharacterRole role)
        {
            foreach (var actor in FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None))
                if (actor.Role == role && !actor.CharacterId.StartsWith("supporting_")) return actor;
            return null;
        }

        private IEnumerator Dolly(Vector3 fromPosition, Vector3 fromLook, Vector3 toPosition, Vector3 toLook, float seconds)
        {
            var began = Time.realtimeSinceStartup;
            while (!skipRequested)
            {
                var t = Mathf.Clamp01((Time.realtimeSinceStartup - began) / seconds); var eased = t * t * (3f - 2f * t);
                cameraController.HardLock(Vector3.Lerp(fromPosition, toPosition, eased), Vector3.Lerp(fromLook, toLook, eased));
                if (t >= 1f) yield break;
                yield return null;
            }
        }

        private IEnumerator Hold(float seconds)
        {
            var began = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - began < seconds && !skipRequested) yield return null;
        }

        private IEnumerator Letterbox(float from, float to, float seconds)
        {
            var began = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - began < seconds) { presentation.SetOpeningLetterbox(Mathf.Lerp(from, to, (Time.realtimeSinceStartup - began) / seconds)); yield return null; }
            presentation.SetOpeningLetterbox(to);
        }

        private IEnumerator Fade(float from, float to, float seconds, string title)
        {
            var beganAt = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - beganAt < seconds)
            {
                var progress = (Time.realtimeSinceStartup - beganAt) / seconds;
                presentation.SetOpeningOverlay(Mathf.Lerp(from, to, progress), title);
                yield return null;
            }
            presentation.SetOpeningOverlay(to, title);
        }
    }
}
