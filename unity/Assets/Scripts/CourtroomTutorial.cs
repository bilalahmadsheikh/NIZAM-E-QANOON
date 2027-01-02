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
            public Func<TrialState, bool> AlreadySatisfied;
            public Func<TrialState, bool> Completes;
            // The moment of the hearing this step belongs to: until then the guide is out of sight and the court goes on.
            public Func<TrialState, bool> When;
            // What to point at while Path is not on screen yet (an exhibit inside the Exhibits list).
            public string Fallback;
        }

        private CourtroomPresentation presentation;
        private CourtroomTrialController trialController;
        private Step[] steps;
        private int stepIndex = -1;
        private bool running, showing;

        public void Initialize(CourtroomPresentation ui, CourtroomTrialController controller)
        {
            presentation = ui;
            trialController = controller;
            trialController.Held = () => running && showing; // the witness waits for the player while they are being taught (D-409, D-429)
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
            steps = StepsFor(trialController.CurrentState);
            running = true;
            trialController.StateChanged += OnStateChanged;
            stepIndex = -1;
            AdvanceToNextApplicableStep(trialController.CurrentState);
        }

        public void Stop()
        {
            if (!running) return;
            running = showing = false;
            PlayerPrefs.SetInt("NizamEQanoon.TutorialSeen", 1); PlayerPrefs.Save();
            trialController.StateChanged -= OnStateChanged;
            presentation.HideTutorialCallout();
            presentation.ClearHighlight();
            trialController.RefreshMoves(); // the hearing goes on in its own time again
        }

        private void OnStateChanged(TrialState state)
        {
            if (!running || stepIndex < 0 || state == null) return;
            var step = steps[stepIndex];
            if (showing && step.Completes != null && step.Completes(state) || step.AlreadySatisfied != null && step.AlreadySatisfied(state)) AdvanceToNextApplicableStep(state);
            else if (!showing) Show(state);
        }

        private void AdvanceToNextApplicableStep(TrialState state)
        {
            do stepIndex++;
            while (stepIndex < steps.Length && steps[stepIndex].AlreadySatisfied != null && steps[stepIndex].AlreadySatisfied(state));
            if (stepIndex >= steps.Length) { Stop(); return; }
            Show(state);
        }

        private void Show(TrialState state)
        {
            var current = steps[stepIndex]; var before = showing;
            showing = current.When == null || current.When(state);
            if (showing)
            {
                presentation.ShowTutorialCallout(current.Text, Stop, stepIndex == steps.Length - 1 ? "GOT IT" : "SKIP TUTORIAL");
                if (!string.IsNullOrEmpty(current.Path)) presentation.HighlightUi(current.Path, current.Fallback ?? "Court Actions Menu");
                else presentation.ClearHighlight();
            }
            else { presentation.HideTutorialCallout(); presentation.ClearHighlight(); }
            if (before != showing) trialController.RefreshMoves(); // the hearing waits for the player, or goes on in its own time again
        }

        // How far the trial has gone, so a step whose moment has passed is never taught (a saved hearing, a short one).
        private static int Reached(TrialState state) => state.stage switch
        {
            "preparation" => 0, "examination" => 1, "between" => 1, "statement" => 2, "defence_evidence" => 3, "closing" => 4, "judgment" => 5, "complete" => 6, _ => 1,
        };

        private static bool Happened(TrialState state, string type) => state.events != null && state.events.Any(item => item.type == type);
        private static bool Objected(TrialState state, string by) => state.objection_record != null && state.objection_record.Any(item => by == null || item.by == by);

        private const string Grounds = "<b>The grounds this court recognises</b> (Qanun-e-Shahadat Order, 1984):\n<b>Leading</b> - the question suggests its own answer. Barred in chief and re-examination <i>only if the other side objects</i>; allowed on introductory or undisputed matters, and always allowed in cross.\n<b>Hearsay</b> - it asks what someone else said, not what the witness perceived.\n<b>Speculation</b> - it asks for a guess at what the witness could not perceive.\n<b>Irrelevant</b> - it bears on no fact in issue.\n<b>Argumentative</b> - it is meant to insult or annoy the witness.\n<b>Inadmissible</b> - the law shuts the evidence out, whoever offers it.\n<b>Beyond the cross</b> - in re-examination, new matter the cross never reached.\nNo objection lies to a question from the Court itself.";

        private static Step ReadTheRecord(string why) => new Step
        {
            Path = "Court Actions Menu/Inspect evidence: " + exhibit,
            Fallback = "Court Actions Menu/Exhibits",
            Text = why,
            AlreadySatisfied = state => Reached(state) >= 1 || state.evidence != null && state.evidence.Any(item => item.inspected),
            Completes = state => Happened(state, "EvidenceExamined"),
        };

        // The case's own exhibit, witness and weak point; everything else the guide says is true of any trial (D-466).
        private static string exhibit = "Exhibit", witness = "the first witness"; private static TrialGuide guide = new TrialGuide();
        private static Step[] StepsFor(TrialState state)
        {
            exhibit = state.evidence != null && state.evidence.Length > 0 ? state.evidence[0].title : "first exhibit";
            witness = state.cast != null && state.cast.Length > 0 && !string.IsNullOrEmpty(state.cast[0].name) ? state.cast[0].name : "the first witness";
            guide = TrialCases.Selected.guide ?? new TrialGuide();
            return state.role == "judge" ? JudgeSteps() : state.role == "prosecution" ? StateSteps() : DefenceSteps();
        }

        private static Step[] DefenceSteps() => new[]
        {
            ReadTheRecord($"Never put anything before the Court you haven't read yourself first. <b>Inspect</b> the {exhibit} the way you'd read a client's file before a hearing.\n\n<i>What this means:</i> inspecting is your own private review of an exhibit - it does not put anything before the Court yet."),
            new Step
            {
                Path = "Court Actions Menu/Present evidence: " + exhibit,
                Fallback = "Court Actions Menu/Exhibits",
                Text = "Reading it isn't enough - the record only helps you if it's actually before the Court. <b>Present</b> that exhibit.\n\n<i>What this means:</i> presenting formally places the exhibit on the record, where the Court and the opposing side can rely on it.",
                AlreadySatisfied = state => Reached(state) >= 1 || state.evidence != null && state.evidence.Any(item => item.presented),
                Completes = state => Happened(state, "EvidencePresented"),
            },
            new Step
            {
                Path = "Court Actions Menu/State calls its witness",
                Text = $"The State's whole case leans on {guide.leans_on ?? "its witnesses"}. You don't take that on faith: let the State <b>call {witness}</b>, and test it yourself.\n\n<i>What this means:</i> the State must prove its case, so its witnesses come first. Nothing a witness knows is part of the case until it is said here.",
                AlreadySatisfied = state => Reached(state) >= 1,
                Completes = state => Happened(state, "WitnessCalled"),
            },
            new Step
            {
                Path = "Objection Bar",
                When = state => state.examination_phase == "chief" && state.HasPendingQuestion,
                Text = "The State is questioning its witness, and nothing waits for you: the grounds stay on screen, and you press one <b>the moment you hear it</b>, as counsel rises in court.\n\nPressed before the answer, it is in time. Pressed after, it is too late for the form of a question, but evidence the law shuts out can still be struck out.\n\n" + Grounds + "\n\nWhile this guide is open the witness waits: press a ground, or <b>Let it stand</b>.",
                AlreadySatisfied = state => Reached(state) > 1 || state.examination_phase == "cross",
                Completes = state => Objected(state, "defence"),
            },
            new Step
            {
                Path = "Student Input",
                When = state => state.examination_phase == "cross",
                Text = $"Now you cross-examine. Go straight at the weak link, not around it. <b>Ask</b> about {guide.ask_about ?? "what the witness really saw"}: type it, press Speak, or take a question from <b>Your notes</b> on the left.\n\n<i>What this means:</i> leading questions are allowed in cross, but State counsel will object to hearsay, speculation or badgering, and the Court rules on the spot. Every answer given becomes part of the record you can later argue from.",
                AlreadySatisfied = state => Reached(state) > 1,
                Completes = state => Happened(state, "StudentSpeak"),
            },
            new Step
            {
                Path = "Court Actions Menu/End cross-examination",
                When = state => state.examination_phase == "cross" && !state.HasPendingQuestion,
                Text = "A good advocate knows when to stop. Once you have what you need, <b>end the cross-examination</b>: one question too many only hands the other side more to work with.\n\n<i>What this means:</i> the State may re-examine on what you raised, and then the witness is released.",
                AlreadySatisfied = state => Reached(state) > 1,
                Completes = state => state.examination_phase != "cross" || Happened(state, "WitnessReturned"),
            },
            new Step
            {
                Path = "Court Actions Menu/Lead no evidence",
                When = state => state.stage == "defence_evidence",
                Text = "The State has closed its case and your client has answered the Court. Now choose: <b>call your own witness</b>, or lead no evidence.\n\n<i>What this means:</i> the accused has nothing to prove. If you lead evidence, the State has the last word; if you lead none, you keep it (Code of Criminal Procedure, 1898, section 265-G).",
                AlreadySatisfied = state => Reached(state) > 3,
                Completes = state => Reached(state) > 3,
            },
            Closing("Now bring it together. Don't just list the facts: show the Court exactly where the chain of evidence breaks, and why that gap is reasonable doubt. <b>Submit your closing.</b>\n\n<i>What this means:</i> argue only from what the witnesses actually said here. It is the last thing the Court hears from you."),
            Farewell("That's the shape of every hearing: know the record, test the weak link, argue the gap."),
        };

        private static Step[] StateSteps() => new[]
        {
            ReadTheRecord($"The State must prove its case, so know what your file really shows. <b>Inspect</b> the {exhibit} before anyone tests it.\n\n<i>What this means:</i> {guide.exhibit_point ?? "a paper often proves less than it seems to"}. Better you find that than the defence."),
            new Step
            {
                Path = "Court Actions Menu/Call your first witness",
                Text = $"Your case starts with a person, not a paper. <b>Call {witness}</b>.\n\n<i>What this means:</i> nothing a witness knows is part of the case until it is said here, on oath.",
                AlreadySatisfied = state => Reached(state) >= 1,
                Completes = state => Happened(state, "WitnessCalled"),
            },
            new Step
            {
                Path = "Student Input",
                When = state => state.examination_phase == "chief" && !state.HasPendingQuestion,
                Text = "This is your witness, so let them tell it. <b>Ask open questions</b>: where were you, what did you see, what happened next. Type one, press Speak, or take one from <b>Your notes</b>.\n\n<i>What this means:</i> in chief you may not suggest the answer; the defence will object that you are leading, and the Court will usually agree.",
                AlreadySatisfied = state => Reached(state) > 1 || state.examination_phase != "chief" && state.witness_state != "waiting",
                Completes = state => Happened(state, "StudentSpeak"),
            },
            new Step
            {
                Path = "Court Actions Menu/Close the examination-in-chief",
                When = state => state.examination_phase == "chief" && !state.HasPendingQuestion,
                Text = "Draw out what you need and no more, then <b>close your examination</b>.\n\n<i>What this means:</i> the defence cross-examines next. What you leave out they may call an omission; what you overreach for they will take apart.",
                AlreadySatisfied = state => Reached(state) > 1 || state.examination_phase == "cross" || state.examination_phase == "re",
                Completes = state => state.examination_phase != "chief",
            },
            new Step
            {
                Path = "Objection Bar",
                When = state => state.examination_phase == "cross" && state.HasPendingQuestion,
                Text = "Now the defence has your witness. Leading is allowed in cross, badgering and hearsay are not: press a ground <b>the moment you hear it</b>.\n\n" + Grounds + "\n\nWhile this guide is open the witness waits: press a ground, or <b>Let it stand</b>.",
                AlreadySatisfied = state => Reached(state) > 1 || state.examination_phase == "re",
                Completes = state => Objected(state, "prosecution"),
            },
            Closing("The burden is yours to the end. Take the circumstances one by one, show how each was proved here, and <b>answer the doubt</b> the defence has raised.\n\n<i>What this means:</i> on circumstances alone the chain must be complete, each link proved, with no room for an innocent explanation. If a link failed, say so and show the rest still holds."),
            Farewell("That's the State's part: prove each link, protect your witness, answer the doubt."),
        };

        private static Step[] JudgeSteps() => new[]
        {
            ReadTheRecord("You decide this case on what is proved before you, and nothing else. Start with the file: <b>inspect</b> an exhibit.\n\n<i>What this means:</i> reading an exhibit does not prove it. Counsel must still bring it in and show what it is worth."),
            new Step
            {
                Path = "Court Actions Menu/State calls its witness",
                Text = "When the Court is ready, <b>let the State call its witness</b>. Both counsel are played for you.\n\n<i>What this means:</i> the State examines, the defence cross-examines, the State may re-examine. You keep the order and rule between them.",
                AlreadySatisfied = state => Reached(state) >= 1,
                Completes = state => Happened(state, "WitnessCalled"),
            },
            new Step
            {
                Path = "Objection Bar",
                When = state => state.HasRulingRequest,
                Text = "Counsel has objected, and the witness waits for you. Rule at the foot of the screen: <b>sustain</b> or <b>overrule</b>.\n\n" + Grounds + "\n\nWhen no one objects you may still step in, disallow a question, strike out an answer, or put the Court's own question.",
                AlreadySatisfied = state => Reached(state) > 1,
                Completes = state => Objected(state, null),
            },
            new Step
            {
                Path = "Court Actions Menu/Examine the accused",
                When = state => state.stage == "statement",
                Text = "The State has closed. Now the Court itself <b>puts the evidence to the accused</b>.\n\n<i>What this means:</i> under section 342 of the Code of Criminal Procedure, 1898 the accused must be asked about each circumstance against him. One you never put to him should not be used to convict him.",
                AlreadySatisfied = state => Reached(state) > 2,
                Completes = state => Reached(state) > 2,
            },
            new Step
            {
                Path = "Court Actions Menu/Pronounce judgment",
                When = state => state.stage == "judgment",
                Text = "You have heard both sides. <b>Pronounce judgment</b>, and choose the reasons that carry it.\n\n<i>What this means:</i> a High Court will read your reasons against the record of this hearing. A right result on a reason the evidence never gave will not stand well.",
                AlreadySatisfied = state => Reached(state) > 5,
                Completes = state => Reached(state) > 5,
            },
            Farewell("That's the Judge's part: keep the order, put the case to the accused, decide on what was proved."),
        };

        private static Step Closing(string text) => new Step
        {
            Path = "Student Input",
            When = state => state.stage == "closing",
            Text = text,
            AlreadySatisfied = state => Reached(state) > 4,
            Completes = state => Reached(state) > 4 || Happened(state, "Verdict"),
        };

        private static Step Farewell(string text) => new Step
        {
            Path = null,
            When = state => state.stage == "complete",
            Text = text + (CourtroomTouch.On ? " The camera button, at the top, shows the court through your own eyes; draw a finger across the scene to look about." : " Press <b>V</b> to see the court through your own eyes.") + " The case menu holds the other parts, and longer trials; Settings holds a tougher bench.",
            Completes = _ => false,
        };
    }
}
