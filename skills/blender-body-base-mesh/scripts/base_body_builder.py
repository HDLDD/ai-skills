# -*- coding: utf-8 -*-
"""base_body_builder.py v9 — 照《blender人体裸模教程》(BV1TknCzKETU) 的低模笼子顺序重建

原则（视频本身）：
  - 立方体切半 + 镜像；笼子始终很稀，平滑靠 Subdivision（视频：视图级别 1 / 渲染 2）——别提前细分！
  - 加线只在「这一处需要转折」时加；大形体（胸/臂）靠 选区挤出 + 环，不靠密网硬堆

stage 1  面板     : 4 行 × 2 列方盒笼
stage 2  加线+颈+大臂口+胸 :
    - 躯干半环 6 点（10 边：前内/前外/侧/后外/后内/后中），8 行：肩顶/肩中/腋下/胸下/腰/下腹/臀宽/臀底
    - 颈：肩顶环 → 颈根 → 颈中 → 颈顶（平切）
    - 臂口：侧面 1 列 × 2 行（2 块面）开洞（6 点），接 6 边粗管（r≈0.044）→ 视频「挤出一段→打成圆环」
    - 胸：正面 2 列 × 1 行（每侧 2 块面）开洞（6 点），接 6 边「独立成环」的乳房球环（4 环+顶）
stage 3  …         : （过 gate 后再加）
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector


# ------------------------------------------------------------------ 通用
def _sm(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _se(th, rx, ry, ex):
    c, s = math.cos(th), math.sin(th)
    sx = math.copysign(abs(c) ** (2.0 / ex), c) * rx if abs(c) > 1e-9 else 0.0
    sy = math.copysign(abs(s) ** (2.0 / ex), s) * ry if abs(s) > 1e-9 else 0.0
    return sx, sy


def _ring_pts(z, rx, yf, yb, ex, dzc=0.0, half=5):
    """半环（j=0..half）：j0 前中缝 → … → j=half 后中缝；ex 越大截面越方"""
    yc, ry = (yf + yb) * 0.5, (yb - yf) * 0.5
    out = []
    for j in range(half + 1):
        th = -math.pi / 2.0 + math.pi * j / half
        sx, sy = _se(th, rx, ry, ex)
        out.append([sx, yc + sy, z + dzc * (abs(sx) / rx if rx else 0.0)])
    return out


# ------------------------------------------------------------------ stage 1：方盒笼面板（半环 4 点：前中/前角/后角/后中）
S1_ROWS = [
    # (z, rx, yf, yb, dzc)
    (-0.146, 0.076, -0.040, 0.044, -0.024),   # 0 肩顶
    (-0.345, 0.073, -0.060, 0.048, 0.000),    # 1 胸下/中段（胸腔前拉）
    (-0.425, 0.055, -0.036, 0.040, 0.000),    # 2 腰（前后都收）
    (-0.556, 0.086, -0.044, 0.078, 0.000),    # 3 臀底/裆（臀后拉）
]


def _s1_pt(row, j):
    z, rx, yf, yb, dzc = row
    if j == 0:
        return [0.0, yf, z]
    if j == 1:
        return [rx, yf, z + dzc]
    if j == 2:
        return [rx, yb, z + dzc]
    return [0.0, yb, z]


def _build_stage1():
    verts, faces, idx = [], [], {}
    H = 3
    for i, row in enumerate(S1_ROWS):
        for j in range(H + 1):
            idx[(i, j)] = len(verts)
            verts.append(_s1_pt(row, j))
    for i in range(len(S1_ROWS) - 1):
        for j in range(H):
            faces.append((idx[(i, j)], idx[(i, j + 1)], idx[(i + 1, j + 1)], idx[(i + 1, j)]))
    faces.append(tuple(idx[(0, j)] for j in range(H + 1)))
    faces.append(tuple(idx[(len(S1_ROWS) - 1, j)] for j in range(H, -1, -1)))
    return verts, faces


# ------------------------------------------------------------------ stage 2：加线 + 颈 + 大臂口 + 胸
S2_HALF = 5       # 半环 6 点 → 10 边
S2_ROWS = [
    # (z, rx, yf, yb, ex, dzc)
    (-0.150, 0.082, -0.040, 0.046, 3.6, -0.018),   # 0 肩顶
    (-0.190, 0.086, -0.044, 0.050, 3.4, 0.0),      # 1 肩中（臂洞中）
    (-0.228, 0.086, -0.048, 0.052, 3.4, 0.0),      # 2 腋下（臂洞下沿 / 胸洞上沿）
    (-0.306, 0.077, -0.046, 0.050, 3.2, 0.0),      # 3 胸下（胸洞下沿）
    (-0.380, 0.061, -0.036, 0.044, 3.2, 0.0),      # 4 腰
    (-0.470, 0.079, -0.044, 0.058, 3.2, 0.0),      # 5 下腹
    (-0.524, 0.093, -0.046, 0.074, 3.2, 0.0),      # 6 臀最宽
    (-0.556, 0.086, -0.044, 0.066, 3.2, 0.0),      # 7 臀底
]
NECK_RINGS = [
    # (z, rx, ry, yc, ex)
    (-0.146, 0.0400, 0.0340, 0.012, 2.4),   # 颈根（接肩顶环 → 肩顶面平）
    (-0.126, 0.0315, 0.0295, 0.011, 2.2),   # 颈中
    (-0.094, 0.0300, 0.0295, 0.012, 2.2),   # 颈顶
    (-0.088, 0.0300, 0.0295, 0.012, 2.2),   # 顶支撑环（平切）
]
STUB_AXIS = (0.72, -0.26, -0.64)            # 肩残段：外+前+下（约 45°）
STUB_TUBE = [(0.020, 0.046), (0.055, 0.045), (0.090, 0.044), (0.120, 0.042), (0.128, 0.042)]  # (沿轴, 半径)
BREAST_RINGS = [(0.030, 0.88), (0.050, 0.66), (0.064, 0.40), (0.070, 0.14)]   # (向前, 半径系数)


def _build_stage2():
    verts, faces = [], []

    def add(pts):
        b = len(verts)
        verts.extend([list(p) for p in pts])
        return list(range(b, b + len(pts)))

    def bridge(a, b, closed=False):
        n = len(a)
        for k in range(n if closed else n - 1):
            k2 = (k + 1) % n
            faces.append((a[k], a[k2], b[k2], b[k]))

    rows = [add(_ring_pts(*r, half=S2_HALF)) for r in S2_ROWS]
    for i in range(len(S2_ROWS) - 1):
        for j in range(S2_HALF):
            if i in (0, 1) and j == 2:
                continue                              # 臂洞：侧面 1 列 × 2 行 = 2 块面
            if i == 2 and j in (0, 1):
                continue                              # 胸洞：正面 2 列 × 1 行 = 2 块面
            faces.append((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    faces.append(tuple(rows[-1]))                     # 臀底封口

    # 颈：肩顶环 → 颈根 → 颈中 → 颈顶 → 封口
    prev = rows[0]
    for (z, rx, ry, yc, ex) in NECK_RINGS:
        cur = add(_ring_pts(z, rx, yc - ry, yc + ry, ex, half=S2_HALF))
        bridge(prev, cur)
        prev = cur
    faces.append(tuple(prev))

    # ---- 臂洞：边界 6 点 → 6 边粗管（角度沿用边界各点的方位，避免扭转）
    bdy = [rows[0][2], rows[0][3], rows[1][3], rows[2][3], rows[2][2], rows[1][2]]
    c = sum((Vector(verts[i]) for i in bdy), Vector()) / len(bdy)
    d = Vector(STUB_AXIS).normalized()
    u = Vector((0.0, 0.0, 1.0))
    u = (u - d * u.dot(d)).normalized()
    v = d.cross(u)
    angs = [math.atan2((Vector(verts[i]) - c).dot(v), (Vector(verts[i]) - c).dot(u)) for i in bdy]
    prev = bdy
    for (dist, rad) in STUB_TUBE:
        cc = c + d * dist
        cur = add([list(cc + u * (math.cos(a) * rad) + v * (math.sin(a) * rad)) for a in angs])
        bridge(prev, cur, closed=True)
        prev = cur
    faces.append(tuple(prev))

    # ---- 胸洞：边界 6 点 → 乳房「独立成环」：向前 4 环 + 顶
    bdy2 = [rows[2][0], rows[2][1], rows[2][2], rows[3][2], rows[3][1], rows[3][0]]
    bc = sum((Vector(verts[i]) for i in bdy2), Vector()) / len(bdy2)
    ax = Vector((1.0, 0.0, 0.0))
    az = Vector((0.0, 0.0, 1.0))
    bx = [(Vector(verts[i]) - bc).dot(ax) for i in bdy2]
    bz = [(Vector(verts[i]) - bc).dot(az) for i in bdy2]
    bang = [math.atan2(bz[k], bx[k]) for k in range(6)]
    brad = [math.hypot(bx[k], bz[k]) for k in range(6)]
    prev = bdy2
    for (fwd, f) in BREAST_RINGS:
        cc = bc + Vector((0.0, -fwd, 0.0))
        cur = add([list(cc + ax * (math.cos(bang[k]) * brad[k] * f) + az * (math.sin(bang[k]) * brad[k] * f))
                   for k in range(6)])
        bridge(prev, cur, closed=True)
        prev = cur
    faces.append(tuple(prev))
    return verts, faces


# ------------------------------------------------------------------ 装配
def _mesh_from(verts, faces, name, subdiv=0, mirror=True, flat=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    me.validate(verbose=False)
    for p in me.polygons:
        p.use_smooth = not flat
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mirror:
        md = ob.modifiers.new("Mirror", 'MIRROR')
        md.use_axis[0] = True
        md.use_clip = True
        md.use_mirror_merge = True
        md.merge_threshold = 0.001
    if subdiv:
        sd = ob.modifiers.new("Subsurf", 'SUBSURF')
        sd.levels = subdiv
        sd.render_levels = subdiv
    mat = bpy.data.materials.get("BB_Body") or bpy.data.materials.new("BB_Body")
    mat.diffuse_color = (0.60, 0.60, 0.62, 1.0)
    me.materials.append(mat)
    return ob


def build_stage(stage=1, name=None, subdiv=None):
    if stage == 1:
        verts, faces = _build_stage1()
        return _mesh_from(verts, faces, name or "Body_Stage1", subdiv=0, flat=True), stage
    if stage == 2:
        verts, faces = _build_stage2()
        # 视频：视图细分 1 / 渲染 2；预览阶段只给 1，别提前细分太多
        return _mesh_from(verts, faces, name or "Body_Stage2",
                          subdiv=(1 if subdiv is None else subdiv), flat=False), stage
    raise ValueError("stage %r 还没写" % (stage,))


# ------------------------------------------------------------------ 自测渲染（Workbench，贴近视频视口）
def _setup_workbench(sc):
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.show_shadows = False
    sh.show_specular_highlight = True
    try:
        sh.background_type = 'VIEWPORT'
        sh.background_color = (0.045, 0.045, 0.047)
    except Exception:
        pass
    try:
        sc.display.render_aa = '16'
    except Exception:
        pass
    sc.view_settings.view_transform = 'Standard'


def _wire_dup(ob, thickness=0.0010):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    w = bpy.data.objects.new(ob.name + "_Wire", me)
    bpy.context.scene.collection.objects.link(w)
    m = w.modifiers.new("Wire", 'WIREFRAME')
    m.thickness = thickness
    m.use_replace = True
    mat = bpy.data.materials.get("BB_Wire") or bpy.data.materials.new("BB_Wire")
    mat.diffuse_color = (0.025, 0.025, 0.03, 1.0)
    me.materials.clear()
    me.materials.append(mat)
    return w


def _demo_render(out_dir, stage=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    _setup_workbench(sc)
    ob, _ = build_stage(stage)

    cd = bpy.data.cameras.new("Cam")
    cd.type = 'ORTHO'
    cd.sensor_fit = 'VERTICAL'
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    os.makedirs(out_dir, exist_ok=True)

    def shot(nm, az, cz=-0.35, scale=0.50, res=(680, 1060)):
        a = math.radians(az)
        tgt = Vector((0, 0, cz))
        pos = Vector((3.5 * math.sin(a), -3.5 * math.cos(a), cz))
        cam.location = pos
        cam.rotation_euler = (tgt - pos).normalized().to_track_quat('-Z', 'Y').to_euler()
        cd.ortho_scale = scale
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(out_dir, nm + ".png")
        bpy.ops.render.render(write_still=True)
        print("BB_RENDERED", sc.render.filepath, flush=True)

    if stage == 1:
        shot("s1_front", 0.0)
        shot("s1_q", -35.0)
        shot("s1_q50", -52.0)
        shot("s1_side", 90.0)
        shot("s1_back", 180.0)
        return

    # stage 2：细分 1（= 视频视口）；再出带线框的与「未细分笼子」
    shot("s%d_front" % stage, 0.0)
    shot("s%d_q" % stage, -35.0)
    shot("s%d_q50" % stage, -52.0)
    shot("s%d_side" % stage, 90.0)
    shot("s%d_back" % stage, 180.0)
    shot("s%d_chest" % stage, -20.0, cz=-0.255, scale=0.34, res=(1000, 900))
    if stage == 2:
        shot("s2_shoulder", -38.0, cz=-0.215, scale=0.34, res=(1000, 900))   # 对视频 4:20
    w = _wire_dup(ob)
    shot("s%d_q_w" % stage, -35.0)
    shot("s%d_chest_w" % stage, -20.0, cz=-0.255, scale=0.34, res=(1000, 900))
    if stage == 2:
        shot("s2_shoulder_w", -38.0, cz=-0.215, scale=0.34, res=(1000, 900))
    bpy.data.objects.remove(w, do_unlink=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" in argv:
        st = int(argv[argv.index("--step") + 1]) if "--step" in argv else 1
        _demo_render(argv[argv.index("--render") + 1], st)
    else:
        print("usage: blender -b --factory-startup --python base_body_builder.py -- --step N --render OUT")
