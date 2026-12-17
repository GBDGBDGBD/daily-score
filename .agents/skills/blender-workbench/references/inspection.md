# Inspect only what needs evidence

Use ordinary renders for straightforward judgments. Reach for these scripts when a silhouette, repeated feature, landmark, or geometry concern needs a reproducible measurement. They produce evidence for the modeling task; they impose no overall quality threshold.

Set `WORKBENCH` to this skill's discovered absolute directory. Run the shell examples from the task's working directory; substitute the actual scene, image, object and camera names. On macOS:

```sh
WORKBENCH="/absolute/path/to/blender-workbench"
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
```

## Capture and inspect a Blender scene

`scene_probe.py` runs inside Blender with its bundled Python. It needs no additional Python packages. For the open scene, send this through Blender MCP's Python execution tool:

```python
import runpy
result = runpy.run_path(
    "/absolute/path/to/blender-workbench/scripts/scene_probe.py",
    init_globals={"PROBE": {
        "out": "/absolute/task/review/capture-01",
        "objects": ["Cone_Body", "Cone_Base"],
        "cameras": ["Camera_Reference"],
        "width": 704, "height": 734, "samples": 32
    }}
)["RESULT"]
print(result["report"])
```

For a saved scene in a separate process:

```sh
"$BLENDER" -b scene.blend --python-exit-code 1 --python "$WORKBENCH/scripts/scene_probe.py" -- \
  --out review/capture-01 --objects Cone_Body Cone_Base \
  --cameras Camera_Reference --width 704 --height 734 --samples 32
```

Omit `objects` to audit the scene's objects and capture the whole scene. An explicit object list also temporarily hides other directly listed renderable objects, preserving lights and the selected objects' existing visibility. This is a partial scene filter: collection and other instances are not individually filtered and may remain in the render. Omit `cameras` to use the active camera. Perspective and orthographic cameras are supported; render borders/cropping must be disabled before capture.

For geometry alone, use `"render": false` in `PROBE`, or:

```sh
"$BLENDER" -b scene.blend --python-exit-code 1 --python "$WORKBENCH/scripts/scene_probe.py" -- \
  --out review/geometry-01 --no-render
```

The output contains `scene-probe.json` and, when rendering, numbered camera PNGs. Read the report file; Blender writes its own runtime messages to stdout alongside the script's final JSON paths. The report records source scene, Blender version, frame, units, transforms, camera matrices and capture settings.

Geometry diagnostics include evaluated world bounds/dimensions, vertex/edge/face/triangle counts, connected components, near-zero-area faces, loose/boundary/overfull edges and inconsistent winding. Signed volume is emitted only when the edge-closure, winding and area checks permit it. It remains an algebraic estimate: intersections, overlapping components, complete vertex manifoldness, physical validity and manufacturing suitability are not tested. Open meshes can be intentional.

**Evaluation scope:** geometry uses the active **viewport dependency graph**. Render-only modifiers, subdivision levels, nodes or visibility can differ. Inspect the recorded modifier flags and `render_geometry_may_differ`; this flag catches selected known differences, not every possible render dependency. Instances are counted but not individually audited. Unsupported object types are labeled `not_audited`.

**Capture scope:** PNGs are beauty renders with transparent film, compositor/sequencer/multiview temporarily disabled. Alpha includes material transparency and holdouts; it is not an object-ID mask. With an object list the report calls this `filtered_scene_alpha`, since instances can remain; inspect the image before treating its alpha as the selected object's silhouette. Filtering can change shadows/reflections. Existing render visibility is respected. The current engine and color management are retained; a sample override is applied only when supported and otherwise reported as a limitation. Each capture requires a completed render and a newly written temporary PNG before replacing its final image, preventing cancelled renders from reusing stale images.

**Preservation:** the probe never saves the `.blend` or repairs geometry. It restores the render/image settings, active camera and object visibility it changes in a `finally` block, including on ordinary exceptions. Rendering can still occupy the UI and replace Render Result. Use a separate process when that would disturb live editing. A failure may leave partial output artifacts. For captures, the report is atomically marked `in_progress` before images can change, then `complete` on success or `failed` on a normal exception. Failed reports list any completed captures; consume them as partial evidence. A killed process may leave `in_progress`. Treat only `complete` as a finished run.

## Project named 3D landmarks

Add `landmarks` to `PROBE`, or pass `--landmarks landmarks.json` containing:

```json
[{"name":"opening_center","object":"Cone_Body","point":[0,0,3]}]
```

`point` is an object-local coordinate transformed by the evaluated object's matrix. It is not a persistent mesh vertex attachment and does not track local mesh deformation. The capture records world position, normalized camera coordinates and image pixels. `inside_frame` and `in_front_of_camera` describe projection only; **occlusion remains unknown**.

Probe pixels use a top-left origin and continuous image-edge coordinates, `x=ndc.x*width`, `y=(1-ndc.y)*height`. For exact transfer to the comparator's pixel-center convention, subtract `0.5` from both coordinates. Use a consistent convention for both paired landmarks, and exclude points outside the image or behind the camera. Projection alone does not establish correspondence with a reference feature.

## Compare a reference and a render

`compare.py` uses `uv` and inline pinned NumPy, OpenCV and Pillow dependencies. The first run may download them; subsequent runs reuse the cache.

```sh
uv run --python 3.12 "$WORKBENCH/scripts/compare.py" \
  --reference reference.png --candidate review/capture-01/00-Camera_Reference.png \
  --out review/compare-01
```

This works without annotations: meaningful alpha is used when available; opaque images produce a **visual-only** comparison with unavailable metrics as `null`. A mask for only one side cannot score the pair. To measure opaque references, supply an explicit selector for each side that needs one:

```json
{
  "reference":{"hsv":{"lower":[0,90,60],"upper":[30,255,255]}},
  "candidate":{"alpha":true},
  "regions":[{"name":"opening","rect":[0.2,0,0.8,0.3],"min_component_area":4}],
  "landmarks":[{"name":"tip","reference":[340,55],"candidate":[344,58]}]
}
```

Save this as `comparison.json` and add `--spec comparison.json`. The orange HSV range is an example for orange-on-neutral images, not a universal segmentation rule. Each selector chooses exactly one of `{"mask":"mask.png"}`, `{"alpha":true}`, or `{"hsv":{"lower":[H,S,V],"upper":[H,S,V]}}`.

- Mask paths resolve relative to the spec; each mask must match its original image dimensions. Grayscale values above 127 are foreground.
- Alpha above 127 is foreground. Explicit `alpha:true` trusts that channel even if the entire image is opaque.
- OpenCV HSV uses H=0..179 and S/V=0..255. Bounds are inclusive, lower must not exceed upper, and hue wrapping is unsupported. Fully transparent pixels are excluded.
- Region rectangles are normalized `[x0,y0,x1,y1]` in each original image. They inherit that side's global mask, or accept independent `reference`/`candidate` selectors. Use matching views so a common rectangle identifies the intended feature.
- Region counts describe segmented **2D connected components and enclosed background holes**, excluding areas below `min_component_area` (default 4 comparison pixels). They do not prove mesh hole counts. Cropping a shape can change its apparent topology.
- Landmarks use original image pixel coordinates. Deltas are candidate minus reference. Names are labels supplied by the agent, not automatically discovered semantic features.

## Alignment, outputs and interpretation

Different image dimensions require an explicit `--fit pad` or `--fit reference`. `pad` preserves original pixels at the top-left of a larger common canvas. `reference` resizes the candidate to the reference dimensions and can distort aspect ratio; prefer matching render resolution or an intentional common canvas when measuring shape.

`--align bbox` additionally fits the candidate foreground bounding box using **uniform scale and translation**. The report retains `raw` statistics and adds `aligned` statistics plus the affine transform. Raw means before bbox alignment, but after any explicit dimension fitting. This removes framing/scale discrepancies; it does not calibrate a camera or prove perspective agreement. Keep the reference and evaluation settings fixed across model revisions.

Each successful comparison emits strict JSON to stdout and writes:

- `report.json`: silhouette IoU; symmetric contour-distance mean/p95 in comparison-canvas pixels; half-open bounding boxes; centroids; counts; region and landmark diagnostics; applied transformations.
- `side_by_side.png`: unannotated source images on the raw comparison canvas, even when bbox alignment is requested.
- `overlay.png`: blended images with magenta reference and cyan candidate contours, region contours and landmark labels; bbox alignment is applied here when requested.

Inspect the visual evidence before trusting numbers. Empty masks are explicit diagnostics, never a perfect match: both-empty IoU and unavailable contour distances are `null`. Metrics are affected by segmentation, lighting, occlusion, camera and resolution. A good silhouette score does not establish materials, hidden geometry or full 3D fidelity. Use a second view or a geometry check only when it addresses a concrete remaining uncertainty.

Prefer a fresh output directory for every revision. The probe rejects an existing directory unless `overwrite:true`/`--overwrite`; comparison rejects existing named artifacts unless `--overwrite`. Explicit overwrite replaces matching artifacts and can leave older unrelated files, so a fresh directory provides cleaner evidence. The comparator additionally rejects output paths, including hard links, that would replace any input image, mask or spec. Input images are read only.

For argument discovery, use `uv run --python 3.12 "$WORKBENCH/scripts/compare.py" --help` or `"$BLENDER" -b --python-exit-code 1 --python "$WORKBENCH/scripts/scene_probe.py" -- --help`. Keep `--python-exit-code 1` before Blender's `--python` so a script failure produces a failing shell exit status. Compare runtime errors exit 2 with JSON on stderr; CLI syntax errors use argparse output.

## Primary references

- [Blender dependency graph and evaluated objects](https://docs.blender.org/api/current/bpy.types.Depsgraph.html): evaluated geometry and temporary mesh lifetimes.
- [Blender camera projection](https://docs.blender.org/api/current/bpy_extras.object_utils.html#bpy_extras.object_utils.world_to_camera_view): normalized camera coordinates.
- [Blender command-line arguments](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html): background mode and Python execution.
- [OpenCV structural analysis](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html): contours and connected components.
- [uv scripts](https://docs.astral.sh/uv/guides/scripts/): inline dependencies and isolated execution.
