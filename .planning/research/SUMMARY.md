# Project Research Summary

**Project:** GLB Movement Generator (exercise-to-3D-animation pipeline)
**Domain:** Automated CLI tool — exercise name in, animated GLB file out
**Researched:** 2026-02-24
**Confidence:** MEDIUM-HIGH

## Executive Summary

This project is an automated CLI pipeline that converts an exercise name into a looping, rigged, GLB-format 3D animation. Experts building this type of tool universally use Blender as the 3D engine (via headless subprocess), and the main technical innovation here is a three-tier cascading data acquisition strategy: try real motion capture files (BVH/FBX) first, fall back to video pose extraction via MediaPipe, then fall back to LLM-generated keyframes from biomechanical text descriptions. No existing tool combines all three acquisition methods with fully automatic orchestration. The entire stack is anchored to Python 3.11 — this is a hard constraint imposed by the `bpy` (Blender-as-Python-module) package, and every other dependency must be validated against it before any environment setup.

The recommended architecture is a two-process design: a main Python process handles research (Tavily), motion acquisition (MediaPipe, LLM, BVH download), and orchestration, while a Blender subprocess handles all 3D operations (rigging, keyframe application, GLB export). The processes communicate via a well-defined JSON schema written to disk. This separation avoids the most common failure mode of this type of project — attempting to install complex packages (MediaPipe, OpenCV) into Blender's bundled Python, which reliably breaks. The build order dictated by architecture is: establish the Blender export pipeline first with hardcoded data, then add LLM generation (guaranteed output), then BVH acquisition (rotation-based, close to target format), then video extraction (hardest transformation: positions-to-rotations).

The top risk is scope management: the landmark-to-bone-rotation conversion from MediaPipe output is significantly harder than it appears (it requires solving an inverse kinematics problem, not a simple mapping), LLM-generated motion requires a biomechanical constraint system to avoid physically impossible poses, and BVH retargeting requires per-source bone name mapping tables. Phase 1 alone has seven critical pitfalls that must be addressed before any acquisition tier is implemented. The project is technically achievable for five core exercises at medium motion quality, but the gap between "it runs" and "the animation looks correct" is substantial and must be budgeted for in every phase.

---

## Key Findings

### Recommended Stack

The stack is straightforward once the Python 3.11 constraint is accepted. Install order matters: bpy first, then MediaPipe, then OpenCV. The `pip install bpy` path is preferred; if it fails on Windows, the fallback is `blender --background --python script.py` (identical API, slightly more complex orchestration). For 3D operations, use bpy 4.5.7 LTS — not 5.0.x, which has breaking API changes with no benefit for this pipeline. For rotation math, scipy's `spatial.transform.Rotation` class is the single correct tool: it handles quaternion/Euler/matrix conversions and is required for both MediaPipe landmark conversion and BVH parsing. Pin numpy below 2.0 due to an open bpy compatibility bug.

See [STACK.md](./STACK.md) for full version matrix and installation order.

**Core technologies:**
- **Python 3.11.x** — hard runtime requirement, imposed by bpy. Use 3.11.9 or latest patch. Non-negotiable.
- **bpy 4.5.7 LTS** — entire 3D pipeline (armature, keyframes, GLB export). LTS supported until July 2027.
- **mediapipe 0.10.32** — 33 3D body landmarks from RGB video for Tier 2 acquisition.
- **opencv-python 4.13.0.92** — video frame extraction; required by MediaPipe.
- **tavily-python 0.7.21** — web search for BVH files, exercise videos, biomechanical descriptions.
- **anthropic (latest)** — structured output keyframe generation for Tier 3; use Pydantic models for zero-parse-error JSON.
- **scipy >=1.11** — `Rotation` class for landmark-to-bone-rotation math. Essential.
- **numpy >=1.24,<2.0** — pinned below 2.0 for bpy compatibility.
- **pydantic >=2.0** — data validation between pipeline stages and for LLM structured output schemas.

### Expected Features

See [FEATURES.md](./FEATURES.md) for full feature prioritization matrix and competitor analysis.

**Must have (table stakes):**
- Single CLI command accepts exercise name, returns a GLB file path
- Tavily-powered web research finds BVH files, exercise videos, and biomechanical descriptions
- Tier 1: BVH/FBX acquisition and import from public mocap databases (CMU, Bandai Namco)
- BVH retargeting onto a consistent 26-bone project skeleton with T-pose alignment
- Static humanoid armature (reused across all exercises)
- Looping animation with frame 0 matching final frame (no "hiccup" at seam)
- GLB export with embedded animation track, timestamped to /exports
- At minimum one exercise working end-to-end (squat)

**Should have (differentiators):**
- Cascading fallback orchestration: Tier 1 (BVH) -> Tier 2 (video/MediaPipe) -> Tier 3 (LLM). This is THE feature that distinguishes this tool.
- Fully automatic pipeline with zero manual intervention
- Coverage for all five core exercises: squat, pushup, deadlift, bench press, overhead press
- Motion smoothing to reduce MediaPipe jitter
- Foot locking / ground contact prevention for squats and deadlifts
- User-visible tier reporting ("Source: BVH from CMU database")

**Defer (v2+):**
- Arbitrary exercise support beyond the five core exercises
- Animation quality scoring
- Low-poly mesh visual upgrade (stick figure is fine for v1)
- Batch processing
- Animation caching
- Photorealistic rendering, real-time viewer, multi-format export — explicit anti-features, do not build

### Architecture Approach

The project uses a two-process architecture with a well-defined JSON contract as the process boundary. The main Python process owns all research, motion acquisition, and orchestration. Blender runs as a headless subprocess and receives pre-processed keyframe data via a JSON temp file — it never touches Tavily, MediaPipe, or the LLM. Inside Blender, a 26-bone canonical humanoid armature is created or loaded, keyframe rotations are applied per-bone, and the scene is exported to GLB. All three acquisition tiers share a `KeyframeData` interface and a single normalizer layer, so the Blender subprocess never needs to know which tier produced the data.

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed data flow diagrams, file structure, and code patterns.

**Major components:**
1. **CLI Entry Point** (`main.py`) — parses exercise name, invokes orchestrator
2. **Orchestrator** (`pipeline/orchestrator.py`) — sequences stages, manages cascade fallback, handles errors
3. **Research Engine** (`research/`) — Tavily searches for BVH URLs, video URLs, biomechanical text
4. **Motion Acquisition Cascade** (`motion/`) — three tiers, each implementing `acquire(exercise_info) -> Optional[KeyframeData]`
5. **Keyframe Normalizer** (`motion/normalizer.py`) — converts any tier's raw output to the standard KeyframeData JSON schema
6. **Blender Subprocess** (`blender/`) — reads JSON, creates armature, applies keyframes, exports GLB; communicates via JSON files on disk, never imports external packages
7. **Export Manager** — timestamps and places output in /exports

### Critical Pitfalls

See [PITFALLS.md](./PITFALLS.md) for full details, recovery costs, and phase-to-pitfall mapping.

1. **bpy operator context failures in headless mode** — Blender operators (`bpy.ops`) require interactive UI context that does not exist when running `--background`. Prefer `bpy.data` API over `bpy.ops` everywhere possible; use `bpy.context.temp_override()` for unavoidable operators (e.g., GLB export). Test every script in `--background` mode from day one. Address in Phase 1.

2. **Coordinate system mismatch (MediaPipe, BVH, Blender, glTF)** — Each tool uses a different coordinate convention. MediaPipe is screen-space Y-down; Blender is Z-up right-handed; glTF is Y-up. Failing to convert correctly produces characters lying on their sides, mirrored limbs, or animations that look correct in Blender but broken in a web viewer. Define canonical transforms at each ingestion boundary as the very first utility written. Address in Phase 1.

3. **BVH skeleton mismatch and retargeting** — Every BVH source (CMU, Bandai Namco, SFU) uses different bone names, rest poses, and hierarchies. Direct import without retargeting produces garbage. Build a per-source bone name mapping dictionary and a retargeting layer that compensates for rest pose differences. This is not optional polish — it is a fundamental pipeline requirement. Address in Phase 3 (BVH acquisition).

4. **MediaPipe Z-depth is unreliable** — MediaPipe's depth estimate for the Z axis is a model inference, not a measurement. It produces jittery, physically implausible depth values especially for limbs pointing toward/away from the camera. Apply Savitzky-Golay or Butterworth filtering to all landmark coordinates before conversion. Accept that Tier 2 output needs post-processing, not direct bone assignment. Address in Phase 4.

5. **LLM-generated keyframes produce biomechanically impossible motion** — LLMs have no physical model of the body and will generate joint angles outside natural ranges, simultaneous multi-joint movement with no sequential activation, and missing secondary motion. Ship Tier 3 with hard joint-angle limits and a biomechanical constraint validator. Template-based prompting (fill in angles for known kinematic patterns) dramatically improves output quality. Address in Phase 3 (LLM generation).

6. **Blender data naming collisions corrupt the pipeline** — Running the pipeline twice produces `.001`-suffixed objects that break name-based lookups. Always clear the scene at pipeline start and capture Python references at creation time rather than looking up by string name later. Address in Phase 1.

7. **GLB export produces missing or broken animations** — Default Blender glTF export settings produce broken output. Required settings: `export_format='GLB'`, `export_animations=True`, `export_nla_strips=False`, `export_force_sampling=True`, all bone rotation modes set to QUATERNION, keyframe interpolation set to LINEAR. Validate every export in an external viewer (not Blender). Address in Phase 1.

---

## Implications for Roadmap

Based on research, the architecture dictates a clear dependency-ordered build sequence. The primary constraint is that nothing can be validated until there is a working end-to-end pipeline that produces a GLB. Therefore Phase 1 is entirely about establishing that pipeline with hardcoded inputs — before any acquisition tier is built.

### Phase 1: Foundation — Blender Pipeline and Hardcoded Export

**Rationale:** Seven of the eight critical pitfalls manifest in Phase 1. The Blender subprocess, coordinate system transforms, armature creation, mode discipline, naming collision handling, and GLB export must all be correct before any acquisition tier is built. If Phase 1 is skipped or abbreviated, every subsequent phase will produce garbage output with unclear failure causes.

**Delivers:** A working pipeline that takes a hardcoded JSON keyframe file and produces a validated, looping GLB. Demonstrates the complete output path. All pitfalls that affect the Blender subprocess are identified and solved.

**Addresses features:** Humanoid rig, GLB export with animation, animation looping, file output to /exports.

**Avoids pitfalls:** bpy operator context failures, coordinate system mismatch, Blender naming collisions, broken GLB export, Edit/Pose mode crashes.

**Research flag:** Standard patterns. Blender Python API is extensively documented. No additional research phase needed.

---

### Phase 2: Research Engine and Orchestration Skeleton

**Rationale:** The Tavily research layer and the orchestration skeleton (cascade fallback, unified tier interface) must exist before any acquisition tier is implemented. Building them here means each subsequent tier plugs into a working harness rather than being built in isolation.

**Delivers:** A working Tavily client that produces an `ExerciseInfo` object (BVH URLs, video URLs, biomechanical text). A stub orchestrator that calls tiers in sequence. The `KeyframeData` schema fully defined. The normalizer interface defined (implementations come per-tier). End-to-end test where "squat" flows from CLI through research to the Phase 1 Blender export (using LLM stub or hardcoded keyframes).

**Addresses features:** CLI exercise input, web research (Tavily), cascading fallback orchestration (skeleton).

**Avoids pitfalls:** Anti-pattern of hardcoded exercise-specific logic; research layer separated from acquisition layer from day one.

**Research flag:** Standard patterns. Tavily SDK is well-documented.

---

### Phase 3: Tier 3 — LLM Keyframe Generation

**Rationale:** LLM generation is the simplest acquisition tier because it requires no external data sources and provides guaranteed (if low-quality) output for any exercise. Building it second means the full pipeline can be exercised for all five target exercises before the harder tiers are built. This also validates the biomechanical constraint system early, when it is cheapest to fix.

**Delivers:** Full end-to-end pipeline for all five exercises using LLM-generated keyframes. Biomechanical constraint validator. Template-based LLM prompting with joint angle limits. Users can run `python main.py squat` and get a GLB.

**Uses from stack:** `anthropic` (structured outputs via Pydantic), `scipy.spatial.transform.Rotation` for keyframe interpolation.

**Implements:** Tier 3 LLM module, normalizer for LLM output, biomechanical constraint system, joint angle limit table (26 bones).

**Avoids pitfalls:** LLM impossible motion — the constraint system ships with this phase, not as a later addition.

**Research flag:** May need limited research on biomechanical joint angle ranges for the five exercises. Otherwise standard Claude structured output patterns.

---

### Phase 4: Tier 1 — BVH Acquisition and Retargeting

**Rationale:** BVH files are already in rotation-based format, making them the closest match to the internal KeyframeData schema. Retargeting is the hard problem here, but once the retargeting layer works for CMU and Bandai Namco sources, the pipeline quality jumps significantly above LLM-only output.

**Delivers:** Tier 1 BVH search (Tavily finds BVH URLs), download (httpx), parsing, and retargeting onto the canonical 26-bone skeleton. Per-source bone name mapping tables for CMU and Bandai Namco. Cascade updated: try BVH first, fall back to Tier 3.

**Uses from stack:** `bvhio` or Blender's built-in BVH importer, `httpx` for downloads, `scipy` for rotation math.

**Implements:** `motion/tier1_bvh.py`, bone name mapping config, retargeting module.

**Avoids pitfalls:** BVH skeleton mismatch — the retargeting system addresses this directly. Mixamo licensing trap — no Mixamo automation, only CMU/Bandai Namco.

**Research flag:** Needs research on BVH source axis conventions (CMU vs Bandai Namco vs SFU differ). Blender import settings vary per source. Consider a research-phase pass on bone mapping tables.

---

### Phase 5: Tier 2 — Video Pose Extraction (MediaPipe)

**Rationale:** Tier 2 is the hardest acquisition path because MediaPipe outputs world-space positions and skeletal animation requires relative bone rotations. This inverse kinematics conversion is the most complex engineering problem in the project. Building it last means the pipeline already works for all exercises via Tiers 1 and 3, so Tier 2 is a quality upgrade, not a blocker.

**Delivers:** Video download pipeline, MediaPipe landmark extraction (33 landmarks per frame), Savitzky-Golay/Butterworth filtering for Z-depth noise, landmark-to-bone-rotation conversion (IK-based), temporal smoothing. Full three-tier cascade: BVH -> Video -> LLM.

**Uses from stack:** `mediapipe 0.10.32`, `opencv-python 4.13.0.92`, `scipy` for filtering and rotation math.

**Implements:** `motion/tier2_video.py`, MediaPipe processing pipeline, IK-based rotation conversion.

**Avoids pitfalls:** MediaPipe Z-depth unreliability — filtering and biomechanical constraint enforcement are core, not afterthoughts. Coordinate system mismatch — MediaPipe screen-space to Blender Z-up conversion applied at ingestion.

**Research flag:** HIGH priority for research phase. The landmark-to-rotation conversion (positions to joint angles via IK) is not well-documented for this specific use case. Reference: `mediapipe-pose2bvh` GitHub project, DigiHuman reference architecture, Human Pose Estimation with IK optimization paper.

---

### Phase 6: Polish and Hardening

**Rationale:** Once all three tiers work, the remaining work is quality and reliability: smoother loops, better foot contact, output validation, and coverage verification across all five exercises.

**Delivers:** Loop continuity enforcement (velocity matching at seam, not just position), foot locking / IK-based ground contact prevention, per-tier quality reporting to user, GLB validation (animation track present, duration > 0, bone count > 0), coverage for all five exercises verified with external viewer.

**Addresses features:** Motion smoothing, foot locking, 5 core exercise coverage validation.

**Research flag:** Standard patterns. Loop continuity and foot locking are well-documented Blender techniques.

---

### Phase Ordering Rationale

- **Phase 1 before everything else:** No output means no validation. All pitfalls affecting Blender must be resolved before acquisition tiers are built.
- **Phase 2 before acquisition tiers:** Tavily research and the cascade interface must exist so each tier plugs into a working harness.
- **LLM (Phase 3) before BVH (Phase 4):** LLM produces guaranteed output with no external data dependencies. This lets the full pipeline run for all five exercises immediately, validating the constraint system before the harder retargeting work begins.
- **BVH (Phase 4) before Video (Phase 5):** BVH is already rotation-based and therefore much closer to the target schema than MediaPipe positions. Retargeting is hard; IK conversion is harder.
- **Polish (Phase 6) last:** Quality improvements only make sense once all three tiers produce at least plausible output.

### Research Flags

Phases needing deeper research during planning:
- **Phase 4 (BVH):** BVH axis conventions vary by source. CMU, Bandai Namco, and SFU all use different "Forward"/"Up" settings in Blender's BVH importer. Bone name mapping tables need exercise-specific validation. Recommend `/gsd:research-phase` before implementation.
- **Phase 5 (Video/MediaPipe):** The landmark-to-bone-rotation conversion is the hardest engineering problem in the project and is sparsely documented for this exact use case. The reference projects (mediapipe-pose2bvh, BlendArMocap, DigiHuman) use different approaches with different tradeoffs. Recommend `/gsd:research-phase` before implementation.

Phases with standard patterns (can skip research-phase):
- **Phase 1 (Foundation):** Blender Python API is exhaustively documented via official docs and the specific pitfalls are all catalogued.
- **Phase 2 (Research Engine):** Tavily SDK is well-documented. Cascade orchestration is a standard software pattern.
- **Phase 3 (LLM Keyframes):** Claude structured outputs + Pydantic is a standard pattern. Joint angle biomechanics for five exercises are well-documented in exercise science literature.
- **Phase 6 (Polish):** Loop continuity and foot locking are standard Blender animation techniques.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All packages verified on PyPI with Python 3.11 compatibility confirmed. bpy version constraint is from official PyPI metadata. numpy 2.x bug is a tracked Blender issue (#134550). |
| Features | MEDIUM | Component technologies are well-established individually. The cascading combination is novel — no reference implementation covers all three tiers together. Feature scope and priority are sound. |
| Architecture | MEDIUM-HIGH | Two-process architecture is verified by Blender official docs warning against the single-process approach. JSON contract pattern is demonstrated by multiple reference projects. Subprocess automation pattern is battle-tested. |
| Pitfalls | HIGH | Seven of eight pitfalls are sourced from official Blender documentation or peer-reviewed research. MediaPipe Z-depth unreliability is confirmed by two independent academic studies. bpy operator context failures are documented in official Blender Python API gotchas. |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **IK-based landmark-to-rotation conversion:** How to reliably convert MediaPipe world-space 3D positions to relative joint rotations remains the least-documented part of the pipeline. Research confirms it is feasible but does not agree on the best approach (analytical IK vs. vector math vs. optimization). Flag for research phase before Phase 5 implementation begins.

- **BVH source coverage for exercise-specific clips:** General motion capture databases (CMU, Bandai Namco) contain athletic and everyday movements but may not have clips labeled "squat" or "pushup" by name. Tavily must be tested early to confirm it can find exercise-specific BVH URLs; if not, the Tier 1 hit rate may be low for several exercises, increasing reliance on Tiers 2 and 3.

- **Windows-specific bpy installation:** STACK.md documents that `pip install bpy` may fail on Windows. Since the development environment is Windows 11, this needs to be validated in Phase 1. If it fails, the Blender CLI subprocess path becomes mandatory, which slightly changes the development workflow but not the architecture.

- **Tavily exercise query quality:** The quality of Tavily search results for BVH file URLs and biomechanical descriptions for niche exercises is unknown until tested. Cache search results from Phase 2 onward to avoid repeated API calls during development.

---

## Sources

### Primary (HIGH confidence)
- [bpy on PyPI](https://pypi.org/project/bpy/) — Python 3.11 version constraint confirmed
- [Blender 4.5 LTS](https://www.blender.org/download/lts/4-5/) — LTS support timeline
- [Blender Python API Gotchas (official)](https://docs.blender.org/api/current/info_gotcha.html) — operator context failures, EditBone/PoseBone mode discipline
- [Blender Python API - Export Scene Operators](https://docs.blender.org/api/current/bpy.ops.export_scene.html) — GLB export parameters
- [Blender Manual - glTF 2.0 Export](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html) — export settings and animation options
- [MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python) — 33 landmarks, Python 3.9-3.12 support
- [SciPy Rotation class](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.transform.Rotation.html) — quaternion/Euler/matrix conversions
- [Accuracy Evaluation of 3D Pose Estimation with MediaPipe](https://www.degruyterbrill.com/document/doi/10.1515/cdbme-2023-1141/html) — Z-depth reliability (peer-reviewed)
- [MediaPipe 3D Pose Reconstruction](https://pmc.ncbi.nlm.nih.gov/articles/PMC11644880/) — depth accuracy limitations (PMC)
- [Mixamo FAQ - no public API](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html) — confirms no pipeline automation is possible
- [CMU Motion Capture Database](https://mocap.cs.cmu.edu/) — 2,605 trials, BVH available
- [Bandai Namco Research Motion Dataset](https://github.com/BandaiNamcoResearchInc/Bandai-Namco-Research-Motiondataset) — 3,000+ BVH files, CC BY-NC-ND
- [Anthropic Structured Outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) — schema-guaranteed JSON for keyframe generation

### Secondary (MEDIUM confidence)
- [DigiHuman](https://github.com/Danial-Kord/DigiHuman) — MediaPipe-to-3D-animation reference architecture
- [MediaPipe Pose2BVH](https://github.com/tejaswigowda/mediapipe-pose2bvh) — feasibility of landmark-to-BVH conversion demonstrated
- [BlendArMocap](https://github.com/cgtinker/BlendArMocap) — MediaPipe-to-Blender integration approach
- [Diffeomorphic BVH Retargeter](https://github.com/Diffeomorphic/retarget-bvh) — BVH retargeting challenges documented
- [FreeMotion: MoCap-Free Human Motion Synthesis](https://arxiv.org/html/2406.10740v2) — LLM-based motion generation feasibility
- [Three.js Forum: GLB Loop Best Practices](https://discourse.threejs.org/t/advice-on-creating-seamless-animation-loops-in-blender-for-gltf-export/26174) — frame 0/1 issue and baking requirements
- [Blender glTF export NLA issues](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1719) — NLA strip export behavior documented
- [bpy numpy version bug #134550](https://projects.blender.org/blender/blender/issues/134550) — reason for numpy <2.0 pin

---
*Research completed: 2026-02-24*
*Ready for roadmap: yes*
