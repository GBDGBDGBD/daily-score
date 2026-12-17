#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "opencv-python-headless==4.12.0.88", "Pillow==12.3.0"]
# ///
"""Explicit-mask reference diagnostics. Run with `uv run compare.py --help`."""

import argparse
import json
import math
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw


def read_image(path):
    with Image.open(path) as image:
        return np.asarray(image.convert("RGBA")).copy()


def require_object(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    return value


def numbers(value, count, label):
    if (not isinstance(value, list) or len(value) != count
            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(v) for v in value)):
        raise ValueError(f"{label} must contain {count} finite numbers")
    return value


def extract_mask(image, selector, base, label):
    selector = require_object(selector, label)
    unknown = set(selector) - {"mask", "alpha", "hsv"}
    if unknown or len(selector) > 1:
        raise ValueError(f"{label}: choose exactly one of mask, alpha, hsv")
    if "mask" in selector:
        if not isinstance(selector["mask"], str):
            raise ValueError(f"{label}.mask must be a file path")
        with Image.open(base / selector["mask"]) as source:
            mask = np.asarray(source.convert("L")) > 127
        if mask.shape != image.shape[:2]:
            raise ValueError(f"{label}: mask dimensions must match its source image")
        return mask.astype(np.uint8)
    if "hsv" in selector:
        hsv = require_object(selector["hsv"], f"{label}.hsv")
        if set(hsv) != {"lower", "upper"}:
            raise ValueError(f"{label}.hsv requires lower and upper")
        lo = numbers(hsv["lower"], 3, f"{label}.hsv.lower")
        hi = numbers(hsv["upper"], 3, f"{label}.hsv.upper")
        for a, b, limit in zip(lo, hi, (179, 255, 255)):
            if a != int(a) or b != int(b) or not 0 <= a <= b <= limit:
                raise ValueError(f"{label}: HSV bounds use H=0..179, S/V=0..255; lower <= upper")
        values = cv2.cvtColor(image[:, :, :3], cv2.COLOR_RGB2HSV)
        # Fully transparent pixels do not represent visible colored surfaces.
        return ((cv2.inRange(values, np.array(lo), np.array(hi)) > 0)
                & (image[:, :, 3] > 127)).astype(np.uint8)
    if "alpha" in selector and selector["alpha"] is not True:
        raise ValueError(f"{label}.alpha must be true")
    if not selector and np.all(image[:, :, 3] == 255):
        return None
    return (image[:, :, 3] > 127).astype(np.uint8)


def contour_pixels(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    edges = np.zeros_like(mask)
    cv2.drawContours(edges, contours, -1, 1, 1)
    return edges.astype(bool)


def describe_mask(mask, min_area=4):
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return {"area_px": 0, "bbox_xyxy": None, "centroid_xy": None,
                "components": 0, "enclosed_holes": 0}
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    # Count enclosed background components in a padded image. The exterior is excluded.
    background = 1 - np.pad(mask, 1)
    _, labels, bg_stats, _ = cv2.connectedComponentsWithStats(background, connectivity=4)
    exterior = labels[0, 0]
    holes = sum(int(s[cv2.CC_STAT_AREA]) >= min_area
                for index, s in enumerate(bg_stats) if index not in (0, exterior))
    return {
        "area_px": int(len(xs)),
        "bbox_xyxy": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
        "centroid_xy": [float(xs.mean()), float(ys.mean())],
        "components": int(np.count_nonzero(stats[1:, cv2.CC_STAT_AREA] >= min_area)),
        "enclosed_holes": int(holes),
    }


def compare_masks(reference, candidate, min_area=4):
    if reference is None or candidate is None:
        return {"status": "unavailable_segmentation",
                "reference": describe_mask(reference, min_area) if reference is not None else None,
                "candidate": describe_mask(candidate, min_area) if candidate is not None else None,
                "silhouette_iou": None, "symmetric_contour_distance_px": {"mean": None, "p95": None},
                "centroid_delta_xy": None, "component_count_delta": None,
                "enclosed_hole_count_delta": None, "count_min_area_px": min_area}
    left, right = describe_mask(reference, min_area), describe_mask(candidate, min_area)
    union = int(np.count_nonzero(reference | candidate))
    intersection = int(np.count_nonzero(reference & candidate))
    if left["area_px"] and right["area_px"]:
        status = "measured"
        a, b = contour_pixels(reference), contour_pixels(candidate)
        to_a = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        to_b = cv2.distanceTransform((~b).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        distances = np.concatenate([to_a[b], to_b[a]])
        distance = {"mean": float(distances.mean()), "p95": float(np.percentile(distances, 95))}
        delta = [right["centroid_xy"][i] - left["centroid_xy"][i] for i in (0, 1)]
    else:
        status = "empty_both" if not union else "empty_reference" if not left["area_px"] else "empty_candidate"
        distance, delta = {"mean": None, "p95": None}, None
    return {"status": status, "reference": left, "candidate": right,
            "silhouette_iou": intersection / union if union else None,
            "symmetric_contour_distance_px": distance, "centroid_delta_xy": delta,
            "component_count_delta": right["components"] - left["components"],
            "enclosed_hole_count_delta": right["enclosed_holes"] - left["enclosed_holes"],
            "count_min_area_px": min_area}


def fit_array(array, size, mode, is_mask=False):
    if array is None:
        return None
    width, height = size
    if mode == "reference":
        return cv2.resize(array, size, interpolation=cv2.INTER_NEAREST if is_mask else cv2.INTER_LINEAR)
    result = np.zeros((height, width) + array.shape[2:], dtype=array.dtype)
    result[:array.shape[0], :array.shape[1]] = array
    return result


def bbox_transform(reference, candidate):
    if reference is None or candidate is None:
        return None
    a, b = describe_mask(reference)["bbox_xyxy"], describe_mask(candidate)["bbox_xyxy"]
    if a is None or b is None:
        return None
    scale = min((a[2] - a[0]) / (b[2] - b[0]), (a[3] - a[1]) / (b[3] - b[1]))
    # Pixel centers, rather than half-open bbox edges, keep integer translations exact.
    tx = (a[0] + a[2] - 1) / 2 - scale * (b[0] + b[2] - 1) / 2
    ty = (a[1] + a[3] - 1) / 2 - scale * (b[1] + b[3] - 1) / 2
    return np.array([[scale, 0, tx], [0, scale, ty]], dtype=np.float64)


def warp(array, matrix, size, is_mask=False):
    if array is None:
        return None
    return cv2.warpAffine(array, matrix, size,
                          flags=cv2.INTER_NEAREST if is_mask else cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT)


def restrict_region(mask, rect):
    numbers(rect, 4, "region.rect")
    x0, y0, x1, y1 = rect
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError("region.rect must be normalized [x0,y0,x1,y1] with increasing coordinates in 0..1")
    if mask is None:
        return None
    height, width = mask.shape
    result = np.zeros_like(mask)
    a, b, c, d = int(x0 * width), int(y0 * height), math.ceil(x1 * width), math.ceil(y1 * height)
    result[b:d, a:c] = mask[b:d, a:c]
    return result


def rgb_background(rgba):
    alpha = rgba[:, :, 3:4].astype(float) / 255
    return (rgba[:, :, :3] * alpha + 38 * (1 - alpha)).astype(np.uint8)


def draw_contour(image, mask, color):
    if mask is None:
        return
    contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(image, contours, -1, color, 1)


def mark(image, point, label, color):
    x, y = point
    draw = ImageDraw.Draw(image)
    draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline=color, width=2)
    draw.text((x + 6, y + 3), label, fill=color)


def write_images(out, images, masks, region_pairs, landmarks, alignment_used, raw_images):
    left, right = map(rgb_background, images)
    overlay = ((left.astype(float) + right) / 2).astype(np.uint8)
    colors = ((255, 70, 220), (20, 230, 255))
    for index, mask in enumerate(masks):
        draw_contour(overlay, mask, colors[index])
    palette = [(255, 205, 55), (110, 255, 125), (255, 120, 60), (180, 140, 255)]
    for index, pair in enumerate(region_pairs):
        for mask in pair:
            draw_contour(overlay, mask, palette[index % len(palette)])
    left, right = [Image.fromarray(rgb_background(image)) for image in raw_images]
    overlay = Image.fromarray(overlay)
    for landmark in landmarks:
        mark(overlay, landmark["reference_xy"], landmark["name"], colors[0])
        mark(overlay, landmark["candidate_xy"], landmark["name"], colors[1])
    width, height = left.size
    comparison = Image.new("RGB", (width * 2 + 8, height + 48), (25, 29, 33))
    comparison.paste(left, (0, 24))
    comparison.paste(right, (width + 8, 24))
    draw = ImageDraw.Draw(comparison)
    draw.text((8, 6), "REFERENCE | unannotated", fill="white")
    draw.text((width + 16, 6), "CANDIDATE | unannotated, raw comparison canvas", fill="white")
    draw.text((8, height + 29), "See overlay.png for annotations; report.json for measurements and transform details.", fill="white")
    comparison.save(out / "side_by_side.png")
    labeled = Image.new("RGB", (width, height + 24), (25, 29, 33))
    labeled.paste(overlay, (0, 24))
    label = "bbox aligned" if alignment_used else "raw comparison canvas"
    ImageDraw.Draw(labeled).text((6, 6), f"Magenta: reference | cyan: candidate | {label}", fill="white")
    labeled.save(out / "overlay.png")


def transformed_landmarks(spec, source_images, size, fit, matrix=None):
    entries = spec.get("landmarks", [])
    if not isinstance(entries, list):
        raise ValueError("landmarks must be a list")
    result = []
    for index, entry in enumerate(entries):
        require_object(entry, "landmark")
        name = entry.get("name", f"landmark-{index + 1}")
        if not isinstance(name, str):
            raise ValueError("landmark.name must be a string")
        points = []
        for side, image in zip(("reference", "candidate"), source_images):
            p = numbers(entry.get(side), 2, f"landmark.{side}")
            height, width = image.shape[:2]
            if not (0 <= p[0] < width and 0 <= p[1] < height):
                raise ValueError(f"landmark {name}: {side} point is outside its source image")
            point = np.array(p, dtype=float)
            if fit == "reference":
                point = (point + 0.5) * np.array([size[0] / width, size[1] / height]) - 0.5
            if side == "candidate" and matrix is not None:
                point = matrix @ np.append(point, 1)
            points.append(point)
        delta = points[1] - points[0]
        result.append({"name": name, "reference_xy": points[0].tolist(), "candidate_xy": points[1].tolist(),
                       "delta_xy": delta.tolist(), "distance_px": float(np.linalg.norm(delta))})
    return result


def run(args):
    spec_path = Path(args.spec).expanduser().resolve() if args.spec else None
    spec = json.loads(spec_path.read_text()) if spec_path else {}
    require_object(spec, "spec")
    unknown = set(spec) - {"reference", "candidate", "regions", "landmarks"}
    if unknown:
        raise ValueError(f"Unknown spec keys: {', '.join(sorted(unknown))}")
    base = spec_path.parent if spec_path else Path.cwd()
    paths = [Path(p).expanduser().resolve() for p in (args.reference, args.candidate)]
    source = [read_image(p) for p in paths]
    source_masks = [extract_mask(img, spec.get(side, {}), base, side)
                    for img, side in zip(source, ("reference", "candidate"))]
    dimensions = [(img.shape[1], img.shape[0]) for img in source]
    if dimensions[0] != dimensions[1] and args.fit is None:
        raise ValueError(f"Image dimensions differ ({dimensions[0]} vs {dimensions[1]}); explicitly choose --fit pad or --fit reference")
    size = dimensions[0] if args.fit == "reference" else tuple(map(max, zip(*dimensions)))
    fitted = [fit_array(img, size, args.fit) for img in source]
    masks = [fit_array(mask, size, args.fit, True) for mask in source_masks]
    report = {
        "schema_version": 1, "status": "visual_only" if any(mask is None for mask in masks) else "diagnostic", "reference": str(paths[0]), "candidate": str(paths[1]),
        "spec": str(spec_path) if spec_path else None,
        "source_dimensions_wh": dict(zip(("reference", "candidate"), dimensions)),
        "comparison_dimensions_wh": size, "fit": args.fit or "none",
        "measurement_notes": ["Distances use comparison-canvas pixels and rasterized contour samples.",
                              "Bboxes are half-open [x0,y0,x1,y1]. Centroid deltas are candidate minus reference.",
                              "Counts describe segmented 2D components/holes, not verified mesh features.",
                              "Segmentation, camera, lighting and occlusion can affect measurements.",
                              "Opaque inputs without explicit masks/HSV remain visual-only; no fabricated scores."],
        "raw": compare_masks(*masks), "regions": [],
        "landmarks": transformed_landmarks(spec, source, size, args.fit),
    }
    matrix = bbox_transform(*masks) if args.align == "bbox" else None
    report["alignment"] = {"requested": args.align or "none", "applied": matrix is not None,
                           "candidate_affine_2x3": matrix.tolist() if matrix is not None else None,
                           "note": "Uniform bbox fit removes translation/scale only; it is not camera calibration."}
    if matrix is not None:
        aligned_mask = warp(masks[1], matrix, size, True)
        report["aligned"] = compare_masks(masks[0], aligned_mask)
        report["aligned_landmarks"] = transformed_landmarks(spec, source, size, args.fit, matrix)
    region_pairs = []
    regions = spec.get("regions", [])
    if not isinstance(regions, list):
        raise ValueError("regions must be a list")
    for entry in regions:
        require_object(entry, "region")
        unknown = set(entry) - {"name", "rect", "reference", "candidate", "min_component_area"}
        if unknown:
            raise ValueError(f"Unknown region keys: {', '.join(sorted(unknown))}")
        name, minimum = entry.get("name"), entry.get("min_component_area", 4)
        if not isinstance(name, str) or not name:
            raise ValueError("Each region requires a nonempty name")
        if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 1:
            raise ValueError("min_component_area must be a positive integer")
        pair = []
        for index, side in enumerate(("reference", "candidate")):
            mask = extract_mask(source[index], entry[side], base, f"region {name}.{side}") if side in entry else source_masks[index]
            pair.append(fit_array(restrict_region(mask, entry.get("rect", [0, 0, 1, 1])), size, args.fit, True))
        data = {"name": name, "rect": entry.get("rect", [0, 0, 1, 1]), "raw": compare_masks(*pair, minimum)}
        if matrix is not None:
            pair[1] = warp(pair[1], matrix, size, True)
            data["aligned"] = compare_masks(*pair, minimum)
        report["regions"].append(data)
        region_pairs.append(pair)
    out = Path(args.out).expanduser().resolve()
    artifacts = {key: str(out / filename) for key, filename in
                 (("report", "report.json"), ("overlay", "overlay.png"), ("side_by_side", "side_by_side.png"))}
    protected = set(paths) | ({spec_path} if spec_path else set())
    for selector in [spec.get(side, {}) for side in ("reference", "candidate")] + [r.get(side, {}) for r in regions for side in ("reference", "candidate")]:
        if "mask" in selector:
            protected.add((base / selector["mask"]).resolve())
    for filename in artifacts.values():
        target = Path(filename)
        if (target.resolve() in protected
                or (target.exists() and any(target.samefile(source) for source in protected))):
            raise ValueError("Output artifact would overwrite an input file")
        if target.exists() and not args.overwrite:
            raise ValueError(f"Output already exists: {target}; use a new --out folder or explicit --overwrite")
    out.mkdir(parents=True, exist_ok=True)
    raw_images = list(fitted)
    if matrix is not None:
        fitted[1], masks[1] = warp(fitted[1], matrix, size), aligned_mask
    write_images(out, fitted, masks, region_pairs,
                 report.get("aligned_landmarks", report["landmarks"]), matrix is not None, raw_images)
    report["artifacts"] = artifacts
    encoded = json.dumps(report, indent=2, allow_nan=False)
    (out / "report.json").write_text(encoded + "\n")
    return encoded


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''Spec example (mask paths relative to the spec file):
  {"reference":{"hsv":{"lower":[0,90,60],"upper":[30,255,255]}},
   "candidate":{"alpha":true},
   "regions":[{"name":"opening","rect":[0.2,0,0.8,0.3],
               "min_component_area":4}],
   "landmarks":[{"name":"tip","reference":[100,25],"candidate":[104,29]}]}

Each selector chooses {"mask":"binary.png"}, {"alpha":true}, or one HSV range.
Without a selector, meaningful alpha is used if available. Opaque screenshots
still produce a visual comparison; pair metrics stay null until masks are supplied.
Masks/alpha use >127. HSV uses H=0..179, S/V=0..255; no hue wrapping.
Region rects are normalized in each original source; they reuse its mask unless
overridden. Counts exclude components/holes smaller than min_component_area.
Landmarks use original image pixels. Coordinate deltas are candidate-reference.
--fit reference may distort aspect ratio; --fit pad preserves pixels at top-left.
Raw measurements are retained when --align bbox produces an additional comparison.
Outputs: strict JSON stdout + report.json, overlay.png, side_by_side.png.
These are 2D diagnostics, not a pass/fail judgment or proof of 3D correctness.''')
    parser.add_argument("--reference", required=True, help="Reference image path")
    parser.add_argument("--candidate", required=True, help="Rendered candidate image path")
    parser.add_argument("--out", required=True, help="Artifact directory (new preferred)")
    parser.add_argument("--spec", help="Optional JSON masks, regions, and landmark specification")
    parser.add_argument("--fit", choices=("pad", "reference"), help="Explicit dimension reconciliation when source sizes differ")
    parser.add_argument("--align", choices=("bbox",), help="Also measure a uniform bbox scale/translation fit; retains raw report")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing this tool's output artifacts, never input files")
    args = parser.parse_args(argv)
    try:
        print(run(args))
    except (ValueError, OSError, TypeError, cv2.error) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, allow_nan=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
