"""Модели для игры «Лесная почта». Запуск: blender -b --factory-startup --python make.py"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix, Euler, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
os.makedirs(OUT, exist_ok=True)
V = Vector
R = math.radians


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return V([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c])


# ---------- материалы: цвет лежит в вершинах, поэтому на файл хватает 1-3 материалов
def mats():
    def m(name, rough, metal=0, emit=None, strength=0):
        mt = bpy.data.materials.new(name)
        mt.use_nodes = True
        p = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        if emit:
            c = (*lin(emit), 1)
            p.inputs["Base Color"].default_value = c
            p.inputs["Emission Color"].default_value = c
            p.inputs["Emission Strength"].default_value = strength
        else:
            a = mt.node_tree.nodes.new("ShaderNodeVertexColor")
            a.layer_name = "Color"
            mt.node_tree.links.new(a.outputs[0], p.inputs["Base Color"])
        return mt
    return {"matte": m("MAT_Matte", .88), "paint": m("MAT_Paint", .38), "metal": m("MAT_Metal", .3, .85),
            "glass": m("MAT_Glass", .08, .1), "glow": m("MAT_Glow", .5, 0, "#FFD27A", 2.2),
            "red": m("MAT_GlowRed", .5, 0, "#FF3B24", 1.6), "eye": m("MAT_Eye", .4, 0, "#FF9A12", 2.2)}


# ---------- заготовки
def box(x, y, z, bev=0, seg=2):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1)
    bmesh.ops.scale(b, vec=(x, y, z), verts=b.verts)
    if bev:
        bmesh.ops.bevel(b, geom=b.edges[:], offset=min(bev, min(x, y, z) * .45), segments=seg, profile=.5, affect="EDGES")
    return b


def cyl(r1, r2, h, n=12, bev=0):
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=n, radius1=r1, radius2=r2, depth=h)
    if bev:
        e = [e for e in b.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
        bmesh.ops.bevel(b, geom=e, offset=bev, segments=2, profile=.5, affect="EDGES")
    return b


def ico(r, sub=2, rough=0, freq=1.5, seed=0, scale=(1, 1, 1)):
    b = bmesh.new()
    bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
    for v in b.verts:
        k = 1 + rough * noise.noise(v.co * freq + V((seed * 7.3, seed * 3.1, seed)))
        v.co = V((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) * r * k
    return b


def extr(prof, w, bev=0, seg=2):
    """Профиль (y, z), вытянутый по X на ширину w."""
    b = bmesh.new()
    a = [b.verts.new((-w / 2, y, z)) for y, z in prof]
    c = [b.verts.new((w / 2, y, z)) for y, z in prof]
    b.faces.new(a)
    b.faces.new(c[::-1])
    n = len(prof)
    for i in range(n):
        b.faces.new((a[i], c[i], c[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    if bev:
        bmesh.ops.bevel(b, geom=b.edges[:], offset=bev, segments=seg, profile=.5, affect="EDGES")
    return b


def arc(r0, r1, a0, a1, w, n=9, bev=.02):
    p = [(math.cos(R(a0 + (a1 - a0) * i / n)), math.sin(R(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return extr([(c * r1, s * r1) for c, s in p] + [(c * r0, s * r0) for c, s in reversed(p)], w, bev, 1)


def tube(pts, rad, n=7):
    b = bmesh.new()
    pts = [V(p) for p in pts]
    rad = rad if hasattr(rad, "__len__") else [rad] * len(pts)
    rings = []
    up = V((0, 0, 1))
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.cross(up if abs(d.dot(up)) < .95 else V((0, 1, 0))).normalized()
        w = d.cross(u)
        rings.append([b.verts.new(p + (u * math.cos(t) + w * math.sin(t)) * max(rad[i], .002))
                      for t in (2 * math.pi * k / n for k in range(n))])
    for a, c in zip(rings, rings[1:]):
        for k in range(n):
            b.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
    b.faces.new(rings[0][::-1])
    b.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return b


def lathe(prof, n=14):
    """Профиль (радиус, высота) вокруг Z."""
    b = bmesh.new()
    rings = [[b.verts.new((max(r, .001) * math.cos(2 * math.pi * k / n), max(r, .001) * math.sin(2 * math.pi * k / n), z))
              for k in range(n)] for r, z in prof]
    for a, c in zip(rings, rings[1:]):
        for k in range(n):
            b.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
    b.faces.new(rings[0][::-1])
    b.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return b


def text(s, size, depth):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y, cu.resolution_u = s, size, depth, "CENTER", "CENTER", 2
    o = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    b = bmesh.new()
    b.from_mesh(me)
    bpy.data.objects.remove(o)
    return b


def fuse(parts, voxel, tris):
    """Сплавить простые формы в одно тело: воксели, сглаживание, меньше треугольников."""
    b = bmesh.new()
    for p, m in parts:
        p.transform(m)
        me = bpy.data.meshes.new("x")
        p.to_mesh(me)
        b.from_mesh(me)
    me = bpy.data.meshes.new("fuse")
    b.to_mesh(me)
    o = bpy.data.objects.new("fuse", me)
    bpy.context.collection.objects.link(o)
    r = o.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size = "VOXEL", voxel
    s = o.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = .5, 4
    t = o.modifiers.new("t", "TRIANGULATE")
    dg = bpy.context.evaluated_depsgraph_get()
    n = len(o.evaluated_get(dg).data.polygons)
    d = o.modifiers.new("d", "DECIMATE")
    d.ratio = min(1, tris / max(n, 1))
    dg = bpy.context.evaluated_depsgraph_get()
    res = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    b = bmesh.new()
    b.from_mesh(res)
    bpy.data.objects.remove(o)
    return b


def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    return Matrix.Translation((x, y, z)) @ Euler((R(rx), R(ry), R(rz))).to_matrix().to_4x4() @ Matrix.Scale(s, 4)


def aim(p, d, roll=0):
    """Поставить ось Z заготовки вдоль направления d."""
    return Matrix.Translation(p) @ V(d).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")


class Obj:
    def __init__(s, name, origin=(0, 0, 0), parent=None, smooth=False):
        s.name, s.origin, s.parent, s.smooth = name, V(origin), parent, smooth
        s.bm = bmesh.new()
        s.cl = s.bm.loops.layers.float_color.new("Color")
        s.slots = []

    def add(s, b, m=None, col="#888888", mat="matte", jit=.06, ao=None, smooth=None):
        """ao=(z0, z1, k): к низу (z0) цвет темнее в k раз."""
        if m is not None:
            b.transform(m)
            if m.determinant() < 0:
                bmesh.ops.reverse_faces(b, faces=b.faces)
        b.normal_update()
        if mat not in s.slots:
            s.slots.append(mat)
        mi = s.slots.index(mat)
        vs = {v: s.bm.verts.new(v.co) for v in b.verts}
        base = lin(col) if isinstance(col, str) else None
        for f in b.faces:
            nf = s.bm.faces.new([vs[v] for v in f.verts])
            nf.material_index = mi
            nf.smooth = s.smooth if smooth is None else smooth
            k = 1 + random.uniform(-jit, jit)
            for l, v in zip(nf.loops, f.verts):
                c = (base if base is not None else col(v.co, f.normal)) * k
                if ao:
                    t = min(max((v.co.z - ao[0]) / (ao[1] - ao[0]), 0), 1)
                    c = c * (ao[2] + (1 - ao[2]) * t)
                l[s.cl] = (*[min(max(x, 0), 1) for x in c], 1)
        b.free()
        return s

    def build(s, M, objs):
        bmesh.ops.translate(s.bm, vec=-s.origin, verts=s.bm.verts)
        me = bpy.data.meshes.new(s.name)
        if s.smooth:
            s.bm.normal_update()
            for e in s.bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0) > R(48):
                    e.smooth = False
        s.bm.to_mesh(me)
        for k in s.slots:
            me.materials.append(M[k])
        o = bpy.data.objects.new(s.name, me)
        bpy.context.collection.objects.link(o)
        o.location = s.origin
        if s.smooth:
            w = o.modifiers.new("wn", "WEIGHTED_NORMAL")
            w.keep_sharp = True
        objs[s.name] = o
        if s.parent:
            p = objs[s.parent]
            o.parent = p
            o.location = s.origin - p.location
        return o


def export(fname, objs):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, fname), export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_animations=False)
    t = 0
    for o in objs:
        o.data.calc_loop_triangles()
        t += len(o.data.loop_triangles)
    print(f"TRIS {fname} {t}")


def make(fname, fn, seed=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(seed)
    M, objs = mats(), {}
    for o in fn():
        o.build(M, objs)
    export(fname, list(objs.values()))


# ================= ГРУЗОВИК (vehicle-artist: сначала пропорции, потом панели; колёса отдельно)
RED, DRED, CREAM, CHROME, DARK, WOOD = "#C8402B", "#8E2A22", "#F3E3BF", "#D9D4C8", "#2B2A2E", "#B07A45"


def envelope(o, M, w=.36, h=.24):
    o.add(box(w, .02, h, .004, 1), M, "#FFF6DF", "paint", 0)
    for sx in (-1, 1):
        o.add(box(w * .6, .012, .014), M @ at(sx * w * .235, -.012, h * .18, 0, -sx * 33, 0), RED, "paint", 0)
    o.add(cyl(.028, .028, .016, 8), M @ at(0, -.014, -.005, 90), RED, "paint", 0)


def truck():
    b = Obj("Body", smooth=True)
    b.add(box(1.05, 3.55, .16, .03), at(0, 0, .52), DARK)
    for y in (-1.22, 1.15):
        b.add(cyl(.06, .06, 1.5, 8), at(0, y, .46, 0, 90), DARK, "metal")
    # капот и кабина
    b.add(extr([(-1.86, .62), (-1.9, 1.0), (-1.74, 1.2), (-.74, 1.33), (-.74, .62)], 1.16, .075, 3), None, RED, "paint", .01, (.5, 1.1, .72))
    b.add(box(.1, 1.0, .03, .012), at(0, -1.26, 1.275, 7.5), CREAM, "paint", 0)
    b.add(extr([(-.86, .6), (-.84, 1.34), (.3, 1.36), (.3, .6)], 1.64, .08, 3), None, RED, "paint", .01, (.5, 1.1, .72))
    b.add(box(1.655, 1.02, .1, .02), at(0, -.27, 1.27), CREAM, "paint", .01)
    b.add(extr([(-.78, 1.3), (-.5, 2.0), (.2, 2.02), (.27, 1.3)], 1.48, .05, 2), None, CREAM, "paint", .01)
    b.add(box(1.28, .03, .5, .012), at(0, -.677, 1.655, -21.8), "#6FB3C9", "glass", 0)
    b.add(box(.05, .05, .56, .01), at(0, -.685, 1.655, -21.8), CREAM, "paint", 0)
    b.add(extr([(-.61, 1.4), (-.43, 1.86), (.1, 1.88), (.14, 1.4)], 1.51, .01, 1), None, "#6FB3C9", "glass", 0)
    b.add(box(.9, .03, .4, .012), at(0, .243, 1.66, 5.5), "#6FB3C9", "glass", 0)
    b.add(box(1.68, 1.1, .13, .055, 3), at(0, -.19, 2.06, 1.2), RED, "paint", .01)
    b.add(box(1.5, .3, .05, .02), at(0, -.78, 2.02, 14), DRED, "paint", .01)
    # дворники
    for x in (-.32, .3):
        b.add(box(.36, .012, .018), at(x, -.79, 1.46, -21.8, 22), DARK)
    # решётка, фары, бампер
    b.add(box(.78, .07, .4, .03), at(0, -1.9, .88, -4), CREAM, "paint", .01)
    for i in range(6):
        b.add(box(.05, .05, .3, .012, 1), at(-.275 + i * .11, -1.925, .88, -4), DARK)
    for sx in (-1, 1):
        b.add(cyl(.185, .13, .22, 16, .02), at(sx * .72, -1.7, 1.12, 90), CREAM, "paint", .01)
        b.add(cyl(.15, .15, .05, 16, .012), at(sx * .72, -1.82, 1.12, 90), "#FFE2A0", "glow", 0)
        b.add(cyl(.05, .05, .05, 10), at(sx * .72, -1.86, .86, 90), "#FF9A3C", "paint", 0)
        # крылья и подножки
        b.add(arc(.54, .62, -8, 188, .42), at(sx * .82, -1.22, .46), DRED, "paint", .01)
        b.add(arc(.54, .61, 4, 176, .2), at(sx * .965, 1.15, .46), DRED, "paint", .01)
        b.add(box(.36, 1.12, .07, .025), at(sx * .84, -.04, .47), DARK)
        for k in range(4):
            b.add(box(.3, .03, .02), at(sx * .84, -.4 + k * .24, .512), CHROME, "metal", 0)
        # дверь: швы, ручка, конверт почты
        for y in (-.66, .17):
            b.add(box(.012, .016, .5), at(sx * .822, y, .93), DRED, "paint", 0)
        b.add(box(.012, .84, .016), at(sx * .822, -.245, .68), DRED, "paint", 0)
        b.add(box(.04, .14, .03, .01), at(sx * .84, .06, 1.16), CHROME, "metal", 0)
        envelope(b, at(sx * .826, -.27, .93, 0, 0, 90 * sx))
        # зеркала
        b.add(tube([(sx * .78, -.6, 1.5), (sx * .98, -.7, 1.56), (sx * .98, -.7, 1.7)], .016, 6), None, CHROME, "metal", 0)
        b.add(box(.15, .04, .24, .02), at(sx * .99, -.71, 1.7), CREAM, "paint", 0)
        # задние огни и брызговики
        b.add(box(.13, .04, .13, .015), at(sx * .68, 2.005, .74), "#FF3B24", "red", 0)
        b.add(box(.36, .02, .26), at(sx * .82, 1.74, .4, 6), DARK)
    b.add(box(1.72, .13, .17, .05, 3), at(0, -2.04, .56), CHROME, "metal", .01)
    b.add(box(.42, .02, .13, .008), at(0, -2.115, .57), "#FFF6DF", "paint", 0)
    b.add(text("ПОЧТА", .115, .004), at(0, -2.128, .57, 90), DARK)
    b.add(box(1.5, .1, .12, .03), at(0, 2.0, .58), CHROME, "metal", .01)
    # деревянный кузов
    for i in range(7):
        b.add(box(.235, 1.66, .06, .012, 1), at(-.72 + i * .24, 1.14, .97), WOOD, jit=.14)
    b.add(box(1.72, 1.7, .08), at(0, 1.14, .91), DRED)
    for z in (1.08, 1.24, 1.4):
        for sx in (-1, 1):
            b.add(box(.045, 1.7, .12, .012, 1), at(sx * .84, 1.14, z), WOOD, jit=.16)
        b.add(box(1.66, .045, .12, .012, 1), at(0, .34, z), WOOD, jit=.16)
    for z in (1.08, 1.24):
        b.add(box(1.66, .045, .12, .012, 1), at(0, 1.96, z), WOOD, jit=.16)
    for sx in (-1, 1):
        for y in (.36, 1.14, 1.93):
            b.add(box(.05, .07, .56, .012, 1), at(sx * .88, y, 1.21), "#7B4F2C")
    # багажник на крыше: скрученное одеяло, фонарь, рожок
    for sx in (-1, 1):
        b.add(tube([(sx * .6, -.55, 2.12), (sx * .6, -.55, 2.22), (sx * .6, .22, 2.22), (sx * .6, .22, 2.12)], .018, 6), None, CHROME, "metal", 0)
    for y in (-.5, -.15, .18):
        b.add(cyl(.016, .016, 1.2, 6), at(0, y, 2.22, 0, 90), CHROME, "metal", 0)
    b.add(cyl(.14, .14, .95, 12, .03), at(-.08, .02, 2.36, 0, 90), "#4E7A5C", jit=.04)
    for x in (-.36, .2):
        b.add(cyl(.148, .148, .05, 12), at(x, .02, 2.36, 0, 90), "#7B4F2C")
    b.add(box(.42, .3, .2, .03), at(.1, -.36, 2.33, 0, 0, 8), "#9A6B3F")
    b.add(tube([(-.5, .34, 1.0), (-.5, .34, 2.2), (-.5, .44, 2.32)], [.05, .05, .055], 8), None, CHROME, "metal", 0)
    yield b
    for n, x, y in (("Wheel_FL", .82, -1.22), ("Wheel_FR", -.82, -1.22), ("Wheel_RL", .82, 1.15), ("Wheel_RR", -.82, 1.15)):
        w = Obj(n, (x, y, .46), smooth=True)
        T = at(x, y, .46, 0, 90)
        sg = 1 if x > 0 else -1
        w.add(cyl(.43, .43, .3, 20, .06), T, "#35333A", jit=.03)
        for k in range(16):
            w.add(box(.17, .1, .06, .015, 1), at(x, y, .46, k * 22.5) @ at(sg * .07 * (-1) ** k, 0, .425), "#28262C", jit=.05)
        w.add(cyl(.27, .27, .05, 18, .015), at(x + sg * .145, y, .46, 0, 90), CREAM, "paint", .01)
        w.add(cyl(.12, .09, .07, 12, .015), at(x + sg * .185, y, .46, 0, 90 * sg), CHROME, "metal", 0)
        for k in range(5):
            a = k * math.tau / 5
            w.add(cyl(.026, .026, .03, 6), at(x + sg * .176, y + math.cos(a) * .19, .46 + math.sin(a) * .19, 0, 90), DRED, "paint", 0)
        yield w


# ================= РАСТЕНИЯ (vegetation-artist: ствол -> ветви -> крона; низ темнее, кончики светлее)
def spruce():
    t = Obj("Spruce")
    t.add(tube([(0, 0, -.2), (0, 0, .15), (.02, 0, .7), (.03, .02, 3), (0, 0, 6.4)], [.5, .34, .22, .15, .03], 8), None, "#6B4630", ao=(-.2, 1.5, .55), jit=.12)
    for k in range(5):
        a = k * math.tau / 5 + .3
        t.add(tube([(math.cos(a) * .15, math.sin(a) * .15, .3), (math.cos(a) * .55, math.sin(a) * .55, -.08)], [.12, .04], 5), None, "#5C3B29")
    inner, mid, tip = lin("#173D35"), lin("#2F6B47"), lin("#8DB255")
    L = 7
    for i in range(L):
        u = i / (L - 1)
        z, r, h = 1.25 + u * 4.7, 1.95 * (1 - u) ** .85 + .34, 1.55 - u * .55
        n = 15 - i
        b = bmesh.new()
        top = b.verts.new((random.uniform(-.04, .04), random.uniform(-.04, .04), z + h))
        ring, under = [], b.verts.new((0, 0, z + h * .28))
        ph = random.random() * 6
        for k in range(n * 2):
            a = ph + k * math.pi / n
            q = r * ((1 + random.uniform(-.1, .14)) if k % 2 == 0 else .66)
            ring.append(b.verts.new((math.cos(a) * q, math.sin(a) * q, z - (random.uniform(.12, .32) if k % 2 == 0 else -.1))))
        midr = [b.verts.new((v.co.x * .5, v.co.y * .5, z + h * .42)) for v in ring]
        m = n * 2
        for k in range(m):
            j = (k + 1) % m
            b.faces.new((top, midr[k], midr[j]))
            b.faces.new((midr[k], ring[k], ring[j], midr[j]))
            b.faces.new((under, ring[j], ring[k]))

        def c(p, nn, z=z, r=r, h=h, u=u):
            e = min(math.hypot(p.x, p.y) / r, 1)
            if nn.z < -.1:
                return inner
            return inner.lerp(mid, min(1, e * 1.5 + .25)).lerp(tip, max(0, e - .62) * 1.7 + u * .18)
        t.add(b, None, c, jit=.1)
    yield t


def oak():
    t = Obj("Oak")
    t.add(tube([(0, 0, -.2), (0, 0, .12), (.05, .02, .8), (-.05, .05, 1.7), (.1, 0, 2.7), (.15, 0, 3.8)], [.62, .42, .29, .25, .2, .1], 9), None, "#74503A", ao=(-.2, 1.6, .5), jit=.12)
    for k in range(5):
        a = k * math.tau / 5
        t.add(tube([(math.cos(a) * .2, math.sin(a) * .2, .32), (math.cos(a) * .75, math.sin(a) * .75, -.08)], [.15, .04], 5), None, "#654433")
    ends = [((1.35, .3, 3.5), 1.9), ((-1.3, .5, 3.7), 1.7), ((.2, -1.3, 3.4), 1.8), ((-.2, 1.3, 3.9), 2.2)]
    for e, z in ends:
        e = V(e)
        t.add(tube([(0, 0, z), V((e.x * .45, e.y * .45, z + .45)), e], [.15, .11, .05], 6), None, "#74503A", jit=.12)
    lo, mi, hi = lin("#2F5A33"), lin("#6E9A3A"), lin("#D9C04E")
    puffs = [((1.4, .3, 3.75), 1.12), ((-1.35, .5, 3.95), 1.1), ((.25, -1.3, 3.65), 1.12), ((-.2, 1.25, 4.2), 1.1), ((.1, 0, 4.95), 1.35)]
    for i, (p, r) in enumerate(puffs):
        def c(q, n, p=p, r=r):
            k = min(max((q.z - 2.9) / 3.2, 0), 1) * .6 + (n.z * .5 + .5) * .4
            return lo.lerp(mi, min(k * 1.9, 1)).lerp(hi, max(0, k - .62) * 1.9)
        t.add(ico(r, 3 if i in (0, 4) else 2, .34, 1.9, i + 1, (1.05, 1.05, .82)), at(*p, rz=i * 40), c, jit=.09)
    # листья-карточки ломают круглый силуэт
    for k in range(60):
        p, r = random.choice(puffs)
        d = V((random.gauss(0, 1), random.gauss(0, 1), random.gauss(.25, .8))).normalized()
        b = bmesh.new()
        s = random.uniform(.2, .34)
        f = [b.verts.new(q) for q in ((0, 0, 0), (s * .45, 0, s * .6), (0, .05, s * 1.5), (-s * .45, 0, s * .6))]
        b.faces.new(f)
        b.faces.new([b.verts.new(v.co) for v in reversed(f)])
        t.add(b, aim(V(p) + V((d.x * 1.02, d.y * 1.02, d.z * .8)) * r, d + V((0, 0, .3)), random.random() * 6), "#B9BD4A" if d.z > 0 else "#5E8A38", jit=.15)
    yield t


def bush():
    t = Obj("Bush")
    lo, hi = lin("#27502F"), lin("#93B54B")
    for i, (x, y, z, r) in enumerate([(0, 0, .42, .5), (.42, .12, .3, .36), (-.4, .18, .32, .38), (.1, -.4, .28, .34), (-.15, .42, .3, .34)]):
        t.add(ico(r, 2, .4, 2.6, i + 3, (1, 1, .9)), at(x, y, z), lambda p, n: lo.lerp(hi, min(max(p.z * .75 + n.z * .3, 0), 1)), jit=.1)
    for k in range(13):
        a, e = random.random() * 6.28, random.uniform(.35, 1.2)
        d = V((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        t.add(ico(.05, 1), at(*(d * .6 + V((0, 0, .26)))), "#E0452F", jit=.1)
    for k in range(70):  # листья-карточки, чтобы куст не был похож на камень
        a, e = random.random() * 6.28, random.uniform(.0, 1.4)
        d = V((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        q = random.uniform(.13, .2)
        b = bmesh.new()
        f = [b.verts.new(c) for c in ((0, 0, 0), (q * .5, 0, q * .7), (0, .03, q * 1.6), (-q * .5, 0, q * .7))]
        b.faces.new(f)
        b.faces.new([b.verts.new(v.co) for v in reversed(f)])
        t.add(b, aim(V((d.x * .62, d.y * .62, .3 + d.z * .5)), d + V((0, 0, .5)), random.random() * 6), "#A9C455" if d.z > .45 else "#5F8F3B", jit=.16)
    for k in range(9):
        a = k * .7
        t.add(tube([(math.cos(a) * .4, math.sin(a) * .4, .05), (math.cos(a) * .62, math.sin(a) * .62, .35), (math.cos(a) * .82, math.sin(a) * .82, .42)], [.035, .03, .003], 3), None, "#7DA544")
    yield t


def grass():
    t = Obj("Grass")
    lo, hi = lin("#3C6A2C"), lin("#B9CC58")
    for k in range(12):
        a, d, h = k * 2.4, .03 + .02 * k, random.uniform(.26, .5)
        w, lean = random.uniform(.028, .042), random.uniform(.06, .2)
        c, s = math.cos(a), math.sin(a)
        b = bmesh.new()
        o = V((c * d, s * d, 0))
        sd, dr = V((-s, c, 0)) * w, V((c, s, 0))
        q = [b.verts.new(o - sd), b.verts.new(o + sd), b.verts.new(o + sd * .7 + dr * lean * .35 + V((0, 0, h * .6))),
             b.verts.new(o - sd * .7 + dr * lean * .35 + V((0, 0, h * .6))), b.verts.new(o + dr * lean + V((0, 0, h)))]
        b.faces.new(q[:4])
        b.faces.new((q[3], q[2], q[4]))
        t.add(b, None, lambda p, n: lo.lerp(hi, min(p.z / .42, 1)), jit=.1, smooth=True)
    yield t


def rock():
    t = Obj("Rock")
    for (x, y, z, r, sd, sc) in ((0, 0, .36, .72, 4, (1.05, .85, .9)), (.62, -.3, .14, .34, 9, (1, 1, .8)), (-.55, -.42, .08, .24, 5, (1, 1, .8))):
        b = ico(r, 3 if r > .5 else 2, .25, 1.2, sd, sc)
        rnd = random.Random(sd)
        for _ in range(15):  # сколы: вершины за плоскостью прижимаются к ней
            n = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(.2, .8))).normalized()
            d = r * rnd.uniform(.66, .84)
            for v in b.verts:
                k = v.co.dot(n) - d
                if k > 0:
                    v.co -= n * k
        bmesh.ops.dissolve_limit(b, angle_limit=R(5), verts=b.verts, edges=b.edges)
        st, ms = lin("#8A8580"), lin("#7E9A42")
        t.add(b, at(x, y, z, 0, 0, sd * 30), lambda p, n: ms if n.z > .8 else st.lerp(lin("#B5A692"), max(0, n.z) * .7), jit=.09, ao=(-.1, .5, .5))
    yield t


# ================= ЗВЕРЬ (creature-artist: хищник, 60% массы впереди, холка, запястье и скакательный сустав)
BARK, BARKD, MOSS, MOSSL, BONE = lin("#5A4A44"), lin("#2E2730"), lin("#4F7A3E"), lin("#A6BE56"), "#E9DDBE"


def hide(p, n):
    c = BARKD.lerp(BARK, min(max(p.z / 1.5, 0), 1))
    return c.lerp(MOSS, min(max((n.z - .35) * 1.7, 0), 1) * min(max((p.z - 1.15) * 2.2, 0), 1))


def tuft(o, p, d, ln, w, light=.5):
    """Клок мха: сплющенный загнутый шип, кончик светлее."""
    p, d = V(p), V(d).normalized()
    e = p + d * ln
    b = tube([p - d * .05, p + d * ln * .45 + V((0, 0, ln * .12)), e], [w, w * .72, .003], 5)
    o.add(b, None, lambda q, n: MOSS.lerp(MOSSL, min((q - p).length / ln, 1) * light + .05), jit=.14)


def beast():
    b = Obj("Body", (0, 0, 1.15))
    b.add(fuse([
        (ico(.56, 3, scale=(.86, 1.1, 1.02)), at(0, -.55, 1.3)), (ico(.42, 3, scale=(.9, .9, .9)), at(0, -.42, 1.68)),
        (ico(.45, 3, scale=(.85, 1.3, .86)), at(0, .12, 1.22)), (ico(.42, 3, scale=(.86, 1.05, .95)), at(0, .72, 1.22)),
        (tube([(0, -.7, 1.55), (0, -1.02, 1.68), (0, -1.22, 1.7)], [.42, .32, .25], 12), at()),
        (ico(.3, 2, scale=(.6, .9, 1.25)), at(.36, -.6, 1.2)), (ico(.3, 2, scale=(.6, .9, 1.25)), at(-.36, -.6, 1.2)),
        (ico(.3, 2, scale=(.6, 1, 1.2)), at(.3, .76, 1.12)), (ico(.3, 2, scale=(.6, 1, 1.2)), at(-.3, .76, 1.12))], .07, 1300), None, hide, jit=.1)
    for i in range(46):  # грива вдоль хребта
        u = i / 45
        y = -1.12 + u * 1.95
        z = 1.95 - .05 * math.cos(u * 5) - max(0, u - .28) * .58 + (.12 if .1 < u < .4 else 0)
        sx = random.uniform(-.32, .32)
        tuft(b, (sx, y, z - abs(sx) * .55 - .04), (sx * 1.6, .85, .75 - u * .4), random.uniform(.3, .5) * (1.15 - u * .5), .1, .9)
    for i in range(16):  # воротник
        a = R(200 + i * 140 / 15) if i % 2 else R(-20 - i * 8)
        tuft(b, (math.cos(a) * .34, -1.0, 1.55 + math.sin(a) * .34), (math.cos(a), .9, math.sin(a) - .3), .42, .1, .5)
    for p in ((.2, -.45, 2.1), (-.22, -.2, 2.0), (.15, .35, 1.74)):  # грибы на спине
        b.add(cyl(.035, .03, .14, 6), at(*p), "#E9DDBE")
        b.add(lathe([(.11, .05), (.1, .09), (.05, .14), (0, .15)], 8), at(*p), "#E2703A")
    yield b

    h = Obj("Head", (0, -1.12, 1.68), "Body")
    h.add(fuse([
        (ico(.29, 3, scale=(1, 1.05, .92)), at(0, -1.34, 1.74)),
        (tube([(0, -1.4, 1.7), (0, -1.68, 1.62), (0, -1.96, 1.58)], [.23, .17, .115], 10), at()),
        (ico(.12, 2, scale=(1.1, 1, .7)), at(.13, -1.5, 1.88)), (ico(.12, 2, scale=(1.1, 1, .7)), at(-.13, -1.5, 1.88))], .04, 620), None, hide, jit=.08)
    h.add(fuse([(tube([(0, -1.35, 1.5), (0, -1.62, 1.39), (0, -1.86, 1.36)], [.15, .115, .075], 8), at())], .035, 160), None, lambda p, n: BARKD, jit=.1)
    h.add(box(.18, .42, .05, .01), at(0, -1.66, 1.46, 8), "#7A2430")
    h.add(ico(.075, 2, scale=(1.2, .8, .8)), at(0, -2.06, 1.62), "#1B171C", "paint")
    for sx in (-1, 1):
        h.add(ico(.062, 2, scale=(1, .6, .62)), at(sx * .165, -1.585, 1.81, 0, sx * 22, sx * 24), "#FFC02E", "eye", 0)
        h.add(box(.17, .09, .045, .012), at(sx * .155, -1.6, 1.875, 0, sx * 24, sx * 12), "#2E2730")
        for k in range(4):
            s = 1.5 if k == 0 else 1
            h.add(cyl(.022 * s, .002, .1 * s, 5), at(sx * (.07 + k * .022), -1.96 + k * .11, 1.5 - .02 * s, 180), BONE)
            h.add(cyl(.018, .002, .08, 5), at(sx * (.05 + k * .02), -1.86 + k * .11, 1.45), BONE)
        # ухо
        h.add(tube([(sx * .2, -1.27, 1.9), (sx * .36, -1.2, 2.05), (sx * .5, -1.08, 2.1)], [.09, .075, .003], 5), None, hide)
        # рога-ветки
        P = [V((sx * .13, -1.3, 1.96)), V((sx * .28, -1.18, 2.24)), V((sx * .52, -1.1, 2.46)), V((sx * .62, -1.16, 2.78))]
        h.add(tube(P, [.06, .05, .038, .004], 6), None, "#8C6E4C", ao=(1.9, 2.5, .6), jit=.1)
        for a, d, l in ((P[1], (sx * -.1, -.75, .75), .36), (P[2], (sx * .9, .1, .5), .36), (P[2], (sx * .1, -.8, .6), .28)):
            e = a + V(d).normalized() * l
            h.add(tube([a, a.lerp(e, .5) + V((0, 0, -.03)), e], [.036, .026, .003], 5), None, "#A88A60", jit=.1)
        for d in (P[2], P[1]):
            tuft(h, d, (sx * .3, .2, -1), .2, .04, 1)
    for k in range(9):
        tuft(h, (random.uniform(-.14, .14), -1.42 + k * .03, 1.96), (random.uniform(-.4, .4), .9, .5), .24, .06, 1)
    for k in range(7):  # борода из мха
        tuft(h, (random.uniform(-.08, .08), -1.72 + k * .06, 1.33), (0, .35, -1), random.uniform(.16, .28), .045, 1)
    yield h

    t = Obj("Tail", (0, 1.08, 1.32), "Body")
    pts = [V((0, 1.0, 1.34)), V((0, 1.3, 1.3)), V((0, 1.6, 1.12)), V((0, 1.85, 1.08))]
    t.add(tube(pts, [.15, .12, .1, .03], 7), None, hide)
    for k in range(22):
        u = k / 21 * 2.99
        i = int(u)
        p = pts[i].lerp(pts[i + 1], u - i)
        a = k * 2.4
        tuft(t, p, (math.cos(a) * .6, 1, math.sin(a) * .6 - .1), .34, .08, .8)
    yield t

    for n, sx, front in (("Leg_FL", 1, 1), ("Leg_FR", -1, 1), ("Leg_BL", 1, 0), ("Leg_BR", -1, 0)):
        x = sx * .33
        if front:
            hip = V((x, -.62, 1.2))
            P, r = [hip, V((x * 1.12, -.44, .86)), V((x * 1.1, -.6, .4)), V((x * 1.1, -.62, .14))], [.22, .155, .1, .1]
        else:
            hip = V((x, .78, 1.2))
            P, r = [hip, V((x * 1.12, .6, .82)), V((x * 1.1, .98, .46)), V((x * 1.1, .88, .12))], [.25, .18, .125, .12]
        l = Obj(n, hip, "Body")
        f = P[3]
        l.add(fuse([(tube(P, r, 10), at()), (ico(.16, 2, scale=(1, 1.3, .62)), at(f.x, f.y - .08, .1))], .045, 300), None, hide, jit=.1)
        for k in (-1, 0, 1):
            l.add(tube([(f.x + k * .085, f.y - .22, .1), (f.x + k * .095, f.y - .34, .08), (f.x + k * .1, f.y - .4, .01)], [.035, .026, .003], 5), None, BONE)
        for k in range(5):
            tuft(l, P[1] + V((sx * .08, .06, .14 - k * .09)), (sx * .25, .9, -.5), .22, .06, .7)
        yield l


# ================= ЛЕСНИК (character-artist: пропорции 5 голов, одежда отдельными слоями, крупные кисти)
COAT, SKIN, SCARF = "#3F6B4A", "#E5A87C", "#E0782F"


def ranger():
    b = Obj("Body", smooth=True)
    for sx in (-1, 1):
        b.add(tube([(sx * .12, 0, .78), (sx * .135, -.01, .45), (sx * .14, 0, .2)], [.125, .1, .09], 10), None, "#6A5238")
        b.add(lathe([(.115, .06), (.112, .2), (.125, .33), (.135, .36), (.12, .37)], 12), at(sx * .14, 0, 0), "#4A3024", ao=(0, .3, .7))
        b.add(box(.2, .36, .13, .055, 3), at(sx * .145, -.07, .075), "#4A3024")
        b.add(box(.21, .38, .035, .012), at(sx * .145, -.07, .018), "#2B201B")
    # пальто: расширяется к низу, складки
    c = lathe([(.335, .52), (.33, .56), (.275, .74), (.235, .88), (.25, 1.02), (.265, 1.14), (.21, 1.24), (.1, 1.3)], 18)
    for v in c.verts:
        a = math.atan2(v.co.y, v.co.x)
        k = max(0, (.85 - v.co.z)) * .22
        v.co.x *= 1 + k * math.cos(a * 7)
        v.co.y *= .82 * (1 + k * math.cos(a * 7))
    b.add(c, None, COAT, ao=(.45, 1.0, .68), jit=.03)
    b.add(box(.018, .02, .66), at(0, -.222, .86, 4), "#2C4E37")
    for z in (.66, 1.0, 1.1):
        b.add(cyl(.018, .018, .02, 8), at(.045, -.232 - max(0, .8 - z) * .22, z, 90), "#E2C069", "metal", 0)
    belt = lathe([(.245, .85), (.256, .86), (.256, .92), (.245, .93)], 18)
    b.add(belt, Matrix.Diagonal((1, .84, 1, 1)), "#4A3024")
    b.add(box(.09, .03, .08, .012), at(0, -.222, .89), "#E2C069", "metal", 0)
    b.add(box(.13, .07, .14, .025), at(.2, -.14, .82, 0, 0, 38), "#7A4E2E")
    # шарф
    s = lathe([(.1, 1.2), (.175, 1.22), (.185, 1.28), (.15, 1.33), (.09, 1.33)], 14)
    b.add(s, None, SCARF, jit=.05)
    b.add(box(.1, .035, .3, .015), at(-.1, -.215, 1.09, 8, 6), SCARF)
    for k in range(4):
        b.add(box(.014, .02, .05), at(-.145 + k * .025, -.236, .935), "#C9621F")
    # голова, борода, нос, глаза
    b.add(ico(.175, 3, scale=(.95, .95, 1.05)), at(0, -.01, 1.48), SKIN, jit=.01)
    beard = ico(.17, 3, .3, 3.2, 2, (1, .75, 1.15))
    b.add(beard, at(0, -.085, 1.375), "#D9D0C0", jit=.04, ao=(1.15, 1.45, .75), smooth=False)
    for sx in (-1, 1):
        b.add(tube([(0, -.21, 1.452), (sx * .07, -.215, 1.448), (sx * .135, -.17, 1.42)], [.034, .03, .004], 7), None, "#EFE8DA", jit=.02)
        b.add(ico(.021, 2, scale=(1, .6, 1.25)), at(sx * .064, -.168, 1.525), "#221A1C", "paint", 0)
        b.add(box(.075, .025, .022, .008), at(sx * .066, -.176, 1.573, 0, sx * 10), "#D9D0C0")
        b.add(ico(.042, 2, scale=(.5, 1, 1.2)), at(sx * .17, -.01, 1.49), SKIN, jit=0)
        b.add(ico(.03, 2, scale=(1, .4, .8)), at(sx * .105, -.147, 1.478), "#E38668", jit=0)
    b.add(ico(.043, 2, scale=(1, 1.1, .9)), at(0, -.195, 1.49), "#DE8F68", jit=0)
    hair = ico(.185, 3, .05, 3, 5, (1.0, .86, .95))
    b.add(hair, at(0, .06, 1.48), "#CFC5B4", jit=.04, smooth=False)
    # шляпа с полями и пером
    H = at(0, .0, 1.585, -6)
    brim = lathe([(.17, .0), (.36, .015), (.37, .03), (.18, .035)], 20)
    for v in brim.verts:
        v.co.z += abs(v.co.x) ** 2 * .55
    b.add(brim, H, "#6E4A2F", jit=.02)
    b.add(lathe([(.185, .01), (.18, .1), (.155, .19), (.09, .225), (0, .21)], 16), H, "#7C5536", jit=.02)
    b.add(lathe([(.188, .03), (.19, .035), (.186, .075), (.18, .08)], 16), H, SCARF, jit=0)
    b.add(tube([(.17, .03, 1.65), (.22, .1, 1.78), (.21, .2, 1.9)], [.012, .035, .003], 5), None, "#F3E3BF")
    # рюкзак со скаткой
    b.add(box(.36, .2, .42, .06, 3), at(0, .28, 1.04), "#8A5F36")
    b.add(box(.3, .06, .2, .03), at(0, .395, .97), "#7A4E2E")
    b.add(cyl(.075, .075, .46, 12, .02), at(0, .29, 1.31, 0, 90), "#B6533C")
    for sx in (-1, 1):
        b.add(tube([(sx * .13, .2, 1.22), (sx * .15, -.05, 1.275), (sx * .16, -.2, 1.12), (sx * .17, -.16, .95)], .02, 5), None, "#4A3024")
    # левая рука держит фонарь
    b.add(tube([(.24, 0, 1.17), (.36, -.02, .95), (.4, -.14, .76)], [.1, .085, .07], 10), None, COAT, jit=.03)
    b.add(lathe([(.08, 0), (.085, .02), (.08, .05)], 10), aim((.4, -.13, .775), (.1, -.5, -.8)), "#2C4E37")
    b.add(ico(.068, 2, scale=(.9, 1, 1.1)), at(.41, -.18, .69), SKIN, jit=0)
    b.add(tube([(.41, -.2, .66), (.41, -.2, .58)], .01, 5), None, DARK, "metal", 0)
    b.add(cyl(.07, .03, .05, 8), at(.41, -.2, .575), DARK, "metal", 0)
    b.add(cyl(.05, .05, .13, 8), at(.41, -.2, .49), "#FFD27A", "glow", 0)
    b.add(cyl(.07, .07, .03, 8), at(.41, -.2, .415), DARK, "metal", 0)
    for k in range(4):
        a = k * math.pi / 2 + .78
        b.add(cyl(.007, .007, .15, 4), at(.41 + math.cos(a) * .058, -.2 + math.sin(a) * .058, .49), DARK, "metal", 0)
    yield b
    a = Obj("Arm_R", (-.24, 0, 1.17), "Body", smooth=True)
    a.add(tube([(-.24, 0, 1.17), (-.46, -.02, 1.2), (-.56, -.04, 1.45)], [.1, .088, .07], 10), None, COAT, jit=.03)
    a.add(lathe([(.08, 0), (.085, .02), (.08, .05)], 10), aim((-.555, -.04, 1.43), (-.2, 0, 1)), "#2C4E37")
    a.add(ico(.068, 2, scale=(1.05, .6, 1.1)), at(-.575, -.04, 1.54), SKIN, jit=0)
    for k in range(4):
        u = -18 + k * 13
        a.add(tube([(-.612 + k * .026, -.04, 1.58), (-.612 + k * .026 + math.sin(R(u)) * .085, -.045, 1.58 + math.cos(R(u)) * .085)], [.019, .014], 6), None, SKIN, jit=0)
    a.add(tube([(-.515, -.045, 1.53), (-.455, -.05, 1.575)], [.022, .015], 6), None, SKIN, jit=0)
    yield a


# ================= ПРЕДМЕТЫ (prop-artist: реальный размер, фаски, износ на краях, точка опоры на полу)
def parcel_at(o, M, w=.7, d=.52, h=.46, col="#C2905A", rope="#F3E3BF", tag=True):
    edge = lin("#E0B67E")
    base = lin(col)
    o.add(box(w, d, h, .022, 1), M @ at(0, 0, h / 2), lambda p, n: base.lerp(edge, .7) if max(map(abs, (M.inverted().to_3x3() @ n))) < .9 else base, jit=.03)
    o.add(box(w * .995, .06, .006), M @ at(0, d * .28, h + .001), "#D9B07A")
    for a, b2 in ((w + .02, .03), (.03, d + .02)):
        o.add(box(a, b2, h + .02, .006, 1), M @ at(0, 0, h / 2), rope, jit=.05)
    for s in (-1, 1):
        o.add(tube([(0, 0, 0), (s * .09, .03, .06), (s * .17, 0, .04), (s * .09, -.03, .01), (0, 0, 0)], .012, 5), M @ at(0, 0, h + .015), rope)
        o.add(tube([(0, 0, 0), (s * .07, -.06, .012), (s * .1, -.13, .0)], .011, 5), M @ at(0, 0, h + .015), rope)
    o.add(ico(.03, 1), M @ at(0, 0, h + .025), rope)
    if tag:
        o.add(box(.2, .008, .14), M @ at(w * .26, -d / 2 - .004, h * .62), "#FFF6DF", jit=0)
        for k in range(3):
            o.add(box(.12 - k * .025, .006, .01), M @ at(w * .26 - .02, -d / 2 - .009, h * .62 + .03 - k * .03), "#6A5238", jit=0)
        o.add(box(.045, .008, .05), M @ at(w * .26 + .065, -d / 2 - .009, h * .62 + .035), "#C8402B", jit=0)
        o.add(cyl(.045, .04, .02, 10), M @ at(-w * .25, -d / 2 - .01, h * .4, 90), "#B2302A", "paint", 0)


def parcel():
    o = Obj("Parcel")
    parcel_at(o, at())
    yield o


def log(o, M, r, l, bark="#6B4630"):
    o.add(cyl(r, r * .95, l, 9), M, bark, jit=.16)
    for s in (-1, 1):
        o.add(cyl(r * .88, r * .88, .012, 9), M @ at(0, 0, s * l / 2), "#D9AF77", jit=.04)
        o.add(cyl(r * .45, r * .45, .016, 9), M @ at(0, 0, s * l / 2), "#B98650", jit=.04)


def stone(o, x, y, r, sd, z=0):
    o.add(ico(r, 2, .5, 1.6, sd, (1.1, .95, .72)), at(x, y, z + r * .35, 0, 0, sd * 50), "#8D8780", jit=.1, ao=(0, r, .55))


def plank(o, M, x, y, z, col="#A9743F"):
    o.add(box(x, y, z, .01, 1), M, col, jit=.14)


def camp():
    """set-dressing: история «лесник ждёт почту, чай уже кипит». Въезд со стороны -Y пустой."""
    o = Obj("Camp")
    # утоптанная земля с неровным краем
    b = bmesh.new()
    cv = b.verts.new((0, 0, .05))
    rr = [[b.verts.new((math.cos(a) * r * q, math.sin(a) * r * q, z)) for a, q in
           ((i * math.tau / 40, 1 + .09 * noise.noise(V((math.cos(i * math.tau / 40) * 2, math.sin(i * math.tau / 40) * 2, 3)))) for i in range(40))]
          for r, z in ((2.2, .05), (4.6, .045), (6.6, -.03))]
    for k in range(40):
        j = (k + 1) % 40
        b.faces.new((cv, rr[0][k], rr[0][j]))
        for a, c in zip(rr, rr[1:]):
            b.faces.new((a[k], c[k], c[j], a[j]))
    o.add(b, None, lambda p, n: lin("#4E3A2C").lerp(lin("#9A7448"), min(max((V((p.x, p.y)).length - .8) / 2.6, 0), 1)), jit=.07)
    # костёр: камни, дрова, тренога с котелком
    for k in range(12):
        a = k * math.tau / 12
        stone(o, math.cos(a) * .86, math.sin(a) * .86, .17 + .04 * (k % 3), k + 1, .04)
    for k in range(6):
        a = k * math.tau / 6
        o.add(tube([(math.cos(a) * .62, math.sin(a) * .62, .08), (math.cos(a) * .06, math.sin(a) * .06, .5)], [.075, .06], 7), None, lambda p, n: lin("#1E1718").lerp(lin("#6B4630"), min(V((p.x, p.y)).length * 1.7, 1)), jit=.1)
    for k in range(9):
        o.add(ico(.06, 1), at(random.uniform(-.3, .3), random.uniform(-.3, .3), .1), "#FF9A3C", "red", 0)
    # посиделки: бревно, пень, бревно с пледом
    for x, y, rz, l in ((-2.35, .5, 80, 1.9), (2.3, .9, -70, 1.8), (.1, 2.5, 4, 2.0)):
        M = at(x, y, .28, 0, 0, rz)
        log(o, M @ at(0, 0, 0, 0, 90), .24, l)
        for s in (-.6, .6):
            stone(o, *(M @ V((s, .2, 0))).xy, .13, 3)
            stone(o, *(M @ V((s, -.2, 0))).xy, .12, 5)
    M = at(.1, 2.5, .28, 0, 0, 4)
    o.add(arc(.245, .275, -30, 200, .7, 10, 0), M @ at(-.3, 0, 0), "#B6533C", jit=.04)
    for k in (-.22, 0, .22):
        o.add(arc(.27, .282, -30, 200, .06, 10, 0), M @ at(-.3 + k, 0, 0), "#F3E3BF", jit=.03)
    # палатка: два ската, каркас, тёмное нутро, спальник
    T = at(-4.3, 3.6, .02, 0, 0, 52)
    for s in (-1, 1):
        b = bmesh.new()
        N = 6
        g = [[b.verts.new((s * (1.45 * (1 - v / 4) ** .9 + .02), -1.5 + 3 * u / N, 2.0 * (v / 4) - .12 * math.sin(math.pi * u / N) * math.sin(math.pi * v / 4 * .9 + .3)))
              for u in range(N + 1)] for v in range(5)]
        for v in range(4):
            for u in range(N):
                f = [g[v][u], g[v][u + 1], g[v + 1][u + 1], g[v + 1][u]]
                b.faces.new(f if s > 0 else f[::-1])
        back = [f for f in b.faces]
        r = bmesh.ops.duplicate(b, geom=back)
        nf = [f for f in r["geom"] if isinstance(f, bmesh.types.BMFace)]
        bmesh.ops.translate(b, vec=(-s * .03, 0, -.02), verts=list({v for f in nf for v in f.verts}))
        bmesh.ops.reverse_faces(b, faces=nf)
        o.add(b, T, lambda p, n: lin("#E3A04A") if n.z > 0 else lin("#7A4A26"), jit=.04, ao=(0, 1.8, .72))
        # откинутый полог
        b = bmesh.new()
        vs = [b.verts.new(q) for q in ((s * .06, -1.5, 1.92), (s * 1.42, -1.52, .02), (s * 1.0, -1.78, .04), (s * .62, -1.66, .9))]
        b.faces.new(vs)
        b.faces.new([b.verts.new(v.co + V((0, .012, 0))) for v in reversed(vs)])
        o.add(b, T, "#F0BC6A", jit=.03)
        for y in (-1.5, 1.5):
            o.add(tube([(0, y, 2.0), (s * 1.0, y * 1.75, 0)], .012, 4), T, CREAM)
            o.add(cyl(.03, .02, .25, 5), T @ at(s * 1.0, y * 1.75, .08, 0, s * 20), "#6B4630")
    b = bmesh.new()
    b.faces.new([b.verts.new(q) for q in ((-1.42, 1.48, 0), (1.42, 1.48, 0), (0, 1.48, 1.98))])
    o.add(b, T, "#5A3820", jit=0)
    for y in (-1.5, 1.5):
        o.add(cyl(.04, .035, 2.15, 7), T @ at(0, y, 1.07), "#7B4F2C")
    o.add(cyl(.03, .03, 3.1, 6), T @ at(0, 0, 2.02, 90), "#7B4F2C")
    o.add(box(.72, 1.9, .16, .07, 2), T @ at(.35, .1, .1), "#3F6B8A", jit=.04)
    o.add(box(.6, .4, .16, .07, 2), T @ at(.35, .85, .22), CREAM, jit=.02)
    # стол почты: самовар-чайник, кружки, письма, карта
    M = at(4.25, 2.7, 0, 0, 0, -58)
    for k in range(4):
        plank(o, M @ at(0, -.33 + k * .22, .82), 1.75, .205, .06)
    for sx in (-.72, .72):
        for s in (-1, 1):
            plank(o, M @ at(sx, s * .16, .4, s * 22), .08, .07, .88, "#7B4F2C")
        plank(o, M @ at(sx, 0, .74), .07, .78, .07, "#7B4F2C")
    plank(o, M @ at(0, -.85, .42), 1.6, .3, .06)
    for sx in (-.6, .6):
        plank(o, M @ at(sx, -.85, .2), .07, .24, .4, "#7B4F2C")
    K = M @ at(.5, .1, .85)
    o.add(lathe([(.1, 0), (.15, .03), (.16, .12), (.11, .2), (.05, .225), (0, .23)], 12), K, "#3E7C93", "paint", .02, smooth=True)
    o.add(tube([(.13, 0, .08), (.22, 0, .14), (.26, 0, .22)], [.035, .025, .018], 6), K, "#3E7C93", "paint", .02)
    o.add(tube([(-.12, 0, .17), (-.1, 0, .32), (.1, 0, .32), (.12, 0, .17)], .012, 5), K, DARK, "metal")
    o.add(ico(.025, 1), K @ at(0, 0, .245), "#E2C069", "metal")
    for x, y, c in ((.15, -.2, "#F3E3BF"), (-.02, .18, "#E0782F")):
        o.add(lathe([(.045, 0), (.055, .01), (.055, .11), (.045, .11), (.043, .085), (0, .085)], 9), M @ at(x, y, .85), c, "paint", 0)
        o.add(tube([(.05, 0, .09), (.095, 0, .075), (.09, 0, .035), (.05, 0, .025)], .009, 5), M @ at(x, y, .85), c, "paint", 0)
    o.add(box(.5, .36, .008), M @ at(-.42, -.02, .858, 0, 0, 12), "#EBD6A4", jit=0)
    o.add(tube([(-.17, -.08, 0), (-.05, .06, 0), (.08, -.02, 0), (.17, .09, 0)], .008, 4), M @ at(-.42, -.02, .864, 0, 0, 12), "#C8402B", jit=0)
    for k in range(3):
        envelope(o, M @ at(-.62 + k * .06, .24 - k * .05, .857 + k * .016, -90, 0, 20 - k * 25), .22, .14)
    # ящики, бочка и пустое место под посылки
    for x, y, z, rz, s in ((5.35, .15, 0, 12, .8), (5.5, -.8, 0, -8, .7), (5.38, .05, .8, 30, .6)):
        C = at(x, y, z, 0, 0, rz)
        for f in range(4):
            for q in range(3):
                plank(o, C @ at(0, 0, s * (.18 + q * .32), 0, 0, f * 90) @ at(0, -s / 2 + .02, 0), s * .98, .04, s * .29)
            o.add(box(.07, .07, s, .012, 1), C @ at(0, 0, s / 2, 0, 0, f * 90) @ at(s / 2 - .02, s / 2 - .02, 0), "#7B4F2C", jit=.08)
        for q in range(3):
            plank(o, C @ at(0, (q - 1) * s * .32, s - .02), s * .98, s * .3, .04)
    parcel_at(o, at(5.5, -.8, .7, 0, 0, 20), .5, .38, .32, tag=False)
    B = at(4.75, -1.75, 0)
    o.add(lathe([(.3, 0), (.37, .25), (.39, .45), (.37, .65), (.3, .9), (.27, .9), (.26, .82), (0, .82)], 14), B, "#8A5F36", jit=.12, ao=(0, .5, .65))
    for z, r in ((.14, .35), (.45, .402), (.76, .35)):
        o.add(lathe([(r, z - .03), (r + .012, z - .03), (r + .012, z + .03), (r, z + .03)], 14), B, "#55525A", "metal", .03)
    # дрова: поленница, пень с топором, щепки
    W = at(-5.35, -.6, 0, 0, 0, 78)
    for row in range(4):
        for k in range(6 - row):
            log(o, W @ at((k - (5 - row) / 2) * .27, random.uniform(-.04, .04), .14 + row * .235, 90), .13, .85)
    for s in (-1, 1):
        o.add(cyl(.045, .04, 1.2, 6), W @ at(s * .86, 0, .55, 0, s * 6), "#7B4F2C")
    log(o, at(-4.2, -2.0, .24), .33, .5)
    A = at(-4.2, -2.0, .5, 0, 38, 25)
    o.add(tube([(0, 0, 0), (.02, 0, .3), (0, 0, .62)], [.022, .025, .028], 6), A, "#B98650")
    o.add(extr([(-.13, -.08), (-.15, .09), (.0, .045), (.06, .045), (.06, -.035), (0, -.035)], .045, .006, 1), A @ at(0, 0, .02), "#8F9096", "metal", .02)
    for k in range(10):
        o.add(box(.1, .04, .025), at(-4.2 + random.uniform(-.8, .8), -2 + random.uniform(-.7, .7), .06, random.uniform(-15, 15), 0, random.random() * 180), "#D9AF77")
    # ворота лагеря: два столба, вывеска, фонари
    for s in (-1, 1):
        x = s * 3.05
        o.add(tube([(x, -6.1, 0), (x + s * .05, -6.1, 1.6), (x, -6.1, 3.5)], [.17, .14, .12], 8), None, "#6B4630", jit=.12, ao=(0, 1, .6))
        for k in range(3):
            stone(o, x + math.cos(k * 2.1) * .26, -6.1 + math.sin(k * 2.1) * .26, .16, k + 2)
        o.add(tube([(x, -6.15, 2.5), (x - s * .28, -6.25, 2.62), (x - s * .38, -6.27, 2.5)], .025, 5), None, DARK, "metal")
        L = at(x - s * .38, -6.27, 2.28)
        o.add(cyl(.1, .03, .08, 8), L @ at(0, 0, .16), DARK, "metal")
        o.add(cyl(.07, .07, .22, 8), L, "#FFD27A", "glow", 0)
        o.add(cyl(.1, .1, .04, 8), L @ at(0, 0, -.13), DARK, "metal")
    o.add(cyl(.11, .1, 7.0, 8), at(0, -6.1, 3.42, 0, 90), "#6B4630", jit=.12)
    for s in (-1, 1):
        for d in (-.2, .2):
            o.add(tube([(s * 3.05, -6.1 - .13, 3.3 + d * .6), (s * 3.05, -6.1 + .13, 3.5 - d * .6)], .13, 5), None, CREAM, jit=.05)
        o.add(cyl(.012, .012, .34, 4), at(s * 1.0, -6.1, 3.2), CREAM)
    plank(o, at(0, -6.1, 2.95, 0, -1.5), 2.7, .09, .3, "#B98650")
    plank(o, at(0, -6.1, 2.64, 0, 1), 2.6, .09, .3, "#A9743F")
    o.add(text("ЛЕСНАЯ ПОЧТА", .31, .012), at(0, -6.16, 2.8, 90), "#FFF6DF", "paint", 0)
    # гирлянда флажков от ворот к столбам лагеря
    cols = ["#E0782F", "#F3E3BF", "#3E7C93", "#C8402B", "#E2C069"]
    for s in (-1, 1):
        p0, p1 = V((s * 3.05, -6.1, 3.3)), V((s * 5.9, -2.9, 2.5))
        o.add(tube([p1 - V((0, 0, 2.5)), p1 + V((0, 0, .1))], [.08, .06], 7), None, "#6B4630", jit=.1)
        pts = [p0.lerp(p1, u / 10) - V((0, 0, .55 * math.sin(math.pi * u / 10))) for u in range(11)]
        o.add(tube(pts, .01, 4), None, CREAM)
        for k in range(1, 10):
            d = (pts[k + 1] - pts[k]).normalized() * .12
            b = bmesh.new()
            vs = [b.verts.new(pts[k] - d), b.verts.new(pts[k] + d), b.verts.new(pts[k] + V((0, .03, -.3)))]
            b.faces.new(vs)
            b.faces.new([b.verts.new(v.co) for v in reversed(vs)])
            o.add(b, None, cols[k % 5], jit=.03)
    # почтовый ящик у въезда с поднятым флажком
    P = at(3.95, -4.7, 0, 0, 0, -25)
    o.add(cyl(.06, .05, 1.1, 7), P @ at(0, 0, .55), "#7B4F2C")
    o.add(extr([(-.27, 0), (.27, 0), (.27, .2)] + [(.27 * math.cos(R(a)), .2 + .16 * math.sin(R(a))) for a in (30, 60, 90, 120, 150)] + [(-.27, .2)], .32, .012, 1), P @ at(0, 0, 1.1), RED, "paint", .02)
    o.add(box(.012, .03, .26), P @ at(.175, .1, 1.42), "#E2C069", "paint", 0)
    o.add(box(.014, .12, .08), P @ at(.175, .15, 1.52), "#E2C069", "paint", 0)
    # камни и пучки травы по краю
    for k in range(26):
        a = R(-60 + k * 300 / 25)
        r = random.uniform(6.2, 7.1)
        if k % 3 == 0:
            stone(o, math.cos(a) * r, math.sin(a) * r, random.uniform(.13, .3), k)
        else:
            for q in range(5):
                e = random.random() * 6.28
                p = V((math.cos(a) * r, math.sin(a) * r, 0))
                o.add(tube([p, p + V((math.cos(e) * .05, math.sin(e) * .05, .2)), p + V((math.cos(e) * .2, math.sin(e) * .2, .38))], [.03, .025, .002], 3), None, lambda q2, n: lin("#3C6A2C").lerp(lin("#B9CC58"), min(q2.z / .4, 1)))
    yield o


ALL = dict(truck=truck, tree_a=spruce, tree_b=oak, bush=bush, grass=grass, rock=rock, beast=beast, ranger=ranger, parcel=parcel, camp=camp)
pick = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ALL
for k in pick:
    make(k + ".glb", ALL[k])
