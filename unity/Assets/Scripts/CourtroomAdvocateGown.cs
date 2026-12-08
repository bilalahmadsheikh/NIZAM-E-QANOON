using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Advocates in Pakistani superior courts wear an open black gown over the black coat. The cast meshes have no
    // gown, so one is built at runtime: a draped sheet from the shoulders to below the knees, open at the front,
    // riding on the chest bone of a Humanoid character (measured from its own skeleton, so it fits any build).
    public static class CourtroomAdvocateGown
    {
        private const int Rings = 14, Segments = 28;
        private const float OpenFrontDegrees = 100f; // the gown hangs open over the coat

        public static void Dress(Transform character)
        {
            var animator = character.GetComponentInChildren<Animator>();
            if (animator == null || !animator.isHuman) return;
            Transform Bone(HumanBodyBones b) => animator.GetBoneTransform(b);
            var chest = Bone(HumanBodyBones.UpperChest) ?? Bone(HumanBodyBones.Chest) ?? Bone(HumanBodyBones.Spine);
            var leftArm = Bone(HumanBodyBones.LeftUpperArm); var rightArm = Bone(HumanBodyBones.RightUpperArm);
            var knee = Bone(HumanBodyBones.LeftLowerLeg); var foot = Bone(HumanBodyBones.LeftFoot); var toes = Bone(HumanBodyBones.LeftToes);
            if (chest == null || leftArm == null || rightArm == null || knee == null || foot == null) return;

            var up = Vector3.up;
            var forward = toes != null ? Vector3.ProjectOnPlane(toes.position - foot.position, up).normalized : character.forward;
            if (forward.sqrMagnitude < .5f) forward = character.forward;
            var right = Vector3.Cross(up, forward);
            var halfShoulders = Vector3.Distance(leftArm.position, rightArm.position) / 2f;
            var top = (leftArm.position.y + rightArm.position.y) / 2f + .03f;
            var bottom = knee.position.y - .12f;
            var axis = new Vector3(chest.position.x, 0f, chest.position.z) - forward * .02f;

            var vertices = new Vector3[(Rings + 1) * (Segments + 1)]; var uv = new Vector2[vertices.Length];
            var triangles = new int[Rings * Segments * 6];
            for (var r = 0; r <= Rings; r++)
            {
                var t = r / (float)Rings; var y = Mathf.Lerp(top, bottom, t);
                var halfWidth = halfShoulders + Mathf.Lerp(.02f, .16f, t);      // flares toward the hem
                var halfDepth = Mathf.Lerp(.13f, .24f, t);
                for (var s = 0; s <= Segments; s++)
                {
                    // θ = 0 directly behind; the front OpenFrontDegrees are left open.
                    var sweep = 360f - OpenFrontDegrees; var theta = (-sweep / 2f + sweep * s / Segments) * Mathf.Deg2Rad;
                    var fold = 1f + .035f * Mathf.Sin(theta * 9f) * t;               // soft vertical folds lower down
                    var p = axis - forward * (Mathf.Cos(theta) * halfDepth * fold) + right * (Mathf.Sin(theta) * halfWidth * fold) + up * y;
                    var i = r * (Segments + 1) + s; vertices[i] = p; uv[i] = new Vector2(s / (float)Segments, 1f - t);
                    if (r == Rings || s == Segments) continue;
                    var k = (r * Segments + s) * 6;
                    triangles[k] = i; triangles[k + 1] = i + 1; triangles[k + 2] = i + Segments + 1;
                    triangles[k + 3] = i + 1; triangles[k + 4] = i + Segments + 2; triangles[k + 5] = i + Segments + 1;
                }
            }
            var mesh = new Mesh { name = "Advocate gown", vertices = vertices, uv = uv, triangles = triangles };
            mesh.RecalculateNormals(); mesh.RecalculateBounds();

            var gown = new GameObject("Advocate Gown", typeof(MeshFilter), typeof(MeshRenderer));
            gown.transform.SetParent(chest, false); gown.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            gown.transform.localScale = new Vector3(1f / chest.lossyScale.x, 1f / chest.lossyScale.y, 1f / chest.lossyScale.z);
            // Mesh was built in world space; re-express it in the chest's space so it rides the chest bone.
            var local = new Vector3[vertices.Length];
            for (var i = 0; i < vertices.Length; i++) local[i] = gown.transform.InverseTransformPoint(vertices[i]);
            mesh.vertices = local; mesh.RecalculateNormals(); mesh.RecalculateBounds();
            gown.GetComponent<MeshFilter>().sharedMesh = mesh;
            var shader = Shader.Find("Courtroom/DoubleSidedStandard") ?? Shader.Find("Standard");
            var cloth = new Material(shader) { name = "Advocate gown cloth", color = new Color(.035f, .035f, .04f) };
            cloth.SetFloat("_Glossiness", .22f);
            var renderer = gown.GetComponent<MeshRenderer>(); renderer.sharedMaterial = cloth;
        }
    }
}
