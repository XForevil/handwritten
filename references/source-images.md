# Source image preparation

Read this when a source, handwriting reference, donor or mask has an unexpected
decoded format, multiple frames or uncertain EXIF orientation. Keep original files
and record the intended page/frame before making a working copy. The same checks
apply with equivalent image tools; Python is optional.

## Observed failure and cause

A worksheet with a .jpg extension opened as MPO with two frames: a 3024 by 4032
RGB image, marked Baseline MP Primary Image, and a 1512 by 2016 grayscale image
with an undefined MP type. The composition helper correctly stopped with:

    multi-frame input needs explicit page conversion

The smaller frame depicted the same worksheet in grayscale, not another page.
The already inspected RGB primary image was explicitly selected, oriented from EXIF and saved as a
single-frame PNG. Its decoded RGB pixels matched the selected original frame
exactly, and the original file hash was unchanged. Composition and audit then
passed. These sizes and frame index describe the observed case, not a format rule.
Do not infer an auxiliary frame's role, such as an HDR gain map, from grayscale
mode or resolution alone.

## Inspect before choosing

Check the decoder's actual format, frame count, per-frame size and mode, EXIF
orientation and any primary-image metadata it exposes. Inspect the visible page
and compare it with the assignment inventory. File extensions are insufficient.

This Pillow inspection prints only image structure and MP frame types:

~~~python
from PIL import Image

with Image.open(source_path) as image:
    print("format:", image.format, "frames:", getattr(image, "n_frames", 1))
    entries = getattr(image, "mpinfo", {}).get(45058, [])
    for index in range(getattr(image, "n_frames", 1)):
        image.seek(index)
        entry = entries[index] if index < len(entries) else {}
        mp_type = entry.get("Attribute", {}).get("MPType")
        print(index, image.size, image.mode,
              "EXIF orientation:", image.getexif().get(274, 1),
              "MP type:", mp_type)
~~~

Decide from the inspected content and metadata:

- For a clearly identified primary worksheet photo plus ancillary frames, select
  that primary image explicitly. Record the evidence and selection. A clear
  selection within the existing job scope does not require another approval.
- If frames are distinct worksheet pages, preserve each in the requested scope
  as a separate source with its page ID and order. Do not discard the rest just
  because the first frame opens correctly.
- If the intended frame, page order or original canvas is still ambiguous, ask
  the focused question needed to resolve it. Continue independent inventory or
  solving while that selection waits.

Do not automatically pick frame 0, the largest image or the first RGB image.
Primary-image metadata alone is not a substitute for viewing the intended page.
Do not remove the composition helper's multi-frame rejection to get past this error.

## Create and verify a normalized source

After selection, export that frame to a new opaque RGB PNG in the job's input
directory. Apply its EXIF orientation once; keep the oriented width and height.
Do not crop, resize, sharpen, perspective-correct, recolor or recompress to JPEG.
Measure answer rectangles and prepare masks against this normalized baseline.

The following recipe requires an explicit frame index; it never overwrites an
existing path. Run it with the already available Python/Pillow environment or
use an equivalent local tool.

~~~python
import hashlib
from pathlib import Path
from PIL import Image, ImageChops, ImageOps

def normalize_checked_frame(source_path, output_path, *, frame_index):
    source = Path(source_path).resolve()
    output = Path(output_path).resolve()
    if source == output or output.exists():
        raise ValueError("Choose a new output path; preserve the original.")
    if output.suffix.lower() != ".png":
        raise ValueError("The normalized source must be a PNG.")
    if type(frame_index) is not int:
        raise ValueError("An inspected integer frame index is required.")
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as image:
        count = getattr(image, "n_frames", 1)
        if not 0 <= frame_index < count:
            raise ValueError("Selected frame does not exist.")
        decoded_format = image.format
        image.seek(frame_index)
        oriented = ImageOps.exif_transpose(image).convert("RGBA")
        if oriented.getchannel("A").getextrema() != (255, 255):
            raise ValueError("Agree on a paper background before flattening transparency.")
        baseline = oriented.convert("RGB")
        # A pixel copy prevents orientation metadata from being applied a second time.
        normalized = Image.frombytes("RGB", baseline.size, baseline.tobytes())
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        normalized.save(stream, format="PNG")
    with Image.open(output) as check:
        if check.format != "PNG" or getattr(check, "n_frames", 1) != 1:
            raise ValueError("The working copy is not a single-frame PNG.")
        if check.size != baseline.size:
            raise ValueError("Normalized dimensions changed.")
        if ImageChops.difference(baseline, check.convert("RGB")).getbbox():
            raise ValueError("Normalized pixels differ from the selected frame.")
    if hashlib.sha256(source.read_bytes()).hexdigest() != before:
        raise ValueError("The original file changed during preparation.")
    return {
        "source_sha256": before, "decoded_format": decoded_format,
        "frame_count": count, "selected_frame": frame_index,
        "oriented_size": list(baseline.size),
        "normalized_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "rgb_pixels_equal": True,
    }
~~~

The caller supplies the inspected frame_index; there is deliberately no default.
If saving or verification fails, treat that working copy as unverified and do not
use it for composition. Retain the original and resolve the failure first.

The baseline is the selected frame's EXIF-oriented decoded RGB raster. This
operation does not reproduce HDR rendering, apply a color profile conversion or
promise identical file bytes/metadata. If a different rendering or color-managed
baseline is required, agree on it separately before measuring and compositing.

## Resume and audit

Record the original file hash, decoded format, frame list, selected index and
reason, oriented size, normalized file path/hash and successful pixel equality.
Use the normalized PNG as original in the placement config. Retain the link to
the untouched source in the job record. If a reference, donor or mask was also
normalized, update its path and review its orientation/crop or mask dimensions.

Continue with the existing content, visual and final pixel checks. Verify final
dimensions and zero changes outside allowed regions or inside protected regions
against the normalized source. Together with its verified equality to the selected
original frame, this preserves the intended original page. Normalization is not
sample approval and does not replace checking generated words or formulas.
