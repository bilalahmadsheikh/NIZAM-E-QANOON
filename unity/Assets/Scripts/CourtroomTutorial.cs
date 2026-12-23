using System;
using System.Linq;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Menu-triggered, full interactive walkthrough: highlights the real UI element for the next
    // move and waits for the player to actually perform it against the live trial session (every
    // action here is a genuine, scoring TrialAction - not a sandbox). Steps are keyed off the
    // TrialEvent types the backend already emits in TrialState.events for each action, so no
    // backend change was needed. Written in the voice of a senior advocate mentoring a junior, per
    // explicit direction: this teaches how to fight the case, not how to operate the screen, and
    // spells out what each term (an objection subtype, "presenting" vs "inspecting") actually means.
    public sealed class CourtroomTutorial : MonoBehaviour
    {
        private const string AutoStartKey = "NizamEQanoon.AutoStartTutorial";

        private sealed class Step
        {
            public string Path;
            public string Text;
            // Overrides Text when the callout wording actually depends on live state - currently only
            // the objection step, whose "which subtypes get sustained" line is difficulty-dependent.
            public Func<TrialState, string> TextFor;
            public Func<TrialState, bool> AlreadySatisfied;
            public Func<TrialState, bool> Completes;
            // What to point at while Path is not on screen yet (an exhibit inside the Exhibits list).
            public string Fallback;
        }

        private CourtroomPresentation presentation;
        private CourtroomTrialController trialController;
        private Step[] steps;
        private int stepIndex = -1;
        private bool running;

        public void Initialize(CourtroomPresentation ui, CourtroomTrialController controller)
        {
            presentation = ui;
            trialController = controller;
            trialController.ClockHeld = () => running; // no objection clock while the player is being taught (D-409)
            BuildSteps();
            presentation.TutorialRequested += Begin;
            if (PlayerPrefs.GetInt(AutoStartKey, 0) == 1 || PlayerPrefs.GetInt("NizamEQanoon.TutorialSeen", 0) == 0)
            {
                PlayerPrefs.DeleteKey(AutoStartKey); PlayerPrefs.Save();
                trialController.StateChanged += AutoStartOnce;
            }
        }

        private void AutoStartOnce(TrialState state)
        {
            trialController.StateChanged -= AutoStartOnce;
            Begin();
        }

        public void Begin()
        {
            if (trialController.CurrentState == null)
            {
                trialController.StateChanged -= AutoStartOnce;
                trialController.StateChanged += AutoStartOnce;
                return;
            }
            Stop();
            running = true;
            trialController.StateChanged += OnStateChanged;
            presentation.CourtActionsOpened += OnCourtActionsOpened;
            stepIndex = -1;
            AdvanceToNextApplicableStep(trialController.CurrentState);
        }

        public void Stop()
        {
            if (!running) return;
            running = false;
            PlayerPrefs.SetInt("NizamEQanoon.TutorialSeen", 1); PlayerPrefs.Save();
            trialController.StateChanged -= OnStateChanged;
            presentation.CourtActionsOpened -= OnCourtActionsOpened;
            presentation.HideTutorialCallout();
            presentation.ClearHighlight();
        }

        private void OnCourtActionsOpened()
        {
            if (running && stepIndex == 0) AdvanceToNextApplicableStep(trialController.CurrentState);
        }

        private void OnStateChanged(TrialState state)
        {
            if (!running || stepIndex < 0) return;
            var step = steps[stepIndex];
            if (step.Completes != null && step.Completes(state)) AdvanceToNextApplicableStep(state);
        }

        private void AdvanceToNextApplicableStep(TrialState state)
        {
            var nextIndex = stepIndex + 1;
            while (nextIndex < steps.Length && steps[nextIndex].AlreadySatisfied != null && state != null && steps[nextIndex].AlreadySatisfied(state)) nextIndex++;
            stepIndex = nextIndex;
            if (stepIndex >= steps.Length) { Stop(); return; }
            var current = steps[stepIndex];
            var isFinalStep = stepIndex == steps.Length - 1;
            var text = current.TextFor != null && state != null ? current.TextFor(state) : current.Text;
            presentation.ShowTutorialCallout(text, Stop, isFinalStep ? "GOT IT" : "SKIP TUTORIAL");
            if (!string.IsNullOrEmpty(current.Path)) presentation.HighlightUi(current.Path, current.Fallback ?? "Court Actions Menu");
            else presentation.ClearHighlight();
        }

        private void BuildSteps()
        {
            steps = new[]
            {
                new Step
                {
                    Path = "Court Actions Menu",
                    Text = "Before you argue anything, know your file. Every move you can make right now is in <b>Your move</b>, above the dialogue.\n\n<i>What this means:</i> the choices change as the hearing moves forward - only what the Court allows at this moment is offered.",
                    AlreadySatisfied = _ => true, // the dock is always in view (D-410); kept so the step numbers stay stable
                    Completes = null,
                },
                new Step
                {
                    Path = "Court Actions Menu/Inspect evidence: Mobile CDR summary",
                    Fallback = "Court Actions Menu/Exhibits",
                    Text = "Never put anything before the Court you haven't read yourself first. <b>Inspect</b> the Mobile CDR summary the way you'd read a client's file before a hearing.\n\n<i>What this means:</i> inspecting is your own private review of an exhibit - it does not put anything before the Court yet.",
                    AlreadySatisfied = state => state.evidence != null && state.evidence.Any(item => item.inspected),
                    Completes = state => state.events != null && state.events.Any(e => e.type == "EvidenceExamined"),
                },
                new Step
                {
                    Path = "Court Actions Menu/Present evidence: Mobile CDR summary",
                    Fallback = "Court Actions Menu/Exhibits",
                    Text = "Reading it isn't enough - the record only helps you if it's actually before the Court. <b>Present</b> that exhibit.\n\n<i>What this means:</i> presenting formally places the exhibit on the record, where the Court and the opposing side can rely on it.",
                    AlreadySatisfied = state => state.evidence != null && state.evidence.Any(item => item.presented),
                    Completes = state => state.events != null && state.events.Any(e => e.type == "EvidencePresented"),
                },
                new Step
                {
                    Path = "Court Actions Menu/State calls its witness",
                    Text = "The State's whole case leans on identification. You don't take that on faith - <b>call Sana Tariq</b> and test it yourself.\n\n<i>What this means:</i> calling a witness summons them to the stand to testify under examination - nothing they know is part of the case until they've said it here.",
                    AlreadySatisfied = state => state.witness_state != "waiting",
                    Completes = state => state.events != null && state.events.Any(e => e.type == "WitnessCalled"),
                },
                new Step
                {
                    Path = "Court Actions Menu",
                    TextFor = state =>
                    {
                        var glossary = "<b>The grounds this court recognises</b> (Qanun-e-Shahadat Order, 1984):\n<b>Leading</b> - the question suggests its own answer. Barred in chief and re-examination <i>only if you object</i>; allowed on introductory or undisputed matters, and always allowed in cross.\n<b>Hearsay</b> - it asks what someone else said, not what the witness perceived.\n<b>Speculation</b> - it asks her to guess at what she could not perceive, such as another person's reasons.\n<b>Irrelevant</b> - it bears on no fact in issue.\n<b>Argumentative</b> - it is meant to insult or annoy the witness.\n<b>Beyond the cross</b> - in re-examination, new matter your cross never reached.\nNo objection lies to a question from the Court itself.";
                        var clock = state.difficulty == "low"
                            ? "This bench gives you as long as you need to decide."
                            : "The witness answers unless you are on your feet: a clock runs, and when it ends the question stands.";
                        return $"State counsel examines his witness first. For each question, press the <b>ground</b> it breaks - or <b>Let it stand</b> if it is proper.\n\n{glossary}\n\n{clock}";
                    },
                    AlreadySatisfied = state => state.examination_phase == "cross" || state.stage == "closing" || state.stage == "complete",
                    Completes = state => (state.objection_record != null && state.objection_record.Any(e => e.by == "defence")) || state.examination_phase == "cross",
                },
                new Step
                {
                    Path = "Court Actions Menu/Ask witness question",
                    Text = "Now you cross-examine. Go straight at the weak link, not around it. <b>Ask</b> her directly about the identification - type it or press Speak.\n\n<i>What this means:</i> leading questions are allowed in cross, but State counsel will object to hearsay, speculation or badgering, and the Court rules on the spot. Every answer she gives becomes part of the record you can later argue from.",
                    AlreadySatisfied = state => state.stage == "closing" || state.stage == "complete",
                    Completes = state => state.events != null && state.events.Any(e => e.type == "StudentSpeak"),
                },
                new Step
                {
                    Path = "Court Actions Menu/End examination",
                    Text = "A good advocate knows when to stop. Once you have what you need, <b>conclude the examination</b> - over-examining only hands the other side more to work with.\n\n<i>What this means:</i> this ends your questioning and releases the witness - you cannot call her back once you move to closing.",
                    AlreadySatisfied = state => state.stage == "closing" || state.stage == "complete",
                    Completes = state => state.events != null && state.events.Any(e => e.type == "WitnessReturned"),
                },
                new Step
                {
                    Path = "Court Actions Menu/Submit closing",
                    Text = "Now bring it together. Don't just list the facts - show the Court exactly where the chain of evidence breaks, and why that gap is reasonable doubt. <b>Submit your closing.</b>\n\n<i>What this means:</i> the closing submission is your final argument tying the record together into a legal conclusion - it's the last thing the Court hears from you.",
                    AlreadySatisfied = state => state.stage == "complete",
                    Completes = state => state.events != null && state.events.Any(e => e.type == "Verdict"),
                },
                new Step
                {
                    Path = null,
                    Text = "That's the shape of every hearing: know the record, test the weak link, argue the gap. Adjust <b>Difficulty</b> in Settings any time you're ready for a tougher bench.",
                    Completes = _ => false,
                },
            };
        }
    }
}
