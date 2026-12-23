using UnityEngine;
using UnityEngine.AI;

namespace NizamEQanoon.Unity
{
    [RequireComponent(typeof(CourtroomCharacterController))]
    public sealed class CourtroomPlayerMovementController : MonoBehaviour
    {
        private CourtroomCharacterController character;
        private NavMeshAgent agent;
        private CourtroomCameraController cameraController;
        private CourtroomVoiceController voice;
        public bool IsLocked { get; private set; } = true;
        public void Initialize(CourtroomCameraController camera) { character = GetComponent<CourtroomCharacterController>(); agent = GetComponent<NavMeshAgent>(); cameraController = camera; }
        public void SetVoice(CourtroomVoiceController value) => voice = value;
        public void SetLocked(bool value) { IsLocked = value; if (agent != null && agent.isOnNavMesh) agent.isStopped = value; if (value) cameraController?.EndPlayerFollow(); }
        private void Update()
        {
            // A player turn may begin while the dispatcher is still routing counsel to the podium.
            // The NavMeshAgent must have exactly one authority until that route completes.
            if (IsLocked && voice != null && voice.IsPlayerTurn && character != null && !character.IsMoving) SetLocked(false);
            if (!IsLocked && voice != null && voice.IsNpcSpeaking) { SetLocked(true); return; }
            if (IsLocked || agent == null || !agent.isOnNavMesh) return;
            var input = Application.isFocused ? new Vector3(Input.GetAxisRaw("Horizontal"), 0, Input.GetAxisRaw("Vertical")) : Vector3.zero; // WASD typed elsewhere stays there
            if (input.sqrMagnitude < .01f) { agent.isStopped = true; return; }
            cameraController?.BeginPlayerFollow(transform);
            agent.isStopped = false; agent.Move(input.normalized * agent.speed * Time.deltaTime);
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(input), Time.deltaTime * 12f);
        }
    }
}
