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

        public void BeginAdvocateTurn()
        {
            playerMovement?.SetLocked(true);
            animationController.Move(CourtroomCharacterIds.Defence, CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Speak);
            cameraController.SnapFocus(CourtroomCameraTarget.Defence);
            dialogue.RefreshCameraLabel();
        }

        public void Dispatch(CourtroomEvent courtroomEvent)
        {
            playerMovement?.SetLocked(true);
            CourtroomRuntimeMonitor.RecordCourtroomEvent(courtroomEvent);
            if (courtroomEvent.type == CourtroomEventType.WitnessCalled)
                animationController.Move(CourtroomCharacterIds.Witness, CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            else if (courtroomEvent.type == CourtroomEventType.WitnessReturned)
                animationController.Move(CourtroomCharacterIds.Witness, CourtroomPositionId.WitnessSeat, CourtroomAnimationAction.Sit);
            else if (courtroomEvent.type == CourtroomEventType.Objection)
                animationController.Move(courtroomEvent.speakerId, CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Gesture);
            else if (courtroomEvent.type == CourtroomEventType.LawyerSpeak || courtroomEvent.type == CourtroomEventType.StudentSpeak)
                animationController.Move(courtroomEvent.speakerId, courtroomEvent.speakerId == CourtroomCharacterIds.Defence ? CourtroomPositionId.DefenceStanding : CourtroomPositionId.ProsecutorStanding, CourtroomAnimationAction.Speak);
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
