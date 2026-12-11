#!/usr/bin/env python3
"""Compose reviewed handwriting, audit immutable page pixels, and pack final PNGs.

Requires Python 3.10+ and Pillow 9.1+. No image generation, OCR, or network calls.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


PAGE_KEYS = {
    "id", "original", "output", "blocks", "allowed_mask", "protect_mask",
    "protect_boxes", "protect_foreground", "foreground_threshold",
    "protection_padding", "notes",
}
BLOCK_KEYS = {
    "id", "donor", "target", "crop", "background", "ink_color", "trim",
    "align", "valign", "scale", "paper_white", "ink_black", "notes",
}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
RESERVED_IDS = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}


def _keys(value, allowed, required, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    unknown = set(value) - allowed
    missing = required - set(value)
    if unknown or missing:
        raise ValueError(
            f"{label}: unknown keys {sorted(unknown)}; missing keys {sorted(missing)}"
        )
    if "notes" in value and not isinstance(value["notes"], str):
        raise ValueError(f"{label}.notes must be a string")


def _number(value, label, low, high):
    if (
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not math.isfinite(value) or not low <= value <= high
    ):
        raise ValueError(f"{label} must be a finite number in [{low}, {high}]")
    return value


def _integer(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer in [{low}, {high}]")
    return value


def _boolean(value, label):
    if type(value) is not bool:
        raise ValueError(f"{label} must be true or false")
    return value


def _identifier(value, label):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"{label} must be 1-80 ASCII letters/digits/_/-, starting alphanumeric")
    if value.upper() in RESERVED_IDS:
        raise ValueError(f"{label} must not be a reserved Windows device name")
    return value


def _rectangle(value, label):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{label} must be [left, top, right, bottom]")
    for n in value:
        _number(n, label, 0, 1)
    if value[0] >= value[2] or value[1] >= value[3]:
        raise ValueError(f"{label} must have positive width and height")
    return value


def _path(value, base, label):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"{label} must be a nonempty filesystem path")
    return (base / value).resolve()


def _load_job(config_path):
    config_path = Path(config_path).resolve()
    data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    _keys(data, {"schema_version", "pages"}, {"schema_version", "pages"}, "job")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("schema_version must be integer 1")
    if not isinstance(data["pages"], list) or not data["pages"]:
        raise ValueError("pages must be a nonempty array")
    inputs, outputs, page_ids = {config_path}, set(), set()
    pages = []
    for raw_page in data["pages"]:
        _keys(raw_page, PAGE_KEYS, {"id", "original", "output", "blocks"}, "page")
        page = dict(raw_page)
        label = _identifier(page["id"], "page.id")
        if label.casefold() in page_ids:
            raise ValueError(f"duplicate page id: {label}")
        page_ids.add(label.casefold())
        for field in ("original", "output", "allowed_mask", "protect_mask"):
            if field in page:
                page[field] = _path(page[field], config_path.parent, f"{label}.{field}")
        if page["output"].suffix.lower() != ".png":
            raise ValueError(f"{label}: output must be a .png path")
        if page["output"] in outputs:
            raise ValueError(f"duplicate output path: {page['output']}")
        outputs.add(page["output"])
        inputs.add(page["original"])
        for field in ("allowed_mask", "protect_mask"):
            if field in page:
                inputs.add(page[field])
        page["protect_foreground"] = _boolean(
            page.get("protect_foreground", True), f"{label}.protect_foreground"
        )
        page["foreground_threshold"] = _integer(
            page.get("foreground_threshold", 200), f"{label}.foreground_threshold", 0, 254
        )
        page["protection_padding"] = _integer(
            page.get("protection_padding", 2), f"{label}.protection_padding", 0, 32
        )
        boxes = page.get("protect_boxes", [])
        if not isinstance(boxes, list):
            raise ValueError(f"{label}.protect_boxes must be an array")
        page["protect_boxes"] = [
            _rectangle(box, f"{label}.protect_boxes") for box in boxes
        ]
        if not isinstance(page["blocks"], list) or not page["blocks"]:
            raise ValueError(f"{label}.blocks must be a nonempty array")
        blocks, block_ids = [], set()
        for raw_block in page["blocks"]:
            _keys(raw_block, BLOCK_KEYS, {"id", "donor", "target"}, f"{label}.block")
            block = dict(raw_block)
            block_id = _identifier(block["id"], f"{label}.block.id")
            if block_id.casefold() in block_ids:
                raise ValueError(f"{label}: duplicate block id: {block_id}")
            block_ids.add(block_id.casefold())
            block["donor"] = _path(block["donor"], config_path.parent, f"{block_id}.donor")
            inputs.add(block["donor"])
            block["target"] = _rectangle(block["target"], f"{block_id}.target")
            block["crop"] = _rectangle(block.get("crop", [0, 0, 1, 1]), f"{block_id}.crop")
            block["background"] = block.get("background", "white")
            if block["background"] not in ("white", "transparent"):
                raise ValueError(f"{block_id}.background must be white or transparent")
            block["trim"] = _boolean(block.get("trim", True), f"{block_id}.trim")
            block["align"] = block.get("align", "left")
            block["valign"] = block.get("valign", "top")
            if block["align"] not in ("left", "center", "right"):
                raise ValueError(f"{block_id}.align must be left, center or right")
            if block["valign"] not in ("top", "middle", "bottom"):
                raise ValueError(f"{block_id}.valign must be top, middle or bottom")
            block["scale"] = _number(block.get("scale", 1), f"{block_id}.scale", 0, 1)
            if block["scale"] == 0:
                raise ValueError(f"{block_id}.scale must be greater than zero")
            if "ink_color" in block:
                color = block["ink_color"]
                if not isinstance(color, list) or len(color) != 3:
                    raise ValueError(f"{block_id}.ink_color must be [red, green, blue]")
                for channel in color:
                    _integer(channel, f"{block_id}.ink_color", 0, 255)
            block["paper_white"] = _integer(
                block.get("paper_white", 245), f"{block_id}.paper_white", 1, 255
            )
            block["ink_black"] = _integer(
                block.get("ink_black", 30), f"{block_id}.ink_black", 0, 254
            )
            if block["ink_black"] >= block["paper_white"]:
                raise ValueError(f"{block_id}: ink_black must be below paper_white")
            blocks.append(block)
        page["blocks"] = blocks
        pages.append(page)
    if inputs & outputs:
        raise ValueError("output paths must not overwrite any original, donor, mask or config")
    for path in inputs:
        if not path.is_file():
            raise FileNotFoundError(f"input file is missing: {path}")
    return {
        "config": config_path, "pages": pages,
        "inputs": inputs, "outputs": outputs,
    }


def _rgba(path):
    with Image.open(path) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError(f"multi-frame input needs explicit page conversion: {path}")
        return ImageOps.exif_transpose(image).convert("RGBA")


def _original(path):
    image = _rgba(path)
    if image.getchannel("A").getextrema() != (255, 255):
        raise ValueError(f"original page must be opaque; approve a paper background first: {path}")
    return image.convert("RGB")


def _final_png(path):
    with Image.open(path) as image:
        if image.format != "PNG":
            raise ValueError(f"final output must be actual lossless PNG, not a renamed file: {path}")
    return _original(path)


def _pixels(rectangle, size):
    width, height = size
    left, top, right, bottom = rectangle
    return (
        max(0, math.floor(left * width + 1e-9)),
        max(0, math.floor(top * height + 1e-9)),
        min(width, math.ceil(right * width - 1e-9)),
        min(height, math.ceil(bottom * height - 1e-9)),
    )


def _binary(image):
    return image.point(lambda p: 255 if p else 0)


def _count(mask):
    return _binary(mask).histogram()[255]


def _rect_mask(rectangles, size):
    mask = Image.new("L", size, 0)
    drawing = ImageDraw.Draw(mask)
    for rectangle in rectangles:
        left, top, right, bottom = _pixels(rectangle, size)
        drawing.rectangle((left, top, right - 1, bottom - 1), fill=255)
    return mask


def _load_mask(path, size):
    image = _rgba(path)
    if image.size != size:
        raise ValueError(f"mask size {image.size} differs from oriented page size {size}: {path}")
    if image.getchannel("A").getextrema() != (255, 255):
        raise ValueError(f"mask must be opaque with black/white pixels: {path}")
    channels = image.convert("RGB").split()
    if (
        ImageChops.difference(channels[0], channels[1]).getbbox()
        or ImageChops.difference(channels[0], channels[2]).getbbox()
    ):
        raise ValueError(f"mask must be grayscale black/white, not colored: {path}")
    mask = channels[0]
    if any(value for level, value in enumerate(mask.histogram()) if level not in (0, 255)):
        raise ValueError(f"mask must be binary 0/255 without antialiasing: {path}")
    return mask


def _regions(page, original):
    allowed = _rect_mask([block["target"] for block in page["blocks"]], original.size)
    if "allowed_mask" in page:
        allowed = ImageChops.multiply(allowed, _load_mask(page["allowed_mask"], original.size))
    protected = Image.new("L", original.size, 0)
    if page["protect_foreground"]:
        red, green, blue = original.split()
        dark = ImageChops.darker(ImageChops.darker(red, green), blue)
        threshold = page["foreground_threshold"]
        protected = dark.point(lambda p: 255 if p <= threshold else 0)
        padding = page["protection_padding"]
        if padding:
            protected = protected.filter(ImageFilter.MaxFilter(2 * padding + 1))
    protected = ImageChops.lighter(
        protected, _rect_mask(page["protect_boxes"], original.size)
    )
    if "protect_mask" in page:
        protected = ImageChops.lighter(
            protected, _load_mask(page["protect_mask"], original.size)
        )
    return allowed, protected


def _prepare_ink(block):
    donor = _rgba(block["donor"])
    if block["background"] == "transparent":
        if donor.getchannel("A").getextrema() == (255, 255):
            raise ValueError(f"{block['id']}: transparent mode requires actual transparency")
        ink = donor.crop(_pixels(block["crop"], donor.size))
        if "ink_color" in block:
            alpha = ink.getchannel("A")
            ink = Image.new("RGBA", ink.size, tuple(block["ink_color"]) + (255,))
            ink.putalpha(alpha)
    else:
        ink = donor.crop(_pixels(block["crop"], donor.size))
        red, green, blue, source_alpha = ink.split()
        dark = ImageChops.darker(ImageChops.darker(red, green), blue)
        white, black = block["paper_white"], block["ink_black"]
        alpha = dark.point(
            lambda p: max(0, min(255, round(255 * (white - p) / (white - black))))
        )
        alpha = ImageChops.multiply(alpha, source_alpha)
        ink = Image.new("RGBA", ink.size, tuple(block.get("ink_color", [25, 25, 28])) + (255,))
        ink.putalpha(alpha)
    alpha = ink.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None:
        raise ValueError(f"{block['id']}: no ink in donor crop")
    width, height = ink.size
    edges = (
        alpha.crop((0, 0, width, 1)), alpha.crop((0, height - 1, width, height)),
        alpha.crop((0, 0, 1, height)), alpha.crop((width - 1, 0, width, height)),
    )
    warnings = []
    if any(edge.getbbox() is not None for edge in edges):
        warnings.append(f"{block['id']}: ink touches crop boundary; inspect for clipped strokes")
    if block["trim"]:
        ink = ink.crop(bounds)
    return ink, warnings


def _changes(original, output):
    red, green, blue = ImageChops.difference(original, output).split()
    return _binary(ImageChops.lighter(ImageChops.lighter(red, green), blue))


def _compare(page, original, output, allowed, protected):
    report = {
        "id": page["id"], "ok": False, "errors": [],
        "original": str(page["original"]), "output": str(page["output"]),
        "expected_size": list(original.size), "output_size": list(output.size),
    }
    if output.size != original.size:
        report["errors"].append("output dimensions differ from EXIF-oriented original")
        return report
    changed = _changes(original, output)
    outside = _count(ImageChops.multiply(changed, ImageChops.invert(allowed)))
    over_protected = _count(ImageChops.multiply(changed, protected))
    total = _count(changed)
    report.update(
        changed_pixels=total, changed_outside_allowed=outside,
        changed_protected=over_protected,
    )
    if not total:
        report["errors"].append("no new visible ink; page is incomplete")
    if outside:
        report["errors"].append(f"{outside} changed pixels outside allowed regions")
    if over_protected:
        report["errors"].append(f"{over_protected} changed pixels over protected content")
    report["ok"] = not report["errors"]
    return report


def _render(page):
    original = _original(page["original"])
    allowed, protected = _regions(page, original)
    output = original.copy()
    occupied = Image.new("L", original.size, 0)
    warnings, placements = [], []
    for block in page["blocks"]:
        ink, block_warnings = _prepare_ink(block)
        warnings.extend(block_warnings)
        left, top, right, bottom = _pixels(block["target"], original.size)
        box_width, box_height = right - left, bottom - top
        factor = min(box_width / ink.width, box_height / ink.height) * block["scale"]
        width = min(box_width, max(1, round(ink.width * factor)))
        height = min(box_height, max(1, round(ink.height * factor)))
        ink = ink.resize((width, height), Image.Resampling.LANCZOS)
        if block["align"] == "center":
            left += (box_width - width) // 2
        elif block["align"] == "right":
            left = right - width
        if block["valign"] == "middle":
            top += (box_height - height) // 2
        elif block["valign"] == "bottom":
            top = bottom - height
        footprint = Image.new("L", original.size, 0)
        footprint.paste(_binary(ink.getchannel("A")), (left, top))
        if footprint.getbbox() is None:
            raise ValueError(f"{page['id']}/{block['id']}: no ink remains after resizing")
        if ImageChops.multiply(footprint, ImageChops.invert(allowed)).getbbox():
            raise ValueError(f"{page['id']}/{block['id']}: ink outside allowed regions")
        if ImageChops.multiply(footprint, protected).getbbox():
            raise ValueError(f"{page['id']}/{block['id']}: ink overlaps protected content")
        if ImageChops.multiply(footprint, occupied).getbbox():
            raise ValueError(f"{page['id']}/{block['id']}: ink overlaps another answer block")
        previous = output.crop((left, top, left + width, top + height))
        placed = previous.copy()
        placed.paste(ink, (0, 0), ink.getchannel("A"))
        if not ImageChops.difference(previous, placed).getbbox():
            raise ValueError(f"{page['id']}/{block['id']}: block adds no visible ink")
        output.paste(placed, (left, top))
        occupied = ImageChops.lighter(occupied, footprint)
        placements.append({
            "id": block["id"], "donor": str(block["donor"]),
            "placed_box_pixels": [left, top, left + width, top + height],
            "scale": factor,
        })
    report = _compare(page, original, output, allowed, protected)
    if not report["ok"]:
        raise ValueError(f"{page['id']}: " + "; ".join(report["errors"]))
    report["warnings"] = warnings
    report["placements"] = placements
    return output, report


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_target(path, forbidden, overwrite):
    path = Path(path).resolve()
    if path in forbidden:
        raise ValueError(f"write target collides with an input or reserved output: {path}")
    if path.exists():
        if not path.is_file():
            raise ValueError(f"write target is not a file: {path}")
        if not overwrite:
            raise FileExistsError(f"output exists; use --overwrite only after review: {path}")
    return path


def _temp_path(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix=".handwriting-", suffix=destination.suffix,
        dir=destination.parent, delete=False,
    )
    handle.close()
    return Path(handle.name)


def compose_job(config_path, overwrite=False):
    """Compose each page only after validating placement; never modify source assets."""
    job = _load_job(config_path)
    for page in job["pages"]:
        _write_target(page["output"], job["inputs"], overwrite)
    reports = []
    for page in job["pages"]:
        image, report = _render(page)
        temp = _temp_path(page["output"])
        try:
            image.save(temp, format="PNG")
            saved = _original(temp)
            if saved.size != image.size or ImageChops.difference(saved, image).getbbox():
                raise ValueError(f"{page['id']}: PNG round-trip changed rendered pixels")
            _write_target(page["output"], job["inputs"], overwrite)
            os.replace(temp, page["output"])
        finally:
            temp.unlink(missing_ok=True)
        report["original_sha256"] = _sha256(page["original"])
        report["output_sha256"] = _sha256(page["output"])
        reports.append(report)
    return {
        "ok": True, "operation": "compose", "pages": reports,
        "scope": "Pixel/placement checks only; content, handwriting and crop warnings need review.",
    }


def audit_job(config_path):
    """Re-read final images and compare against allowed/protected source pixels."""
    job = _load_job(config_path)
    reports = []
    for page in job["pages"]:
        try:
            original = _original(page["original"])
            allowed, protected = _regions(page, original)
            output = _final_png(page["output"])
            report = _compare(page, original, output, allowed, protected)
            report["original_sha256"] = _sha256(page["original"])
            report["output_sha256"] = _sha256(page["output"])
        except (OSError, ValueError) as error:
            report = {"id": page["id"], "ok": False, "errors": [str(error)]}
        reports.append(report)
    return {
        "ok": all(page["ok"] for page in reports), "operation": "audit",
        "pages": reports,
        "scope": "Pixel/placement checks only; does not verify answer correctness or handwriting.",
    }


def pack_job(config_path, archive_path, overwrite=False):
    """Archive only audited final pages and verify the bytes of every ZIP member."""
    job = _load_job(config_path)
    archive_path = _write_target(
        Path(archive_path).resolve(), job["inputs"] | job["outputs"], overwrite
    )
    if archive_path.suffix.lower() != ".zip":
        raise ValueError("archive must have a .zip extension")
    audit = audit_job(config_path)
    if not audit["ok"]:
        raise ValueError("refusing to package pages that fail audit: " + json.dumps(audit))
    expected = {
        page["id"] + ".png": report["output_sha256"]
        for page, report in zip(job["pages"], audit["pages"])
    }
    temp = _temp_path(archive_path)
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for page in job["pages"]:
                member = page["id"] + ".png"
                payload = page["output"].read_bytes()
                if hashlib.sha256(payload).hexdigest() != expected[member]:
                    raise ValueError(f"output changed after audit: {page['id']}")
                archive.writestr(member, payload)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None or archive.namelist() != list(expected):
                raise ValueError("ZIP CRC/member verification failed")
            for member, digest in expected.items():
                if hashlib.sha256(archive.read(member)).hexdigest() != digest:
                    raise ValueError(f"ZIP member differs from final PNG: {member}")
        _write_target(archive_path, job["inputs"] | job["outputs"], overwrite)
        os.replace(temp, archive_path)
    finally:
        temp.unlink(missing_ok=True)
    return {
        "ok": True, "operation": "pack", "archive": str(archive_path),
        "archive_sha256": _sha256(archive_path), "members": expected, "audit": audit,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    for command in ("compose", "audit", "pack"):
        sub = subcommands.add_parser(command)
        sub.add_argument("config", type=Path)
        if command == "pack":
            sub.add_argument("archive", type=Path)
        sub.add_argument("--report", type=Path, help="write JSON report (path relative to cwd)")
        sub.add_argument(
            "--overwrite", action="store_true",
            help="replace existing generated outputs/reports, never input files",
        )
    args = parser.parse_args(argv)
    try:
        job = _load_job(args.config)
        if args.report is not None:
            forbidden = job["inputs"] | job["outputs"]
            if args.command == "pack":
                forbidden |= {args.archive.resolve()}
            report_path = _write_target(
                args.report, forbidden, getattr(args, "overwrite", False)
            )
        if args.command == "compose":
            result = compose_job(args.config, args.overwrite)
        elif args.command == "audit":
            result = audit_job(args.config)
        else:
            result = pack_job(args.config, args.archive, args.overwrite)
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if args.report is not None:
            temp = _temp_path(report_path)
            try:
                temp.write_text(payload + "\n", encoding="utf-8")
                os.replace(temp, report_path)
            finally:
                temp.unlink(missing_ok=True)
        print(payload)
        return 0 if result["ok"] else 2
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
