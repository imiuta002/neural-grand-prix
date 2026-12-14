"""Export the isolated 05 LF study from the frozen source. No rendering or resaving.

From Pole63R2 run
  nice -n 18 build/Blender.app/Contents/MacOS/Blender -b -t 2 --factory-startup \
    --disable-autoexec build/mechanics/wheel.blend --python-exit-code 98 -P src/wheel_exchange.py
"""
import sys
sys.dont_write_bytecode = True

import hashlib
import json
import math
import re
import struct
import subprocess
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, Vt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "exchange"
SOURCE = ROOT / "build" / "mechanics" / "wheel.blend"
USDZ = OUT / "05号·轮组分解.usdz"
GLB = OUT / "05号·轮组动画.glb"
STATIC = 153
START, END, FPS = 1, 375, 24
GROUPS = ("Rim", "Lock", "Rotor", "Caliper", "Upright")


def identify(label):
    return re.sub(r"[^a-zA-Z_0-9]+", "_", label).strip("_")


def find_source(scene):
    assert Path(bpy.data.filepath).resolve() == SOURCE.resolve()
    assert (scene.frame_start, scene.frame_end, scene.render.fps) == (START, END, FPS)
    assert scene.render.fps_base == 1 and scene.unit_settings.scale_length == 1
    rigs = sorted((ob for ob in scene.objects if ob.type == "EMPTY"), key=lambda ob: ob.name)
    assert [int(obj.name[:2]) for obj in rigs] == list(range(1, 6))
    assert [len(obj.children) for obj in rigs] == [3, 2, 2, 1, 2]
    for rig in rigs:
        assert rig.parent is None and rig.animation_data
        for ob in rig.children:
            assert ob.type == "MESH" and not ob.modifiers and not ob.animation_data
            assert np.allclose(ob.matrix_basis, np.eye(4), atol=1e-7)
            assert np.allclose(ob.matrix_parent_inverse, np.eye(4), atol=1e-7)
    return rigs


def pbr(material):
    """Read scene-linear values. A scalar PBR proxy replaces procedural Cycles maps."""
    nodes = material.node_tree.nodes
    inputs = next(n.inputs for n in nodes if n.type == "BSDF_PRINCIPLED")
    rgb = tuple(inputs["Base Color"].default_value[:3])
    if inputs["Base Color"].is_linked:
        ramp = next((n for n in nodes if n.type == "VALTORGB"), None)
        if ramp:
            rgb = tuple(ramp.color_ramp.evaluate(0.50)[:3])
    return dict(name=material.name.split(" | ")[-1], color=rgb,
                metal=inputs["Metallic"].default_value, rough=inputs["Roughness"].default_value,
                coat=inputs["Coat Weight"].default_value, coat_rough=inputs["Coat Roughness"].default_value)


def parts(obj, mats):
    """Use Blender's exact tessellation and split normals, including the tiny raised marks."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    def table(items, field, width, dtype):
        a = np.empty((len(items), width), dtype=dtype)
        items.foreach_get(field, a.ravel())
        return a
    positions = table(mesh.vertices, "co", 3, "<f4")
    corners = table(mesh.loops, "vertex_index", 1, "<i4").ravel()
    normals = table(mesh.corner_normals, "vector", 3, "<f4")
    triangles = table(mesh.loop_triangles, "loops", 3, "<i4")
    slots = np.fromiter((t.material_index for t in mesh.loop_triangles), dtype="<i4")
    assert np.all(np.isfinite(positions)) and np.allclose(np.linalg.norm(normals, axis=1), 1.0, atol=1e-5)
    for slot in np.unique(slots):
        mat = mesh.materials[slot]
        if mat.name not in mats:
            mats[mat.name] = pbr(mat)
        ix = triangles[slots == slot].reshape(-1)
        # Keep split normals and distinct source vertices even at a shared seam.
        keys = np.column_stack((corners[ix], normals[ix].view("<i4")))
        _, first, remap = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        vi = ix[first]
        assert len(vi) < 65535
        yield dict(mat=mat.name, points=positions[corners[vi]], normals=normals[vi],
                   indices=remap.astype("<u2").reshape(-1, 3))


def sample(scene, rigs):
    tracks = [dict(translation=[], rotation=[]) for _ in rigs]
    for f in range(START, END + 1):
        scene.frame_set(f)
        for obj, track in zip(rigs, tracks):
            loc, q, scale = obj.matrix_world.decompose()
            assert (scale - Vector((1, 1, 1))).length < 1e-5
            q.normalize()
            # Consecutive quaternion hemispheres must agree for the two full turns.
            v = np.array([q.x, q.y, q.z, q.w])
            if track["rotation"] and np.dot(v, track["rotation"][-1]) < 0:
                v *= -1
            track["translation"].append(tuple(loc))
            track["rotation"].append(v)
    scene.frame_set(STATIC)
    return tracks


def basis(yaw):
    """A single rigid root maps the source's left-hand view to the viewer's front (+Z)."""
    a = math.radians(yaw)
    s, c = math.sin(a), math.cos(a)
    return Matrix(
        ((s, -c, 0, 0), (0, 0, 1, 0), (-c, -s, 0, 0), (0, 0, 0, 1)))


def write_glb(groups, materials, tracks, view):
    q = view.to_quaternion().normalized()
    nodes = [dict(name="Wheel05", rotation=[q.x, q.y, q.z, q.w], children=[1, 2, 3, 4, 5])]
    accessors, views, meshes, pbrs = [], [], [], []
    anim = dict(name="05 | Left front assembly", samplers=[], channels=[],
                extras=dict(fps=FPS, sourceFrameStart=START, sourceFrameEnd=END))
    doc = dict(asset=dict(version="2.0", generator="AI Grand Prix / 05 LF"),
               scene=0, scenes=[dict(name="05 | Left front", nodes=[0])], nodes=nodes,
               meshes=meshes, accessors=accessors, bufferViews=views, animations=[anim], materials=pbrs)
    data = bytearray()
    def accessor(a, kind, target=None, bounds=False):
        is_idx = target == 34963
        a = np.ascontiguousarray(a, dtype="<u2" if is_idx else "<f4")
        data.extend(b"\0" * (-len(data) % 4))
        block = dict(buffer=0, byteOffset=len(data), byteLength=a.nbytes)
        if target:
            block["target"] = target
        spec = dict(bufferView=len(views), componentType=5123 if is_idx else 5126,
                    count=len(a), type=kind)
        if bounds:
            spec["min"] = np.atleast_1d(a.min(axis=0)).tolist()
            spec["max"] = np.atleast_1d(a.max(axis=0)).tolist()
        data.extend(a.tobytes())
        views.append(block)
        accessors.append(spec)
        return len(accessors) - 1

    mat_index = {name: i for i, name in enumerate(materials)}
    for m in materials.values():
        body = dict(baseColorFactor=[*m["color"], 1.0], metallicFactor=m["metal"], roughnessFactor=m["rough"])
        mat = dict(name=m["name"], doubleSided=True, pbrMetallicRoughness=body)
        if m["coat"] > 0.0:
            doc["extensionsUsed"] = ["KHR_materials_clearcoat"]
            mat["extensions"] = dict(KHR_materials_clearcoat=dict(
                clearcoatFactor=m["coat"], clearcoatRoughnessFactor=m["coat_rough"]))
        pbrs.append(mat)

    times = accessor(np.arange(END - START + 1) / FPS, "SCALAR", bounds=True)
    for i, (group, track) in enumerate(zip(groups, tracks), 1):
        # Frame the entire sweep in rest-pose viewers. Playback always starts assembled.
        rest = STATIC - START
        nodes.append(dict(name=group["name"], children=[], translation=track["translation"][rest],
                          rotation=track["rotation"][rest].tolist()))
        for path, values in track.items():
            output = accessor(values, "VEC3" if path == "translation" else "VEC4")
            anim["channels"].append(dict(sampler=len(anim["samplers"]), target=dict(node=i, path=path)))
            anim["samplers"].append(dict(input=times, output=output, interpolation="LINEAR"))
    for i, group in enumerate(groups, 1):
        for name, pieces in group["objects"].items():
            primitives = []
            nodes[i]["children"].append(len(nodes))
            nodes.append(dict(name=name, mesh=len(meshes)))
            meshes.append(dict(name=name, primitives=primitives))
            for p in pieces:
                attrib = dict(POSITION=accessor(p["points"], "VEC3", 34962, True),
                              NORMAL=accessor(p["normals"], "VEC3", 34962))
                primitives.append(dict(attributes=attrib, material=mat_index[p["mat"]],
                                       indices=accessor(p["indices"].ravel(), "SCALAR", 34963)))

    data.extend(b"\0" * (-len(data) % 4))
    doc["buffers"] = [dict(byteLength=len(data))]
    header = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    with GLB.open("wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data)))
        out.write(struct.pack("<I4s", len(header), b"JSON"))
        out.write(header)
        out.write(struct.pack("<I4s", len(data), b"BIN\0"))
        out.write(data)


def usd_material(stage, path, m):
    mat = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + "/Surface")
    shader.CreateIdAttr("UsdPreviewSurface")
    fields = [("metallic", "metal"), ("roughness", "rough"),
              ("clearcoat", "coat"), ("clearcoatRoughness", "coat_rough")]
    for key, source in fields:
        shader.CreateInput(key, Sdf.ValueTypeNames.Float).Set(m[source])
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*m["color"]))
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    return mat


def matrix_usd(m):
    return Gf.Matrix4d(*np.array(m, dtype=float).T.ravel().tolist())


def write_usdz(groups, materials, view):
    layer = OUT / "Wheel05.usdc"
    stage = Usd.Stage.CreateNew(str(layer))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    root = UsdGeom.Xform.Define(stage, "/Wheel05")
    stage.SetDefaultPrim(root.GetPrim())
    UsdGeom.Scope.Define(stage, "/Wheel05/Finish")
    lookup = {}
    for i, (key, m) in enumerate(materials.items()):
        path = "/Wheel05/Finish/M%02d_%s" % (i, identify(m["name"]))
        lookup[key] = usd_material(stage, path, m)

    cloud = []
    for label, group in zip(GROUPS, groups):
        parent = "/Wheel05/" + label
        rig = UsdGeom.Xform.Define(stage, parent)
        rig.AddTransformOp().Set(matrix_usd(group["pose"]))
        world = np.asarray(view @ group["pose"])
        for name, pieces in group["objects"].items():
            part = parent + "/Part_" + identify(name)
            UsdGeom.Xform.Define(stage, part)
            for k, p in enumerate(pieces):
                path = part + "/P%02d_%s" % (k, identify(materials[p["mat"]]["name"]))
                mesh = UsdGeom.Mesh.Define(stage, path)
                pts = p["points"]
                cloud.append(np.einsum("ij,nj->ni", world[:3, :3], pts) + world[:3, 3])
                mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts))
                bounds = np.stack((pts.min(axis=0), pts.max(axis=0)))
                mesh.CreateExtentAttr(Vt.Vec3fArray.FromNumpy(bounds))
                mesh.CreateFaceVertexCountsAttr(Vt.IntArray(len(p["indices"]), 3))
                mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(p["indices"].astype("<i4").ravel()))
                mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(p["normals"]))
                mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
                mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
                mesh.CreateDoubleSidedAttr(True)
                UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(lookup[p["mat"]])
    points = np.vstack(cloud)
    low, high = points.min(axis=0), points.max(axis=0)
    center = (low + high) * 0.5
    center[1] = low[1]
    transform = Matrix.Translation(Vector(-center)) @ view
    root.AddTransformOp().Set(matrix_usd(transform))
    stage.GetRootLayer().Save()
    subprocess.run(["/usr/bin/usdzip", USDZ.name, layer.name], check=True, cwd=OUT)
    layer.unlink()
    return transform, (high - low).tolist()


def export():
    OUT.mkdir(exist_ok=True, parents=True)
    sc = bpy.context.scene
    rigs = find_source(sc)
    tracks = sample(sc, rigs)
    groups, mats = [], {}
    for rig in rigs:
        children = sorted(rig.children, key=lambda o: o.name)
        groups.append(dict(name=rig.name, pose=rig.matrix_world.copy(),
                           objects={obj.name: list(parts(obj, mats)) for obj in children}))
    # Keep the axle horizontal in both files. Quick Look supplies its own viewing elevation.
    glb_view = basis(51)
    write_glb(groups, mats, tracks, glb_view)
    usd_view, size = write_usdz(groups, mats, glb_view)
    all_parts = [p for g in groups for pieces in g["objects"].values() for p in pieces]
    report = dict(
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        source=SOURCE.name, blender=bpy.app.version_string, metersPerUnit=1, upAxis="Y",
        fps=FPS, frames=[START, END], staticFrame=STATIC, usdBoundsMeters=size,
        glbFromSource=np.asarray(glb_view).tolist(), usdFromSource=np.asarray(usd_view).tolist(),
        objects={group["name"]: list(group["objects"]) for group in groups},
        materials=list(mats.values()), primitives=len(all_parts), triangles=sum(len(p["indices"]) for p in all_parts),
        files={p.name: dict(bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
               for p in [GLB, USDZ]})
    (OUT / "export-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("EXPORTED", report["triangles"], "triangles,", len(mats), "materials,", report["files"])


if __name__ == "__main__":
    export()
