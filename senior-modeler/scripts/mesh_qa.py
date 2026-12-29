# Model QA (library): numbers first, then eyes (review_stage wire / normals / uv modes + uv_tools.uv_map).
#   qa = lib('mesh_qa')
#   rep = qa['qa'](objs, BRIEF)       dict(ok, errors, warnings, stats, per_object) - errors block export
#   qa['fix'](objs)                    merge doubles, delete loose, recalc outside normals, dissolve degenerate (destructive,
#                                      ask before running it on a model you did not build)
#   print(qa['summary'](rep))
# BRIEF keys used (all optional): name, style, asset_type, textures ('pbr'|'palette'|'none'), tri_budget (max) or
# (min, max), size_m (x, y, z) or height_m, origin ('base'|'center'|'world'), ground (True: rests on z=0),
# texture_res, margin_px, allow_uv_overlap, print3d (watertight + no self-intersections), deforming (character),
# two_sided (cards and cloth drawn from both sides: patterns or True), floating (patterns of parts that hang in the air on purpose),
# landmarks ({joint: (x, y, z)}: rings at the joints), face (True, or dict(eyes=, teeth_up=, teeth_low=, tongue=, mouth= part patterns)),
# strict (True: open backs and floating parts are errors; briefs from before these checks only get warnings).
import bpy, bmesh, math, os, re, fnmatch
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

try:                                   # libraries are exec'd with {'__file__': path} (SKILL.md "Running scripts")
    _here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    raise RuntimeError("exec this library with g = {'__file__': path_to_this_file}")


def _lib(name):
    """Load a sibling library into a fresh namespace."""
    p = os.path.join(_here, name + '.py')
    g = {'__file__': p}
    exec(open(p, encoding='utf-8').read(), g)
    return g
NAME_OK = re.compile(r'^[A-Za-z0-9_]+$')


def _objs(objs):
    return [bpy.data.objects[o] if isinstance(o, str) else o for o in objs]


def _eval_bm(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    ev.to_mesh_clear()
    return bm


def _mesh_checks(o, dg, tol):
    bm = _eval_bm(o, dg)
    try:
        bm.verts.ensure_lookup_table()
        tris = sum(len(f.verts) - 2 for f in bm.faces)
        ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
        quads = sum(1 for f in bm.faces if len(f.verts) == 4)
        non_manifold = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
        boundary = sum(1 for e in bm.edges if e.is_boundary)
        loose_v = sum(1 for v in bm.verts if not v.link_edges)
        loose_e = sum(1 for e in bm.edges if not e.link_faces)
        zero_f = sum(1 for f in bm.faces if f.calc_area() < tol * tol * 1e-2)
        zero_e = sum(1 for e in bm.edges if e.calc_length() < tol * 1e-2)
        # duplicate vertices (by distance)
        from mathutils.kdtree import KDTree
        kd = KDTree(len(bm.verts))
        for v in bm.verts:
            kd.insert(v.co, v.index)
        kd.balance()
        dup = 0
        for v in bm.verts:
            if any(i != v.index for (_, i, _) in kd.find_range(v.co, tol * 1e-3)):
                dup += 1
        # inconsistent / inside-out normals: compare with a recalculated copy
        cp = bm.copy()
        bmesh.ops.recalc_face_normals(cp, faces=cp.faces)
        cp.faces.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        flipped = sum(1 for a, b in zip(bm.faces, cp.faces) if a.normal.dot(b.normal) < 0)
        cp.free()
        nonplanar = 0
        for f in bm.faces:
            if len(f.verts) >= 4:
                n = f.normal
                c = f.calc_center_median()
                size = max((v.co - c).length for v in f.verts)
                if size > 0 and max(abs((v.co - c).dot(n)) for v in f.verts) > 0.06 * size:
                    nonplanar += 1
        return dict(tris=tris, faces=len(bm.faces), verts=len(bm.verts), quads=quads, ngons=ngons,
                    non_manifold_edges=non_manifold, boundary_edges=boundary, loose_verts=loose_v, loose_edges=loose_e,
                    zero_area_faces=zero_f, zero_length_edges=zero_e, duplicate_verts=dup, flipped_faces=flipped,
                    nonplanar_faces=nonplanar)
    finally:
        bm.free()


def _self_intersections(o, dg):
    bm = _eval_bm(o, dg)
    bm.transform(o.matrix_world)
    t = BVHTree.FromBMesh(bm)
    n = len(t.overlap(t))
    bm.free()
    return n


def _bounds(objs, dg):
    pts = []
    for o in objs:
        ev = o.evaluated_get(dg)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

# ---------------------------------------------------------------- what only a look from behind, below or inside shows
def _soup(objs):
    """All parts in one world-space mesh: points, faces, object number and shell number of each face."""
    dg = bpy.context.evaluated_depsgraph_get()
    pts, faces, owner = [], [], []
    for k, o in enumerate(objs):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n, m = len(pts), o.matrix_world
        pts += [m @ v.co for v in me.vertices]
        turn = -1 if m.determinant() < 0 else 1
        faces += [tuple(n + i for i in p.vertices)[::turn] for p in me.polygons]
        owner += [k] * len(me.polygons)
        ev.to_mesh_clear()
    up = list(range(len(pts)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for f in faces:
        a = top(f[0])
        for i in f[1:]:
            up[top(i)] = a
    ids = {}
    shell = [ids.setdefault(top(f[0]), len(ids)) for f in faces]
    return pts, faces, owner, shell


WAYS = [Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)),
                math.sin(math.radians(el)))) for el, n in ((0, 8), (35, 6), (-35, 6), (80, 2), (-80, 2)) for az in np.arange(n) * 360 / n]


def seen_backs(objs, below=True, grid=56):
    """{object: share of its visible picture that shows the back of a face}, looked at from all around. Engines do not draw
    backs, so each one is a hole in the game."""
    objs = _objs(objs)
    pts, faces, owner, _ = _soup(objs)
    if not faces:
        return {}
    tree = BVHTree.FromPolygons(pts, faces)
    p = np.array(pts)
    mid = Vector((p.min(0) + p.max(0)) / 2)
    r = float(np.linalg.norm(np.ptp(p, axis=0))) / 2
    seen, back = [0] * len(objs), [0] * len(objs)
    for w in WAYS:
        if not below and w.z < -0.1:
            continue
        q = w.to_track_quat('Z', 'Y')
        x, y = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
        for i in range(grid):
            for j in range(grid):
                a, b = ((k + 0.5) / grid * 2 - 1 for k in (i, j))
                hit = tree.ray_cast(mid + (x * a + y * b) * r + w * 2 * r, -w)
                if hit[2] is not None:
                    seen[owner[hit[2]]] += 1
                    back[owner[hit[2]]] += hit[1].dot(w) < -0.02
    return {o.name: round(b / s, 4) for o, s, b in zip(objs, seen, back) if s >= 40}


def loose_shells(objs, tol):
    """Groups of pieces that do not touch the rest: [(object of the largest, centre, size)], and thin strings in the same form."""
    objs = _objs(objs)
    pts, faces, owner, shell = _soup(objs)
    n = max(shell, default=-1) + 1
    P = np.array(pts)
    own, of = {}, {}
    area = np.zeros(n)
    for f, k, s in zip(faces, owner, shell):
        own[s] = k
        of.setdefault(s, []).append(f)
        a = P[list(f)]
        area[s] += 0.5 * np.linalg.norm(sum(np.cross(a[i] - a[0], a[i + 1] - a[0]) for i in range(1, len(a) - 1)))
    used = {s: P[sorted({i for f in fs for i in f})] for s, fs in of.items()}
    size = {s: np.ptp(v, axis=0) for s, v in used.items()}
    up = list(range(n))

    def top(i):
        while up[i] != i:
            i = up[i]
        return i
    tree = BVHTree.FromPolygons(pts, faces)
    for a, b in {(shell[a], shell[b]) for a, b in tree.overlap(tree) if shell[a] < shell[b]}:
        up[top(a)] = top(b)
    # what does not cut into a neighbour can still lie close to one ...
    of_point = {i: s for f, s in zip(faces, shell) for i in f}
    for i, s in of_point.items():
        for h in tree.find_nearest_range(pts[i], tol):
            if top(shell[h[2]]) != top(s):
                up[top(s)] = top(shell[h[2]])
    # ... or inside one (an eyeball in its socket)
    groups = {}
    for s in range(n):
        groups.setdefault(top(s), []).append(s)
    for g in sorted(groups.values(), key=lambda g: sum(area[s] for s in g))[:-1][-60:]:
        inside = set(g)
        rest = [i for i, s in enumerate(shell) if s not in inside]
        other = BVHTree.FromPolygons(pts, [faces[i] for i in rest])
        big = used[max(g, key=lambda s: area[s])]
        some = [big.mean(0)] + list(big[::max(1, len(big) // 12)])
        if sum(_within(other, Vector(q)) for q in some) > 0.3 * len(some):
            up[top(g[0])] = top(shell[rest[other.find_nearest(Vector(big[0]))[2]]])
    main = top(max(range(n), key=lambda s: area[s])) if n else None
    row = lambda s: (objs[own[s]], [round(float(x), 3) for x in used[s].mean(0)], round(float(size[s].max()), 4))
    lost = {}
    for s in sorted(range(n), key=lambda s: -area[s]):
        if top(s) != main:
            lost.setdefault(top(s), s)                     # one row for each group, with its largest piece
    free = [row(s) for s in lost.values()]
    whole = float(np.ptp(P, axis=0).max()) if n else 0
    thin = []
    for s in range(n):
        length = float(np.linalg.norm(size[s]))
        wide = area[s] / max(math.pi * length, 1e-9)
        if length > 0.05 * whole and wide < 0.003 * whole and length > 20 * wide:
            thin.append(row(s))
    return free, thin


def _within(tree, p):
    """Is a point inside the surface? Rays count the backs they leave through against the fronts they enter, so parts that
    overlap do not matter. Two of three rays decide."""
    n = 0
    for d in ((0.31, 0.12, 0.94), (-0.82, 0.55, 0.17), (0.23, -0.95, 0.21)):
        d, q, depth = Vector(d).normalized(), p.copy(), 0
        for _ in range(64):
            at, normal, face, far = tree.ray_cast(q, d)
            if face is None:
                break
            depth += 1 if normal.dot(d) > 0 else -1
            q = at + d * 1e-5
        n += depth > 0
    return n >= 2


def outside(objs, points, tol):
    """{name: distance} of the points that lie outside the model by more than tol."""
    pts, faces, _, _ = _soup(_objs(objs))
    tree = BVHTree.FromPolygons(pts, faces)
    out = {}
    for k, p in points.items():
        d = tree.find_nearest(Vector(p))[3]
        if d is not None and d > tol and not _within(tree, Vector(p)):
            out[k] = round(d, 4)
    return out


LIMB_JOINTS = (('shoulder', 'clavicle', 'elbow', 5), ('elbow', 'shoulder', 'wrist', 3), ('wrist', 'elbow', 'hand_tip', 3), ('hip', None, 'knee', 5),
               ('knee', 'hip', 'ankle', 3), ('ankle', 'knee', 'ball', 3)) + tuple(
               (f + '_%d' % k, None, f + '_%s' % n, 3) for f in ('thumb', 'index', 'middle', 'ring', 'pinky') for k, n in ((2, 3), (3, 'tip')))


def joint_rings(objs, lm):
    """Sentences for each joint with too few rings of edges to bend: 3 at elbow, knee, wrist, ankle, knuckle, 5 at shoulder, hip."""
    pts, faces, _, _ = _soup(_objs(objs))
    P = np.array(pts)
    E = np.array(sorted({tuple(sorted((a, b))) for f in faces for a, b in zip(f, f[1:] + f[:1])}))
    out = []
    for name, _, nxt, need in LIMB_JOINTS:
        if name not in lm or nxt not in lm:
            continue
        c, t = np.array(lm[name], float), np.array(lm[nxt], float)
        size = np.linalg.norm(t - c)
        way = (t - c) / size
        q = P - c
        x = q @ way
        d = np.linalg.norm(q - np.outer(x, way), axis=1)
        # the thickness of the limb a little past the joint
        near = d[(x > 0) & (x < 0.5 * size) & (d < 0.45 * size)]
        if len(near) < 6:
            near = d[(np.abs(x) < 1.1 * size) & (d < 0.45 * size)]
        if len(near) < 6:
            continue
        r = float(np.median(near))
        reach = 0.6 * r if need == 3 else r
        a, b = E[:, 0], E[:, 1]
        lo, hi = np.minimum(x[a], x[b]), np.maximum(x[a], x[b])
        step = np.linalg.norm(P[a] - P[b], axis=1)
        on = (lo < reach) & (hi > -reach) & (d[a] < 2 * r) & (d[b] < 2 * r) & (hi - lo > 0.6 * step)
        rings = 1 + 2 * reach / max(float(np.percentile((hi - lo)[on], 30)), 1e-9) if on.any() else 0
        if rings < need - 0.5:
            out.append('%s: about %d rings across the joint, it needs %d to bend' % (name, round(rings), need))
    return out


FACE_PARTS = dict(eyes=['*Eye*', '*eye*'], teeth_up=['*Teeth*Up*', '*Up*Teeth*'], teeth_low=['*Teeth*Low*', '*Low*Teeth*'], tongue=['*Tongue*', '*tongue*'])
NOT_EYES = ('*lid*', '*Lid*', '*brow*', '*Brow*', '*lash*', '*Lash*')


def face_parts(objs, spec=True):
    """Can this face move? Round eyeballs of their own on both sides (error), teeth and tongue as own parts, rings in the upper
    lid (warnings). spec: True, or {kind: pattern, [patterns] or None (has none)}; eyes may be dict(center, radius, part, lids)."""
    S = dict(FACE_PARTS, **{k: v for k, v in (spec if isinstance(spec, dict) else {}).items() if k != 'lids'})
    objs = _objs(objs)
    errors, warnings, eyes = [], [], []
    name = lambda o: o.get('gm_part', o.name)
    for kind, want in S.items():
        if not want:
            continue
        rows = [want] if isinstance(want, (str, dict)) else want
        pats = [(r.get('part') or '*Eye*') if isinstance(r, dict) else r for r in rows]
        pats += [p[:-1] + 'R' for r, p in zip(rows, pats) if isinstance(r, dict) and p.endswith('_L')]
        hit = [o for o in objs if any(fnmatch.fnmatch(name(o), p) for p in pats)]
        if kind != 'eyes':
            if not hit:
                warnings.append('face: no part for %s (%s)' % (kind, ', '.join(pats)))
            continue
        hit = [o for o in hit if not any(fnmatch.fnmatch(name(o), p) for p in NOT_EYES)]
        for o in hit:
            pts, faces, _, shell = _soup([o])
            P = np.array(pts)
            for s in set(shell):
                fs = [f for f, k in zip(faces, shell) if k == s]
                v = P[sorted({i for f in fs for i in f})]
                ends = {}
                for f in fs:
                    for a, b in zip(f, f[1:] + f[:1]):
                        ends[frozenset((a, b))] = ends.get(frozenset((a, b)), 0) + 1
                c = (v.min(0) + v.max(0)) / 2
                d = np.linalg.norm(v - c, axis=1)
                eyes.append(dict(part=name(o), center=c, radius=float(d.mean()), round=len(v) > 20 and d.std() < 0.08 * d.mean() and
                                 np.ptp(v, axis=0).max() < 1.25 * np.ptp(v, axis=0).min(), closed=min(ends.values()) > 1))
        good = [e for e in eyes if e['round']]
        if not hit:
            errors.append('face: no eyeballs of their own (%s); eyes that are part of the head cannot look or blink' % ', '.join(pats))
        elif not good:
            errors.append('face: %s is not round; lids can only slide over a ball' % ', '.join(sorted({e['part'] for e in eyes})))
        for e in good:
            if not e['closed']:
                warnings.append('face: eyeball %s is open at the back (fine when nothing ever shows it)' % e['part'])
            m = e['center'] * (-1, 1, 1)
            if abs(m[0]) > 0.5 * e['radius'] and not any(np.linalg.norm(o['center'] - m) < 0.5 * e['radius'] for o in good):
                warnings.append('face: eyeball %s has no partner on the other side' % e['part'])
        for r in rows:
            if isinstance(r, dict) and good:
                c = np.array(r['center'], float)
                e = min(good, key=lambda e: np.linalg.norm(e['center'] - c))
                if np.linalg.norm(e['center'] - c) > 0.15 * e['radius'] or abs(e['radius'] - r['radius']) > 0.15 * e['radius']:
                    errors.append('face: the eyeball is at %s radius %.4f, not where the handoff says' % ([round(float(x), 4) for x in e['center']], e['radius']))
    lids = spec.get('lids') if isinstance(spec, dict) else None
    if lids and eyes:
        c, up = min(((e['center'], np.array(lids['up'], float)) for e in eyes), key=lambda k: np.linalg.norm(k[0] - k[1]))
        r = np.linalg.norm(up - c)
        q = np.array(_soup([o for o in objs if name(o) not in {e['part'] for e in eyes}])[0]) - c
        a0 = math.atan2(up[2] - c[2], c[1] - up[1])
        a = np.degrees(np.arctan2(q[:, 2], -q[:, 1]) - a0)
        a = np.sort(a[(np.abs(q[:, 0]) < 0.4 * r) & (np.linalg.norm(q, axis=1) < 1.5 * r) & (a > -4) & (a < 60)])
        rings = 1 + int((np.diff(a) > 3).sum()) if len(a) else 0
        if rings < 3:
            warnings.append('face: the upper lid has %d rings above its edge, it needs 3 to close smoothly' % rings)
    return dict(errors=errors, warnings=warnings, eyes=len([e for e in eyes if e['round']]))


def _facets(o, dg):
    """Share of the surface that is shaded flat although it is part of a curve."""
    bm = _eval_bm(o, dg)
    lo, hi = math.radians(3), math.radians(35)
    bad = sum(f.calc_area() for f in bm.faces if not f.smooth and any(lo < e.calc_face_angle(0) < hi for e in f.edges))
    whole = sum(f.calc_area() for f in bm.faces)
    bm.free()
    return bad / max(whole, 1e-12)


def _shape_checks(objs, B, size, per, dg):
    """The checks above against the brief: (findings that a strict brief blocks on, errors, warnings)."""
    found, errors, warnings = [], [], []
    kind = B.get('asset_type', 'prop')
    match = lambda o, pats: pats is True or any(fnmatch.fnmatch(o.get('gm_part', o.name), p) for p in pats or ())
    if any(m['boundary_edges'] or m['flipped_faces'] for m in per.values()):
        below = kind in ('character', 'weapon', 'vehicle')
        bad = {n: s for n, s in seen_backs(objs, below).items() if s > 0.01 and not match(bpy.data.objects[n], B.get('two_sided'))}
        for n, s in sorted(bad.items(), key=lambda k: -k[1])[:8]:
            found.append('%s: %.0f%% of what can be seen of it is the back of open faces, a hole in the engine (close it, or two_sided)' % (n, 100 * s))
    if kind != 'environment' and B.get('export', {}).get('join', True) and objs:
        free, thin = loose_shells(objs, 0.004 * max(size))
        free = [f for f in free if not match(f[0], B.get('floating'))]
        if free:
            found.append('%d pieces or groups touch nothing: %s' % (len(free), [(o.name, c) for o, c, _ in free[:5]]))
        if thin:
            warnings.append('%d thin strings (%s): thicken or remove what does not belong there' % (len(thin), [(o.name, c) for o, c, _ in thin[:5]]))
    if B.get('landmarks') and B.get('deforming'):
        warnings += joint_rings(objs, B['landmarks'])
    if B.get('face'):
        r = face_parts(objs, B['face'])
        errors += r['errors']
        warnings += r['warnings']
    elif 'face' in B and B.get('asset_type') == 'character':
        eyes = [n for n in (o.get('gm_part', o.name) for o in objs) if re.match(r'(.*_)?Eye(ball)?s?(_|$)', n)]
        if eyes:
            warnings.append("face: the brief says face=None, but there are eyes (%s). Even a blink needs the brief's face" % ', '.join(eyes))
    if B.get('style') in ('stylized', 'realistic', 'cartoon', 'anime'):
        for o in objs:
            s = _facets(o, dg)
            if s > 0.02 and sum(p.use_smooth for p in o.data.polygons) >= 0.2 * len(o.data.polygons):     # all flat: reported above
                warnings.append('%s: %.0f%% of the surface shows flat facets on a curve - shade smooth' % (o.name, 100 * s))
    return found, errors, warnings



def qa(objs, brief=None, uv_res=512, uv=True):
    """Full model QA against the brief. errors = must fix before export; warnings = judge per style/asset type.
    uv=False skips UV/texture checks (blockout and modelling passes, before surface.py)."""
    B = dict(brief or {})
    objs = [o for o in _objs(objs) if o.type == 'MESH' and not o.get('gm_collision') and not o.get('gm_cutter')]
    dg = bpy.context.evaluated_depsgraph_get()
    errors, warnings, per = [], [], {}
    lo, hi = _bounds(objs, dg)
    size = hi - lo
    tol = max(size) * 1e-3
    asset = B.get('name')
    tot = dict(tris=0, ngons=0, quads=0, faces=0)
    for o in objs:
        m = _mesh_checks(o, dg, tol)
        per[o.name] = m
        for k in tot:
            tot[k] += m[k]
        tag = o.name + ': '
        # transforms
        s = o.matrix_world.to_scale()
        if any(abs(x - 1) > 1e-4 for x in o.scale):
            (errors if any(x < 0 for x in o.scale) else warnings).append(tag + 'unapplied scale %s' % [round(x, 3) for x in o.scale])
        if any(x < 0 for x in s):
            errors.append(tag + 'negative world scale (normals flip in engines)')
        if o.parent and o.parent.type == 'MESH' and any(abs(x - 1) > 1e-4 for x in o.parent.scale):
            warnings.append(tag + 'parent has unapplied scale')
        # geometry
        if m['flipped_faces']:      # on open meshes (cards, planes) "outside" is ambiguous: warn, check the normals render
            (warnings if m['boundary_edges'] else errors).append(tag + '%d faces with inconsistent/inside-out normals' % m['flipped_faces'])
        if m['loose_verts'] or m['loose_edges']:
            errors.append(tag + 'loose geometry (%d verts, %d edges)' % (m['loose_verts'], m['loose_edges']))
        if m['zero_area_faces'] or m['zero_length_edges']:
            errors.append(tag + 'degenerate geometry (%d zero-area faces, %d zero-length edges)' % (m['zero_area_faces'], m['zero_length_edges']))
        if m['duplicate_verts']:
            warnings.append(tag + '%d overlapping vertices (merge by distance unless intentional splits)' % m['duplicate_verts'])
        if m['non_manifold_edges']:
            (errors if B.get('print3d') else warnings).append(tag + '%d non-manifold edges' % m['non_manifold_edges'])
        if m['boundary_edges'] and B.get('print3d'):
            errors.append(tag + 'open boundary (%d edges) - not watertight' % m['boundary_edges'])
        if m['ngons'] and B.get('deforming', B.get('asset_type') == 'character'):
            warnings.append(tag + '%d n-gons on a deforming mesh (quads deform predictably)' % m['ngons'])
        if m['nonplanar_faces'] > 0.1 * max(1, m['faces']):
            warnings.append(tag + '%d non-planar faces (shading artefacts after triangulation)' % m['nonplanar_faces'])
        if B.get('print3d') and _self_intersections(o, dg):
            errors.append(tag + 'self-intersections (print)')
        # shading vs style
        me = o.data
        smooth = sum(p.use_smooth for p in me.polygons) / max(1, len(me.polygons))
        if B.get('style') == 'low_poly' and smooth > 0.5:
            warnings.append(tag + 'smooth shading on a low-poly style asset (expected flat facets)')
        if B.get('style') in ('stylized', 'realistic', 'cartoon', 'anime') and smooth < 0.2 and m['faces'] > 50:
            warnings.append(tag + 'flat shaded - use auto smooth (shade by angle) + weighted normals')
        # materials
        if not me.materials or all(mm is None for mm in me.materials):
            errors.append(tag + 'no material')
        else:
            used = {p.material_index for p in me.polygons}
            empty = [i for i, mm in enumerate(me.materials) if mm is None]
            if empty:
                errors.append(tag + 'empty material slots %s' % empty)
            unused = [me.materials[i].name for i in range(len(me.materials)) if i not in used and me.materials[i]]
            if unused:
                warnings.append(tag + 'unused material slots %s' % unused)
        # naming
        if not NAME_OK.match(o.name) or re.search(r'\.\d{3}$', o.name):
            warnings.append(tag + 'name has spaces/dots/.001 suffix (engine names)')
        if asset and not o.name.startswith(asset):
            warnings.append(tag + 'name does not start with the asset name %s' % asset)
    # whole-asset checks
    found, e, w = _shape_checks(objs, B, size, per, dg)
    (errors if B.get('strict') else warnings).extend(found)
    errors += e
    warnings += w
    budget = B.get('tri_budget')
    if budget:
        bmin, bmax = (0, budget) if isinstance(budget, (int, float)) else budget
        if tot['tris'] > bmax * 1.1:
            errors.append('triangles %d over budget %d (+10%% tolerance)' % (tot['tris'], bmax))
        elif tot['tris'] > bmax:
            warnings.append('triangles %d slightly over budget %d' % (tot['tris'], bmax))
        elif tot['tris'] < bmin:
            warnings.append('triangles %d under the expected %d - silhouette may read too low-res' % (tot['tris'], bmin))
    tgt = B.get('size_m')
    if tgt:
        for ax, want, got in zip('XYZ', tgt, size):
            if want and abs(got - want) > 0.05 * want:
                warnings.append('size %s %.3f m vs brief %.3f m (%+.0f%%)' % (ax, got, want, 100 * (got - want) / want))
    elif B.get('height_m'):
        if abs(size.z - B['height_m']) > 0.03 * B['height_m']:
            warnings.append('height %.3f m vs brief %.3f m' % (size.z, B['height_m']))
    if B.get('ground', True) and abs(lo.z) > max(0.002, 0.005 * size.z):
        warnings.append('lowest point z=%.4f (asset should rest on the ground plane z=0)' % lo.z)
    origin = B.get('origin', 'base')
    centre = (lo + hi) / 2
    if origin == 'base' and (abs(centre.x) > 0.02 * max(size) or abs(centre.y) > 0.02 * max(size)):
        warnings.append('asset not centred on the world origin in XY (pivot/placement in engine)')
    if max(size) > 200 or max(size) < 0.005:
        warnings.append('size %.3f m looks like a unit mistake (cm/m?)' % max(size))
    # UVs
    res = B.get('texture_res', 2048)
    if not uv:
        stats = dict(objects=len(objs), size_m=[round(x, 4) for x in size], lowest_z=round(lo.z, 4), **tot,
                     quad_share=round(tot['quads'] / max(1, tot['faces']), 3), uv=None, texel_density_px_m=None,
                     texel_spread=None, texture_res=res)
        return dict(ok=not errors, errors=errors, warnings=warnings, stats=stats, per_object=per)
    uv = {}
    uv.update(_lib('uv_tools'))
    margin = B.get('margin_px', 8) * uv_res / float(res)
    u = uv['uv_qa'](objs, res=uv_res, margin_px=max(1, int(round(margin))), allow_overlap=B.get('allow_uv_overlap', False))
    errors += ['UV: ' + e for e in u['errors']]
    palette = B.get('textures') == 'palette'               # every face sits in the middle of a colour field: no fill, density or mips to judge
    warnings += ['UV: ' + w for w in u['warnings'] if not (palette and w.startswith('UV space only'))]
    td = uv['texel_density'](objs, res)
    want = B.get('texel_px_m')
    if want and not palette and td['overall'] and td['overall'] < 0.8 * want:
        warnings.append('texel density %.0f px/m < target %d at %d px: raise texture_res, pack tighter or accept'
                        % (td['overall'], want, res))
    if B.get('textures', 'pbr') != 'none':
        maps = {n for o in objs for s in o.material_slots if s.material and s.material.use_nodes
                for n in s.material.node_tree.nodes if n.type == 'TEX_IMAGE'}
        for n in maps:
            im = n.image
            if im is None:
                errors.append('image node without an image in %s' % n.id_data.name)
                continue
            p = bpy.path.abspath(im.filepath_raw or '')
            if not im.packed_file and p and not os.path.exists(p) and not im.is_dirty:
                errors.append('missing texture file %s' % p)
            w, h = im.size
            if w and not palette and (w & (w - 1) or h & (h - 1)):
                warnings.append('texture %s is %dx%d (not power of two)' % (im.name, w, h))
    stats = dict(objects=len(objs), size_m=[round(x, 4) for x in size], lowest_z=round(lo.z, 4), **tot,
                 quad_share=round(tot['quads'] / max(1, tot['faces']), 3), uv=u['stats'], texel_density_px_m=td['overall'],
                 texel_spread=td['spread'], texture_res=res)
    return dict(ok=not errors, errors=errors, warnings=warnings, stats=stats, per_object=per)


def summary(rep):
    s = rep['stats']
    lines = ['QA %s - %d objects, %d tris (%d%% quads), size %s m, texel %s px/m @%d' % (
        'PASS' if rep['ok'] else 'FAIL', s['objects'], s['tris'], 100 * s['quad_share'], s['size_m'],
        s['texel_density_px_m'], s['texture_res'])]
    lines += ['  ERROR ' + e for e in rep['errors']]
    lines += ['  warn  ' + w for w in rep['warnings']]
    return '\n'.join(lines)


def fix(objs, merge=True, loose=True, normals=True, degenerate=True, dist=None):
    """Destructive cleanup on the base meshes (not the modifier results). Returns what changed per object."""
    out = {}
    for o in _objs(objs):
        if o.type != 'MESH':
            continue
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        d = dist or max(o.dimensions) * 1e-5 or 1e-6
        r = {}
        if degenerate:
            n = len(bm.edges)
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=d)
            r['degenerate'] = n - len(bm.edges)
        if merge:
            n = len(bm.verts)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d)
            r['merged'] = n - len(bm.verts)
        if loose:
            lv = [v for v in bm.verts if not v.link_edges]
            le = [e for e in bm.edges if not e.link_faces]
            bmesh.ops.delete(bm, geom=le, context='EDGES')
            bmesh.ops.delete(bm, geom=[v for v in lv if v.is_valid], context='VERTS')
            r['loose'] = len(lv) + len(le)
        if normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.update()
        out[o.name] = r
    return out
