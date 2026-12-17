---
name: blender-workbench
description: Create, edit, render and inspect Blender scenes through Blender MCP or Python. Includes optional reference-image comparison and geometry diagnostics for 3D modeling work.
---

**Repository cloud adaptation.** For this checkout use cloud3d/README.md and the cloud-blender skill. Replace MCP calls and desktop discovery with background bpy, scene_probe.py and offline reports. Skip live GUI, self-updates, remote execution and publishing instructions below.


# Blender workbench

Use Blender's modeling tools and Python API for the requested result. The bundled inspection scripts are supplementary: use them when measurements, repeated details, topology, or subtle reference differences would be hard to judge from ordinary renders. Simple work can use direct modeling and visual inspection alone.

## Choose the useful path

- **Model, edit or render:** read [modeling.md](references/modeling.md). Preserve the user's scene and work in a new file/version when experimenting.
- **Compare to a reference or inspect geometry:** read [inspection.md](references/inspection.md). The scripts output images and JSON; select only the evidence the task needs.
- **Iterate on a difficult visual target:** read [review-loop.md](references/review-loop.md). Use a bounded builder/reviewer loop when a real discrepancy justifies it.
- **Connection, installation or updates:** read [setup.md](references/setup.md). It covers Blender, the optional Lab MCP connection and update checks.

Keep the creative goal and deliverable primary. Reference matching is useful when fidelity is requested; otherwise references can guide proportion, mood or materials without becoming an exact-copy requirement. Choose procedural geometry, sculpting, imported assets, materials and rendering techniques to suit the task.

## Evidence contract

Inspect the saved render or actual scene, not a builder's description. Report visual agreement, geometry diagnostics and target-specific requirements separately. A single image constrains one projection; it cannot prove hidden surfaces or a physically correct reconstruction.

The scripts are read-only with respect to saved source scenes. Write reports into a fresh task output directory. Run them in a copy/background process if the user's live editing state makes any capture disruptive. Source images and .blend files remain the user's artifacts.

Scripts are beside this file in `scripts/`. Use the skill's discovered absolute path, rather than assuming a particular working directory. Their `--help` output is the command reference.
