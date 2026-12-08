using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Fake depth for a window's exterior photo card (a quad just in front of a solid wall). The card shows a zoomed
    // crop of its photo; the crop slides opposite to the camera's movement across the window, scaled by how far the
    // virtual view is behind the glass, so the scenery reads as distant instead of printed on the glass.
    [RequireComponent(typeof(Renderer))]
    public sealed class CourtroomWindowParallax : MonoBehaviour
    {
        private const float Zoom = .78f;          // fraction of the photo visible at once
        private const float ViewDepth = 25f;      // metres the scenery appears to be behind the glass
        private Material material; private Vector2 baseScale, baseOffset, crop;
        private Vector3 centre; private Vector3 axisU, axisV; private float uPerMetre, vPerMetre;

        private void Start()
        {
            var renderer = GetComponent<Renderer>(); var filter = GetComponent<MeshFilter>();
            var mesh = filter != null ? filter.sharedMesh : null;
            if (mesh == null || !mesh.isReadable || mesh.vertexCount < 3) { enabled = false; return; }
            material = renderer.material; baseScale = material.mainTextureScale; baseOffset = material.mainTextureOffset;
            centre = renderer.bounds.center;
            // Learn how world position maps to UV across the card from its own vertices.
            var vertices = mesh.vertices; var uvs = mesh.uv; var world = new Vector3[vertices.Length];
            for (var i = 0; i < vertices.Length; i++) world[i] = transform.TransformPoint(vertices[i]);
            axisU = Vector3.forward; axisV = Vector3.up; // side-wall windows: across = world z, up = world y
            int zMin = 0, zMax = 0, yMin = 0, yMax = 0;
            for (var i = 1; i < world.Length; i++)
            {
                if (world[i].z < world[zMin].z) zMin = i; if (world[i].z > world[zMax].z) zMax = i;
                if (world[i].y < world[yMin].y) yMin = i; if (world[i].y > world[yMax].y) yMax = i;
            }
            uPerMetre = (uvs[zMax].x - uvs[zMin].x) / Mathf.Max(.01f, world[zMax].z - world[zMin].z);
            vPerMetre = (uvs[yMax].y - uvs[yMin].y) / Mathf.Max(.01f, world[yMax].y - world[yMin].y);
            // Crop so the photo keeps its own pixel aspect on this card (the authored UVs squeezed the whole photo
            // into every window, which read as a stretched print), and soften it a little like distant, out-of-focus scenery.
            crop = new Vector2(Zoom, Zoom);
            var texture = material.mainTexture;
            if (texture != null)
            {
                texture.mipMapBias = .8f;
                var cardAspect = Mathf.Abs(world[zMax].z - world[zMin].z) / Mathf.Max(.01f, world[yMax].y - world[yMin].y);
                var spanU = Mathf.Abs((uvs[zMax].x - uvs[zMin].x) * baseScale.x); var spanV = Mathf.Abs((uvs[yMax].y - uvs[yMin].y) * baseScale.y);
                var regionAspect = spanU * texture.width / Mathf.Max(.0001f, spanV * texture.height); // photo pixels the card spans
                crop.x = Zoom * cardAspect / Mathf.Max(.01f, regionAspect);
                if (crop.x > 1f) crop /= crop.x;
            }
        }

        private void LateUpdate()
        {
            var camera = Camera.main; if (camera == null || material == null) return;
            var toCamera = camera.transform.position - centre;
            var distance = Mathf.Max(.5f, Mathf.Abs(toCamera.x));
            var follow = ViewDepth / (ViewDepth + distance);   // distant scenery shifts with the viewer
            var slack = (Vector2.one - crop) / 2f;               // how far the crop may slide before reaching the photo's edge
            var du = Mathf.Clamp(-Vector3.Dot(toCamera, axisU) * uPerMetre * follow * crop.x * .25f, -slack.x, slack.x);
            var dv = Mathf.Clamp(-Vector3.Dot(toCamera, axisV) * vPerMetre * follow * crop.y * .25f, -slack.y, slack.y);
            material.mainTextureScale = Vector2.Scale(baseScale, crop);
            material.mainTextureOffset = baseOffset + Vector2.Scale(baseScale, new Vector2(slack.x + du, slack.y + dv));
        }

        private void OnDestroy() { if (material != null) Destroy(material); }
    }
}
