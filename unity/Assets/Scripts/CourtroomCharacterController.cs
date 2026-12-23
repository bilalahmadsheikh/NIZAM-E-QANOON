using System.Collections;
using UnityEngine;
using UnityEngine.AI;

namespace NizamEQanoon.Unity
{
    // Placeholder-model component. A rigged asset can replace the visual without changing event IDs or actions.
    public sealed class CourtroomCharacterController : MonoBehaviour
    {
        public string CharacterId { get; private set; }
        public CourtroomCharacterRole Role { get; private set; }
        public CourtroomAnimationAction CurrentAction { get; private set; } = CourtroomAnimationAction.Idle;
        public CourtroomCharacterState State { get; private set; } = CourtroomCharacterState.Waiting;
        public CourtroomPositionId CurrentPosition { get; private set; }
        private Coroutine activeMovement;
        private CourtroomPositions positions;
        private NavMeshAgent agent;
        private CourtroomFootIk footIk;
        public bool IsMoving { get; private set; }

        private void Update()
        {
            if (!IsMoving) return;
            var binding = GetComponent<CourtroomAnimationBinding>();
            if (binding == null) return;
            var speed = agent != null && agent.isOnNavMesh ? agent.velocity.magnitude / Mathf.Max(agent.speed, .01f) : 1f;
            binding.SetLocomotion(speed);
        }

        public void Initialize(string characterId, CourtroomCharacterRole role, CourtroomPositions positionMap, CourtroomPositionId initialPosition)
        {
            CharacterId = characterId; Role = role; positions = positionMap; CurrentPosition = initialPosition;
            var start = positions.Get(initialPosition); if (start != null) transform.position = start.position;
            ConfigureNavigation();
        }
        public void Initialize(string characterId) { CharacterId = characterId; ConfigureNavigation(); }

        public void Play(CourtroomAnimationAction action)
        {
            CurrentAction = action;
            GetComponent<JudgeAnimationBinding>()?.Play(action);
            var binding = GetComponent<CourtroomAnimationBinding>();
            if (action == CourtroomAnimationAction.Walk) binding?.SetLocomotion(true);
            else if (action == CourtroomAnimationAction.Idle) binding?.SetLocomotion(false);
            else binding?.Play(action);
            State = action == CourtroomAnimationAction.Speak || action == CourtroomAnimationAction.Gavel ? CourtroomCharacterState.Speaking
                : action == CourtroomAnimationAction.Sit ? CourtroomCharacterState.Seated
                : action == CourtroomAnimationAction.Stand ? CourtroomCharacterState.Standing : CourtroomCharacterState.Waiting;
        }

        public void MoveTo(CourtroomPositionId destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (activeMovement != null) StopCoroutine(activeMovement);
            activeMovement = StartCoroutine(Move(destination, arrival));
        }

        public void MoveToWorld(Vector3 destination, CourtroomAnimationAction arrival = CourtroomAnimationAction.Idle)
        {
            if (activeMovement != null) StopCoroutine(activeMovement);
            activeMovement = StartCoroutine(Move(destination, arrival, null));
        }
        public void CancelMovement()
        {
            if (activeMovement != null) StopCoroutine(activeMovement);
            activeMovement = null;
            if (!IsMoving) return;
            if (agent != null && agent.isOnNavMesh) agent.isStopped = true;
            IsMoving = false; State = CourtroomCharacterState.Waiting;
            if (footIk != null) footIk.IsMovementActive = false;
            Debug.LogWarning($"Movement cancelled for {CharacterId}: {transform.position}; retaining current pose.");
        }
        public bool CompleteIfAt(Vector3 destination, CourtroomAnimationAction arrival)
        {
            var remaining = new Vector2(transform.position.x - destination.x, transform.position.z - destination.z);
            if (!IsMoving || remaining.sqrMagnitude > .01f) return false;
            if (activeMovement != null) StopCoroutine(activeMovement);
            activeMovement = null;
            Finish(arrival, null);
            return true;
        }

        public void PlaceAt(Vector3 position)
        {
            transform.position = position;
            if (agent != null && agent.isOnNavMesh) agent.Warp(position);
        }

        // Exact placement leaves the NavMesh (the box/chair is carved out); the next Move re-enables the agent.
        private bool settledOffMesh;
        public void SettleAt(Vector3 position, Vector3? faceTowards, bool exact)
        {
            if (exact)
            {
                if (agent != null && agent.enabled) { agent.enabled = false; settledOffMesh = true; }
                transform.position = position;
            }
            if (faceTowards.HasValue) FaceTowards(faceTowards.Value);
        }
        public void SettleAtPosition(CourtroomPositionId id)
        {
            var marker = positions?.Get(id); if (marker == null) return;
            CurrentPosition = id;
            if (positions.TryGetPlacement(id, out var face, out var exact)) SettleAt(marker.position, face, exact); else PlaceAt(marker.position);
        }
        public void FaceTowards(Vector3 point)
        {
            var direction = point - transform.position; direction.y = 0f;
            if (direction.sqrMagnitude > .0001f) transform.rotation = Quaternion.LookRotation(direction);
        }
        public void SetNavigationEnabled(bool value)
        {
            ConfigureNavigation();
            if (agent == null) return;
            agent.enabled = value;
            if (value) ConfigureNavigation();
        }

        private IEnumerator Move(CourtroomPositionId destination, CourtroomAnimationAction arrival)
        {
            // Unit fixtures intentionally use controller-only characters without the scene position map.
            if (positions == null) yield break;
            var target = positions.Get(destination); if (target == null) { AbortMovement("Missing courtroom destination", destination, Vector3.zero); yield break; }
            yield return Move(target.position, arrival, destination);
        }

        private IEnumerator Move(Vector3 destination, CourtroomAnimationAction arrival, CourtroomPositionId? destinationId)
        {
            if (settledOffMesh && agent != null) { agent.enabled = true; settledOffMesh = false; }
            ConfigureNavigation(); IsMoving = true;
            State = CourtroomCharacterState.Standing;
            yield return null;
            State = CourtroomCharacterState.Walking;
            Play(CourtroomAnimationAction.Walk);
            footIk = footIk ?? GetComponent<CourtroomFootIk>(); if (footIk != null) footIk.IsMovementActive = true;
            if (agent != null && agent.isOnNavMesh)
            {
                if (!NavMesh.SamplePosition(destination, out var sample, 3f, NavMesh.AllAreas)) { AbortMovement("No walkable courtroom destination", destinationId, destination); yield break; }
                var path = new NavMeshPath();
                if (!agent.CalculatePath(sample.position, path) || path.status != NavMeshPathStatus.PathComplete) { AbortMovement("Unreachable courtroom path", destinationId, destination); yield break; }
                agent.isStopped = false; agent.SetPath(path);
                var lastProgress = transform.position;
                var lastProgressAt = Time.realtimeSinceStartup;
                var targetXZ = new Vector2(sample.position.x, sample.position.z);
                while (agent.pathPending || (new Vector2(transform.position.x, transform.position.z) - targetXZ).sqrMagnitude > .01f)
                {
                    if ((transform.position - lastProgress).sqrMagnitude > .0001f) { lastProgress = transform.position; lastProgressAt = Time.realtimeSinceStartup; }
                    else if (!agent.pathPending && Time.realtimeSinceStartup - lastProgressAt > 2f) { if (CloseEnough(destinationId, destination)) break; AbortMovement("Courtroom path stalled", destinationId, destination); yield break; }
                    yield return null;
                }
                if (agent.pathStatus != NavMeshPathStatus.PathComplete && !CloseEnough(destinationId, destination)) { AbortMovement("Path became unreachable", destinationId, destination); yield break; }
            }
            else
            {
                // Isolated tests have no baked scene. Production movement always has the navigation surface.
                while ((transform.position - destination).sqrMagnitude > .01f)
                {
                    var direction = destination - transform.position;
                    transform.position = Vector3.MoveTowards(transform.position, destination, Time.deltaTime * 3f);
                    if (direction.sqrMagnitude > .0001f) transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(direction), Time.deltaTime * 8f);
                    yield return null;
                }
            }
            Finish(arrival, destinationId);
        }
        private void Finish(CourtroomAnimationAction arrival, CourtroomPositionId? destination) { if (agent != null && agent.isOnNavMesh) agent.isStopped = true; if (destination.HasValue) CurrentPosition = destination.Value; IsMoving = false; State = CourtroomCharacterState.Waiting; if (footIk != null) footIk.IsMovementActive = false; if (arrival != CourtroomAnimationAction.Idle) Play(arrival); else Play(CourtroomAnimationAction.Idle); if (destination.HasValue && positions != null && positions.TryGetPlacement(destination.Value, out var face, out var exact)) SettleAt(positions.Get(destination.Value).position, face, exact); }
        // D-410: a neighbour standing on the mark, or a seat carved out of the mesh, leaves the agent a step short;
        // within a step it settles there (an exact placement onto its marker) rather than freezing mid-aisle.
        private bool CloseEnough(CourtroomPositionId? id, Vector3 destination)
        {
            var gap = new Vector2(transform.position.x - destination.x, transform.position.z - destination.z).magnitude;
            if (gap <= .6f) return true;
            return id.HasValue && positions != null && positions.TryGetPlacement(id.Value, out _, out var exact) && exact && gap <= 2.5f;
        }
        private void AbortMovement(string reason, CourtroomPositionId? destination, Vector3 point) { if (agent != null && agent.isOnNavMesh) agent.isStopped = true; IsMoving = false; State = CourtroomCharacterState.Waiting; if (footIk != null) footIk.IsMovementActive = false; Debug.LogError($"{reason} for {CharacterId}: {destination?.ToString() ?? point.ToString()}; retaining current pose."); }
        private void ConfigureNavigation()
        {
            var navigation = FindFirstObjectByType<CourtroomNavigation>();
            if (navigation == null || !navigation.IsReady) return;
            if (agent == null)
            {
                agent = (TryGetComponent<NavMeshAgent>(out var foundNavMeshAgent) ? foundNavMeshAgent : gameObject.AddComponent<NavMeshAgent>());
                if (agent == null) return;
                agent.speed = 1.5f; agent.angularSpeed = 540f; agent.acceleration = 7f; agent.radius = .18f; agent.stoppingDistance = .05f; agent.updateRotation = true;
                var animator = GetComponent<Animator>(); if (animator != null) animator.applyRootMotion = false;
            }
            if (agent.enabled && !agent.isOnNavMesh && NavMesh.SamplePosition(transform.position, out var start, 3f, NavMesh.AllAreas)) agent.Warp(start.position);
        }
    }
}
