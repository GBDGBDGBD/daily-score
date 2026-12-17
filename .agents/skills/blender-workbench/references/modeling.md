# Modeling and rendering

Start with the active Blender scene and the user's intended output: editable scene, still render, web asset, animation, or physical part. Inspect existing cameras, units, objects and materials before changes. Save the original under its existing name only when the task authorizes replacing it; use a new task file for experiments.

Blender Lab MCP exposes scene/object inspection, GUI Python execution, rendering and documentation. Discover its current tools and schemas. Use short, coherent Python operations through MCP for predictable geometry; interact with Blender's UI when that helps. The companion CLI does not replace either route.

Prefer meaningful object names and a few editable parameters when they make revisions easier. Avoid requiring procedural generation for sculpted or imported assets. Named empties make durable landmarks; topology-dependent vertex indices often do not survive modifiers.

For image reconstruction, first establish camera type, elevation, orientation, framing and proportions. Change geometry to address shape error after checking the camera. Separate structure from lighting/material refinement. Multiple references may have different cameras, lighting, crops or even inconsistent geometry; record those differences rather than force one unexplained pixel score.

Render quick previews at a useful resolution and increase quality for delivery. A saved render is more reproducible than a transient viewport screenshot. Use fixed seeds/settings for comparisons where possible, and keep the original unannotated renders available.

Deliver the editable .blend and the requested exports/renders. Check the export itself when format or runtime compatibility matters. A watertight mesh does not by itself establish printability; an attractive still does not establish animation, game performance or clean topology.

Blender's live documentation is also available through the MCP. Primary API references: [Blender Python](https://docs.blender.org/api/current/), [command-line rendering](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html).
