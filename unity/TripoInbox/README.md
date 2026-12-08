# Tripo Inbox — courtroom assets

You generate in **Tripo Studio** (your coins); Claude imports, fixes and wires everything into Unity.

```
TripoInbox/
  upload/    ← files to upload to Tripo Studio (prepared for you)
  download/  ← put Tripo results here (Blender Bridge saves here automatically)
```

## Getting results into `download/` (either way works)

**A. Blender Bridge (automatic).** Open Blender → press `N` → **Tripo Bridge** tab → it should say *Server running on port 60600*.
In Tripo Studio click **DCC Bridge** (top bar) → **Blender** → send the model. The file lands in `download/` by itself.

**B. Manual.** In Studio choose **Download → FBX** and save it into `download/`.

Name files by role when you can, e.g. `Accused_rigged.fbx`, `Advocate_Male.fbx`.

---

## Job 1 — Re-rig the six main characters (top priority)

Fixes sitting (the current rig tears the hips) and gives motion-captured movement.

For **each** file in `upload/` — `Accused.glb`, `Witness.glb`, `Prosecutor.glb`, `DefenceLawyer.glb`, `Judge.glb`, `PoliceOfficer.glb`:

1. Studio → **Upload / Import model** → choose the `.glb`.
2. **Animate → Auto Rig** → rig type **Biped** (Humanoid). If asked for a skeleton standard, choose **Mixamo**.
3. Add these animations (preset library): **Sit**, **Idle** (or *Standing Relax*), **Agree** (nod), **Walk**. Optional: **Wait**, **Look Around**.
4. Export **FBX**, *with animations*, *with geometry*, animations **in place** if offered.
5. Send via Bridge or save to `download/` as `<Role>_rigged.fbx`.

Note: these models were sculpted with arms hanging down (not a T-pose). If Auto Rig rejects one, tell Claude which — it can re-pose the mesh first.

## Job 2 — Advocates in court dress (black coat + gown)

**Text to 3D**, textures ON (PBR), then Auto Rig as in Job 1, export FBX.

**Male advocate**
> Full-body realistic Pakistani male advocate, about 35 years old, short black hair, neat short beard, wearing a black suit coat, white shirt, black tie and an open black barrister's gown over the coat, dark trousers, polished black shoes, standing upright in A-pose with arms slightly away from the body, neutral expression

**Female advocate**
> Full-body realistic Pakistani female advocate, about 30 years old, black hair tied back, wearing a white shalwar kameez with a white dupatta, a black coat and an open black lawyer's gown on top, black flat shoes, standing upright in A-pose with arms slightly away from the body, neutral expression

(Check against the current Pakistan Bar Council dress rules and a photo from the Lahore High Court; adjust wording if needed.)

## Job 3 — Police escort in Punjab Police uniform

> Full-body realistic Punjab Police constable, Pakistani man about 30, moustache, wearing the current Punjab Police uniform with shirt, trousers, belt, beret and shoulder insignia, black boots, standing upright in A-pose with arms slightly away from the body

Before generating, look at a recent Punjab Police photo and write the actual colours into the prompt (the uniform has changed more than once).

## Job 4 (optional) — Judge's chair

> Tall high-backed courtroom judge's chair, carved dark walnut wood frame, deep red tufted leather upholstery, padded armrests, clean crisp edges, realistic, single object on plain background

No rig needed; export FBX.

---

When files are in `download/`, just tell Claude "the Tripo files are in" — it will import, scale, align, set up Humanoid avatars, retarget the animations to the whole cast and check them in the scene.
