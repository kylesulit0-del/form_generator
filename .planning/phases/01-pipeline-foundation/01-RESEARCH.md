# Phase 1: Pipeline Foundation - Research

**Researched:** 2026-02-24
**Domain:** Blender Python scripting, glTF/GLB export, CLI architecture, humanoid armature design
**Confidence:** HIGH

<user_constraints>

## User Constraints (from CONTEXT.md)

### Locked Decisions

- **Humanoid figure**: Geometric mannequin style -- simple shapes (capsules/boxes) for limbs, no face or textures. Basic fingers included -- 5 fingers per hand with 1 joint each, allowing grip visualization for barbell exercises in later phases. Single flat color across the whole body (neutral gray/tone). Realistic adult proportions (~1.75m equivalent).
- **Starter exercise**: Squat is the first hardcoded exercise -- tests spine, hip, knee, and ankle joints. Phase marker keyframes (~5-8 keyframes): standing, descent midpoint, bottom, ascent midpoint -- not just key poses, enough control points for a natural curve. Full body posing -- arms positioned naturally (e.g., forward for balance), not left in T-pose. Parallel squat depth -- thighs parallel to ground, moderate joint angles.
- **Animation parameters**: ~3-4 seconds per rep cycle -- realistic controlled squat tempo. Single rep loop -- one squat cycle that repeats seamlessly. 30 FPS -- standard for web/game GLB content. Linear interpolation -- constant speed throughout, no easing at top/bottom.
- **CLI and output**: Invocation: `npx glb-gen squat` -- package-style CLI with exercise name as positional arg. Step-by-step console progress: "Loading keyframes... Building rig... Exporting GLB... Done!" with timing per step. Output naming: `squat_2026-02-24_143022.glb` -- exercise name + timestamp, unique and sortable. Output location: `/exports` folder. Error handling: clear actionable errors -- e.g., "Blender not found. Install from blender.org and ensure it's on PATH".

### Claude's Discretion

- Exact bone hierarchy and naming convention
- Blender Python script structure
- Keyframe JSON schema shape
- GLB validation approach
- Exact mannequin geometry dimensions per body segment

### Deferred Ideas (OUT OF SCOPE)

None -- discussion stayed within phase scope

</user_constraints>

<phase_requirements>

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PIPE-01 | User can run a single CLI command with an exercise name and receive a GLB file | Node.js CLI via npx with `bin` field in package.json, spawning Python which invokes Blender headless |
| PIPE-02 | Tool uses a consistent humanoid armature (stick figure or low-poly) across all exports | Blender Python armature creation API with defined bone hierarchy and geometric mesh primitives |
| PIPE-03 | Exported GLB file contains embedded animation playable in standard viewers | Blender glTF exporter with `export_format='GLB'`, `export_animations=True`, proper action setup |
| PIPE-04 | Output file is saved with timestamp to /exports directory | CLI generates timestamped filename pattern `{exercise}_{date}_{time}.glb` |
| PIPE-05 | Tool runs as a two-process architecture (main Python + Blender headless subprocess via JSON) | Python orchestrator writes JSON, invokes `blender -b --python script.py -- --json path`, Blender script reads JSON and exports |
| QUAL-01 | Exported animation loops seamlessly (first frame pose matches last frame pose) | Duplicate first-frame keyframes at last frame, start at frame 0, use linear interpolation |
| QUAL-03 | Coordinate systems handled correctly across Blender (Z-up) and glTF (Y-up) | Blender glTF exporter automatically converts Z-up to Y-up; author all content in Blender's Z-up space |

</phase_requirements>

## Summary

This phase builds an end-to-end pipeline: a Node.js CLI (`npx glb-gen squat`) that invokes a Python orchestrator, which in turn spawns Blender in headless mode to construct a geometric mannequin with a humanoid armature, apply hardcoded squat keyframes, and export a validated GLB file with embedded looping animation. The core technologies are Blender's Python API (`bpy`) for armature/mesh creation and keyframing, Blender's built-in glTF 2.0 exporter for GLB output, and Node.js `child_process` for process orchestration.

The critical technical challenges are: (1) correctly creating a humanoid bone hierarchy in Blender via script with proper parent-child relationships and rest pose, (2) building geometric mesh body parts and binding them to bones via vertex groups, (3) setting up keyframe animation with quaternion rotations that loop seamlessly, and (4) ensuring the glTF exporter produces a valid GLB with correct Y-up orientation. Each of these has well-documented patterns in the Blender Python API but requires careful attention to mode switching (Object/Edit/Pose) and naming conventions.

**Primary recommendation:** Use Blender 4.2 LTS (bundled Python 3.11) as the headless subprocess, with the Python orchestrator handling JSON I/O and validation outside Blender, and the Node.js CLI as a thin entry point that spawns Python via `child_process.spawn`.

## Standard Stack

### Core

| Library/Tool | Version | Purpose | Why Standard |
|-------------|---------|---------|--------------|
| Blender | 4.2 LTS | Headless 3D content creation and GLB export | LTS with support until July 2026; stable Python API; built-in glTF 2.0 exporter |
| Python | 3.11 | Main orchestrator process + Blender scripts | Bundled with Blender 4.2 LTS; required for bpy compatibility |
| Node.js | 18+ LTS | CLI entry point (`npx glb-gen`) | Runtime for npx/npm package distribution |
| bpy (Blender Python API) | 4.2 | Armature creation, mesh primitives, keyframing, export | Only way to script Blender programmatically |

### Supporting

| Library/Tool | Version | Purpose | When to Use |
|-------------|---------|---------|-------------|
| gltf-validator | 2.0.0-dev.3.x | Validate exported GLB files for spec compliance | Post-export validation step to catch issues before delivery |
| argparse (Python stdlib) | 3.11 | Parse CLI arguments in Python orchestrator | Parsing exercise name and options from Node.js |
| json (Python stdlib) | 3.11 | Serialize/deserialize keyframe data | Communication between Python orchestrator and Blender script |
| child_process (Node.js) | built-in | Spawn Python subprocess from Node.js CLI | Process orchestration in the CLI layer |
| mathutils (Blender) | 4.2 | Quaternion math, vector operations, matrix transforms | Bone rotation calculations within Blender scripts |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Blender headless | `pip install bpy` (standalone module) | bpy module may fail to install on Windows 11 (noted in STATE.md); headless Blender is more reliable and well-documented |
| Node.js CLI wrapper | Pure Python CLI (click/argparse) | User decision locked `npx glb-gen squat`; Node.js provides npx distribution |
| gltf-validator (npm) | Python-based glTF validation | Khronos official validator is the gold standard; npm package integrates naturally with Node.js CLI |
| Separate Python orchestrator | Node.js directly calling Blender | PIPE-05 requires "two-process architecture (main Python + Blender headless subprocess via JSON)" |

**Installation:**
```bash
npm init -y
npm install gltf-validator
```

Python dependencies are stdlib only (json, argparse, subprocess, sys, os, datetime). Blender 4.2 LTS must be installed separately and accessible on PATH or at a known location.

## Architecture Patterns

### Recommended Project Structure
```
glb-gen/
├── package.json           # npm package with bin entry, gltf-validator dep
├── bin/
│   └── glb-gen.js         # Node.js CLI entry point (thin wrapper)
├── src/
│   ├── pipeline.py        # Python orchestrator (main process)
│   ├── blender_script.py  # Blender Python script (runs inside Blender)
│   └── keyframes/
│       └── squat.json     # Hardcoded keyframe data
├── exports/               # Output directory for generated GLB files
└── lib/
    └── validate.js        # GLB validation using gltf-validator
```

### Pattern 1: Three-Layer Process Architecture
**What:** Node.js CLI (entry point) -> Python orchestrator (main process) -> Blender headless (worker subprocess)
**When to use:** Always -- this is the locked architecture from PIPE-05

The flow:
1. **Node.js CLI** (`bin/glb-gen.js`): Parses exercise name, spawns Python orchestrator via `child_process.spawn('python', ['src/pipeline.py', exerciseName])`, streams stdout for progress messages, runs GLB validation after completion
2. **Python Orchestrator** (`src/pipeline.py`): Loads keyframe JSON for the requested exercise, writes a temporary combined JSON file (keyframes + config), invokes Blender in headless mode, reports timing per step
3. **Blender Script** (`src/blender_script.py`): Reads JSON input via `--` argument separator, creates armature + mesh in Blender scene, applies keyframes, exports GLB

```
User runs: npx glb-gen squat
  |
  v
[Node.js CLI]  bin/glb-gen.js
  | spawn('python', ['src/pipeline.py', 'squat'])
  v
[Python Orchestrator]  src/pipeline.py
  | subprocess.run(['blender', '-b', '--python', 'blender_script.py', '--', '--json', '/tmp/keyframes.json'])
  v
[Blender Headless]  src/blender_script.py
  | bpy.ops.export_scene.gltf(filepath='exports/squat_2026-02-24_143022.glb', export_format='GLB')
  v
GLB file written to exports/
  |
  v
[Node.js CLI]  validates GLB with gltf-validator
  | reports success/failure
  v
Done!
```

### Pattern 2: Blender Mode Switching for Armature Construction
**What:** Blender requires specific modes for different operations -- Edit Mode for bone creation, Pose Mode for animation, Object Mode for export
**When to use:** Every time the Blender script runs

The mandatory sequence:
1. Create armature object in Object Mode
2. Switch to Edit Mode to create/configure bones (head, tail, parent, roll)
3. Switch to Object Mode to create mesh objects and set up vertex groups
4. Parent mesh objects to armature with Armature modifier
5. Switch to Pose Mode to set bone rotations and insert keyframes
6. Switch to Object Mode for GLB export

```python
# Critical: mode switching order
import bpy

# 1. Create armature
arm_data = bpy.data.armatures.new("Mannequin")
arm_obj = bpy.data.objects.new("Mannequin", arm_data)
bpy.context.collection.objects.link(arm_obj)
bpy.context.view_layer.objects.active = arm_obj

# 2. Edit mode -- create bones
bpy.ops.object.mode_set(mode='EDIT')
# ... create bones with edit_bones.new() ...
bpy.ops.object.mode_set(mode='OBJECT')

# 3. Object mode -- create meshes, vertex groups, armature modifiers
# ... create mesh primitives, assign vertex groups ...

# 4. Pose mode -- set keyframes
bpy.ops.object.mode_set(mode='POSE')
# ... set rotation_quaternion, keyframe_insert() ...
bpy.ops.object.mode_set(mode='OBJECT')

# 5. Export
bpy.ops.export_scene.gltf(filepath=output_path, export_format='GLB')
```

### Pattern 3: JSON-Driven Keyframe Schema
**What:** Keyframe data passed as JSON from orchestrator to Blender script
**When to use:** For all keyframe data input

Recommended schema shape (Claude's discretion):
```json
{
  "exercise": "squat",
  "fps": 30,
  "duration_seconds": 3.5,
  "loop": true,
  "keyframes": [
    {
      "frame": 0,
      "label": "standing",
      "bones": {
        "hips": { "rotation": [1.0, 0.0, 0.0, 0.0] },
        "spine": { "rotation": [1.0, 0.0, 0.0, 0.0] },
        "leftUpperLeg": { "rotation": [1.0, 0.0, 0.0, 0.0] },
        "leftLowerLeg": { "rotation": [1.0, 0.0, 0.0, 0.0] },
        "...": "..."
      }
    },
    {
      "frame": 26,
      "label": "descent_mid",
      "bones": { "...": "..." }
    }
  ]
}
```

Key design points:
- Rotations as quaternions `[w, x, y, z]` -- matches Blender's `rotation_quaternion` format and avoids gimbal lock
- Frame numbers pre-calculated from FPS and timing (e.g., frame 0 = 0s, frame 52 = 1.75s at 30fps for a 3.5s cycle)
- Last keyframe duplicates frame 0 values for seamless loop
- Bone names use camelCase matching EXT_skeleton_humanoid convention

### Pattern 4: Seamless Loop Animation
**What:** Ensure animation loops without visible jump
**When to use:** For all cyclic exercise animations

Technique:
1. Start keyframes at frame 0 (not frame 1)
2. Set the last keyframe at frame N (where N = fps * duration) with identical values to frame 0
3. Set the scene frame range: `scene.frame_start = 0`, `scene.frame_end = N`
4. Use linear interpolation on all keyframes -- the user locked "constant speed throughout, no easing"
5. In glTF export, the animation range maps directly to these frames

```python
# Set linear interpolation on all keyframes
for fcurve in arm_obj.animation_data.action.fcurves:
    for keyframe_point in fcurve.keyframe_points:
        keyframe_point.interpolation = 'LINEAR'
```

### Anti-Patterns to Avoid
- **Editing bones outside Edit Mode:** Attempting to create or modify bone structure in Object or Pose mode will silently fail or throw errors. Always switch to Edit Mode for structural changes.
- **Mismatched vertex group names:** Vertex group names on meshes MUST exactly match bone names (case-sensitive). A typo means that mesh part won't deform.
- **Using Euler rotations for bone animation:** Euler angles suffer from gimbal lock. Use quaternion rotation mode for all pose bones: `pose_bone.rotation_mode = 'QUATERNION'`.
- **Starting animation at frame 1:** Blender defaults to frame 1 but glTF playback expects frame 0 for proper loop alignment. Always start at frame 0.
- **Forgetting to set active object:** Many bpy.ops functions operate on `bpy.context.view_layer.objects.active`. Forgetting to set this causes "no active object" errors.
- **NLA strips interfering with export:** If `export_nla_strips=True` (default) and there are NLA strips, animations may export incorrectly. For simple single-action export, set `export_nla_strips_merged_animation_name` or use `export_nla_strips=False`.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| GLB file format writing | Custom binary GLB writer | `bpy.ops.export_scene.gltf(export_format='GLB')` | GLB binary format has complex buffer packing, accessor alignment, and JSON chunk formatting |
| Coordinate system conversion | Manual axis swapping matrices | Blender's glTF exporter (auto-converts Z-up to Y-up) | The exporter handles the full transform chain including animations, skins, and inverse bind matrices |
| Quaternion math | Manual quaternion multiplication/slerp | `mathutils.Quaternion` in Blender | Edge cases with normalization, interpolation near singularities |
| GLB validation | Custom binary parser checking magic bytes | `gltf-validator` npm package (Khronos official) | Validates JSON schema, buffer references, animation channels, skin data, and spec compliance |
| Mesh primitive geometry | Vertex-by-vertex mesh construction | `bpy.ops.mesh.primitive_cylinder_add()`, `primitive_cube_add()`, `primitive_uv_sphere_add()` | Handles normals, UVs, and topology correctly |
| Inverse bind matrices | Manual computation of rest-pose transforms | Blender's skinning system (computed at export) | Incorrect inverse bind matrices cause mesh explosion; Blender computes these automatically from rest pose |

**Key insight:** Blender's Python API and glTF exporter handle the hardest parts of this pipeline (mesh skinning, coordinate conversion, binary packing, animation sampling). The custom code should focus on defining WHAT to build (bone hierarchy, mesh shapes, keyframe values), not HOW to encode it into GLB.

## Common Pitfalls

### Pitfall 1: Blender Not on PATH (Windows)
**What goes wrong:** `subprocess.run(['blender', ...])` fails with "blender not found"
**Why it happens:** Blender's Windows installer does NOT add itself to PATH by default. Default install location is `C:\Program Files\Blender Foundation\Blender 4.2\blender.exe`
**How to avoid:** Check multiple locations in order: (1) `BLENDER_PATH` environment variable, (2) `blender` on PATH, (3) common Windows install paths, (4) fail with actionable error message
**Warning signs:** Works on developer machine but fails on fresh installs

### Pitfall 2: Mode Switching Errors in Blender Script
**What goes wrong:** `RuntimeError: Operator bpy.ops.armature.* requires editmode` or bones silently not created
**Why it happens:** Blender requires specific modes for different operations. Creating bones requires Edit Mode, setting keyframes requires Pose Mode, exporting requires Object Mode
**How to avoid:** Follow the strict mode sequence: Object -> Edit (bones) -> Object (meshes) -> Pose (keyframes) -> Object (export). Always explicitly set mode before each operation block.
**Warning signs:** Empty armature, missing bones, keyframes not recorded

### Pitfall 3: Animation Not Included in GLB Export
**What goes wrong:** GLB opens in viewer but no animation plays
**Why it happens:** Multiple causes: (1) no Action assigned to armature, (2) `export_animations=False`, (3) NLA strips configuration conflicts, (4) keyframes on wrong object
**How to avoid:** Ensure: action is assigned to `arm_obj.animation_data.action`, use `export_animations=True`, set `export_nla_strips=False` for simple single-action setup, verify fcurves exist before export
**Warning signs:** GLB file is much smaller than expected (no animation data)

### Pitfall 4: Mesh Doesn't Deform with Bones
**What goes wrong:** Mannequin body parts stay in rest pose while skeleton animates
**Why it happens:** Vertex groups not assigned, or group names don't match bone names, or Armature modifier not added
**How to avoid:** For each mesh part: (1) create vertex group with exact bone name, (2) assign ALL vertices to that group with weight 1.0, (3) add Armature modifier pointing to the armature object
**Warning signs:** Mesh objects visible but static, bones moving independently

### Pitfall 5: Quaternion vs Euler Confusion
**What goes wrong:** Bones rotate to wrong orientations or don't rotate at all
**Why it happens:** Default rotation mode for pose bones is 'QUATERNION' but keyframe data might be formatted as Euler, or `rotation_euler` is set but bone is in quaternion mode
**How to avoid:** Explicitly set `pose_bone.rotation_mode = 'QUATERNION'` for all bones. Use quaternion format `[w, x, y, z]` in keyframe JSON. Quaternion identity (no rotation) is `[1, 0, 0, 0]`.
**Warning signs:** Bones at 0 rotation when they should be posed, or wild rotations

### Pitfall 6: Loop Discontinuity
**What goes wrong:** Visible jump/snap when animation loops
**Why it happens:** Last frame doesn't match first frame, or interpolation curves overshoot at boundaries
**How to avoid:** Explicitly set last keyframe values equal to first keyframe values. Use LINEAR interpolation (user decision). Start at frame 0, end at frame N where N = fps * duration_seconds.
**Warning signs:** Smooth animation that "pops" at one point in the cycle

### Pitfall 7: Coordinate System Mismatch
**What goes wrong:** Figure is sideways or upside-down in glTF viewers
**Why it happens:** Authoring bones/keyframes with wrong axis assumptions, or manually overriding the exporter's coordinate conversion
**How to avoid:** Author everything in Blender's native Z-up coordinate system. The glTF exporter automatically converts to Y-up. Do NOT manually swap axes in bone positions or rotations. Verify in both a Y-up viewer (web viewers, three.js) and Blender re-import.
**Warning signs:** Figure lying on its side in online 3D viewers

### Pitfall 8: Subprocess Output Encoding on Windows
**What goes wrong:** Python/Blender output contains garbled characters or UTF-8 decode errors
**Why it happens:** Windows console default encoding is not UTF-8; Blender may output progress messages with special characters
**How to avoid:** In Node.js spawn, set `encoding: 'utf-8'` and `env: { ...process.env, PYTHONIOENCODING: 'utf-8' }`. In Python subprocess call, set `encoding='utf-8'`.
**Warning signs:** Crash when reading subprocess stdout on Windows

## Code Examples

### Creating Armature with Bone Hierarchy
```python
# Source: Blender Python API docs + community patterns
import bpy

def create_armature():
    # Create armature data and object
    arm_data = bpy.data.armatures.new("MannequinArmature")
    arm_obj = bpy.data.objects.new("Mannequin", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)

    # Enter Edit Mode to create bones
    bpy.ops.object.mode_set(mode='EDIT')
    bones = arm_data.edit_bones

    # Root bone (hips)
    hips = bones.new("hips")
    hips.head = (0, 0, 0.95)   # Z-up, approximate hip height
    hips.tail = (0, 0, 1.05)

    # Spine chain
    spine = bones.new("spine")
    spine.head = (0, 0, 1.05)
    spine.tail = (0, 0, 1.20)
    spine.parent = hips

    chest = bones.new("chest")
    chest.head = (0, 0, 1.20)
    chest.tail = (0, 0, 1.40)
    chest.parent = spine

    # Left leg chain
    leftUpperLeg = bones.new("leftUpperLeg")
    leftUpperLeg.head = (0.1, 0, 0.95)
    leftUpperLeg.tail = (0.1, 0, 0.52)
    leftUpperLeg.parent = hips

    leftLowerLeg = bones.new("leftLowerLeg")
    leftLowerLeg.head = (0.1, 0, 0.52)
    leftLowerLeg.tail = (0.1, 0, 0.07)
    leftLowerLeg.parent = leftUpperLeg

    leftFoot = bones.new("leftFoot")
    leftFoot.head = (0.1, 0, 0.07)
    leftFoot.tail = (0.1, -0.12, 0.0)
    leftFoot.parent = leftLowerLeg

    # ... continue for right leg, arms, neck, head, hands ...

    bpy.ops.object.mode_set(mode='OBJECT')
    return arm_obj
```

### Creating Geometric Mesh for Body Part and Binding to Bone
```python
# Source: Blender Python API docs
import bpy

def create_limb_mesh(name, bone_name, location, scale, armature_obj):
    """Create a cylinder mesh for a limb and bind it to a bone."""
    # Create cylinder primitive
    bpy.ops.mesh.primitive_cylinder_add(
        radius=scale[0],
        depth=scale[2],
        location=location,
        vertices=8  # Low-poly for mannequin style
    )
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name

    # Create vertex group matching bone name exactly
    vg = mesh_obj.vertex_groups.new(name=bone_name)
    # Assign ALL vertices with weight 1.0
    vg.add(list(range(len(mesh_obj.data.vertices))), 1.0, 'REPLACE')

    # Add Armature modifier
    mod = mesh_obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = armature_obj

    return mesh_obj
```

### Applying Keyframes from JSON
```python
# Source: Blender Python API - keyframe_insert docs
import bpy
import json
from mathutils import Quaternion

def apply_keyframes(arm_obj, keyframe_data):
    """Apply keyframe data from JSON to armature pose bones."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')

    # Set all bones to quaternion rotation mode
    for pose_bone in arm_obj.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'

    # Apply each keyframe
    for kf in keyframe_data["keyframes"]:
        frame = kf["frame"]
        for bone_name, bone_data in kf["bones"].items():
            if bone_name in arm_obj.pose.bones:
                pb = arm_obj.pose.bones[bone_name]
                rot = bone_data["rotation"]  # [w, x, y, z]
                pb.rotation_quaternion = Quaternion((rot[0], rot[1], rot[2], rot[3]))
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    # Set all keyframes to linear interpolation
    if arm_obj.animation_data and arm_obj.animation_data.action:
        for fcurve in arm_obj.animation_data.action.fcurves:
            for kp in fcurve.keyframe_points:
                kp.interpolation = 'LINEAR'

    bpy.ops.object.mode_set(mode='OBJECT')
```

### GLB Export with Animation
```python
# Source: Blender glTF exporter docs
import bpy

def export_glb(filepath):
    """Export scene as GLB with embedded animation."""
    # Set frame range for animation
    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = 105  # e.g., 3.5 seconds * 30 fps

    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_animations=True,
        export_nla_strips=False,       # Single action, no NLA
        export_frame_range=True,
        export_frame_step=1,
        export_force_sampling=True,
        export_skins=True,             # Include skinning data
        export_current_frame=False,
        export_apply=False,            # Don't apply modifiers permanently
    )
```

### Node.js CLI Spawning Python
```javascript
// Source: Node.js child_process docs
const { spawn } = require('child_process');
const path = require('path');

function runPipeline(exerciseName) {
  const scriptPath = path.join(__dirname, '..', 'src', 'pipeline.py');

  const proc = spawn('python', [scriptPath, exerciseName], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
  });

  proc.stdout.on('data', (data) => {
    process.stdout.write(data.toString());
  });

  proc.stderr.on('data', (data) => {
    process.stderr.write(data.toString());
  });

  return new Promise((resolve, reject) => {
    proc.on('close', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`Pipeline exited with code ${code}`));
    });
  });
}
```

### Python Orchestrator Invoking Blender
```python
# Source: Blender CLI docs + Python subprocess docs
import subprocess
import sys
import json
import os
import tempfile

def run_blender(keyframe_path, output_path):
    """Invoke Blender in headless mode with the build script."""
    blender_path = find_blender()  # Resolve blender executable
    script_path = os.path.join(os.path.dirname(__file__), 'blender_script.py')

    cmd = [
        blender_path,
        '--background',          # Headless mode
        '--python', script_path, # Run our script
        '--',                    # Separator: args after this go to our script
        '--json', keyframe_path,
        '--output', output_path,
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding='utf-8',
    )

    if result.returncode != 0:
        print(f"Blender error:\n{result.stderr}", file=sys.stderr)
        sys.exit(1)

    return output_path
```

### Blender Script Argument Parsing
```python
# Source: Blender community patterns for CLI argument passing
import sys
import argparse
import json

def parse_blender_args():
    """Parse arguments passed after -- separator in Blender CLI."""
    # Everything after '--' in sys.argv is for our script
    argv = sys.argv
    if '--' in argv:
        argv = argv[argv.index('--') + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser()
    parser.add_argument('--json', required=True, help='Path to keyframe JSON file')
    parser.add_argument('--output', required=True, help='Output GLB file path')
    return parser.parse_args(argv)
```

## Bone Hierarchy Design

### Recommended Humanoid Bone Names
Based on the EXT_skeleton_humanoid glTF extension (compatible with Unity Mecanim and VRM 1.0):

```
hips (root)
├── spine
│   └── chest
│       ├── neck
│       │   └── head
│       ├── leftShoulder
│       │   └── leftUpperArm
│       │       └── leftLowerArm
│       │           └── leftHand
│       │               ├── leftThumbProximal -> leftThumbDistal
│       │               ├── leftIndexProximal -> leftIndexDistal
│       │               ├── leftMiddleProximal -> leftMiddleDistal
│       │               ├── leftRingProximal -> leftRingDistal
│       │               └── leftLittleProximal -> leftLittleDistal
│       └── rightShoulder
│           └── rightUpperArm
│               └── rightLowerArm
│                   └── rightHand
│                       └── (same finger pattern as left)
├── leftUpperLeg
│   └── leftLowerLeg
│       └── leftFoot
│           └── leftToes
└── rightUpperLeg
    └── rightLowerLeg
        └── rightFoot
            └── rightToes
```

**Total bones:** ~46 (18 body + 28 finger bones: 5 fingers x 2 joints x 2 hands + 2 thumb joints x 2 hands)

**Naming convention:** camelCase, left/right prefix, matching EXT_skeleton_humanoid for maximum compatibility with glTF viewers and game engines.

### Mannequin Geometry Approach
For each body segment, create a low-poly geometric shape positioned at the bone location:
- **Torso/spine:** Scaled cubes
- **Limbs (upper arm, lower arm, upper leg, lower leg):** Cylinders with 8 vertices
- **Head:** UV sphere or scaled cube
- **Hands/feet:** Scaled cubes
- **Fingers:** Thin cylinders

Each mesh object gets:
1. A vertex group named exactly matching its bone
2. All vertices assigned weight 1.0 (rigid binding -- each part follows one bone)
3. An Armature modifier pointing to the armature

Rigid binding (1 bone per mesh part) is correct for a geometric mannequin -- no soft deformation needed.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `bpy.ops.export_scene.gltf()` basic | Full-featured glTF 2.0 exporter with Draco, extensions | Blender 3.0+ (2021) | Reliable GLB export is now built into Blender |
| Manual axis conversion in scripts | Automatic Z-up to Y-up conversion by exporter | Blender 2.8+ | No need to manually swap axes in bone data |
| Blender 2.7x Python API | Blender 4.2 LTS API (stable, minor changes from 3.x) | 2024 | Collections replace layers, some operator changes |
| pip install bpy standalone | Blender headless subprocess | Ongoing | bpy standalone has reliability issues on Windows; headless subprocess is the production pattern |

**Deprecated/outdated:**
- `bpy.context.scene.objects.link()` -- replaced by `bpy.context.collection.objects.link()` in Blender 2.8+
- Blender Internal renderer -- replaced by Eevee/Cycles (not relevant for GLB export, but scripts referencing it will fail)
- `bpy.ops.export_scene.gltf2()` -- the function is just `bpy.ops.export_scene.gltf()` in current Blender

## Open Questions

1. **Exact Blender 4.2 LTS glTF export parameter names**
   - What we know: Key parameters include `export_format`, `export_animations`, `export_skins`, `export_nla_strips`, `export_frame_range`
   - What's unclear: Some parameter names may have changed between Blender versions. The exact current parameter list is not fully documented in accessible web sources.
   - Recommendation: Run `bpy.ops.export_scene.gltf.__doc__` inside Blender to get the authoritative parameter list during implementation. Or use `bpy.ops.export_scene.gltf('INVOKE_DEFAULT')` once interactively to see all options.

2. **Capsule mesh primitive in Blender**
   - What we know: Blender has `primitive_cylinder_add`, `primitive_cube_add`, `primitive_uv_sphere_add`, but no `primitive_capsule_add`
   - What's unclear: Whether a capsule (cylinder + hemisphere caps) can be easily created programmatically
   - Recommendation: Use cylinders for limbs and spheres for joints. The mannequin is geometric/simple, so cylinders with flat caps are acceptable. Alternatively, combine a cylinder with two hemisphere UV spheres via bmesh operations. Start simple with cylinders; upgrade to capsules later if needed.

3. **Finger bone count vs complexity**
   - What we know: User wants "5 fingers per hand with 1 joint each" (10 finger bones per hand, 20 total)
   - What's unclear: Whether "1 joint each" means 1 bone per finger (proximal only) or 2 bones per finger (proximal + distal, creating 1 joint between them)
   - Recommendation: Interpret as 2 bones per finger (proximal + distal) to create the 1 visible joint. This gives 10 bones per hand, 20 total finger bones. Thumbs get 2 bones as well. This matches the decision text: "1 joint each" means one bend point, requiring two bone segments.

## Sources

### Primary (HIGH confidence)
- Blender Python API docs: `docs.blender.org/api/current/` -- armature, edit bones, pose bones, keyframe insertion, mesh primitives
- Blender Manual glTF 2.0 exporter: `docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html` -- export parameters, animation settings
- Blender CLI docs: `docs.blender.org/manual/en/latest/advanced/command_line/` -- headless mode, argument passing
- EXT_skeleton_humanoid: `github.com/takahirox/EXT_skeleton_humanoid` -- humanoid bone naming convention
- Node.js child_process docs: `nodejs.org/api/child_process.html` -- subprocess spawning

### Secondary (MEDIUM confidence)
- three.js forum on loop animation: `discourse.threejs.org/t/advice-on-creating-seamless-animation-loops-in-blender-for-gltf-export/26174` -- frame 0 start technique
- DeepWiki glTF exporter docs: `deepwiki.com/blender/blender-addons/2.1-gltf-2.0-exporter` -- export pipeline internals
- Adam Madej skeleton hierarchy: `adammadej.com/posts/202505-skeletonhierarchy_blender/` -- programmatic bone creation pattern
- Blender Artists community: multiple threads on armature scripting, vertex group assignment
- glTF Validator GitHub: `github.com/KhronosGroup/glTF-Validator` -- validation tool

### Tertiary (LOW confidence)
- Blender 4.2 LTS bundled Python version (3.11) -- confirmed by multiple search results but not directly verified from official release notes page
- Exact `bpy.ops.export_scene.gltf()` parameter list for Blender 4.2 -- parameter names sourced from multiple docs pages but some may differ in the exact 4.2 build

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- Blender + Python + Node.js is the only viable approach given locked decisions
- Architecture: HIGH -- Three-layer pattern (Node CLI -> Python orchestrator -> Blender) directly implements PIPE-05
- Bone hierarchy: HIGH -- EXT_skeleton_humanoid is a well-documented standard
- Keyframe animation: HIGH -- bpy keyframe API is stable and well-documented
- Mesh binding: MEDIUM -- rigid binding pattern is straightforward but exact API calls need verification during implementation
- GLB export parameters: MEDIUM -- core parameters confirmed, but full parameter list may vary by Blender version
- Pitfalls: HIGH -- well-documented failure modes from community experience

**Research date:** 2026-02-24
**Valid until:** 2026-03-24 (Blender 4.2 LTS is stable; no major API changes expected)
