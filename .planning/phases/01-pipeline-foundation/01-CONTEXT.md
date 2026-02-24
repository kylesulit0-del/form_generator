# Phase 1: Pipeline Foundation - Context

**Gathered:** 2026-02-24
**Status:** Ready for planning

<domain>
## Phase Boundary

A working end-to-end pipeline that takes hardcoded keyframe JSON and produces a validated, looping GLB file with embedded animation. The CLI invokes Blender as a subprocess. No research, no LLM generation, no video processing — just hardcoded data in, GLB out.

</domain>

<decisions>
## Implementation Decisions

### Humanoid figure
- Geometric mannequin style — simple shapes (capsules/boxes) for limbs, no face or textures
- Basic fingers included — 5 fingers per hand with 1 joint each, allowing grip visualization for barbell exercises in later phases
- Single flat color across the whole body (neutral gray/tone)
- Realistic adult proportions (~1.75m equivalent)

### Starter exercise
- Squat is the first hardcoded exercise — tests spine, hip, knee, and ankle joints
- Phase marker keyframes (~5-8 keyframes): standing, descent midpoint, bottom, ascent midpoint — not just key poses, enough control points for a natural curve
- Full body posing — arms positioned naturally (e.g., forward for balance), not left in T-pose
- Parallel squat depth — thighs parallel to ground, moderate joint angles

### Animation parameters
- ~3-4 seconds per rep cycle — realistic controlled squat tempo
- Single rep loop — one squat cycle that repeats seamlessly
- 30 FPS — standard for web/game GLB content
- Linear interpolation — constant speed throughout, no easing at top/bottom

### CLI and output
- Invocation: `npx glb-gen squat` — package-style CLI with exercise name as positional arg
- Step-by-step console progress: "Loading keyframes... Building rig... Exporting GLB... Done!" with timing per step
- Output naming: `squat_2026-02-24_143022.glb` — exercise name + timestamp, unique and sortable
- Output location: `/exports` folder
- Error handling: clear actionable errors — e.g., "Blender not found. Install from blender.org and ensure it's on PATH"

### Claude's Discretion
- Exact bone hierarchy and naming convention
- Blender Python script structure
- Keyframe JSON schema shape
- GLB validation approach
- Exact mannequin geometry dimensions per body segment

</decisions>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-pipeline-foundation*
*Context gathered: 2026-02-24*
