# Step 5 presentation baseline and asset budgets

## Recorded baseline

The Unity 6000.0.25f1 PlayMode suite completed in **0.711 s** in batch `-nographics` mode on this workspace after the cast/environment import. This validates load and presentation logic only; it is not a GPU frame-rate measurement. Establish a rendered-editor or target-device profile before changing render pipelines, lighting, or shader settings.

The current generated FBXs are lightweight stylized assets with no external textures. They avoid high-resolution maps, light baking, NavMesh, and post-processing. The complete cast/environment source is kept under `Assets/Art`; runtime character instances use seven small prefab/controller pairs.

## Asset budgets for the next asset pass

| Asset | Target budget |
| --- | --- |
| Hero courtroom character | <= 15k triangles, <= 2 materials, <= 2K texture set |
| Background character | <= 8k triangles, <= 1 material, <= 1K texture set |
| Shared prop | <= 2k triangles, <= 1 material |
| Courtroom environment | <= 80k triangles visible in wide shot, <= 8 materials |
| Animation clips | <= 30 fps, <= 2 seconds for reactions, <= 4 seconds for gestures |

## Profile before optimizing

Use Unity Profiler and Frame Debugger on the target build to record CPU frame time, GPU frame time, draw calls, batches, texture memory, Animator cost, and scene memory. Replace a generated asset only after it fits the table or has a documented exception.
