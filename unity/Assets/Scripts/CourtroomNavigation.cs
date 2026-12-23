using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AI;

namespace NizamEQanoon.Unity
{
    // Runtime courtroom geometry is procedural, so build its small navigation surface after the floor exists.
    public sealed class CourtroomNavigation : MonoBehaviour
    {
        private NavMeshData data;
        private NavMeshDataInstance instance;
        public bool IsReady { get; private set; }

        public void Build()
        {
            if (IsReady) return;
            var roomFloor = GameObject.Find("Floor") ?? GameObject.Find("Courtroom Floor");
            var floorRenderer = roomFloor == null ? null : roomFloor.GetComponent<Renderer>();
            var roomBounds = floorRenderer != null ? floorRenderer.bounds : new Bounds(Vector3.zero, new Vector3(21f, 0f, 20f));
            var floor = GameObject.Find("Courtroom Navigation Floor");
            if (floor == null)
            {
                floor = GameObject.CreatePrimitive(PrimitiveType.Plane); floor.name = "Courtroom Navigation Floor";
                floor.GetComponent<Renderer>().enabled = false; Destroy(floor.GetComponent<Collider>());
            }
            floor.transform.position = new Vector3(roomBounds.center.x, 0f, roomBounds.center.z);
            floor.transform.localScale = new Vector3(roomBounds.size.x / 10f, 1f, roomBounds.size.z / 10f);
            var filter = floor.GetComponent<MeshFilter>();
            var sources = new List<NavMeshBuildSource> {
                new NavMeshBuildSource { shape = NavMeshBuildSourceShape.Mesh, sourceObject = filter.sharedMesh, transform = filter.transform.localToWorldMatrix, area = 0 }
            };
            var settings = NavMesh.GetSettingsByID(0);
            // Built for the courtroom's people (agent radius .18), not the default half-metre body: at .5 the rostrum and the
            // counsel desks sealed the well, and no one could walk from the entrance to the bar (found D-410).
            settings.agentRadius = .2f;
            data = NavMeshBuilder.BuildNavMeshData(settings, sources, new Bounds(floor.transform.position + Vector3.up, new Vector3(roomBounds.size.x + 1f, 3f, roomBounds.size.z + 1f)), Vector3.zero, Quaternion.identity);
            if (data == null) { Debug.LogError("Courtroom navigation build failed."); return; }
            instance = NavMesh.AddNavMeshData(data);
            IsReady = instance.valid;
            // Authored furniture is marked by the bootstrap at its semantic root (rather than
            // relying on a renderer name supplied by the art export).  One obstacle covers all
            // LOD renderers, so a desk cannot lose collision when its LOD changes.
            foreach (var marker in FindObjectsByType<CourtroomNavigationObstacle>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                AddObstacle(marker.gameObject);
            foreach (var renderer in FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                if (renderer.GetComponentInParent<CourtroomNavigationObstacle>() == null && IsFallbackFurniture(renderer.name)) AddObstacle(renderer.gameObject);
            if (!IsReady) Debug.LogError("Courtroom navigation was not registered.");
        }

        private static bool IsFallbackFurniture(string name) => name.Contains("Table") || name.Contains("Desk") || name.Contains("Bench") || name.Contains("Dais") || name.Contains("Stand") || name.Contains("Podium") || name.Contains("Gallery") || name.Contains("Wall") || name.Contains("Rail") || name.Contains("Chair") || name.Contains("Area");
        private static void AddObstacle(GameObject target)
        {
            if (target.GetComponent<NavMeshObstacle>() != null) return;
            var renderers = target.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length == 0) return;
            var bounds = renderers[0].bounds;
            for (var index = 1; index < renderers.Length; index++) bounds.Encapsulate(renderers[index].bounds);
            var obstacle = target.AddComponent<NavMeshObstacle>();
            // The box is in the object's own space: the world size is brought into it too, or a model imported at 100x scale
            // carves a box a hundred times its size and the whole floor stops being walkable (found D-410).
            var local = target.transform.InverseTransformVector(bounds.size);
            obstacle.carving = true; obstacle.shape = NavMeshObstacleShape.Box; obstacle.center = target.transform.InverseTransformPoint(bounds.center);
            obstacle.size = new Vector3(Mathf.Abs(local.x), Mathf.Abs(local.y), Mathf.Abs(local.z));
        }

        private void OnDestroy() { if (instance.valid) instance.Remove(); IsReady = false; }
    }

    // An explicit authored-furniture marker.  CourtroomBootstrap adds it to the known FBX roots
    // so navigation does not silently depend on artist-defined renderer names.
    public sealed class CourtroomNavigationObstacle : MonoBehaviour { }
}
