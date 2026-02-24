"""
Blender Python script for GLB animation generation.

Runs inside Blender headless (blender --background --python blender_script.py).
Creates a geometric mannequin with full humanoid armature, applies keyframe
animation from JSON, and exports as GLB.

Usage (called by pipeline.py):
  blender --background --python blender_script.py -- --json <path> --output <path>
"""

import sys
import os
import argparse
import json
import math

# Ensure src/ is on the path so mannequin module can be imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import bpy
    from mathutils import Vector, Quaternion, Matrix
except ImportError:
    print("Error: This script must be run inside Blender.", file=sys.stderr)
    print("Usage: blender --background --python blender_script.py -- --json <path> --output <path>")
    sys.exit(1)


# ──────────────────────────────────────────────────────────────────────
# Argument Parsing
# ──────────────────────────────────────────────────────────────────────

def parse_args():
    """Parse arguments passed after -- separator in Blender CLI."""
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Blender mannequin GLB generator")
    parser.add_argument("--json", required=True, help="Path to keyframe JSON file")
    parser.add_argument("--output", required=True, help="Output GLB file path")
    parser.add_argument("--mesh-quality", choices=["athletic", "legacy"], default="athletic",
                        help="Mesh quality: 'athletic' (new lofted) or 'legacy' (old primitives)")
    return parser.parse_args(argv)


# ──────────────────────────────────────────────────────────────────────
# Scene Setup
# ──────────────────────────────────────────────────────────────────────

def setup_scene(fps, duration_seconds):
    """Clear scene and configure animation settings."""
    print("  [Blender] Clearing scene...")

    # Delete all existing objects
    bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = int(fps * duration_seconds)
    scene.frame_current = 0

    print(f"  [Blender] Scene: {fps} FPS, frames 0-{scene.frame_end}")


# ──────────────────────────────────────────────────────────────────────
# Armature Creation
# ──────────────────────────────────────────────────────────────────────

def create_armature():
    """Create full humanoid armature with EXT_skeleton_humanoid naming.

    Returns the armature object.
    """
    print("  [Blender] Creating armature...")

    arm_data = bpy.data.armatures.new("MannequinArmature")
    arm_obj = bpy.data.objects.new("Mannequin", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)

    # Enter Edit Mode to create bones
    bpy.ops.object.mode_set(mode='EDIT')
    bones = arm_data.edit_bones

    # ── Bone definitions ──
    # Format: (name, head_xyz, tail_xyz, parent_name, use_connect)
    # All coordinates in Blender Z-up space. Y = front/back, Z = up/down.
    # The figure faces -Y direction (standard Blender front).

    bone_defs = [
        # Root and spine chain
        ("hips",   (0, 0, 0.95),  (0, 0, 1.05),  None,           False),
        ("spine",  (0, 0, 1.05),  (0, 0, 1.20),  "hips",         True),
        ("chest",  (0, 0, 1.20),  (0, 0, 1.40),  "spine",        True),
        ("neck",   (0, 0, 1.40),  (0, 0, 1.50),  "chest",        True),
        ("head",   (0, 0, 1.50),  (0, 0, 1.70),  "neck",         True),

        # Left arm chain
        ("leftShoulder",  (0.05, 0, 1.38),  (0.18, 0, 1.38),  "chest",          False),
        ("leftUpperArm",  (0.18, 0, 1.38),  (0.48, 0, 1.38),  "leftShoulder",   True),
        ("leftLowerArm",  (0.48, 0, 1.38),  (0.73, 0, 1.38),  "leftUpperArm",   True),
        ("leftHand",      (0.73, 0, 1.38),  (0.81, 0, 1.38),  "leftLowerArm",   True),

        # Right arm chain
        ("rightShoulder", (-0.05, 0, 1.38), (-0.18, 0, 1.38), "chest",          False),
        ("rightUpperArm", (-0.18, 0, 1.38), (-0.48, 0, 1.38), "rightShoulder",  True),
        ("rightLowerArm", (-0.48, 0, 1.38), (-0.73, 0, 1.38), "rightUpperArm",  True),
        ("rightHand",     (-0.73, 0, 1.38), (-0.81, 0, 1.38), "rightLowerArm",  True),

        # Left leg chain
        ("leftUpperLeg",  (0.10, 0, 0.95),  (0.10, 0, 0.52),  "hips",           False),
        ("leftLowerLeg",  (0.10, 0, 0.52),  (0.10, 0, 0.07),  "leftUpperLeg",   True),
        ("leftFoot",      (0.10, 0, 0.07),  (0.10, -0.12, 0.0), "leftLowerLeg", True),
        ("leftToes",      (0.10, -0.12, 0.0), (0.10, -0.20, 0.0), "leftFoot",   True),

        # Right leg chain
        ("rightUpperLeg", (-0.10, 0, 0.95), (-0.10, 0, 0.52), "hips",           False),
        ("rightLowerLeg", (-0.10, 0, 0.52), (-0.10, 0, 0.07), "rightUpperLeg",  True),
        ("rightFoot",     (-0.10, 0, 0.07), (-0.10, -0.12, 0.0), "rightLowerLeg", True),
        ("rightToes",     (-0.10, -0.12, 0.0), (-0.10, -0.20, 0.0), "rightFoot", True),

        # Left fingers (from leftHand)
        ("leftThumbProximal",   (0.81, 0.02, 1.38),  (0.84, 0.02, 1.38),  "leftHand", False),
        ("leftThumbDistal",     (0.84, 0.02, 1.38),  (0.87, 0.02, 1.38),  "leftThumbProximal", True),
        ("leftIndexProximal",   (0.81, 0.01, 1.39),  (0.85, 0.01, 1.39),  "leftHand", False),
        ("leftIndexDistal",     (0.85, 0.01, 1.39),  (0.89, 0.01, 1.39),  "leftIndexProximal", True),
        ("leftMiddleProximal",  (0.81, 0, 1.39),     (0.85, 0, 1.39),     "leftHand", False),
        ("leftMiddleDistal",    (0.85, 0, 1.39),     (0.89, 0, 1.39),     "leftMiddleProximal", True),
        ("leftRingProximal",    (0.81, -0.01, 1.39), (0.85, -0.01, 1.39), "leftHand", False),
        ("leftRingDistal",      (0.85, -0.01, 1.39), (0.89, -0.01, 1.39), "leftRingProximal", True),
        ("leftLittleProximal",  (0.81, -0.02, 1.39), (0.84, -0.02, 1.39), "leftHand", False),
        ("leftLittleDistal",    (0.84, -0.02, 1.39), (0.87, -0.02, 1.39), "leftLittleProximal", True),

        # Right fingers (from rightHand)
        ("rightThumbProximal",  (-0.81, 0.02, 1.38),  (-0.84, 0.02, 1.38),  "rightHand", False),
        ("rightThumbDistal",    (-0.84, 0.02, 1.38),  (-0.87, 0.02, 1.38),  "rightThumbProximal", True),
        ("rightIndexProximal",  (-0.81, 0.01, 1.39),  (-0.85, 0.01, 1.39),  "rightHand", False),
        ("rightIndexDistal",    (-0.85, 0.01, 1.39),  (-0.89, 0.01, 1.39),  "rightIndexProximal", True),
        ("rightMiddleProximal", (-0.81, 0, 1.39),     (-0.85, 0, 1.39),     "rightHand", False),
        ("rightMiddleDistal",   (-0.85, 0, 1.39),     (-0.89, 0, 1.39),     "rightMiddleProximal", True),
        ("rightRingProximal",   (-0.81, -0.01, 1.39), (-0.85, -0.01, 1.39), "rightHand", False),
        ("rightRingDistal",     (-0.85, -0.01, 1.39), (-0.89, -0.01, 1.39), "rightRingProximal", True),
        ("rightLittleProximal", (-0.81, -0.02, 1.39), (-0.84, -0.02, 1.39), "rightHand", False),
        ("rightLittleDistal",   (-0.84, -0.02, 1.39), (-0.87, -0.02, 1.39), "rightLittleProximal", True),
    ]

    # Create all bones
    for name, head, tail, parent_name, connect in bone_defs:
        bone = bones.new(name)
        bone.head = Vector(head)
        bone.tail = Vector(tail)
        if parent_name:
            bone.parent = bones[parent_name]
            bone.use_connect = connect

    bpy.ops.object.mode_set(mode='OBJECT')

    bone_count = len(arm_data.bones)
    print(f"  [Blender] Armature created: {bone_count} bones")
    return arm_obj


# ──────────────────────────────────────────────────────────────────────
# Material
# ──────────────────────────────────────────────────────────────────────

def create_material():
    """Create a single neutral gray material for the mannequin."""
    mat = bpy.data.materials.new(name="MannequinGray")
    # Blender 5.0 deprecated use_nodes (always True); set only on older versions
    if hasattr(mat, 'use_nodes') and not mat.use_nodes:
        try:
            mat.use_nodes = True
        except Exception:
            pass  # Already enabled or deprecated
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.5, 0.5, 0.55, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.8
    return mat


# ──────────────────────────────────────────────────────────────────────
# Mannequin Mesh Creation
# ──────────────────────────────────────────────────────────────────────

def create_mannequin_meshes(arm_obj, material):
    """Create geometric mesh parts for each body segment and bind to bones.

    Each mesh part gets:
    1. A vertex group with exact bone name
    2. All vertices assigned weight 1.0
    3. An Armature modifier pointing to the armature
    """
    print("  [Blender] Creating mannequin meshes...")

    # Helper: create a mesh part and bind it to a bone
    def make_part(name, bone_name, primitive_fn, **kwargs):
        """Create a primitive, bind it to a bone, and apply material."""
        primitive_fn(**kwargs)
        obj = bpy.context.active_object
        obj.name = name

        # Apply material
        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)

        # Create vertex group matching bone name exactly
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')

        # Add Armature modifier
        mod = obj.modifiers.new(name="Armature", type='ARMATURE')
        mod.object = arm_obj

        return obj

    # Access bone positions from the armature for alignment
    arm_data = arm_obj.data

    # ── Torso (hips to chest) ──
    # Center between hips tail and chest tail
    torso_center_z = (1.05 + 1.40) / 2.0  # ~1.225
    torso_height = 1.40 - 1.05  # 0.35
    make_part("Torso", "spine",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(0, 0, torso_center_z),
              scale=(0.30 / 2, 0.20 / 2, torso_height / 2))

    # ── Pelvis ──
    pelvis_center_z = (0.95 + 1.05) / 2.0  # 1.0
    make_part("Pelvis", "hips",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(0, 0, pelvis_center_z),
              scale=(0.30 / 2, 0.15 / 2, 0.10 / 2))

    # ── Head ──
    make_part("Head", "head",
              bpy.ops.mesh.primitive_uv_sphere_add,
              radius=0.10,
              segments=12,
              ring_count=8,
              location=(0, 0, 1.60))

    # ── Neck ──
    make_part("Neck", "neck",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.04,
              depth=0.10,
              vertices=8,
              location=(0, 0, 1.45))

    # ── Arms ──
    # Left upper arm: horizontal bone from (0.18, 0, 1.38) to (0.48, 0, 1.38)
    make_part("LeftUpperArm", "leftUpperArm",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.04,
              depth=0.30,
              vertices=8,
              location=(0.33, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # Left lower arm: from (0.48, 0, 1.38) to (0.73, 0, 1.38)
    make_part("LeftLowerArm", "leftLowerArm",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.035,
              depth=0.25,
              vertices=8,
              location=(0.605, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # Left hand
    make_part("LeftHand", "leftHand",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(0.77, 0, 1.38),
              scale=(0.08 / 2, 0.02 / 2, 0.04 / 2))

    # Right upper arm: from (-0.18, 0, 1.38) to (-0.48, 0, 1.38)
    make_part("RightUpperArm", "rightUpperArm",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.04,
              depth=0.30,
              vertices=8,
              location=(-0.33, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # Right lower arm: from (-0.48, 0, 1.38) to (-0.73, 0, 1.38)
    make_part("RightLowerArm", "rightLowerArm",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.035,
              depth=0.25,
              vertices=8,
              location=(-0.605, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # Right hand
    make_part("RightHand", "rightHand",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(-0.77, 0, 1.38),
              scale=(0.08 / 2, 0.02 / 2, 0.04 / 2))

    # ── Shoulders ──
    # Left shoulder: from (0.05, 0, 1.38) to (0.18, 0, 1.38)
    make_part("LeftShoulder", "leftShoulder",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.035,
              depth=0.13,
              vertices=8,
              location=(0.115, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # Right shoulder: from (-0.05, 0, 1.38) to (-0.18, 0, 1.38)
    make_part("RightShoulder", "rightShoulder",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.035,
              depth=0.13,
              vertices=8,
              location=(-0.115, 0, 1.38),
              rotation=(0, math.pi / 2, 0))

    # ── Legs ──
    # Left upper leg: from (0.10, 0, 0.95) to (0.10, 0, 0.52)
    upper_leg_len = 0.95 - 0.52  # 0.43
    make_part("LeftUpperLeg", "leftUpperLeg",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.06,
              depth=upper_leg_len,
              vertices=8,
              location=(0.10, 0, (0.95 + 0.52) / 2))

    # Left lower leg: from (0.10, 0, 0.52) to (0.10, 0, 0.07)
    lower_leg_len = 0.52 - 0.07  # 0.45
    make_part("LeftLowerLeg", "leftLowerLeg",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.05,
              depth=lower_leg_len,
              vertices=8,
              location=(0.10, 0, (0.52 + 0.07) / 2))

    # Left foot: a box extending forward
    make_part("LeftFoot", "leftFoot",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(0.10, -0.06, 0.025),
              scale=(0.08 / 2, 0.20 / 2, 0.05 / 2))

    # Left toes
    make_part("LeftToes", "leftToes",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(0.10, -0.16, 0.01),
              scale=(0.07 / 2, 0.08 / 2, 0.03 / 2))

    # Right upper leg: from (-0.10, 0, 0.95) to (-0.10, 0, 0.52)
    make_part("RightUpperLeg", "rightUpperLeg",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.06,
              depth=upper_leg_len,
              vertices=8,
              location=(-0.10, 0, (0.95 + 0.52) / 2))

    # Right lower leg: from (-0.10, 0, 0.52) to (-0.10, 0, 0.07)
    make_part("RightLowerLeg", "rightLowerLeg",
              bpy.ops.mesh.primitive_cylinder_add,
              radius=0.05,
              depth=lower_leg_len,
              vertices=8,
              location=(-0.10, 0, (0.52 + 0.07) / 2))

    # Right foot
    make_part("RightFoot", "rightFoot",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(-0.10, -0.06, 0.025),
              scale=(0.08 / 2, 0.20 / 2, 0.05 / 2))

    # Right toes
    make_part("RightToes", "rightToes",
              bpy.ops.mesh.primitive_cube_add,
              size=1.0,
              location=(-0.10, -0.16, 0.01),
              scale=(0.07 / 2, 0.08 / 2, 0.03 / 2))

    # ── Fingers ──
    finger_radius = 0.008

    # Left fingers
    left_finger_defs = [
        ("leftThumbProximal",  (0.81, 0.02, 1.38),  (0.84, 0.02, 1.38)),
        ("leftThumbDistal",    (0.84, 0.02, 1.38),  (0.87, 0.02, 1.38)),
        ("leftIndexProximal",  (0.81, 0.01, 1.39),  (0.85, 0.01, 1.39)),
        ("leftIndexDistal",    (0.85, 0.01, 1.39),  (0.89, 0.01, 1.39)),
        ("leftMiddleProximal", (0.81, 0, 1.39),     (0.85, 0, 1.39)),
        ("leftMiddleDistal",   (0.85, 0, 1.39),     (0.89, 0, 1.39)),
        ("leftRingProximal",   (0.81, -0.01, 1.39), (0.85, -0.01, 1.39)),
        ("leftRingDistal",     (0.85, -0.01, 1.39), (0.89, -0.01, 1.39)),
        ("leftLittleProximal", (0.81, -0.02, 1.39), (0.84, -0.02, 1.39)),
        ("leftLittleDistal",   (0.84, -0.02, 1.39), (0.87, -0.02, 1.39)),
    ]

    for bone_name, head, tail in left_finger_defs:
        h = Vector(head)
        t = Vector(tail)
        mid = (h + t) / 2
        length = (t - h).length
        make_part(bone_name + "_mesh", bone_name,
                  bpy.ops.mesh.primitive_cylinder_add,
                  radius=finger_radius,
                  depth=length,
                  vertices=6,
                  location=tuple(mid),
                  rotation=(0, math.pi / 2, 0))

    # Right fingers
    right_finger_defs = [
        ("rightThumbProximal",  (-0.81, 0.02, 1.38),  (-0.84, 0.02, 1.38)),
        ("rightThumbDistal",    (-0.84, 0.02, 1.38),  (-0.87, 0.02, 1.38)),
        ("rightIndexProximal",  (-0.81, 0.01, 1.39),  (-0.85, 0.01, 1.39)),
        ("rightIndexDistal",    (-0.85, 0.01, 1.39),  (-0.89, 0.01, 1.39)),
        ("rightMiddleProximal", (-0.81, 0, 1.39),     (-0.85, 0, 1.39)),
        ("rightMiddleDistal",   (-0.85, 0, 1.39),     (-0.89, 0, 1.39)),
        ("rightRingProximal",   (-0.81, -0.01, 1.39), (-0.85, -0.01, 1.39)),
        ("rightRingDistal",     (-0.85, -0.01, 1.39), (-0.89, -0.01, 1.39)),
        ("rightLittleProximal", (-0.81, -0.02, 1.39), (-0.84, -0.02, 1.39)),
        ("rightLittleDistal",   (-0.84, -0.02, 1.39), (-0.87, -0.02, 1.39)),
    ]

    for bone_name, head, tail in right_finger_defs:
        h = Vector(head)
        t = Vector(tail)
        mid = (h + t) / 2
        length = (t - h).length
        make_part(bone_name + "_mesh", bone_name,
                  bpy.ops.mesh.primitive_cylinder_add,
                  radius=finger_radius,
                  depth=length,
                  vertices=6,
                  location=tuple(mid),
                  rotation=(0, math.pi / 2, 0))

    # Count mesh objects
    mesh_count = sum(1 for obj in bpy.data.objects if obj.type == 'MESH')
    print(f"  [Blender] Mannequin created: {mesh_count} mesh parts")


# ──────────────────────────────────────────────────────────────────────
# Keyframe Application
# ──────────────────────────────────────────────────────────────────────

def _get_fcurves(action):
    """Get fcurves from an Action, handling both Blender 4.x and 5.0+ APIs.

    Blender 5.0 replaced action.fcurves with a layered action system:
    action.layers[0].strips[0].channelbags[0].fcurves
    """
    # Blender 4.x (legacy actions)
    if hasattr(action, 'fcurves'):
        return action.fcurves

    # Blender 5.0+ (layered actions)
    if hasattr(action, 'layers') and len(action.layers) > 0:
        layer = action.layers[0]
        if len(layer.strips) > 0:
            strip = layer.strips[0]
            if len(strip.channelbags) > 0:
                return strip.channelbags[0].fcurves

    return []


def apply_keyframes(arm_obj, keyframe_data):
    """Apply keyframe animation from JSON to armature pose bones.

    Sets quaternion rotation on each bone at each keyframe,
    then sets linear interpolation on all keyframe points.
    """
    print("  [Blender] Applying keyframes...")

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')

    # Set all bones to quaternion rotation mode
    for pose_bone in arm_obj.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'

    keyframes = keyframe_data["keyframes"]
    bones_animated = set()
    warnings = []

    for kf in keyframes:
        frame = kf["frame"]
        for bone_name, bone_data in kf["bones"].items():
            if bone_name not in arm_obj.pose.bones:
                if bone_name not in warnings:
                    print(f"  [Blender] Warning: bone '{bone_name}' not found in armature, skipping")
                    warnings.append(bone_name)
                continue

            pb = arm_obj.pose.bones[bone_name]
            rot = bone_data["rotation"]  # [w, x, y, z]
            pb.rotation_quaternion = Quaternion((rot[0], rot[1], rot[2], rot[3]))
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

            # Root motion: insert location keyframes if present
            if "location" in bone_data:
                loc = bone_data["location"]
                pb.location = Vector((loc[0], loc[1], loc[2]))
                pb.keyframe_insert(data_path="location", frame=frame)

            bones_animated.add(bone_name)

    # Set interpolation on ALL keyframe points (default LINEAR for backward compat)
    interp_mode = keyframe_data.get("interpolation", "LINEAR")
    if arm_obj.animation_data and arm_obj.animation_data.action:
        action = arm_obj.animation_data.action
        fcurves = _get_fcurves(action)
        for fcurve in fcurves:
            for kp in fcurve.keyframe_points:
                kp.interpolation = interp_mode
                if interp_mode == 'BEZIER':
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'

    bpy.ops.object.mode_set(mode='OBJECT')

    print(f"  [Blender] Keyframes applied: {len(keyframes)} frames, {len(bones_animated)} bones animated")


# ──────────────────────────────────────────────────────────────────────
# GLB Export
# ──────────────────────────────────────────────────────────────────────

def export_glb(output_path, apply_modifiers=False):
    """Export the scene as a GLB file with embedded animation."""
    print(f"  [Blender] Exporting GLB to: {output_path}")

    # Ensure output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # Strip .glb extension if present (Blender adds it)
    filepath = output_path
    if filepath.lower().endswith(".glb"):
        filepath = filepath[:-4]

    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_animations=True,
        export_skins=True,
        export_nla_strips=False,
        export_frame_range=True,
        export_frame_step=1,
        export_force_sampling=True,
        export_current_frame=False,
        export_apply=apply_modifiers,
    )

    # Verify the file was created
    if os.path.isfile(output_path):
        size_kb = os.path.getsize(output_path) / 1024
        print(f"  [Blender] GLB exported successfully ({size_kb:.1f} KB)")
    else:
        raise RuntimeError(f"GLB export failed: file not found at {output_path}")


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────

def main():
    """Main entry point: parse args, build scene, animate, export."""
    args = parse_args()

    # Load keyframe JSON
    print("  [Blender] Loading keyframe data...")
    with open(args.json, "r", encoding="utf-8") as f:
        keyframe_data = json.load(f)

    fps = keyframe_data.get("fps", 30)
    duration = keyframe_data.get("duration_seconds", 3.5)

    print(f"  [Blender] Exercise: {keyframe_data.get('exercise', 'unknown')}")
    print(f"  [Blender] FPS: {fps}, Duration: {duration}s, Loop: {keyframe_data.get('loop', False)}")

    # Step 1: Setup scene
    setup_scene(fps, duration)

    # Step 2: Create armature
    arm_obj = create_armature()

    # Step 3: Create material and mannequin meshes
    material = create_material()
    if args.mesh_quality == "athletic":
        from mannequin import create_athletic_mannequin
        create_athletic_mannequin(arm_obj, material)
    else:
        create_mannequin_meshes(arm_obj, material)

    # Step 4: Apply keyframes
    apply_keyframes(arm_obj, keyframe_data)

    # Step 5: Export GLB
    # Athletic mode uses export_apply=True so the exporter applies SUBSURF
    # while keeping Armature as the glTF skin
    export_glb(args.output, apply_modifiers=(args.mesh_quality == "athletic"))

    print("  [Blender] Done!")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"  [Blender] FATAL ERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
