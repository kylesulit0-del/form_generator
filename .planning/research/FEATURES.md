# Feature Research

**Domain:** Exercise-to-3D-Animation Pipeline (CLI automation tool)
**Researched:** 2026-02-24
**Confidence:** MEDIUM (established component technologies, novel combination)

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist. Missing these = pipeline feels broken or useless.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Single-command exercise input | Core value prop: "input exercise name, get file." Any friction here kills the tool. | LOW | CLI argument parsing, exercise name normalization. Trivial but must feel seamless. |
| Web research for exercise data | The tool promises to research movements online. Without this, it is just a static animation library. | MEDIUM | Tavily API for searching biomechanical descriptions, video URLs, and open-source BVH/FBX file links. Must parse and rank results intelligently. |
| BVH/FBX file acquisition and import | Best-case data path. If open-source mocap files exist for an exercise, the tool must find and use them. | MEDIUM | CMU MoCap Database (2605 trials, BVH available), Bandai Namco (3000+ BVH files), mocapdata.com (4197 free files). Import via bpy.ops.import_anim.bvh(). Challenge: exercise-specific clips are sparse in general mocap databases. |
| Humanoid rig with skeleton | Every animation needs a target skeleton. Without a rig, there is nothing to animate. | MEDIUM | Use Blender Rigify metarig or a custom minimal armature (spine, arms, legs, head). Stick figure or low-poly mesh. Must be consistent across all exports. |
| Animation applied to rig | Keyframe data must actually drive the skeleton. This is the core technical integration. | HIGH | BVH retargeting onto the project's skeleton is non-trivial when bone structures differ. Rest pose mismatches corrupt animations. Need reference T-pose alignment. |
| GLB export with embedded animation | The only output format. If this does not work, there is no product. | MEDIUM | bpy.ops.export_scene.gltf() with export_animations=True. Must bake constraints/IK before export since GLB does not support them natively. |
| Looping animation | Exercises are repetitive movements. A non-looping animation looks broken in any viewer. | MEDIUM | Frame 0 must match final frame pose. Blender timeline starts at frame 1 by default (common bug source). Must handle interpolation at loop boundary to avoid the "hiccup" artifact. |
| Timestamped file output to /exports | Basic file management. Users expect organized output. | LOW | pathlib, datetime formatting. Trivial. |
| Works for core exercises (squat, pushup, deadlift, bench press, overhead press) | The PROJECT.md promises 3-5 exercises. Delivering fewer makes it a demo, not a tool. | HIGH | Each exercise has distinct biomechanics. The cascading data strategy must produce reasonable results for all five. This is where most development time goes. |

### Differentiators (Competitive Advantage)

Features that set the product apart from existing tools like Muscle & Motion, Gym Animations, DeepMotion, or manual Blender workflows. Not required, but valuable.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Cascading data strategy (3-tier fallback) | No single data source covers all exercises. The fallback chain (BVH files -> video pose extraction -> LLM keyframe generation) ensures coverage where competitors require manual work or expensive mocap. This is THE differentiator. | HIGH | Tier 1: Search for and download BVH/FBX. Tier 2: Find exercise video, run MediaPipe pose extraction (33 3D landmarks), convert to keyframes. Tier 3: Use biomechanical text descriptions with LLM to generate joint angle keyframes. Each tier needs its own validation and quality gate. |
| Fully automatic pipeline (zero manual intervention) | Competitors like Cascadeur, DeepMotion, Blender require manual steps. Gym Animations sells pre-made libraries. This tool takes a name and produces a file. True automation is rare in this space. | HIGH | Orchestration layer must handle failures gracefully, try next tier, validate output quality. Error recovery and retry logic are critical. |
| Video pose extraction via MediaPipe | Converts freely available exercise videos into usable motion data without expensive mocap hardware or paid services. DeepMotion charges for this capability. | HIGH | MediaPipe Pose provides 33 3D landmarks from RGB video. Must convert 2D/3D landmarks to bone rotations (not trivial -- landmark positions != joint angles). Temporal smoothing needed. Quality varies with video angle and occlusion. |
| LLM-generated keyframes from text | Novel fallback when no visual data exists. Leverages biomechanical text descriptions to produce motion. Research papers (FreeMotion, Motion-Agent) show this is feasible but cutting-edge. | HIGH | LLM must translate natural language biomechanics ("hips hinge back, knees bend to 90 degrees, torso stays upright") into numeric joint rotations per keyframe. Accuracy will be approximate. Good enough for reference visualization, not for biomechanical research. |
| Intelligent exercise research | The tool understands exercise biomechanics by researching online, not just matching names to a static database. Can adapt to variations (e.g., "sumo squat" vs "front squat"). | MEDIUM | Tavily search + LLM extraction of movement phases, joint angles, muscle engagement. Quality depends on search result quality and LLM interpretation. |
| Extensibility to new exercises without code changes | Adding a new exercise should only require running the tool with a new name, not modifying source code. The research + cascade approach enables this naturally. | MEDIUM | This falls out of the cascading architecture if designed correctly. The tool does not hardcode exercise-specific logic; it researches and generates dynamically. |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem good but create problems for this project's scope and timeline.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Photorealistic rendering / high-poly mesh | "It should look professional" | Massive scope increase (texturing, materials, lighting, UV mapping). Distracts from motion accuracy which is the actual value. Muscle & Motion has 1200+ exercises with professional art -- you cannot compete on visuals. | Stick figure or minimal low-poly mesh. Clean, functional, readable. Focus budget on motion quality. |
| Real-time 3D viewer / web frontend | "I want to preview before exporting" | Requires a separate rendering stack (Three.js, WebGL), server infrastructure, UI/UX design. The GLB format is universally viewable in browsers, OS file viewers, and tools like https://gltf-viewer.donmccurdy.com/. | Export GLB and let users open it in any standard viewer. Print the file path and a suggested viewer URL. |
| Rep counting / fitness tracker integration | "Since it knows exercises, it could count reps" | Completely different product (real-time video analysis vs. offline animation generation). MediaPipe can do this, but it is a separate application with different architecture. | Stay focused: this tool generates reference animations, not real-time analysis. |
| Custom exercise creation UI | "Let users define their own exercises" | Requires a pose editor, keyframe timeline, constraint system. Essentially building Cascadeur or Blender's animation tools. | Users input exercise names as text. The research + LLM pipeline handles novel exercises. If truly custom, users should use Blender directly. |
| Mixamo integration for auto-rigging | "Mixamo has great auto-rigging" | Mixamo requires uploading meshes to Adobe's servers, has licensing constraints for automated pipelines, and API access is limited. Adds external dependency and potential breakage. | Use Blender's built-in Rigify or a custom minimal armature created programmatically. Full local control, no external service dependency. |
| Multi-format export (FBX, USDZ, OBJ) | "Support more formats" | Each format has its own quirks, animation support varies, testing matrix explodes. GLB is the universal standard for animated 3D on the web. | GLB only. It works in browsers, Unity, Unreal, Blender, and every major 3D viewer. If users need FBX, they can convert from GLB. |
| Muscle visualization / anatomy overlay | "Show which muscles are engaged" | Requires anatomical mesh data, muscle attachment points, activation mapping. This is what Muscle & Motion (subscription product with years of development) does. | Out of scope. The tool shows movement mechanics via skeleton animation, not anatomical detail. |
| Batch processing / exercise library generation | "Generate all exercises at once" | Tempting but premature. Pipeline reliability must be proven per-exercise first. Batch mode hides failures and makes debugging hard. | Build single-exercise pipeline first. Batch is a trivial wrapper to add later once quality is validated. |

## Feature Dependencies

```
[Web Research (Tavily)]
    |
    v
[Data Acquisition Strategy Router]
    |
    +---> [Tier 1: BVH/FBX Download & Import]
    |         |
    |         v
    |     [BVH Retargeting to Project Skeleton] ----+
    |                                                |
    +---> [Tier 2: Video Pose Extraction]            |
    |         |                                      |
    |         v                                      |
    |     [MediaPipe Landmark Detection]             |
    |         |                                      |
    |         v                                      |
    |     [Landmark-to-Rotation Conversion] ---------+
    |                                                |
    +---> [Tier 3: LLM Keyframe Generation]          |
              |                                      |
              v                                      |
          [Text-to-Joint-Angles via LLM] ------------+
                                                     |
                                                     v
                                            [Humanoid Rig (Armature)]
                                                     |
                                                     v
                                            [Animation Application]
                                                     |
                                                     v
                                            [Loop Optimization]
                                                     |
                                                     v
                                            [GLB Export]
                                                     |
                                                     v
                                            [File Output to /exports]
```

### Dependency Notes

- **All data tiers require Web Research:** Tavily search is the entry point that determines which tier to use and finds the actual data sources (BVH URLs, video URLs, or biomechanical descriptions).
- **Humanoid Rig is a shared dependency:** All three data tiers feed into the same skeleton. The rig must exist before any animation can be applied. Build it first.
- **BVH Retargeting requires skeleton mapping:** The project's armature will not match source BVH bone names or rest poses. A mapping/retargeting layer is mandatory, not optional.
- **Landmark-to-Rotation Conversion is the hardest sub-problem in Tier 2:** MediaPipe gives 3D positions, but Blender armatures need bone rotations. This inverse kinematics step is where most video-to-animation projects fail or produce jittery results.
- **Loop Optimization depends on having animation data:** Cannot loop-optimize before animation exists. Must handle all three tiers' output formats.
- **GLB Export requires baked animation:** Constraints, IK solvers, and drivers must be baked to keyframes before export. GLB does not support procedural animation features.

## MVP Definition

### Launch With (v1)

Minimum viable product -- what is needed to validate the concept works end-to-end.

- [ ] **CLI that accepts exercise name** -- Single entry point, validates input, returns file path
- [ ] **Tavily-based web research** -- Searches for BVH files, exercise videos, and biomechanical descriptions for the given exercise
- [ ] **Tier 1: BVH/FBX acquisition and import** -- Downloads and imports open-source motion capture files when available
- [ ] **BVH retargeting onto project skeleton** -- Maps source BVH bone structure to the project's humanoid armature with T-pose alignment
- [ ] **Static humanoid rig** -- A single reusable armature (Rigify metarig or custom) that all animations target
- [ ] **Animation loop closure** -- First and last frames align for seamless cycling
- [ ] **GLB export pipeline** -- Bake animation, export to GLB with embedded animation track, save to /exports with timestamp
- [ ] **Works for at least one exercise** -- Prove the full pipeline with squat (most likely to have BVH data available)

### Add After Validation (v1.x)

Features to add once the core pipeline works for at least one exercise via Tier 1.

- [ ] **Tier 2: Video pose extraction** -- Trigger: when exercises lack BVH data. MediaPipe landmark detection from video, conversion to bone rotations, temporal smoothing.
- [ ] **Tier 3: LLM keyframe generation** -- Trigger: when no video or BVH data exists. LLM translates biomechanical text to joint angle keyframes.
- [ ] **Cascading fallback orchestration** -- Automatic tier selection: try Tier 1, fall back to Tier 2, fall back to Tier 3. Quality validation at each stage.
- [ ] **Coverage for all 5 core exercises** -- Squat, pushup, deadlift, bench press, overhead press all producing acceptable output.
- [ ] **Motion smoothing** -- Reduce jitter from pose estimation, smooth interpolation between keyframes.
- [ ] **Foot locking / ground contact** -- Prevent foot sliding artifacts, especially critical for squats and deadlifts. Apply IK-based foot pinning during ground contact phases.

### Future Consideration (v2+)

Features to defer until product-market fit is established.

- [ ] **Arbitrary exercise support** -- Extend beyond the 5 core exercises to handle any named exercise
- [ ] **Animation quality scoring** -- Automated evaluation of output quality (joint angle plausibility, movement smoothness, loop quality)
- [ ] **Low-poly mesh (visual upgrade)** -- Replace stick figure with a simple humanoid mesh for better visual communication
- [ ] **Batch processing** -- Process multiple exercises in a single run
- [ ] **Animation caching** -- Cache successful results to avoid re-research and re-generation for known exercises
- [ ] **Multiple camera angles in output** -- Export multiple GLBs with different default camera positions

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| CLI exercise input | HIGH | LOW | P1 |
| Web research (Tavily) | HIGH | MEDIUM | P1 |
| Humanoid rig / armature | HIGH | MEDIUM | P1 |
| Tier 1: BVH acquisition + import | HIGH | MEDIUM | P1 |
| BVH retargeting | HIGH | HIGH | P1 |
| GLB export with animation | HIGH | MEDIUM | P1 |
| Animation looping | HIGH | MEDIUM | P1 |
| Tier 2: Video pose extraction | HIGH | HIGH | P2 |
| Tier 3: LLM keyframe generation | MEDIUM | HIGH | P2 |
| Cascading fallback orchestration | HIGH | MEDIUM | P2 |
| Motion smoothing | MEDIUM | MEDIUM | P2 |
| Foot locking / IK correction | MEDIUM | HIGH | P2 |
| 5 core exercise coverage | HIGH | HIGH | P2 |
| Arbitrary exercise support | MEDIUM | LOW (incremental) | P3 |
| Animation quality scoring | LOW | HIGH | P3 |
| Low-poly mesh upgrade | LOW | MEDIUM | P3 |
| Batch processing | LOW | LOW | P3 |
| Animation caching | MEDIUM | MEDIUM | P3 |

**Priority key:**
- P1: Must have for launch -- proves the pipeline works end-to-end
- P2: Should have -- completes the cascading strategy and delivers the full 5-exercise promise
- P3: Nice to have -- polish and scale

## Competitor Feature Analysis

| Feature | Muscle & Motion | Gym Animations | DeepMotion | Cascadeur | **Our Approach** |
|---------|----------------|----------------|------------|-----------|-----------------|
| Exercise coverage | 1200+ exercises | 7000+ animations | Any video input | Any keyframe input | 5 core exercises (v1), extensible |
| Visual quality | Professional 3D with muscle overlay | Realistic 3D renders | Video-quality retarget | Professional keyframe | Stick figure / low-poly (functional) |
| Automation level | Manual app usage | Pre-made library purchase | Upload video, some manual steps | Manual keyframing with AI assist | Fully automatic from exercise name |
| Input method | Browse exercise library | Purchase animation pack | Upload video file | Manual pose + AI correction | Text (exercise name) |
| Output format | Video/in-app only | Video files | FBX, BVH, GLB, MP4 | FBX, COLLADA, GLB | GLB only |
| Pricing | Subscription ($9.99+/mo) | $297-$997 per pack | Freemium, paid tiers | Free (basic), paid tiers | Free / open-source CLI tool |
| Motion accuracy | High (expert-authored) | High (studio-produced) | Medium-High (AI + correction) | High (physics-validated) | Medium (automated, varies by tier) |
| Looping | Pre-built loops | Pre-built loops | Manual setup | Manual setup | Automatic loop closure |
| Research capability | None (static library) | None (static library) | None | None | Built-in web research |

**Key insight:** No existing tool combines automatic web research with dynamic motion generation from an exercise name. Muscle & Motion and Gym Animations have vastly superior visual quality but are closed, paid libraries. DeepMotion and Cascadeur require manual input. Our tool trades visual polish for full automation -- a fundamentally different value proposition.

## Sources

- [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) -- 2605 trials, BVH available via community conversion (HIGH confidence)
- [Bandai Namco Research Motion Dataset](https://github.com/BandaiNamcoResearchInc/Bandai-Namco-Research-Motiondataset) -- 3000+ BVH files, CC BY-NC-ND license (HIGH confidence)
- [mocapdata.com](https://motioncapturedata.com/) -- 4197 free motion data files in BVH (MEDIUM confidence)
- [MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) -- 33 3D landmarks from RGB video (HIGH confidence)
- [Blender glTF Export API](https://docs.blender.org/api/current/bpy.ops.export_scene.html) -- bpy.ops.export_scene.gltf() (HIGH confidence)
- [DeepMotion Animate 3D](https://www.deepmotion.com/animate-3d) -- Video-to-animation with foot locking, physics, GLB export (HIGH confidence)
- [DeepMotion SayMotion API](https://www.deepmotion.com/saymotion-api) -- Text-to-3D animation, 400K+ motion training data (HIGH confidence)
- [Cascadeur](https://cascadeur.com) -- Physics-based keyframe animation, AutoPosing, AutoPhysics (HIGH confidence)
- [Muscle & Motion](https://www.muscleandmotion.com/) -- 1200+ exercises with 3D anatomical visualization (HIGH confidence)
- [Gym Animations](https://gym-animations.com/) -- 7000+ commercial fitness animation library (MEDIUM confidence)
- [Blender Rigify](https://docs.blender.org/manual/en/2.81/addons/rigging/rigify.html) -- Auto-rigging addon with Python API (HIGH confidence)
- [Three.js Forum: GLB Loop Best Practices](https://discourse.threejs.org/t/advice-on-creating-seamless-animation-loops-in-blender-for-gltf-export/26174) -- Frame 0/1 issue, baking requirements (MEDIUM confidence)
- [FreeMotion: MoCap-Free Human Motion Synthesis](https://arxiv.org/html/2406.10740v2) -- LLM-based motion generation research (MEDIUM confidence)
- [video2bvh](https://github.com/KevinLTT/video2bvh) -- Video to BVH conversion pipeline (MEDIUM confidence)
- [Tavily API Documentation](https://docs.tavily.com/) -- Web search and research API for Python (HIGH confidence)

---
*Feature research for: Exercise-to-3D-Animation Pipeline*
*Researched: 2026-02-24*
