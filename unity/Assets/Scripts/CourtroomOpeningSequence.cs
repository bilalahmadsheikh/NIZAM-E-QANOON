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
        private string openingLine = OpeningLine, caseTitle = CaseTitle, caseCaption = CaseCaption;
        public string SpokenOpening => openingLine;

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

            // 1. Establishing shot: the courtroom settles while the camera travels up the aisle towards the bench.
            Diagnostics = "Establishing the courtroom.";
            var staging = choreography != null ? StartCoroutine(choreography.StageCourt()) : null;
            if (cinematic)
            {
                StartCoroutine(Fade(1f, 0f, 1.2f, string.Empty));
                presentation.SetOpeningCaption(CourtCaption, caseCaption);
                yield return Dolly(new Vector3(0f, 5.0f, -14.5f), new Vector3(0f, 3.0f, 5f), new Vector3(0f, 3.9f, -9.8f), new Vector3(0f, 2.5f, 4.5f), 7f);
            }
            else yield return Fade(1f, 0f, .6f, string.Empty);
            var stagingDeadline = Time.realtimeSinceStartup + 6f;
            while (staging != null && choreography.IsRunning && Time.realtimeSinceStartup < stagingDeadline && !skipRequested) yield return null;

            if (cinematic && !skipRequested)
            {
                // 2. The naib court calls the court to order; the accused rises (counsel are already on their feet).
                Diagnostics = "Court! All rise.";
                presentation.SetOpeningCaption("COURT! ALL RISE.", "The naib court announces the bench.");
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
                if (!showedPreparingTitle && Time.realtimeSinceStartup - waitStarted > 1.5f)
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
