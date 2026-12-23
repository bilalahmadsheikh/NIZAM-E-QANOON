using System;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Coordinates presentation only; it never interprets legal text or advances simulation state.
    public sealed class CourtroomEventDispatcher : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomAnimationController animationController;
        private CourtroomCameraController cameraController;
        private CourtroomPresentation dialogue;
        private CourtroomPlayerMovementController playerMovement;
        private CourtroomChoreographyController choreography;

        public event Action<CourtroomEvent> Dispatched;

        public void Initialize(CourtroomSimulation value, CourtroomAnimationController animations, CourtroomCameraController camera, CourtroomPresentation presentation)
        {
            simulation = value;
            animationController = animations;
            cameraController = camera;
            dialogue = presentation;
            simulation.EventRaised += Dispatch;
        }
        public void SetPlayerMovement(CourtroomPlayerMovementController value) => playerMovement = value;
        public void SetChoreography(CourtroomChoreographyController value) => choreography = value;

        private void OnDestroy() { if (simulation != null) simulation.EventRaised -= Dispatch; }

        // D-410: where counsel stand depends on the stage: at their place, in the well for cross, at the rostrum to close.
        public string Stage { get; set; }
        public string ExaminationPhase { get; set; }
        private bool Closing => Stage == "closing";
        private bool accusedOnFeet;
        /// <summary>The accused stands, clear of his chair, while the Court examines him under CrPC s.342 (D-414), and sits
        /// again when the examination ends; the beat comes from the service.</summary>
        private void StageAccused(CourtroomEvent courtroomEvent)
        {
            var examined = courtroomEvent.metadata != null && courtroomEvent.metadata.TryGetValue("beat", out var beat) && beat == "statement_342";
            if (examined == accusedOnFeet) return;
            accusedOnFeet = examined;
            animationController.Move(CourtroomCharacterIds.Accused, examined ? CourtroomPositionId.AccusedStanding : CourtroomPositionId.AccusedSeat,
                examined ? CourtroomAnimationAction.Stand : CourtroomAnimationAction.Sit);
        }
        private CourtroomPositionId AdvocatePlace(string speakerId)
        {
            if (Closing) return CourtroomPositionId.Rostrum;
            if (speakerId == CourtroomCharacterIds.Defence) return Stage == "examination" && ExaminationPhase == "cross" ? CourtroomPositionId.CrossExamination : CourtroomPositionId.DefenceStanding;
            return CourtroomPositionId.ProsecutorStanding;
        }
        private static CourtroomPositionId OwnPlace(string speakerId) => speakerId == CourtroomCharacterIds.Defence ? CourtroomPositionId.DefenceStanding : CourtroomPositionId.ProsecutorStanding;
        private static string Opponent(string speakerId) => speakerId == CourtroomCharacterIds.Defence ? CourtroomCharacterIds.Prosecution : CourtroomCharacterIds.Defence;

        // Counsel not examining step back: State counsel to their desk while the defence cross-examines (he would
        // otherwise stand between counsel and the witness), the defence back to their place when the State has the witness.
        private void ClearTheLine(string speakerId)
        {
            if (Closing) return;
            if (speakerId == CourtroomCharacterIds.Defence && AdvocatePlace(speakerId) == CourtroomPositionId.CrossExamination)
                animationController.MoveIfElsewhere(CourtroomCharacterIds.Prosecution, CourtroomPositionId.ProsecutorSeat, CourtroomAnimationAction.Listen);
            else if (speakerId == CourtroomCharacterIds.Prosecution)
                animationController.MoveIfElsewhere(CourtroomCharacterIds.Defence, CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Listen);
        }

        public void BeginAdvocateTurn()
        {
            playerMovement?.SetLocked(true);
            if (Closing) animationController.Move(CourtroomCharacterIds.Prosecution, CourtroomPositionId.ProsecutorStanding, CourtroomAnimationAction.Listen);
            animationController.Move(CourtroomCharacterIds.Defence, AdvocatePlace(CourtroomCharacterIds.Defence), CourtroomAnimationAction.Speak);
            ClearTheLine(CourtroomCharacterIds.Defence);
            cameraController.SnapFocus(CourtroomCameraTarget.Defence);
            dialogue.RefreshCameraLabel();
        }

        public void Dispatch(CourtroomEvent courtroomEvent)
        {
            playerMovement?.SetLocked(true);
            CourtroomRuntimeMonitor.RecordCourtroomEvent(courtroomEvent);
            StageAccused(courtroomEvent);
            if (courtroomEvent.type == CourtroomEventType.WitnessCalled)
                animationController.Move(CourtroomCharacterIds.Witness, CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            else if (courtroomEvent.type == CourtroomEventType.WitnessReturned)
                animationController.Move(CourtroomCharacterIds.Witness, CourtroomPositionId.WitnessSeat, CourtroomAnimationAction.Sit);
            else if (courtroomEvent.type == CourtroomEventType.Objection)
                animationController.Move(courtroomEvent.speakerId, OwnPlace(courtroomEvent.speakerId), CourtroomAnimationAction.Gesture); // on their feet where they stand
            else if (courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak)
            {
                if (Closing) animationController.Move(Opponent(courtroomEvent.speakerId), OwnPlace(Opponent(courtroomEvent.speakerId)), CourtroomAnimationAction.Listen); // yields the rostrum
                animationController.Move(courtroomEvent.speakerId, AdvocatePlace(courtroomEvent.speakerId), CourtroomAnimationAction.Speak);
                ClearTheLine(courtroomEvent.speakerId);
            }
            var startsMovement = courtroomEvent.type == CourtroomEventType.WitnessCalled || courtroomEvent.type == CourtroomEventType.WitnessReturned || courtroomEvent.type == CourtroomEventType.Objection || courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak;
            if (!startsMovement) animationController.Play(courtroomEvent.speakerId, courtroomEvent.animation);
            if (courtroomEvent.type != CourtroomEventType.SystemNotice)
                cameraController.Focus(courtroomEvent.camera);
            if (courtroomEvent.type == CourtroomEventType.CourtAdjourned && choreography != null)
                StartCoroutine(choreography.ClearCourt(new Vector3(0f, 0f, -6.7f)));
            dialogue.Present(courtroomEvent);
            Dispatched?.Invoke(courtroomEvent);
        }
    }
}
