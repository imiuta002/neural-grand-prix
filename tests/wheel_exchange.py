"""Check both exchange files independently against the frozen source with no render.

From Pole63R2 run
  nice -n 18 build/Blender.app/Contents/MacOS/Blender -b -t 2 --factory-startup \
    --disable-autoexec build/mechanics/wheel.blend --python-exit-code 99 -P tests/wheel_exchange.py
"""
import sys
sys.dont_write_bytecode = True

import json
import hashlib
import struct
import subprocess
import zipfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from pxr import Usd, UsdGeom, UsdShade


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "exchange"
GLB = OUT / "05号·轮组动画.glb"
USDZ = OUT / "05号·轮组分解.usdz"
REPORT = json.loads((OUT / "export-report.json").read_text())
RESULT = {}
GLTF_TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
USD_FROM_SOURCE = Matrix(REPORT["usdFromSource"])
GLB_FROM_SOURCE = Matrix(REPORT["glbFromSource"])


def near(a, b, tol=1e-6):
    err = np.max(np.abs(np.asarray(a) - np.asarray(b)))
    assert err <= tol, (err, np.asarray(a).shape)
    return float(err)


def apply(m, points):
    m = np.asarray(m)
    return np.einsum("ij,...j->...i", m[:3, :3], points) + m[:3, 3]


def source():
    scene = bpy.context.scene
    assert Path(bpy.data.filepath).resolve() == ROOT / "build" / "mechanics" / "wheel.blend"
    assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest() == REPORT["source_sha256"]
    assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 375, 24)
    assert scene.unit_settings.scale_length == 1
    poses = {o.name: [] for o in scene.objects if o.type == "EMPTY"}
    assert len(poses) == 5
    for i in range(1, 376):
        scene.frame_set(i)
        for name in poses:
            poses[name].append(scene.objects[name].matrix_world.copy())
    geom, colors = {}, {}
    for name in sorted(poses):
        for ob in sorted(scene.objects[name].children, key=lambda item: item.name):
            mesh = ob.data
            mesh.calc_loop_triangles()
            vertices = np.array([v.co[:] for v in mesh.vertices])
            normals = np.array([n.vector[:] for n in mesh.corner_normals])
            slots = np.array([tri.material_index for tri in mesh.loop_triangles])
            vi = np.array([tri.vertices[:] for tri in mesh.loop_triangles])
            li = np.array([tri.loops[:] for tri in mesh.loop_triangles])
            for slot in sorted(set(slots)):
                m = mesh.materials[slot]
                label = m.name.split(" | ")[-1]
                bs = next(n.inputs for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                if not bs["Base Color"].is_linked:
                    colors[label] = tuple(bs["Base Color"].default_value[:3])
                geom[(ob.name, label)] = (name, vertices[vi[slots == slot]], normals[li[slots == slot]])
            radius = np.hypot(vertices[:, 1], vertices[:, 2]).max()
            if ob.name.endswith("Left front wheel"):
                RESULT["tireDiameterMm"] = round(2000*radius, 4)
                assert 710 < 2000*radius < 730
            if "Ventilated carbon rotor" in ob.name:
                RESULT["rotorDiameterMm"] = round(2000*radius, 4)
                assert 325 < 2000*radius < 335

    assert any("caliper" in key[0] and key[1] == "Screen printed white" for key in geom)
    assert len(set(o for o, _ in geom)) == 10
    assert sum(len(v[1]) for v in geom.values()) == REPORT["triangles"] == 73666
    assert len(set(m for _, m in geom)) == len(REPORT["materials"]) == 24
    for pose in (GLB_FROM_SOURCE, USD_FROM_SOURCE):
        near(pose.to_3x3().determinant(), 1)
        near(np.asarray(pose)[:3, 2], [0, 1, 0])
    RESULT.update(groups=len(poses), sourceMeshes=10, triangles=73666, materialCount=24)
    return poses, geom, colors


def check_glb(geom, colors):
    buf = GLB.read_bytes()
    assert struct.unpack_from("<4sII", buf) == (b"glTF", 2, len(buf))
    length, tag = struct.unpack_from("<I4s", buf, 12)
    assert length % 4 == 0 and tag == b"JSON"
    doc = json.loads(buf[20:20+length])
    size, tag = struct.unpack_from("<I4s", buf, 20+length)
    binary = memoryview(buf)[28+length:]
    assert size == len(binary) and size % 4 == 0 and tag == b"BIN\0"
    assert doc["buffers"] == [{"byteLength": size}]
    assert not any(k in doc for k in ("images", "textures", "cameras", "skins", "extensionsRequired"))
    assert len(doc["meshes"]) == 10 and len(doc["nodes"]) == 16
    assert len(doc["animations"]) == 1 and len(doc["materials"]) == 24
    def data(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        dtype = {5126:"<f4", 5123:"<u2"}[a["componentType"]]
        w = {"SCALAR":1, "VEC3":3, "VEC4":4}[a["type"]]
        assert v["byteOffset"] % 4 == 0 and v["buffer"] == 0
        assert v["byteOffset"] + v["byteLength"] <= size
        val = np.frombuffer(binary, dtype, count=a["count"]*w, offset=v["byteOffset"]).reshape(-1, w)
        assert val.nbytes == v["byteLength"] and np.all(np.isfinite(val))
        if "min" in a:
            near(val.min(axis=0), a["min"])
            near(val.max(axis=0), a["max"])
        return val

    seen = set()
    for ob in doc["meshes"]:
        for p in ob["primitives"]:
            m = doc["materials"][p["material"]]
            key = ob["name"], m["name"]
            seen.add(key)
            _, vertices, normals = geom[key]
            expected = m["pbrMetallicRoughness"]
            assert all(0 <= x <= 1 for x in (*expected["baseColorFactor"], expected["metallicFactor"],
                                             expected["roughnessFactor"]))
            if m["name"] in colors:
                near(colors[m["name"]], expected["baseColorFactor"][:3])
            indices = data(p["indices"]).reshape(-1, 3)
            v = data(p["attributes"]["POSITION"])
            n = data(p["attributes"]["NORMAL"])
            assert v.shape == n.shape and indices.max() < len(v)
            near(np.linalg.norm(n, axis=1), 1)
            near(vertices, v[indices], 0)
            near(normals, n[indices], 0)
    assert seen == set(geom)
    animation = doc["animations"][0]
    assert len(animation["channels"]) == len(animation["samplers"]) == 10
    expected = {(i, path) for i in range(1, 6) for path in ("translation", "rotation")}
    for ch in animation["channels"]:
        target = ch["target"]
        expected.remove((target["node"], target["path"]))
        samp = animation["samplers"][ch["sampler"]]
        times, values = data(samp["input"])[:, 0], data(samp["output"])
        near(times, np.arange(375)/24.0)
        assert len(values) == 375 and samp["interpolation"] == "LINEAR"
        near(doc["nodes"][target["node"]][target["path"]], values[152])
        if target["path"] == "rotation":
            near(np.linalg.norm(values, axis=1), 1)
            assert np.min(np.sum(values[1:]*values[:-1], axis=1)) > 0
    assert not expected
    RESULT["glb"] = dict(positionsAndNormalsExact=True, frames=375, fps=24, restFrame=153,
                         keyTimeSeconds=[0, 374/24], channels=10, embeddedBuffers=1)


def check_usdz(poses, geom, colors):
    with zipfile.ZipFile(USDZ) as z:
        assert z.namelist() == ["Wheel05.usdc"] and z.testzip() is None
        entry = z.infolist()[0]
        assert entry.compress_type == zipfile.ZIP_STORED
        name, extra = struct.unpack_from("<HH", USDZ.read_bytes(), entry.header_offset + 26)
        assert (entry.header_offset + 30 + name + extra) % 64 == 0
        assert z.read(entry)[:8] == b"PXR-USDC"
    check = subprocess.run(["/usr/bin/usdchecker", "--arkit", "--strict", str(USDZ)],
                           check=True, capture_output=True, text=True)
    (OUT / "usdchecker.log").write_text(check.stdout + check.stderr)
    stage = Usd.Stage.Open(str(USDZ))
    assert stage.GetDefaultPrim().GetName() == "Wheel05"
    assert UsdGeom.GetStageMetersPerUnit(stage) == 1 and UsdGeom.GetStageUpAxis(stage) == "Y"
    assert not stage.HasAuthoredTimeCodeRange()
    assert not any(p.GetTypeName().endswith(("Light", "Camera")) for p in stage.Traverse())
    cache = UsdGeom.XformCache()
    names = sorted(poses)
    order = {label: i for i, label in enumerate(["Rim", "Lock", "Rotor", "Caliper", "Upright"])}
    refs = list(geom)
    usd_meshes = [prim for prim in stage.Traverse() if prim.IsA(UsdGeom.Mesh)]
    assert len(usd_meshes) == len(refs)
    max_error = 0.0
    for prim, key in zip(usd_meshes, refs):
        ob, label = key
        rig, points, normals = geom[key]
        assert names[order[prim.GetParent().GetParent().GetName()]] == rig
        m = UsdGeom.Mesh(prim)
        assert m.GetDoubleSidedAttr().Get() and m.GetSubdivisionSchemeAttr().Get() == "none"
        mat = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
        shader = mat.ComputeSurfaceSource()[0]
        assert shader.GetIdAttr().Get() == "UsdPreviewSurface"
        if label in colors:
            near(colors[label], shader.GetInput("diffuseColor").Get())
        indices = np.array(m.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
        actual = np.array(m.GetPointsAttr().Get())[indices]
        near(points, actual, 0)
        near(normals, np.array(m.GetNormalsAttr().Get())[indices], 0)
        world = np.array(cache.GetLocalToWorldTransform(prim)).T
        err = near(apply(world, actual), apply(USD_FROM_SOURCE @ poses[rig][152], points))
        max_error = max(max_error, err)
    RESULT["usdz"] = dict(arkitStrict=True, selfContained=True, staticFrame=153, meshPrimitives=len(usd_meshes),
                           maxWorldVertexErrorMeters=max_error)


def verify_import(poses):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 24
    assert bpy.ops.import_scene.gltf(filepath=str(GLB)) == {"FINISHED"}
    def inventory(scene):
        assert not any(ob.type not in {"MESH", "EMPTY"} for ob in scene.objects)
        assert len(bpy.data.materials) == 24
        assert sum(len(ob.data.polygons) for ob in scene.objects if ob.type == "MESH") == 73666
    inventory(sc)
    assert len(sc.objects) == 16
    max_err = 0
    for i in range(375):
        sc.frame_set(i)
        for name, frames in poses.items():
            obj = sc.objects[name]
            assert tuple(obj.animation_data.action.frame_range) == (0.0, 374.0)
            actual = obj.matrix_world
            expected = GLTF_TO_BLENDER @ GLB_FROM_SOURCE @ frames[i] @ GLTF_TO_BLENDER.inverted()
            max_err = max(max_err, near(actual, expected, 1e-5))
    RESULT["glb"].update(blenderImported=True, testedWorldTransforms=375*len(poses),
                         maxWorldMatrixDelta=max_err, importedFrameRange=[0,374])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.wm.usd_import(filepath=str(USDZ)) == {"FINISHED"}
    inventory(bpy.context.scene)
    RESULT["usdz"]["blenderImported"] = True


def quick_look():
    # -x sends a file thumbnail request to macOS's local quicklookd. No preview window.
    folder = OUT / "thumb"
    folder.mkdir(exist_ok=True)
    subprocess.run(["/usr/bin/qlmanage", "-t", "-x", "-s", "1200", "-o", str(folder), str(USDZ)],
                   check=True, timeout=30)
    thumbnail = folder / (USDZ.name + ".png")
    raw = thumbnail.read_bytes()
    assert raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) > 50000
    RESULT["usdz"]["quickLookThumbnailPx"] = list(struct.unpack_from(">II", raw, 16))


if __name__ == "__main__":
    for f in (GLB, USDZ):
        assert hashlib.sha256(f.read_bytes()).hexdigest() == REPORT["files"][f.name]["sha256"]
    poses, geom, colors = source()
    check_glb(geom, colors)
    check_usdz(poses, geom, colors)
    verify_import(poses)
    quick_look()
    (OUT / "verification.json").write_text(json.dumps(RESULT, indent=2) + "\n")
    print("VERIFIED", RESULT)
