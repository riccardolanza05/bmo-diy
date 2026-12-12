"""Bambu Studio project (.3mf) for the BMO enclosure: every part, laid out on six plates.

Printer, process and plate come from case/bambu/project_settings_P1S_PETG.config
(Bambu Lab P1S, 0.4 mm nozzle, 0.20 mm Standard, Textured PEI, Generic PETG in all four
slots). Only the slot colours, the infill pattern and a few per-object settings change.

Each part is turned into its print pose here, from the assembled pose that build_case.py
writes. The faceplate is one object made of three parts (the original faceplate, the
screen-mask bosses and the camera pocket): Bambu Studio merges them when it slices, so the
faceplate mesh, which is not manifold, never goes through a boolean.

Usage: python make_bambu_project.py <parts_dir> <settings.config> <out.3mf>
"""
import json
import math
import sys
import uuid
import zipfile
from pathlib import Path

import numpy as np
import trimesh

BED = 256.0
PLATE_STRIDE = BED * 1.2          # Bambu Studio lays plates out with a 1/5 gap

# filament slots: BMO teal, screen green (bmo-face background #E0EACD), yellow, red
COLOURS = ["#5DBCA5", "#E0EACD", "#F2D22E", "#D93A3A"]

# print poses: which axis of the assembled pose points up on the bed
UP = {
    "+z": np.eye(3),
    "-z": np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1]], float),   # face-down
    "+y": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float),
    "+x": np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float),
}

SUPPORT_FROM_BED = {"enable_support": "1", "support_type": "tree(auto)",
                    "support_on_build_plate_only": "1"}

# object: (parts, up axis, extra turn about z in degrees, plate, centre x, centre y, slot, settings)
LAYOUT = {
    # plate 1: the body, back-down. Supports only from the bed, under the speaker cradles'
    # lower feet that stand over the hatch opening.
    "body": (["body"], "+z", 0, 0, 128, 130, 1, dict(SUPPORT_FROM_BED, wall_loops="4")),
    # plate 2: the faceplate, face-down, with the parts that grow from its back
    "faceplate": (["faceplate", "face_mask_bosses", "face_camera_pocket"], "-z", 0, 1, 128, 130, 1,
                  {"wall_loops": "4"}),
    # plate 3: teal small parts
    "arms": (["arms"], "+y", 0, 2, 136, 40, 1, {}),
    "hatch_frame": (["hatch_frame"], "-z", 0, 2, 76, 102, 1, {}),
    "hatch_door": (["hatch_door"], "+z", 0, 2, 190, 102, 1, {"wall_loops": "4"}),   # solid standoffs
    "legs": (["legs"], "-z", 0, 2, 76, 168, 1, {}),   # +z fails to slice (empty first layers)
    "text": (["text"], "+x", 90, 2, 76, 218, 1, {}),
    "button_retainer_left": (["button_retainer_left"], "+z", 0, 2, 158, 170, 1, {"wall_loops": "4"}),
    "button_retainer_right": (["button_retainer_right"], "+z", 0, 2, 205, 172, 1, {"wall_loops": "4"}),
    "buttontriangle": (["buttontriangle"], "+z", 0, 2, 165, 220, 1, {}),
    # plates 4-6: one colour each, so no AMS is needed and nothing is purged
    "screen_mask": (["screen_mask"], "-z", 0, 3, 110, 128, 2, {"wall_loops": "4"}),
    "buttoncircle": (["buttoncircle"], "+z", 0, 3, 190, 128, 2, {}),
    "dpad": (["dpad"], "+z", 0, 4, 128, 128, 3, {}),
    "buttonbigcircle": (["buttonbigcircle"], "+z", 0, 5, 128, 128, 4, {}),
}
PLATES = ["body (back-down)", "faceplate (face-down)", "small parts, teal",
          "screen mask and small circle button, screen green", "d-pad, yellow", "big circle button, red"]
TITLE = "BMO enclosure for bmo-diy (after brenpoly, CC BY-NC 4.0)"

NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
                 ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
                 ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
                 ' <Default Extension="png" ContentType="image/png"/>\n'
                 ' <Default Extension="gcode" ContentType="text/x.gcode"/>\n</Types>')
SLICE_INFO = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <header>\n'
              '    <header_item key="X-BBL-Client-Type" value="slicer"/>\n'
              '    <header_item key="X-BBL-Client-Version" value="02.09.01.70"/>\n  </header>\n</config>\n')


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def mesh_xml(meshes, first_id):
    """One .model file holding the meshes of one object; ids are unique across the package."""
    objs = []
    for i, tm in enumerate(meshes, start=first_id):
        v = "\n".join(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in tm.vertices)
        t = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tm.faces)
        objs.append(f'  <object id="{i}" p:UUID="{uuid.uuid4()}" type="model">\n   <mesh>\n    <vertices>\n{v}\n'
                    f'    </vertices>\n    <triangles>\n{t}\n    </triangles>\n   </mesh>\n  </object>')
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n'
            + "\n".join(objs) + '\n </resources>\n</model>\n')


def main():
    parts_dir, settings_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    settings = json.loads(settings_path.read_text())
    settings["filament_colour"] = list(COLOURS)
    settings["sparse_infill_pattern"] = "gyroid"
    diffs = set(filter(None, settings["different_settings_to_system"][0].split(";")))
    settings["different_settings_to_system"][0] = ";".join(sorted(diffs | {"sparse_infill_pattern"}))

    files, resources, build, rels, cfg, assemble = {}, [], [], [], [], []
    plates = {i: [] for i in range(len(PLATES))}
    cols = math.ceil(math.sqrt(len(PLATES)) - 1e-9)     # Studio lays plates out ceil(sqrt(n)) wide
    report = {}
    next_id = 1
    for k, (name, (part_names, up, turn, plate, cx, cy, slot, overrides)) in enumerate(LAYOUT.items()):
        R = rot_z(turn) @ UP[up]
        meshes = []
        for pn in part_names:
            tm = trimesh.load(parts_dir / f"{pn}.stl", process=True)
            tm.vertices = tm.vertices @ R.T
            meshes.append(tm)
        lo = np.min([m.bounds[0] for m in meshes], axis=0)
        hi = np.max([m.bounds[1] for m in meshes], axis=0)
        centre = (lo + hi) / 2
        for m in meshes:                                  # Studio keeps objects centred on their origin
            m.vertices = m.vertices - centre
        ext = hi - lo
        col, row = plate % cols, plate // cols
        x_lo, x_hi, y_lo, y_hi = cx - ext[0] / 2, cx + ext[0] / 2, cy - ext[1] / 2, cy + ext[1] / 2
        assert 2 <= x_lo and x_hi <= BED - 2 and 2 <= y_lo and y_hi <= BED - 2, (name, x_lo, x_hi, y_lo, y_hi)
        assert not (x_lo < 18 and y_lo < 28), (name, "P1S bed exclusion area")
        report[name] = {"plate": plate + 1, "footprint": [round(x_lo, 1), round(y_lo, 1), round(x_hi, 1), round(y_hi, 1)],
                        "height": round(float(ext[2]), 1)}

        path = f"3D/Objects/object_{k + 1}.model"
        first = next_id
        next_id += len(meshes)
        files[path] = mesh_xml(meshes, first)
        rels.append(f' <Relationship Target="/{path}" Id="rel-{k + 1}" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        obj_id = 1000 + k
        comps = "\n".join(f'    <component p:path="/{path}" objectid="{i}" p:UUID="{uuid.uuid4()}" '
                          'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for i in range(first, first + len(meshes)))
        resources.append(f'  <object id="{obj_id}" p:UUID="{uuid.uuid4()}" type="model">\n   <components>\n'
                         f'{comps}\n   </components>\n  </object>')
        tr = (f"1 0 0 0 1 0 0 0 1 {cx + col * PLATE_STRIDE:.4f} {cy - row * PLATE_STRIDE:.4f} "
              f"{ext[2] / 2:.4f}")
        build.append(f'  <item objectid="{obj_id}" p:UUID="{uuid.uuid4()}" transform="{tr}" printable="1"/>')
        meta = "".join(f'    <metadata key="{key}" value="{val}"/>\n' for key, val in overrides.items())
        part_xml = "".join(
            f'    <part id="{i}" subtype="normal_part">\n      <metadata key="name" value="{pn}"/>\n'
            '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n    </part>\n'
            for i, pn in enumerate(part_names, start=first))
        cfg.append(f'  <object id="{obj_id}">\n    <metadata key="name" value="{name}"/>\n'
                   f'    <metadata key="extruder" value="{slot}"/>\n{meta}{part_xml}  </object>')
        plates[plate].append(obj_id)
        assemble.append(f'   <assemble_item object_id="{obj_id}" instance_id="0" transform="{tr}" offset="0 0 0" />')

    plate_xml, ident = [], 100
    for p, objs in plates.items():
        inst = []
        for o in objs:
            ident += 1
            inst.append('    <model_instance>\n'
                        f'      <metadata key="object_id" value="{o}"/>\n'
                        '      <metadata key="instance_id" value="0"/>\n'
                        f'      <metadata key="identify_id" value="{ident}"/>\n    </model_instance>')
        plate_xml.append('  <plate>\n'
                         f'    <metadata key="plater_id" value="{p + 1}"/>\n'
                         f'    <metadata key="plater_name" value="{PLATES[p]}"/>\n'
                         '    <metadata key="locked" value="false"/>\n'
                         '    <metadata key="filament_map_mode" value="Auto For Flush"/>\n'
                         + "\n".join(inst) + '\n  </plate>')

    model = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
             ' <metadata name="Application">BambuStudio-02.09.01.70</metadata>\n'
             ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
             f' <metadata name="Title">{TITLE}</metadata>\n'
             ' <resources>\n' + "\n".join(resources) + '\n </resources>\n'
             f' <build p:UUID="{uuid.uuid4()}">\n' + "\n".join(build) + '\n </build>\n</model>\n')
    model_settings = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg) + "\n"
                      + "\n".join(plate_xml) + '\n  <assemble>\n' + "\n".join(assemble)
                      + '\n  </assemble>\n</config>\n')
    rels_root = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
                 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                 ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
                 'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    rels_model = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
                  'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                  + "\n".join(rels) + '\n</Relationships>\n')

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", rels_root)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("3D/_rels/3dmodel.model.rels", rels_model)
        for path, text in files.items():
            z.writestr(path, text)
        z.writestr("Metadata/project_settings.config", json.dumps(settings, indent=4))
        z.writestr("Metadata/model_settings.config", model_settings)
        z.writestr("Metadata/slice_info.config", SLICE_INFO)
    print(json.dumps(report, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
