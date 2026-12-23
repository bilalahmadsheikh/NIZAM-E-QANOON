using UnityEngine;
using System.Collections;
using UnityEngine.Rendering;

namespace NizamEQanoon.Unity
{
    public sealed class CourtroomBootstrap : MonoBehaviour
    {
        private bool checkingConnection;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void EnsureBootstrap()
        {
            if (FindFirstObjectByType<CourtroomBootstrap>() == null)
                new GameObject("Courtroom Prototype").AddComponent<CourtroomBootstrap>();
        }

        // D-415: the courtroom needs no more than 60 frames a second, and 20 when it is not in front; an uncapped or
        // display-rate frame loop took half the laptop's CPU from the voices made beside it (Kokoro 0.9 -> 0.5 real time).
        public const int FocusedFrameRate = 60, BackgroundFrameRate = 20;
        private void OnApplicationFocus(bool focused) { if (!Application.isEditor) Application.targetFrameRate = focused ? FocusedFrameRate : BackgroundFrameRate; }

        private void Start()
        {
            Application.runInBackground = true;
            if (!Application.isEditor) { QualitySettings.vSyncCount = 0; Application.targetFrameRate = Application.isFocused ? FocusedFrameRate : BackgroundFrameRate; }
            var camera = Camera.main ?? new GameObject("Main Camera", typeof(Camera)).GetComponent<Camera>(); camera.tag = "MainCamera"; camera.fieldOfView = 38.89f; camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.04f, .055f, .075f); camera.transform.position = new Vector3(0, 2.85f, -5.2f); camera.transform.LookAt(new Vector3(0, 2.35f, 3.5f));
            camera.allowHDR = true; camera.renderingPath = RenderingPath.DeferredShading; QualitySettings.shadows = ShadowQuality.All; QualitySettings.shadowResolution = ShadowResolution.High; QualitySettings.shadowDistance = 35f; QualitySettings.shadowCascades = 2; // 0 is not a valid cascade count and silently disables all directional shadows.
            var listener = FindFirstObjectByType<AudioListener>() ?? camera.gameObject.AddComponent<AudioListener>(); listener.enabled = true;
            // A stopped/restarted Editor session can retain a paused or zeroed listener even when Game-view audio is unmuted.
            AudioListener.pause = false; AudioListener.volume = 1f;
            ConfigureLighting();
            if (camera.GetComponent<CourtroomSceneFinish>() == null) camera.gameObject.AddComponent<CourtroomSceneFinish>();
            var positions = gameObject.AddComponent<CourtroomPositions>();
            // Feet on the platform behind the bench (1.71 m); the chair cushion is centred ~6.1 m deep. The earlier
            // 1.34 m anchor suited the old judge model, whose seated pose was sculpted into the mesh.
            positions.Create(CourtroomPositionId.JudgeSeat, new Vector3(0, 1.71f, 6.05f));
            positions.Create(CourtroomPositionId.DefenceSeat, new Vector3(-2.55f, 0f, -1.45f));
            positions.Create(CourtroomPositionId.ProsecutorSeat, new Vector3(2.55f, 0f, -1.45f));
            positions.Create(CourtroomPositionId.WitnessSeat, new Vector3(5.90f, .84f, 1.50f));
            // Witness stands at the microphone end of the box; the accused sits beside defence counsel
            // (not in the witness box) so the two never share or block the same shot.
            positions.Create(CourtroomPositionId.WitnessStand, new Vector3(3.70f, .72f, 1.50f));
            positions.Create(CourtroomPositionId.AccusedSeat, new Vector3(-3.30f, 0f, -2.42f)); // hips over the seat of the chair behind defence counsel (CourtroomSetDressing)
            positions.Create(CourtroomPositionId.ClerkSeat, new Vector3(0, 1.25f, 3.8f));
            positions.Create(CourtroomPositionId.DefenceStanding, new Vector3(-2.55f, 0f, .65f));
            positions.Create(CourtroomPositionId.ProsecutorStanding, new Vector3(2.55f, 0f, .65f));
            positions.Create(CourtroomPositionId.AccusedStanding, new Vector3(-3.28f, 0f, -1.88f)); // in front of his chair's seat (front edge z -2.16), clear of it (D-414)
            positions.Create(CourtroomPositionId.CourtEntrance, new Vector3(0, 0, -5.5f));
            positions.Create(CourtroomPositionId.EvidencePresentation, new Vector3(0, 1.25f, 3));
            var bench = new Vector3(0f, 0f, 6f);
            positions.SetPlacement(CourtroomPositionId.WitnessStand, new Vector3(0f, 0f, 3.6f), true);
            positions.SetPlacement(CourtroomPositionId.WitnessSeat, new Vector3(0f, 0f, 3.6f), true);
            positions.SetPlacement(CourtroomPositionId.AccusedSeat, new Vector3(-3.30f, 0f, 6f), true);
            positions.SetPlacement(CourtroomPositionId.AccusedStanding, new Vector3(-3.10f, 0f, 6f), true);
            positions.SetPlacement(CourtroomPositionId.DefenceStanding, bench, false);
            positions.SetPlacement(CourtroomPositionId.ProsecutorStanding, bench, false);
            // D-410: defence counsel steps into the well to cross-examine, turned to the witness box; closing
            // submissions are made from the rostrum, facing the bench, as High Court counsel argue.
            positions.Create(CourtroomPositionId.CrossExamination, new Vector3(1.05f, 0f, .35f));
            positions.SetPlacement(CourtroomPositionId.CrossExamination, new Vector3(3.70f, 0f, 1.50f), false);
            positions.Create(CourtroomPositionId.Rostrum, new Vector3(0f, 0f, .95f));
            positions.SetPlacement(CourtroomPositionId.Rostrum, bench, false);
            CreateEnvironment();
            // Set dressing is added before the NavMesh bake so the rostrum is carved as an obstacle.
            CourtroomSetDressing.Apply();
            var deskSurface = GameObject.Find("Approved_CounselDesk_Left_LOD0");
            var evidencePosition = new Vector3(-2.05f, 1.05f, -.35f);
            if (deskSurface != null)
            {
                var collider = deskSurface.GetComponent<MeshCollider>();
                if (collider == null) collider = deskSurface.AddComponent<MeshCollider>();
                collider.sharedMesh = deskSurface.GetComponent<MeshFilter>().sharedMesh;
                Physics.SyncTransforms();
                if (collider.Raycast(new Ray(new Vector3(-2.05f, 3f, -.35f), Vector3.down), out var hit, 3f)) evidencePosition = hit.point + Vector3.up * .015f;
            }
            positions.Get(CourtroomPositionId.EvidencePresentation).position = evidencePosition;
            CreatePakistanFlag(new Vector3(1.17f, 1.71f, 6.30f)); // on the dais beside the presiding judge, draping over the side bay
            var navigation = gameObject.AddComponent<CourtroomNavigation>(); navigation.Build(); positions.ValidateWalkable();
            var choreography = gameObject.AddComponent<CourtroomChoreographyController>();
            CreateAudience(choreography);
            // The court reader (naib court) sits at the clerk's desk below the bench, facing the court, in shalwar kameez and
            // waistcoat (the seated sculpt used in the gallery). Already in place when court convenes.
            var clerk = CreateSupportingCharacter("Court clerk", "AudienceMan", new Vector3(-3.1f, .42f, 2.86f), true, 180f);
            if (clerk != null) { clerk.SetNavigationEnabled(false); clerk.transform.SetPositionAndRotation(new Vector3(-3.1f, .42f, 2.86f), Quaternion.Euler(0f, 180f, 0f)); clerk.gameObject.AddComponent<CourtroomSeatedIdle>(); }
            var judge = CreateJudge(positions);
            var prosecutor = CreatePerson("Prosecutor - State Counsel", CourtroomCharacterIds.Prosecution, CourtroomCharacterRole.Prosecutor, positions, CourtroomPositionId.ProsecutorStanding, new Color(.5f, .08f, .08f));
            var defence = CreatePerson("Defence Lawyer - Student Counsel", CourtroomCharacterIds.Defence, CourtroomCharacterRole.DefenceLawyer, positions, CourtroomPositionId.DefenceStanding, new Color(.1f, .17f, .35f));
            var witness = CreatePerson("Witness", CourtroomCharacterIds.Witness, CourtroomCharacterRole.Witness, positions, CourtroomPositionId.WitnessStand, new Color(.3f, .3f, .3f));
            var accused = CreatePerson("Accused", CourtroomCharacterIds.Accused, CourtroomCharacterRole.Accused, positions, CourtroomPositionId.AccusedSeat, new Color(.25f, .25f, .25f));
            if (witness != null) witness.localScale *= 1.05f; // matched to the old 1.56 m model; reads small in the raised box
            CourtroomAdvocateGown.Dress(prosecutor); CourtroomAdvocateGown.Dress(defence); // open black gown over the black coat
            foreach (var clasped in new[] { defence, witness, judge }) // sculpted with hands joined: keep the arms exactly as sculpted
                if (clasped.GetComponent<Animator>() != null && clasped.GetComponent<CourtroomSculptedArms>() == null) clasped.gameObject.AddComponent<CourtroomSculptedArms>();
            RegisterAt(choreography, prosecutor, positions, CourtroomPositionId.ProsecutorStanding, CourtroomAnimationAction.Stand);
            RegisterAt(choreography, defence, positions, CourtroomPositionId.DefenceStanding, CourtroomAnimationAction.Stand);
            RegisterAt(choreography, witness, positions, CourtroomPositionId.WitnessStand, CourtroomAnimationAction.Stand);
            // The accused sits behind defence counsel, his custody escort standing beside him.
            RegisterAt(choreography, accused, positions, CourtroomPositionId.AccusedSeat, CourtroomAnimationAction.Sit);
            StageAtEntrance(prosecutor, 1.1f); StageAtEntrance(defence, -.35f); StageAtEntrance(witness, .35f); StageAtEntrance(accused, 0f);
            var judgeView = CreateAnchor("Camera Judge", new Vector3(0, 2.85f, -5.2f));
            var defenceView = CreateAnchor("Camera Defence", new Vector3(-4.65f, 2.15f, -1.2f));
            var prosecutionView = CreateAnchor("Camera Prosecution", new Vector3(5.2f, 2.7f, -5.2f));
            var witnessView = CreateAnchor("Camera Witness", new Vector3(-5.8f, 2.8f, -3.7f));
            var accusedView = CreateAnchor("Camera Accused", new Vector3(-5.9f, 2.9f, .3f));
            var wideView = CreateAnchor("Camera Wide Courtroom", new Vector3(0, 3.5f, -9.2f));
            var judgeFraming = CreateAnchor("Camera Focus Judge", new Vector3(0, 2.62f, 2.05f));
            var wideFraming = CreateAnchor("Camera Focus Wide", new Vector3(0, 1.95f, 3.5f));
            var defenceFraming = CreateAnchor("Camera Focus Defence To Judge", new Vector3(-.35f, 2.18f, 4.5f));
            var backend = new BackendClient();
            CourtroomSetDressing.UseCourt(backend.TrialMode);
            var simulation = new CourtroomSimulation(backend, useCaseDiary: !backend.TrialMode);  // appeals are kept in the backend case diary
            gameObject.AddComponent<CourtroomHearingClock>().Initialize(simulation);
            var presentation = gameObject.AddComponent<CourtroomPresentation>(); presentation.Initialize(simulation);
            var animations = gameObject.AddComponent<CourtroomAnimationController>(); animations.Initialize(FindObjectsByType<CourtroomCharacterController>(FindObjectsSortMode.None));
            var cameraController = gameObject.AddComponent<CourtroomCameraController>(); cameraController.Initialize(judge, defence, prosecutor, witness, accused, judgeView, defenceView, prosecutionView, witnessView, accusedView, wideView); cameraController.SetFramingTargets(judgeFraming, wideFraming, defenceFraming);
            cameraController.SetEvidenceTarget(positions.Get(CourtroomPositionId.EvidencePresentation));
            presentation.ConfigureCamera(cameraController);
            var dispatcher = gameObject.AddComponent<CourtroomEventDispatcher>(); dispatcher.Initialize(simulation, animations, cameraController, presentation); dispatcher.SetChoreography(choreography);
            var playerMovement = defence.gameObject.AddComponent<CourtroomPlayerMovementController>(); playerMovement.Initialize(cameraController); dispatcher.SetPlayerMovement(playerMovement);
            var audio = gameObject.AddComponent<CourtroomAudioManager>(); audio.Initialize(); presentation.ConfigureAudio(audio);
            var trial = backend.TrialMode ? gameObject.AddComponent<CourtroomTrialController>() : null;
            if (trial != null) gameObject.AddComponent<CourtroomTutorial>().Initialize(presentation, trial);
            var voice = gameObject.AddComponent<CourtroomVoiceController>(); voice.Initialize(simulation, dispatcher, presentation, animations, audio, trial == null ? null : () => trial.CanCaptureText); playerMovement.SetVoice(voice); presentation.ConfigureVoice(voice);
            gameObject.AddComponent<EvidencePresentationController>().Initialize(simulation, dispatcher, positions);
            gameObject.AddComponent<CourtroomDeveloperPanel>().Initialize(dispatcher, voice);
            gameObject.AddComponent<CourtroomUrduLabels>(); // English + Urdu on fixed UI labels
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            gameObject.AddComponent<CourtroomVisualCapture>();
#endif
            var opening = gameObject.AddComponent<CourtroomOpeningSequence>();
            opening.Initialize(presentation, dispatcher, cameraController, voice, () =>
            {
                if (trial != null) trial.Initialize(backend, dispatcher, presentation, positions);
                else StartCoroutine(simulation.LoadCase());
            }, choreography);
            presentation.ConfigureMode(backend.TrialMode);
            presentation.ConfigureCaseDiary();
            presentation.SetConnectionRetry(() => StartCoroutine(BeginWhenReady(backend, simulation, presentation, opening)));
            presentation.ConfigureCaseNavigation(() => StartCoroutine(BeginWhenReady(backend, simulation, presentation, opening)));
        }

        private IEnumerator BeginWhenReady(BackendClient backend, CourtroomSimulation simulation, CourtroomPresentation presentation, CourtroomOpeningSequence opening)
        {
            if (opening.HasStarted || checkingConnection) yield break;
            checkingConnection = true;
            presentation.SetTrialLoading();
            var ready = false;
            yield return backend.CheckReady(value => ready = value);
            checkingConnection = false;
            if (!ready) { presentation.SetTrialUnavailable("The hearing service is offline. Start the service, then press Retry."); yield break; }
            presentation.SetTrialStage("preparation");
            if (!backend.TrialMode)
            {
                yield return simulation.PreviewCase();  // a user-built practice case opens under its own name
                if (simulation.Case != null && simulation.Case.IsUserCase) opening.UseCase(simulation.Case.title);
            }
            else yield return backend.GetTrialStory(story => { opening.UseStory(story); presentation.UseTrialStory(story); },
                error => Debug.LogWarning($"No prologue: {error}")); // D-412; D-414: the trial's own case file
            // A hearing saved by an earlier run is resumed, not begun again (D-414); the controller starts after the opening.
            if (backend.TrialMode && PlayerPrefs.HasKey("NizamEQanoon.TrialSession")) opening.Resuming();
            opening.Begin();
        }

        private static Transform CreatePerson(string name, string id, CourtroomCharacterRole role, CourtroomPositions positions, CourtroomPositionId start, Color color)
        {
            var assetRole = role == CourtroomCharacterRole.DefenceLawyer ? "DefenceLawyer" : role == CourtroomCharacterRole.Prosecutor ? "Prosecutor" : role == CourtroomCharacterRole.Witness ? "Witness" : role == CourtroomCharacterRole.Accused ? "Accused" : null;
            var prefab = assetRole == null ? null : Resources.Load<GameObject>("Prefabs/Characters/" + assetRole + "Prefab");
            var person = prefab == null ? CreateCourtroomFigure(name, color, role) : Instantiate(prefab);
            person.name = name;
            if (prefab != null) person.transform.localScale = assetRole == "DefenceLawyer" || assetRole == "Prosecutor" || assetRole == "Witness" || assetRole == "Accused" ? Vector3.one : Vector3.one * .01f;
            var controller = (person.TryGetComponent<CourtroomCharacterController>(out var foundCourtroomCharacterController) ? foundCourtroomCharacterController : person.AddComponent<CourtroomCharacterController>());
            controller.Initialize(id, role, positions, start); controller.Play(CourtroomAnimationAction.Stand); return person.transform;
        }

        private static Transform CreateJudge(CourtroomPositions positions)
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/JudgePrefab");
            if (prefab == null) return CreatePerson("Judge", CourtroomCharacterIds.Judge, CourtroomCharacterRole.Judge, positions, CourtroomPositionId.JudgeSeat, new Color(.035f, .04f, .055f));
            var judge = Instantiate(prefab); judge.name = "Judge";
            var fabricShader = Resources.Load<Shader>("Art/Environment/External/DoubleSidedStandard");
            if (fabricShader != null)
                foreach (var renderer in judge.GetComponentsInChildren<SkinnedMeshRenderer>())
                    foreach (var material in renderer.materials) material.shader = fabricShader;
            // JudgeHero is authored in metres; the prior stylized FBX required centimetre compensation.
            // The Tripo judge matched the old 1.56 m model and read as a child in the presiding chair; 1.72 m sits right.
            judge.transform.localScale = Vector3.one * 1.1f;
            ApplyModelFacingCorrection(judge.transform, 180f);
            var controller = (judge.TryGetComponent<CourtroomCharacterController>(out var foundCourtroomCharacterController) ? foundCourtroomCharacterController : judge.AddComponent<CourtroomCharacterController>());
            controller.Initialize(CourtroomCharacterIds.Judge, CourtroomCharacterRole.Judge, positions, CourtroomPositionId.JudgeSeat); controller.SetNavigationEnabled(false); controller.PlaceAt(positions.Get(CourtroomPositionId.JudgeSeat).position); controller.Play(CourtroomAnimationAction.Sit);
            return judge.transform;
        }

        private static void ApplyModelFacingCorrection(Transform characterRoot, float yaw)
        {
            if (characterRoot.childCount == 0) { Debug.LogError("Judge model root is missing; cannot apply its visual facing correction."); return; }
            characterRoot.GetChild(0).Rotate(0f, yaw, 0f, Space.Self);
        }

        private static void CreateAudience(CourtroomChoreographyController choreography)
        {
            var seats = new[]
            {
                new Vector3(-4.45f, .62f, -5.05f), new Vector3(-3.35f, .62f, -5.05f),
                new Vector3(3.35f, .62f, -5.05f), new Vector3(4.45f, .62f, -5.05f),
                new Vector3(-4.45f, .62f, -7.00f), new Vector3(-3.35f, .62f, -7.00f),
                new Vector3(3.35f, .62f, -7.00f), new Vector3(4.45f, .62f, -7.00f),
                new Vector3(-4.45f, .62f, -8.95f), new Vector3(-3.35f, .62f, -8.95f),
                new Vector3(3.35f, .62f, -8.95f), new Vector3(4.45f, .62f, -8.95f)
            };
            for (var index = 0; index < seats.Length; index++)
            {
                // Spectators are sculpted seated figures (no rig), so they are already in the gallery when court
                // convenes, as the public would be, rather than sliding in mid-air in a sitting pose.
                var actor = CreateSupportingCharacter("Gallery spectator " + (index + 1), (index + index / 4) % 2 == 0 ? "AudienceMan" : "AudienceWoman", seats[index], true);
                if (actor == null) continue;
                actor.SetNavigationEnabled(false); // agent creation snaps to walkable floor beside the pew; restore the seat afterwards
                actor.transform.SetPositionAndRotation(seats[index], Quaternion.identity); // seats carry the pew's sitting height
                actor.gameObject.AddComponent<CourtroomSeatedIdle>();
            }
            var officer = CreateSupportingCharacter("Court officer", "PoliceOfficer", new Vector3(1.35f, 0f, -6.7f), false, -112f);
            // Custody escort stands just behind the accused, beside the defence table.
            if (officer != null) choreography.Register(officer, new Vector3(-4.05f, 0f, -2.45f), CourtroomAnimationAction.Stand, new Vector3(-4.05f, 0f, 6f), true);
        }

        private static CourtroomCharacterController CreateSupportingCharacter(string name, string assetRole, Vector3 position, bool sit, float yaw = 0f)
        {
            var prefab = Resources.Load<GameObject>("Prefabs/Characters/" + assetRole + "Prefab");
            if (prefab == null) return null;
            var character = Instantiate(prefab); character.name = name;
            character.transform.SetPositionAndRotation(position, Quaternion.Euler(0, yaw, 0));
            character.transform.localScale = Vector3.one;
            if (sit) foreach (var renderer in character.GetComponentsInChildren<Renderer>()) { renderer.shadowCastingMode = ShadowCastingMode.Off; renderer.receiveShadows = false; }
            var controller = (character.TryGetComponent<CourtroomCharacterController>(out var foundCourtroomCharacterController) ? foundCourtroomCharacterController : character.AddComponent<CourtroomCharacterController>()); controller.Initialize("supporting_" + name.Replace(" ", "_")); return controller;
        }

        private static void RegisterAt(CourtroomChoreographyController choreography, Transform actor, CourtroomPositions positions, CourtroomPositionId id, CourtroomAnimationAction arrival)
        {
            var hasPlacement = positions.TryGetPlacement(id, out var face, out var exact);
            choreography.Register(actor.GetComponent<CourtroomCharacterController>(), positions.Get(id).position, arrival, hasPlacement ? face : (Vector3?)null, hasPlacement && exact);
        }

        private static void StageAtEntrance(Transform actor, float offset) { actor.GetComponent<CourtroomCharacterController>()?.PlaceAt(new Vector3(offset, 0f, -6.7f)); }

        private static GameObject CreateCourtroomFigure(string name, Color suitColor, CourtroomCharacterRole role)
        {
            var figure = new GameObject(name);
            figure.transform.localScale = Vector3.one * .72f;
            var skin = role == CourtroomCharacterRole.DefenceLawyer ? new Color(.72f, .45f, .30f) : role == CourtroomCharacterRole.Prosecutor ? new Color(.34f, .19f, .12f) : new Color(.56f, .34f, .22f);
            CreateFigurePart("Torso", PrimitiveType.Cube, figure.transform, new Vector3(0, .12f, 0), new Vector3(.72f, 1.02f, .38f), suitColor);
            CreateFigurePart("Shirt", PrimitiveType.Cube, figure.transform, new Vector3(0, .27f, -.205f), new Vector3(.28f, .54f, .025f), new Color(.82f, .79f, .70f));
            CreateFigurePart("Head", PrimitiveType.Sphere, figure.transform, new Vector3(0, 1.05f, 0), new Vector3(.48f, .54f, .46f), skin);
            CreateFigurePart("Hair", PrimitiveType.Sphere, figure.transform, new Vector3(0, 1.31f, .015f), new Vector3(.50f, .25f, .48f), new Color(.06f, .035f, .018f));
            CreateFigurePart("Left arm", PrimitiveType.Cylinder, figure.transform, new Vector3(-.48f, .16f, 0), new Vector3(.12f, .42f, .12f), suitColor).transform.localRotation = Quaternion.Euler(0, 0, 11);
            CreateFigurePart("Right arm", PrimitiveType.Cylinder, figure.transform, new Vector3(.48f, .16f, 0), new Vector3(.12f, .42f, .12f), suitColor).transform.localRotation = Quaternion.Euler(0, 0, -11);
            CreateFigurePart("Left hand", PrimitiveType.Sphere, figure.transform, new Vector3(-.58f, -.31f, 0), new Vector3(.16f, .18f, .16f), skin);
            CreateFigurePart("Right hand", PrimitiveType.Sphere, figure.transform, new Vector3(.58f, -.31f, 0), new Vector3(.16f, .18f, .16f), skin);
            CreateFigurePart("Left leg", PrimitiveType.Cube, figure.transform, new Vector3(-.2f, -.75f, 0), new Vector3(.23f, .72f, .28f), suitColor);
            CreateFigurePart("Right leg", PrimitiveType.Cube, figure.transform, new Vector3(.2f, -.75f, 0), new Vector3(.23f, .72f, .28f), suitColor);
            CreateFigurePart("Left shoe", PrimitiveType.Cube, figure.transform, new Vector3(-.2f, -1.14f, -.08f), new Vector3(.28f, .14f, .46f), new Color(.025f, .025f, .025f));
            CreateFigurePart("Right shoe", PrimitiveType.Cube, figure.transform, new Vector3(.2f, -1.14f, -.08f), new Vector3(.28f, .14f, .46f), new Color(.025f, .025f, .025f));
            return figure;
        }

        private static GameObject CreateFigurePart(string name, PrimitiveType type, Transform parent, Vector3 position, Vector3 scale, Color color)
        {
            var part = GameObject.CreatePrimitive(type); part.name = name; part.transform.SetParent(parent, false); part.transform.localPosition = position; part.transform.localScale = scale;
            var material = part.GetComponent<Renderer>().material; material.color = color; material.SetFloat("_Glossiness", .3f);
            return part;
        }

        private void CreateEnvironment()
        {
            var authoredCourtroom = Resources.Load<GameObject>("Art/Environment/CourtroomModern");
            if (authoredCourtroom != null)
            {
                var environment = Instantiate(authoredCourtroom);
                environment.name = "Courtroom Modern - Authored";
                environment.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                environment.transform.localScale = new Vector3(-1f, 1f, -1f);
                ConfigureApprovedExternalMaterials(environment);
                // The approved-window pass assigns a double-sided shader; restore the
                // authored exterior map afterward so its photo-card emission survives.
                ConfigureAuthoredMaterials(environment);
                ConfigureAuthoredLodGroups(environment);
                MarkAuthoredNavigationObstacles(environment);
                var reveals = Resources.Load<GameObject>("Art/Environment/CourtroomWindowReveals");
                if (reveals != null)
                {
                    var surround = Instantiate(reveals, environment.transform, false);
                    surround.name = "Courtroom stone window reveals";
                    ConfigureAuthoredMaterials(surround);
                }
                return;
            }

            var walnut = new Color(.20f, .065f, .025f); var walnutLight = new Color(.34f, .13f, .045f); var brass = new Color(.58f, .36f, .10f); var navy = new Color(.025f, .055f, .10f); var carpet = new Color(.11f, .018f, .022f); var stone = new Color(.11f, .12f, .13f);
            CreateCube("Courtroom Floor", new Vector3(0, -.28f, 1.4f), new Vector3(21, .56f, 20), walnut);
            CreateCube("Central Carpet", new Vector3(0, .015f, .8f), new Vector3(5.2f, .05f, 11.8f), carpet);
            CreateCube("Judge Dais", new Vector3(0, .35f, 5.65f), new Vector3(9.4f, .7f, 2.4f), stone);
            CreateCube("Judge Bench", new Vector3(0, 1.15f, 5.35f), new Vector3(7.6f, 1.6f, 1.05f), walnut);
            CreateCube("Judge Bench Counter", new Vector3(0, 1.88f, 4.9f), new Vector3(8.2f, .18f, 1.15f), walnutLight);
            CreateCube("Judge Bench Trim", new Vector3(0, 2.1f, 4.76f), new Vector3(7.9f, .08f, .06f), brass);
            CreateCube("Defence Table", new Vector3(-3.15f, .62f, .75f), new Vector3(3.5f, 1.15f, 1.5f), walnutLight);
            CreateCube("Prosecution Table", new Vector3(3.15f, .62f, .75f), new Vector3(3.5f, 1.15f, 1.5f), walnutLight);
            CreateCube("Defence Table Inlay", new Vector3(-3.15f, 1.22f, .75f), new Vector3(3.18f, .035f, 1.18f), navy);
            CreateCube("Prosecution Table Inlay", new Vector3(3.15f, 1.22f, .75f), new Vector3(3.18f, .035f, 1.18f), navy);
            CreateCube("Witness Stand", new Vector3(-2.25f, .75f, 3.85f), new Vector3(1.9f, 1.5f, 1.35f), walnutLight);
            CreateCube("Witness Rail", new Vector3(-2.25f, 1.65f, 3.25f), new Vector3(1.95f, .10f, .10f), brass);
            CreateCube("Accused Area", new Vector3(5.15f, .52f, 3.1f), new Vector3(2.25f, 1.04f, 2.1f), walnut);
            CreateCube("Evidence Podium", new Vector3(0, .45f, 3.1f), new Vector3(1.25f, .9f, .9f), walnutLight);
            CreateCube("Court Entrance", new Vector3(0, 2.5f, -7.8f), new Vector3(3.4f, 5f, .35f), walnut);
            CreateCube("Entrance Frame Left", new Vector3(-1.85f, 2.75f, -7.62f), new Vector3(.22f, 5.5f, .45f), brass);
            CreateCube("Entrance Frame Right", new Vector3(1.85f, 2.75f, -7.62f), new Vector3(.22f, 5.5f, .45f), brass);
            CreateGallery("Gallery Left", -6.6f, walnut, navy);
            CreateGallery("Gallery Right", 6.6f, walnut, navy);
            CreateWindows(walnut, brass);
            CreateCourtroomDetails(walnut, walnutLight, brass, navy);
            CreateCube("Left Court Wall", new Vector3(-12.1f, 3.8f, 1.1f), new Vector3(.35f, 7.6f, 14.2f), walnut);
            CreateCube("Right Court Wall", new Vector3(12.1f, 3.8f, 1.1f), new Vector3(.35f, 7.6f, 14.2f), walnut);
            CreateWallTreatment(walnutLight, brass);
            CreateCube("Ceiling Beam", new Vector3(0, 7.55f, 1.2f), new Vector3(20.3f, .22f, 13.8f), walnut);
            CreateSeal(new Vector3(0, 4.85f, 7.05f), brass, navy);
        }

        private static void MarkAuthoredNavigationObstacles(GameObject environment)
        {
            // These identifiers are authored asset roots, not a broad renderer-name heuristic.
            // The desk markers cover every LOD level with one obstacle and keep their collision
            // stable if an artist renames an individual LOD renderer.
            foreach (var group in environment.GetComponentsInChildren<LODGroup>(true))
                if (group.name.StartsWith("Approved_CounselDesk", System.StringComparison.Ordinal) || group.name.StartsWith("Approved_JudgeDais", System.StringComparison.Ordinal))
                    if (group.GetComponent<CourtroomNavigationObstacle>() == null) group.gameObject.AddComponent<CourtroomNavigationObstacle>();
            foreach (var renderer in environment.GetComponentsInChildren<Renderer>(true))
                if (renderer.name.StartsWith("Approved_GalleryPew", System.StringComparison.Ordinal))
                    if (renderer.GetComponent<CourtroomNavigationObstacle>() == null) renderer.gameObject.AddComponent<CourtroomNavigationObstacle>();
        }

        private static void ConfigureAuthoredMaterials(GameObject environment)
        {
            var teak = Resources.Load<Texture2D>("Art/Environment/Materials/teak_veneer_diff_1k");
            var teakNormal = Resources.Load<Texture2D>("Art/Environment/Materials/teak_veneer_nor_gl_1k");
            var marble = Resources.Load<Texture2D>("Art/Environment/Materials/marble_01_diff_1k");
            var marbleNormal = Resources.Load<Texture2D>("Art/Environment/Materials/marble_01_nor_gl_1k");
            var paintedPlaster = CreatePaintedPlaster();
            var exterior = Resources.Load<Texture2D>("Art/Environment/Materials/daylight-civic-exterior-v1");
            var curtainWeave = CreateCurtainWeave();
            var curtainNormal = CreateCurtainNormal();
            var configured = new System.Collections.Generic.HashSet<Material>();
            foreach (var renderer in environment.GetComponentsInChildren<Renderer>())
            {
                foreach (var material in renderer.sharedMaterials)
                {
                    if (material == null || !configured.Add(material)) continue;
                    if (material.name.Contains("Dark_Satin_Teak")) { ApplyMaps(material, teak, teakNormal, .42f); material.SetFloat("_BumpScale", .30f); material.color = new Color(.74f, .52f, .31f); material.mainTextureScale = Vector2.one * 1.8f; material.SetTextureScale("_BumpMap", Vector2.one * 1.8f); } // golden teak railings, lighter than the bench; grain at furniture scale
                    else if (material.name.Contains("Dark_Aged_Bronze")) { material.SetFloat("_Metallic", .78f); material.SetFloat("_Glossiness", .46f); material.color = new Color(.32f, .19f, .075f); }
                    else if (material.name.Contains("Pale_Stone")) { ApplyMaps(material, marble, marbleNormal, .43f); material.mainTextureScale = new Vector2(.67f, .83f); material.SetTextureScale("_BumpMap", new Vector2(.67f, .83f)); material.color = new Color(.94f, .93f, .89f); }
                    else if (material.name.Contains("Warm_Cream_Plaster"))
                    {
                        material.mainTexture = paintedPlaster; material.mainTextureScale = new Vector2(.83f, 1.17f);
                        material.color = new Color(.98f, .95f, .88f); material.SetFloat("_Glossiness", .12f);
                    }
                    else if (material.name.Contains("Exterior_Daylight") && exterior != null)
                    {
                        material.shader = Shader.Find("Standard"); material.mainTexture = exterior; material.color = Color.white;
                        material.SetInt("_Cull", (int)CullMode.Off); material.SetTexture("_EmissionMap", exterior);
                        material.SetColor("_EmissionColor", Color.white * .42f); material.EnableKeyword("_EMISSION");
                    }
                    else if (material.name.Contains("Wine_Red_Burgundy")) material.color = new Color(.28f, .025f, .035f);
                    else if (material.name.Contains("Warm_Off_White_Curtain"))
                    {
                        material.mainTexture = curtainWeave; material.mainTextureScale = new Vector2(4f, 14f); material.color = new Color(.92f, .86f, .76f);
                        material.SetTexture("_BumpMap", curtainNormal); material.SetTextureScale("_BumpMap", new Vector2(4f, 14f)); material.SetFloat("_BumpScale", .35f); material.EnableKeyword("_NORMALMAP"); material.SetFloat("_Glossiness", .08f);
                    }
                }
            }
        }

        private static void ConfigureApprovedExternalMaterials(GameObject environment)
        {
            // Dais wood and upholstery now use separate authored material slots and planar wood UVs.
            ApplyExternalMaterial(environment, "Approved_GalleryPew", "Art/Environment/External/ApprovedGalleryPew_BaseColor", new Color(.58f, .14f, .13f), .12f); // one atlas for frame + upholstery: kept mostly matte
            // Window wood, fabric and metal are separated in the Blender finishing recipe.
            ApplyExternalMaterial(environment, "Approved_Chandelier", "Art/Environment/External/ApprovedChandelier_BaseColor", Color.white, .42f);
            ApplyExternalMaterial(environment, "Approved_CounselDesk", "Art/Environment/External/ApprovedCounselDesk_BaseColor", new Color(.98f, .80f, .58f), .40f); // honey-toned counsel tables
            var doubleSided = Resources.Load<Shader>("Art/Environment/External/DoubleSidedStandard");
            if (doubleSided == null) return;
            foreach (var renderer in environment.GetComponentsInChildren<Renderer>())
            {
                if (!renderer.name.StartsWith("Approved_", System.StringComparison.Ordinal)) continue;
                if (renderer.name.StartsWith("Approved_CounselDesk", System.StringComparison.Ordinal))
                {
                    renderer.sharedMaterial.shader = doubleSided;
                    renderer.sharedMaterial.enableInstancing = true;
                    continue;
                }
                var materials = renderer.materials;
                foreach (var material in materials) material.shader = renderer.name.StartsWith("Approved_WindowBay", System.StringComparison.Ordinal) ? Shader.Find("Standard") : doubleSided;
            }
        }

        // Unity's FBX LOD-naming import keys purely on the "_LODn" suffix across the whole model,
        // so it merged all nine authored assets (dais, both counsel desks, six window bays) into
        // one LODGroup on the environment root instead of one per asset - every detail level then
        // draws at once. Replace that misscoped LODGroup with one correctly-scoped LODGroup per
        // "<name>_Levels" group, discovered purely by the existing "_LOD0/_LOD1/_LOD2" naming
        // convention already produced by create_authored_lods.py. Because this runs after every
        // Instantiate, a Blender re-export or FBX reimport cannot silently discard the fix.
        private static readonly float[] LodTransitionHeights = { 0.20f, 0.08f, 0.02f };
        // The decimated dais/desks are already smooth-shaded; retain their exact budgets and keep LOD0 longer.
        private static readonly float[] FurnitureLodTransitionHeights = { 0.10f, 0.03f, 0.01f };
        private static void ConfigureAuthoredLodGroups(GameObject environment)
        {
            // DestroyImmediate, not Destroy: the deferred destroy would leave the stale LODGroup
            // registered against these renderers until end of frame, so the freshly-created
            // per-asset LODGroups below would briefly double-own them (Unity logs "registered with
            // more than one LODGroup" and switching behaviour becomes undefined between the two).
            foreach (var stale in environment.GetComponentsInChildren<LODGroup>(true)) UnityEngine.Object.DestroyImmediate(stale);
            foreach (var group in environment.GetComponentsInChildren<Transform>(true))
            {
                if (!group.name.EndsWith("_Levels", System.StringComparison.Ordinal)) continue;
                var prefix = group.name.Substring(0, group.name.Length - "_Levels".Length);
                var transitions = prefix.StartsWith("Approved_CounselDesk", System.StringComparison.Ordinal) || prefix.StartsWith("Approved_JudgeDais", System.StringComparison.Ordinal) ? FurnitureLodTransitionHeights : LodTransitionHeights;
                var lods = new LOD[transitions.Length];
                var complete = true;
                for (var level = 0; level < lods.Length; level++)
                {
                    var child = group.Find(prefix + "_LOD" + level);
                    var renderers = child == null ? System.Array.Empty<Renderer>() : child.GetComponentsInChildren<Renderer>(true);
                    if (renderers.Length == 0) { complete = false; break; }
                    lods[level] = new LOD(transitions[level], renderers);
                }
                if (!complete) continue; // Leave any group missing an authored level fully visible rather than guessing.
                var lodGroup = group.gameObject.AddComponent<LODGroup>();
                lodGroup.fadeMode = LODFadeMode.None; // Exactly one level's renderers are enabled at a time - no crossfade double-draw.
                lodGroup.SetLODs(lods);
                lodGroup.RecalculateBounds();
            }
        }

        private static void ApplyExternalMaterial(GameObject environment, string objectPrefix, string texturePath, Color tint, float glossiness)
        {
            var texture = Resources.Load<Texture2D>(texturePath);
            if (texture == null) return;
            ApplyExternalMaterial(environment, objectPrefix, texture, null, tint, glossiness);
        }

        private static void ApplyExternalMaterial(GameObject environment, string objectPrefix, Texture2D texture, Texture2D normal, Color tint, float glossiness)
        {
            if (texture == null) return;
            var material = new Material(Shader.Find("Standard")) { name = objectPrefix + " Material", color = tint };
            ApplyMaps(material, texture, normal, glossiness);
            foreach (var renderer in environment.GetComponentsInChildren<Renderer>())
                if (renderer.name.StartsWith(objectPrefix, System.StringComparison.Ordinal)) renderer.sharedMaterial = material;
        }

        private static Texture2D CreateCurtainWeave()
        {
            // ponytail: a tiny deterministic weave keeps iteration local; replace it with a scanned textile map for close-up hero shots.
            const int size = 64; var texture = new Texture2D(size, size, TextureFormat.RGB24, false) { name = "Courtroom Curtain Weave", wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear };
            for (var y = 0; y < size; y++) for (var x = 0; x < size; x++)
            {
                var thread = .91f + .035f * Mathf.Sin(x * Mathf.PI * .5f) + .018f * Mathf.Sin(y * Mathf.PI);
                texture.SetPixel(x, y, new Color(thread, thread * .95f, thread * .87f));
            }
            texture.Apply(); return texture;
        }

        private static Texture2D CreatePaintedPlaster()
        {
            // ponytail: subtle deterministic paint variation is sufficient at room scale; replace with a scanned wall map for close-up inspection.
            const int size = 96; var texture = new Texture2D(size, size, TextureFormat.RGB24, false) { name = "Warm Painted Plaster", wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear };
            for (var y = 0; y < size; y++) for (var x = 0; x < size; x++)
            {
                var variation = .975f + .018f * Mathf.Sin(x * .31f + y * .17f) + .007f * Mathf.Sin(x * 1.9f - y * .73f);
                texture.SetPixel(x, y, new Color(variation, variation * .992f, variation * .965f));
            }
            texture.Apply(); return texture;
        }

        private static Texture2D CreateCurtainNormal()
        {
            // Small tangent-space thread relief; broad folds remain authored geometry.
            const int size = 64; var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { name = "Courtroom Curtain Weave Normal", wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear };
            for (var y = 0; y < size; y++) for (var x = 0; x < size; x++)
            {
                var nx = -.16f * Mathf.Cos(x * Mathf.PI * .5f); var ny = -.06f * Mathf.Cos(y * Mathf.PI);
                var normal = new Vector3(nx, ny, 1f).normalized;
                texture.SetPixel(x, y, new Color(normal.x * .5f + .5f, normal.y * .5f + .5f, 1f, normal.x * .5f + .5f));
            }
            texture.Apply(); return texture;
        }

        private static void ApplyMaps(Material material, Texture2D albedo, Texture2D normal, float glossiness)
        {
            if (albedo != null) material.mainTexture = albedo;
            if (normal != null && material.HasProperty("_BumpMap")) { material.SetTexture("_BumpMap", normal); material.EnableKeyword("_NORMALMAP"); }
            if (material.HasProperty("_Glossiness")) material.SetFloat("_Glossiness", glossiness);
        }

        private static void ConfigureLighting()
        {
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(.27f, .30f, .35f); RenderSettings.ambientEquatorColor = new Color(.18f, .16f, .14f); RenderSettings.ambientGroundColor = new Color(.10f, .08f, .06f); RenderSettings.fog = false;
            var key = FindFirstObjectByType<Light>() ?? new GameObject("Courtroom Key Light", typeof(Light)).GetComponent<Light>(); key.type = LightType.Directional; key.color = new Color(1f, .95f, .88f); key.intensity = 1.1f; key.shadows = LightShadows.Soft; key.transform.rotation = Quaternion.Euler(28, -65, 0);
            CreateAccentLight("Window Fill Left", new Vector3(-9.5f, 6.8f, -2f), new Color(.78f, .86f, 1f), 22, 1f);
            CreateAccentLight("Window Fill Right", new Vector3(9.5f, 6.8f, -2f), new Color(.78f, .86f, 1f), 22, 1f);
            CreateAccentLight("Bench Warmth", new Vector3(0, 4.4f, 3.4f), new Color(1f, .78f, .56f), 10, .65f);
            CreateAccentLight("Gallery Fill", new Vector3(0, 3.6f, -3.8f), new Color(1f, .78f, .58f), 12, .55f);
            // The directional key is blocked by the ceiling, so interior contact shadows come from ceiling-mounted spots.
            CreateShadowSpot("Bench Spot", new Vector3(0f, 9.3f, 1.2f), new Vector3(0f, 1.8f, 6.0f), 48f, 1.6f);
            // Low side spots rake across the bench panelling so its mouldings and gloss read (shadowless: fill only).
            CreateShadowSpot("Panelling Rake Left", new Vector3(-5.8f, 6.2f, 2.2f), new Vector3(-.6f, 3.2f, 6.4f), 38f, .9f).shadows = LightShadows.None;
            CreateShadowSpot("Panelling Rake Right", new Vector3(5.8f, 6.2f, 2.2f), new Vector3(.6f, 3.2f, 6.4f), 38f, .9f).shadows = LightShadows.None;
            CreateShadowSpot("Bench Front Glow", new Vector3(0f, 3.4f, -1.6f), new Vector3(0f, 1.3f, 4.6f), 50f, .55f).shadows = LightShadows.None;
            // Broad fill over the well; shadowless because its wide cone gives only soft, costly pew shadows.
            CreateShadowSpot("Well Spot", new Vector3(0f, 9.3f, -.6f), new Vector3(0f, 0f, 1.0f), 58f, .55f).shadows = LightShadows.None;
            CreateShadowSpot("Witness Spot", new Vector3(1.6f, 9.2f, -2.4f), new Vector3(3.8f, 1.2f, 1.5f), 36f, 1.0f);
            // Separation lights: a cool-neutral rim from behind each principal lifts dark hair, gowns and coats off the
            // brown woodwork without brightening the room. Narrow and shadowless.
            CreateRimLight("Judge Rim", new Vector3(0f, 4.5f, 6.35f), new Vector3(0f, 2.55f, 5.85f), 34f, 1.1f);
            CreateRimLight("Witness Rim", new Vector3(5.4f, 3.3f, 2.6f), new Vector3(3.7f, 1.95f, 1.5f), 28f, 1.0f);
            CreateRimLight("Defence Rim", new Vector3(-2.2f, 3.6f, 3.4f), new Vector3(-2.55f, 1.55f, .65f), 26f, .8f);
            CreateRimLight("Prosecution Rim", new Vector3(2.2f, 3.6f, 3.4f), new Vector3(2.55f, 1.55f, .65f), 26f, .8f);
            CreateRimLight("Accused Rim", new Vector3(-3.3f, 3.2f, .2f), new Vector3(-3.3f, 1.0f, -2.4f), 26f, .7f);
            // ponytail: one room probe captures the static chamber once; moving-room reflections would need refresh scheduling.
            var probe = new GameObject("Courtroom architectural reflection", typeof(ReflectionProbe)).GetComponent<ReflectionProbe>();
            probe.transform.position = new Vector3(0, 4.5f, -3f); probe.size = new Vector3(24, 12, 32);
            probe.mode = ReflectionProbeMode.Realtime; probe.refreshMode = ReflectionProbeRefreshMode.OnAwake;
            probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.AllFacesAtOnce; probe.resolution = 128;
            probe.boxProjection = true; probe.intensity = .65f; probe.shadowDistance = 0f;
        }

        private static void CreateRimLight(string name, Vector3 position, Vector3 target, float angle, float intensity)
        {
            var light = new GameObject(name, typeof(Light)).GetComponent<Light>(); light.type = LightType.Spot;
            light.transform.SetPositionAndRotation(position, Quaternion.LookRotation(target - position));
            light.spotAngle = angle; light.innerSpotAngle = angle * .5f; light.range = Vector3.Distance(position, target) + 1.5f;
            light.intensity = intensity; light.color = new Color(.92f, .95f, 1f); light.shadows = LightShadows.None;
        }

        private static void CreateAccentLight(string name, Vector3 position, Color color, float range, float intensity)
        {
            var light = new GameObject(name, typeof(Light)).GetComponent<Light>(); light.type = LightType.Point; light.transform.position = position; light.color = color; light.range = range; light.intensity = intensity; light.shadows = LightShadows.None;
        }

        private static Light CreateShadowSpot(string name, Vector3 position, Vector3 target, float angle, float intensity)
        {
            var light = new GameObject(name, typeof(Light)).GetComponent<Light>(); light.type = LightType.Spot;
            light.transform.SetPositionAndRotation(position, Quaternion.LookRotation(target - position));
            light.spotAngle = angle; light.innerSpotAngle = angle * .55f; light.range = 18f; light.intensity = intensity; light.color = new Color(1f, .93f, .84f);
            light.shadows = LightShadows.Soft; light.shadowStrength = .72f; light.shadowResolution = LightShadowResolution.High; light.shadowBias = .03f; light.shadowNormalBias = .25f;
            return light;
        }

        private static void CreateGallery(string name, float x, Color wood, Color upholstery)
        {
            CreateCube(name, new Vector3(x, .45f, -1.8f), new Vector3(3.2f, .9f, 4.8f), wood);
            for (var row = 0; row < 3; row++)
            {
                var z = -.45f - row * 1.35f; CreateCube(name + " Seat " + row, new Vector3(x, 1.0f + row * .18f, z), new Vector3(2.8f, .34f, .56f), upholstery); CreateCube(name + " Back " + row, new Vector3(x, 1.42f + row * .18f, z + .3f), new Vector3(2.8f, .7f, .12f), wood);
            }
        }

        private static void CreateWallTreatment(Color wood, Color brass)
        {
            foreach (var z in new[] { -3f, 1f, 5f })
            {
                CreateCube("Left Wall Panel " + z, new Vector3(-11.88f, 1.45f, z), new Vector3(.08f, 2.45f, 2.9f), wood);
                CreateCube("Right Wall Panel " + z, new Vector3(11.88f, 1.45f, z), new Vector3(.08f, 2.45f, 2.9f), wood);
            }
            foreach (var z in new[] { -1.5f, 3f })
            {
                CreateCube("Left Wall Rail " + z, new Vector3(-11.78f, 3.05f, z), new Vector3(.12f, .08f, 1.2f), brass);
                CreateCube("Right Wall Rail " + z, new Vector3(11.78f, 3.05f, z), new Vector3(.12f, .08f, 1.2f), brass);
                CreateAccentLight("Left Wall Light " + z, new Vector3(-11.45f, 3.55f, z), new Color(1f, .58f, .30f), 4f, .35f);
                CreateAccentLight("Right Wall Light " + z, new Vector3(11.45f, 3.55f, z), new Color(1f, .58f, .30f), 4f, .35f);
            }
        }

        private static void CreateCourtroomDetails(Color walnut, Color walnutLight, Color brass, Color leather)
        {
            CreateCube("Judge Chair", new Vector3(0, 2.5f, 5.82f), new Vector3(1.8f, 2.4f, .55f), leather);
            CreateCube("Judge Chair Crest", new Vector3(0, 3.75f, 5.48f), new Vector3(1.2f, .12f, .08f), brass);
            CreateCube("Counsel Rail", new Vector3(0, .92f, 2.55f), new Vector3(7.8f, .12f, .12f), brass);
            CreateBooks("Defence Briefs", -3.15f, walnutLight, leather);
            CreateBooks("Prosecution Briefs", 3.15f, walnutLight, leather);
            CreateLamp("Defence Lamp", new Vector3(-4.15f, 1.32f, .48f), brass);
            CreateLamp("Prosecution Lamp", new Vector3(4.15f, 1.32f, .48f), brass);
            CreatePlant("Window Plant Left", new Vector3(-7.8f, .65f, 5.8f), walnut, new Color(.05f, .20f, .11f));
            CreatePlant("Window Plant Right", new Vector3(7.8f, .65f, 5.8f), walnut, new Color(.05f, .20f, .11f));
        }

        private static void CreateBooks(string name, float x, Color cover, Color accent)
        {
            CreateCube(name + " 1", new Vector3(x - .45f, 1.31f, .5f), new Vector3(.52f, .14f, .7f), cover);
            CreateCube(name + " 2", new Vector3(x + .1f, 1.36f, .52f), new Vector3(.48f, .16f, .66f), accent);
            CreateCube(name + " 3", new Vector3(x + .55f, 1.32f, .48f), new Vector3(.34f, .12f, .62f), cover);
        }

        private static void CreateLamp(string name, Vector3 position, Color brass)
        {
            CreateCube(name + " Base", position, new Vector3(.28f, .05f, .28f), brass);
            CreateAccentLight(name + " Glow", position + Vector3.up * .28f, new Color(1f, .72f, .42f), 2.2f, .28f);
        }

        private static void CreatePlant(string name, Vector3 position, Color pot, Color leaves)
        {
            var vessel = GameObject.CreatePrimitive(PrimitiveType.Cylinder); vessel.name = name + " Pot"; vessel.transform.position = position; vessel.transform.localScale = new Vector3(.45f, .55f, .45f); vessel.GetComponent<Renderer>().material.color = pot;
            for (var index = 0; index < 3; index++)
            {
                var leaf = GameObject.CreatePrimitive(PrimitiveType.Sphere); leaf.name = name + " Leaf " + index; leaf.transform.position = position + new Vector3((index - 1) * .28f, .8f + index * .1f, 0); leaf.transform.localScale = new Vector3(.55f, .9f, .4f); leaf.GetComponent<Renderer>().material.color = leaves;
            }
        }

        private static void CreateWindows(Color wood, Color brass)
        {
            var skyline = Resources.Load<Texture2D>("Art/courtroom_skyline");
            if (skyline != null)
            {
                var backdrop = GameObject.CreatePrimitive(PrimitiveType.Quad); backdrop.name = "Metropolitan Skyline"; backdrop.transform.SetPositionAndRotation(new Vector3(0, 4.75f, 7.72f), Quaternion.identity); backdrop.transform.localScale = new Vector3(19.2f, 7.1f, 1); var material = new Material(Shader.Find("Unlit/Texture")); material.mainTexture = skyline; material.mainTextureScale = new Vector2(.34f, 1); material.mainTextureOffset = new Vector2(.33f, 0); backdrop.GetComponent<Renderer>().material = material;
            }
            CreateCube("Window Sill", new Vector3(0, 1.35f, 7.35f), new Vector3(19.4f, .24f, .34f), wood); CreateCube("Window Header", new Vector3(0, 7.35f, 7.35f), new Vector3(19.4f, .28f, .34f), wood);
            foreach (var x in new[] { -9.35f, -6.2f, -3.1f, 0f, 3.1f, 6.2f, 9.35f }) CreateCube("Window Mullion " + x, new Vector3(x, 4.35f, 7.34f), new Vector3(.16f, 6.15f, .28f), brass);
            CreateCube("Window Rail", new Vector3(0, 3.25f, 7.32f), new Vector3(19.1f, .11f, .22f), brass);
        }

        private static void CreateSeal(Vector3 position, Color brass, Color backing)
        {
            var seal = GameObject.CreatePrimitive(PrimitiveType.Cylinder); seal.name = "Court Seal"; seal.transform.SetPositionAndRotation(position, Quaternion.Euler(90, 0, 0)); seal.transform.localScale = new Vector3(1.05f, .08f, 1.05f); seal.GetComponent<Renderer>().material.color = brass;
            var inset = GameObject.CreatePrimitive(PrimitiveType.Cylinder); inset.name = "Court Seal Inset"; inset.transform.SetPositionAndRotation(position + new Vector3(0, 0, -.09f), Quaternion.Euler(90, 0, 0)); inset.transform.localScale = new Vector3(.78f, .09f, .78f); inset.GetComponent<Renderer>().material.color = backing;
        }

        // National flag on the judge's right (viewer left), behind the bench, clear of doorways.
        // Photo/layout and Cabinet Division construction references: QA/flags-20260924/README.md.
        private static void CreatePakistanFlag(Vector3 basePosition)
        {
            var dais = GameObject.Find("Approved_JudgeDais_LOD0");
            if (dais != null)
            {
                var surface = dais.GetComponent<MeshCollider>();
                if (surface == null) surface = dais.AddComponent<MeshCollider>();
                surface.sharedMesh = dais.GetComponent<MeshFilter>().sharedMesh;
                Physics.SyncTransforms();
                if (surface.Raycast(new Ray(new Vector3(basePosition.x, 3f, basePosition.z), Vector3.down), out var hit, 4f))
                    basePosition.y = hit.point.y + .003f;
            }
            var brass = new Material(Shader.Find("Standard")) { name = "Flag stand brass", color = new Color(.48f, .35f, .12f) };
            brass.SetFloat("_Metallic", .75f); brass.SetFloat("_Glossiness", .42f);
            var stand = GameObject.CreatePrimitive(PrimitiveType.Cylinder); stand.name = "Pakistan Flag Stand";
            stand.transform.position = basePosition + Vector3.up * .065f; stand.transform.localScale = new Vector3(.42f, .065f, .42f);
            stand.GetComponent<Renderer>().sharedMaterial = brass;
            var pole = GameObject.CreatePrimitive(PrimitiveType.Cylinder); pole.name = "Pakistan Flag Pole";
            pole.transform.position = basePosition + Vector3.up * 1.5f; pole.transform.localScale = new Vector3(.036f, 1.44f, .036f);
            pole.GetComponent<Renderer>().sharedMaterial = brass;
            var finial = GameObject.CreatePrimitive(PrimitiveType.Sphere); finial.name = "Pakistan Flag Finial";
            finial.transform.position = basePosition + Vector3.up * 2.99f; finial.transform.localScale = new Vector3(.085f, .12f, .085f);
            finial.GetComponent<Renderer>().sharedMaterial = brass;

            // Static indoor drape; no wind/cloth simulation cost. UVs retain the 3:2 flag artwork.
            const int columns = 32, rows = 20;
            var vertices = new Vector3[(columns + 1) * (rows + 1)];
            var uv = new Vector2[vertices.Length];
            var triangles = new int[columns * rows * 6];
            for (var y = 0; y <= rows; y++)
                for (var x = 0; x <= columns; x++)
                {
                    var u = x / (float)columns; var v = y / (float)rows; var i = y * (columns + 1) + x;
                    vertices[i] = new Vector3(.018f + u * (.82f + .1f * (1f - v)), 2.85f - .9f * (1f - v) - .65f * u,
                        -.014f + .055f * Mathf.Sin(u * Mathf.PI * 5f + v * .7f) * u);
                    uv[i] = new Vector2(u, v);
                    if (x == columns || y == rows) continue;
                    var t = (y * columns + x) * 6;
                    triangles[t] = i; triangles[t + 1] = i + columns + 1; triangles[t + 2] = i + 1;
                    triangles[t + 3] = i + 1; triangles[t + 4] = i + columns + 1; triangles[t + 5] = i + columns + 2;
                }
            var mesh = new Mesh { name = "Pakistan flag indoor drape", vertices = vertices, uv = uv, triangles = triangles };
            mesh.RecalculateNormals(); mesh.RecalculateBounds();
            var flag = new GameObject("Pakistan Flag", typeof(MeshFilter), typeof(MeshRenderer));
            flag.transform.position = basePosition;
            flag.GetComponent<MeshFilter>().sharedMesh = mesh;
            var material = new Material(Shader.Find("Courtroom/DoubleSidedStandard")) { name = "Pakistan Flag Material", mainTexture = CreatePakistanFlagTexture() };
            material.SetFloat("_Glossiness", .08f);
            flag.GetComponent<Renderer>().sharedMaterial = material;
        }

        private static Texture2D CreatePakistanFlagTexture()
        {
            const int width = 768; const int height = 512;
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true) { name = "Pakistan Flag", filterMode = FilterMode.Trilinear, wrapMode = TextureWrapMode.Clamp };
            var green = new Color32(1, 65, 28, 255);
            var white = Color.white;
            var stripeWidth = width * .25f;
            var fieldWidth = width - stripeWidth;
            var centerX = stripeWidth + fieldWidth * .5f;
            var centerY = height * .5f;
            // Constituent Assembly construction, 11 August 1947 (Cabinet Division scan).
            var diagonal = new Vector2(fieldWidth, height).normalized;
            var innerCenter = new Vector2(width, height) - diagonal * (height * 13f / 20f);
            var crescentOuterR = height * .3f;
            var crescentInnerR = height * 11f / 40f;
            var starCenter = new Vector2(centerX, centerY) + diagonal * (height * .2f);
            var starCenterX = starCenter.x; var starCenterY = starCenter.y;
            var starOuterR = height * .1f;
            var starInnerR = starOuterR * .381966f;
            var starVerts = new Vector2[10];
            for (var i = 0; i < 10; i++)
            {
                var angle = Mathf.Atan2(diagonal.y, diagonal.x) + i * Mathf.PI / 5f;
                var r = i % 2 == 0 ? starOuterR : starInnerR;
                starVerts[i] = new Vector2(starCenterX + Mathf.Cos(angle) * r, starCenterY + Mathf.Sin(angle) * r);
            }
            for (var y = 0; y < height; y++)
                for (var x = 0; x < width; x++)
                {
                    Color pixel;
                    if (x < stripeWidth) pixel = white;
                    else
                    {
                        pixel = green;
                        var dxOuter = x - centerX; var dyOuter = y - centerY;
                        var distOuter = Mathf.Sqrt(dxOuter * dxOuter + dyOuter * dyOuter);
                        var dxInner = x - innerCenter.x; var dyInner = y - innerCenter.y;
                        var distInner = Mathf.Sqrt(dxInner * dxInner + dyInner * dyInner);
                        var insideCrescent = distOuter <= crescentOuterR && distInner > crescentInnerR;
                        if (insideCrescent) pixel = white;
                        else if (PointInPolygon(x, y, starVerts)) pixel = white;
                    }
                    texture.SetPixel(x, y, pixel);
                }
            texture.Apply();
            return texture;
        }

        private static bool PointInPolygon(float px, float py, Vector2[] verts)
        {
            var inside = false;
            for (int i = 0, j = verts.Length - 1; i < verts.Length; j = i++)
            {
                var vi = verts[i]; var vj = verts[j];
                if (vi.y > py != vj.y > py && px < (vj.x - vi.x) * (py - vi.y) / (vj.y - vi.y) + vi.x) inside = !inside;
            }
            return inside;
        }

        private Transform CreateAnchor(string name, Vector3 position) { var anchor = new GameObject(name).transform; anchor.position = position; return anchor; }
        private static void CreateCube(string name, Vector3 position, Vector3 scale, Color color)
        {
            var cube = GameObject.CreatePrimitive(PrimitiveType.Cube); cube.name = name; cube.transform.position = position; cube.transform.localScale = scale;
            var material = cube.GetComponent<Renderer>().material; material.color = color; material.SetFloat("_Glossiness", .42f); material.SetFloat("_Metallic", color.r > .45f && color.g > .25f ? .35f : .08f);
        }
    }
}
