import bpy
import random
import math
from math import radians

OUT = 'A:/blender-projects/anim-reel/flythrough/frames/f_'
END = 120


def C(hexs):
    h = hexs.lstrip('#')
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def mat(name, hexcol, rough=0.55, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*C(hexcol), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def glow(name, hexcol, strength=4.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*C(hexcol), 1)
    b.inputs['Roughness'].default_value = 0.4
    b.inputs['Emission Color'].default_value = (*C(hexcol), 1)
    b.inputs['Emission Strength'].default_value = strength
    return m


def box(name, loc, dims, material, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        md = ob.modifiers.new('bev', 'BEVEL')
        md.width = bevel
        md.segments = 1
    bpy.ops.object.shade_flat()
    ob.data.materials.append(material)
    return ob


def cyl(name, loc, radius, depth, material, axis='Z', verts=16):
    rot = (radians(90), 0, 0) if axis == 'Y' else ((0, radians(90), 0) if axis == 'X' else (0, 0, 0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_flat()
    ob.data.materials.append(material)
    return ob


def empty(name, loc):
    ob = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    return ob


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def aim(ob, target):
    c = ob.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = 100
sc.render.fps = 30
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 15
sc.render.filepath = OUT
sc.render.use_persistent_data = True
sc.eevee.taa_render_samples = 16
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.35

sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass

world = bpy.data.worlds.new('W')
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (*C('#1b1940'), 1)
bg.inputs[1].default_value = 1.25

# ---------------- materials ----------------
m_ground = mat('ground', '#121624', 0.3, 0.2)
m_palette = [
    mat('b1', '#2a5560', 0.6), mat('b2', '#2c4568', 0.6), mat('b3', '#4c3868', 0.62),
    mat('b4', '#3a4f72', 0.58), mat('b5', '#5e3a55', 0.62), mat('b6', '#304f5c', 0.6),
]
m_cyan = glow('cyan', '#46e8e0', 4.5)
m_mag = glow('magenta', '#ff4fa3', 5.0)
m_amber = glow('amber', '#ffb45e', 6.0)
m_white = glow('white', '#fff4e2', 6.0)
m_dark = mat('dark', '#0b0e16', 0.5)
m_metal = mat('metal', '#3a4654', 0.35, 0.7)
m_sun = glow('sun', '#ff3d7f', 1.6)

# ---------------- ground / street ----------------
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
ground = bpy.context.object
ground.name = 'ground'
ground.scale = (34, 68, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
ground.data.materials.append(m_ground)

for i in range(-11, 12):
    box('dash_%d' % i, (0, i * 2.4, 0.012), (0.14, 1.15, 0.02), m_cyan, rot=(0, 0, 0))
# lane side lines
for sx in (-5.6, 5.6):
    box('lane_%s' % sx, (sx, -1, 0.012), (0.05, 50, 0.015), m_mag)

# ---------------- buildings ----------------
rnd = random.Random(17)
buildings = []

for side in (-1, 1):
    y = -26.0
    idx = 0
    while y < 24.0:
        w = rnd.uniform(2.8, 4.4)
        d = rnd.uniform(2.8, 4.6)
        h = rnd.uniform(3.6, 12.5)
        x = side * (7.8 + w / 2 + rnd.uniform(0.0, 3.2))
        mt = rnd.choice(m_palette)
        b = box('bld_%d_%d' % (side, idx), (x, y, h / 2), (w, d, h), mt, bevel=0.07)
        buildings.append((b, x, y, w, d, h, side))
        # neon windows on street face
        inner = x - side * (w / 2)
        cols = rnd.randint(2, 4)
        rows = rnd.randint(3, 6)
        for c in range(cols):
            wy = y - d / 2 + (c + 0.6) * (d / (cols + 0.2))
            for r in range(rows):
                wz = 1.4 + r * (h - 2.2) / rows
                if rnd.random() < 0.55:
                    continue
                wm = m_cyan if rnd.random() < 0.62 else m_mag
                box('win_%d_%d_%d_%d' % (side, idx, c, r),
                    (inner - side * 0.035, wy, wz), (0.05, 0.32, 0.44), wm)
        # rooftop edge strip
        if rnd.random() < 0.5:
            box('roof_%d_%d' % (side, idx), (inner - side * 0.03, y, h - 0.12),
                (0.06, d * 0.85, 0.08), m_mag)
        # storefront
        box('store_%d_%d' % (side, idx), (inner - side * 0.04, y, 0.9),
            (0.06, d * 0.55, 0.5), m_amber)
        # antenna
        if rnd.random() < 0.45:
            cyl('ant_%d_%d' % (side, idx), (x, y, h + 1.1), 0.045, 2.2, m_metal, axis='Z', verts=8)
            box('ant_tip_%d_%d' % (side, idx), (x, y, h + 2.25), (0.14, 0.14, 0.14), m_mag)
        y += d + rnd.uniform(0.5, 1.7)
        idx += 1

# distant skyline silhouettes
for i in range(16):
    side = -1 if i % 2 == 0 else 1
    x = side * rnd.uniform(16, 24)
    y = rnd.uniform(-28, 26)
    w = rnd.uniform(3, 6)
    d = rnd.uniform(3, 6)
    h = rnd.uniform(8, 18)
    box('far_%d' % i, (x, y, h / 2), (w, d, h), rnd.choice(m_palette), bevel=0.05)
    for k in range(3):
        wz = rnd.uniform(2.5, h - 1.5)
        wy = y + rnd.uniform(-d * 0.3, d * 0.3)
        box('far_win_%d_%d' % (i, k), (x - side * (w / 2 + 0.03), wy, wz),
            (0.05, 0.3, 0.42), m_cyan if rnd.random() < 0.5 else m_mag)

# ---------------- street lights ----------------
for i in range(9):
    y = -22 + i * 5.3
    for side in (-1, 1):
        x = side * 6.15
        cyl('pole_%d_%d' % (i, side), (x, y, 1.6), 0.05, 3.2, m_dark, verts=8)
        box('lamp_%d_%d' % (i, side), (x, y, 3.25), (0.34, 0.34, 0.14), m_amber)

# ---------------- reels on facades ----------------
reels = []
for i, (y, z, side) in enumerate(((-12, 7.5, 1), (2, 9.0, -1), (14, 6.2, 1))):
    x = side * 7.35
    base = empty('reel_%d' % i, (x, y, z))
    bpy.ops.mesh.primitive_torus_add(major_radius=2.1, minor_radius=0.16, major_segments=28, minor_segments=8,
                                     location=(x, y, z), rotation=(0, radians(90), 0))
    torus = bpy.context.object
    torus.name = 'reel_ring_%d' % i
    torus.data.materials.append(m_mag)
    parent_keep(torus, base)
    hub = cyl('reel_hub_%d' % i, (x, y, z), 0.3, 0.3, m_metal, axis='X', verts=12)
    parent_keep(hub, base)
    for k in range(4):
        sp = box('reel_spoke_%d_%d' % (i, k), (x, y, z), (0.1, 0.18, 4.0), m_metal,
                 rot=(radians(k * 45), 0, 0))
        parent_keep(sp, base)
    reels.append(base)
    box('reel_mount_%d' % i, (x + side * 0.4, y, z), (0.7, 1.0, 1.0), m_dark)

# wet-road reflection streaks
for i, (sx, sy, ln, color) in enumerate((
    (-3.1, 17, 8, '#ff4fa3'), (-1.5, 20, 6, '#46e8e0'),
    (1.6, 18, 7, '#ff4fa3'), (3.2, 21, 6, '#46e8e0'),
    (-2.4, 23, 4, '#46e8e0'), (2.5, 24, 4, '#ff4fa3'),
)):
    rm = glow('refl_%d' % i, color, 1.8)
    box('refl_%d' % i, (sx, sy, 0.016), (0.22, ln, 0.01), rm)

# ---------------- big sun + screen ----------------
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=8.5, depth=0.2, location=(0, 40, 10.5), rotation=(radians(90), 0, 0))
sun = bpy.context.object
sun.name = 'sun'
sun.data.materials.append(m_sun)

screen_mat = bpy.data.materials.new('screen')
screen_mat.use_nodes = True
nt = screen_mat.node_tree
bsdf = nt.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (*C('#1b0f2e'), 1)
bsdf.inputs['Roughness'].default_value = 0.4
coord = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
ramp = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (*C('#ff2f7e'), 1)
ramp.color_ramp.elements[1].position = 1.0
ramp.color_ramp.elements[1].color = (*C('#2ee6e0'), 1)
mid = ramp.color_ramp.elements.new(0.52)
mid.color = (*C('#5a2ea6'), 1)
nt.links.new(coord.outputs['Generated'], sep.inputs['Vector'])
nt.links.new(sep.outputs['Y'], ramp.inputs['Fac'])
nt.links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
bsdf.inputs['Emission Strength'].default_value = 2.2

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 27, 6.4), rotation=(radians(90), 0, 0))
screen = bpy.context.object
screen.name = 'screen'
screen.scale = (19, 10.4, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
screen.data.materials.append(screen_mat)

bpy.ops.object.text_add(location=(0, 26.55, 6.2), rotation=(radians(90), 0, 0))
txt = bpy.context.object
txt.name = 'cut_text'
txt.data.body = 'CUT'
txt.data.size = 4.6
txt.data.extrude = 0.24
txt.data.bevel_depth = 0.035
txt.data.bevel_resolution = 2
txt.data.align_x = 'CENTER'
txt.data.align_y = 'CENTER'
bpy.ops.object.convert(target='MESH')
txt.data.materials.append(m_white)

# flash plane in front of the screen
flash_mat = bpy.data.materials.new('flash')
flash_mat.use_nodes = True
fb = flash_mat.node_tree.nodes.get('Principled BSDF')
fb.inputs['Base Color'].default_value = (1, 1, 1, 1)
fb.inputs['Emission Color'].default_value = (1, 1, 1, 1)
fb.inputs['Emission Strength'].default_value = 0.0
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 26.4, 6.4), rotation=(radians(90), 0, 0))
flash = bpy.context.object
flash.name = 'flash'
flash.scale = (22, 13, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
flash.data.materials.append(flash_mat)
flash.scale = (0.001, 0.001, 0.001)

# ---------------- lights ----------------
sun_d = bpy.data.lights.new('sunlight', 'SUN')
sun_d.energy = 2.2
sun_d.color = C('#ff7e5a')
sun_d.angle = radians(6)
sun_l = bpy.data.objects.new('sunlight', sun_d)
bpy.context.collection.objects.link(sun_l)
sun_l.rotation_euler = (radians(72), 0, radians(8))

fill_d = bpy.data.lights.new('fill', 'AREA')
fill_d.energy = 7000
fill_d.size = 18
fill_d.color = C('#7a95ff')
fill_l = bpy.data.objects.new('fill', fill_d)
bpy.context.collection.objects.link(fill_l)
fill_l.location = (0, -12, 15)
aim(fill_l, empty('fill_tgt', (0, 5, 4)))

def side_light(name, loc, energy, color):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = energy
    d.size = 8
    d.color = C(color)
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    aim(ob, empty(name + '_tgt', (0, 6, 4)))

side_light('side_l', (-13, -2, 9), 3500, '#55c8ff')
side_light('side_r', (13, 4, 9), 3500, '#ff5fa8')

# ---------------- camera ----------------
cam_data = bpy.data.cameras.new('Camera')
cam_data.lens = 24
cam_data.sensor_width = 36
cam_data.dof.use_dof = False
cam = bpy.data.objects.new('Camera', cam_data)
bpy.context.collection.objects.link(cam)
sc.camera = cam
aim_tgt = empty('aim_tgt', (0, -4, 3.0))
aim(cam, aim_tgt)

keys = [
    (1, (0.0, -25.0, 1.0), (0.0, -4.0, 3.0), 24),
    (40, (0.5, -10.0, 1.8), (0.0, 8.0, 3.6), 25),
    (80, (-0.5, 3.0, 3.1), (0.0, 20.0, 5.2), 27),
    (120, (0.0, 13.5, 4.7), (0.0, 27.0, 6.5), 31),
]
for f, loc, tgt, lens in keys:
    sc.frame_set(f)
    cam.location = loc
    cam.keyframe_insert(data_path='location', frame=f)
    cam_data.lens = lens
    cam_data.keyframe_insert(data_path='lens', frame=f)
    aim_tgt.location = tgt
    aim_tgt.keyframe_insert(data_path='location', frame=f)

for ob in (cam, cam_data, aim_tgt):
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'

# reels slow spin
for i, base in enumerate(reels):
    base.rotation_euler = (0, 0, 0)
    base.keyframe_insert(data_path='rotation_euler', frame=1)
    base.rotation_euler = (radians(-120 - i * 30), 0, 0)
    base.keyframe_insert(data_path='rotation_euler', frame=END)
    for fc in base.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'

# screen flash at the end
screen_bsdf = screen_mat.node_tree.nodes.get('Principled BSDF')
for f, val in ((1, 2.2), (95, 2.4), (110, 3.0), (116, 14.0), (120, 20.0)):
    sc.frame_set(f)
    screen_bsdf.inputs['Emission Strength'].default_value = val
    screen_bsdf.inputs['Emission Strength'].keyframe_insert(data_path='default_value', frame=f)

for f, val in ((1, 0.0), (112, 0.0), (117, 26.0), (120, 55.0)):
    sc.frame_set(f)
    fb.inputs['Emission Strength'].default_value = val
    fb.inputs['Emission Strength'].keyframe_insert(data_path='default_value', frame=f)

for f, s in ((1, 0.001), (113, 0.001), (114, 1.0)):
    sc.frame_set(f)
    flash.scale = (s, s, s)
    flash.keyframe_insert(data_path='scale', frame=f)
for fc in flash.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'CONSTANT'

# compositor glow
sc.use_nodes = True
tree = sc.node_tree
rl = tree.nodes.get('Render Layers')
comp = tree.nodes.get('Composite')
glare = tree.nodes.new('CompositorNodeGlare')
glare.glare_type = 'FOG_GLOW'
glare.quality = 'HIGH'
glare.threshold = 1.1
glare.size = 7
glare.mix = -0.3
tree.links.new(rl.outputs['Image'], glare.inputs['Image'])
tree.links.new(glare.outputs['Image'], comp.inputs['Image'])

sc.frame_start = 1
sc.frame_end = END
sc.frame_set(1)

bpy.ops.wm.save_as_mainfile(filepath='A:/blender-projects/anim-reel/flythrough.blend')
print('SCENE READY', flush=True)
import os
if os.environ.get('HF_TEST'):
    sc.frame_set(int(os.environ.get('HF_TEST')))
    sc.render.filepath = 'A:/blender-projects/anim-reel/fly_test_'
    bpy.ops.render.render(write_still=True)
    print('TEST FRAME DONE', flush=True)
else:
    bpy.ops.render.render(animation=True)
    print('FLYTHROUGH DONE', flush=True)
