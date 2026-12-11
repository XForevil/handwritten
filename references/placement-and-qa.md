# Placement and quality checks

Use the original worksheet as the final canvas. A generated full page is a donor
candidate at most; do not substitute it for the original. Keep source, candidate,
accepted output and QA files separate. Never write into the input files.

## Optional local helper

The scripts/page_tools.py helper requires Python 3.10+ and Pillow 9.1+. Use an already
available environment. If Pillow is missing, follow the host's dependency-installation
rules, or use equivalent local image tools. No provider SDK, credentials or network
access is needed. The helper does not solve, generate images, perform OCR, select
regions or determine whether handwriting resembles a reference.

Copy examples/placement.example.json into the job directory, replace its
illustrative coordinates with measured ones, and point it at actual job images.
The example has no accompanying personal images. Paths inside the JSON resolve
relative to the JSON file, irrespective of the shell's working directory.

For an example working directory containing placement.json:

    python /path/to/handwritten/scripts/page_tools.py compose placement.json --report qa/compose.json
    python /path/to/handwritten/scripts/page_tools.py audit placement.json --report qa/audit.json
    python /path/to/handwritten/scripts/page_tools.py pack placement.json completed.zip --report qa/pack.json

Replace the script path for the actual installation, quoting paths with spaces.
Reports and the archive argument resolve relative to the shell's working directory.
Exit status 0 means the requested mechanical operation passed; status 2 means a
failure. The JSON report states the checks' scope. Use --overwrite only when
intentionally replacing generated outputs or reports after review; it never permits
overwriting inputs. Keep a prior accepted version when revising it.

Each final page is written only after its placement checks pass and PNG pixels
round-trip unchanged. A later page failure may leave earlier successful pages in
the output directory; this is a partial batch. Do not claim completion until every
required page has been checked. Allow only one writer per final page/configuration.

## Coordinates and baseline

All rectangles are [left, top, right, bottom] fractions in the range 0–1 with
strictly positive width/height. Target and protect_boxes refer to the
EXIF-oriented source page; crop refers to the EXIF-oriented donor image.
For a 1200 by 1800 page, [0.1, 0.4, 0.9, 0.6] spans pixels
[120, 720, 1080, 1080]. Right/bottom edges are exclusive.

Orient the source for inspection before measuring. The helper applies EXIF
orientation to the source, donor and masks. It does not perspective-correct,
crop, stretch or resize the worksheet. Final dimensions match the oriented source
exactly; the baseline is its decoded RGB raster, not the source JPEG byte stream.
PNG compression and orientation metadata may differ while these pixels remain
unchanged. Transparent worksheet backgrounds need an agreed paper background
before use. Multi-frame inputs need explicit page conversion with an appropriate
local tool; never silently take only the first frame. A `.jpg` can decode as a
multi-frame MPO. For inspection, frame selection and a pixel-verified PNG conversion,
read [source-images.md](source-images.md). Retain the helper's multi-frame rejection;
normalize the inspected source instead of disabling this check.

The source RGB raster is not color-managed into a different profile. If accurate
color management is needed, agree on a normalized source first and retain the
original separately. Do not claim identical encoded files or metadata.

## Placement schema, version 1

Required top-level fields: schema_version (integer 1) and nonempty pages.
Unknown keys are rejected to catch configuration mistakes.

Each page requires:

| Field | Meaning |
| --- | --- |
| id | Portable ID, 1–80 ASCII letters/digits/underscore/hyphen, starting alphanumeric. Compare IDs without case; exclude Windows device names such as NUL/CON/COM1. |
| original | Opaque source image path. |
| output | Distinct final .png path. |
| blocks | Nonempty list of reviewed answer blocks. |

Optional page fields:

| Field | Default and meaning |
| --- | --- |
| protect_boxes | Empty list; additional protected source rectangles. |
| protect_mask | Absent; source-sized binary mask, white = protected. |
| allowed_mask | Absent; source-sized binary mask restricting the union of target rectangles, white = writable. |
| protect_foreground | true; conservatively protect pixels whose minimum RGB channel is at most foreground_threshold. |
| foreground_threshold | 200; integer 0–254. Detects many colored marks as well as dark text. |
| protection_padding | 2; expand auto-detected foreground by this many source pixels, integer 0–32. |
| notes | Optional human-readable string, ignored by rendering. |

Review all allowed/protected regions against the page. Automatic foreground
detection is only an aid: shadows can produce false conflicts, and faint marks
can escape it. Explicitly cover faint rules, existing pencil work and diagrams
with masks/boxes. Do not disable protection merely to make a conflict disappear.
If detection is unsuitable, replace it with a manually reviewed explicit protection
mask; switching it off is a deliberate recorded layout decision.

Masks must be opaque, grayscale, binary 0/255 and exactly the oriented source size.
No antialiasing or automatic mask resizing is accepted. A full-white allowed mask
does not expand writable regions beyond the target boxes. Protection takes
precedence over allowance.

Each answer block requires id (unique without case within its page), donor and
target. The same portable ID rules apply to blocks.

| Optional field | Default and meaning |
| --- | --- |
| crop | [0,0,1,1]; isolate only the selected answer in the donor. |
| background | white or transparent; default white. |
| ink_color | White mode defaults to [25,25,28]. Transparent mode retains donor colors unless this RGB triplet is supplied. |
| trim | true; trim empty donor margins after extracting ink. Set false when relative whitespace is intentional. |
| align | left; also center or right. |
| valign | top; also middle or bottom. |
| scale | 1; fraction of the aspect-preserving fit within target, greater than 0 and at most 1. |
| paper_white | 245; white-mode extraction cutoff, integer 1–255. |
| ink_black | 30; white-mode opacity normalization, integer 0–254 and less than paper_white. |
| notes | Optional human-readable string. |

White mode extracts a monochrome alpha matte from the minimum RGB channel, uses
ink_color, and discards the donor paper. It is suitable for a clean white
background; texture/shadows may become unwanted ink. Transparent mode requires
actual alpha transparency and preserves multicolor ink. For color work, prefer a
checked transparent donor or separate single-color blocks. The helper does not
remove small connected components, because decimal points, accents and dots matter.

Ink is resized with one aspect-preserving scale, then aligned in its target.
The box determines intended writing size; the helper cannot judge readability.
Separate targets may overlap geometrically, but nonzero ink footprints may not
overlap each other. Any ink over protected pixels or outside the writable mask
fails the page. Conflicting strokes are never silently cut out. Revise the target,
line wrapping, or the donor instead.

Ink touching a donor crop boundary produces a warning; inspect whether a
superscript, descender, label or stroke was clipped. A warning is not proof of a
defect and does not automatically remove the ink.

## Three independent acceptance checks

1. **Content:** Compare the actual image against the verified answer transcript.
   Read small symbols, punctuation, signs, accents, units, decimal points, limits,
   subscripts, tables and diagram labels. Recheck relationships and meaning in
   scientific figures, chemical structures and prose. Reject omissions and
   substitutions even when they look handwritten.
2. **Page preservation:** Run audit after any composition or modification.
   It independently reloads the actual PNG, checks exact oriented dimensions,
   nonempty changed pixels, zero changed pixels outside allowed regions and zero
   changed pixels inside protected regions. It cannot find semantic mistakes or
   prove a human-reviewed region was chosen correctly.
3. **Visual quality:** Inspect the whole page and readable detail crops. Check
   consistency with the accepted handwriting sample, line spacing, pen color,
   natural joins and complete strokes. Inspect the added-ink layer separately
   when confusing pre-existing printing with generated symbols.

The helper expects at least one answer block and visible new ink on every included
page. If a page already needs no additions, preserve it separately and record that
status rather than inventing a mark to make the check pass.

When repairing accepted work, rebuild from the immutable original with all current
accepted donor blocks. The --overwrite flag is not permission to paint over an old
result or erase original answers. A source correction needs an explicit agreed scope
and new baseline; preserve the original and record the decision before using it.

## Final archive

After content and visual checks, pack reruns the pixel audit, reads the exact
final PNG bytes, writes members as PAGE_ID.png, then validates member count/order,
ZIP CRC and each member's SHA-256 against the audited image. It refuses invalid or
missing final pages and will not replace an existing archive without --overwrite.
Source/donor/config/report paths cannot be archive targets.

Only page PNGs enter this archive. Keep prompts, sources, handwriting references,
job records and credentials outside it. If final pages change, rerun content,
visual and pixel checks and regenerate the archive. Pixel-valid changes inside
allowed regions may still contain wrong answers: do not describe pack success as
content approval or model quality validation.
