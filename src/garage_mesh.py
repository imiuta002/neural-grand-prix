"""Pack the standing film cars, keeping the wheels removable without cutting geometry.

Run with Blender in background mode and --python-exit-code 98 -P src/garage_mesh.py.
SAMPLES=96 by default. CARS=63,05 selects numbers. PREVIEW=1 writes to preview/.
"""
import sys
sys.dont_write_bytecode = True

import hashlib
import json
import math
import os
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "garage-data"
SRC = ROOT / "build" / "final-lap.blend"
if not SRC.is_file():
    SRC = ROOT.parent / "AI大奖赛.blend"
# Close-up photography switched these two permanent body details into view
# only for their inserts. Keep the 05 wheel-only glints and all other props out.
BODY_INSERT = {"GPT-4":"Macro kit | GPT-4 • compute bay",
               "GPT-3":"Macro kit | GPT-3 • rolled lips"}
CORNERS = ("LF", "RF", "LR", "RR")
ROLES = ("wheel", "rotor", "caliper")
CODES = ["body"] + [f"{c}-{a}" for c in CORNERS for a in ROLES]
VERT = np.dtype([("xyz", "<f4", 3), ("normal", "<i2", 3), ("material", "u1"),
                 ("isolated", "u1"), ("complete", "u1"), ("reserved", "u1"), ("pad", "u1", 2)])
assert VERT.itemsize == 24 and VERT.fields["material"][1] == 18


def appearance(mat):
    tag = mat.name.split(" | ")[-1].removeprefix("Brake / ")
    b = next(n.inputs for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    color = b["Base Color"]
    rgb = list(color.default_value[:3])
    if color.is_linked:
        node = color.links[0].from_node
        if node.type == "TEX_CHECKER":
            a, b2 = (node.inputs[k].default_value for k in ("Color1", "Color2"))
            rgb = [(x+y)*0.5 for x,y in zip(a[:3], b2[:3])]
        elif node.type == "VALTORGB":
            rgb = list(node.color_ramp.evaluate(0.5)[:3])
        else:
            raise ValueError((tag, node.type))
    roughness = b["Roughness"]
    rough = roughness.default_value
    if roughness.is_linked:
        node = roughness.links[0].from_node
        assert node.operation == "MULTIPLY_ADD"
        rough = 0.5*node.inputs[1].default_value + node.inputs[2].default_value
    # The 14's rotor shader is animated for the braking shot. This is a cold, stationary car.
    emit = b["Emission Strength"]
    if emit.is_linked:
        assert tag == "M4 front under load"
        intensity = 0.0
    else:
        intensity = emit.default_value
    style = 0
    if tag in {"C-C track", "M4 front under load"}:
        style = 1
    elif "twill" in tag:
        style = 2
    elif tag in {"Slick compound", "Mould ridge", "Vulcanised sidewall"}:
        style = 3
    elif "Braided" in tag:
        style = 4
    elif "Vermilion" in tag:
        style = 5
    elif tag in {"Screen printed white", "Reflective number"}:
        style = 6
    elif tag.startswith("Pearl "):
        style = 7
    elif tag in {"Ink", "Front glare panel"}:
        style = 8
    elif tag.startswith("Diode ") or tag in {"Rain light", "Paddock / endplate LED"}:
        style = 9
    params = [*rgb, b["Metallic"].default_value, rough, b["Coat Weight"].default_value]
    return dict(key=tag, props=[round(float(x), 8) for x in params] + [style, round(intensity, 6)])


def read(collection, field, width=1, dtype="<i4"):
    arr = np.empty((len(collection), width), dtype=dtype)
    collection.foreach_get(field, arr.ravel())
    return arr


def extract(obj, materials):
    """Return per-corner records in the source tessellation and object space."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    vertices = read(mesh.vertices, "co", 3, "<f4")
    loops = read(mesh.loops, "vertex_index").ravel()
    tris = read(mesh.loop_triangles, "loops", 3)
    normals = read(mesh.corner_normals, "vector", 3, "<f4")[tris]
    bad = np.linalg.norm(normals, axis=2) < 0.2
    if np.any(bad):
        ids = np.where(bad)[0]
        normals[bad] = np.array([mesh.loop_triangles[i].normal[:] for i in ids])
        normals[np.linalg.norm(normals, axis=2)<0.2] = (0, 0, 1)
    assert np.all(np.isfinite(vertices)) and np.allclose(np.linalg.norm(normals, axis=2), 1, atol=1e-5)
    slots = np.fromiter((t.material_index for t in mesh.loop_triangles), dtype="<i4")
    ids = np.zeros(len(obj.material_slots), dtype="u1")
    for slot in np.unique(slots):
        # Film cars share geometry, but center-lock colors and the M4 rotor use per-object materials.
        mat = obj.material_slots[slot].material
        if mat not in materials:
            assert len(materials) < 64
            materials[mat] = len(materials)
        ids[slot] = materials[mat]
    out = np.zeros(tris.shape, dtype=VERT)
    out["xyz"] = vertices[loops[tris]]
    out["normal"] = np.rint(normals * 32767)
    out["material"] = ids[slots, None]
    return out


def gather(scene, entry, pass_id):
    name = entry["name"]
    rig = scene.objects[name + " | chassis rig"]
    parts = {code: [] for code in CODES}
    origins = {"body": [0, 0, 0]}
    for station in CORNERS:
        wheel = scene.objects[f"{name} | {station} slick"]
        for role in ROLES:
            origins[station + "-" + role] = [round(float(c), 7) for c in wheel.location]
    mats, ledger = {}, []
    for ob in sorted(rig.children_recursive, key=lambda o:o.name):
        insert = ob.name == BODY_INSERT.get(name)
        if ob.type != "MESH" or (not insert and (ob.hide_render or not ob.pass_index)):
            continue
        if insert:
            assert ob.parent == rig and ob.pass_index in (0, pass_id) and ob.visible_camera
        else:
            assert ob.pass_index == pass_id and ob.name.startswith(name + " | ") and ob.visible_camera
        assert not ob.modifiers and np.allclose(ob.matrix_parent_inverse, np.eye(4))
        # All F1 spins are exact multiples of a full turn. Drop residual roundoff and use
        # untransformed mesh coordinates instead of subtracting the 104 m grid offset.
        assert np.allclose(ob.matrix_basis.to_3x3(), np.eye(3), atol=2e-6), ob.name
        suffix = ob.name.split(" | ")[1]
        station, _, part = suffix.partition(" ")
        records = extract(ob, mats)
        count = len(records)
        shifted = 0
        if station in CORNERS:
            role = "wheel" if part == "slick" else part
            code = station + "-" + role
            if role == "rotor":
                assert ob.parent.name == f"{name} | {station} slick" and ob.location.length < 1e-7
                # The film joins the nut, polished rim and 05 spoke relief to the rotating
                # disk. Separate them at the physical air gap between axle and lock.
                sign = -1 if station[0] == "L" else 1
                axial = records["xyz"][:, :, 0] * sign / (0.5 * ob.parent["width"])
                take = axial > 0.85
                assert np.all(take == take[:, :1]) and not np.any((axial > 0.81) & (axial < 0.90))
                moved = take[:, 0]
                if np.any(moved):
                    parts[station + "-wheel"].append(records[moved])
                    shifted = int(moved.sum())
                    records = records[~moved]
                assert (shifted == 0) == (entry["era"] == "vintage")
                diameter = 2000 * np.hypot(*records["xyz"][:, :, 1:].reshape(-1,2).T).max()
                assert abs(float(diameter) - ob["outside_diameter_mm"]) < 0.001
            else:
                assert ob.parent == rig and np.allclose(ob.location, origins[code], atol=1e-7)
        else:
            assert ob.parent == rig and ob.location.length < 1e-7
            code = "body"
        parts[code].append(records)
        ledger.append(dict(name=ob.name, triangles=count, actor=code, movedToWheel=shifted))
    assert len(ledger) == (15 if entry["era"] == "vintage" else 16) + int(name in BODY_INSERT)
    if name in BODY_INSERT:
        assert any(r["name"] == BODY_INSERT[name] and r["actor"] == "body" for r in ledger)
    groups = []
    for code in CODES:
        records = np.concatenate(parts[code], axis=0).ravel()
        # Deduplicate only identical packed corner attributes, keeping the first-occurrence
        # vertex order for compact index runs and preserving the exact source winding.
        _, first, remap = np.unique(records.view("V24"), return_index=True, return_inverse=True)
        order = np.argsort(first)
        old_to_new = np.empty(len(order), dtype="<u4")
        old_to_new[order] = np.arange(len(order))
        verts = records[first[order]]
        tris = old_to_new[remap].reshape(-1,3)
        groups.append(dict(code=code, origin=origins[code], verts=verts, tris=tris))
    return groups, [appearance(m) for m in mats], ledger


RADIUS = 0.109
BIAS = 0.00026


def ambient(point, normal, hemisphere, isolated, full, first, last):
    """Get isolated and assembled exposure with matching rays and exact first-hit reuse.

    Many badges, winglets and spokes in the film are two-sided surfaces. Evaluate
    the brighter side so a reverse-wound stencil does not pick up the body behind it.
    A second hemisphere can stop once even its isolated sum exceeds the first side.
    """
    limit = len(hemisphere)
    best_i = best_f = float(limit)
    frame = normal.to_track_quat("Z", "Y")
    for sign in (1, -1):
        if best_f == 0.0:
            break
        start = point + normal*(sign*BIAS)
        total_i = total_f = 0.0
        if full is not None:
            for v in hemisphere:
                direction = frame @ v
                if sign < 0:
                    direction.negate()
                hit = full(start, direction, RADIUS)
                distance = hit[3]
                if distance is None:
                    continue
                cost = (1.0 - min(distance/RADIUS, 1.0))**1.54
                total_f += cost
                if first <= hit[2] < last:
                    total_i += cost
                else:
                    second = isolated(start, direction, RADIUS)[3]
                    if second is not None:
                        total_i += (1.0 - min(second/RADIUS, 1.0))**1.54
                if total_i >= best_f:
                    break
        else:
            for v in hemisphere:
                direction = frame @ v
                if sign < 0:
                    direction.negate()
                distance = isolated(start, direction, RADIUS)[3]
                if distance is not None:
                    total_i += (1.0 - min(distance/RADIUS, 1.0))**1.54
                    if total_i >= best_i:
                        break
            total_f = total_i
        best_i = min(best_i, total_i)
        best_f = min(best_f, total_f)
    a = max(16, round(255*(1.0 - best_i/limit)))
    b = max(16, round(255*(1.0 - best_f/limit)))
    return a, min(a, b)


def bake(groups, samples):
    if not samples:
        for g in groups:
            g["verts"]["isolated"] = g["verts"]["complete"] = 255
        return
    start = time.monotonic()
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    hemisphere = [Vector((math.cos(golden_angle*i)*math.sqrt(r),
                          math.sin(golden_angle*i)*math.sqrt(r), math.sqrt(1.0-r)))
                  for i in range(samples) for r in [(i+0.5)/samples]]
    world_points, all_tris, bounds = [], [], []
    for g in groups:
        xyz = g["verts"]["xyz"] + np.array(g["origin"], dtype="<f4")
        all_tris.extend((g["tris"] + len(world_points)).tolist())
        world_points.extend(xyz.tolist())
        bounds.append((xyz.min(axis=0) - RADIUS - BIAS, xyz.max(axis=0) + RADIUS + BIAS))
    full = BVHTree.FromPolygons(world_points, all_tris, all_triangles=True).ray_cast
    vi = fi = 0
    for idx, g in enumerate(groups):
        vertices, tris = g["verts"], g["tris"]
        pts = world_points[vi:vi + len(vertices)]
        points = np.array(pts, dtype="<f4")
        isolated = BVHTree.FromPolygons(pts, tris.tolist(), all_triangles=True).ray_cast
        # Beyond the swept bounds of other parts both channels are identical.
        near = np.zeros(len(points), dtype=bool)
        for j, (lo, hi) in enumerate(bounds):
            if idx != j:
                near |= ((points >= lo) & (points <= hi)).all(axis=1)
        normals = vertices["normal"].tolist()
        left, right = vertices["isolated"], vertices["complete"]
        end = fi + len(tris)
        for i, (p, n) in enumerate(zip(pts, normals)):
            left[i], right[i] = ambient(Vector(p), Vector(n).normalized(), hemisphere, isolated,
                                        full if near[i] else None, fi, end)
        vi += len(vertices)
        fi = end
        print("AO", g["code"], len(vertices), "vertices", round(float(left.mean()), 2),
              round(float(right.mean()), 2), round(time.monotonic()-start, 2), "s", flush=True)


def write_car(out, number, groups, materials, ledger, samples, sec):
    vertices, indices = bytearray(), bytearray()
    actors = []
    for g in groups:
        verts = g["verts"]
        xyz = verts["xyz"].astype(float)
        actors.append(dict(code=g["code"], first=len(indices)//4, count=g["tris"].size,
                           vertices=len(verts), mins=xyz.min(axis=0).round(7).tolist(),
                           maxs=xyz.max(axis=0).round(7).tolist(), origin=g["origin"]))
        indices.extend((g["tris"] + len(vertices)//24).astype("<u4").tobytes())
        vertices.extend(verts.tobytes())
    meta = dict(actors=actors, materials=materials, triangles=len(indices)//12,
                totalVertices=len(vertices)//24, offset=len(vertices), samples=samples)
    assert meta["triangles"] == sum(r["triangles"] for r in ledger)
    raw = vertices + indices
    metadata = json.dumps(meta, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    # Never expose a partial mesh to the packaging process. The binary appears last.
    for suffix, payload in ((".json", metadata), (".bin", raw)):
        dest = out / (number + suffix)
        if not dest.is_file() or dest.read_bytes() != payload:
            temp = dest.with_suffix(suffix+".part")
            temp.write_bytes(payload)
            temp.replace(dest)
    summary = dict(triangles=meta["triangles"], vertices=meta["totalVertices"], materials=len(materials),
                   samples=samples, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), seconds=round(sec, 2))
    print("PACKED", number, summary, flush=True)
    return {**summary, "sourceObjects":ledger}


def main():
    preview = os.environ.get("PREVIEW") == "1"
    out = OUT / "preview" if preview else OUT
    out.mkdir(parents=True, exist_ok=True)
    samples = int(os.environ.get("SAMPLES", "0" if preview else "96"))
    assert (preview and samples >= 0) or 48 <= samples <= 96
    if Path(bpy.data.filepath).resolve() != SRC.resolve():
        bpy.ops.wm.open_mainfile(filepath=str(SRC.resolve()))
    sc = bpy.context.scene
    sc.frame_set(1)
    assert sc.unit_settings.scale_length == 1
    grid = json.loads((ROOT / "assets/grid.json").read_text())
    lookup = {str(spec["number"]).zfill(2):(i, spec) for i, spec in enumerate(grid, 1)}
    assert len(lookup) == 13
    selection = os.environ.get("CARS", "").strip()
    first = ["63", "05", "03", "04", "14"]
    order = first + [n for n in lookup if n not in first]
    if selection:
        order = [s.strip().zfill(2) for s in selection.split(",")]
        assert set(order) <= set(lookup)
    report = dict(source=SRC.name, sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),
                  frame=1, stride=24, blender=bpy.app.version_string, occlusionRadius=RADIUS, rayBias=BIAS, cars={})
    if selection and (out/"report.json").is_file():
        previous = json.loads((out/"report.json").read_text())
        if previous["sha256"] == report["sha256"]:
            report["cars"].update(previous["cars"])
    for number in order:
        start = time.monotonic()
        idx, entry = lookup[number]
        groups, mats, ledger = gather(sc, entry, idx)
        print("PACKING", number, len(mats), "materials", sum(len(g["verts"]) for g in groups),
              "vertices", round(time.monotonic()-start, 3), flush=True)
        bake(groups, samples)
        report["cars"][number] = write_car(out, number, groups, mats, ledger, samples, time.monotonic()-start)
        (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
