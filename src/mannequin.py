"""
Athletic-definition mannequin mesh generator using BMesh cross-section lofting.

Generates an androgynous mannequin with visible muscle groups, organic silhouette,
and smooth joint deformation via multi-bone vertex weighting.

All mesh generation uses BMesh: cross-section profiles are lofted into quad meshes,
then Catmull-Clark subdivision + smooth shading produce the final surface.
"""

import math

import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion


# ──────────────────────────────────────────────────────────────────────
# Math Utilities
# ──────────────────────────────────────────────────────────────────────

def smoothstep(edge0, edge1, x):
    """Hermite smoothstep interpolation, clamped to [0,1]."""
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0))) if edge1 != edge0 else 0.0
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    """Linear interpolation between scalars."""
    return a + (b - a) * t


def lerp_vec(a, b, t):
    """Linear interpolation between Vector objects."""
    return a + (b - a) * t


# ──────────────────────────────────────────────────────────────────────
# Core BMesh Functions
# ──────────────────────────────────────────────────────────────────────

def make_profile(center, normal, up, n_verts, radius_func):
    """Generate a ring of vertices perpendicular to a path direction.

    Args:
        center: Vector - center point of the ring
        normal: Vector - direction the path is heading (ring is perpendicular to this)
        up: Vector - reference up direction for orienting the ring
        n_verts: int - number of vertices in the ring
        radius_func: callable(angle) -> float - radius at each angle (0 to 2*pi)

    Returns:
        list of Vector - ring vertex positions
    """
    normal = normal.normalized()
    # Build local coordinate frame perpendicular to normal
    # right = up x normal, then recompute up to ensure orthogonality
    right = up.cross(normal)
    if right.length < 1e-6:
        # normal is parallel to up, pick arbitrary perpendicular
        alt = Vector((1, 0, 0)) if abs(normal.z) > 0.9 else Vector((0, 0, 1))
        right = alt.cross(normal)
    right.normalize()
    local_up = normal.cross(right)
    local_up.normalize()

    verts = []
    for i in range(n_verts):
        angle = 2.0 * math.pi * i / n_verts
        r = radius_func(angle)
        offset = right * (math.cos(angle) * r) + local_up * (math.sin(angle) * r)
        verts.append(center + offset)
    return verts


def loft_profiles(bm, profiles, cap_start=True, cap_end=True):
    """Connect rings of vertices with quad faces, optionally cap ends.

    Args:
        bm: BMesh object
        profiles: list of list of Vector - each inner list is a ring of positions
        cap_start: bool - cap the first ring with a triangle fan
        cap_end: bool - cap the last ring with a triangle fan

    Returns:
        list of list of BMVert - the created vertex rings (for weight assignment)
    """
    if len(profiles) < 2:
        return []

    n_verts = len(profiles[0])
    # Create all vertices
    vert_rings = []
    for ring_positions in profiles:
        ring = []
        for pos in ring_positions:
            v = bm.verts.new(pos)
            ring.append(v)
        vert_rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Create quad faces between adjacent rings
    for i in range(len(vert_rings) - 1):
        ring_a = vert_rings[i]
        ring_b = vert_rings[i + 1]
        for j in range(n_verts):
            j_next = (j + 1) % n_verts
            # Quad: a[j], a[j+1], b[j+1], b[j]
            try:
                bm.faces.new([ring_a[j], ring_a[j_next], ring_b[j_next], ring_b[j]])
            except ValueError:
                pass  # Skip duplicate faces

    # Cap start with triangle fan
    if cap_start and len(vert_rings[0]) >= 3:
        center_pos = Vector((0, 0, 0))
        for v in vert_rings[0]:
            center_pos += v.co
        center_pos /= len(vert_rings[0])
        center_v = bm.verts.new(center_pos)
        ring = vert_rings[0]
        for j in range(n_verts):
            j_next = (j + 1) % n_verts
            try:
                bm.faces.new([center_v, ring[j_next], ring[j]])
            except ValueError:
                pass
        # Add center vert to the first ring for weighting
        vert_rings[0].append(center_v)

    # Cap end with triangle fan
    if cap_end and len(vert_rings[-1]) >= 3:
        center_pos = Vector((0, 0, 0))
        for v in vert_rings[-1]:
            center_pos += v.co
        center_pos /= len(vert_rings[-1])
        center_v = bm.verts.new(center_pos)
        ring = vert_rings[-1]
        for j in range(n_verts):
            j_next = (j + 1) % n_verts
            try:
                bm.faces.new([center_v, ring[j], ring[j_next]])
            except ValueError:
                pass
        vert_rings[-1].append(center_v)

    # Update vertex indices after all verts are created
    bm.verts.index_update()

    return vert_rings


def bmesh_to_object(bm, name, material):
    """Convert BMesh to a Blender mesh object with material.

    Args:
        bm: BMesh - the mesh data
        name: str - object name
        material: bpy.types.Material

    Returns:
        bpy.types.Object - the created mesh object
    """
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    if material:
        obj.data.materials.append(material)

    return obj


def apply_zone_weights(obj, vert_rings, weight_maps, arm_obj):
    """Assign per-ring bone weights with smoothstep falloff at joints.

    Args:
        obj: Blender mesh object
        vert_rings: list of list of BMVert indices (from loft_profiles, converted)
        weight_maps: list of dict - one per ring, mapping bone_name -> weight
        arm_obj: armature object for the Armature modifier
    """
    # Collect all bone names used
    all_bones = set()
    for wm in weight_maps:
        all_bones.update(wm.keys())

    # Create vertex groups for each bone
    for bone_name in sorted(all_bones):
        if bone_name not in obj.vertex_groups:
            obj.vertex_groups.new(name=bone_name)

    # Assign weights per ring
    for ring_idx, ring_verts in enumerate(vert_rings):
        if ring_idx >= len(weight_maps):
            break
        weights = weight_maps[ring_idx]
        for bone_name, weight in weights.items():
            if weight > 0.0:
                vg = obj.vertex_groups[bone_name]
                vg.add(ring_verts, weight, 'REPLACE')

    # Add Armature modifier
    mod = obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = arm_obj


def add_subdivision(obj):
    """Add Catmull-Clark subdivision surface modifier (level 1)."""
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = 1
    mod.render_levels = 1
    mod.subdivision_type = 'CATMULL_CLARK'


def set_smooth_shading(obj):
    """Enable smooth shading on all faces."""
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True


def build_zone_mesh(name, profiles, weight_maps, arm_obj, material,
                    n_verts_per_ring, cap_start=True, cap_end=True):
    """Unified zone builder: loft profiles, apply weights, subdiv, smooth.

    Args:
        name: str - object name
        profiles: list of list of Vector - ring positions
        weight_maps: list of dict - bone weights per ring
        arm_obj: armature object
        material: material
        n_verts_per_ring: int - expected verts per ring (for validation)
        cap_start/cap_end: bool - whether to cap ends

    Returns:
        bpy.types.Object
    """
    bm = bmesh.new()
    vert_rings = loft_profiles(bm, profiles, cap_start=cap_start, cap_end=cap_end)

    # Convert BMVert references to vertex indices before freeing bmesh
    vert_index_rings = []
    for ring in vert_rings:
        vert_index_rings.append([v.index for v in ring])

    obj = bmesh_to_object(bm, name, material)

    # Add subdivision BEFORE armature so modifier stack is: SUBSURF → Armature
    add_subdivision(obj)
    apply_zone_weights(obj, vert_index_rings, weight_maps, arm_obj)
    set_smooth_shading(obj)

    return obj


def compute_blend_weights(t, joints, bone_names):
    """Compute bone weights for a parameter t along a chain.

    Args:
        t: float in [0, 1] - position along the chain
        joints: list of (t_value, blend_half_width) - joint transition points
        bone_names: list of str - bone names (len = len(joints) + 1)

    Returns:
        dict mapping bone_name -> weight
    """
    n_bones = len(bone_names)
    weights = {name: 0.0 for name in bone_names}

    if n_bones == 1:
        weights[bone_names[0]] = 1.0
        return weights

    # Find which segment we're in
    # joints define boundaries between segments
    segment = 0
    for i, (jt, _) in enumerate(joints):
        if t >= jt:
            segment = i + 1

    # Check if we're in a blend zone
    for i, (jt, half_w) in enumerate(joints):
        if abs(t - jt) < half_w:
            # In blend zone between bone i and bone i+1
            blend_t = smoothstep(jt - half_w, jt + half_w, t)
            weights[bone_names[i]] = 1.0 - blend_t
            weights[bone_names[i + 1]] = blend_t
            return weights

    # Not in any blend zone — 100% to the current segment's bone
    segment = min(segment, n_bones - 1)
    weights[bone_names[segment]] = 1.0
    return weights


# ──────────────────────────────────────────────────────────────────────
# Zone Builders
# ──────────────────────────────────────────────────────────────────────

def _torso_radius(angle, z, z_min, z_max):
    """Compute torso cross-section radius at height z and angle.

    Angles: 0=right, pi/2=front, pi=left, 3pi/2=back
    """
    t = (z - z_min) / (z_max - z_min)  # 0=bottom (hips), 1=top (chest)

    # Base width (X) and depth (Y) at this height
    # Pelvis: wide hips, narrower waist, expanding ribcage, shoulder width at top
    width_profile = [
        (0.00, 0.145),   # bottom of pelvis - wide
        (0.10, 0.150),   # gluteal shelf
        (0.20, 0.140),   # narrowing above hips
        (0.30, 0.120),   # waist
        (0.35, 0.115),   # narrow waist
        (0.50, 0.125),   # ribs start
        (0.65, 0.140),   # ribcage
        (0.80, 0.150),   # upper chest
        (0.90, 0.148),   # shoulder line
        (1.00, 0.140),   # top of chest
    ]

    depth_profile = [
        (0.00, 0.100),   # pelvis depth
        (0.10, 0.105),   # gluteal
        (0.20, 0.095),   # above hips
        (0.30, 0.085),   # waist
        (0.40, 0.090),   # lower ribs
        (0.60, 0.100),   # ribs
        (0.80, 0.105),   # chest
        (0.90, 0.110),   # pec shelf
        (1.00, 0.100),   # top
    ]

    def interp_profile(profile, param):
        if param <= profile[0][0]:
            return profile[0][1]
        if param >= profile[-1][0]:
            return profile[-1][1]
        for i in range(len(profile) - 1):
            if profile[i][0] <= param <= profile[i + 1][0]:
                seg_t = (param - profile[i][0]) / (profile[i + 1][0] - profile[i][0])
                return lerp(profile[i][1], profile[i + 1][1], seg_t)
        return profile[-1][1]

    w = interp_profile(width_profile, t)
    d = interp_profile(depth_profile, t)

    # Elliptical base radius
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    r = (w * d) / math.sqrt((d * cos_a) ** 2 + (w * sin_a) ** 2 + 1e-10)

    # Muscle detail overlays
    # Pectoral anterior bulge (front, upper chest)
    if 0.75 < t < 0.95:
        pec_t = smoothstep(0.75, 0.85, t) * smoothstep(0.95, 0.85, t)
        # Front-facing (angle near pi/2)
        front_factor = max(0, math.cos(angle - math.pi / 2))
        r += 0.012 * pec_t * front_factor ** 2

    # Linea alba groove (front center, vertical line)
    front_center = max(0, math.cos(angle - math.pi / 2))
    if front_center > 0.95 and 0.15 < t < 0.85:
        r -= 0.005 * (front_center - 0.95) / 0.05

    # Oblique lateral fullness (sides, waist area)
    if 0.25 < t < 0.50:
        oblique_t = smoothstep(0.25, 0.35, t) * smoothstep(0.50, 0.40, t)
        side_factor = abs(math.cos(angle))  # maximum at sides
        r += 0.006 * oblique_t * side_factor ** 2

    # Lat posterior-lateral bulge (back-sides, mid to upper)
    if 0.45 < t < 0.85:
        lat_t = smoothstep(0.45, 0.60, t) * smoothstep(0.85, 0.70, t)
        # Back-lateral (angle near pi +/- pi/4)
        back_lat = max(0, math.cos(angle - math.pi) * 0.7 + abs(math.cos(angle)) * 0.3)
        r += 0.008 * lat_t * max(0, back_lat)

    # Gluteal shelf (rear, bottom)
    if t < 0.15:
        glute_t = smoothstep(0.15, 0.05, t)
        back_factor = max(0, math.cos(angle - math.pi))
        r += 0.010 * glute_t * back_factor ** 2

    return r


def build_torso(arm_obj, material):
    """Zone 1: Torso (hips + spine + chest) — 14 profiles, 24 verts/ring."""
    n_verts = 24
    n_profiles = 14
    z_min, z_max = 0.95, 1.40
    up = Vector((0, 0, 1))
    normal = Vector((0, 0, 1))

    profiles = []
    weight_maps = []

    for i in range(n_profiles):
        t = i / (n_profiles - 1)
        z = lerp(z_min, z_max, t)
        center = Vector((0, 0, z))

        def radius_fn(angle, _z=z):
            return _torso_radius(angle, _z, z_min, z_max)

        ring = make_profile(center, normal, up, n_verts, radius_fn)
        profiles.append(ring)

        # Weight blending: hips(0-0.22), spine(0.22-0.56), chest(0.56-1.0)
        # Joints at t=0.22 (Z=1.05) and t=0.56 (Z=1.20)
        joints = [(0.22, 0.06), (0.56, 0.06)]
        bone_names = ["hips", "spine", "chest"]
        weights = compute_blend_weights(t, joints, bone_names)
        weight_maps.append(weights)

    return build_zone_mesh("Torso", profiles, weight_maps, arm_obj, material, n_verts)


def _neck_head_radius(angle, z, z_min, z_max):
    """Compute head/neck cross-section radius."""
    t = (z - z_min) / (z_max - z_min)  # 0=neck base, 1=top of head

    # Profile: flared neck base, narrow mid-neck, jaw, cranium, narrow top
    width_profile = [
        (0.00, 0.055),   # neck base (flared)
        (0.10, 0.042),   # mid neck
        (0.20, 0.038),   # upper neck
        (0.30, 0.045),   # jaw starts
        (0.38, 0.065),   # jaw widest
        (0.45, 0.070),   # cheekbone
        (0.55, 0.072),   # temple
        (0.65, 0.070),   # cranium
        (0.75, 0.068),   # upper cranium
        (0.85, 0.060),   # narrowing
        (0.95, 0.040),   # near top
        (1.00, 0.020),   # crown
    ]

    depth_profile = [
        (0.00, 0.045),   # neck base
        (0.10, 0.038),   # mid neck
        (0.20, 0.035),   # upper neck
        (0.30, 0.042),   # jaw
        (0.38, 0.060),   # face depth
        (0.50, 0.075),   # mid-head
        (0.60, 0.080),   # max depth (occipital)
        (0.70, 0.078),   # upper head
        (0.80, 0.070),   # narrowing
        (0.90, 0.055),   # near top
        (1.00, 0.025),   # crown
    ]

    def interp_profile(profile, param):
        if param <= profile[0][0]:
            return profile[0][1]
        if param >= profile[-1][0]:
            return profile[-1][1]
        for i in range(len(profile) - 1):
            if profile[i][0] <= param <= profile[i + 1][0]:
                seg_t = (param - profile[i][0]) / (profile[i + 1][0] - profile[i][0])
                return lerp(profile[i][1], profile[i + 1][1], seg_t)
        return profile[-1][1]

    w = interp_profile(width_profile, t)
    d = interp_profile(depth_profile, t)

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    r = (w * d) / math.sqrt((d * cos_a) ** 2 + (w * sin_a) ** 2 + 1e-10)

    # Occipital bulge (back of head, mid-upper region)
    if 0.50 < t < 0.75:
        occ_t = smoothstep(0.50, 0.60, t) * smoothstep(0.75, 0.65, t)
        back_factor = max(0, math.cos(angle - math.pi))
        r += 0.008 * occ_t * back_factor ** 2

    # Sternocleidomastoid hint (neck, anterior-lateral)
    if t < 0.25:
        scm_t = smoothstep(0.25, 0.10, t)
        # Anterior-lateral: between front and side
        al_factor = max(0, math.cos(angle - math.pi * 0.35)) + max(0, math.cos(angle - math.pi * 0.65))
        r += 0.003 * scm_t * al_factor * 0.5

    return r


def build_head_neck(arm_obj, material):
    """Zone 2: Head + Neck — 12 profiles, 20 verts/ring."""
    n_verts = 20
    n_profiles = 12
    z_min, z_max = 1.40, 1.70
    up = Vector((0, 0, 1))
    normal = Vector((0, 0, 1))

    profiles = []
    weight_maps = []

    for i in range(n_profiles):
        t = i / (n_profiles - 1)
        z = lerp(z_min, z_max, t)
        center = Vector((0, 0, z))

        def radius_fn(angle, _z=z):
            return _neck_head_radius(angle, _z, z_min, z_max)

        ring = make_profile(center, normal, up, n_verts, radius_fn)
        profiles.append(ring)

        # Joints at t=0.33 (Z≈1.50) — neck/head boundary
        joints = [(0.33, 0.08)]
        bone_names = ["neck", "head"]
        weights = compute_blend_weights(t, joints, bone_names)
        weight_maps.append(weights)

    return build_zone_mesh("HeadNeck", profiles, weight_maps, arm_obj, material, n_verts)


def _arm_radius(angle, t, is_left=True):
    """Compute arm cross-section radius at parameter t along the arm chain.

    t: 0=shoulder, 1=hand tip
    angle: 0=outward(+Z for horizontal arm), pi/2=forward(-Y), pi=inward(-Z), 3pi/2=backward(+Y)
    """
    # Segment boundaries
    # 0.00-0.15: shoulder/deltoid cap
    # 0.15-0.45: upper arm (bicep/tricep)
    # 0.45-0.75: forearm
    # 0.75-1.00: hand

    width_profile = [
        (0.00, 0.035),   # shoulder root
        (0.05, 0.055),   # deltoid cap peak
        (0.10, 0.050),   # deltoid taper
        (0.15, 0.044),   # upper arm start
        (0.25, 0.042),   # mid upper arm
        (0.35, 0.040),   # lower upper arm
        (0.45, 0.038),   # elbow area
        (0.50, 0.035),   # below elbow
        (0.55, 0.034),   # upper forearm
        (0.65, 0.028),   # mid forearm
        (0.73, 0.022),   # wrist
        (0.78, 0.020),   # wrist/hand transition
        (0.82, 0.035),   # palm width
        (0.90, 0.032),   # mid palm
        (1.00, 0.025),   # fingertip area
    ]

    depth_profile = [
        (0.00, 0.035),
        (0.05, 0.050),
        (0.10, 0.048),
        (0.15, 0.042),
        (0.25, 0.040),
        (0.35, 0.038),
        (0.45, 0.035),
        (0.50, 0.032),
        (0.55, 0.030),
        (0.65, 0.025),
        (0.73, 0.020),
        (0.78, 0.010),   # hand is flat
        (0.82, 0.012),
        (0.90, 0.011),
        (1.00, 0.010),
    ]

    def interp_profile(profile, param):
        if param <= profile[0][0]:
            return profile[0][1]
        if param >= profile[-1][0]:
            return profile[-1][1]
        for i in range(len(profile) - 1):
            if profile[i][0] <= param <= profile[i + 1][0]:
                seg_t = (param - profile[i][0]) / (profile[i + 1][0] - profile[i][0])
                return lerp(profile[i][1], profile[i + 1][1], seg_t)
        return profile[-1][1]

    w = interp_profile(width_profile, t)
    d = interp_profile(depth_profile, t)

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    r = (w * d) / math.sqrt((d * cos_a) ** 2 + (w * sin_a) ** 2 + 1e-10)

    # Deltoid superior bulge
    if 0.02 < t < 0.15:
        delt_t = smoothstep(0.02, 0.06, t) * smoothstep(0.15, 0.10, t)
        # Superior = outward (angle ~0)
        sup_factor = max(0, math.cos(angle))
        r += 0.010 * delt_t * sup_factor ** 2

    # Bicep anterior belly
    if 0.18 < t < 0.40:
        bi_t = smoothstep(0.18, 0.25, t) * smoothstep(0.40, 0.33, t)
        front_factor = max(0, math.cos(angle - math.pi / 2))
        r += 0.008 * bi_t * front_factor ** 2

    # Tricep posterior bulk
    if 0.18 < t < 0.42:
        tri_t = smoothstep(0.18, 0.26, t) * smoothstep(0.42, 0.35, t)
        back_factor = max(0, math.cos(angle - 3 * math.pi / 2))
        r += 0.006 * tri_t * back_factor ** 2

    # Forearm pronator mass near elbow
    if 0.45 < t < 0.60:
        pro_t = smoothstep(0.45, 0.50, t) * smoothstep(0.60, 0.55, t)
        r += 0.004 * pro_t

    return r


def build_arm(arm_obj, material, side="left"):
    """Zone 3/4: Arm — 24 profiles, 16 verts/ring.

    Args:
        side: "left" or "right"
    """
    n_verts = 16
    n_profiles = 24
    is_left = (side == "left")
    sign = 1.0 if is_left else -1.0

    # Arm path: X from shoulder root to hand end (horizontal at Z=1.38)
    x_start = 0.05 * sign  # shoulder root
    x_end = 0.81 * sign    # hand end
    z_arm = 1.38

    up = Vector((0, 0, 1))
    normal = Vector((sign, 0, 0))  # pointing outward along arm

    profiles = []
    weight_maps = []

    for i in range(n_profiles):
        t = i / (n_profiles - 1)
        x = lerp(x_start, x_end, t)
        center = Vector((x, 0, z_arm))

        def radius_fn(angle, _t=t):
            return _arm_radius(angle, _t, is_left)

        ring = make_profile(center, normal, up, n_verts, radius_fn)

        # Mirror: for right arm, ring winding is already correct since
        # normal is negative X, but we need to check
        if not is_left:
            ring = list(reversed(ring))

        profiles.append(ring)

        # Bone weight blending
        # Joint positions in t-space:
        # shoulder/upperArm boundary at t≈0.17 (X≈0.18)
        # upperArm/lowerArm boundary at t≈0.57 (X≈0.48)
        # lowerArm/hand boundary at t≈0.89 (X≈0.73)
        prefix = "left" if is_left else "right"
        bone_names = [
            f"{prefix}Shoulder",
            f"{prefix}UpperArm",
            f"{prefix}LowerArm",
            f"{prefix}Hand",
        ]
        joints = [(0.17, 0.04), (0.57, 0.04), (0.89, 0.03)]
        weights = compute_blend_weights(t, joints, bone_names)
        weight_maps.append(weights)

    name = f"{'Left' if is_left else 'Right'}Arm"
    return build_zone_mesh(name, profiles, weight_maps, arm_obj, material, n_verts)


def _leg_radius(angle, t):
    """Compute leg cross-section radius at parameter t.

    t: 0=hip, ~0.55=knee, ~0.85=ankle, 1.0=toes
    angle: 0=outward(+X for left leg), pi/2=front(-Y), pi=inward(-X), 3pi/2=back(+Y)
    """
    width_profile = [
        (0.00, 0.065),   # hip root
        (0.05, 0.072),   # upper thigh widest
        (0.15, 0.068),   # mid thigh
        (0.25, 0.062),   # lower mid thigh
        (0.35, 0.055),   # above knee
        (0.45, 0.048),   # knee area
        (0.50, 0.045),   # below knee
        (0.55, 0.050),   # calf widest
        (0.60, 0.048),   # mid calf
        (0.70, 0.038),   # lower calf
        (0.78, 0.030),   # ankle
        (0.82, 0.028),   # ankle/foot transition
        (0.86, 0.042),   # foot (wider)
        (0.92, 0.040),   # mid foot
        (0.96, 0.035),   # toes
        (1.00, 0.025),   # toe tips
    ]

    depth_profile = [
        (0.00, 0.065),
        (0.05, 0.070),
        (0.15, 0.065),
        (0.25, 0.058),
        (0.35, 0.050),
        (0.45, 0.044),
        (0.50, 0.042),
        (0.55, 0.045),
        (0.60, 0.040),
        (0.70, 0.032),
        (0.78, 0.028),
        (0.82, 0.025),
        (0.86, 0.025),   # foot is flat
        (0.92, 0.022),
        (0.96, 0.018),
        (1.00, 0.012),
    ]

    def interp_profile(profile, param):
        if param <= profile[0][0]:
            return profile[0][1]
        if param >= profile[-1][0]:
            return profile[-1][1]
        for i in range(len(profile) - 1):
            if profile[i][0] <= param <= profile[i + 1][0]:
                seg_t = (param - profile[i][0]) / (profile[i + 1][0] - profile[i][0])
                return lerp(profile[i][1], profile[i + 1][1], seg_t)
        return profile[-1][1]

    w = interp_profile(width_profile, t)
    d = interp_profile(depth_profile, t)

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    r = (w * d) / math.sqrt((d * cos_a) ** 2 + (w * sin_a) ** 2 + 1e-10)

    # Vastus lateralis (outer thigh)
    if 0.05 < t < 0.35:
        vl_t = smoothstep(0.05, 0.12, t) * smoothstep(0.35, 0.25, t)
        outer = max(0, math.cos(angle))
        r += 0.006 * vl_t * outer ** 2

    # Rectus femoris (front thigh)
    if 0.05 < t < 0.35:
        rf_t = smoothstep(0.05, 0.12, t) * smoothstep(0.35, 0.25, t)
        front = max(0, math.cos(angle - math.pi / 2))
        r += 0.005 * rf_t * front ** 2

    # VMO teardrop (inner thigh above knee)
    if 0.28 < t < 0.43:
        vmo_t = smoothstep(0.28, 0.33, t) * smoothstep(0.43, 0.38, t)
        inner_front = max(0, math.cos(angle - math.pi * 0.75))
        r += 0.005 * vmo_t * inner_front ** 2

    # Hamstring posterior bulk
    if 0.08 < t < 0.40:
        ham_t = smoothstep(0.08, 0.15, t) * smoothstep(0.40, 0.30, t)
        back = max(0, math.cos(angle - 3 * math.pi / 2))
        r += 0.006 * ham_t * back ** 2

    # Gastrocnemius diamond calf (medial + lateral heads)
    if 0.50 < t < 0.68:
        calf_t = smoothstep(0.50, 0.54, t) * smoothstep(0.68, 0.62, t)
        # Medial head (inner-back)
        med = max(0, math.cos(angle - math.pi * 1.25))
        # Lateral head (outer-back)
        lat = max(0, math.cos(angle - math.pi * 1.75))
        r += 0.008 * calf_t * (med ** 2 * 0.55 + lat ** 2 * 0.45)

    # Achilles taper (back of ankle)
    if 0.72 < t < 0.82:
        ach_t = smoothstep(0.72, 0.76, t) * smoothstep(0.82, 0.78, t)
        back = max(0, math.cos(angle - 3 * math.pi / 2))
        r -= 0.003 * ach_t * back

    return r


def build_leg(arm_obj, material, side="left"):
    """Zone 5/6: Leg — 26 profiles, 20 verts/ring.

    Path goes vertical (thigh/calf) then bends forward (foot/toes).
    """
    n_verts = 20
    n_profiles = 26
    is_left = (side == "left")
    sign = 1.0 if is_left else -1.0
    leg_x = 0.10 * sign

    # Define the path as a series of (x, y, z) waypoints with parameter t
    # t: 0=hip, 0.48=knee, 0.82=ankle, 0.90=mid-foot, 1.0=toes
    up_ref = Vector((0, -1, 0))  # forward is -Y in Blender

    profiles = []
    weight_maps = []

    for i in range(n_profiles):
        t = i / (n_profiles - 1)

        # Compute center position along the path
        if t <= 0.48:
            # Upper leg: Z from 0.95 down to 0.52
            seg_t = t / 0.48
            z = lerp(0.95, 0.52, seg_t)
            center = Vector((leg_x, 0, z))
            normal = Vector((0, 0, -1))  # pointing down
            up = Vector((0, -1, 0))
        elif t <= 0.82:
            # Lower leg: Z from 0.52 down to 0.07
            seg_t = (t - 0.48) / (0.82 - 0.48)
            z = lerp(0.52, 0.07, seg_t)
            center = Vector((leg_x, 0, z))
            normal = Vector((0, 0, -1))
            up = Vector((0, -1, 0))
        elif t <= 0.92:
            # Foot: bends from (leg_x, 0, 0.07) toward (leg_x, -0.12, 0.0)
            seg_t = (t - 0.82) / (0.92 - 0.82)
            z = lerp(0.07, 0.0, seg_t)
            y = lerp(0.0, -0.12, seg_t)
            center = Vector((leg_x, y, z))
            # Gradually transition normal from -Z to -Y
            nz = lerp(-1, -0.3, seg_t)
            ny = lerp(0, -0.95, seg_t)
            normal = Vector((0, ny, nz)).normalized()
            up = Vector((0, 0, 1)) if seg_t < 0.5 else Vector((0, -1, 0))
        else:
            # Toes: from (leg_x, -0.12, 0) to (leg_x, -0.20, 0)
            seg_t = (t - 0.92) / (1.0 - 0.92)
            y = lerp(-0.12, -0.20, seg_t)
            center = Vector((leg_x, y, 0.0))
            normal = Vector((0, -1, 0))
            up = Vector((0, 0, 1))

        def radius_fn(angle, _t=t):
            return _leg_radius(angle, _t)

        ring = make_profile(center, normal, up, n_verts, radius_fn)

        if not is_left:
            ring = list(reversed(ring))

        profiles.append(ring)

        # Bone weight blending
        prefix = "left" if is_left else "right"
        bone_names = [
            f"{prefix}UpperLeg",
            f"{prefix}LowerLeg",
            f"{prefix}Foot",
            f"{prefix}Toes",
        ]
        # Joints in t-space: knee≈0.48, ankle≈0.82, mid-foot≈0.92
        joints = [(0.48, 0.04), (0.82, 0.03), (0.92, 0.02)]
        weights = compute_blend_weights(t, joints, bone_names)
        weight_maps.append(weights)

    name = f"{'Left' if is_left else 'Right'}Leg"
    return build_zone_mesh(name, profiles, weight_maps, arm_obj, material, n_verts)


def build_fingers(arm_obj, material):
    """Build all 20 finger meshes — 3 profiles, 8 verts/ring each, tapered."""
    n_verts = 8
    finger_radius = 0.008
    thumb_scale = 1.3

    finger_defs = [
        # (bone_name, head, tail)
        # Left fingers
        ("leftThumbProximal",   (0.81, 0.02, 1.38),  (0.84, 0.02, 1.38)),
        ("leftThumbDistal",     (0.84, 0.02, 1.38),  (0.87, 0.02, 1.38)),
        ("leftIndexProximal",   (0.81, 0.01, 1.39),  (0.85, 0.01, 1.39)),
        ("leftIndexDistal",     (0.85, 0.01, 1.39),  (0.89, 0.01, 1.39)),
        ("leftMiddleProximal",  (0.81, 0, 1.39),     (0.85, 0, 1.39)),
        ("leftMiddleDistal",    (0.85, 0, 1.39),     (0.89, 0, 1.39)),
        ("leftRingProximal",    (0.81, -0.01, 1.39), (0.85, -0.01, 1.39)),
        ("leftRingDistal",      (0.85, -0.01, 1.39), (0.89, -0.01, 1.39)),
        ("leftLittleProximal",  (0.81, -0.02, 1.39), (0.84, -0.02, 1.39)),
        ("leftLittleDistal",    (0.84, -0.02, 1.39), (0.87, -0.02, 1.39)),
        # Right fingers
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

    objects = []
    for bone_name, head_pos, tail_pos in finger_defs:
        h = Vector(head_pos)
        t = Vector(tail_pos)
        direction = (t - h).normalized()
        length = (t - h).length

        is_thumb = "Thumb" in bone_name
        base_r = finger_radius * (thumb_scale if is_thumb else 1.0)

        # 3 profiles: base (thicker), middle, tip (thinner)
        up = Vector((0, 0, 1))
        bm = bmesh.new()

        ring_profiles = []
        for j in range(3):
            seg_t = j / 2.0  # 0, 0.5, 1.0
            center = h + direction * (length * seg_t)
            taper = lerp(1.0, 0.75, seg_t)  # taper toward tip
            r = base_r * taper

            def radius_fn(angle, _r=r):
                return _r

            ring = make_profile(center, direction, up, n_verts, radius_fn)
            ring_profiles.append(ring)

        vert_rings = loft_profiles(bm, ring_profiles, cap_start=True, cap_end=True)
        vert_index_rings = [[v.index for v in ring] for ring in vert_rings]

        obj = bmesh_to_object(bm, bone_name + "_mesh", material)

        # Single-bone binding (weight 1.0)
        vg = obj.vertex_groups.new(name=bone_name)
        all_verts = list(range(len(obj.data.vertices)))
        vg.add(all_verts, 1.0, 'REPLACE')

        mod = obj.modifiers.new(name="Armature", type='ARMATURE')
        mod.object = arm_obj

        set_smooth_shading(obj)
        objects.append(obj)

    return objects


# ──────────────────────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────────────────────

def create_athletic_mannequin(arm_obj, material):
    """Create the full athletic-definition mannequin.

    Replaces create_mannequin_meshes() with lofted, multi-bone-weighted zones.
    """
    print("  [Blender] Creating athletic mannequin meshes...")

    objects = []

    # Zone 1: Torso
    objects.append(build_torso(arm_obj, material))
    print("  [Blender]   Torso: done")

    # Zone 2: Head + Neck
    objects.append(build_head_neck(arm_obj, material))
    print("  [Blender]   Head/Neck: done")

    # Zones 3 & 4: Arms (left + right)
    objects.append(build_arm(arm_obj, material, side="left"))
    objects.append(build_arm(arm_obj, material, side="right"))
    print("  [Blender]   Arms: done")

    # Zones 5 & 6: Legs (left + right)
    objects.append(build_leg(arm_obj, material, side="left"))
    objects.append(build_leg(arm_obj, material, side="right"))
    print("  [Blender]   Legs: done")

    # Fingers (20 meshes)
    finger_objs = build_fingers(arm_obj, material)
    objects.extend(finger_objs)
    print(f"  [Blender]   Fingers: {len(finger_objs)} done")

    # Validation
    total_verts = sum(len(obj.data.vertices) for obj in objects)
    print(f"  [Blender] Athletic mannequin: {len(objects)} objects, {total_verts} vertices (pre-subdiv)")

    return objects
