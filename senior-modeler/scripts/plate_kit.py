# Curved plate kit (library) for armour, scales, feathers and other layered characters. Sits on top of model_kit: exec it
# into the same globals after the kit, then define H (height in metres) and M (palette dict) before building.
#   lib('model_kit', into=globals()); lib('plate_kit', into=globals())
#   M = mt['palette'](...); use_materials(M); H = B['height_m']
#   Q = traced(320, 130)                      points read off a 3x zoomed crop of the front concept -> subject heights
#   bm = bmesh.new()
#   shell(bm, Q((250, 145), (330, 160), ...), ellipse(0, 0.13, 0.08), mat='Plate', rim='Gold')
#   done('Chest', bm)
# Units: subject heights (1.0 = full height), multiplied by H when written to the mesh. A "wall" is (surf(u, v), nrm(u, v)):
# a surface the outline is laid on. flat / ellipse / along / side_wall build the common ones.
# Why not flat plates: flat fields with straight outlines read as boxy cut sheet however good the silhouette is. shell()
# flows outlines through splines (sharp tips stay sharp) and domes the field from the rim, at game resolution.
import math, bmesh
from mathutils import Vector

SLOTS, ID = [], {}


def use_materials(palette):
    """Register the palette: materials are referred to by name, and each part keeps only the slots it uses."""
    SLOTS[:] = list(palette)
    ID.clear()
    ID.update({n: i for i, n in enumerate(SLOTS)})


def tag(faces, mat):
    for f in faces:
        f.material_index = ID[mat]


def done(name, bm, angle=50):
    """Finish a multi-material bmesh part: closed pieces get outward normals, only used slots stay on the object."""
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    used = sorted({f.material_index for f in bm.faces})
    remap = {old: new for new, old in enumerate(used)}
    for f in bm.faces:
        f.material_index = remap[f.material_index]
    ob = from_bmesh(name, bm)
    for i in used:
        ob.data.materials.append(M[SLOTS[i]])
    shade_obj(ob, 'auto', angle)
    return ob


# ---------------------------------------------------------------- reading points and paired parts
def P3(x, y, z):
    return (x * H, y * H, z * H)


def traced(x0, y0, center=628, base=1222, height=1197, mirror=True, zoom=3):
    """Points read off a zoomed crop of a front concept -> subject heights. center/base/height: subject column, sole row
    and height in pixels (concept_match.measure). mirror: the crop shows the character's right side, build it on the left."""
    def Q(*pts):
        out = []
        for cx, cy in pts:
            ix, iy = x0 + cx / zoom, y0 + cy / zoom
            out.append(((center - ix if mirror else ix - center) / height, (base - iy) / height))
        return out
    return Q


def shifted(q, dx, dz):
    return [(a + dx, b + dz) for a, b in q]


def interp(k, x):
    """Piecewise linear lookup through [(x, y), ...], clamped at both ends."""
    for (x0, y0), (x1, y1) in zip(k, k[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (max(x, x0) - x0) / (x1 - x0)
    return k[-1][1]


def pair(name, maker):
    """Build <name>_L with maker(part_name), mirror to <name>_R. Returns the L part."""
    L, R = name + '_L', name + '_R'
    ob = None
    if not skip(L):
        ob = maker(L)
    if not skip(R):
        mirror_copy(ob or part(L), R)
    return ob or part(L)


# ---------------------------------------------------------------- walls
def flat(y0, slope=0.0, v0=0.0, s=-1):
    """Front (s=-1) or back (s=1) facing plane; slope leans it with height."""
    return (lambda u, v: Vector((u, y0 + slope * (v - v0), v))), (lambda u, v: Vector((0, s, 0)))


def ellipse(cy, a, b, s=-1):
    """Elliptical wall around a torso or hips, seen from the front (s=-1) or back (s=1)."""
    def surf(u, v):
        return Vector((u, cy + s * b * math.sqrt(max(0.03, 1 - (u / a) ** 2)), v))

    def nrm(u, v):
        p = surf(u, v)
        return Vector((u / (a * a), (p.y - cy) / (b * b), 0)).normalized()
    return surf, nrm


def along(a, b, r0, r1):
    """Limb wall: u = angle in radians (0 = outward in the XZ plane, +pi/2 = front), v = distance along a->b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    out = Vector((-d.z, 0, d.x))
    fr = Vector((0, -1, 0))
    L = (b - a).length

    def nrm(u, v):
        return (out * math.cos(u) + fr * math.sin(u)).normalized()

    def surf(u, v):
        return a + d * v + nrm(u, v) * (r0 + (r1 - r0) * v / L)
    return surf, nrm


def side_wall(xf, cy=0.0):
    """Wall facing +X: u = depth relative to cy, v = height, xf(u, v) = how far out it sits."""
    return (lambda u, v: Vector((xf(u, v), cy + u, v))), (lambda u, v: Vector((1, 0, 0)))


# ---------------------------------------------------------------- outlines
def inset(pts, w):
    """Miter offset of a closed outline toward its inside (clamped so spikes do not cross over)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sign = 1 if area > 0 else -1
    out = []
    for i in range(n):
        p, a, b = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        e0 = (p - a).normalized()
        e1 = (b - p).normalized()
        n0 = Vector((-e0.y, e0.x)) * sign
        n1 = Vector((-e1.y, e1.x)) * sign
        m = n0 + n1
        m = m.normalized() if m.length > 1e-5 else n0
        k = min(w / max(0.25, m.dot(n0)), 1.6 * w)
        out.append(p + m * k)
    return [tuple(q) for q in out]


def flow(pts, sharp=115, min_len=0.012):
    """Spline a closed outline: corners tighter than `sharp` degrees stay crisp tips, the rest flow through Catmull-Rom
    midpoints. Removes duplicate points first (traced outlines repeat them, and they collapse geometry)."""
    clean = []
    for q in pts:
        if not clean or math.dist(q, clean[-1]) > 2e-4:
            clean.append(tuple(q))
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 2e-4:
        clean.pop()
    n = len(clean)
    if n < 3:
        return clean

    def tight(i):
        p, a, b = Vector(clean[i]), Vector(clean[i - 1]), Vector(clean[(i + 1) % n])
        e0, e1 = (a - p), (b - p)
        if e0.length < 1e-6 or e1.length < 1e-6:
            return True
        return math.degrees(e0.angle(e1)) < sharp
    crisp = [tight(i) for i in range(n)]
    out = []
    for i in range(n):
        p1, p2 = Vector(clean[i]), Vector(clean[(i + 1) % n])
        out.append(tuple(p1))
        if (p2 - p1).length < min_len:
            continue
        j = (i + 1) % n
        p0 = p1 if crisp[i] else Vector(clean[i - 1])       # a crisp end gets no tangent from across the corner
        p3 = p2 if crisp[j] else Vector(clean[(i + 2) % n])
        out.append(tuple((p1 + p2) * 0.5 + (p1 + p2 - p0 - p3) * 0.0625))
    return out


def _field(pts, crown):
    """Triangulate an outline in 2D, refine it by size, height each point by its distance to the rim.
    Returns ([(u, v, h)], [tri indices]); the first len(pts) points are the outline, in order."""
    b2 = bmesh.new()
    vs = [b2.verts.new((u, v, 0)) for u, v in pts]
    bmesh.ops.triangulate(b2, faces=[b2.faces.new(vs)], quad_method='BEAUTY', ngon_method='BEAUTY')
    size = max(max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts))
    for _ in range(0 if size < 0.03 else 1 if size < 0.08 else 2):
        inner = [e for e in b2.edges if len(e.link_faces) == 2]
        if not inner:
            break
        bmesh.ops.subdivide_edges(b2, edges=inner, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(b2, faces=b2.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    inner = [e for e in b2.edges if len(e.link_faces) == 2]
    if inner:
        bmesh.ops.beautify_fill(b2, faces=b2.faces[:], edges=inner)
    b2.verts.index_update()
    b2.verts.ensure_lookup_table()
    n = len(pts)

    def rim_dist(c):
        best = 1e9
        for i in range(n):
            a, b = Vector(pts[i]), Vector(pts[(i + 1) % n])
            ab = b - a
            t = max(0.0, min(1.0, (c - a).dot(ab) / max(ab.length_squared, 1e-12)))
            best = min(best, (c - (a + ab * t)).length)
        return best
    dist = [0.0 if i < n else rim_dist(v.co.to_2d()) for i, v in enumerate(b2.verts)]
    top = max(dist) or 1.0
    crown = min(crown, top * 0.25)                          # dome height follows plate width: rims stay crisp, no balloons
    pts3 = [(v.co.x, v.co.y, crown * (1 - (1 - d / top) ** 2)) for v, d in zip(b2.verts, dist)]
    tris = [[v.index for v in f.verts] for f in b2.faces]
    b2.free()
    return pts3, tris


# ---------------------------------------------------------------- pieces
def shell(bm, pts, wall, mat='Plate', rim='Gold', trim=0.007, thick=0.012, raised=0.004, crown=0.008, back='Suit', wall_mat=None,
          sharp=115):
    """One curved plate: raised rim strip around a domed field, side wall and a closed back. pts are in the wall's (u, v)
    space. trim=0 for a plain plate; crown is the dome height; wall_mat lets the side wall differ from the rim, so side
    plates do not read as gold straps when seen edge-on."""
    surf, nrm = wall
    pts = flow(pts, sharp)
    n = len(pts)

    def P(u, v, off):
        return (surf(u, v) + nrm(u, v) * off) * H
    O = [bm.verts.new(P(u, v, raised)) for u, v in pts]
    C = [bm.verts.new(P(u, v, -thick)) for u, v in pts]
    tag([bm.faces.new(C)], back)
    for i in range(n):
        j = (i + 1) % n
        tag([bm.faces.new((O[i], O[j], C[j], C[i]))], wall_mat or rim)
    inner = inset(pts, trim) if trim else pts
    I = [bm.verts.new(P(u, v, 0.0)) for u, v in inner] if trim else O
    if trim:
        for i in range(n):
            j = (i + 1) % n
            tag([bm.faces.new((O[j], O[i], I[i], I[j]))], rim)
    base = raised if not trim else 0.0
    verts, tris = _field(inner, crown)
    vs = I + [bm.verts.new(P(u, v, base + h)) for u, v, h in verts[n:]]
    for t in tris:
        tag([bm.faces.new([vs[i] for i in t])], mat)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])


def scale(bm, u, v, w, h, wall, mat='Scale', lift=0.004):
    """One closed overlapping kite scale, 8 tris."""
    surf, nrm = wall

    def P(a, b, off):
        return (surf(a, b) + nrm(a, b) * off) * H
    rim = [(u, v + h * 0.5), (u + w / 2, v + h * 0.12), (u, v - h * 0.5), (u - w / 2, v + h * 0.12)]
    R = [bm.verts.new(P(a, b, 0.001 + (lift * 0.7 if b < v else 0))) for a, b in rim]
    c0 = bm.verts.new(P(u, v - h * 0.05, lift))
    c1 = bm.verts.new(P(u, v, -0.008))
    for i in range(4):
        j = (i + 1) % 4
        tag([bm.faces.new((R[j], R[i], c0)), bm.faces.new((R[i], R[j], c1))], mat)


def leaf(bm, base, tip, n, w, mat='Plate', r=0.008):
    """Closed leaf with a raised mid rib, 8 tris. For crests and feather mass."""
    b, t, nv = Vector(base), Vector(tip), Vector(n).normalized()
    d = (t - b).normalized()
    e = d.cross(nv).normalized()
    m = b + (t - b) * 0.38
    ring = [bm.verts.new(q * H) for q in (t, m + e * w, b, m - e * w)]
    top = bm.verts.new((m + nv * r) * H)
    under = bm.verts.new((m - nv * r * 0.6) * H)
    for i in range(4):
        j = (i + 1) % 4
        tag([bm.faces.new((ring[j], ring[i], top)), bm.faces.new((ring[i], ring[j], under))], mat)


def spike(bm, base, tip, r, n=4, mat='Gold'):
    """Pointed n-sided cone from base to tip."""
    b, t = Vector(base), Vector(tip)
    d = (t - b).normalized()
    e1 = d.orthogonal().normalized()
    e2 = d.cross(e1)
    ring = [bm.verts.new((b + (e1 * math.cos(a) + e2 * math.sin(a)) * r) * H)
            for a in (2 * math.pi * i / n for i in range(n))]
    top = bm.verts.new(t * H)
    for i in range(n):
        tag([bm.faces.new((ring[i], ring[(i + 1) % n], top))], mat)
    tag([bm.faces.new(list(reversed(ring)))], mat)


def lens(bm, pts, cy, depth, mat='Plate'):
    """Closed dome through a front-view outline: sharp edge at cy, stepped inset rings to +-depth. Underlay for plates."""
    pts = flow(pts)

    def ring(q, y):
        return [bm.verts.new(P3(a, y, b)) for a, b in q]
    edge = ring(pts, cy)
    for s in (-1, 1):
        r1 = ring(inset(pts, 0.018), cy + s * depth * 0.72)
        r2 = ring(inset(pts, 0.040), cy + s * depth)
        for a, b in ((edge, r1), (r1, r2)):
            for i in range(len(pts)):
                j = (i + 1) % len(pts)
                tag([bm.faces.new((a[i], a[j], b[j], b[i]))], mat)
        tag([bm.faces.new(r2)], mat)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])


def sweep(bm, pts, radii, n=8, flat_y=1.0, mat='Suit', cap=True):
    """Limb: rings of n verts along pts, elliptical via flat_y (depth / width)."""
    rings = []
    P = [Vector(p) for p in pts]
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        e1 = Vector((0, 1, 0)).cross(d).normalized()
        e2 = d.cross(e1).normalized()
        r = radii[i]
        rings.append([bm.verts.new((p + (e1 * math.cos(a) + e2 * flat_y * math.sin(a)) * r) * H)
                      for a in (2 * math.pi * k / n for k in range(n))])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            l = (k + 1) % n
            tag([bm.faces.new((a[k], a[l], b[l], b[k]))], mat)
    if cap:
        tag([bm.faces.new(list(reversed(rings[0])))], mat)
        tag([bm.faces.new(rings[-1])], mat)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])


def loft(bm, sections, cx, mat='Suit'):
    """Foot-style loft along Y. sections: (y, half width, height, z0). cx: centre x, or a function of y."""
    rings = []
    for y, hw, h, z0 in sections:
        c = cx(y) if callable(cx) else cx
        prof = [(-hw, z0), (hw, z0), (hw, z0 + h * 0.55), (hw * 0.6, z0 + h), (-hw * 0.6, z0 + h), (-hw, z0 + h * 0.55)]
        rings.append([bm.verts.new(P3(c + x, y, z)) for x, z in prof])
    for a, b in zip(rings, rings[1:]):
        for k in range(6):
            l = (k + 1) % 6
            tag([bm.faces.new((a[k], a[l], b[l], b[k]))], mat)
    tag([bm.faces.new(rings[0])], mat)
    tag([bm.faces.new(list(reversed(rings[-1])))], mat)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
