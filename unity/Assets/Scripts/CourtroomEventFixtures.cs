using System.Collections.Generic;

namespace NizamEQanoon.Unity
{
    // Backend-independent events for scene and presentation testing.
    public static class CourtroomEventFixtures
    {
        public static IEnumerable<CourtroomEvent> DemoSequence()
        {
            yield return new CourtroomEvent(CourtroomEventType.CourtStart, CourtroomCharacterIds.Judge, "Court is now in session.", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Gavel);
            yield return new CourtroomEvent(CourtroomEventType.JudgeSpeak, CourtroomCharacterIds.Judge, "Counsel, you may proceed.", CourtroomCameraTarget.Judge);
            yield return new CourtroomEvent(CourtroomEventType.LawyerSpeak, CourtroomCharacterIds.Defence, "The defence is ready to proceed.", CourtroomCameraTarget.Defence);
            yield return new CourtroomEvent(CourtroomEventType.LawyerSpeak, CourtroomCharacterIds.Prosecution, "The prosecution calls its witness.", CourtroomCameraTarget.Prosecution);
            yield return new CourtroomEvent(CourtroomEventType.WitnessCalled, CourtroomCharacterIds.Witness, "Call the witness.", CourtroomCameraTarget.Witness, CourtroomAnimationAction.Stand);
            yield return new CourtroomEvent(CourtroomEventType.WitnessSpeak, CourtroomCharacterIds.Witness, "I was standing outside the building.", CourtroomCameraTarget.Witness);
            yield return new CourtroomEvent(CourtroomEventType.Objection, CourtroomCharacterIds.Prosecution, "Objection, My Lord.", CourtroomCameraTarget.Prosecution, CourtroomAnimationAction.Gesture);
            yield return new CourtroomEvent(CourtroomEventType.JudgeRuling, CourtroomCharacterIds.Judge, "Objection sustained.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel);
            yield return new CourtroomEvent(CourtroomEventType.EvidencePresented, CourtroomCharacterIds.Defence, "Exhibit D-1 is displayed to the court.", CourtroomCameraTarget.Evidence, CourtroomAnimationAction.Gesture);
            yield return new CourtroomEvent(CourtroomEventType.LawyerSpeak, CourtroomCharacterIds.Prosecution, "The State responds to the exhibit.", CourtroomCameraTarget.Prosecution);
            yield return new CourtroomEvent(CourtroomEventType.Verdict, CourtroomCharacterIds.Judge, "The Court delivers its educational prototype verdict.", CourtroomCameraTarget.Judge, CourtroomAnimationAction.Gavel);
            yield return new CourtroomEvent(CourtroomEventType.CourtAdjourned, CourtroomCharacterIds.Judge, "Court is adjourned.", CourtroomCameraTarget.WideCourtroom, CourtroomAnimationAction.Gavel);
        }
    }
}
