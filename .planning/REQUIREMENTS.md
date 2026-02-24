# Requirements: GLB Movement Generator

**Defined:** 2026-02-24
**Core Value:** Given any supported exercise name, produce a correct, looping 3D animation as a self-contained GLB file -- no manual intervention required.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Pipeline Foundation

- [x] **PIPE-01**: User can run a single CLI command with an exercise name and receive a GLB file
- [ ] **PIPE-02**: Tool uses a consistent humanoid armature (stick figure or low-poly) across all exports
- [ ] **PIPE-03**: Exported GLB file contains embedded animation playable in standard viewers
- [x] **PIPE-04**: Output file is saved with timestamp to /exports directory
- [x] **PIPE-05**: Tool runs as a two-process architecture (main Python + Blender headless subprocess via JSON)

### Web Research

- [ ] **RSCH-01**: Tool searches the internet via Tavily for BVH/FBX file URLs related to the input exercise
- [ ] **RSCH-02**: Tool searches for exercise video URLs suitable for pose extraction
- [ ] **RSCH-03**: Tool searches for biomechanical text descriptions of the exercise movement phases

### Data Acquisition -- Tier 1 (BVH/FBX)

- [ ] **BVH-01**: Tool can download open-source BVH/FBX files found via web research
- [ ] **BVH-02**: Tool retargets imported BVH skeleton onto the project's standardized armature
- [ ] **BVH-03**: Retargeting handles bone name mapping and rest-pose alignment (T-pose reference)

### Data Acquisition -- Tier 2 (Video Extraction)

- [ ] **VID-01**: Tool can download or process exercise video/GIF found via web research
- [ ] **VID-02**: Tool extracts 3D pose landmarks from video using MediaPipe
- [ ] **VID-03**: Tool converts MediaPipe landmarks (positions) to bone rotations for the armature

### Data Acquisition -- Tier 3 (LLM Keyframes)

- [ ] **LLM-01**: Tool sends biomechanical text descriptions to Claude with a structured output schema
- [ ] **LLM-02**: Claude returns joint angle keyframes in a standardized KeyframeData JSON format
- [ ] **LLM-03**: Tool applies LLM-generated keyframes to the humanoid armature

### Cascade Orchestration

- [ ] **CASC-01**: Tool automatically tries Tier 1 first, falls back to Tier 2, then Tier 3
- [ ] **CASC-02**: All three tiers produce output in the same KeyframeData JSON schema
- [ ] **CASC-03**: Tool reports which tier was used in console output

### Animation Quality

- [ ] **QUAL-01**: Exported animation loops seamlessly (first frame pose matches last frame pose)
- [ ] **QUAL-02**: Foot contact phases prevent foot sliding artifacts (IK-based foot pinning)
- [ ] **QUAL-03**: Coordinate systems are handled correctly across MediaPipe, BVH, Blender (Z-up), and glTF (Y-up)

### Exercise Coverage

- [ ] **EXER-01**: Tool produces acceptable output for squat
- [ ] **EXER-02**: Tool produces acceptable output for pushup
- [ ] **EXER-03**: Tool produces acceptable output for deadlift
- [ ] **EXER-04**: Tool produces acceptable output for bench press
- [ ] **EXER-05**: Tool produces acceptable output for overhead press

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Quality Polish

- **QUAL-04**: Motion smoothing reduces jitter from pose estimation data
- **QUAL-05**: Animation quality scoring provides automated evaluation of output

### Scale

- **SCAL-01**: Tool handles arbitrary exercise names beyond the core 5
- **SCAL-02**: Batch processing for multiple exercises in a single run
- **SCAL-03**: Animation caching avoids re-research for previously generated exercises

### Visual

- **VISL-01**: Low-poly humanoid mesh upgrade from stick figure
- **VISL-02**: Multiple camera angles in exported GLB

## Out of Scope

| Feature | Reason |
|---------|--------|
| Photorealistic rendering | Massive scope increase; focus on motion accuracy over visuals |
| Web frontend / real-time viewer | GLB is viewable in any standard 3D viewer or browser |
| Rep counting / fitness tracking | Different product (real-time analysis vs. offline generation) |
| Custom exercise creation UI | Users input exercise names as text; LLM handles novel exercises |
| Mixamo integration | External dependency with licensing constraints; use local Blender rigging |
| Multi-format export (FBX, USDZ) | GLB is universal; users can convert if needed |
| Muscle visualization / anatomy | Separate product category (Muscle & Motion territory) |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| PIPE-01 | Phase 1 | Complete |
| PIPE-02 | Phase 1 | Pending |
| PIPE-03 | Phase 1 | Pending |
| PIPE-04 | Phase 1 | Complete |
| PIPE-05 | Phase 1 | Complete |
| RSCH-01 | Phase 2 | Pending |
| RSCH-02 | Phase 2 | Pending |
| RSCH-03 | Phase 2 | Pending |
| BVH-01 | Phase 3 | Pending |
| BVH-02 | Phase 3 | Pending |
| BVH-03 | Phase 3 | Pending |
| VID-01 | Phase 3 | Pending |
| VID-02 | Phase 3 | Pending |
| VID-03 | Phase 3 | Pending |
| LLM-01 | Phase 2 | Pending |
| LLM-02 | Phase 2 | Pending |
| LLM-03 | Phase 2 | Pending |
| CASC-01 | Phase 2 | Pending |
| CASC-02 | Phase 2 | Pending |
| CASC-03 | Phase 2 | Pending |
| QUAL-01 | Phase 1 | Pending |
| QUAL-02 | Phase 4 | Pending |
| QUAL-03 | Phase 1 | Pending |
| EXER-01 | Phase 4 | Pending |
| EXER-02 | Phase 4 | Pending |
| EXER-03 | Phase 4 | Pending |
| EXER-04 | Phase 4 | Pending |
| EXER-05 | Phase 4 | Pending |

**Coverage:**
- v1 requirements: 28 total
- Mapped to phases: 28
- Unmapped: 0

---
*Requirements defined: 2026-02-24*
*Last updated: 2026-02-24 after roadmap creation*
