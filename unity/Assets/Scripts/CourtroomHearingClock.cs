using UnityEngine;

namespace NizamEQanoon.Unity
{
    /// <summary>Connects the existing rendered courtroom clock to the backend diary deadline.</summary>
    public sealed class CourtroomHearingClock : MonoBehaviour
    {
        private CourtroomSimulation simulation;
        private CourtroomWallClock clock;

        public void Initialize(CourtroomSimulation value)
        {
            simulation = value;
            clock = FindObjectOfType<CourtroomWallClock>();
            if (simulation == null || clock == null) return;
            simulation.DiaryChanged += Refresh;
            simulation.StateChanged += Refresh;
            Refresh();
        }

        private void OnDestroy()
        {
            if (simulation == null) return;
            simulation.DiaryChanged -= Refresh;
            simulation.StateChanged -= Refresh;
        }

        private void Refresh()
        {
            if (clock == null) return;
            var diary = simulation?.Diary;
            // Server starts a deadline only when the student may speak, and clears it while the Court responds.
            if (simulation != null && simulation.CanSubmit && diary != null && !string.IsNullOrEmpty(diary.turn_deadline))
                clock.SetHearingDeadline(diary.turn_deadline);
            else clock.ClearHearingDeadline();
        }
    }
}
