import bpy
import math
from math import radians

OUT = 'A:/blender-projects/anim-reel/stopmotion/frames/f_'
FPS = 12
END = 48


def C(hexs):
    h = hexs.lstrip('#')
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def clay_mat(name, hexcol, rough=0.62, bump=0.3, scale=26):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*C(hexcol), 1)
    bsdf.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.3
    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = scale
    tex.inputs['Detail'].default_value = 8
    tex.inputs['Roughness'].default_value = 0.62
    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = bump
    bmp.inputs['Distance'].default_value = 0.03
    nt.links.new(tex.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def glow_mat(name, hexcol, strength=3.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*C(hexcol), 1)
    bsdf.inputs['Roughness'].default_value = 0.35
    bsdf.inputs['Emission Color'].default_value = (*C(hexcol), 1)
    bsdf.inputs['Emission Strength'].default_value = strength
    return m


def clayify(ob, strength=0.02, scale=0.45):
    tex = bpy.data.textures.new(ob.name + '_clay', 'CLOUDS')
    tex.noise_scale = scale
    tex.noise_depth = 2
    md = ob.modifiers.new('clay', 'DISPLACE')
    md.texture = tex
    md.strength = strength
    md.mid_level = 0.5
    return ob


def cube(name, loc, dims, mat, bevel=0.09, subs=1, clay=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        md = ob.modifiers.new('bev', 'BEVEL')
        md.width = bevel
        md.segments = 2
    if subs > 0:
        md = ob.modifiers.new('sub', 'SUBSURF')
        md.levels = subs
        md.render_levels = subs
    if clay > 0:
        clayify(ob, clay)
    ob.data.materials.append(mat)
    return ob


def ball(name, loc, radius, mat, scale=(1, 1, 1), seg=32, ring=16, clay=0.012):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=radius, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    if clay > 0:
        clayify(ob, clay, 0.35)
    ob.data.materials.append(mat)
    return ob


def disc(name, loc, radius, depth, mat, axis='Y', bevel=0.02):
    rot = (radians(90), 0, 0) if axis == 'Y' else ((0, radians(90), 0) if axis == 'X' else (0, 0, 0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    if bevel > 0:
        md = ob.modifiers.new('bev', 'BEVEL')
        md.width = bevel
        md.segments = 2
    ob.data.materials.append(mat)
    return ob


def rod(name, p1, p2, radius, mat, verts=24):
    import mathutils
    v1 = mathutils.Vector(p1)
    v2 = mathutils.Vector(p2)
    mid = (v1 + v2) / 2
    vec = v2 - v1
    length = vec.length
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=length, location=mid)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = vec.to_track_quat('Z', 'Y')
    ob.data.materials.append(mat)
    return ob


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def empty(name, loc):
    ob = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    return ob


def aim(ob, target):
    c = ob.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return c


# ---------------- scene reset ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
sc.render.fps = FPS
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 15
sc.render.filepath = OUT
sc.render.use_persistent_data = True
sc.eevee.taa_render_samples = 24

sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass

world = bpy.data.worlds.new('W')
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (*C('#2a2220'), 1)
bg.inputs[1].default_value = 0.45

# ---------------- materials ----------------
m_back = clay_mat('backdrop', '#efe3cb', 0.8, 0.1, 40)
m_table = clay_mat('table', '#b96a48', 0.72, 0.22, 18)
m_body = clay_mat('cam_body', '#2e6c68', 0.58, 0.35, 22)
m_dark = clay_mat('dark', '#1f2a38', 0.5, 0.3, 26)
m_reel = clay_mat('reel', '#e7b45a', 0.55, 0.3, 24)
m_reel_dark = clay_mat('reel_dark', '#a86a1c', 0.58, 0.3, 22)
m_red = clay_mat('red', '#c8402f', 0.6, 0.3, 24)
m_cream = clay_mat('cream', '#f4e9d4', 0.7, 0.28, 30)
m_skin = clay_mat('skin', '#e6b78c', 0.62, 0.25, 30)
m_hat = clay_mat('hat', '#2b4a6b', 0.62, 0.3, 24)
m_must = clay_mat('mustard', '#d9a13f', 0.6, 0.28, 24)
m_glass = glow_mat('glass', '#7fd8d2', 1.2)

# ---------------- set ----------------
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.6, 0))
table = bpy.context.object
table.name = 'table'
table.scale = (14, 11, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
table.data.materials.append(m_table)

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 3.2, 3.4), rotation=(radians(90), 0, 0))
back = bpy.context.object
back.name = 'backdrop'
back.scale = (16, 7.4, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
back.data.materials.append(m_back)

# camera body
cube('cam_base', (0, 0.55, 0.15), (1.3, 0.78, 0.3), m_dark, bevel=0.08, subs=1, clay=0.012)
cam_body = cube('cam_body', (0, 0.55, 0.78), (1.55, 0.95, 0.98), m_body, bevel=0.16, subs=2, clay=0.025)
# top plate
cube('cam_top', (0, 0.55, 1.28), (1.25, 0.8, 0.16), m_dark, bevel=0.06, subs=1, clay=0.015)
# lens barrel
disc('lens', (0, -0.05, 0.8), 0.34, 0.52, m_dark, axis='Y', bevel=0.03)
disc('lens_ring', (0, -0.33, 0.8), 0.4, 0.12, m_must, axis='Y', bevel=0.02)
disc('lens_glass', (0, -0.4, 0.8), 0.27, 0.03, m_glass, axis='Y', bevel=0.01)
# side crank
disc('crank', (0.86, 0.55, 0.82), 0.15, 0.07, m_must, axis='X', bevel=0.015)
rod('crank_arm', (0.9, 0.55, 0.82), (0.9, 0.68, 0.82), 0.035, m_dark)
ball('crank_knob', (0.9, 0.7, 0.82), 0.06, m_red, clay=0)

# reels
reel_parts = {}
for side, x in (('A', -0.62), ('B', 0.62)):
    base = empty('reel_' + side, (x, 0.55, 1.62))
    d = disc('reel_disk_' + side, (x, 0.55, 1.62), 0.44, 0.09, m_reel_dark, axis='Y', bevel=0.02)
    hub = disc('reel_hub_' + side, (x, 0.55, 1.62), 0.1, 0.16, m_red, axis='Y', bevel=0.01)
    parent_keep(d, base)
    parent_keep(hub, base)
    for k in range(4):
        sp = cube('spoke_%s_%d' % (side, k), (x, 0.515, 1.62), (0.8, 0.06, 0.1), m_reel,
                  bevel=0.01, subs=0, clay=0)
        sp.rotation_euler = (0, radians(k * 45), 0)
        parent_keep(sp, base)
    reel_parts[side] = base

# clapper
clap_base = cube('clap_base', (-1.78, -0.36, 0.06), (1.1, 0.64, 0.1), m_cream, bevel=0.04, subs=1, clay=0.012)
clap_pivot = empty('clap_pivot', (-1.78, -0.03, 0.15))
rod('clap_hinge', (-2.36, -0.03, 0.15), (-1.2, -0.03, 0.15), 0.055, m_must, verts=16)
clap_arm = cube('clap_arm', (-1.78, -0.19, 0.15), (1.1, 0.32, 0.08), m_red, bevel=0.03, subs=1, clay=0.01)
parent_keep(clap_arm, clap_pivot)
for k in range(4):
    st = cube('clap_stripe_%d' % k, (-2.18 + k * 0.28, -0.19, 0.195), (0.16, 0.33, 0.02), m_cream,
              bevel=0.005, subs=0, clay=0)
    parent_keep(st, clap_pivot)

# clay figure
fig_root = empty('fig_root', (1.92, 0.32, 0))
for i, sx in enumerate((-0.11, 0.11)):
    leg = rod('fig_leg_%d' % i, (1.92 + sx, 0.32, 0.02), (1.92 + sx, 0.32, 0.44), 0.078, m_hat)
    parent_keep(leg, fig_root)
body = ball('fig_body', (1.92, 0.32, 0.58), 0.27, m_red, scale=(1, 0.85, 1.25), clay=0.02)
parent_keep(body, fig_root)
head = ball('fig_head', (1.92, 0.32, 1.0), 0.19, m_skin, clay=0.012)
parent_keep(head, fig_root)
hat = ball('fig_hat', (1.92, 0.32, 1.13), 0.2, m_hat, scale=(1, 1, 0.42), clay=0.008)
parent_keep(hat, fig_root)
brim = disc('fig_brim', (1.92, 0.32, 1.09), 0.24, 0.03, m_hat, axis='Z', bevel=0.01)
parent_keep(brim, fig_root)
# eyes
for sx in (-0.06, 0.06):
    e = ball('fig_eye', (1.92 + sx, 0.14, 1.03), 0.018, m_dark, clay=0)
    parent_keep(e, fig_root)
# arm pivots
arm_r_pivot = empty('arm_r_pivot', (2.2, 0.32, 0.78))
arm_r = rod('fig_arm_r', (2.2, 0.32, 0.78), (2.2, 0.32, 0.42), 0.055, m_red)
parent_keep(arm_r, arm_r_pivot)
arm_l_pivot = empty('arm_l_pivot', (1.64, 0.32, 0.78))
arm_l = rod('fig_arm_l', (1.64, 0.32, 0.78), (1.64, 0.32, 0.42), 0.055, m_red)
parent_keep(arm_l, arm_l_pivot)

# clay CUT letters
bpy.ops.object.text_add(location=(0.62, -1.2, 0.02), rotation=(radians(90), 0, radians(-6)))
txt = bpy.context.object
txt.name = 'cut_text'
txt.data.body = 'CUT'
txt.data.size = 0.55
txt.data.extrude = 0.12
txt.data.bevel_depth = 0.025
txt.data.bevel_resolution = 3
txt.data.align_x = 'CENTER'
txt.data.align_y = 'BOTTOM_BASELINE'
bpy.ops.object.convert(target='MESH')
clayify(txt, 0.008, 0.2)
txt.data.materials.append(m_red)

# ---------------- lights ----------------
tgt = empty('light_tgt', (0, 0.4, 0.9))

def area(name, loc, energy, size, color, shape='SQUARE'):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = energy
    d.size = size
    d.color = C(color)
    d.shape = shape
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    aim(ob, tgt)
    return ob

area('key', (-3.4, -4.6, 5.4), 900, 4.2, '#ffd9b0')
area('fill', (4.6, -2.8, 3.2), 320, 5.0, '#a9c7ff')
area('rim', (0.6, 3.8, 4.6), 700, 3.0, '#ffbe86')

# ---------------- camera ----------------
cam_data = bpy.data.cameras.new('Camera')
cam_data.lens = 40
cam_data.sensor_width = 36
cam_data.dof.use_dof = True
cam_data.dof.focus_object = cam_body
cam_data.dof.aperture_fstop = 4.0
cam = bpy.data.objects.new('Camera', cam_data)
bpy.context.collection.objects.link(cam)
sc.camera = cam
aim_tgt = empty('aim_tgt', (0.15, 0.4, 0.86))
aim(cam, aim_tgt)

# ---------------- animation ----------------
def jit(f, seed, amp):
    return ((math.sin(f * 12.9898 + seed) * 43758.5453) % 1.0 - 0.5) * 2.0 * amp

sc.frame_start = 1
sc.frame_end = END

for f in range(1, END + 1):
    sc.frame_set(f)
    t = (f - 1) / (END - 1)
    ease = t * t * (3 - 2 * t)
    cx = -0.55 + 1.35 * ease + jit(f, 1.3, 0.012)
    cy = -6.8 + 0.25 * ease + jit(f, 2.7, 0.01)
    cz = 2.85 + 0.18 * ease + jit(f, 3.9, 0.012)
    cam.location = (cx, cy, cz)
    cam.keyframe_insert(data_path='location', frame=f)
    aim_tgt.location = (0.15 + jit(f, 4.4, 0.01), 0.4, 0.86 + jit(f, 5.1, 0.008))
    aim_tgt.keyframe_insert(data_path='location', frame=f)
    # reels spin, stepped
    reel_parts['A'].rotation_euler = (0, -radians(36) * (f - 1), 0)
    reel_parts['A'].keyframe_insert(data_path='rotation_euler', frame=f)
    reel_parts['B'].rotation_euler = (0, radians(30) * (f - 1), 0)
    reel_parts['B'].keyframe_insert(data_path='rotation_euler', frame=f)
    # waving arm, changes every 2 frames
    wave = -34 if ((f // 2) % 2 == 0) else 8
    arm_r_pivot.rotation_euler = (0, radians(wave), 0)
    arm_r_pivot.keyframe_insert(data_path='rotation_euler', frame=f)
    arm_l_pivot.rotation_euler = (0, radians(6 if (f // 3) % 2 else -4), 0)
    arm_l_pivot.keyframe_insert(data_path='rotation_euler', frame=f)
    # clapper snap at 2.17s
    if f < 27:
        angle = -30
    elif f < 29:
        angle = 0
    elif f < 31:
        angle = -5
    else:
        angle = 0
    clap_pivot.rotation_euler = (radians(angle), 0, 0)
    clap_pivot.keyframe_insert(data_path='rotation_euler', frame=f)

for ob in bpy.data.objects:
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

bpy.ops.wm.save_as_mainfile(filepath='A:/blender-projects/anim-reel/stopmotion.blend')
print('SCENE READY', flush=True)
bpy.ops.render.render(animation=True)
print('STOPMOTION DONE', flush=True)
