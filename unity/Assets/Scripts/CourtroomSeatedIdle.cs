using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Gallery spectators and the court reader are unrigged seated sculpts, so they cannot bend. A subtle, randomly
    // phased breathing rise and a slow shift of attention keep the public area from looking frozen.
    public sealed class CourtroomSeatedIdle : MonoBehaviour
    {
        private Vector3 baseScale; private Quaternion baseRotation;
        private float phase, breathPeriod, turnPeriod, turnDegrees;

        private void Start()
        {
            baseScale = transform.localScale; baseRotation = transform.localRotation;
            var random = new System.Random(GetInstanceID());
            phase = (float)random.NextDouble() * 20f;
            breathPeriod = 3.6f + (float)random.NextDouble() * 1.4f;
            turnPeriod = 9f + (float)random.NextDouble() * 7f;
            turnDegrees = 2f + (float)random.NextDouble() * 3f;
        }

        private void Update()
        {
            var t = Time.time + phase;
            var breath = Mathf.Sin(t * Mathf.PI * 2f / breathPeriod);
            transform.localScale = new Vector3(baseScale.x * (1f + .004f * breath), baseScale.y * (1f + .006f * breath), baseScale.z);
            // Eased look to one side and back, as someone following the speaker would.
            var look = Mathf.SmoothStep(-1f, 1f, .5f + .5f * Mathf.Sin(t * Mathf.PI * 2f / turnPeriod));
            transform.localRotation = baseRotation * Quaternion.Euler(0f, look * turnDegrees, 0f);
        }
    }
}
