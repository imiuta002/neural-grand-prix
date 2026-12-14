"""Read packed files independently, checking all faces against the film and resampling AO.

Use Blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 97
-P tests/garage_mesh.py. Optional PREVIEW=1 or CARS=63,05 select a partial check.
"""
import sys
sys.dont_write_bytecode = True

import hashlib
import json
import math
import os
import struct
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "build" / "garage-data"
PREVIEW = os.environ.get("PREVIEW") == "1"
if PREVIEW:
    DIR = DIR / "preview"
SRC = ROOT / "build" / "final-lap.blend"
if not SRC.exists():
    SRC = ROOT.parent / "AI大奖赛.blend"
SITES = ("LF", "RF", "LR", "RR")
ACTORS = ["body"] + [f"{s}-{k}" for s in SITES for k in ("wheel", "rotor", "caliper")]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def close(a, b, threshold=1e-7):
    diff = float(np.max(np.abs(np.array(a, dtype=float)-np.array(b, dtype=float))))
    assert diff <= threshold, (diff, threshold)
    return diff


def inspect_pbr(m, record):
    label = m.name.split(" | ")[1].removeprefix("Brake / ")
    assert label == record["key"]
    props = record["props"]
    assert len(props) == 8 and np.all(np.isfinite(props))
    assert 0 <= min(props[:6]) <= max(props[:6]) <= 1 and props[6] in range(10)
    b = next(n.inputs for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = b["Base Color"]
    if c.is_linked:
        if label == "2x2 twill":
            node = next(n for n in m.node_tree.nodes if n.type == "TEX_CHECKER")
            rgb = np.mean([node.inputs[k].default_value[:3] for k in ("Color1", "Color2")], axis=0)
        else:
            assert label == "Slick compound"
            ramp = next(n for n in m.node_tree.nodes if n.type == "VALTORGB").color_ramp
            p, q = ramp.elements
            f = (.5-p.position)/(q.position-p.position)
            rgb = np.array(p.color[:3])*(1-f) + np.array(q.color[:3])*f
    else:
        rgb = c.default_value[:3]
    close(props[:3], rgb)
    r = b["Roughness"]
    rough = r.default_value
    if r.is_linked:
        fn = r.links[0].from_node
        assert fn.operation == "MULTIPLY_ADD"
        rough = fn.inputs[1].default_value / 2 + fn.inputs[2].default_value
    close(props[3:6], [b["Metallic"].default_value, rough, b["Coat Weight"].default_value])
    emit = b["Emission Strength"]
    if emit.is_linked:
        assert label == "M4 front under load" and props[7] == 0
    else:
        close(props[7], emit.default_value, 6e-7)
    if label.startswith("Pearl "):
        assert props[6] == 7
    elif label in ("Ink", "Front glare panel"):
        assert props[6] == 8
    elif label.startswith("Diode ") or "endplate LED" in label or label == "Rain light":
        assert props[6] == 9 and props[7] > 0.6
    elif label == "Screen printed white":
        assert props[6] == 6 and props[7] > .2


def unpack(number):
    raw = (DIR / (number + ".bin")).read_bytes()
    doc = json.loads((DIR / (number + ".json")).read_text())
    n, faces, start = doc["totalVertices"], doc["triangles"], doc["offset"]
    assert doc["samples"] == 0 if PREVIEW else 48 <= doc["samples"] <= 96
    assert struct.calcsize("<fffhhhBBBBxx") * n == start
    assert len(raw) == start + 12*faces
    pos = np.ndarray((n,3), dtype="<f4", buffer=raw, strides=(24,4))
    normals = np.ndarray((n,3), dtype="<i2", buffer=raw, offset=12, strides=(24,2))
    codes = np.ndarray((n,6), dtype="u1", buffer=raw, offset=18, strides=(24,1))
    faces = np.frombuffer(raw, dtype="<u4", offset=start).reshape(-1,3)
    assert np.all(np.isfinite(pos)) and np.max(np.abs(pos)) < 3.1
    assert np.all(codes[:,3:] == 0)
    assert np.max(codes[:,0]) < len(doc["materials"]) < 64
    assert np.all(codes[:,1] >= codes[:,2]) and np.min(codes[:,2]) >= 16
    if PREVIEW:
        assert np.all(codes[:,1:3] == 255)
    else:
        assert np.mean(codes[:,1] > codes[:,2]) > 0.02
    close(np.linalg.norm(normals / 32767, axis=1), 1.0, 3e-5)
    assert faces.max() < n and len(np.unique(faces)) == n
    assert [a["code"] for a in doc["actors"]] == ACTORS
    groups = {}
    iv = it = 0
    for a in doc["actors"]:
        assert a["first"] == it*3 and a["count"] % 3 == 0
        nxt = iv + a["vertices"]
        end = it + a["count"]//3
        loc = pos[iv:nxt]
        index = faces[it:end]
        assert index.min() == iv and index.max() == nxt - 1
        close(a["mins"], loc.min(axis=0))
        close(a["maxs"], loc.max(axis=0))
        origin = np.array(a["origin"], dtype="<f4")
        groups[a["code"]] = dict(local=loc, origin=origin, world=loc+origin,
                                 normals=normals[iv:nxt], cols=codes[iv:nxt], tris=index-iv, cursor=0)
        iv, it = nxt, end
    assert iv == n and it == doc["triangles"]
    return doc, groups, sha(raw)


def array_of(seq, key, dtype):
    a = np.empty((len(seq),3), dtype=dtype)
    seq.foreach_get(key, a.ravel())
    return a


def compare_film(scene, source, pass_index, doc, groups):
    name = source["name"]
    rig = scene.objects[name + " | chassis rig"]
    # Read the render pass in the scene, not the exporter's hierarchy selector.
    source_meshes = sorted([o for o in scene.objects if o.type=="MESH" and o.pass_index == pass_index
                            and not o.hide_render and o.visible_camera], key=lambda item:item.name)
    assert len(source_meshes) == (15 if name == "GPT-3" else 16)
    inserts = {"GPT-4":(143,187,"compute bay"), "GPT-3":(61,94,"rolled lips")}
    details = []
    if name in inserts:
        start, end, suffix = inserts[name]
        closeup = scene.objects[f"Macro kit | {name} • {suffix}"]
        assert closeup.hide_render and closeup.parent == rig and closeup.type == "MESH"
        static = np.array(closeup.matrix_basis)
        for frame, shown in ((start-1,False),(start,True),(end,True),(end+1,False)):
            scene.frame_set(frame)
            assert (not closeup.hide_render) == shown and (not closeup.hide_viewport) == shown
            close(closeup.matrix_basis, static)
        scene.frame_set(1)
        closeup.data.calc_loop_triangles()
        details.append(dict(name=closeup.name, frames=[start,end], triangles=len(closeup.data.loop_triangles)))
        source_meshes.append(closeup)
        source_meshes.sort(key=lambda obj:obj.name)
    names = {m["key"]:i for i,m in enumerate(doc["materials"])}
    assert len(names) == len(doc["materials"])
    checked = set()
    max_world_error = max_normal_error = 0.
    triangles = shifted = 0

    for o in source_meshes:
        assert o in rig.children_recursive
        assert o.name.startswith(name + " | ") or o.name in {d["name"] for d in details}
        assert o.parent == rig or o.parent.parent == rig
        matrix = o.matrix_basis.copy()
        if o.parent != rig:
            matrix = o.parent.matrix_basis @ matrix
        model = np.array(matrix)
        mesh = o.data
        mesh.calc_loop_triangles()
        tri = mesh.loop_triangles
        triangles += len(tri)
        point_ids = array_of(tri, "vertices", "<i4")
        corner_ids = array_of(tri, "loops", "<i4")
        points = array_of(mesh.vertices, "co", "<f4")[point_ids]
        normals = array_of(mesh.corner_normals, "vector", "<f4")[corner_ids]
        bad = np.linalg.norm(normals, axis=2) < .2
        if np.any(bad):
            normals[bad] = [tri[t].normal[:] for t in np.where(bad)[0]]
            normals[np.linalg.norm(normals,axis=2)<.2] = (0,0,1)
        slot_ids = np.fromiter((t.material_index for t in tri), "<i4")
        mapping = np.zeros(len(o.material_slots), dtype="<i4")
        for slot in np.unique(slot_ids):
            mat = o.material_slots[slot].material
            label = mat.name.split(" | ")[1].removeprefix("Brake / ")
            expected_id = names[label]
            if mat.name not in checked:
                inspect_pbr(mat, doc["materials"][expected_id])
                checked.add(mat.name)
            mapping[slot] = expected_id
        wanted_mat = mapping[slot_ids]
        selection = [("body", slice(None))]
        if o.get("brake_part") in ("caliper", "rotor"):
            station = o["brake_station"]
            if o["brake_part"] == "rotor":
                # The innermost edge of the wheel lock (or spoke facing) lies
                # several millimetres outside the rotor's circular shaft land.
                hub_limit = 0.79 * o.parent["width"]/2 + 0.001
                direction = float(np.sign(o.parent.location.x))
                x = points[:,:,0]*direction
                retained = x.max(axis=1) <= hub_limit + 2.e-6
                assert np.all(x[~retained] > hub_limit + .009)
                assert np.all(np.diff(retained.astype(int))<=0)
                shifted += int(np.sum(~retained))
                selection = [(station + "-rotor", retained), (station + "-wheel", ~retained)]
            else:
                selection = [(station + "-caliper", slice(None))]
        elif o.name.endswith(" slick"):
            station = o.name.split(" | ")[1][:2]
            selection = [(station + "-wheel", slice(None))]
            for role in ("rotor","caliper","wheel"):
                close(groups[station + "-" + role]["origin"], o.location)
        else:
            assert o.name.split(" | ")[1] in {"body and aero", "tailpipe and diffuser", "wing and telemetry",
                                               "wishbone hardware", "throttle linkages"} or o.name in {
                                                   d["name"] for d in details}

        for code, mask in selection:
            expected = points[mask]
            if len(expected) == 0:
                continue
            g = groups[code]
            indices = g["tris"][g["cursor"]:g["cursor"]+len(expected)]
            g["cursor"] += len(indices)
            assert np.array_equal(g["local"][indices], expected), (name, code, o.name)
            assert np.all(g["cols"][indices,0] == wanted_mat[mask,None])
            expected_world = np.einsum("ij,abj->abi", model[:3,:3], expected) + model[:3,3]
            max_world_error = max(max_world_error, close(g["world"][indices], expected_world, 5e-7))
            actual = g["normals"][indices].astype(float) / 32767
            max_normal_error = max(max_normal_error, close(actual, normals[mask], 1.54e-5))
    assert len(checked) == len(doc["materials"])
    assert all(g["cursor"] == len(g["tris"]) for g in groups.values())
    assert triangles == doc["triangles"]
    assert (shifted == 0) == (name == "GPT-3")
    return dict(sourceMeshes=len(source_meshes), bodyCloseups=details,
                triangles=triangles, movedLockAndSpokeTriangles=shifted,
                positionBitsExact=True, checkedMaterials=len(checked), maxPositionDeltaMeters=max_world_error,
                maxNormalComponentDelta=max_normal_error)


def inspect_inserts(name, groups, doc, details):
    """Shoot down onto the former red cockpit patches and the eight inlet screens."""
    if not details:
        return
    part = groups["body"]
    faces, xyz, material = part["tris"], part["local"].tolist(), part["cols"][:,0]
    # The approved detail sorts after all chassis meshes in both source and packed ledgers.
    end = len(faces)-details[0]["triangles"]
    if name == "GPT-4":
        targets = [(x,y) for x in np.linspace(-.116,.116,55) for y in np.linspace(-.03,.286,85)]
    else:
        targets = [(side*.1305,-.702-.145*j) for side in (-1,1) for j in range(4)]

    def probe(added):
        tree = BVHTree.FromPolygons(xyz,(faces if added else faces[:end]).tolist(),all_triangles=True)
        labels = []
        for x,y in targets:
            hit = tree.ray_cast((x,y,2.),(0.,0.,-1.),4.)[2]
            assert hit is not None and (hit >= end) == added
            labels.append(doc["materials"][material[faces[hit,0]]]["key"])
        return labels

    before, after = probe(False), probe(True)
    test = dict(topDownRays=len(targets), insertHits=len(after))
    if name == "GPT-4":
        body = "Pearl #df1c17"
        assert before.count(body) > .8*len(targets) and body not in after
        assert {"Screen printed white","Porcelain","2x2 twill","Magnesium"} <= set(after)
        test.update(redBodyHitsBefore=before.count(body),redBodyHitsAfter=after.count(body))
    else:
        assert set(before) == {"Inside duct"} and set(after) == {"Satin graphite"}
        test["inletScreens"] = len(after)
    details[0]["visibility"] = test


def check_wheels(scene, name, doc, groups):
    rows = {}
    for site in SITES:
        rim, disc, cal = [groups[site+"-"+r] for r in ("wheel","rotor","caliper")]
        xmin, ymin, zmin = rim["world"].min(axis=0)
        x, y, z = rim["origin"]
        sign = -1 if site[0] == "L" else 1
        assert x*sign > .6 and y*(-1 if site[1]=="R" else 1) > 1.2
        assert -.00055 < zmin < .00001
        film = scene.objects[f"{name} | {site} rotor"]
        diameter = float(np.linalg.norm(disc["local"][:,1:], axis=1).max()*2000)
        assert abs(diameter-film["outside_diameter_mm"]) < 0.001
        for part in (disc,cal):
            close(part["origin"], rim["origin"])
            if not PREVIEW:
                assert np.sum(part["cols"][:,1]>part["cols"][:,2]) > 100
        # Moving the wheel out must leave a clear axial gap without taking the
        # hub, disc or brake assembly. No 05 spoke highlight may stay behind.
        clearance = float((.65 + sign*rim["local"][:,0]).min() -
                          max((sign*part["local"][:,0]).max() for part in (cal,disc)))
        assert clearance > .17
        if name == "GPT-5":
            forged = {"Turned gold", "Forged channel"}
            labels = lambda g: {doc["materials"][i]["key"] for i in np.unique(g["cols"][:,0])}
            assert forged <= labels(rim) and not forged.intersection(labels(disc))
        rows[site] = dict(origin=rim["origin"].astype(float).round(6).tolist(),
                          discDiameterMm=round(diameter, 3), tireMinZ=round(float(zmin),6),
                          axialGapAt650mm=round(clearance,6))
    return rows


def resample(groups, samples):
    """Trace an independent brute-force subset against both BVHs, with no early outs."""
    points = []
    faces = []
    for g in groups.values():
        faces.extend((g["tris"]+len(points)).tolist())
        points.extend(g["world"].tolist())
    complete = BVHTree.FromPolygons(points, faces, all_triangles=True)
    angles = math.pi*(3-math.sqrt(5))
    stencil = []
    for i in range(samples):
        r = (i+0.5)/samples
        stencil.append(Vector((math.sqrt(r)*math.cos(i*angles), math.sqrt(r)*math.sin(i*angles), math.sqrt(1-r))))
    def shade(tree, point, normal):
        q = normal.to_track_quat("Z","Y")
        answer = []
        for sign in (1,-1):
            total = 0
            origin = point+normal*(.00026*sign)
            for direction in stencil:
                d = tree.ray_cast(origin, (q@direction)*sign, .109)[3]
                if d is not None:
                    total += max(0., 1-d/.109)**1.54
            answer.append(max(16,round(255*(1-total/samples))))
        return max(answer)
    checks = worst = 0
    for code,g in groups.items():
        local = BVHTree.FromPolygons(g["world"].tolist(),g["tris"].tolist(),all_triangles=True)
        values = g["cols"][:,1:3]
        choose = {17, len(values)//3, len(values)//2, len(values)-13,
                  int(np.argmin(values[:,0])), int(np.argmax(values[:,0]-values[:,1]))}
        for idx in choose:
            p = Vector(g["world"][idx].tolist())
            n = Vector(g["normals"][idx].tolist()).normalized()
            a = shade(local,p,n)
            b = min(a, shade(complete,p,n))
            delta = int(np.max(np.abs(np.array([a,b])-values[idx])))
            assert delta <= 1, (code,idx,a,b,values[idx])
            worst = max(worst, delta)
            checks += 2
    return dict(resampledChannels=checks, maxCodeDelta=worst)


def run():
    if Path(bpy.data.filepath).resolve() != SRC.resolve():
        bpy.ops.wm.open_mainfile(filepath=str(SRC.resolve()))
    scene = bpy.context.scene
    scene.frame_set(1)
    grid = json.loads((ROOT / "assets/grid.json").read_text())
    lookup = {entry["number"].zfill(2):(i, entry) for i,entry in enumerate(grid, 1)}
    targets = os.environ.get("CARS", "").strip()
    nums = [n.strip().zfill(2) for n in targets.split(",")] if targets else list(lookup)
    report = dict(source=SRC.name, sha256=sha(SRC.read_bytes()), frame=1, preview=PREVIEW, cars={})
    bundle = json.loads((DIR / "report.json").read_text())
    assert bundle["sha256"] == report["sha256"]
    for number in nums:
        idx, spec = lookup[number]
        doc, groups, digest = unpack(number)
        comparison = compare_film(scene, spec, idx, doc, groups)
        inspect_inserts(spec["name"], groups, doc, comparison["bodyCloseups"])
        wheels = check_wheels(scene, spec["name"], doc, groups)
        ao = {}
        assert digest == bundle["cars"][number]["sha256"]
        if not PREVIEW:
            ao = resample(groups,doc["samples"])
            proxy = DIR / "preview" / (number+".bin")
            if proxy.exists():
                packed = (DIR / (number+".bin")).read_bytes()
                reference = proxy.read_bytes()
                assert packed[doc["offset"]:] == reference[doc["offset"]:]
                for i in [*range(19), 21, 22, 23]:
                    assert packed[i:doc["offset"]:24] == reference[i:doc["offset"]:24]
        report["cars"][number] = dict(name=spec["name"], sha256=digest, vertices=doc["totalVertices"],
                                      samples=doc["samples"], actorCount=len(groups), **comparison,
                                      wheels=wheels, ao=ao)
        print("VERIFIED", number, spec["name"], comparison, ao, flush=True)
    report["totals"] = {key:sum(c[key] for c in report["cars"].values()) for key in
                        ("vertices","triangles","sourceMeshes","actorCount","movedLockAndSpokeTriangles")}
    all_cars = list(report["cars"].values())
    for field in ("maxPositionDeltaMeters", "maxNormalComponentDelta"):
        report["totals"][field] = max(c[field] for c in all_cars)
    report["totals"]["bodyCloseups"] = sum(len(c["bodyCloseups"]) for c in all_cars)
    if not PREVIEW:
        report["totals"]["aoChannelsRetested"] = sum(c["ao"]["resampledChannels"] for c in all_cars)
        report["totals"]["aoMaxByteDelta"] = max(c["ao"]["maxCodeDelta"] for c in all_cars)
    if not targets:
        assert len(nums) == 13 and report["totals"]["bodyCloseups"] == 2
        assert set(n.stem for n in DIR.glob("*.bin")) == set(lookup)
    tag = "verification" + ("-" + "-".join(nums) if targets else "")
    (DIR / (tag+".json")).write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print("PASS",report["totals"],flush=True)


if __name__ == "__main__":
    run()
