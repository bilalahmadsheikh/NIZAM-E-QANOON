using System;
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace NizamEQanoon.Unity.Tests.PlayMode
{
    public sealed class WindowParallaxTests
    {
        [UnityTest]
        public IEnumerator EveryWindowHasOneOffsetSixTriangleForegroundSlice()
        {
            new GameObject("Window parallax test bootstrap").AddComponent<CourtroomBootstrap>();
            yield return null;

            var environment = GameObject.Find("Courtroom Modern - Authored");
            var floor = GameObject.Find("Floor").GetComponent<Renderer>().bounds;
            Assert.AreEqual(22f, floor.size.x, .05f, "The enlarged room must retain its authored width.");
            Assert.AreEqual(28f, floor.size.z, .05f);
            var navigationFloor = GameObject.Find("Courtroom Navigation Floor").GetComponent<Renderer>().bounds;
            Assert.AreEqual(floor.size.x, navigationFloor.size.x, .01f);
            Assert.AreEqual(floor.size.z, navigationFloor.size.z, .01f);
            Assert.AreEqual(floor.center.z, navigationFloor.center.z, .01f);
            Assert.AreEqual(3.06f, GameObject.Find("Approved_CounselDesk_Left_LOD0").GetComponent<Renderer>().bounds.size.x, .03f,
                "Enlarging architecture must not enlarge the furniture.");
            var far = Array.FindAll(environment.GetComponentsInChildren<Renderer>(true), renderer =>
                renderer.name.StartsWith("ExteriorPhotoBackdrop_", StringComparison.Ordinal));
            var near = Array.FindAll(environment.GetComponentsInChildren<MeshRenderer>(true), renderer =>
                renderer.name.StartsWith("ExteriorForegroundSlice_", StringComparison.Ordinal));
            Assert.AreEqual(6, far.Length);
            Assert.AreEqual(6, near.Length);
            foreach (var foreground in near)
            {
                Assert.AreEqual(6, foreground.GetComponent<MeshFilter>().sharedMesh.GetIndexCount(0) / 3);
                var matchingFar = Array.Find(far, card => card.name.EndsWith(foreground.name.Substring("ExteriorForegroundSlice_".Length), StringComparison.Ordinal));
                Assert.IsNotNull(matchingFar);
                Assert.AreEqual(1.20f, Mathf.Abs(Mathf.Abs(matchingFar.bounds.center.x) - Mathf.Abs(foreground.bounds.center.x)), .02f);
            }
        }
    }
}
