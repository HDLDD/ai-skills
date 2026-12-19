"""Read original mesh data in a fresh background process. No scene save or edits.
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P audit_head.py -- file.blend Mesh1 Mesh2
python audit_head.py file.blend Mesh1 Mesh2   # with matching bpy installed
Use the last JSON line if the Blender CLI prints its own banner or status.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector


def boundary_counts(edges):
    graph = defaultdict(set)
    for edge in edges:
        if edge.is_boundary:
            a, b = edge.verts
            graph[a].add(b)
            graph[b].add(a)
    unseen = set(graph)
    components = cycles = 0
    details = []
    while unseen:
        stack = [unseen.pop()]
        points = []
        cycle = True
        while stack:
            v = stack.pop()
            points.append(v.co)
            if len(graph[v]) != 2:
                cycle = False
            for u in graph[v]:
                if u in unseen:
                    unseen.remove(u)
                    stack.append(u)
        details.append(dict(vertices=len(points), cycle=cycle,
                            bounds_min=[min(p[i] for p in points) for i in range(3)],
                            bounds_max=[max(p[i] for p in points) for i in range(3)]))
        components += 1
        cycles += int(cycle)
    return dict(components=components, closed_cycles=cycles,
                largest=sorted(details, key=lambda d: (-d['vertices'],d['bounds_min']))[:12])


def audit(obj):
    if obj.type != 'MESH':
        raise ValueError(f'{obj.name} is {obj.type}, expected MESH')
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bm.verts.index_update()
        sizes = Counter(len(f.verts) for f in bm.faces)
        uses = Counter(len(e.link_faces) for e in bm.edges)
        span = Vector((0, 0, 0))
        if bm.verts:
            for i in range(3):
                xs = [v.co[i] for v in bm.verts]
                span[i] = max(xs) - min(xs)
        eps = span.length * 1e-7
        poles = {k: dict(count=0, samples=[]) for k in ('3', '5', '6+')}
        for v in bm.verts:
            n = len(v.link_edges)
            if not v.is_manifold or v.is_boundary or n not in (3, 5) and n < 6:
                continue
            group = poles[str(n) if n < 6 else '6+']
            group['count'] += 1
            if len(group['samples']) < 3:
                group['samples'].append(dict(index=v.index, valence=n, local_xyz=list(v.co)))
        return dict(vertices=len(bm.verts), edges=len(bm.edges), faces=len(bm.faces),
                    triangles=sizes[3], quads=sizes[4], ngons=sum(v for k, v in sizes.items() if k > 4),
                    boundary_edges=uses[1], boundary=boundary_counts(bm.edges), loose_edges=uses[0],
                    isolated_vertices=sum(not v.link_edges for v in bm.verts),
                    over_two_face_edges=sum(v for k, v in uses.items() if k > 2),
                    interior_nonmanifold_vertices=sum(not v.is_boundary and not v.is_manifold
                                                       and bool(v.link_faces) for v in bm.verts),
                    winding_conflicts=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                    length_epsilon=eps, short_edges=sum(e.calc_length() <= eps for e in bm.edges),
                    degenerate_faces=sum(f.calc_area() <= eps * eps for f in bm.faces),
                    interior_poles=poles)
    finally:
        bm.free()


def main():
    if not bpy.app.background:
        raise RuntimeError('Run in a fresh background process')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('objects', nargs='+')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
    path = args.file.resolve(strict=True)
    with bpy.data.libraries.load(str(path), link=True) as (src, dst):
        missing = set(args.objects).difference(src.objects)
        if missing:
            parser.error(f'Missing objects: {sorted(missing)}')
        dst.objects = list(dict.fromkeys(args.objects))
    result = {obj.name: audit(obj) for obj in dst.objects}
    print(json.dumps(dict(file=str(path), blender=bpy.app.version_string, objects=result,
                          note='Original object-space cages only. Counts cannot prove eye or mouth loops, deformation quality or visual quality.')))


if __name__ == '__main__':
    main()