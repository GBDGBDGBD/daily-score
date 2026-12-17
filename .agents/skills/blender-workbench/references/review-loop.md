# A small reference review loop

Use this path for a demanding fidelity target or an unresolved visual defect. Direct modeling is sufficient when the result is easy to inspect. The loop adds evidence; it does not set the artistic goal.

1. Choose the actual reference, relevant feature/view and a useful acceptance condition. Start from the user's tolerances or establish a proportional stopping point. Freeze reference annotations during an experiment.
2. Build a candidate and render it. Use the ordinary MCP tools first. Add the bundled comparator or mesh probe for uncertainty that those tools do not settle.
3. Review the actual images and measurements. For difficult work, give a separate critic the user's goal, reference and candidate with minimal builder history. Shared model biases can remain, so also use deterministic measurements when applicable.
4. Address the largest meaningful discrepancy and repeat the relevant check. Preserve the best candidate and check other important views for regressions. A feature-only improvement can make the whole object worse.
5. Stop when the requested result is accepted, remaining differences are immaterial, or the task's budget is reached. State any unresolved difference and the evidence needed to settle it. Avoid continuing because another arbitrary decimal of a score could improve.

Do not use image similarity as the sole goal when the user wants an original design. A foreground mask is a segmentation assumption; a projected point may be occluded. Keep raw renders and raw measurements alongside any explicitly aligned diagnostic comparison.

This adapts the [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop) as an optional process for inspecting real outputs. No external agent-loop framework is required.
