using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AI;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomPositions : MonoBehaviour
    {
        private readonly Dictionary<CourtroomPositionId, Transform> positions = new Dictionary<CourtroomPositionId, Transform>();

        public Transform Create(CourtroomPositionId id, Vector3 location)
        {
            var marker = new GameObject(id.ToString()).transform;
            marker.SetParent(transform, false);
            marker.position = location;
            positions[id] = marker;
            return marker;
        }

        public Transform Get(CourtroomPositionId id) => positions.TryGetValue(id, out var value) ? value : null;

        // Furniture is carved out of the NavMesh, so a character can only walk *up to* a witness box or
        // chair. A placement settles the character onto the exact marker (off-mesh) and turns them to face the court.
        private readonly Dictionary<CourtroomPositionId, (Vector3 face, bool exact)> placements = new Dictionary<CourtroomPositionId, (Vector3, bool)>();
        public void SetPlacement(CourtroomPositionId id, Vector3 faceTowards, bool exact) => placements[id] = (faceTowards, exact);
        public bool TryGetPlacement(CourtroomPositionId id, out Vector3 faceTowards, out bool exact)
        {
            var found = placements.TryGetValue(id, out var value);
            faceTowards = value.face; exact = value.exact; return found;
        }
        public bool ValidateWalkable(float radius = 3f)
        {
            var valid = true;
            foreach (var pair in positions)
                if (!NavMesh.SamplePosition(pair.Value.position, out _, radius, NavMesh.AllAreas)) { valid = false; Debug.LogError("Courtroom position is not on the baked NavMesh: " + pair.Key); }
            return valid;
        }
    }
}
