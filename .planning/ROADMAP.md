# Roadmap: GLB Movement Generator

## Overview

This project builds an automated pipeline that converts exercise names into looping 3D GLB animations. The build order follows the data flow: establish the Blender export pipeline with hardcoded inputs first, then add web research and LLM-based keyframe generation (guaranteed output for any exercise), then add BVH and video acquisition tiers (higher quality when data is available), and finally validate all five core exercises end-to-end with animation quality polish.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3, 4): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Pipeline Foundation** - Blender subprocess produces a validated, looping GLB from hardcoded keyframe data
- [ ] **Phase 2: Research and LLM Generation** - Tavily research feeds biomechanical data to Claude, which generates keyframes for any exercise
- [ ] **Phase 3: BVH and Video Acquisition** - Download real motion capture files and extract poses from video as higher-quality data sources
- [ ] **Phase 4: Exercise Validation and Polish** - All five core exercises produce acceptable, polished output through the full cascade

## Phase Details

### Phase 1: Pipeline Foundation
**Goal**: A working end-to-end pipeline that takes hardcoded keyframe JSON and produces a validated, looping GLB file with embedded animation
**Depends on**: Nothing (first phase)
**Requirements**: PIPE-01, PIPE-02, PIPE-03, PIPE-04, PIPE-05, QUAL-01, QUAL-03
**Success Criteria** (what must be TRUE):
  1. User can run a CLI command with an exercise name and a GLB file appears in the /exports folder with a timestamp
  2. The GLB file opens in an external 3D viewer (not Blender) and plays a looping animation on a humanoid figure
  3. The animation loops seamlessly with no visible jump between last and first frame
  4. The humanoid figure stands upright and oriented correctly in viewers that use Y-up (glTF standard) and in Blender (Z-up)
  5. Running the pipeline twice produces clean output both times (no naming collisions or corrupted state)
**Plans**: 2 plans

Plans:
- [ ] 01-01-PLAN.md -- Project scaffold, Node.js CLI, Python orchestrator, squat keyframe JSON, GLB validation
- [ ] 01-02-PLAN.md -- Blender script (armature, mannequin mesh, keyframes, GLB export) and visual verification

### Phase 2: Research and LLM Generation
**Goal**: Users can input any of the five core exercises and receive a GLB with LLM-generated motion, powered by automatic web research for biomechanical context
**Depends on**: Phase 1
**Requirements**: RSCH-01, RSCH-02, RSCH-03, LLM-01, LLM-02, LLM-03, CASC-01, CASC-02, CASC-03
**Success Criteria** (what must be TRUE):
  1. User runs the tool with "squat" and receives a GLB showing a recognizable squat movement without any manual data preparation
  2. Console output shows which research was performed (BVH URLs, video URLs, biomechanical text) and which acquisition tier produced the animation
  3. LLM-generated keyframes produce anatomically plausible motion (no hyperextended joints, no limbs passing through the body)
  4. The cascade system attempts higher tiers first and falls back gracefully, with all tiers producing the same KeyframeData JSON schema
**Plans**: TBD

Plans:
- [ ] 02-01: TBD
- [ ] 02-02: TBD

### Phase 3: BVH and Video Acquisition
**Goal**: The pipeline can acquire real motion data from BVH files and exercise videos, producing higher-quality animations than LLM generation alone
**Depends on**: Phase 2
**Requirements**: BVH-01, BVH-02, BVH-03, VID-01, VID-02, VID-03
**Success Criteria** (what must be TRUE):
  1. When a BVH file is found online for an exercise, the tool downloads it, retargets it onto the project armature, and produces a GLB with visibly more natural motion than the LLM fallback
  2. When an exercise video is found, the tool extracts pose landmarks and converts them to bone rotations that animate the humanoid figure
  3. The cascade correctly prefers BVH over video over LLM, and the user can see which tier was used in console output
  4. BVH retargeting handles bone name differences between sources (CMU, Bandai Namco) and aligns rest poses correctly
**Plans**: TBD

Plans:
- [ ] 03-01: TBD
- [ ] 03-02: TBD

### Phase 4: Exercise Validation and Polish
**Goal**: All five core exercises produce acceptable, polished animations through the full three-tier cascade
**Depends on**: Phase 3
**Requirements**: EXER-01, EXER-02, EXER-03, EXER-04, EXER-05, QUAL-02
**Success Criteria** (what must be TRUE):
  1. Running the tool for each of squat, pushup, deadlift, bench press, and overhead press produces a GLB that a human reviewer would identify as that exercise
  2. Standing exercises (squat, deadlift, overhead press) show feet planted on the ground without sliding artifacts
  3. Each of the five exercises completes without errors and the output GLB plays correctly in an external viewer
  4. The best available tier is used for each exercise (not everything falling back to LLM)
**Plans**: TBD

Plans:
- [ ] 04-01: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Pipeline Foundation | 0/2 | Not started | - |
| 2. Research and LLM Generation | 0/2 | Not started | - |
| 3. BVH and Video Acquisition | 0/2 | Not started | - |
| 4. Exercise Validation and Polish | 0/1 | Not started | - |
