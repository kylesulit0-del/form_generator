# Pitfalls Research

**Domain:** Exercise-to-3D-Animation Pipeline (BVH/MediaPipe/LLM -> Blender bpy -> GLB)
**Researched:** 2026-02-24
**Confidence:** MEDIUM-HIGH (verified across official docs, GitHub issues, and academic research)

## Critical Pitfalls

### Pitfall 1: Blender bpy Operator Context Failures in Headless/Scripted Mode

**What goes wrong:**
Operators like `bpy.ops.object.mode_set()`, `bpy.ops.object.select_all()`, and many export operators raise `RuntimeError: Operator bpy.ops.X.poll() failed, context is incorrect` when called from scripts run via terminal or `--background` mode. The entire pipeline is designed to run without a UI, so this will hit immediately and repeatedly.

**Why it happens:**
Blender operators are designed for interactive UI use. They rely on implicit context (active object, current mode, 3D viewport area) that does not exist when running headless. The `poll()` method checks for this context before execution and fails when it is missing. The `bpy.context.area` is `None` in background mode.

**How to avoid:**
- Prefer low-level `bpy.data` API over `bpy.ops` wherever possible. Create armatures, meshes, and keyframes through data-block manipulation rather than operators.
- When operators are unavoidable (e.g., glTF export uses `bpy.ops.export_scene.gltf()`), use `bpy.context.temp_override()` to provide a synthetic context with the required area type and region.
- Always call `bpy.data.objects[name].select_set(True)` and `bpy.context.view_layer.objects.active = obj` before any operator that requires selection/active object.
- Test every script in `--background` mode from day one, not after building the whole pipeline interactively.

**Warning signs:**
- Any `bpy.ops` call in the codebase that is not wrapped in a `temp_override()` or preceded by explicit context setup.
- Scripts that work inside Blender's text editor but fail when run from the command line.

**Phase to address:**
Phase 1 (Foundation) -- establish a headless-safe bpy wrapper before writing any pipeline logic.

---

### Pitfall 2: MediaPipe Z-Depth Estimation Is Unreliable for 3D Animation

**What goes wrong:**
MediaPipe Pose returns 33 landmarks with x, y, z coordinates, but the z-coordinate (depth) is fundamentally unreliable. It is estimated by fitting a 2D projection to an internal human model with assumed standard proportions, not measured from actual depth data. The result is that limbs pointing toward or away from the camera produce wildly inaccurate depth values. Arms may appear to pass through the torso, or a squat may show knees at the wrong depth plane entirely.

**Why it happens:**
3D pose estimation from a single monocular camera is an ill-posed problem: multiple 3D configurations project to the same 2D image. MediaPipe uses BlazePose GHUM to "uplift" 2D detections to 3D, but this is an approximation. Research papers confirm the z-coordinate is "less reliable" than x/y, and the higher-complexity model can actually introduce "severe distortions and asymmetries." Accuracy degrades with camera angle, exercise type, and fast movements.

**How to avoid:**
- Apply a Savitzky-Golay or Butterworth low-pass filter to all landmark coordinates, especially z. Research shows filtering significantly reduces noise.
- Constrain extracted poses using biomechanical limits (e.g., elbows cannot bend backward, knees have a max flexion angle). Use the skeletal hierarchy to enforce physically plausible joint angles.
- Accept that MediaPipe is the "good case" fallback, not a precision motion capture system. The output needs post-processing, not direct bone assignment.
- Prefer front-facing or 45-degree camera angles in source videos. Side views and rear views degrade accuracy substantially.

**Warning signs:**
- Limbs visibly intersecting the torso or each other in the animated output.
- Jittery, oscillating bone positions frame-to-frame, especially in depth.
- MediaPipe landmarks flipping left/right limb assignment during fast movements.

**Phase to address:**
Phase 2 (MediaPipe Extraction) -- build filtering and biomechanical constraint enforcement as core parts of the pose extraction pipeline, not afterthoughts.

---

### Pitfall 3: Coordinate System Mismatch Between MediaPipe, BVH Sources, and Blender

**What goes wrong:**
MediaPipe uses a screen-space coordinate system (origin at image center, Y-axis pointing down in image space). Blender uses Z-up, right-handed coordinates. BVH files from different sources use varying conventions (some Y-up, some Z-up, different handedness). glTF/GLB uses Y-up. Failing to properly transform between these systems produces animations where the character is rotated 90 degrees, mirrored, or has limbs pointing in wrong directions.

**Why it happens:**
There is no universal coordinate system in 3D graphics. Each tool chose differently, and the conversions are non-trivial (not just swapping axes -- rotations, scales, and bone orientations all need updating). Developers often get the initial position right but miss rotation orders or bone roll angles.

**How to avoid:**
- Define a canonical internal coordinate system early (use Blender's Z-up since that is the authoring tool) and convert everything to it at the point of ingestion.
- For MediaPipe: negate Y (screen space Y is inverted), swap Y and Z to go from Y-up to Z-up.
- For BVH: Blender's built-in BVH importer handles axis conversion, but verify the "Forward" and "Up" axis settings for each source. Different databases (CMU, SFU, Bandai Namco) use different conventions.
- For GLB export: Blender's glTF exporter handles Z-up -> Y-up conversion automatically, but only if the scene is correctly set up in Z-up to begin with.
- Write a unit test that imports known-good reference data and verifies bone orientations against expected values.

**Warning signs:**
- Character lying on its side or upside down after import/export.
- Left and right limbs swapped.
- Animation that looks correct in Blender viewport but wrong in a glTF viewer (or vice versa).

**Phase to address:**
Phase 1 (Foundation) -- establish coordinate transform utilities before any data flows through the pipeline.

---

### Pitfall 4: BVH Skeleton Mismatch and Retargeting Failure

**What goes wrong:**
BVH files from different sources use completely different bone hierarchies, bone names, rest poses, and bone counts. A BVH file from CMU has different bone names than one from Bandai Namco, which differs from SFU, which differs from Mixamo. Importing a BVH and applying it directly to your humanoid armature produces garbage because the bone names do not match, the bone lengths differ, and the rest poses are incompatible.

**Why it happens:**
BVH is a minimal format -- it defines a hierarchy and rotation channels but has no standard for bone naming, rest pose orientation, or even how many bones represent a human. The format lacks a rotational offset definition for the basis pose, only storing translational offsets. Every motion capture studio invents their own conventions.

**How to avoid:**
- Define a single canonical skeleton for the project (e.g., a 20-bone humanoid). All external BVH data gets retargeted to this skeleton.
- Build a bone-name mapping dictionary for each known BVH source (CMU, SFU, Bandai Namco). Map source bone names to your canonical names.
- Use Blender's NLA editor or a custom retargeting script that: (a) matches bones by name mapping, (b) compensates for rest pose differences by computing relative rotations, (c) scales proportions to match the target skeleton.
- Never assume a BVH file will "just work" when imported. Always test with at least 3 different BVH sources.

**Warning signs:**
- Imported animation plays on only some bones while others remain in rest pose.
- Limbs are twisted or rotated 90/180 degrees compared to expected pose.
- Console warnings about missing bone channels during BVH import.

**Phase to address:**
Phase 2 (Data Acquisition) -- must be solved before any BVH pipeline is considered functional.

---

### Pitfall 5: Blender Data Naming Collisions Corrupt the Pipeline

**What goes wrong:**
When you create an object, mesh, armature, or action with a name that already exists, Blender silently appends `.001`, `.002`, etc. If your code then references the object by its expected name (e.g., `bpy.data.objects["Skeleton"]`), it gets the OLD object, not the one just created. This leads to animations being applied to wrong meshes, exports containing stale data, or `KeyError` crashes when the `.001` name is not anticipated.

**Why it happens:**
Blender's data-block system guarantees unique names within each type. When running the pipeline multiple times (e.g., generating squat.glb then pushup.glb in sequence), leftover data from the previous run persists in memory. The second run creates "Skeleton.001" while the code references "Skeleton". In Blender 4.1+, the behavior changed: the NEW object gets the suffix, not the old one, which inverts the bug compared to older versions.

**How to avoid:**
- Clear the scene completely at the start of each pipeline run: remove all objects, meshes, armatures, actions, and materials using `bpy.data.X.remove()`.
- After creating any data-block, immediately capture the Python reference returned by the creation call (e.g., `arm = bpy.data.armatures.new("Skeleton")`). Never look it up by name string afterward.
- Use unique names per run (e.g., include the exercise name: `"squat_skeleton"`) to avoid collisions if cleanup is imperfect.
- Orphan data (meshes, armatures with no users) persists in `bpy.data` even after deleting objects. Purge orphans explicitly with `bpy.ops.outliner.orphans_purge()` or iterate `bpy.data.meshes` to remove zero-user entries.

**Warning signs:**
- Objects with `.001` suffixes appearing in the scene.
- Exported GLB contains unexpected geometry or animations from a previous run.
- `KeyError` when accessing data-blocks by name.

**Phase to address:**
Phase 1 (Foundation) -- establish a scene-cleanup utility that runs before every pipeline execution.

---

### Pitfall 6: glTF/GLB Export Produces Broken or Missing Animations

**What goes wrong:**
The exported GLB file has no animation, has animations applied to wrong objects, has interpolation artifacts (overshoot/jitter), or takes extremely long to export. Common manifestations: animation plays in Blender but the GLB is static; GLB has two separate animation tracks (one on empty, one on armature) instead of one; rotations overshoot or wobble due to cubic spline interpolation.

**Why it happens:**
Multiple interacting causes:
1. **NLA track grouping**: By default, Blender's glTF exporter groups animations by NLA track, which can split root motion and armature motion into separate animations.
2. **Quaternion-only rotations**: glTF stores rotations as quaternions exclusively. Blender bones may use Euler angles internally. The conversion can lose multi-revolution rotations and produce unexpected interpolation paths.
3. **Cubic spline interpolation**: Blender's glTF exporter defaults to cubic spline interpolation, which can overshoot between keyframes, causing limbs to bend past their targets momentarily.
4. **Missing action assignment**: The animation must be in an active action or properly stashed in NLA strips. "Stashed" actions with overlapping frame ranges confuse the exporter.

**How to avoid:**
- Set `export_nla_strips=False` (or uncheck "Group by NLA Track") when calling the glTF export operator.
- Force all bone rotation modes to quaternion (`bone.rotation_mode = 'QUATERNION'`) before keyframing.
- Use LINEAR interpolation for keyframes instead of the default BEZIER to avoid cubic spline overshoot in the GLB. Set this in the Graph Editor or programmatically via `keyframe.interpolation = 'LINEAR'`.
- After export, validate the GLB by loading it in a glTF viewer (e.g., the Khronos glTF viewer, or three.js) to confirm animations play correctly.
- For transforms on objects parented to bones: apply all transforms (`Ctrl+A`) before export, as Blender accounts for parent-relative transforms that are not exported to glTF.

**Warning signs:**
- GLB file size is suspiciously small (may be missing animation data).
- Export takes more than a few seconds for a single animation (suggests NLA complexity issues).
- Animation plays in Blender but not in external viewers.

**Phase to address:**
Phase 1 (Foundation) -- establish a validated export function early and test it with a simple rotating cube animation before adding complexity.

---

### Pitfall 7: Edit-Mode vs. Pose-Mode Bone Access Crashes Blender

**What goes wrong:**
Blender crashes (hard crash, not just an error) when you store a reference to an EditBone or its head/tail vectors, switch out of Edit Mode, and then access those stored references. Similarly, accessing `pose.bones` while in Edit Mode gives stale or incorrect data. Matrix calculations return different data depending on which mode you are in.

**Why it happens:**
Blender uses completely separate data structures for edit-mode bones (`bpy.context.object.data.edit_bones`) and pose-mode bones (`bpy.context.object.pose.bones`). EditBone data only exists while in Edit Mode -- when you leave Edit Mode, those Python objects become dangling pointers to freed memory. This is a fundamental aspect of Blender's architecture, not a bug.

**How to avoid:**
- Structure code into clearly separated phases: (1) Edit Mode phase -- create bones, set hierarchy, set rest positions; (2) switch to Pose Mode; (3) Pose Mode phase -- set keyframes, apply constraints. Never mix them.
- After calling `bpy.ops.object.mode_set(mode='EDIT')`, do ALL edit-mode work, then switch to `'POSE'` or `'OBJECT'` mode. Do not switch back and forth.
- Never store EditBone references in variables that persist across mode changes. Re-query bones after each mode switch.
- Use `armature.bones` (read-only, available in all modes) for queries that do not need edit or pose data.

**Warning signs:**
- Hard crashes (Blender closes entirely) during script execution.
- Code that stores bone references in a dictionary and uses them later after mode switches.
- Subtle data corruption: bone positions appear slightly wrong because data was read in the wrong mode.

**Phase to address:**
Phase 1 (Foundation) -- skeleton creation code must be structured with strict mode discipline from the beginning.

---

### Pitfall 8: LLM-Generated Keyframes Produce Biomechanically Impossible Motion

**What goes wrong:**
When using an LLM as the fallback tier to generate joint angles/keyframes from text descriptions, the output frequently contains biomechanically impossible poses (knees bending backward, shoulders rotating 360 degrees, torso folding in half), unrealistic timing (all joint movements happening simultaneously instead of sequentially), and missing secondary motion (no hip shift during a squat, no shoulder blade movement during a pushup).

**Why it happens:**
LLMs do not have a physical model of the human body. They generate plausible-sounding numbers but have no concept of joint limits, kinematic chains, or the physics of movement. Research confirms that "the modality gap between natural language descriptions and humanoid motions" makes it fundamentally challenging to produce production-quality animation from text. Current LLM-to-animation techniques are limited to "short individual animation clips that can be difficult to refine to production quality."

**How to avoid:**
- Implement hard joint-angle limits for every bone (e.g., elbow: 0-150 degrees, knee: 0-140 degrees). Clamp all LLM-generated values to these ranges.
- Use a template-based approach instead of free-form generation: define the kinematic pattern for each exercise (e.g., squat = hip flexion + knee flexion + ankle dorsiflexion, phased over time) and have the LLM only fill in specific angle values within the template.
- Validate every generated pose against a biomechanical constraint checker before keyframing. Reject and re-generate if constraints are violated.
- Add secondary motion procedurally (e.g., compute hip shift from knee angle, compute spine compensation from shoulder movement) rather than asking the LLM for it.

**Warning signs:**
- Joints exceeding natural range of motion in the output.
- All keyframes changing simultaneously rather than showing sequential joint activation.
- The animation "looks like a robot" -- no weight shift, no momentum, no secondary motion.

**Phase to address:**
Phase 3 (LLM Fallback) -- must ship with biomechanical constraints, not as a later improvement.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Hardcoding bone names per BVH source | Quick prototype with one source | Breaks when adding new sources, mapping table scattered across code | Never in production; use a mapping config file from day one |
| Skipping MediaPipe z-filtering | Faster pipeline, less code | Jittery/impossible poses in output that require manual fixing | Never -- filtering is 5 lines of code and prevents garbage output |
| Using `bpy.ops` instead of data API | More familiar, matches Blender tutorials | Context errors in headless mode, fragile, slow | Only for operations with no data API equivalent (e.g., glTF export) |
| Not validating GLB output | Saves development time | Silently shipping broken files, only discovered when user views them | Never -- add a validation step that at minimum checks file size and animation track count |
| Single-frame loop test | "It loops" if first and last frame match | Velocity discontinuities cause visible popping even when positions match | Never -- always verify derivative continuity at the loop point |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Tavily search for BVH/video sources | Expecting Tavily to find direct download links to BVH files | Tavily returns web page URLs and text snippets. You need to extract URLs from results, then use a separate HTTP client to download files. Many BVH repositories require navigating multiple pages to reach downloads. |
| Mixamo animations | Attempting to automate Mixamo downloads via API | Mixamo has no public API. Adobe's license requires downloads be performed by a human. Do not build pipeline automation around Mixamo -- use it only as manually-curated seed data. |
| MediaPipe video processing | Processing video at full resolution/framerate | Downsample to 720p and 30fps before MediaPipe processing. Higher resolution does not improve landmark accuracy but dramatically increases processing time. |
| BVH import in Blender | Using default import settings for all BVH files | Different BVH sources require different axis settings ("Forward", "Up"), scale factors, and frame rate adjustments. Store per-source import presets. |
| glTF export from Blender | Exporting with default settings | Must explicitly set: `export_format='GLB'`, `export_animations=True`, `export_nla_strips=False`, `export_force_sampling=True`, and verify `export_animation_mode` is correct for your setup. |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Processing full-length exercise videos through MediaPipe | Pipeline takes 10+ minutes per exercise; memory usage spikes | Trim videos to 1-2 complete reps (3-10 seconds). Extract representative cycle, not entire video. | Videos longer than 30 seconds |
| Baking every frame for GLB export | Export takes hours; GLB file is 50MB+ for a simple exercise | Export only keyframes at natural transition points (10-20 per cycle). Use linear interpolation to let the viewer fill in between frames. | More than ~200 keyframes per animation |
| Running Blender process per exercise without cleanup | Memory leaks from orphan data-blocks; Blender slows down or crashes after 5-10 exercises | Purge all data between runs, or spawn a fresh Blender subprocess per exercise. | After processing ~5 exercises in a single Blender session |
| Downloading and parsing all BVH files before filtering | Network timeout; massive disk usage from irrelevant motion data | Query Tavily for exercise-specific terms first, filter results by relevance, download only top candidates. | Databases with 1000+ BVH files |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Executing downloaded BVH/FBX files without validation | BVH is plain text (low risk), but FBX files could be malformed and trigger parser bugs | Parse BVH with a sandboxed parser that checks structure before passing to Blender. For FBX, rely on Blender's built-in importer which has hardened parsing. |
| Tavily API key hardcoded in source | API key exposure in version control | Use environment variables or a `.env` file, never commit keys. Add `.env` to `.gitignore`. |
| Running downloaded Python scripts from motion capture sites | Arbitrary code execution | Never `exec()` or `import` downloaded code. Only process data files (BVH, FBX, video). |
| Scraping sites without respecting robots.txt or rate limits | IP bans, legal issues, pipeline breaks in production | Use Tavily as the search layer (it handles compliance). For direct downloads, add rate limiting and check Terms of Service. |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| No progress feedback during pipeline execution | User thinks tool is frozen (pipeline can take 30-120 seconds) | Print stage-by-stage progress: "Searching... Downloading... Extracting poses... Building skeleton... Exporting GLB..." |
| Silent fallback between data tiers | User does not know if they got BVH-quality or LLM-generated-quality output | Print which data tier was used: "Source: BVH from CMU database" vs "Source: Generated from biomechanical description (lower quality)" |
| Exporting a broken GLB without validation | User opens file in viewer and sees nothing or broken geometry | Validate before saving: check animation track exists, duration > 0, bone count > 0. Fail loudly if validation fails. |
| Exercise name not found, silent empty output | User gets an empty or default-pose GLB with no explanation | Fail with a clear error: "Could not find motion data for 'bulgarian split squat'. Supported exercises: squat, pushup, deadlift, bench press, overhead press." |

## "Looks Done But Isn't" Checklist

- [ ] **GLB export:** Often missing animation data entirely -- verify by loading in an external viewer (not just Blender) and confirming the animation plays
- [ ] **Loop continuity:** First and last frames may match in position but have different velocities -- verify by playing the loop 3+ times and watching for a "pop" at the seam
- [ ] **Bone orientations:** Character may appear correct in Blender but rotated 90 degrees in Y-up viewers (three.js, web browsers) -- verify in a glTF viewer
- [ ] **MediaPipe extraction:** Poses may look correct in 2D overlay but have broken depth -- verify by rotating the 3D view to a side angle
- [ ] **Armature hierarchy:** All bones may exist but parent-child relationships may be wrong -- verify by moving the root bone and confirming all children follow
- [ ] **Animation timing:** Keyframes may be at correct positions but wrong frame numbers -- verify the animation duration matches expected exercise timing (1-3 seconds per rep)
- [ ] **Scale:** Character may be microscopic or enormous in the GLB -- verify scale is reasonable (roughly 1.7 units tall for a human in glTF's meter-based coordinate system)

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Operator context failures | LOW | Wrap in `temp_override()`, or replace with data API calls. Mechanical fix. |
| MediaPipe depth noise | MEDIUM | Add filtering pipeline stage. Requires re-processing all MediaPipe extractions but does not change architecture. |
| Coordinate system mismatch | MEDIUM | Identify which transform is wrong, add correction matrix at the conversion boundary. May need to re-export all existing GLBs. |
| BVH skeleton mismatch | HIGH | Requires building a retargeting system with per-source bone maps. Fundamental pipeline component, not a quick fix. |
| Data naming collisions | LOW | Add scene-cleanup function at pipeline start. One-time fix. |
| Broken GLB export | MEDIUM | Systematic debugging: check NLA settings, rotation modes, interpolation types, parent transforms. Multiple potential causes. |
| EditBone crash | LOW | Restructure code to respect mode boundaries. Mechanical refactor. |
| LLM impossible motion | HIGH | Requires building a biomechanical constraint system. Significant code addition that touches the core animation generation path. |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Operator context failures | Phase 1: Foundation | All bpy operations work in `--background` mode |
| MediaPipe depth noise | Phase 2: Pose Extraction | Side-angle view of extracted skeleton shows plausible depth |
| Coordinate system mismatch | Phase 1: Foundation | Reference cube at known position exports to GLB at expected coordinates |
| BVH skeleton mismatch | Phase 2: Data Acquisition | BVH files from 3 different sources all animate the canonical skeleton correctly |
| Data naming collisions | Phase 1: Foundation | Pipeline produces correct output when run twice in sequence |
| Broken GLB export | Phase 1: Foundation | Simple animated armature exports and plays in Khronos glTF viewer |
| EditBone crash | Phase 1: Foundation | Skeleton creation + animation application runs without crash in headless mode |
| LLM impossible motion | Phase 3: LLM Fallback | All generated poses pass biomechanical constraint validation |
| Animation loop artifacts | Phase 2-3: All animation sources | Looped animation plays 10x without visible pop or velocity discontinuity |
| Mixamo licensing trap | Phase 2: Data Acquisition | No Mixamo automation exists in codebase; Mixamo data used only if manually downloaded |

## Sources

- [Blender Python API Gotchas (official)](https://docs.blender.org/api/current/info_gotcha.html) -- HIGH confidence
- [Blender Python API Best Practice (official)](https://docs.blender.org/api/current/info_best_practice.html) -- HIGH confidence
- [Blender Bones & Armatures Gotchas (official)](https://docs.blender.org/api/current/info_gotchas_armatures_and_bones.html) -- HIGH confidence
- [Accuracy Evaluation of 3D Pose Estimation with MediaPipe for Physical Exercises](https://www.degruyterbrill.com/document/doi/10.1515/cdbme-2023-1141/html) -- HIGH confidence (peer-reviewed)
- [MediaPipe 3D Pose Reconstruction with Stereo Camera Fusion](https://pmc.ncbi.nlm.nih.gov/articles/PMC11644880/) -- HIGH confidence (PMC)
- [MediaPipe Pose official documentation](https://github.com/google-ai-edge/mediapipe/blob/master/docs/solutions/pose.md) -- HIGH confidence
- [BVH format reference](https://research.cs.wisc.edu/graphics/Courses/cs-838-1999/Jeff/BVH.html) -- MEDIUM confidence (academic)
- [Blender BVH import documentation](https://docs.blender.org/manual/en/latest/addons/import_export/anim_bvh.html) -- HIGH confidence
- [glTF rotation stored as quaternions discussion](https://github.com/KhronosGroup/glTF/issues/1515) -- MEDIUM confidence (Khronos GitHub)
- [glTF Animation export issues](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1719) -- MEDIUM confidence
- [glTF cubic spline interpolation tutorial](https://github.com/KhronosGroup/glTF-Tutorials/blob/main/gltfTutorial/gltfTutorial_007_Animations.md) -- HIGH confidence (Khronos official)
- [LLM animation generation research](https://github.com/Whalefishin/LLM_animation) -- MEDIUM confidence
- [Generative AI for Character Animation survey](https://arxiv.org/html/2504.19056v1) -- MEDIUM confidence (preprint)
- [Mixamo FAQ - no public API](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html) -- HIGH confidence (Adobe official)
- [MediaPipe coordinate system integration issue](https://github.com/google/mediapipe/issues/3489) -- MEDIUM confidence
- [BlendArMocap - MediaPipe to Blender](https://github.com/cgtinker/BlendArMocap) -- MEDIUM confidence
- [Blender glTF export - NLA and animation issues](https://forum.babylonjs.com/t/blender-export-gltf-animations-issue/36838) -- MEDIUM confidence
- [Seamless loop animation for glTF (three.js forum)](https://discourse.threejs.org/t/advice-on-creating-seamless-animation-loops-in-blender-for-gltf-export/26174) -- MEDIUM confidence
- [CMU Motion Capture Database (BVH)](https://outworldz.com/Secondlife/Posts/CMU/) -- MEDIUM confidence
- [Bandai Namco 3000 free mocap moves](https://www.cgchannel.com/2022/05/download-3000-free-mocap-moves-from-bandai-namco-research/) -- HIGH confidence

---
*Pitfalls research for: Exercise-to-3D-Animation Pipeline*
*Researched: 2026-02-24*
