using UnityEngine;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomCameraController : MonoBehaviour
    {
        private const float ZoomedOutFieldOfView = 52f;
        private const float ZoomedInFieldOfView = 28f;
        private const float DefaultZoom = .54625f; // Preserves the approved 38.89-degree default view.
        private struct CameraPreset
        {
            public string label; public Vector3 position; public Vector3 lookAt;
            public CameraPreset(string value, Vector3 point, Vector3 target) { label = value; position = point; lookAt = target; }
        }
        private Transform judge;
        private Transform focus;
        public CourtroomCameraTarget CurrentTarget { get; private set; } = CourtroomCameraTarget.WideCourtroom;

        private Transform defence;
        private Transform prosecution;
        private Transform witness;
        private Transform accused;
        private Transform wide;
        private Transform evidence;
        private Transform desiredCamera;
        private Transform judgeFraming;
        private Transform wideFraming;
        private Transform defenceFraming;
        private Transform playerFollow;
        private Transform portraitHead;
        private Renderer[] portraitRenderers;

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget)
            => Initialize(judgeTarget, defenceTarget, prosecutionTarget, witnessTarget, witnessTarget, null, null, null, null, null, null);

        public void Initialize(Transform judgeTarget, Transform defenceTarget, Transform prosecutionTarget, Transform witnessTarget, Transform accusedTarget,
            Transform judgeCamera, Transform defenceCamera, Transform prosecutionCamera, Transform witnessCamera, Transform accusedCamera, Transform wideCamera)
        {
            judge = judgeTarget; defence = defenceTarget; prosecution = prosecutionTarget; witness = witnessTarget;
            accused = accusedTarget; wide = wideCamera; evidence = judgeCamera;
            judgeView = judgeCamera; defenceView = defenceCamera; prosecutionView = prosecutionCamera; witnessView = witnessCamera; accusedView = accusedCamera;
        }
        public void SetEvidenceTarget(Transform target) => evidence = target;
        public void SetFramingTargets(Transform judgeTarget, Transform wideTarget, Transform defenceTarget = null) { judgeFraming = judgeTarget; wideFraming = wideTarget; defenceFraming = defenceTarget; }
        private Transform judgeView;
        private Transform defenceView;
        private Transform prosecutionView;
        private Transform witnessView;
        private Transform accusedView;
        private CameraPreset[] presets;
        private int presetIndex;
        private bool hasPreset;
        public string CurrentViewLabel { get; private set; } = "Camera";
        public float Zoom { get; private set; } = DefaultZoom;

        public void SetZoom(float value)
        {
            Zoom = Mathf.Clamp01(value);
            if (Camera.main != null) Camera.main.fieldOfView = Mathf.Lerp(ZoomedOutFieldOfView, ZoomedInFieldOfView, Zoom);
        }

        // Profiling aid: when hard-locked the camera is pinned to one fixed pose every frame and every
        // external cut request (Focus/SnapFocus/CycleView) is ignored, so frame-time samples are comparable.
        private bool hardLocked;
        private Vector3 lockPosition;
        private Vector3 lockLookAt;
        public bool IsHardLocked => hardLocked;
        public void HardLock(Vector3 position, Vector3 lookAt) { hardLocked = true; lockPosition = position; lockLookAt = lookAt; }
        public void ClearHardLock() => hardLocked = false;

        private void LateUpdate()
        {
            if (Camera.main == null) return;
            Camera.main.fieldOfView = Mathf.Lerp(ZoomedOutFieldOfView, ZoomedInFieldOfView, Zoom) - punch;
            punch = Mathf.MoveTowards(punch, 0f, Time.deltaTime * 9f);
            if (hardLocked)
            {
                var locked = Camera.main.transform;
                locked.position = lockPosition;
                locked.rotation = Quaternion.LookRotation(lockLookAt - lockPosition);
                return;
            }
            if (playerFollow != null)
            {
                var position = playerFollow.position + new Vector3(0, 2.1f, -4.2f);
                Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, position, Time.deltaTime * 6f);
                Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(playerFollow.position + Vector3.up * 1.25f - Camera.main.transform.position), Time.deltaTime * 7f);
                return;
            }
            if (hasPreset)
            {
                Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, presets[presetIndex].position, Time.deltaTime * (Time.time < driftUntil ? .55f : 3f));
                Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(PresetLookAt() - Camera.main.transform.position), Time.deltaTime * 4f);
                return;
            }
            if (desiredCamera != null) Camera.main.transform.position = Vector3.Lerp(Camera.main.transform.position, desiredCamera.position, Time.deltaTime * 3f);
            if (focus != null) Camera.main.transform.rotation = Quaternion.Slerp(Camera.main.transform.rotation, Quaternion.LookRotation(focus.position - Camera.main.transform.position), Time.deltaTime * 4f);
        }

        public void Focus(CourtroomCameraTarget target)
        {
            if (hardLocked) return;
            CurrentTarget = target;
            presets = PresetsFor(target); presetIndex = 0; hasPreset = presets.Length > 0; CurrentViewLabel = hasPreset ? presets[0].label : "Camera";
            focus = target == CourtroomCameraTarget.Defence ? defenceFraming ?? defence
                : target == CourtroomCameraTarget.Prosecution ? prosecution
                : target == CourtroomCameraTarget.Witness ? witness
                : target == CourtroomCameraTarget.Accused ? accused
                : target == CourtroomCameraTarget.Evidence ? evidence
                : target == CourtroomCameraTarget.WideCourtroom ? wideFraming ?? judge
                : judgeFraming ?? judge;
            desiredCamera = target == CourtroomCameraTarget.Defence ? defenceView : target == CourtroomCameraTarget.Prosecution ? prosecutionView
                : target == CourtroomCameraTarget.Witness ? witnessView : target == CourtroomCameraTarget.Accused ? accusedView
                : target == CourtroomCameraTarget.Evidence ? judgeView : target == CourtroomCameraTarget.Judge ? judgeView : wide;
            var actor = target == CourtroomCameraTarget.Defence ? defence : target == CourtroomCameraTarget.Prosecution ? prosecution : target == CourtroomCameraTarget.Witness ? witness : target == CourtroomCameraTarget.Accused ? accused : judge;
            portraitHead = null; portraitRenderers = null;
            if (actor != null && target != CourtroomCameraTarget.WideCourtroom && target != CourtroomCameraTarget.Evidence)
            {
                var animator = actor.GetComponentInChildren<Animator>();
                if (animator != null && animator.isHuman) portraitHead = animator.GetBoneTransform(HumanBodyBones.Head);
                if (portraitHead == null) portraitRenderers = actor.GetComponentsInChildren<Renderer>();
            }
            foreach (var ik in FindObjectsByType<CourtroomFootIk>(FindObjectsInactive.Exclude, FindObjectsSortMode.None)) ik.IsFocused = actor != null && ik.transform == actor;
        }

        public void CycleView()
        {
            if (hardLocked) return;
            EndPlayerFollow();
            if (presets == null || presets.Length == 0) Focus(CurrentTarget);
            else
            {
                presetIndex = (presetIndex + 1) % presets.Length;
                var label = presets[presetIndex].label; // counsel may have moved to the rostrum since the focus (D-414)
                if (label == "Defence D1 - Counsel") presets[presetIndex] = CounselShot(true);
                else if (label == "Prosecution P1 - Counsel") presets[presetIndex] = CounselShot(false);
                CurrentViewLabel = presets[presetIndex].label;
            }
        }

        private static CameraPreset[] WithUniversal(params CameraPreset[] speakerViews)
        {
            var all = new CameraPreset[speakerViews.Length + 2]; speakerViews.CopyTo(all, 0);
            all[all.Length - 2] = new CameraPreset("Full Court - Centre", new Vector3(0, 3.5f, -9.2f), new Vector3(0, 1.95f, 3.5f)); // establishing view: bench, counsel and witness fill the frame
            all[all.Length - 1] = new CameraPreset("Full Court - Side", new Vector3(6.15f, 3.25f, -8.4f), new Vector3(0, 2.5f, 3.2f));
            return all;
        }

        private Vector3 PresetLookAt()
        {
            var authored = presets[presetIndex].lookAt;
            if (presetIndex != 0) return authored; // Preserve authored establishing and alternate views.
            Vector3 head;
            if (portraitHead != null) head = portraitHead.position;
            else
            {
                Bounds? bounds = null;
                foreach (var renderer in portraitRenderers ?? System.Array.Empty<Renderer>())
                {
                    if (renderer == null || !renderer.enabled || !renderer.gameObject.activeInHierarchy) continue;
                    if (bounds == null) bounds = renderer.bounds;
                    else { var combined = bounds.Value; combined.Encapsulate(renderer.bounds); bounds = combined; }
                }
                if (bounds == null) return authored;
                var body = bounds.Value;
                head = new Vector3(body.center.x, body.max.y - body.size.y * .08f, body.center.z);
            }
            // Place the face above centre, leaving the bottom of the shot for dialogue and input.
            var distance = Vector3.Distance(Camera.main.transform.position, head);
            return head - Vector3.up * (distance * Mathf.Tan(Camera.main.fieldOfView * Mathf.Deg2Rad * .5f) * .24f);
        }

        /// <summary>Counsel's close-up from where counsel now stands (D-414): across the well and a little in front, so the
        /// wall, not the open rear, is behind. At counsel's table this is the authored shot; at the rostrum it follows.</summary>
        private CameraPreset CounselShot(bool defenceSide)
        {
            var actor = defenceSide ? defence : prosecution;
            var spot = actor == null ? new Vector3(defenceSide ? -2.55f : 2.55f, 0f, .65f) : new Vector3(actor.position.x, 0f, actor.position.z);
            var eye = defenceSide ? 1.68f : 1.8f; var face = defenceSide ? 1.45f : 1.58f;
            return new CameraPreset(defenceSide ? "Defence D1 - Counsel" : "Prosecution P1 - Counsel",
                spot + new Vector3(defenceSide ? 1.55f : -1.55f, eye, .95f), spot + new Vector3(0f, face, -.05f));
        }

        private CameraPreset[] PresetsFor(CourtroomCameraTarget target)
        {
            if (target == CourtroomCameraTarget.Judge) return WithUniversal(
                new CameraPreset("Judge J1 - Bench", new Vector3(0, 2.6f, .9f), new Vector3(0, 2.25f, 5.95f)),
                new CameraPreset("Judge J2 - From Counsel", new Vector3(0, 2.85f, -5.2f), new Vector3(0, 2.35f, 3.5f)));
            if (target == CourtroomCameraTarget.Defence) return WithUniversal(
                CounselShot(true), // across the well: the left wall, not the open rear, is behind
                new CameraPreset("Defence D2 - Wide", new Vector3(-2.8f, 3.6f, -11f), new Vector3(-2.2f, 1.8f, 2.0f)));
            if (target == CourtroomCameraTarget.Prosecution) return WithUniversal(
                CounselShot(false),
                new CameraPreset("Prosecution P2 - Wide", new Vector3(2.8f, 3.6f, -10.5f), new Vector3(2.2f, 1.8f, 2.0f)));
            if (target == CourtroomCameraTarget.Witness) return WithUniversal(
                new CameraPreset("Witness W1 - Box", new Vector3(.9f, 2.15f, 3.1f), new Vector3(3.7f, 1.95f, 1.5f)),
                new CameraPreset("Witness W2 - Courtroom", new Vector3(-2.8f, 3.6f, -11f), new Vector3(2.8f, 1.8f, 1.9f)));
            if (target == CourtroomCameraTarget.Accused) return WithUniversal(
                new CameraPreset("Accused A1 - Defence Side", new Vector3(-5.9f, 2.9f, .3f), new Vector3(-3.5f, 1.15f, -2.2f))); // pitched down so the open rear of the room stays out of frame
            return WithUniversal();
        }

        // The director (D-410) cuts rather than pans: a hard cut to the speaker, then a slow push-in while they speak.
        private float punch;
        private float driftUntil;
        private const float DriftDistance = .32f;
        public void Punch(float degrees) => punch = Mathf.Max(punch, degrees);
        public void Frame(string label, Vector3 position, Vector3 lookAt, bool drift)
        {
            if (hardLocked) return;
            EndPlayerFollow();
            presets = WithUniversal(new CameraPreset(label, position, lookAt)); presetIndex = 0; hasPreset = true; CurrentViewLabel = label;
            portraitHead = null; portraitRenderers = null;
            Place(drift);
        }
        public void SnapFocus(CourtroomCameraTarget target) => SnapFocus(target, false);
        public void SnapFocus(CourtroomCameraTarget target, bool drift)
        {
            if (hardLocked) return;
            EndPlayerFollow();
            Focus(target);
            if (Camera.main == null) return;
            if (hasPreset) { Place(drift); return; }
            if (desiredCamera != null) Camera.main.transform.position = desiredCamera.position;
            if (focus != null) Camera.main.transform.rotation = Quaternion.LookRotation(focus.position - Camera.main.transform.position);
        }
        private void Place(bool drift)
        {
            if (Camera.main == null) return;
            var shot = presets[presetIndex].position; Camera.main.transform.position = shot;
            var look = PresetLookAt();
            if (drift) { Camera.main.transform.position = shot - (look - shot).normalized * DriftDistance; driftUntil = Time.time + 5f; } else driftUntil = 0f;
            Camera.main.transform.LookAt(look);
        }
        public void BeginPlayerFollow(Transform target) { if (!hardLocked) playerFollow = target; }
        public void EndPlayerFollow() { playerFollow = null; }
    }
}
