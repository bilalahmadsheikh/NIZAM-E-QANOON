using System.Collections.Generic;
using UnityEngine;

namespace NizamEQanoon.Unity
{
    // Local set dressing for a Pakistani High Court courtroom, layered over the authored room at runtime:
    // bilingual court sign, Quaid-e-Azam / Qur'an 4:58 panels, law-report shelves, ceiling fans, counsel
    // rostrum, red-taped case bundles and a wall clock. It also hides authored details that read as
    // non-courtroom (organ-pipe crown slats, radiator-like door grilles, ceiling-edge vents, modern chandelier).
    public static class CourtroomSetDressing
    {
        private const string MaterialsPath = "Art/Environment/Materials/";
        private static readonly Color Walnut = new Color(.20f, .11f, .06f);
        private static readonly Color Gilt = new Color(.62f, .47f, .20f);
        private static readonly Color Ivory = new Color(.86f, .83f, .76f);

        public static void Apply()
        {
            // Decoration must never block the hearing from loading.
            try { ApplyAll(); } catch (System.Exception exception) { Debug.LogException(exception); }
        }

        private static void ApplyAll()
        {
            var sign = Resources.Load<Texture2D>(MaterialsPath + "court-sign-bilingual");
            Hide("JudgeFlute", "DoorAcousticSlat", "UpperWallReveal", "Approved_Chandelier");
            if (sign != null) { Hide("CourtIdentityTitle", "CourtIdentityDisclosure"); CreatePicture("Court Sign Bilingual", sign, new Vector3(0f, 7.25f, 7.962f), new Vector2(5.1f, .787f), .25f); }
            CreateNichePanels();
            CreateLawReportShelves(-7.45f, 11);
            CreateLawReportShelves(7.45f, 23);
            foreach (var point in new[] { new Vector2(-3.4f, -.2f), new Vector2(3.4f, -.2f), new Vector2(-3.4f, -6.6f), new Vector2(3.4f, -6.6f) }) CreateCeilingFan(new Vector3(point.x, 0f, point.y));
            CreateRostrum(new Vector3(0f, 0f, 1.55f));
            RemodelBench();
            RemodelBenchChairs();
            RemodelBenchBackPanelling();
            DeepenWindowViews();
            RemoveDeskLamps();
            CreateBenchProps();
            ReplaceWitnessMicrophone();
            CreatePlainChair("Accused Chair", new Vector3(-3.30f, 0f, -2.38f), -1f);
            CreatePlainChair("Reader Chair", new Vector3(-3.10f, 0f, 2.92f), 1f);
            CreateWallClock(new Vector3(-7.45f, 3.3f, 7.93f));
            DeepenBenchWood();
            FinishFloorMapping();
        }

        private static void FinishFloorMapping()
        {
            // The authored floor rendered as flat white from above and as jagged white/beige blotches at low angles,
            // independent of lights, AO, smoothness and UV edits. A clean stone surface laid 3 mm above it replaces
            // that look; the authored floor stays in place because navigation derives the room bounds from it.
            var authored = GameObject.Find("Floor"); if (authored == null) return;
            var bounds = authored.GetComponent<Renderer>().bounds;
            var albedo = Resources.Load<Texture2D>(MaterialsPath + "marble_01_diff_1k"); var normal = Resources.Load<Texture2D>(MaterialsPath + "marble_01_nor_gl_1k");
            if (albedo == null) return;
            albedo.anisoLevel = 8;
            const float metresPerTextureRepeat = 2.6f; // ~0.7 m stone slabs
            var surface = GameObject.CreatePrimitive(PrimitiveType.Quad); surface.name = "Courtroom Stone Floor";
            Object.DestroyImmediate(surface.GetComponent<Collider>());
            surface.transform.SetPositionAndRotation(new Vector3(bounds.center.x, bounds.max.y + .003f, bounds.center.z), Quaternion.Euler(90f, 0f, 0f));
            surface.transform.localScale = new Vector3(bounds.size.x, bounds.size.z, 1f);
            var material = Mat(new Color(.95f, .93f, .88f), .48f); material.mainTexture = albedo;
            material.mainTextureScale = new Vector2(bounds.size.x, bounds.size.z) / metresPerTextureRepeat;
            if (normal != null) { material.SetTexture("_BumpMap", normal); material.SetTextureScale("_BumpMap", material.mainTextureScale); material.SetFloat("_BumpScale", .35f); material.EnableKeyword("_NORMALMAP"); }
            surface.GetComponent<Renderer>().sharedMaterial = material;
        }

        private static void Hide(params string[] prefixes)
        {
            foreach (var renderer in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                foreach (var prefix in prefixes)
                    if (renderer.name.StartsWith(prefix, System.StringComparison.Ordinal)) { renderer.enabled = false; break; }
        }

        private static void CreateNichePanels()
        {
            // The Quaid-e-Azam portrait hangs behind the presiding judge, in the centre raised panel of the bench
            // panelling (field front z 6.506), clear of the chair crest (3.32) and below the centre crest (4.72).
            // The niches above the judges' doors formerly held acoustic slats: the motto and the justice verse.
            var portrait = Resources.Load<Texture2D>(MaterialsPath + "quaid-portrait");
            var motto = Resources.Load<Texture2D>(MaterialsPath + "court-quaid-motto");
            var verse = Resources.Load<Texture2D>(MaterialsPath + "court-verse-justice");
            if (portrait != null) CreateFramedPanel("Quaid-e-Azam Portrait", portrait, new Vector3(0f, 3.98f, 6.484f), 1.02f);
            if (motto != null) CreateFramedPanel("Quaid Motto Panel", motto, new Vector3(-5f, 4.15f, 7.79f), 1.5f);
            if (verse != null) CreateFramedPanel("Justice Verse Panel", verse, new Vector3(5f, 4.15f, 7.79f), 1.5f);
        }

        private static void CreateFramedPanel(string name, Texture2D texture, Vector3 center, float height)
        {
            var root = new GameObject(name).transform;
            var width = height * texture.width / texture.height;
            Box("Frame", root, center, new Vector3(width + .14f, height + .14f, .04f), Mat(Walnut, .35f));
            Box("Fillet", root, center + new Vector3(0, 0, -.022f), new Vector3(width + .04f, height + .04f, .006f), Mat(Gilt, .5f, .7f));
            CreatePicture("Artwork", texture, center + new Vector3(0, 0, -.027f), new Vector2(width, height), .12f).transform.SetParent(root, true);
        }

        // The sign names the court the hearing is in (D-414): a trial sits in the Sessions Court, an appeal in the High Court.
        public static void UseCourt(bool trial)
        {
            var sign = GameObject.Find("Court Sign Bilingual"); if (sign == null) return;
            var texture = Resources.Load<Texture2D>(MaterialsPath + (trial ? "court-sign-sessions" : "court-sign-bilingual")); if (texture == null) return;
            texture.anisoLevel = 8; sign.GetComponent<Renderer>().sharedMaterial.mainTexture = texture;
        }

        private static GameObject CreatePicture(string name, Texture2D texture, Vector3 position, Vector2 size, float gloss)
        {
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad); quad.name = name;
            Object.Destroy(quad.GetComponent<Collider>());
            quad.transform.SetPositionAndRotation(position, Quaternion.identity); quad.transform.localScale = new Vector3(size.x, size.y, 1f);
            var material = Mat(Color.white, gloss); material.mainTexture = texture; texture.anisoLevel = 8;
            quad.GetComponent<Renderer>().sharedMaterial = material;
            return quad;
        }

        private static void CreateLawReportShelves(float x, int seed)
        {
            // Bound law reports (PLD, SCMR, YLR-style volumes) flanking the bench against the back wall.
            var root = new GameObject("Law Report Shelves " + (x < 0 ? "Left" : "Right")).transform;
            const float width = 1.9f, height = 2.6f, depth = .38f; var z = 7.97f - depth / 2f;
            var wood = Mat(Walnut * 1.15f, .3f);
            Box("Back", root, new Vector3(x, height / 2f, 7.96f), new Vector3(width, height, .02f), Mat(Walnut * .8f, .2f));
            foreach (var side in new[] { -1f, 1f }) Box("Side", root, new Vector3(x + side * (width / 2f - .02f), height / 2f, z), new Vector3(.04f, height, depth), wood);
            Box("Top", root, new Vector3(x, height - .03f, z - .01f), new Vector3(width + .08f, .06f, depth + .04f), wood);
            Box("Plinth", root, new Vector3(x, .05f, z), new Vector3(width, .1f, depth), wood);
            Box("Cabinet Doors", root, new Vector3(x, .33f, z - depth / 2f + .01f), new Vector3(width - .08f, .44f, .02f), Mat(Walnut * 1.3f, .35f));
            var palette = new[] { Mat(new Color(.07f, .20f, .12f), .3f), Mat(new Color(.34f, .06f, .07f), .3f), Mat(new Color(.08f, .06f, .05f), .3f), Mat(new Color(.07f, .10f, .22f), .3f), Mat(new Color(.52f, .40f, .25f), .25f) };
            var band = Mat(Gilt, .5f, .6f);
            var random = new System.Random(seed);
            for (var shelf = 0; shelf < 5; shelf++)
            {
                var shelfY = .55f + shelf * .43f;
                Box("Shelf", root, new Vector3(x, shelfY, z), new Vector3(width - .08f, .03f, depth - .02f), wood);
                if (shelf == 4) break;
                var cursor = x - width / 2f + .06f; var run = palette[random.Next(palette.Length)];
                while (cursor < x + width / 2f - .1f)
                {
                    if (random.NextDouble() < .07) { cursor += .08f + (float)random.NextDouble() * .12f; continue; }
                    if (random.NextDouble() < .25) run = palette[random.Next(palette.Length)]; // volumes of one series share a binding
                    var thickness = .035f + (float)random.NextDouble() * .035f; var bookHeight = .30f + (float)random.NextDouble() * .07f;
                    var center = new Vector3(cursor + thickness / 2f, shelfY + .015f + bookHeight / 2f, z + .02f);
                    Box("Volume", root, center, new Vector3(thickness - .003f, bookHeight, .26f), run);
                    Box("Spine Band", root, center + new Vector3(0, bookHeight * .32f, -.131f), new Vector3(thickness - .006f, .018f, .004f), band);
                    cursor += thickness;
                }
            }
            CombineByMaterial(root);
        }

        private static void CreateCeilingFan(Vector3 floorPoint)
        {
            var root = new GameObject("Ceiling Fan").transform; root.position = new Vector3(floorPoint.x, 0f, floorPoint.z);
            var body = Mat(Ivory, .45f, .15f);
            Cylinder("Canopy", root, new Vector3(floorPoint.x, 9.78f, floorPoint.z), new Vector3(.2f, .05f, .2f), body);
            Cylinder("Downrod", root, new Vector3(floorPoint.x, 8.9f, floorPoint.z), new Vector3(.035f, .85f, .035f), body);
            var rotor = new GameObject("Rotor").transform; rotor.SetParent(root, false); rotor.position = new Vector3(floorPoint.x, 7.98f, floorPoint.z);
            Cylinder("Motor", rotor, rotor.position, new Vector3(.36f, .09f, .36f), body);
            Sphere("Cap", rotor, rotor.position - new Vector3(0, .09f, 0), new Vector3(.2f, .08f, .2f), body);
            for (var blade = 0; blade < 3; blade++)
            {
                var arm = new GameObject("Blade Arm").transform; arm.SetParent(rotor, false); arm.localRotation = Quaternion.Euler(0, blade * 120f, 0);
                var paddle = Box("Blade", arm, Vector3.zero, new Vector3(1.1f, .012f, .16f), body).transform;
                paddle.localPosition = new Vector3(.78f, 0, 0); paddle.localRotation = Quaternion.Euler(9f, 0, 0);
            }
            rotor.gameObject.AddComponent<CourtroomFanSpin>().DegreesPerSecond = 190f + floorPoint.x * 7f;
        }

        private static void CreateRostrum(Vector3 floor)
        {
            // Counsel address the bench from a central rostrum in Pakistani appellate courts.
            var root = new GameObject("Counsel Rostrum").transform; root.position = floor;
            var wood = Mat(Walnut * 1.2f, .38f);
            Box("Pedestal", root, floor + new Vector3(0, .5f, 0), new Vector3(.6f, 1f, .42f), wood);
            Box("Plinth", root, floor + new Vector3(0, .04f, 0), new Vector3(.7f, .08f, .5f), Mat(Walnut * .8f, .3f));
            var desk = Box("Reading Desk", root, floor + new Vector3(0, 1.07f, -.02f), new Vector3(.74f, .045f, .52f), wood).transform; desk.localRotation = Quaternion.Euler(-14f, 0, 0);
            Box("Brass Lip", root, floor + new Vector3(0, 1.03f, -.28f), new Vector3(.74f, .03f, .02f), Mat(Gilt, .55f, .75f));
            Microphone(root, floor + new Vector3(.22f, 1.12f, .12f), Quaternion.Euler(-35f, 0, 0));
            root.gameObject.AddComponent<CourtroomNavigationObstacle>();
        }

        private static void CreateBenchProps()
        {
            // Red-taped case bundles and the presiding judge's microphone on the bench; bundles on the State's table.
            var bench = SurfaceCollider("Remodel Bench Top") ?? SurfaceCollider("Approved_JudgeDais_LOD0");
            var stateDesk = SurfaceCollider("Approved_CounselDesk_Right_LOD0");
            var defenceDesk = SurfaceCollider("Approved_CounselDesk_Left_LOD0");
            var root = new GameObject("Case Bundles").transform;
            if (TopAt(bench, -1.35f, 4.9f, 5.4f, 1.6f, out var top)) Bundles(root, top, 3, 5f);
            if (TopAt(bench, 1.45f, 4.9f, 5.4f, 1.6f, out top)) Bundles(root, top, 2, -7f);
            if (TopAt(bench, -.9f, 4.9f, 5.4f, 1.6f, out top)) Microphone(root, top, Quaternion.Euler(-30f, 180f, 0)); // beside the book rest
            if (TopAt(bench, 0f, 4.9f, 5.4f, 1.6f, out top)) BookRest(root, top);
            // Front half of each desk only: the pen tray runs along the middle.
            if (TopAt(stateDesk, 3.7f, -.78f, -.5f, .6f, out top)) Bundles(root, top, 2, 12f);
            if (TopAt(stateDesk, 2.25f, -.78f, -.5f, .6f, out top)) Bundles(root, top, 1, -4f);
            if (TopAt(defenceDesk, -3.95f, -.78f, -.5f, .6f, out top)) Bundles(root, top, 2, -9f);
        }

        // ---- Remodelled bench and dais ---------------------------------------------------------------------
        // The authored dais is an AI-generated mesh with soft, "melted" edges. The parts every judge shot sees
        // (bench front, returns, top and the two steps) are rebuilt as crisp panelled joinery that encloses the
        // authored surfaces by 1-3 cm, so the original stays in place for navigation and interaction.

        private static void RemodelBench()
        {
            var root = new GameObject("Remodel Judge Bench").transform;
            var body = WoodMat(new Color(.34f, .17f, .10f), .46f); var trim = WoodMat(new Color(.22f, .11f, .06f), .54f); var field = WoodMat(new Color(.40f, .21f, .12f), .44f); // polished sheesham: the darkest, glossiest wood
            // Steps (chamfered plans traced from the authored dais), then the bench on the upper step.
            Prism("Remodel Dais Step Lower", root, new[] { new Vector2(-4.58f, 4.67f), new Vector2(-3.28f, 3.68f), new Vector2(3.28f, 3.68f), new Vector2(4.58f, 4.67f), new Vector2(4.58f, 7.82f), new Vector2(-4.58f, 7.82f) }, 0f, .405f, body);
            Prism("Remodel Dais Step Upper", root, new[] { new Vector2(-4.03f, 4.98f), new Vector2(-3.03f, 4.14f), new Vector2(3.03f, 4.14f), new Vector2(4.03f, 4.98f), new Vector2(4.03f, 7.82f), new Vector2(-4.03f, 7.82f) }, .405f, .72f, body);
            WoodBox("Remodel Bench Plinth", root, new Vector3(0f, .79f, 4.69f), new Vector3(6.62f, .14f, .34f), trim);
            WoodBox("Remodel Bench Front", root, new Vector3(0f, 1.335f, 4.70f), new Vector3(6.54f, 1.23f, .28f), body);
            WoodBox("Remodel Bench Frieze", root, new Vector3(0f, 1.85f, 4.545f), new Vector3(6.62f, .10f, .07f), trim);
            WoodBox("Remodel Bench Cove", root, new Vector3(0f, 1.925f, 4.50f), new Vector3(7.02f, .05f, .14f), trim);
            var top = WoodBox("Remodel Bench Top", root, new Vector3(0f, 1.985f, 4.85f), new Vector3(7.16f, .06f, .92f), trim);
            top.AddComponent<MeshCollider>().sharedMesh = top.GetComponent<MeshFilter>().sharedMesh;
            foreach (var side in new[] { -1f, 1f })
            {
                // Angled returns from the front corners back towards the judges' doors.
                var from = new Vector2(3.27f * side, 4.60f); var to = new Vector2(3.52f * side, 6.55f);
                var mid = (from + to) / 2f; var length = Vector2.Distance(from, to); var yaw = Mathf.Atan2(to.x - from.x, to.y - from.y) * Mathf.Rad2Deg;
                WoodBox("Remodel Bench Return", root, new Vector3(mid.x, 1.335f, mid.y), new Vector3(.22f, 1.23f, length), body).transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                WoodBox("Remodel Bench Return Top", root, new Vector3(mid.x + .02f * side, 1.985f, mid.y), new Vector3(.36f, .06f, length + .06f), trim).transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                WoodBox("Remodel Bench Return Plinth", root, new Vector3(mid.x, .79f, mid.y), new Vector3(.28f, .14f, length), trim).transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                // Pilasters: a pair flanking the centre panel and a slimmer pair at the corners.
                // The inner pair encloses the authored pilasters (x 1.0-1.5, face at z 4.47) with 1.5 cm to spare.
                foreach (var pilaster in new[] { (x: 1.25f, width: .56f), (x: 3.12f, width: .30f) })
                {
                    var x = pilaster.x * side;
                    WoodBox("Remodel Pilaster", root, new Vector3(x, 1.32f, 4.505f), new Vector3(pilaster.width, .96f, .10f), body);
                    WoodBox("Remodel Pilaster Base", root, new Vector3(x, .92f, 4.49f), new Vector3(pilaster.width + .06f, .16f, .13f), trim);
                    WoodBox("Remodel Pilaster Capital", root, new Vector3(x, 1.75f, 4.49f), new Vector3(pilaster.width + .06f, .10f, .13f), trim);
                }
                RaisedPanel(root, new Vector3(2.185f * side, 1.33f, 4.56f), new Vector2(1.3f, .62f), trim, field);
            }
            RaisedPanel(root, new Vector3(0f, 1.33f, 4.56f), new Vector2(1.84f, .62f), trim, field);
        }

        private static void RemodelBenchChairs()
        {
            // The three judges' chairs in the authored dais are soft AI-generated shapes. Trim them out of every dais
            // LOD (the zone between the bench top and the rear panelling) and build crisp high-backed chairs.
            foreach (var filter in Object.FindObjectsByType<MeshFilter>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (!filter.name.StartsWith("Approved_JudgeDais_LOD", System.StringComparison.Ordinal) || filter.sharedMesh == null || !filter.sharedMesh.isReadable) continue;
                var mesh = Object.Instantiate(filter.sharedMesh); mesh.name = filter.sharedMesh.name + " (chairs removed)";
                var vertices = mesh.vertices; var world = new Vector3[vertices.Length];
                for (var i = 0; i < vertices.Length; i++) world[i] = filter.transform.TransformPoint(vertices[i]);
                var materials = filter.GetComponent<Renderer>().sharedMaterials;
                for (var sub = 0; sub < mesh.subMeshCount; sub++)
                {
                    // Chair upholstery also drapes flat onto the platform (y 1.71), so fabric is trimmed down to floor level.
                    var fabric = sub < materials.Length && materials[sub] != null && materials[sub].name.Contains("Wine");
                    var bottom = fabric ? 1.60f : 1.74f;
                    var triangles = mesh.GetTriangles(sub); var kept = new List<int>(triangles.Length);
                    for (var t = 0; t < triangles.Length; t += 3)
                    {
                        var c = (world[triangles[t]] + world[triangles[t + 1]] + world[triangles[t + 2]]) / 3f;
                        var inChairZone = c.z > 5.55f && c.z < 6.68f && c.y > bottom && c.y < 3.05f && Mathf.Abs(c.x) < 2.6f;
                        if (!inChairZone) { kept.Add(triangles[t]); kept.Add(triangles[t + 1]); kept.Add(triangles[t + 2]); }
                    }
                    mesh.SetTriangles(kept, sub);
                }
                filter.sharedMesh = mesh;
                var collider = filter.GetComponent<MeshCollider>(); if (collider != null) collider.sharedMesh = mesh;
            }
            var root = new GameObject("Remodel Bench Chairs").transform;
            var wood = WoodMat(new Color(.17f, .09f, .05f), .62f);
            var leather = Mat(new Color(.30f, .045f, .04f), .68f); // buttoned oxblood leather: tight specular sheen
            JudgeChair(root, 0f, 3.22f, .86f, wood, leather);     // presiding judge: tall back
            JudgeChair(root, -1.75f, 2.78f, .72f, wood, leather); // puisne judges
            JudgeChair(root, 1.75f, 2.78f, .72f, wood, leather);
        }

        private static void DeepenWindowViews()
        {
            // The exterior photo is a card 0.1 m in front of the solid side wall, so it read as a flat print. Each window
            // instead shows a zoomed crop of its photo that slides with the camera, as a view ~25 m away would.
            foreach (var renderer in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
                if (renderer.name.StartsWith("ExteriorPhotoBackdrop", System.StringComparison.Ordinal) && renderer.GetComponent<CourtroomWindowParallax>() == null)
                    renderer.gameObject.AddComponent<CourtroomWindowParallax>();
        }

        private static void RemodelBenchBackPanelling()
        {
            // The authored back wall (front face z 6.54, cornice to z 6.40) is soft AI geometry with curtain-like flutes.
            // A crisp panelled backboard 1 cm in front of it hides that surface; the chairs stand against it.
            const float face = 6.53f, floor = 1.71f, top = 4.88f, half = 3.58f;
            var root = new GameObject("Remodel Bench Back Panelling").transform;
            var body = WoodMat(new Color(.50f, .34f, .21f), .20f); var trim = WoodMat(new Color(.34f, .21f, .12f), .34f); var field = WoodMat(new Color(.60f, .42f, .26f), .18f); // oiled walnut: lighter, low sheen
            WoodBox("Backboard", root, new Vector3(0f, (floor + top) / 2f, face + .035f), new Vector3(half * 2f, top - floor, .07f), body);
            WoodBox("Skirting", root, new Vector3(0f, floor + .08f, face - .01f), new Vector3(half * 2f, .16f, .04f), trim);
            WoodBox("Dado Rail", root, new Vector3(0f, 2.62f, face - .015f), new Vector3(half * 2f, .06f, .05f), trim);
            WoodBox("Cornice", root, new Vector3(0f, 5.12f, 6.47f), new Vector3(half * 2f + .36f, .48f, .2f), trim);
            WoodBox("Cornice Frieze", root, new Vector3(0f, top + .02f, face - .02f), new Vector3(half * 2f + .1f, .1f, .06f), body);
            // Pilasters divide the wall into a tall centre bay (behind the presiding judge) and two side bays each side.
            foreach (var x in new[] { -3.45f, -1.95f, -.98f, .98f, 1.95f, 3.45f })
            {
                WoodBox("Pilaster", root, new Vector3(x, (floor + top) / 2f, face - .03f), new Vector3(.16f, top - floor, .06f), trim);
                WoodBox("Pilaster Capital", root, new Vector3(x, top - .08f, face - .045f), new Vector3(.22f, .1f, .09f), trim);
            }
            // Upper raised panels (above the chairs) and lower ones (below the dado rail, behind the chairs).
            foreach (var bay in new[] { (x: -2.7f, w: 1.25f), (x: -1.465f, w: .8f), (x: 1.465f, w: .8f), (x: 2.7f, w: 1.25f) })
            {
                RaisedPanel(root, new Vector3(bay.x, 3.72f, face), new Vector2(bay.w, 1.8f), trim, field);
                RaisedPanel(root, new Vector3(bay.x, 2.19f, face), new Vector2(bay.w, .62f), trim, field);
            }
            RaisedPanel(root, new Vector3(0f, 3.95f, face), new Vector2(1.66f, 1.36f), trim, field);  // centre, above the judge's chair back
            WoodBox("Centre Crest", root, new Vector3(0f, 4.72f, face - .05f), new Vector3(1.1f, .14f, .08f), trim);
        }

        private static void JudgeChair(Transform root, float x, float backTop, float width, Material wood, Material leather)
        {
            const float floor = 1.71f, seatTop = 2.10f, front = 5.74f, back = 6.40f;
            var depth = back - front; var centreZ = (front + back) / 2f;
            WoodBox("Chair Base", root, new Vector3(x, (floor + seatTop - .1f) / 2f, centreZ), new Vector3(width - .06f, seatTop - .1f - floor, depth - .06f), wood);
            WoodBox("Chair Seat Frame", root, new Vector3(x, seatTop - .07f, centreZ), new Vector3(width, .06f, depth), wood);
            WoodBox("Chair Seat Cushion", root, new Vector3(x, seatTop - .02f, centreZ + .02f), new Vector3(width - .1f, .07f, depth - .08f), leather, .025f); // plush, rounded upholstery
            WoodBox("Chair Back Frame", root, new Vector3(x, (seatTop + backTop) / 2f, back + .05f), new Vector3(width, backTop - seatTop + .1f, .1f), wood);
            WoodBox("Chair Back Cushion", root, new Vector3(x, (seatTop + backTop) / 2f + .03f, back - .02f), new Vector3(width - .14f, backTop - seatTop - .16f, .06f), leather, .025f);
            WoodBox("Chair Crest", root, new Vector3(x, backTop + .06f, back + .05f), new Vector3(width + .06f, .07f, .14f), wood);
            foreach (var side in new[] { -1f, 1f })
            {
                var armX = x + side * (width / 2f - .04f);
                WoodBox("Chair Arm", root, new Vector3(armX, seatTop + .24f, centreZ - .02f), new Vector3(.08f, .05f, depth - .02f), wood);
                WoodBox("Chair Arm Pad", root, new Vector3(armX, seatTop + .275f, centreZ), new Vector3(.07f, .025f, depth - .18f), leather, .012f);
                WoodBox("Chair Arm Post", root, new Vector3(armX, seatTop + .1f, front + .06f), new Vector3(.06f, .26f, .06f), wood);
            }
        }

        private static void RaisedPanel(Transform root, Vector3 faceCenter, Vector2 size, Material moulding, Material field)
        {
            const float bead = .045f, proud = .022f;
            WoodBox("Remodel Panel Field", root, faceCenter + new Vector3(0, 0, -.012f), new Vector3(size.x - bead * 2f, size.y - bead * 2f, .024f), field);
            WoodBox("Remodel Panel Moulding", root, faceCenter + new Vector3(0, size.y / 2f, -proud / 2f), new Vector3(size.x, bead, proud), moulding);
            WoodBox("Remodel Panel Moulding", root, faceCenter + new Vector3(0, -size.y / 2f, -proud / 2f), new Vector3(size.x, bead, proud), moulding);
            WoodBox("Remodel Panel Moulding", root, faceCenter + new Vector3(size.x / 2f, 0, -proud / 2f), new Vector3(bead, size.y + bead, proud), moulding);
            WoodBox("Remodel Panel Moulding", root, faceCenter + new Vector3(-size.x / 2f, 0, -proud / 2f), new Vector3(bead, size.y + bead, proud), moulding);
        }

        private static void RemoveDeskLamps()
        {
            // The counsel desks' brass banker's lamps are fused into the desk mesh; trim only the triangles above the
            // desk top inside each lamp's footprint (world XZ, measured from the authored model).
            var lamps = new[] { new Vector2(-3.37f, .045f), new Vector2(-1.44f, -.19f), new Vector2(1.73f, .045f), new Vector2(3.66f, -.19f) };
            foreach (var filter in Object.FindObjectsByType<MeshFilter>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (!filter.name.StartsWith("Approved_CounselDesk", System.StringComparison.Ordinal) || filter.sharedMesh == null || !filter.sharedMesh.isReadable) continue;
                var mesh = Object.Instantiate(filter.sharedMesh); mesh.name = filter.sharedMesh.name + " (lamps removed)";
                var vertices = mesh.vertices; var world = new Vector3[vertices.Length];
                for (var i = 0; i < vertices.Length; i++) world[i] = filter.transform.TransformPoint(vertices[i]);
                for (var sub = 0; sub < mesh.subMeshCount; sub++)
                {
                    var triangles = mesh.GetTriangles(sub); var kept = new List<int>(triangles.Length);
                    for (var t = 0; t < triangles.Length; t += 3)
                    {
                        var centroid = (world[triangles[t]] + world[triangles[t + 1]] + world[triangles[t + 2]]) / 3f;
                        // The desk top sits at ~1.010 m; the lamp's brass foot rises from 1.012 m.
                        var onLamp = centroid.y > 1.0125f && System.Array.Exists(lamps, lamp => (new Vector2(centroid.x, centroid.z) - lamp).sqrMagnitude < .26f * .26f);
                        if (!onLamp) { kept.Add(triangles[t]); kept.Add(triangles[t + 1]); kept.Add(triangles[t + 2]); }
                    }
                    mesh.SetTriangles(kept, sub);
                }
                filter.sharedMesh = mesh;
            }
            // Leather writing mats cover the lamp footprints (the trim opens the desk top where each foot stood).
            var leather = Mat(new Color(.06f, .16f, .10f), .55f); var edge = Mat(Gilt, .5f, .7f);
            var mats = new GameObject("Counsel Writing Mats").transform;
            foreach (var lamp in lamps)
            {
                Box("Writing Mat", mats, new Vector3(lamp.x, 1.0138f, lamp.y), new Vector3(.48f, .007f, .36f), leather);
                Box("Writing Mat Edge", mats, new Vector3(lamp.x, 1.0134f, lamp.y), new Vector3(.50f, .006f, .38f), edge);
            }
        }

        private static Material WoodMat(Color tint, float gloss)
        {
            var material = Mat(tint, gloss);
            var teak = Resources.Load<Texture2D>(MaterialsPath + "teak_veneer_diff_1k"); var teakNormal = Resources.Load<Texture2D>(MaterialsPath + "teak_veneer_nor_gl_1k");
            if (teak != null) { material.mainTexture = teak; teak.anisoLevel = 8; }
            if (teakNormal != null) { material.SetTexture("_BumpMap", teakNormal); material.SetFloat("_BumpScale", .3f); material.EnableKeyword("_NORMALMAP"); }
            return material;
        }

        // A wood box with 8 mm rounded (bevelled, smooth-shaded) edges so exposed edges catch light like real joinery,
        // UVs scaled to its real dimensions (grain along each face's longer side, so wood never stretches), and a
        // per-piece grain offset so neighbouring boards don't repeat the same figure.
        private static GameObject WoodBox(string name, Transform parent, Vector3 center, Vector3 size, Material material, float bevelSize = .008f)
        {
            const float metresPerRepeat = .5f;
            var item = new GameObject(name, typeof(MeshFilter), typeof(MeshRenderer)); item.transform.SetParent(parent, false); item.transform.position = center;
            var h = size / 2f; var bevel = Mathf.Min(bevelSize, Mathf.Min(size.x, Mathf.Min(size.y, size.z)) * .3f); var inner = h - Vector3.one * bevel;
            var seed = new System.Random((name + center.ToString("F2")).GetHashCode()); var grainOffset = new Vector2((float)seed.NextDouble(), (float)seed.NextDouble());
            var faces = new[] { (n: Vector3.forward, u: Vector3.left, v: Vector3.up), (n: Vector3.back, u: Vector3.right, v: Vector3.up), (n: Vector3.right, u: Vector3.forward, v: Vector3.up),
                                (n: Vector3.left, u: Vector3.back, v: Vector3.up), (n: Vector3.up, u: Vector3.right, v: Vector3.forward), (n: Vector3.down, u: Vector3.right, v: Vector3.back) };
            var vertices = new List<Vector3>(); var normals = new List<Vector3>(); var uvs = new List<Vector2>(); var triangles = new List<int>();
            int Vertex(Vector3 position, Vector3 normal)
            {
                var face = faces[System.Array.FindIndex(faces, f => f.n == normal)];
                float uLength = Mathf.Abs(Vector3.Dot(face.u, size)), vLength = Mathf.Abs(Vector3.Dot(face.v, size));
                var uv = new Vector2(Vector3.Dot(position, face.u) + uLength / 2f, Vector3.Dot(position, face.v) + vLength / 2f);
                if (vLength > uLength) uv = new Vector2(uv.y, uv.x);
                vertices.Add(position); normals.Add(normal); uvs.Add(uv / metresPerRepeat + grainOffset); return vertices.Count - 1;
            }
            void Triangle(int a, int b, int c, Vector3 outward)
            {
                if (Vector3.Dot(Vector3.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a]), outward) < 0f) (b, c) = (c, b);
                triangles.Add(a); triangles.Add(b); triangles.Add(c);
            }
            foreach (var f in faces) // flat faces, inset by the bevel
            {
                var c = Vector3.Scale(f.n, h); float eu = Mathf.Abs(Vector3.Dot(f.u, inner)), ev = Mathf.Abs(Vector3.Dot(f.v, inner));
                int a = Vertex(c - f.u * eu - f.v * ev, f.n), b = Vertex(c + f.u * eu - f.v * ev, f.n), d = Vertex(c + f.u * eu + f.v * ev, f.n), e = Vertex(c - f.u * eu + f.v * ev, f.n);
                Triangle(a, b, d, f.n); Triangle(a, d, e, f.n);
            }
            for (var i = 0; i < faces.Length; i++) // 12 edge strips; each side keeps its face normal, so shading rounds across the strip
                for (var j = i + 1; j < faces.Length; j++)
                {
                    Vector3 ni = faces[i].n, nj = faces[j].n; if (Mathf.Abs(Vector3.Dot(ni, nj)) > .5f) continue;
                    var axis = Vector3.Cross(ni, nj); var extent = Mathf.Abs(Vector3.Dot(axis, inner)); var outward = ni + nj;
                    Vector3 onI = Vector3.Scale(ni, h) + Vector3.Scale(nj, inner), onJ = Vector3.Scale(nj, h) + Vector3.Scale(ni, inner);
                    int a = Vertex(onI - axis * extent, ni), b = Vertex(onI + axis * extent, ni), c = Vertex(onJ + axis * extent, nj), d = Vertex(onJ - axis * extent, nj);
                    Triangle(a, b, c, outward); Triangle(a, c, d, outward);
                }
            foreach (var sx in new[] { -1f, 1f }) foreach (var sy in new[] { -1f, 1f }) foreach (var sz in new[] { -1f, 1f }) // 8 corner caps
            {
                var corner = Vector3.Scale(new Vector3(sx, sy, sz), inner);
                int a = Vertex(corner + new Vector3(sx * bevel, 0, 0), new Vector3(sx, 0, 0)), b = Vertex(corner + new Vector3(0, sy * bevel, 0), new Vector3(0, sy, 0)), c = Vertex(corner + new Vector3(0, 0, sz * bevel), new Vector3(0, 0, sz));
                Triangle(a, b, c, new Vector3(sx, sy, sz));
            }
            var mesh = new Mesh { name = name }; mesh.SetVertices(vertices); mesh.SetNormals(normals); mesh.SetUVs(0, uvs); mesh.SetTriangles(triangles, 0); mesh.RecalculateTangents(); mesh.RecalculateBounds();
            item.GetComponent<MeshFilter>().sharedMesh = mesh; item.GetComponent<MeshRenderer>().sharedMaterial = material;
            return item;
        }

        // A vertical prism over a convex floor plan (world XZ), with world-scaled wood UVs.
        private static void Prism(string name, Transform parent, Vector2[] plan, float bottom, float top, Material material)
        {
            const float metresPerRepeat = .9f;
            var vertices = new List<Vector3>(); var uvs = new List<Vector2>(); var triangles = new List<int>();
            var start = vertices.Count;
            foreach (var p in plan) { vertices.Add(new Vector3(p.x, top, p.y)); uvs.Add(p / metresPerRepeat); }
            for (var i = 1; i < plan.Length - 1; i++) triangles.AddRange(new[] { start, start + i + 1, start + i }); // plan listed clockwise from above
            var height = top - bottom;
            for (var i = 0; i < plan.Length; i++)
            {
                var a = plan[i]; var b = plan[(i + 1) % plan.Length]; var length = Vector2.Distance(a, b); var s = vertices.Count;
                vertices.Add(new Vector3(a.x, bottom, a.y)); vertices.Add(new Vector3(b.x, bottom, b.y)); vertices.Add(new Vector3(b.x, top, b.y)); vertices.Add(new Vector3(a.x, top, a.y));
                uvs.Add(Vector2.zero); uvs.Add(new Vector2(length, 0) / metresPerRepeat); uvs.Add(new Vector2(length, height) / metresPerRepeat); uvs.Add(new Vector2(0, height) / metresPerRepeat);
                triangles.AddRange(new[] { s, s + 2, s + 1, s, s + 3, s + 2 });
            }
            var mesh = new Mesh { name = name }; mesh.SetVertices(vertices); mesh.SetUVs(0, uvs); mesh.SetTriangles(triangles, 0);
            mesh.RecalculateNormals(); mesh.RecalculateTangents(); mesh.RecalculateBounds();
            var item = new GameObject(name, typeof(MeshFilter), typeof(MeshRenderer)); item.transform.SetParent(parent, false);
            item.GetComponent<MeshFilter>().sharedMesh = mesh; item.GetComponent<MeshRenderer>().sharedMaterial = material;
        }

        // Plain wooden chair (seat top 0.46 m). backZ: -1 puts the back toward the gallery (sitter faces the bench),
        // +1 toward the bench (sitter faces the court, like the reader at the clerk's desk).
        private static void CreatePlainChair(string name, Vector3 seatCentre, float backZ)
        {
            var root = new GameObject(name).transform; root.position = seatCentre;
            var wood = WoodMat(new Color(.52f, .36f, .22f), .24f); var back = .2f * backZ;
            WoodBox("Seat", root, seatCentre + new Vector3(0, .44f, 0), new Vector3(.48f, .04f, .44f), wood);
            foreach (var x in new[] { -.21f, .21f }) foreach (var z in new[] { -.19f, .19f })
                WoodBox("Leg", root, seatCentre + new Vector3(x, .21f, z), new Vector3(.04f, .42f, .04f), wood);
            foreach (var x in new[] { -.21f, .21f }) WoodBox("Back Post", root, seatCentre + new Vector3(x, .7f, back), new Vector3(.04f, .52f, .04f), wood);
            WoodBox("Back Rail", root, seatCentre + new Vector3(0, .9f, back), new Vector3(.46f, .08f, .03f), wood);
            WoodBox("Back Slat", root, seatCentre + new Vector3(0, .7f, back), new Vector3(.46f, .05f, .025f), wood);
        }

        private static MeshCollider SurfaceCollider(string name)
        {
            var target = GameObject.Find(name); if (target == null) return null;
            var collider = target.GetComponent<MeshCollider>();
            if (collider == null) collider = target.AddComponent<MeshCollider>();
            collider.sharedMesh = target.GetComponent<MeshFilter>().sharedMesh; Physics.SyncTransforms();
            return collider;
        }

        // Highest surface point at x within the z range, when it is above minHeight (a desk top, not the floor).
        private static bool TopAt(Collider surface, float x, float zMin, float zMax, float minHeight, out Vector3 top)
        {
            top = Vector3.zero; if (surface == null) return false;
            var best = float.MinValue;
            for (var z = zMin; z <= zMax; z += .1f)
                if (surface.Raycast(new Ray(new Vector3(x, 4f, z), Vector3.down), out var hit, 4f) && hit.point.y > best && hit.normal.y > .9f) { best = hit.point.y; top = hit.point; }
            return best > minHeight;
        }

        private static void BookRest(Transform root, Vector3 benchTop)
        {
            // Raised book rest in front of the presiding judge; it also screens the seated gown's lap folds (which the
            // Tripo mesh tears at the knees) from the well-side cameras.
            var wood = WoodMat(new Color(.22f, .11f, .06f), .5f);
            WoodBox("Book Rest Riser", root, benchTop + new Vector3(0f, .09f, 0f), new Vector3(1.3f, .18f, .34f), wood);
            var board = WoodBox("Book Rest Board", root, benchTop + new Vector3(0f, .2f, 0f), new Vector3(1.36f, .03f, .38f), wood).transform;
            board.rotation = Quaternion.Euler(10f, 0f, 0f); // slopes down towards the judge
            Box("Book Rest Leather", root, benchTop + new Vector3(0f, .217f, 0f), new Vector3(1.1f, .004f, .3f), Mat(new Color(.06f, .16f, .10f), .55f)).transform.rotation = board.rotation;
        }

        private static void Bundles(Transform root, Vector3 top, int count, float yaw)
        {
            // Real case files differ: vary thickness, footprint, cover colour, stagger and skew (seeded by position, so stable).
            var covers = new[] { new Color(.84f, .58f, .54f), new Color(.80f, .66f, .42f), new Color(.52f, .64f, .78f), new Color(.86f, .80f, .62f), new Color(.70f, .52f, .40f) };
            var pages = Mat(new Color(.90f, .87f, .78f), .1f); var tape = Mat(new Color(.62f, .07f, .08f), .25f);
            var random = new System.Random(Mathf.RoundToInt(top.x * 100f) * 31 + Mathf.RoundToInt(top.z * 100f));
            float Range(float min, float max) => min + (float)random.NextDouble() * (max - min);
            var y = top.y;
            for (var index = 0; index < count; index++)
            {
                var thickness = Range(.035f, .085f); var length = Range(.30f, .345f); var width = Range(.21f, .245f);
                var bundle = new GameObject("Case Bundle").transform; bundle.SetParent(root, false);
                bundle.SetPositionAndRotation(new Vector3(top.x + Range(-.025f, .025f), y, top.z + Range(-.02f, .02f)), Quaternion.Euler(0, yaw + Range(-9f, 9f), 0));
                LocalBox(bundle, new Vector3(0, thickness / 2f, 0), new Vector3(length, thickness, width), pages);
                LocalBox(bundle, new Vector3(0, thickness + .002f, 0), new Vector3(length + .005f, .004f, width + .005f), Mat(covers[random.Next(covers.Length)], .15f));
                LocalBox(bundle, new Vector3(Range(.03f, .09f), thickness / 2f + .002f, 0), new Vector3(.018f, thickness + .008f, width + .008f), tape);
                LocalBox(bundle, new Vector3(0, thickness / 2f + .002f, Range(-.03f, .05f)), new Vector3(length + .008f, thickness + .008f, .018f), tape);
                y += thickness + .006f;
            }
        }

        private static void Microphone(Transform parent, Vector3 basePoint, Quaternion headTilt)
        {
            var dark = Mat(new Color(.05f, .05f, .055f), .5f, .3f);
            Cylinder("Mic Base", parent, basePoint + new Vector3(0, .01f, 0), new Vector3(.09f, .01f, .09f), dark);
            var neck = Cylinder("Mic Gooseneck", parent, basePoint + new Vector3(0, .16f, 0), new Vector3(.012f, .15f, .012f), dark).transform;
            var head = Cylinder("Mic Head", parent, basePoint + new Vector3(0, .33f, 0), new Vector3(.028f, .05f, .028f), dark).transform; head.rotation = headTilt;
        }

        private static void ReplaceWitnessMicrophone()
        {
            // The authored witness mic is a 0.5 m black post with a fist-sized capsule, oversized beside the witness.
            // A slim gooseneck like the bench's stands on the box's front rail instead, angled up towards her.
            var rail = GameObject.Find("WitnessStandTop"); if (rail == null) return;
            Hide("WitnessMicrophoneStem", "WitnessMicrophoneCapsule");
            var railTop = rail.GetComponent<Renderer>().bounds.max.y;
            // A raised reading ledge in front of the witness lifts the parapet by 20 cm where she stands, so the rail
            // (not the Tripo mesh's frayed shawl hem and clasped hands) is what the well-side cameras see at her waist.
            var root = new GameObject("Witness Reading Ledge").transform;
            var wood = WoodMat(new Color(.66f, .46f, .28f), .42f);
            // The box's front rail runs along z at x ~3.27 (where the authored mic stood); she stands behind it at z 1.5.
            const float ledge = .18f, x = 3.27f, z = 1.5f, length = 1.2f, depth = .2f;
            WoodBox("Ledge Block", root, new Vector3(x, railTop + ledge / 2f, z), new Vector3(depth, ledge, length), wood);
            WoodBox("Ledge Cap", root, new Vector3(x, railTop + ledge + .02f, z), new Vector3(depth + .05f, .04f, length + .05f), wood);
            Microphone(root, new Vector3(x, railTop + ledge + .04f, z - .38f), Quaternion.Euler(0f, 0f, -40f));
        }

        private static void CreateWallClock(Vector3 center)
        {
            var face = Resources.Load<Texture2D>(MaterialsPath + "court-clock-face"); if (face == null) return;
            var root = new GameObject("Court Clock").transform; root.position = center;
            Cylinder("Clock Rim", root, center + new Vector3(0, 0, .02f), new Vector3(.62f, .025f, .62f), Mat(Walnut, .45f)).transform.rotation = Quaternion.Euler(90f, 0, 0);
            var disc = new GameObject("Clock Face", typeof(MeshFilter), typeof(MeshRenderer)); disc.transform.SetParent(root, false); disc.transform.position = center + new Vector3(0, 0, -.01f);
            disc.GetComponent<MeshFilter>().sharedMesh = Disc(.29f, 48, 480f / 512f);
            var material = Mat(Color.white, .3f); material.mainTexture = face; disc.GetComponent<Renderer>().sharedMaterial = material;
            var ink = Mat(new Color(.06f, .05f, .04f), .4f);
            var clock = root.gameObject.AddComponent<CourtroomWallClock>();
            clock.Hour = Hand(root, center, .15f, .016f, ink, -.016f); clock.Minute = Hand(root, center, .23f, .011f, ink, -.02f); clock.Second = Hand(root, center, .25f, .004f, Mat(new Color(.6f, .06f, .05f), .3f), -.024f);
        }

        private static Transform Hand(Transform root, Vector3 center, float length, float width, Material material, float zOffset)
        {
            var pivot = new GameObject("Hand Pivot").transform; pivot.SetParent(root, false); pivot.position = center + new Vector3(0, 0, zOffset);
            LocalBox(pivot, new Vector3(0, length / 2f - .03f, 0), new Vector3(width, length, .004f), material);
            return pivot;
        }

        private static Mesh Disc(float radius, int segments, float uvScale)
        {
            var vertices = new Vector3[segments + 1]; var uv = new Vector2[segments + 1]; var triangles = new int[segments * 3];
            vertices[0] = Vector3.zero; uv[0] = new Vector2(.5f, .5f);
            for (var i = 0; i < segments; i++)
            {
                var angle = i * Mathf.PI * 2f / segments; var direction = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                vertices[i + 1] = direction * radius; uv[i + 1] = new Vector2(.5f, .5f) + direction * .5f * uvScale;
                triangles[i * 3] = 0; triangles[i * 3 + 1] = (i + 1) % segments + 1; triangles[i * 3 + 2] = i + 1; // clockwise as seen from the room (-z)
            }
            var mesh = new Mesh { name = "Clock face disc", vertices = vertices, uv = uv, triangles = triangles }; mesh.RecalculateNormals(); mesh.RecalculateBounds();
            return mesh;
        }

        private static void DeepenBenchWood()
        {
            // Give the bench a darker, richer wood than the counsel tables so the room has a material hierarchy.
            foreach (var renderer in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (!renderer.name.StartsWith("Approved_JudgeDais", System.StringComparison.Ordinal)) continue;
                foreach (var material in renderer.materials)
                {
                    var name = material.name;
                    if (name.Contains("Wine") || name.Contains("Burgundy") || name.Contains("Upholster") || name.Contains("Fabric") || name.Contains("Leather") || name.Contains("Velvet")) continue;
                    if (material.HasProperty("_Color")) material.color = new Color(material.color.r * .72f, material.color.g * .66f, material.color.b * .62f, material.color.a);
                }
            }
        }

        private static void CombineByMaterial(Transform root)
        {
            var groups = new Dictionary<Material, List<CombineInstance>>();
            var sources = root.GetComponentsInChildren<MeshFilter>();
            foreach (var filter in sources)
            {
                var material = filter.GetComponent<Renderer>().sharedMaterial;
                if (!groups.TryGetValue(material, out var list)) groups[material] = list = new List<CombineInstance>();
                list.Add(new CombineInstance { mesh = filter.sharedMesh, transform = root.worldToLocalMatrix * filter.transform.localToWorldMatrix });
            }
            foreach (var filter in sources) Object.DestroyImmediate(filter.gameObject);
            foreach (var pair in groups)
            {
                var part = new GameObject(pair.Key.name, typeof(MeshFilter), typeof(MeshRenderer)); part.transform.SetParent(root, false);
                var mesh = new Mesh { name = root.name + " combined", indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 }; mesh.CombineMeshes(pair.Value.ToArray(), true, true);
                part.GetComponent<MeshFilter>().sharedMesh = mesh; part.GetComponent<Renderer>().sharedMaterial = pair.Key;
            }
        }

        private static Material Mat(Color color, float gloss, float metallic = 0f)
        {
            var material = new Material(Shader.Find("Standard")) { color = color, name = "Set dressing " + ColorUtility.ToHtmlStringRGB(color) };
            material.SetFloat("_Glossiness", gloss); material.SetFloat("_Metallic", metallic); material.enableInstancing = true;
            return material;
        }

        private static GameObject Primitive(PrimitiveType type, string name, Transform parent, Vector3 position, Vector3 scale, Material material)
        {
            var item = GameObject.CreatePrimitive(type); item.name = name;
            Object.DestroyImmediate(item.GetComponent<Collider>());
            item.transform.SetParent(parent, false); item.transform.position = position; item.transform.localScale = scale;
            item.GetComponent<Renderer>().sharedMaterial = material;
            return item;
        }
        private static GameObject Box(string name, Transform parent, Vector3 position, Vector3 scale, Material material) => Primitive(PrimitiveType.Cube, name, parent, position, scale, material);
        private static GameObject Cylinder(string name, Transform parent, Vector3 position, Vector3 scale, Material material) => Primitive(PrimitiveType.Cylinder, name, parent, position, scale, material);
        private static GameObject Sphere(string name, Transform parent, Vector3 position, Vector3 scale, Material material) => Primitive(PrimitiveType.Sphere, name, parent, position, scale, material);
        private static void LocalBox(Transform parent, Vector3 localPosition, Vector3 scale, Material material)
        {
            var box = Box("Part", parent, Vector3.zero, scale, material); box.transform.localPosition = localPosition; box.transform.localRotation = Quaternion.identity;
        }
    }

    public sealed class CourtroomFanSpin : MonoBehaviour
    {
        public float DegreesPerSecond = 200f;
        private void Update() => transform.Rotate(0f, DegreesPerSecond * Time.deltaTime, 0f, Space.Self);
    }

    public sealed class CourtroomWallClock : MonoBehaviour
    {
        public Transform Hour, Minute, Second;
        private System.DateTime? hearingDeadlineUtc;

        public void SetHearingDeadline(string isoDeadline)
        {
            if (System.DateTime.TryParse(isoDeadline, null, System.Globalization.DateTimeStyles.RoundtripKind, out var parsed))
                hearingDeadlineUtc = parsed.ToUniversalTime();
            else hearingDeadlineUtc = null;
        }

        public void ClearHearingDeadline() => hearingDeadlineUtc = null;

        private void Update()
        {
            if (hearingDeadlineUtc.HasValue)
            {
                var remaining = hearingDeadlineUtc.Value - System.DateTime.UtcNow;
                var wholeSeconds = Mathf.Max(0f, (float)remaining.TotalSeconds);
                // The existing physical clock becomes the hearing clock while counsel has the floor.
                // It returns to local wall time between hearings and while the Court/model is speaking.
                var seconds = wholeSeconds % 60f;
                var minutes = wholeSeconds / 60f;
                if (Second != null) Second.localRotation = Quaternion.Euler(0, 0, -seconds * 6f);
                if (Minute != null) Minute.localRotation = Quaternion.Euler(0, 0, -(minutes % 60f) * 6f);
                if (Hour != null) Hour.localRotation = Quaternion.Euler(0, 0, -(minutes / 60f % 12f) * 30f);
                return;
            }
            var now = System.DateTime.Now; var wallSeconds = now.Second + now.Millisecond / 1000f; var wallMinutes = now.Minute + wallSeconds / 60f;
            if (Second != null) Second.localRotation = Quaternion.Euler(0, 0, -wallSeconds * 6f);
            if (Minute != null) Minute.localRotation = Quaternion.Euler(0, 0, -wallMinutes * 6f);
            if (Hour != null) Hour.localRotation = Quaternion.Euler(0, 0, -(now.Hour % 12 + wallMinutes / 60f) * 30f);
        }
    }
}
