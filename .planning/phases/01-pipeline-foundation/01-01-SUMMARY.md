---
phase: 01-pipeline-foundation
plan: 01
subsystem: pipeline
tags: [nodejs, python, cli, gltf-validator, child_process, subprocess, keyframes, quaternion]

# Dependency graph
requires: []
provides:
  - "Node.js CLI entry point (bin/glb-gen.js) that spawns Python orchestrator"
  - "Python orchestrator (src/pipeline.py) that finds Blender and invokes it headless"
  - "Squat keyframe JSON (src/keyframes/squat.json) with 7-keyframe loop cycle"
  - "GLB validation utility (lib/validate.js) using gltf-validator"
  - "npm package with bin entry and gltf-validator dependency"
affects: [01-02-PLAN]

# Tech tracking
tech-stack:
  added: [gltf-validator, child_process, argparse, subprocess]
  patterns: [three-layer-process-architecture, OUTPUT-prefix-protocol, quaternion-keyframe-schema]

key-files:
  created:
    - package.json
    - bin/glb-gen.js
    - lib/validate.js
    - src/pipeline.py
    - src/keyframes/squat.json
    - .gitignore
    - exports/.gitkeep
  modified: []

key-decisions:
  - "OUTPUT: prefix protocol for Python-to-Node.js GLB path communication"
  - "Quaternion-only rotations in keyframe JSON (w,x,y,z format matching Blender)"
  - "21 body bones per keyframe with all bones in every frame for predictable interpolation"
  - "Blender discovery checks BLENDER_PATH env, PATH, then common Windows install locations"

patterns-established:
  - "Three-layer process: Node.js CLI -> Python orchestrator -> Blender subprocess"
  - "Keyframe JSON schema: exercise, fps, duration_seconds, loop, keyframes[].frame/label/bones"
  - "Step-by-step console progress with timing per step"
  - "Timestamped output naming: {exercise}_{date}_{time}.glb"

requirements-completed: [PIPE-01, PIPE-04, PIPE-05]

# Metrics
duration: 3min
completed: 2026-02-24
---

# Phase 1 Plan 1: Project Scaffold Summary

**Node.js CLI spawning Python orchestrator with Blender discovery, squat keyframe JSON (7 poses, 21 bones, quaternion rotations), and gltf-validator integration**

## Performance

- **Duration:** 3 min
- **Started:** 2026-02-24T11:56:16Z
- **Completed:** 2026-02-24T11:59:42Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- Three-layer process architecture wired end-to-end: Node.js CLI -> Python orchestrator -> Blender subprocess invocation
- Squat keyframe JSON with 7 keyframes (standing, descent start, descent mid, bottom, ascent mid, ascent end, standing) and seamless loop (frame 0 == frame 105)
- Blender discovery with fallback chain: BLENDER_PATH env var, PATH lookup, common Windows install paths
- GLB validation utility using Khronos gltf-validator with error/warning separation

## Task Commits

Each task was committed atomically:

1. **Task 1: Create project scaffold with Node.js CLI and GLB validation** - `9646cda` (feat)
2. **Task 2: Create Python orchestrator and squat keyframe JSON** - `99278fb` (feat)

## Files Created/Modified
- `package.json` - npm package "glb-gen" with bin entry and gltf-validator dependency
- `bin/glb-gen.js` - Node.js CLI entry point that spawns Python, streams output, validates GLB
- `lib/validate.js` - GLB validation wrapper around gltf-validator with file-not-found handling
- `src/pipeline.py` - Python orchestrator with 4-step progress (load keyframes, find Blender, build/export, done)
- `src/keyframes/squat.json` - 7 keyframes x 21 bones with quaternion rotations for full squat cycle
- `.gitignore` - Excludes node_modules, GLB exports, Python cache
- `exports/.gitkeep` - Output directory placeholder

## Decisions Made
- Used OUTPUT: prefix protocol on Python stdout's last line for machine-readable GLB path communication to Node.js
- All 21 body bones included in every keyframe (not just changed bones) for predictable Blender interpolation
- Quaternion rotations computed from axis-angle (X-axis rotations for forward/back bending) using standard formula
- Blender discovery tries 4 fallback locations before failing with actionable error message

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None - all verification steps passed on first execution.

## User Setup Required

None - no external service configuration required. Blender must be installed for Plan 02 (the Blender script), but that is expected and documented in the error message.

## Next Phase Readiness
- All three process layers wired together and tested (Node -> Python -> Blender invocation pattern)
- Keyframe JSON schema established and populated with squat data
- Ready for Plan 02: Blender Python script (armature creation, mannequin mesh, keyframe application, GLB export)
- Blender must be installed and accessible for Plan 02 execution

## Self-Check: PASSED

All 7 created files verified on disk. Both task commits (9646cda, 99278fb) verified in git log.

---
*Phase: 01-pipeline-foundation*
*Completed: 2026-02-24*
