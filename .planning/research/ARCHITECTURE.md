# Architecture Research

**Domain:** Automated exercise-to-3D-animation pipeline (CLI tool)
**Researched:** 2026-02-24
**Confidence:** MEDIUM-HIGH

## Standard Architecture

### System Overview

```
                          USER INPUT
                              |
                        "squat" (CLI)
                              |
                              v
  +---------------------------------------------------------+
  |                    ORCHESTRATOR (Python)                 |
  |  Manages pipeline stages, error handling, fallback      |
  |  logic, and data flow between components                |
  +---------------------------------------------------------+
        |                     |                     |
        v                     v                     v
  +------------+    +------------------+    +-------------+
  | RESEARCH   |    | MOTION           |    | 3D ENGINE   |
  | ENGINE     |    | ACQUISITION      |    | (Blender)   |
  | (Tavily)   |    | (Cascade)        |    |             |
  +------------+    +------------------+    +-------------+
        |                     |                     |
        v                     v                     v
  Biomechanical         Motion Data            Rigged Model
  descriptions          (keyframes)            + Animation
  + source URLs         in standard              + GLB
                        internal format          Export
                              |
              +---------------+---------------+
              |               |               |
              v               v               v
        +---------+    +-----------+    +-----------+
        | Tier 1  |    | Tier 2    |    | Tier 3    |
        | BVH     |    | Video/    |    | LLM       |
        | Search  |    | MediaPipe |    | Keyframe  |
        | & Parse |    | Extract   |    | Generator |
        +---------+    +-----------+    +-----------+
```

### The Two-Process Architecture (Critical Decision)

The pipeline MUST use a **two-process architecture**:

1. **Main Python Process** -- Runs the orchestrator, Tavily search, MediaPipe extraction, LLM calls, and all non-Blender logic. Uses standard Python (`pip install` packages).
2. **Blender Subprocess** -- Runs headless Blender (`blender --background --python script.py -- args`) for all 3D operations: rigging, BVH import, keyframe application, mesh creation, and GLB export.

**Why not just run everything inside Blender?** Blender bundles its own Python interpreter. Installing MediaPipe, Tavily, OpenCV, and LLM client libraries into Blender's Python is fragile and version-constrained. Separating concerns means the main process uses a standard Python environment while Blender handles only what it does best: 3D operations.

**Why not use `bpy` as a pip module?** While Blender can theoretically be built as a Python module, it has threading limitations, context-dependent operator requirements, and installation complexity. The subprocess approach is battle-tested for automation pipelines and provides clean process isolation. (Source: [Blender Python API - Advanced](https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html))

**Data exchange format:** JSON files on disk. The main process writes a standardized keyframe JSON file; the Blender subprocess reads it, builds the scene, and writes the GLB. Simple, debuggable, and decoupled.

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| **CLI Entry Point** | Parse exercise name, validate input, invoke orchestrator | `argparse` or `click` |
| **Orchestrator** | Sequence pipeline stages, manage cascade fallback, error handling | Pure Python module |
| **Research Engine** | Search web for biomechanical data, find BVH/video sources | Tavily API client |
| **Motion Acquisition: Tier 1 (BVH Search)** | Download and parse existing BVH/FBX animation files | Tavily search + HTTP download + `bvhtoolbox` or custom parser |
| **Motion Acquisition: Tier 2 (Video Extraction)** | Download video/GIF, extract pose keyframes via MediaPipe | `mediapipe`, `opencv-python`, video download |
| **Motion Acquisition: Tier 3 (LLM Generation)** | Generate keyframes from biomechanical text descriptions | LLM API (Claude/OpenAI), structured output |
| **Keyframe Normalizer** | Convert any tier's output into a single standardized internal format | Pure Python -- data transformation |
| **Blender Pipeline** | Create armature, apply keyframes, attach mesh, export GLB | Blender headless subprocess, `bpy` scripts |
| **Export Manager** | Handle output naming, timestamping, file placement | Pure Python file I/O |

## Recommended Project Structure

```
glb-movement-generator/
|-- main.py                     # CLI entry point
|-- pipeline/
|   |-- __init__.py
|   |-- orchestrator.py         # Pipeline sequencing and cascade logic
|   |-- config.py               # API keys, paths, settings
|   |-- models.py               # Shared data models (KeyframeData, ExerciseInfo)
|-- research/
|   |-- __init__.py
|   |-- tavily_client.py        # Tavily search wrapper
|   |-- exercise_knowledge.py   # Built-in exercise descriptions (fallback)
|   |-- source_finder.py        # Find BVH files, videos, descriptions online
|-- motion/
|   |-- __init__.py
|   |-- tier1_bvh.py            # BVH file search, download, parse
|   |-- tier2_video.py          # Video download + MediaPipe extraction
|   |-- tier3_llm.py            # LLM-based keyframe generation
|   |-- normalizer.py           # Convert any tier output to standard format
|   |-- keyframe_schema.py      # Internal keyframe JSON schema definition
|-- blender/
|   |-- build_scene.py          # Main Blender script (run via subprocess)
|   |-- armature.py             # Humanoid armature creation (bpy)
|   |-- mesh.py                 # Stick figure / low-poly mesh generation (bpy)
|   |-- animation.py            # Apply keyframes to armature (bpy)
|   |-- exporter.py             # GLB export with animation settings (bpy)
|-- exports/                    # Output directory for .glb files
|-- templates/
|   |-- humanoid_base.blend     # Optional: pre-built base armature file
|-- tests/
|   |-- test_normalizer.py
|   |-- test_tier1.py
|   |-- test_tier2.py
|   |-- test_tier3.py
|   |-- test_blender_pipeline.py
```

### Structure Rationale

- **`pipeline/`:** Orchestration logic is separate from acquisition logic. The orchestrator does not know how motion data is acquired -- it just calls tiers in order until one succeeds.
- **`research/`:** Web search and knowledge retrieval isolated from motion processing. This layer answers "what does this exercise look like?" while `motion/` answers "give me animation data for it."
- **`motion/`:** Each tier is a separate module with the same interface (`def acquire(exercise_info) -> KeyframeData | None`). The normalizer ensures all tiers produce identical output format regardless of source.
- **`blender/`:** Everything in this folder runs ONLY inside Blender's Python environment. These scripts are invoked via `subprocess.run(["blender", "--background", "--python", "blender/build_scene.py", "--", json_path])`. They never import Tavily, MediaPipe, or other external packages.
- **`templates/`:** Optional pre-built `.blend` file with a humanoid armature. Faster than generating from scratch every time, and ensures consistent bone naming.

## Architectural Patterns

### Pattern 1: Cascade Fallback with Unified Interface

**What:** Each motion acquisition tier implements the same interface. The orchestrator tries Tier 1, falls back to Tier 2, then Tier 3. Each returns the same data structure or `None`.

**When to use:** Always -- this is the core acquisition strategy.

**Trade-offs:** Simple to reason about and test. Adding new tiers is easy. Downside is that cascade order is hardcoded (but exercise-dependent priority could be added later).

**Example:**
```python
# motion/tier1_bvh.py, tier2_video.py, tier3_llm.py all implement:
from dataclasses import dataclass
from typing import Optional, List

@dataclass
class KeyframeData:
    """Standardized keyframe output from any tier."""
    joint_rotations: dict[str, List[dict]]  # bone_name -> [{frame, quat_wxyz}]
    joint_positions: dict[str, List[dict]]   # bone_name -> [{frame, xyz}] (root only)
    fps: float
    frame_count: int
    source_tier: str  # "bvh", "video", "llm"
    source_url: Optional[str]
    confidence: float  # 0.0-1.0

class MotionTier:
    def acquire(self, exercise_info: dict) -> Optional[KeyframeData]:
        """Return keyframe data or None if this tier cannot fulfill."""
        raise NotImplementedError

# orchestrator.py
def acquire_motion(exercise_info: dict) -> KeyframeData:
    tiers = [Tier1BVH(), Tier2Video(), Tier3LLM()]
    for tier in tiers:
        result = tier.acquire(exercise_info)
        if result is not None:
            return result
    raise RuntimeError(f"All tiers failed for: {exercise_info['name']}")
```

### Pattern 2: Subprocess Bridge with JSON Contract

**What:** The main Python process communicates with Blender via JSON files. The main process writes a JSON file containing keyframe data and configuration; the Blender subprocess reads it and produces a GLB file.

**When to use:** For all Blender operations. Never import bpy in the main process.

**Trade-offs:** Clean separation, easy debugging (inspect the JSON), no dependency conflicts. Cost is subprocess startup time (~1-3 seconds for Blender), but this is acceptable for a CLI tool that runs per-exercise.

**Example:**
```python
# In orchestrator.py (main process)
import subprocess, json, tempfile

def render_to_glb(keyframe_data: KeyframeData, output_path: str):
    # Write keyframe data to temp JSON
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(keyframe_data.to_dict(), f)
        json_path = f.name

    # Invoke Blender headless
    result = subprocess.run([
        "blender", "--background", "--python",
        "blender/build_scene.py", "--",
        "--input", json_path,
        "--output", output_path,
    ], capture_output=True, text=True, timeout=120)

    if result.returncode != 0:
        raise RuntimeError(f"Blender failed: {result.stderr}")
```

```python
# In blender/build_scene.py (runs inside Blender)
import bpy, sys, json, argparse

def main():
    # Parse args after "--"
    argv = sys.argv[sys.argv.index("--") + 1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    # Load keyframe data
    with open(args.input) as f:
        data = json.load(f)

    # Build scene
    create_armature(data)
    apply_keyframes(data)
    attach_mesh()
    export_glb(args.output)

if __name__ == "__main__":
    main()
```

### Pattern 3: Standardized Bone Naming Convention

**What:** Define a fixed set of bone names that the entire pipeline uses. All tiers must map their output to these names. The Blender armature uses these exact names.

**When to use:** Critical for the normalizer and Blender armature to agree on bone identity.

**Trade-offs:** Constrains flexibility but eliminates the entire class of "bone name mismatch" bugs that plague retargeting.

**Recommended bone set (26 bones, sufficient for exercise visualization):**
```
root/hips
  spine
    spine1 (chest)
      neck
        head
      shoulder_l
        upper_arm_l
          forearm_l
            hand_l
      shoulder_r
        upper_arm_r
          forearm_r
            hand_r
  upper_leg_l
    lower_leg_l
      foot_l
        toe_l
  upper_leg_r
    lower_leg_r
      foot_r
        toe_r
```

This maps cleanly to: CMU BVH bones, MediaPipe 33 landmarks (subset), and anatomical joint descriptions an LLM would produce.

## Data Flow

### Primary Pipeline Flow

```
[CLI Input: "squat"]
        |
        v
[Orchestrator]
        |
        +---> [Research Engine]
        |         |
        |         v
        |     Tavily search: "squat biomechanics joint angles"
        |     Tavily search: "squat BVH motion capture file download"
        |     Tavily search: "squat exercise video tutorial"
        |         |
        |         v
        |     ExerciseInfo {
        |       name: "squat",
        |       description: "...",
        |       bvh_urls: [...],
        |       video_urls: [...],
        |       biomechanics: "..."
        |     }
        |
        +---> [Motion Acquisition Cascade]
        |         |
        |         +---> Tier 1: Try BVH URLs
        |         |       Download BVH -> Parse -> Normalize
        |         |       Success? Return KeyframeData
        |         |
        |         +---> Tier 2: Try Video URLs (if Tier 1 failed)
        |         |       Download video -> MediaPipe extract
        |         |       -> 33 landmarks per frame
        |         |       -> Map to bone rotations via IK
        |         |       -> Normalize
        |         |
        |         +---> Tier 3: LLM Generation (if Tier 2 failed)
        |                 Send biomechanics text to LLM
        |                 -> Structured output: joint angles per keyframe
        |                 -> Interpolate between keyframes
        |                 -> Normalize
        |
        +---> [Keyframe Normalizer]
        |         |
        |         v
        |     KeyframeData (standardized JSON) written to temp file
        |
        +---> [Blender Subprocess]
                  |
                  v
              Read JSON keyframe data
                  |
                  v
              Create/load humanoid armature (26 bones)
                  |
                  v
              Apply joint rotations as keyframes per bone
                  |
                  v
              Generate stick figure mesh (cylinders + spheres)
              or low-poly mesh, parent to armature
                  |
                  v
              Set animation to loop (action extrapolation)
                  |
                  v
              Export GLB with embedded animation
                  |
                  v
              [exports/squat_20260224_143022.glb]
```

### Internal Keyframe JSON Schema (the contract between processes)

```json
{
  "exercise": "squat",
  "fps": 30,
  "frame_count": 60,
  "source_tier": "bvh",
  "source_url": "https://example.com/squat.bvh",
  "confidence": 0.9,
  "bones": {
    "hips": {
      "rotations": [
        {"frame": 0, "quaternion": [1.0, 0.0, 0.0, 0.0]},
        {"frame": 15, "quaternion": [0.98, 0.17, 0.0, 0.0]},
        {"frame": 30, "quaternion": [0.93, 0.36, 0.0, 0.0]},
        {"frame": 45, "quaternion": [0.98, 0.17, 0.0, 0.0]},
        {"frame": 60, "quaternion": [1.0, 0.0, 0.0, 0.0]}
      ],
      "positions": [
        {"frame": 0, "xyz": [0.0, 0.0, 1.0]},
        {"frame": 30, "xyz": [0.0, 0.0, 0.6]},
        {"frame": 60, "xyz": [0.0, 0.0, 1.0]}
      ]
    },
    "upper_leg_l": {
      "rotations": [
        {"frame": 0, "quaternion": [1.0, 0.0, 0.0, 0.0]},
        {"frame": 30, "quaternion": [0.7, 0.7, 0.0, 0.0]},
        {"frame": 60, "quaternion": [1.0, 0.0, 0.0, 0.0]}
      ]
    }
  }
}
```

**Only the root bone (hips) has position keyframes.** All other bones use rotation-only keyframes relative to their parent, which is how skeletal animation works in Blender and glTF. This matches how BVH files work (root translation + all joint rotations) and simplifies the normalizer.

### Key Data Flows

1. **Research -> Acquisition:** ExerciseInfo (exercise name, descriptions, URLs) flows from the research engine to the motion acquisition cascade. This is the "what to look for" data.
2. **Acquisition -> Normalizer:** Raw tier-specific data (BVH joint hierarchy, MediaPipe landmarks, LLM JSON) flows into the normalizer which produces standardized KeyframeData.
3. **Normalizer -> Blender:** KeyframeData serialized as JSON on disk. Clean boundary -- main process writes, Blender reads.
4. **Blender -> Disk:** GLB file written to exports directory. Blender subprocess exits. Main process verifies file exists and reports success.

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 1-5 exercises | Single sequential pipeline, hardcoded exercise hints, manual validation |
| 5-50 exercises | Add exercise knowledge base (JSON/YAML), parallel Tavily queries, cache BVH files |
| 50-500 exercises | Pre-built motion library cache, batch processing mode, quality scoring |
| 500+ exercises | Database of cached motions, motion similarity search, motion blending |

### Scaling Priorities

1. **First bottleneck: Motion acquisition quality.** The cascade tiers will have varying success rates. Tier 1 (BVH search) will only work for common exercises with publicly available mocap data. Tier 3 (LLM) will produce the lowest quality. Building a local cache of validated motion data is the first scaling investment.
2. **Second bottleneck: Pipeline reliability.** Tavily searches may return irrelevant results, BVH files may have incompatible skeletons, videos may be poor quality. Robust error handling and fallback at each stage matters more than performance.
3. **Third bottleneck: Blender startup time.** Each invocation starts Blender fresh (~1-3s). For batch processing, consider a persistent Blender process or pre-loaded .blend templates.

## Anti-Patterns

### Anti-Pattern 1: Running Everything Inside Blender's Python

**What people do:** Try to install Tavily, MediaPipe, and all other packages into Blender's bundled Python environment.
**Why it's wrong:** Blender bundles a specific Python version with limited package compatibility. Installing complex packages (especially those with C extensions like MediaPipe/OpenCV) into Blender's Python frequently breaks. Version conflicts, missing system libraries, and Blender upgrades destroying the environment.
**Do this instead:** Two-process architecture. Main process with standard Python for research and motion acquisition. Blender subprocess for 3D operations only.

### Anti-Pattern 2: Direct BVH-to-GLB Without Normalization

**What people do:** Import a BVH file directly into Blender and export as GLB, assuming the bone hierarchy will "just work."
**Why it's wrong:** BVH files use wildly different bone naming conventions (CMU uses "LeftUpLeg", Mixamo uses "mixamorig:LeftUpLeg", etc.), different rest poses (T-pose vs A-pose), different scale, and different coordinate systems. Importing raw BVH and exporting produces unusable or incorrectly posed animations.
**Do this instead:** Always normalize to the project's standard bone naming and rest pose via the Keyframe Normalizer before sending to Blender. The Blender pipeline should only ever receive data in the project's own schema.

### Anti-Pattern 3: Treating MediaPipe Landmarks as Joint Rotations

**What people do:** Take MediaPipe's 33 3D landmark positions and directly use them as bone positions for animation.
**Why it's wrong:** MediaPipe outputs world-space 3D positions, not joint rotations. Skeletal animation requires rotations relative to parent bones. Naive position-based approaches produce limbs that stretch, compress, and detach. The conversion from landmark positions to joint rotations requires inverse kinematics.
**Do this instead:** Use the MediaPipe landmark positions to compute joint angles via vector math (angle between bone vectors), then convert those angles to quaternion rotations for each bone in the hierarchy. Alternatively, use a simple IK solver to compute the rotation chain that places the end effectors at the MediaPipe positions.

### Anti-Pattern 4: Monolithic Blender Script

**What people do:** Put all logic (search, download, parse, rig, animate, export) in one massive Blender Python script.
**Why it's wrong:** Untestable, unreliable, impossible to debug. If the Tavily search fails inside Blender, you lose the entire pipeline state. You cannot unit test individual components.
**Do this instead:** Blender scripts receive pre-processed data and only handle 3D operations. All acquisition and transformation logic lives in testable Python modules outside Blender.

### Anti-Pattern 5: Hardcoding Exercise-Specific Logic

**What people do:** Write `if exercise == "squat": ...` branches throughout the code.
**Why it's wrong:** Does not scale. Every new exercise requires touching multiple files.
**Do this instead:** Data-driven approach. Exercise metadata (joint involvement, range of motion hints, search terms) lives in a configuration file. The pipeline logic is exercise-agnostic.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| **Tavily API** | HTTP client via `tavily-python` package, called from main process | Rate limits apply. Cache search results. Use `search_depth="advanced"` for better biomechanics results. |
| **LLM API** (Claude/OpenAI) | HTTP client via official SDK, called from main process (Tier 3) | Use structured output / JSON mode to get reliable keyframe data. Provide bone hierarchy schema in system prompt. |
| **MediaPipe** | Python library, called from main process (Tier 2) | Requires `mediapipe` + `opencv-python`. Processes video frame by frame. 33 landmarks with 3D coordinates per frame. |
| **Blender** | Subprocess via `subprocess.run()`, invoked by orchestrator | Must be installed and on PATH. Use `--background` flag. Pass data via JSON files and `--` argument separator. |
| **CMU Mocap Database** | HTTP download of BVH files | Free for research/personal use. ~2500 motions available. BVH format needs normalization. (Source: [CMU Mocap](https://mocap.cs.cmu.edu/)) |
| **Bandai Namco Mocap** | HTTP download of BVH files | 3000+ free motions, CC BY-NC-ND license. (Source: [CG Channel](https://www.cgchannel.com/2022/05/download-3000-free-mocap-moves-from-bandai-namco-research/)) |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Orchestrator <-> Research Engine | Function call (same process) | Returns `ExerciseInfo` dataclass |
| Orchestrator <-> Motion Tiers | Function call (same process) | Each tier returns `Optional[KeyframeData]` |
| Motion Tiers <-> Normalizer | Function call (same process) | Tier-specific raw data in, standardized `KeyframeData` out |
| Main Process <-> Blender | JSON file on disk + subprocess | **This is the critical boundary.** Clean contract. No shared memory. |
| Blender Scripts <-> Each Other | Python imports within Blender | `build_scene.py` imports `armature.py`, `mesh.py`, `animation.py`, `exporter.py` |

## Build Order (Dependency-Driven)

The architecture dictates this build sequence because each layer depends on the one below it:

### Phase 1: Foundation (no external dependencies)
1. **Internal keyframe schema** -- Define `KeyframeData` and the JSON contract. Everything depends on this.
2. **Blender armature creation** -- Programmatic humanoid skeleton with the standard 26-bone hierarchy.
3. **Blender keyframe application** -- Read the JSON schema, apply rotations to bones.
4. **Blender GLB export** -- Export with embedded animation.
5. **End-to-end test with hardcoded data** -- Write a fake JSON keyframe file by hand, feed it to Blender, get a GLB.

### Phase 2: Tier 3 (LLM Generation -- simplest acquisition tier)
6. **LLM keyframe generator** -- Send exercise description + bone schema to LLM, get structured keyframes back.
7. **Normalizer for LLM output** -- Validate and clean LLM output into `KeyframeData`.
8. **Full pipeline test** -- Exercise name -> LLM -> JSON -> Blender -> GLB.

### Phase 3: Tier 1 (BVH Search & Parse)
9. **Tavily integration** -- Search for BVH files and biomechanical descriptions.
10. **BVH parser/normalizer** -- Parse BVH, map bone names to standard schema, extract rotations.
11. **Cascade logic** -- Try Tier 1 first, fall back to Tier 3.

### Phase 4: Tier 2 (Video/MediaPipe Extraction)
12. **Video download pipeline** -- Find and download exercise videos/GIFs.
13. **MediaPipe landmark extraction** -- Process video frames, extract 33 landmarks.
14. **Landmark-to-rotation conversion** -- Convert 3D positions to joint angle rotations (the hardest engineering problem in the project).
15. **Full three-tier cascade** -- All tiers integrated with proper fallback.

### Phase 5: Polish
16. **Mesh generation** -- Stick figure or low-poly body attached to armature.
17. **Loop smoothing** -- Ensure animations loop cleanly (first frame == last frame, easing).
18. **Quality validation** -- Automated checks that GLB is valid, animation plays correctly.

**Why this order:**
- Phase 1 must come first because it establishes the data contract and the output pipeline. You cannot validate anything without being able to produce a GLB.
- Phase 2 (LLM) before Phase 3 (BVH) because LLM generation requires zero external data sources and provides guaranteed output (even if low quality). This lets you test the full pipeline immediately.
- Phase 3 (BVH) before Phase 4 (Video) because BVH files are already in a rotation-based format close to the target schema. Video extraction requires solving inverse kinematics, which is significantly harder.
- Phase 4 (Video/MediaPipe) last because it has the most complex data transformation (3D positions -> joint rotations) and depends on having a solid normalizer and Blender pipeline to validate against.

## Sources

- [Blender Python API - Export Operators](https://docs.blender.org/api/current/bpy.ops.export_scene.html) -- HIGH confidence, official docs
- [Blender Python API - Armatures & Bones Gotchas](https://docs.blender.org/api/current/info_gotchas_armatures_and_bones.html) -- HIGH confidence, official docs
- [Blender Python API - Advanced (bpy as module)](https://docs.blender.org/api/current/info_advanced_blender_as_bpy.html) -- HIGH confidence, official docs
- [Blender Manual - BVH Import/Export](https://docs.blender.org/manual/en/latest/addons/import_export/anim_bvh.html) -- HIGH confidence, official docs
- [Blender Manual - glTF 2.0 Export](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html) -- HIGH confidence, official docs
- [Blender CLI Automation Guide](https://renderday.com/blog/mastering-the-blender-cli) -- MEDIUM confidence, third-party tutorial
- [MediaPipe Pose Landmark Detection](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) -- HIGH confidence, official Google docs
- [MediaPipe Pose2BVH](https://github.com/tejaswigowda/mediapipe-pose2bvh) -- MEDIUM confidence, community project, demonstrates feasibility
- [LLM Animation Generation (NeurIPS 2023)](https://github.com/Whalefishin/LLM_animation) -- MEDIUM confidence, research paper, shows LLMs can produce animation but with limitations on complex skeletons
- [Tavily Python SDK](https://github.com/tavily-ai/tavily-python) -- HIGH confidence, official SDK
- [CMU Motion Capture Database](https://mocap.cs.cmu.edu/) -- HIGH confidence, well-known academic resource
- [Bandai Namco Free Mocap](https://www.cgchannel.com/2022/05/download-3000-free-mocap-moves-from-bandai-namco-research/) -- MEDIUM confidence, third-party reporting
- [Diffeomorphic BVH Retargeter](https://github.com/Diffeomorphic/retarget-bvh) -- MEDIUM confidence, demonstrates BVH retargeting approach and challenges
- [FBX-to-GLB Pipeline Example](https://github.com/bingeboy/fbx-blender-glb-coverter) -- MEDIUM confidence, demonstrates subprocess automation pattern
- [Building Skeleton Hierarchy in Blender with Python](https://adammadej.com/posts/202505-skeletonhierarchy_blender/) -- MEDIUM confidence, recent tutorial
- [Human Pose Estimation Optimization with Humanoid Model](https://www.mdpi.com/2076-3417/13/4/2700) -- MEDIUM confidence, academic paper on MediaPipe + IK optimization

---
*Architecture research for: GLB Movement Generator -- exercise-to-3D-animation pipeline*
*Researched: 2026-02-24*
