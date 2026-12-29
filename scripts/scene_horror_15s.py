import argparse
import math
import os
import sys
import bpy
from mathutils import Vector, Euler


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=24)
    p.add_argument("--out", type=str, default="out_frames")
    p.add_argument("--res", type=str, default="1080x1920")
    p.add_argument("--samples", type=int, default=28)
    p.add_argument("--glb", type=str, default="")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_smooth(obj):
    if obj.type != 'MESH':
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def make_clay_skin_mat(name="ClaySkin"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.48, 0.28, 0.17, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.28
        bsdf.inputs["Subsurface Scale"].default_value = 0.035
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.22

    # Procedural skin pores + clay/wrinkle texture
    tex_coord = nodes.new("ShaderNodeTexCoord")
    noise1 = nodes.new("ShaderNodeTexNoise")
    noise1.inputs["Scale"].default_value = 28.0
    noise1.inputs["Detail"].default_value = 8.0
    noise1.inputs["Roughness"].default_value = 0.65

    noise2 = nodes.new("ShaderNodeTexNoise")
    noise2.inputs["Scale"].default_value = 7.5
    noise2.inputs["Detail"].default_value = 5.0

    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.inputs["A"].default_value = (0.50, 0.30, 0.18, 1.0)
    mix_col.inputs["B"].default_value = (0.28, 0.15, 0.09, 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.008

    links.new(tex_coord.outputs["Object"], noise1.inputs["Vector"])
    links.new(tex_coord.outputs["Object"], noise2.inputs["Vector"])
    links.new(noise2.outputs["Fac"], mix_col.inputs["Factor"])
    links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    links.new(noise1.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_simple_mat(name, color, roughness=0.75, metallic=0.0, emission=None, emission_strength=0.0, bump_scale=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if bump_scale > 0:
        tc = nodes.new("ShaderNodeTexCoord")
        n = nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = bump_scale
        n.inputs["Detail"].default_value = 6.0
        b = nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = 0.25
        links.new(tc.outputs["Object"], n.inputs["Vector"])
        links.new(n.outputs["Fac"], b.inputs["Height"])
        links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_eye_materials():
    """Sclera + Animated Iris material that transitions from human brown to glowing molten-yellow Pishach eyes!"""
    sclera = bpy.data.materials.new("ScleraMat")
    sclera.use_nodes = True
    s_bsdf = sclera.node_tree.nodes.get("Principled BSDF")
    s_bsdf.inputs["Base Color"].default_value = (0.88, 0.84, 0.78, 1.0)
    s_bsdf.inputs["Roughness"].default_value = 0.08
    if "Coat Weight" in s_bsdf.inputs:
        s_bsdf.inputs["Coat Weight"].default_value = 1.0

    # Keyframe sclera turning pitch-black at frame 245 -> 275!
    s_bsdf.inputs["Base Color"].keyframe_insert(data_path="default_value", frame=240)
    s_bsdf.inputs["Base Color"].default_value = (0.015, 0.012, 0.01, 1.0)
    s_bsdf.inputs["Base Color"].keyframe_insert(data_path="default_value", frame=275)

    iris = bpy.data.materials.new("IrisMat")
    iris.use_nodes = True
    i_bsdf = iris.node_tree.nodes.get("Principled BSDF")
    i_bsdf.inputs["Base Color"].default_value = (0.20, 0.09, 0.03, 1.0)
    i_bsdf.inputs["Roughness"].default_value = 0.05
    if "Emission Color" in i_bsdf.inputs:
        i_bsdf.inputs["Emission Color"].default_value = (1.0, 0.78, 0.08, 1.0)
        i_bsdf.inputs["Emission Strength"].default_value = 0.0
        i_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=242)
        i_bsdf.inputs["Emission Strength"].default_value = 9.5
        i_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=280)
        i_bsdf.inputs["Emission Strength"].default_value = 13.0
        i_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=355)

    return sclera, iris


def build_stylized_character(rig_root):
    """Builds a stylized 3D Coraline/AKY-inspired horror bust with sculpted face, big glossy eyes, eyelids, shawl, and lip-sync jaw."""
    skin_mat = make_clay_skin_mat("ProtagSkin")
    hair_mat = make_simple_mat("HairMat", (0.035, 0.025, 0.02), roughness=0.55, bump_scale=35.0)
    shawl_mat = make_simple_mat("ShawlMat", (0.28, 0.045, 0.05), roughness=0.88, bump_scale=42.0)
    mouth_dark = make_simple_mat("MouthDark", (0.02, 0.008, 0.008), roughness=0.9)
    lip_mat = make_simple_mat("LipMat", (0.34, 0.14, 0.11), roughness=0.58)
    sclera_mat, iris_mat = make_eye_materials()
    pupil_mat = make_simple_mat("PupilMat", (0.005, 0.005, 0.005), roughness=0.05)

    # Head pivot (allows breathing & nervous head turns)
    head_pivot = bpy.data.objects.new("HeadPivot", None)
    bpy.context.collection.objects.link(head_pivot)
    head_pivot.parent = rig_root
    head_pivot.location = (0, 0, 1.55)

    # Sculpted stylized head mesh (deformed UV sphere with jawline & sunken cheeks)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.22, location=(0, 0, 0))
    head = bpy.context.active_object
    head.name = "ProtagHead"
    head.parent = head_pivot
    for v in head.data.vertices:
        x, y, z = v.co
        # Elongate vertically + taper chin + narrow gaunt cheeks
        z *= 1.24
        if z < 0:
            taper = 1.0 - min(0.45, abs(z) * 1.45)
            x *= taper
            y *= (0.95 - abs(z) * 0.25)
        # Subtle eye socket indentations on front (-Y)
        if y < -0.10 and -0.02 < z < 0.09:
            for ex in (-0.075, 0.075):
                d = math.hypot(x - ex, z - 0.03)
                if d < 0.068:
                    y += (0.068 - d) * 0.42
        # Cheekbone hollows
        if y < -0.04 and -0.12 < z < -0.01 and abs(x) > 0.08:
            x *= 0.90
        v.co = Vector((x, y, z))
    head.data.update()
    set_smooth(head)
    head.data.materials.append(skin_mat)

    # Sculpted Nose
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.032, location=(0, -0.205, -0.018))
    nose = bpy.context.active_object
    nose.scale = (0.72, 1.18, 1.45)
    nose.rotation_euler = (math.radians(-14), 0, 0)
    nose.parent = head_pivot
    set_smooth(nose)
    nose.data.materials.append(skin_mat)

    # Ears
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.038, location=(side * 0.205, 0.01, -0.01))
        ear = bpy.context.active_object
        ear.scale = (0.45, 0.72, 1.35)
        ear.parent = head_pivot
        set_smooth(ear)
        ear.data.materials.append(skin_mat)

    # Oversized Coraline/AKY-Style Expressive Glossy Eyes + Animated Eyelids!
    eye_pivots = []
    upper_lids = []
    brows = []
    for side in (-1, 1):
        ep = bpy.data.objects.new(f"EyePivot_{side}", None)
        bpy.context.collection.objects.link(ep)
        ep.parent = head_pivot
        ep.location = (side * 0.072, -0.172, 0.030)
        eye_pivots.append(ep)

        # Sclera sphere
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=20, radius=0.044, location=(0, 0, 0))
        eball = bpy.context.active_object
        eball.parent = ep
        set_smooth(eball)
        eball.data.materials.append(sclera_mat)

        # Iris disc on front of eyeball
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.024, location=(0, -0.036, 0))
        iris = bpy.context.active_object
        iris.scale = (1.0, 0.35, 1.0)
        iris.parent = ep
        set_smooth(iris)
        iris.data.materials.append(iris_mat)

        # Pupil
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.011, location=(0, -0.043, 0))
        pup = bpy.context.active_object
        pup.scale = (1.0, 0.3, 1.0)
        pup.parent = ep
        set_smooth(pup)
        pup.data.materials.append(pupil_mat)

        # Upper Eyelid (rotates for natural blink!)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.048, location=(side * 0.072, -0.172, 0.030))
        lid = bpy.context.active_object
        for v in lid.data.vertices:
            if v.co.z < 0.005:
                v.co.z = 0.005
        lid.data.update()
        lid.parent = head_pivot
        lid.rotation_euler = (math.radians(-42), 0, 0)
        set_smooth(lid)
        lid.data.materials.append(skin_mat)
        upper_lids.append(lid)

        # Expressive Eyebrow
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 0.072, -0.195, 0.092))
        brow = bpy.context.active_object
        brow.scale = (0.048, 0.014, 0.010)
        brow.rotation_euler = (0, side * math.radians(-14), side * math.radians(-10))
        brow.parent = head_pivot
        bpy.ops.object.modifier_add(type='SUBSURF')
        brow.modifiers["Subdivision"].levels = 2
        brow.modifiers["Subdivision"].render_levels = 2
        set_smooth(brow)
        brow.data.materials.append(hair_mat)
        brows.append(brow)

    # Lip-Sync Jaw & Mouth
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.036, location=(0, -0.185, -0.115))
    mouth_cav = bpy.context.active_object
    mouth_cav.scale = (1.15, 0.45, 0.35)
    mouth_cav.parent = head_pivot
    mouth_cav.data.materials.append(mouth_dark)

    bpy.ops.mesh.primitive_torus_add(major_radius=0.036, minor_radius=0.009, location=(0, -0.192, -0.115))
    lips = bpy.context.active_object
    lips.scale = (1.15, 0.48, 0.55)
    lips.rotation_euler = (math.radians(90), 0, 0)
    lips.parent = head_pivot
    set_smooth(lips)
    lips.data.materials.append(lip_mat)

    # Stylized Sculpted Hair Cap + Front Strands
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.232, location=(0, 0.015, 0.055))
    hair = bpy.context.active_object
    for v in hair.data.vertices:
        x, y, z = v.co
        z *= 1.15
        if z < -0.02 and y < 0.04:
            z = -0.02
        v.co = Vector((x, y, z))
    hair.data.update()
    hair.parent = head_pivot
    set_smooth(hair)
    hair.data.materials.append(hair_mat)

    # Draped Thick Maroon Shawl around Neck & Shoulders (exact Indian rural winter vibe!)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.21, minor_radius=0.095, location=(0, 0.01, 1.24))
    shawl_collar = bpy.context.active_object
    shawl_collar.scale = (1.28, 1.05, 0.85)
    shawl_collar.parent = rig_root
    set_smooth(shawl_collar)
    shawl_collar.data.materials.append(shawl_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.34, depth=0.65, location=(0, 0.02, 0.90))
    torso = bpy.context.active_object
    torso.scale = (1.15, 0.65, 1.0)
    torso.parent = rig_root
    set_smooth(torso)
    torso.data.materials.append(shawl_mat)

    # 3D Glossy Tear Drop (animates down left cheek in Shot 2!)
    tear_mat = make_simple_mat("TearMat", (0.85, 0.94, 1.0), roughness=0.02, metallic=0.1)
    if "Transmission Weight" in tear_mat.node_tree.nodes["Principled BSDF"].inputs:
        tear_mat.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.85
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.0085, location=(-0.068, -0.205, -0.012))
    tear = bpy.context.active_object
    tear.scale = (0.85, 0.65, 1.45)
    tear.parent = head_pivot
    set_smooth(tear)
    tear.data.materials.append(tear_mat)

    # Keyframe Tear Drop: hidden until frame 165, then rolls down cheek 165 -> 235!
    tear.scale = (0.001, 0.001, 0.001)
    tear.keyframe_insert("scale", frame=160)
    tear.location = (-0.068, -0.205, -0.012)
    tear.keyframe_insert("location", frame=160)
    tear.scale = (0.85, 0.65, 1.45)
    tear.keyframe_insert("scale", frame=172)
    tear.location = (-0.072, -0.195, -0.145)
    tear.keyframe_insert("location", frame=235)

    # Animate Head Breathing, Nervous Look-Around (Shot 1), Unblinking Freeze (Shot 2 & 3)
    head_pivot.rotation_euler = (0, 0, math.radians(-8))
    head_pivot.keyframe_insert("rotation_euler", frame=1)
    head_pivot.rotation_euler = (math.radians(3), 0, math.radians(10))
    head_pivot.keyframe_insert("rotation_euler", frame=55)
    head_pivot.rotation_euler = (math.radians(-2), 0, math.radians(-4))
    head_pivot.keyframe_insert("rotation_euler", frame=110)
    head_pivot.rotation_euler = (0, 0, 0)
    head_pivot.keyframe_insert("rotation_euler", frame=130)
    head_pivot.rotation_euler = (math.radians(-4), 0, 0)
    head_pivot.keyframe_insert("rotation_euler", frame=255)
    head_pivot.rotation_euler = (math.radians(4), 0, 0)
    head_pivot.keyframe_insert("rotation_euler", frame=355)

    # Eye Tracking + Single Blink at Frame 48 (then UNBLINKING for rest of video!)
    for ep in eye_pivots:
        ep.rotation_euler = (0, 0, math.radians(-10))
        ep.keyframe_insert("rotation_euler", frame=1)
        ep.rotation_euler = (0, 0, math.radians(12))
        ep.keyframe_insert("rotation_euler", frame=50)
        ep.rotation_euler = (math.radians(-8), 0, math.radians(4))
        ep.keyframe_insert("rotation_euler", frame=140)
        ep.rotation_euler = (0, 0, 0)
        ep.keyframe_insert("rotation_euler", frame=245)

    for lid in upper_lids:
        lid.rotation_euler = (math.radians(-42), 0, 0)
        lid.keyframe_insert("rotation_euler", frame=44)
        lid.rotation_euler = (math.radians(22), 0, 0)  # Closed blink
        lid.keyframe_insert("rotation_euler", frame=48)
        lid.rotation_euler = (math.radians(-42), 0, 0)  # Wide open unblinking!
        lid.keyframe_insert("rotation_euler", frame=52)
        lid.rotation_euler = (math.radians(-50), 0, 0)  # Terrified wide stare!
        lid.keyframe_insert("rotation_euler", frame=180)

    # Subtle fearful breathing lip-tremor / whisper motion
    for f in range(1, 361, 8):
        amp = 0.55 + (0.28 * abs(math.sin(f * 0.25)) if f < 120 else 0.06)
        lips.scale = (1.15, 0.48, amp)
        lips.keyframe_insert("scale", frame=f)

    return head_pivot


def build_environment_and_diya():
    """Mud village wall + cracked earth + animated rising 3D brass diya + flickering flame + volumetric fog."""
    mud_mat = make_simple_mat("MudWall", (0.14, 0.08, 0.05), roughness=0.92, bump_scale=18.0)
    diya_mat = make_simple_mat("DiyaClay", (0.35, 0.14, 0.06), roughness=0.65, bump_scale=25.0)
    flame_mat = make_simple_mat("FlameMat", (1.0, 0.65, 0.12), roughness=0.1, emission=(1.0, 0.62, 0.08), emission_strength=28.0)
    claw_mat = make_simple_mat("ClawSkin", (0.26, 0.24, 0.20), roughness=0.85, bump_scale=30.0)

    # Background mud wall
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 1.35, 1.6), rotation=(math.radians(90), 0, 0))
    wall = bpy.context.active_object
    wall.data.materials.append(mud_mat)

    # Animated Rising Skeletal Hand + Brass Diya (Enters in Shot 2: Frames 121 -> 240!)
    diya_pivot = bpy.data.objects.new("DiyaPivot", None)
    bpy.context.collection.objects.link(diya_pivot)
    diya_pivot.location = (0.18, -0.52, 0.95)

    # Clay Diya Bowl
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.065, location=(0, 0, 0))
    bowl = bpy.context.active_object
    for v in bowl.data.vertices:
        if v.co.z > 0.0:
            v.co.z = 0.0
    bowl.data.update()
    bowl.parent = diya_pivot
    set_smooth(bowl)
    bowl.data.materials.append(diya_mat)

    # Glowing Flame Tear-Shape
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.020, location=(0, 0, 0.032))
    flame = bpy.context.active_object
    flame.scale = (0.65, 0.65, 1.95)
    flame.parent = diya_pivot
    set_smooth(flame)
    flame.data.materials.append(flame_mat)

    # Gaunt Clawed Fingers holding the diya from underneath
    for i, ang in enumerate((-0.45, -0.15, 0.18, 0.48)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.008, depth=0.14,
                                            location=(math.sin(ang) * 0.055, -0.02, -0.06))
        finger = bpy.context.active_object
        finger.rotation_euler = (math.radians(28), math.radians(-ang * 30), 0)
        finger.parent = diya_pivot
        set_smooth(finger)
        finger.data.materials.append(claw_mat)

    # Flickering Diya Point Light attached to DiyaPivot
    l_data = bpy.data.lights.new("DiyaLight", type='POINT')
    l_data.color = (1.0, 0.56, 0.16)
    l_data.energy = 18.0
    l_data.shadow_soft_size = 0.08
    diya_light = bpy.data.objects.new("DiyaLight", l_data)
    bpy.context.collection.objects.link(diya_light)
    diya_light.parent = diya_pivot
    diya_light.location = (0, 0, 0.06)

    # Animate Diya rising right in front of protagonist's eyes in Shot 2!
    diya_pivot.location = (0.28, -0.58, 0.92)
    diya_pivot.keyframe_insert("location", frame=1)
    diya_pivot.location = (0.22, -0.52, 1.02)
    diya_pivot.keyframe_insert("location", frame=118)
    diya_pivot.location = (0.09, -0.44, 1.44)  # Right near eyes!
    diya_pivot.keyframe_insert("location", frame=155)
    diya_pivot.location = (0.07, -0.42, 1.46)
    diya_pivot.keyframe_insert("location", frame=240)
    diya_pivot.location = (0.25, -0.60, 0.85)  # Drops away for dark Pishach reveal!
    diya_pivot.keyframe_insert("location", frame=252)

    # Flicker diya energy smoothly across all 360 frames
    for f in range(1, 361, 4):
        base = 22.0 if f < 245 else 4.5
        l_data.energy = base + math.sin(f * 0.9) * 3.5 + math.cos(f * 2.1) * 2.0
        l_data.keyframe_insert("energy", frame=f)

    # Cold Indigo Moonlight Rim Light from back-left
    moon_data = bpy.data.lights.new("MoonRim", type='AREA')
    moon_data.color = (0.28, 0.50, 1.0)
    moon_data.energy = 65.0
    moon_data.size = 1.6
    moon_light = bpy.data.objects.new("MoonRim", moon_data)
    bpy.context.collection.objects.link(moon_light)
    moon_light.location = (-1.4, 0.65, 2.35)
    moon_light.rotation_euler = (math.radians(52), 0, math.radians(-128))

    # Subtle World Volumetric Night Mist
    world = bpy.data.worlds.new("HorrorWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    wl = world.node_tree.links
    bg = wn.get("Background")
    bg.inputs["Color"].default_value = (0.008, 0.014, 0.028, 1.0)
    bg.inputs["Strength"].default_value = 0.35


def setup_camera_and_render(args):
    cam_data = bpy.data.cameras.new("HorrorCam")
    cam_data.lens = 52.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 1.05
    cam_data.dof.aperture_fstop = 2.4
    cam = bpy.data.objects.new("HorrorCam", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    # 3 Animated Camera Shots (0-5s Dolly-In, 5-10s Extreme Close-Up Diya Test, 10-15s Pishach Eye Punch-In)
    cam.location = (0.0, -1.55, 1.56)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.keyframe_insert("location", frame=1)
    cam.location = (0.0, -1.18, 1.56)
    cam.keyframe_insert("location", frame=120)

    # Shot 2: Tight close-up on eyes + rising diya
    cam.location = (0.02, -0.96, 1.56)
    cam.keyframe_insert("location", frame=121)
    cam.location = (0.0, -0.82, 1.57)
    cam.keyframe_insert("location", frame=240)

    # Shot 3: Creeping Horror Punch-In for Glowing Pishach Eyes!
    cam.location = (0.0, -0.92, 1.57)
    cam.keyframe_insert("location", frame=241)
    cam.location = (0.0, -0.74, 1.58)
    cam.keyframe_insert("location", frame=360)

    # Cycles CPU + OpenImageDenoise (OIDN) + Compositor Glare for Glowing Eyes!
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2

    w, h = [int(x) for x in args.res.lower().split("x")]
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'

    # Compositor Fog Glow Glare (makes diya flame & yellow Pishach eyes glow cinematically!)
    scene.use_nodes = True
    cn = scene.node_tree.nodes
    cl = scene.node_tree.links
    rl = cn.get("Render Layers")
    comp = cn.get("Composite")
    glare = cn.new("CompositorNodeGlare")
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'MEDIUM'
    glare.threshold = 1.2
    glare.size = 7
    cl.new(rl.outputs["Image"], glare.inputs["Image"])
    cl.new(glare.outputs["Image"], comp.inputs["Image"])


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    clear_scene()

    rig_root = bpy.data.objects.new("CharacterRoot", None)
    bpy.context.collection.objects.link(rig_root)

    if args.glb and os.path.exists(args.glb):
        bpy.ops.import_scene.gltf(filepath=args.glb)
    else:
        build_stylized_character(rig_root)

    build_environment_and_diya()
    setup_camera_and_render(args)

    scene = bpy.context.scene
    scene.frame_start = args.start
    scene.frame_end = args.end
    scene.render.filepath = os.path.join(args.out, "frame_")
    bpy.ops.render.render(animation=True)
    print(f"DONE rendering frames {args.start}..{args.end}")


if __name__ == "__main__":
    main()
