# Stack Research

**Domain:** Automated exercise-to-3D-GLB-animation pipeline
**Researched:** 2026-02-24
**Confidence:** MEDIUM-HIGH

## Critical Constraint: Python 3.11

Every technology choice in this stack is constrained by one fact: **bpy (Blender as Python module) requires Python ==3.11.***. All versions from bpy 4.2.0 through bpy 5.0.1 enforce this. This is non-negotiable -- the entire pipeline runs on Python 3.11 or it does not run.

Fortunately, all other key libraries (MediaPipe, OpenCV, SciPy, Tavily) support Python 3.11. But this must be locked down first before installing anything else.

---

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Python** | 3.11.x | Runtime | bpy requires exactly Python 3.11. No negotiation. Use 3.11.9 or latest 3.11 patch. |
| **bpy** | 4.5.7 (LTS) | 3D modeling, rigging, animation, GLB export | The entire 3D pipeline in one package. Native BVH/FBX import, armature creation, keyframe animation, and GLB export via `bpy.ops.export_scene.gltf()`. Use 4.5 LTS over 5.0.1 because LTS is supported until July 2027 and avoids breaking API changes in 5.0 (property storage restructuring, EEVEE identifier changes). |
| **mediapipe** | 0.10.32 | Pose extraction from video/images | Google's production-grade pose estimation. 33 3D body landmarks from RGB video. Includes world coordinates (real-world 3D in meters). "Full" model balances accuracy and speed. No viable alternative at this quality level for single-camera input. |
| **opencv-python** | 4.13.0.92 | Video frame extraction and image processing | Required by MediaPipe for video I/O. Handles frame-by-frame extraction from exercise videos. The `opencv-python` package (not `opencv-python-headless`) for compatibility, though headless works too for CLI. |
| **tavily-python** | 0.7.21 | Web search for exercise data and motion files | Project requirement. Searches for BVH/FBX files, exercise videos, biomechanical descriptions. Supports search, extract, and crawl endpoints. MIT licensed. |
| **anthropic** | latest | LLM API for keyframe generation fallback | Claude's structured outputs (via `client.messages.parse()` with Pydantic models) guarantee valid JSON schema compliance for keyframe data. Define a KeyframeSequence model and get type-safe joint angle data. Zero parsing errors. |

### Mathematical / Scientific Libraries

| Library | Version | Purpose | Why Recommended |
|---------|---------|---------|-----------------|
| **numpy** | >=1.24,<2.0 | Array operations, vector math | Foundation for all numerical work. Pin below 2.0 to avoid potential bpy compatibility issues (there is an open bug about bpy not limiting numpy version). bpy bundles its own numpy but external scripts may import it separately. |
| **scipy** | >=1.11 | Rotation math, interpolation, signal processing | `scipy.spatial.transform.Rotation` is the definitive Python API for converting between quaternions, Euler angles, rotation matrices, and rotation vectors. Essential for MediaPipe landmark-to-bone-rotation conversion. Also provides `scipy.interpolate` for smooth keyframe interpolation. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| **python-dotenv** | 1.2.1 | Environment variable management | Always -- stores Tavily API key, Anthropic API key. Load `.env` at startup. |
| **pydantic** | >=2.0 | Data validation and structured output schemas | Always -- defines KeyframeSequence, JointAngle, ExerciseMetadata models. Used with Anthropic structured outputs for LLM fallback. Also validates pipeline data between stages. |
| **httpx** | >=0.28 | HTTP client for downloading BVH/FBX/video files | When downloading motion capture files or exercise videos from discovered URLs. Async support useful for parallel downloads. Prefer over `requests` for modern async patterns. |
| **bvhio** | latest | BVH file parsing and manipulation | When processing downloaded BVH files outside Blender. Lightweight reader for inspecting/filtering BVH data before Blender import. Alternative: use Blender's built-in `bpy.ops.import_anim.bvh()` directly. |
| **pygltflib** | 1.16.5 | GLB file inspection and validation | Post-export validation only. Verify exported GLB contains expected animations, correct bone count, proper looping markers. NOT for GLB creation -- bpy handles that far better. |
| **pathlib** | stdlib | File path handling | Always -- cross-platform path management for exports directory, temp files, downloaded assets. |
| **argparse** | stdlib | CLI argument parsing | Always -- `python -m glb_generator "squat"` interface. |
| **json** | stdlib | JSON serialization | Always -- keyframe data interchange, caching exercise research results. |
| **logging** | stdlib | Pipeline logging | Always -- track which data acquisition tier was used, timing, errors. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| **venv** (Python 3.11) | Virtual environment | Create with `python3.11 -m venv .venv`. Critical to isolate Python 3.11 for bpy compatibility. |
| **pytest** | Testing | Test each pipeline stage independently: search, download, pose extraction, keyframe generation, Blender export. |
| **ruff** | Linting and formatting | Fast Python linter/formatter. Replace black + flake8 + isort. |
| **mypy** | Type checking | Pydantic models + type hints catch data shape errors before runtime. |

---

## Installation

```bash
# Create Python 3.11 virtual environment (MUST be 3.11.x)
python3.11 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Core - the order matters for bpy
pip install bpy==4.5.7
pip install mediapipe==0.10.32
pip install opencv-python==4.13.0.92

# Search and LLM
pip install tavily-python==0.7.21
pip install anthropic

# Scientific computing
pip install "numpy>=1.24,<2.0"
pip install "scipy>=1.11"

# Supporting
pip install pydantic>=2.0
pip install python-dotenv==1.2.1
pip install httpx>=0.28
pip install bvhio
pip install pygltflib==1.16.5

# Dev dependencies
pip install pytest ruff mypy
```

**IMPORTANT:** If `pip install bpy` fails on Windows, the alternative is to use Blender's CLI in background mode:
```bash
blender --background --python your_script.py
```
This gives identical bpy API access but runs inside Blender's bundled Python. The trade-off is slightly more complex process orchestration (subprocess calls instead of direct imports). Both approaches are valid; `pip install bpy` is cleaner but the CLI fallback is battle-tested.

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| **bpy 4.5.7 LTS** | bpy 5.0.1 | Only if you need Blender 5.0-specific features (none are relevant here). 5.0 has breaking changes to property storage that add complexity with zero benefit for this pipeline. |
| **bpy (pip module)** | Blender CLI (`blender -b --python`) | If pip install bpy fails on your platform, or if you need Blender addons that don't load in module mode. CLI mode is functionally equivalent. |
| **mediapipe** | OpenPose, MMPose | If MediaPipe's accuracy is insufficient for a specific exercise. OpenPose requires CUDA and heavier setup. MMPose is research-grade. MediaPipe wins on ease of integration and "good enough" 3D landmarks for exercise visualization. |
| **scipy.spatial.transform** | pyquaternion, numpy-quaternion | If you only need quaternion math without Euler/matrix conversions. SciPy's Rotation class does everything in one API -- no reason to add another dependency. |
| **tavily-python** | SerpAPI, Brave Search API | If Tavily doesn't find sufficient exercise data. But project spec requires Tavily, so this is the primary choice. |
| **anthropic (Claude)** | OpenAI GPT-4 | If Claude structured outputs don't produce good enough keyframes. But Claude's schema-guaranteed JSON output is ideal for generating typed keyframe data. Use with Pydantic model for zero-error parsing. |
| **httpx** | requests | If you prefer simplicity over async. requests works fine for sequential downloads. httpx is better if you want to download multiple BVH/video files in parallel later. |
| **pygltflib** | trimesh | For GLB validation/inspection. trimesh is a larger dependency that adds mesh manipulation but does NOT support skeletal animation in GLB -- confirmed: trimesh GLB export handles geometry only, not rigged animation. pygltflib reads the full glTF spec including animations. |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| **trimesh for GLB export** | trimesh does not support skeletal/armature animation export to GLB. It handles static meshes and scenes only. Using it for animated GLB would silently produce files without animation data. | bpy `export_scene.gltf()` for all GLB creation. pygltflib for read/validation only. |
| **Three.js / PyWeb3D** | JavaScript-based. Adds a Node.js dependency to a Python pipeline. No advantage over bpy for file generation. | bpy handles everything server-side in Python. |
| **Aspose.3D** | Commercial SDK with licensing costs. Overkill for this use case and unclear Python support status. | bpy is free, open source, and purpose-built. |
| **MotionGPT / text-to-motion models** | Research-only ML models requiring GPU, large model downloads, complex setup. Not production-ready for a CLI tool. Cool but massive overhead for 3-5 exercises. | LLM (Claude) keyframe generation with structured outputs. Simpler, more controllable, no GPU required. |
| **DeepMotion Animate 3D** | Cloud SaaS service, not a library. Adds external dependency, latency, cost, and vendor lock-in. | Local pipeline with MediaPipe + bpy. |
| **bpy 5.0.x** (for now) | Breaking API changes: property storage restructuring, EEVEE identifier changes, deprecated bundled modules. 4.5 LTS has identical capabilities for this pipeline and is supported until July 2027. | bpy 4.5.7 LTS. |
| **numpy 2.x** | Potential compatibility issues with bpy (open bug #134550 about bpy not limiting numpy version). The 2.0 release changed array API behavior that could break bpy internals. | Pin `numpy>=1.24,<2.0`. |

---

## Stack Patterns by Variant

**If `pip install bpy` works (preferred path):**
- Import bpy directly in Python scripts
- Single process, single Python interpreter
- Simpler debugging, easier testing
- All libraries share one virtual environment

**If `pip install bpy` fails (CLI fallback):**
- Split into two processes: main pipeline (Python 3.11 + MediaPipe + Tavily) and Blender scripts (Blender CLI)
- Pass data between processes via JSON files in a temp directory
- Main process calls `subprocess.run(["blender", "-b", "--python", "export_script.py", "--", json_data_path])`
- Blender script reads JSON, creates armature, applies keyframes, exports GLB
- More complex but equally functional

**If exercise has existing BVH/FBX data (Tier 1):**
- Tavily searches for motion capture files
- Download BVH/FBX with httpx
- Import directly into Blender: `bpy.ops.import_anim.bvh()` or `bpy.ops.import_scene.fbx()`
- Apply to humanoid armature, adjust scale, export as GLB
- Fastest path, highest quality

**If exercise has video but no mocap data (Tier 2):**
- Tavily finds exercise demonstration video
- Download video with httpx
- OpenCV extracts frames at target FPS
- MediaPipe extracts 33 3D landmarks per frame
- scipy.spatial.transform.Rotation converts landmark positions to bone rotations
- Apply rotations as keyframes to Blender armature
- Export as GLB

**If only text descriptions available (Tier 3):**
- Tavily finds biomechanical exercise descriptions
- Claude API with Pydantic structured output generates KeyframeSequence JSON
- JSON defines joint angles at key poses (start, midpoint, end of movement)
- scipy interpolates between key poses for smooth motion
- Apply interpolated keyframes to Blender armature
- Export as GLB

---

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| bpy 4.5.7 | Python ==3.11.* only | Will not install on 3.10 or 3.12. This is the anchor constraint. |
| mediapipe 0.10.32 | Python 3.9-3.12 | Python 3.11 is within range. Windows x86-64 wheels available. |
| opencv-python 4.13.0.92 | Python 3.6-3.14 | No issues with 3.11. |
| scipy >=1.11 | Python 3.9+ | Works with 3.11. v1.17.0 is current. |
| numpy <2.0 | bpy internal numpy | Pin below 2.0 to avoid bpy compatibility bug. bpy bundles numpy internally; external numpy should match major version. |
| tavily-python 0.7.21 | Python >=3.8 | No issues with 3.11. |
| anthropic | Python >=3.8 | No issues with 3.11. Structured outputs require Sonnet 4.5 or Opus 4.1 model. |

---

## Key Data Sources for Motion Capture

These are not stack dependencies but are critical inputs that the stack will consume:

| Source | Format | License | Content | Notes |
|--------|--------|---------|---------|-------|
| **CMU Motion Capture Database** | BVH (converted) | Free for research | 2,605 trials, 111 subjects, sports/exercise motions | Primary source. BVH conversions available at github.com/una-dinosauria/cmu-mocap. May not have specific exercise names but has general movements. |
| **Bandai Namco Research** | BVH | CC BY-NC-ND | 3,000+ motions including sports | Free for research/personal use. NOT for commercial use without checking license. |
| **Mixamo** | FBX | Free, royalty-free | Rigged humanoid animations | Can use commercially if embedded in final product (GLB counts). Not redistributable as raw FBX. Requires Adobe account. May not have specific exercises. |
| **SFU Motion Capture** | BVH | Free for research | University motion capture dataset | Smaller but curated. |
| **Exercise demonstration videos** | MP4/GIF | Varies | Visual demonstrations | Tier 2 input for MediaPipe extraction. YouTube, fitness sites. |

---

## Sources

- [Blender Python API - Export Scene Operators](https://docs.blender.org/api/current/bpy.ops.export_scene.html) -- GLB export parameters (HIGH confidence)
- [bpy on PyPI](https://pypi.org/project/bpy/) -- Version history, Python 3.11 requirement confirmed (HIGH confidence)
- [Blender 4.5 LTS](https://www.blender.org/download/lts/4-5/) -- LTS support until July 2027 (HIGH confidence)
- [Blender 5.0 Python API changes](https://developer.blender.org/docs/release_notes/5.0/python_api/) -- Breaking changes documented (HIGH confidence)
- [MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python) -- 33 landmarks, Python API (HIGH confidence)
- [mediapipe on PyPI](https://pypi.org/project/mediapipe/) -- Version 0.10.32, Python 3.9-3.12 (HIGH confidence)
- [OpenCV on PyPI](https://pypi.org/project/opencv-python/) -- Version 4.13.0.92 (HIGH confidence)
- [Tavily Python on PyPI](https://pypi.org/project/tavily-python/) -- Version 0.7.21 (HIGH confidence)
- [SciPy Rotation class](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.transform.Rotation.html) -- Quaternion/Euler/matrix conversions (HIGH confidence)
- [pygltflib on PyPI](https://pypi.org/project/pygltflib/) -- Version 1.16.5, animation support confirmed (HIGH confidence)
- [Blender BVH import API](https://docs.blender.org/api/current/bpy.ops.import_anim.html) -- bpy.ops.import_anim.bvh() parameters (HIGH confidence)
- [Blender FBX import API](https://docs.blender.org/api/current/bpy.ops.import_scene.html) -- bpy.ops.import_scene.fbx() parameters (HIGH confidence)
- [CMU Motion Capture Database](https://mocap.cs.cmu.edu/) -- 2,605 trials in BVH (HIGH confidence)
- [Anthropic Structured Outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) -- Schema-guaranteed JSON for keyframe generation (HIGH confidence)
- [DigiHuman](https://github.com/Danial-Kord/DigiHuman) -- MediaPipe-to-3D-animation reference architecture (MEDIUM confidence)
- [Mixamo Licensing FAQ](https://community.adobe.com/t5/mixamo-discussions/mixamo-faq-licensing-royalties-ownership-eula-and-tos/td-p/13234775) -- Free, royalty-free for embedded use (MEDIUM confidence)
- [bpy numpy version bug](https://projects.blender.org/blender/blender/issues/134550) -- numpy 2.x compatibility concern (MEDIUM confidence)
- [Blender bpy + MediaPipe DLL issue](https://github.com/google-ai-edge/mediapipe/issues/5769) -- Known DLL conflict when importing mediapipe inside Blender addon (MEDIUM confidence, may not affect pip bpy module or CLI mode)

---
*Stack research for: exercise-to-3D-GLB-animation pipeline*
*Researched: 2026-02-24*
