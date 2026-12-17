"""Read evaluated Blender geometry and capture reference-review evidence.

MCP: runpy.run_path(path, init_globals={"PROBE": {"out": "/fresh/path"}})
CLI: blender -b scene.blend --python-exit-code 1 --python scene_probe.py -- --out /fresh/path
No scene saves, preference changes, repairs, or external Python dependencies.
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys
import uuid

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


MESH_TYPES = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
RENDER_TYPES = MESH_TYPES | {"CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL"}
SPEC_KEYS = {"out", "overwrite", "objects", "cameras", "render", "width", "height", "samples", "landmarks"}


def matrix_values(matrix):
    return [list(row) for row in matrix]


def checked_json(value):
    """Fail explicitly on nonfinite geometry instead of emitting invalid JSON."""
    return json.dumps(value, indent=2, allow_nan=False)


def protect_source(*paths):
    if bpy.data.filepath:
        source = Path(bpy.data.filepath).resolve()
        if any(path.resolve() == source for path in paths):
            raise ValueError("Probe output must not replace the source Blender file.")


def atomic_report(path, report):
    text = checked_json(report) + "\n"
    pending = path.with_name(f".{path.name}-{uuid.uuid4().hex}.tmp")
    protect_source(path, pending)
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(text)
    pending.replace(path)


def capture_path(out, camera, index):
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", camera.name).strip("_") or "camera"
    return out / f"{index:02d}-{safe_name}.png"


def count_components(vertex_count, edges):
    parents = list(range(vertex_count))

    def root(vertex):
        while vertex != parents[vertex]:
            parents[vertex] = parents[parents[vertex]]
            vertex = parents[vertex]
        return vertex

    for edge in edges:
        a, b = (root(v) for v in edge.vertices)
        parents[a] = b
    return len({root(v) for v in range(vertex_count)})


def audit_object(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    matrix = evaluated.matrix_world.copy()
    modifiers = []
    for modifier in obj.modifiers:
        item = {"name": modifier.name, "type": modifier.type,
                "show_viewport": modifier.show_viewport, "show_render": modifier.show_render}
        for key in ("levels", "render_levels", "sculpt_levels"):
            if hasattr(modifier, key):
                item[key] = getattr(modifier, key)
        item["viewport_render_divergence"] = (
            modifier.show_viewport != modifier.show_render or
            ("levels" in item and "render_levels" in item and item["levels"] != item["render_levels"]))
        modifiers.append(item)
    result = {
        "name": obj.name_full, "type": obj.type,
        "library": obj.library.filepath if obj.library else None,
        "matrix_world": matrix_values(matrix),
        "local_location": list(obj.location), "local_scale": list(obj.scale),
        "local_rotation_mode": obj.rotation_mode,
        "local_rotation_quaternion": list(obj.rotation_quaternion),
        "local_rotation_euler": list(obj.rotation_euler),
        "local_rotation_axis_angle": list(obj.rotation_axis_angle),
        "world_determinant": matrix.to_3x3().determinant(),
        "hide_render": obj.hide_render, "hide_viewport": obj.hide_viewport,
        "visible_in_view_layer": obj.visible_get(), "modifiers": modifiers,
        "render_geometry_may_differ": any(m["viewport_render_divergence"] for m in modifiers),
    }
    if obj.type not in MESH_TYPES:
        result["geometry"] = {"status": "not_audited", "reason": "Object type is not supported for mesh conversion."}
        return result
    mesh = None
    try:
        mesh = evaluated.to_mesh()
        if mesh is None:
            result["geometry"] = {"status": "not_audited", "reason": "Evaluated object produced no mesh."}
            return result
        mesh.calc_loop_triangles()
        vertices = [matrix @ vertex.co for vertex in mesh.vertices]
        bounds = ([min(v[i] for v in vertices) for i in range(3)],
                  [max(v[i] for v in vertices) for i in range(3)]) if vertices else (None, None)
        dimensions = [bounds[1][i] - bounds[0][i] for i in range(3)] if vertices else [0, 0, 0]
        area_epsilon = max(sum(d * d for d in dimensions) * 1e-12, 1e-20)
        edge_faces = [0] * len(mesh.edges)
        edge_directions = [0] * len(mesh.edges)
        for polygon in mesh.polygons:
            loops = list(polygon.loop_indices)
            for index, loop_index in enumerate(loops):
                loop = mesh.loops[loop_index]
                a = loop.vertex_index
                b = mesh.loops[loops[(index + 1) % len(loops)]].vertex_index
                edge_faces[loop.edge_index] += 1
                edge_directions[loop.edge_index] += 1 if a < b else -1
        face_areas = [0.0] * len(mesh.polygons)
        # A nearby origin reduces cancellation for objects far from the world origin.
        origin = vertices[0] if vertices else Vector((0, 0, 0))
        signed_volume = 0.0
        for triangle in mesh.loop_triangles:
            a, b, c = (vertices[index] for index in triangle.vertices)
            face_areas[triangle.polygon_index] += (b - a).cross(c - a).length * 0.5
            signed_volume += (a - origin).dot((b - origin).cross(c - origin)) / 6.0
        loose = sum(n == 0 for n in edge_faces)
        boundary = sum(n == 1 for n in edge_faces)
        overfull = sum(n > 2 for n in edge_faces)
        inconsistent = sum(n == 2 and direction != 0 for n, direction in zip(edge_faces, edge_directions))
        degenerate = sum(area <= area_epsilon for area in face_areas)
        closed = bool(mesh.polygons) and all(n == 2 for n in edge_faces)
        volume_applicable = closed and not inconsistent and not degenerate
        result["geometry"] = {
            "status": "audited", "space": "world", "evaluation_mode": depsgraph.mode,
            "bounds_min": bounds[0], "bounds_max": bounds[1], "dimensions": dimensions,
            "vertices": len(mesh.vertices), "edges": len(mesh.edges),
            "faces": len(mesh.polygons), "triangles": len(mesh.loop_triangles),
            "zero_area_faces": degenerate, "zero_area_threshold_world_squared": area_epsilon,
            "loose_edges": loose, "boundary_edges": boundary,
            "edges_with_more_than_two_faces": overfull,
            "nonmanifold_edges": loose + boundary + overfull,
            "inconsistently_wound_edges": inconsistent,
            "connected_components": count_components(len(mesh.vertices), mesh.edges),
            "edge_closed": closed,
            "signed_volume_world_cubed": signed_volume if volume_applicable else None,
            "volume_qualification": (
                "Algebraic volume of an edge-closed, consistently wound mesh; self-intersections, "
                "vertex manifoldness, overlapping components and physical validity are not checked. "
                "Negative scale or reversed winding can change its sign."
                if volume_applicable else "Volume omitted: mesh is empty, open, nonmanifold at edges, inconsistently wound, or has near-zero-area faces."),
        }
        return result
    finally:
        if mesh is not None:
            evaluated.to_mesh_clear()


def validate_spec(spec, scene):
    if not isinstance(spec, dict):
        raise ValueError("PROBE must be a dictionary.")
    if set(spec) - SPEC_KEYS:
        raise ValueError("Unknown PROBE keys: " + ", ".join(sorted(set(spec) - SPEC_KEYS)))
    if not spec.get("out"):
        raise ValueError("An output directory is required.")
    for key in ("render", "overwrite"):
        if key in spec and not isinstance(spec[key], bool):
            raise ValueError(f"{key} must be true or false.")
    for key in ("width", "height", "samples"):
        if key in spec and (type(spec[key]) is not int or spec[key] < 1):
            raise ValueError(f"{key} must be a positive integer.")
    for key in ("objects", "cameras"):
        if key in spec and (not isinstance(spec[key], list) or not spec[key] or
                            any(not isinstance(name, str) for name in spec[key])):
            raise ValueError(f"{key} must be a nonempty list of names when provided.")
    names = spec.get("objects")
    objects = [scene.objects.get(name) for name in names] if names else list(scene.objects)
    if any(obj is None for obj in objects):
        raise ValueError("Unknown object names: " + ", ".join(name for name in names if scene.objects.get(name) is None))
    unavailable = [obj.name for obj in objects if obj.name not in bpy.context.view_layer.objects]
    if unavailable:
        raise ValueError("Objects excluded from active view layer: " + ", ".join(unavailable))
    cameras = []
    if spec.get("render", True):
        cameras = [scene.objects.get(name) for name in spec["cameras"]] if "cameras" in spec else [scene.camera]
        if any(camera is None or camera.type != "CAMERA" for camera in cameras):
            raise ValueError("Every capture needs a valid scene camera; provide cameras or set the active camera.")
        if any(camera.data.type not in {"PERSP", "ORTHO"} for camera in cameras):
            raise ValueError("Only perspective and orthographic cameras are supported.")
        if scene.render.use_border or scene.render.use_crop_to_border:
            raise ValueError("Disable render borders/cropping before capture; full-frame projection is required.")
    landmarks = spec.get("landmarks", [])
    if not isinstance(landmarks, list):
        raise ValueError("landmarks must be a list.")
    seen = set()
    for landmark in landmarks:
        if not isinstance(landmark, dict) or set(landmark) != {"name", "object", "point"}:
            raise ValueError("Each landmark requires exactly name, object, point.")
        point = landmark["point"]
        if (not isinstance(landmark["name"], str) or not landmark["name"] or landmark["name"] in seen or
                landmark["object"] not in scene.objects or not isinstance(point, (list, tuple)) or len(point) != 3 or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in point)):
            raise ValueError("Landmarks need unique names, existing objects, and three finite local coordinates.")
        seen.add(landmark["name"])
    return objects, cameras


def render_settings(scene):
    render = scene.render
    settings = {
        "engine": render.engine, "resolution": [render.resolution_x, render.resolution_y],
        "resolution_percentage": render.resolution_percentage,
        "pixel_aspect": [render.pixel_aspect_x, render.pixel_aspect_y],
        "film_transparent": render.film_transparent, "file_format": render.image_settings.file_format,
        "color_mode": render.image_settings.color_mode, "color_depth": render.image_settings.color_depth,
        "display_device": scene.display_settings.display_device,
        "view_transform": scene.view_settings.view_transform, "look": scene.view_settings.look,
        "exposure": scene.view_settings.exposure, "gamma": scene.view_settings.gamma,
        "compositing": render.use_compositing, "sequencer": render.use_sequencer,
        "multiview": render.use_multiview,
    }
    if hasattr(scene, "cycles"):
        settings["cycles_samples"] = scene.cycles.samples
        settings["cycles_adaptive_sampling"] = scene.cycles.use_adaptive_sampling
    return settings


def capture(scene, camera, depsgraph, out, index, landmarks):
    scene.camera = camera
    bpy.context.view_layer.update()
    evaluated_camera = camera.evaluated_get(depsgraph)
    width, height = scene.render.resolution_x, scene.render.resolution_y
    path = capture_path(out, camera, index)
    projections = []
    for landmark in landmarks:
        obj = scene.objects[landmark["object"]].evaluated_get(depsgraph)
        world = obj.matrix_world @ Vector(landmark["point"])
        ndc = world_to_camera_view(scene, evaluated_camera, world)
        projections.append({
            **landmark, "world": list(world), "ndc": list(ndc),
            "pixel": [ndc.x * width, (1 - ndc.y) * height],
            "in_front_of_camera": ndc.z > 0,
            "inside_frame": 0 <= ndc.x <= 1 and 0 <= ndc.y <= 1,
            "occlusion": "unknown",
        })
    # A cancelled render can leave an old image in an overwrite directory.
    # Require both operator completion and a newly named file before publishing.
    pending_path = out / f".{path.stem}-{uuid.uuid4().hex}.png"
    protect_source(path, pending_path)
    scene.render.filepath = str(pending_path)
    status = bpy.ops.render.render(write_still=True)
    if "FINISHED" not in status:
        raise RuntimeError(f"Blender render did not finish: {sorted(status)}")
    if not pending_path.is_file():
        raise RuntimeError(f"Blender did not produce a fresh image: {pending_path}")
    protect_source(path)
    pending_path.replace(path)
    # Fetch again after render, which may invalidate evaluated object references.
    evaluated_camera = camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {
        "camera": camera.name, "camera_type": camera.data.type, "image": str(path),
        "resolution": [width, height], "matrix_world": matrix_values(evaluated_camera.matrix_world),
        "projection_matrix": matrix_values(evaluated_camera.calc_matrix_camera(
            bpy.context.evaluated_depsgraph_get(), x=width, y=height,
            scale_x=scene.render.pixel_aspect_x, scale_y=scene.render.pixel_aspect_y)),
        "lens_mm": camera.data.lens, "ortho_scale": camera.data.ortho_scale,
        "clip_start": camera.data.clip_start, "clip_end": camera.data.clip_end,
        "landmarks": projections,
    }


def run(spec):
    scene = bpy.context.scene
    objects, cameras = validate_spec(spec, scene)
    out = Path(spec["out"]).expanduser().resolve()
    report_path = out / "scene-probe.json"
    protect_source(report_path, *(capture_path(out, camera, index) for index, camera in enumerate(cameras)))
    out.mkdir(parents=True, exist_ok=spec.get("overwrite", False))
    original_settings = render_settings(scene)
    saved = []
    image_settings_before = None

    def change(owner, key, value):
        saved.append((owner, key, getattr(owner, key)))
        setattr(owner, key, value)

    identity = {
        "schema": "blender-workbench.scene-probe.v1", "blender_version": bpy.app.version_string,
        "source_blend": bpy.data.filepath or None, "source_saved_by_probe": False,
        "run_id": uuid.uuid4().hex, "report": str(report_path), "output_directory": str(out),
    }
    report = {
        **identity, "status": "in_progress",
        "scene": scene.name, "view_layer": bpy.context.view_layer.name, "frame": scene.frame_current,
        "units": {"system": scene.unit_settings.system, "scale_length": scene.unit_settings.scale_length},
        "original_render_settings": original_settings,
        "pixel_convention": "Top-left origin, continuous image-edge coordinates: x=ndc.x*width, y=(1-ndc.y)*height.",
        "landmark_semantics": "Object-local coordinates transformed by evaluated object matrix; not bound to deformed vertices. Occlusion is not tested.",
        "limitations": [
            "Topology is evaluated in the active viewport dependency graph, not the render dependency graph. Render-dependent nodes, modifiers and visibility can differ.",
            "Geometry checks are diagnostics, not CAD validity, manufacturing suitability, intersection or complete manifoldness proof.",
        ], "objects": [], "captures": [],
    }
    # Invalidate any old complete report before capture files can change.
    atomic_report(report_path, {**identity, "status": "in_progress", "captures": []})
    try:
        try:
            depsgraph = bpy.context.evaluated_depsgraph_get()
            report["dependency_graph_mode"] = depsgraph.mode
            instances = sum(1 for item in depsgraph.object_instances if item.is_instance)
            report["instances"] = {"count": instances, "scope": "active view layer", "geometry_audited": False}
            if instances:
                report["limitations"].append(f"{instances} dependency-graph instances are not individually audited; they may still appear in captures.")
            report["objects"] = [audit_object(obj, depsgraph) for obj in objects]
            # Preflight finite audit values before spending time rendering.
            checked_json(report)
            if cameras:
                render = scene.render
                width = spec.get("width", max(1, render.resolution_x * render.resolution_percentage // 100))
                height = spec.get("height", max(1, render.resolution_y * render.resolution_percentage // 100))
                for key, value in (("filepath", render.filepath), ("resolution_x", width), ("resolution_y", height),
                                   ("resolution_percentage", 100), ("film_transparent", True),
                                   ("use_compositing", False), ("use_sequencer", False),
                                   ("use_multiview", False), ("use_file_extension", True)):
                    change(render, key, value)
                # File-format changes can implicitly coerce depth/mode. Snapshot all
                # three before touching any, and restore the format before its values.
                image_settings_before = {key: getattr(render.image_settings, key)
                                         for key in ("file_format", "color_mode", "color_depth")}
                for key, value in (("file_format", "PNG"), ("color_mode", "RGBA"), ("color_depth", "8")):
                    setattr(render.image_settings, key, value)
                change(scene, "camera", scene.camera)
                if "samples" in spec:
                    if render.engine == "CYCLES":
                        change(scene.cycles, "samples", spec["samples"])
                    elif hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
                        change(scene.eevee, "taa_render_samples", spec["samples"])
                    else:
                        report["limitations"].append("Requested sample override is unsupported by this render engine/version and was not applied.")
                if "objects" in spec:
                    selected = {obj.name for obj in objects}
                    for obj in scene.objects:
                        if obj.type in RENDER_TYPES and obj.name not in selected:
                            change(obj, "hide_render", True)
                report["capture_semantics"] = {
                    "pass": "beauty", "compositor_and_sequencer": "temporarily disabled",
                    "alpha": "filtered_scene_alpha" if "objects" in spec else "scene_alpha",
                    "alpha_qualification": "Alpha includes material transparency and holdouts; it is not an object-ID mask. The object filter hides unselected directly listed renderable objects only; instances are not individually filtered and may remain. Existing collection/selected-object visibility is respected.",
                    "object_subset": spec.get("objects"),
                }
                report["capture_settings"] = render_settings(scene)
                for index, camera in enumerate(cameras):
                    depsgraph = bpy.context.evaluated_depsgraph_get()
                    report["captures"].append(capture(scene, camera, depsgraph, out, index, spec.get("landmarks", [])))
        finally:
            if image_settings_before is not None:
                for key, value in image_settings_before.items():
                    setattr(scene.render.image_settings, key, value)
            for owner, key, value in reversed(saved):
                setattr(owner, key, value)
            bpy.context.view_layer.update()
        report["status"] = "complete"
        atomic_report(report_path, report)
    except Exception as error:
        # Keep failure metadata finite even when invalid geometry caused failure.
        atomic_report(report_path, {
            **identity, "status": "failed",
            "error": {"type": type(error).__name__, "message": str(error)},
            "captures": [{"camera": capture["camera"], "image": capture["image"]}
                         for capture in report["captures"]],
            "limitations": ["Only listed captures completed this attempt. Other files may be partial or from an older attempt."],
        })
        raise
    print(checked_json({"report": report["report"], "images": [c["image"] for c in report["captures"]]}))
    return report


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--objects", nargs="+")
    parser.add_argument("--cameras", nargs="+")
    parser.add_argument("--landmarks", help="JSON file containing a list of named object-local landmarks.")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    for key in ("width", "height", "samples"):
        parser.add_argument("--" + key, type=int)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    spec = {key: value for key, value in vars(args).items() if value is not None and key != "no_render"}
    spec["render"] = not args.no_render
    if args.landmarks:
        spec["landmarks"] = json.loads(Path(args.landmarks).read_text(encoding="utf-8"))
    return run(spec)


if "PROBE" in globals():
    RESULT = run(PROBE)
elif __name__ == "__main__":
    RESULT = cli()
