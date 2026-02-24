# GLB Movement Generator

## What This Is

A Python automation tool that takes an exercise name (e.g., "squat", "pushup", "deadlift") and produces an animated 3D `.glb` file showing how that movement is performed. It researches movement mechanics online, acquires or synthesizes motion data, and exports a rigged, looping animation — fully automatically.

## Core Value

Given any supported exercise name, the tool produces a correct, looping 3D animation of that movement as a self-contained GLB file — no manual intervention required.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] User inputs an exercise name and receives an animated GLB file
- [ ] Tool searches the internet for biomechanical descriptions and open-source animation data (BVH/FBX)
- [ ] Cascading data strategy: open-source animation files → video/GIF pose extraction (MediaPipe) → LLM-generated keyframes from text
- [ ] 3D output uses a humanoid figure (stick figure or low-poly mesh)
- [ ] Exported GLB contains embedded looping animation
- [ ] Output saved as timestamped file in /exports folder
- [ ] Works correctly for 3-5 core exercises: squat, pushup, deadlift, bench press, overhead press

### Out of Scope

- Mobile app or web frontend — CLI tool only
- Photorealistic rendering — simple/functional visuals are fine
- Real-time interactive 3D viewer — just file export
- Training/rep counting — this generates reference animations, not a fitness tracker
- Custom exercise creation by end users — v1 handles known exercises only

## Context

- Blender is installed on the machine and available for bpy scripting
- Tavily API available for web search/research
- Python ecosystem: bpy (Blender), MediaPipe/OpenCV for pose extraction, pygltflib/trimesh as lighter alternatives
- The pipeline has three data acquisition tiers:
  1. **Best case:** Find existing BVH/FBX animation files online → convert to GLB
  2. **Good case:** Find video/GIF of exercise → extract pose keyframes with MediaPipe → animate skeleton
  3. **Fallback:** Use biomechanical text descriptions → LLM translates to joint angles/keyframes → animate skeleton
- Mixamo is a known source of humanoid animations but may have licensing constraints
- MediaPipe Pose provides 33 3D landmarks from video, sufficient for exercise visualization

## Constraints

- **Tech stack**: Python with Blender's bpy for 3D work — proven GLB export pipeline
- **Search API**: Tavily for internet research
- **Output format**: GLB only (universal 3D format, works in browsers, viewers, etc.)
- **Automation**: Fully automatic pipeline — input exercise name, get file

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Blender bpy over lighter libs | bpy handles rigging, animation, and GLB export natively — most robust path | — Pending |
| Cascading data strategy | Not all exercises have open-source animations; video extraction and LLM fallback ensure coverage | — Pending |
| Start with 3-5 exercises | Prove the pipeline works before scaling to arbitrary exercises | — Pending |
| Stick figure / low-poly first | Focus on motion accuracy over visual polish | — Pending |

---
*Last updated: 2026-02-24 after initialization*
