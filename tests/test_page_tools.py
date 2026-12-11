"""Pixel and archive contract tests using generated geometry, never user images.

Run from the skill root with: python -B -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from page_tools import audit_job, compose_job, pack_job


class PageToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "job.json"
        self.original("original.png")
        self.donor("ink.png")
        self.job = {
            "schema_version": 1,
            "pages": [{
                "id": "page-001", "original": "original.png",
                "output": "out/p001.png",
                "blocks": [{"id": "answer-1", "donor": "ink.png",
                            "target": [0.1, 0.4, 0.9, 0.9]}],
            }],
        }

    @property
    def page(self):
        return self.job["pages"][0]

    @property
    def block(self):
        return self.page["blocks"][0]

    @property
    def output(self):
        return self.root / self.page["output"]

    def original(self, name, size=(200, 160)):
        im = Image.new("RGB", size, "white")
        draw = ImageDraw.Draw(im)
        draw.line((8, 10, size[0] - 9, 10), fill=(20, 30, 70), width=2)
        draw.rectangle((10, 18, 13, 21), fill=(255, 180, 180))
        im.save(self.root / name)

    def donor(self, name, transparent=False, color=(0, 0, 0)):
        im = Image.new("RGBA" if transparent else "RGB", (40, 24),
                       (255, 255, 255, 0) if transparent else "white")
        draw = ImageDraw.Draw(im)
        fill = (*color, 255) if transparent else color
        draw.line((6, 7, 31, 7), fill=fill, width=3)
        draw.line((12, 7, 12, 17), fill=fill, width=3)
        draw.ellipse((25, 14, 29, 18), fill=fill)
        im.save(self.root / name)

    def write_config(self):
        self.config.write_text(json.dumps(self.job), encoding="utf-8")
        return self.config

    def compose(self, overwrite=False):
        return compose_job(self.write_config(), overwrite=overwrite)

    def audit(self):
        return audit_job(self.config)

    def load(self, path):
        with Image.open(path) as im:
            return ImageOps.exif_transpose(im).convert("RGB")

    def changed_pixels(self, before, after):
        return {(x, y) for y in range(before.height) for x in range(before.width)
                if before.getpixel((x, y)) != after.getpixel((x, y))}

    def assert_rejected(self):
        with self.assertRaises((ValueError, OSError)):
            self.compose()

    def solid_block(self):
        Image.new("RGB", (20, 20), "black").save(self.root / "solid.png")
        self.block.update(donor="solid.png", target=[0.25, 0.25, 0.75, 0.75])

    def mask(self, name, size=(200, 160), fill=255, rectangle=None):
        im = Image.new("L", size, fill)
        if rectangle:
            ImageDraw.Draw(im).rectangle(rectangle[0], fill=rectangle[1])
        im.save(self.root / name)

    def test_multi_resolution_and_aspect_preserve_original_outside_targets(self):
        for index, size in enumerate(((200, 160), (320, 100), (93, 257)), 1):
            self.original(f"original-{index}.png", size)
        self.job["pages"] = [dict(
            id=f"page-{index}", original=f"original-{index}.png",
            output=f"out/page-{index}.png", blocks=[dict(
                id="geometry", donor="ink.png", target=[0.12, 0.4, 0.88, 0.9],
                scale=0.75, align="center", valign="middle")])
            for index in range(1, 4)]
        report = self.compose()
        self.assertTrue(report["ok"])
        self.assertEqual(len(report["pages"]), 3)
        for page in self.job["pages"]:
            before = self.load(self.root / page["original"])
            after = self.load(self.root / page["output"])
            self.assertEqual(after.size, before.size)
            changes = self.changed_pixels(before, after)
            self.assertTrue(changes)
            for x, y in changes:
                self.assertGreaterEqual(x, int(before.width * 0.12))
                self.assertLess(x, before.width * 0.88 + 1)
                self.assertGreaterEqual(y, int(before.height * 0.4))
                self.assertLess(y, before.height * 0.9 + 1)
        self.assertTrue(self.audit()["ok"])

    def test_white_background_produces_default_ink_without_a_paper_rectangle(self):
        self.compose()
        before, after = self.load(self.root / "original.png"), self.load(self.output)
        changes = self.changed_pixels(before, after)
        self.assertIn((25, 25, 28), {after.getpixel(p) for p in changes})
        self.assertEqual(after.getpixel((190, 150)), (255, 255, 255))
        self.assertEqual(before.getpixel((10, 10)), after.getpixel((10, 10)))

    def test_transparent_donor_preserves_opaque_rgb(self):
        self.donor("colored.png", transparent=True, color=(18, 90, 180))
        self.block.update(donor="colored.png", background="transparent")
        self.compose()
        colors = set(self.load(self.output).getdata())
        self.assertIn((18, 90, 180), colors)
        self.assertTrue(self.audit()["ok"])

    def test_explicit_ink_color_recolors_transparent_and_white_donors(self):
        for transparent in (False, True):
            with self.subTest(transparent=transparent):
                self.donor("colored.png", transparent=transparent, color=(0, 0, 0))
                self.block.update(donor="colored.png", ink_color=[37, 75, 151],
                                  background="transparent" if transparent else "white")
                self.compose(overwrite=transparent)
                self.assertIn((37, 75, 151), set(self.load(self.output).getdata()))

    def test_transparent_mode_requires_actual_transparency(self):
        Image.new("RGBA", (20, 20), (0, 0, 0, 255)).save(self.root / "opaque.png")
        self.block.update(donor="opaque.png", background="transparent")
        self.assert_rejected()

    def test_exif_orientation_is_normalized_before_placement_and_audit(self):
        im = Image.new("RGB", (120, 80), "white")
        ImageDraw.Draw(im).rectangle((3, 3, 16, 8), fill="black")
        exif = Image.Exif()
        exif[274] = 6
        im.save(self.root / "rotated.jpg", exif=exif)
        self.page["original"] = "rotated.jpg"
        self.compose()
        before, after = self.load(self.root / "rotated.jpg"), self.load(self.output)
        self.assertEqual(after.size, (80, 120))
        self.assertTrue(self.changed_pixels(before, after))
        self.assertEqual(before.crop((0, 0, 80, 40)).tobytes(),
                         after.crop((0, 0, 80, 40)).tobytes())
        self.assertTrue(self.audit()["ok"])

    def test_foreground_protection_detects_dark_and_pale_colored_marks(self):
        self.solid_block()
        for color in ((30, 30, 30), (255, 199, 199), (170, 255, 255)):
            with self.subTest(color=color):
                im = self.load(self.root / "original.png")
                im.putpixel((70, 60), color)
                im.save(self.root / "original.png")
                self.assert_rejected()
                self.assertFalse(self.output.exists())

    def test_explicit_protect_box_still_applies_when_foreground_disabled(self):
        self.solid_block()
        self.page.update(protect_foreground=False,
                         protect_boxes=[[0.3, 0.3, 0.4, 0.4]])
        self.assert_rejected()

    def test_allowed_and_protected_masks_reject_real_ink_collisions(self):
        self.solid_block()
        for kind in ("allowed_mask", "protect_mask"):
            with self.subTest(kind=kind):
                self.page.pop("allowed_mask", None)
                self.page.pop("protect_mask", None)
                self.mask("mask.png", fill=255 if kind == "allowed_mask" else 0,
                          rectangle=((65, 55, 75, 65), 0 if kind == "allowed_mask" else 255))
                self.page[kind] = "mask.png"
                self.assert_rejected()

    def test_full_allowed_mask_and_distant_protection_allow_composition(self):
        self.mask("allowed.png")
        self.mask("protected.png", fill=0, rectangle=((0, 0, 30, 30), 255))
        self.page.update(allowed_mask="allowed.png", protect_mask="protected.png")
        self.compose()
        self.assertTrue(self.audit()["ok"])

    def test_blocks_cannot_overlap_existing_block_ink(self):
        second = copy.deepcopy(self.block)
        second["id"] = "answer-2"
        self.page["blocks"].append(second)
        self.assert_rejected()

    def test_empty_white_and_fully_transparent_donors_are_rejected(self):
        for transparent in (False, True):
            with self.subTest(transparent=transparent):
                Image.new("RGBA" if transparent else "RGB", (30, 20),
                          (255, 255, 255, 0) if transparent else "white").save(self.root / "empty.png")
                self.block.update(donor="empty.png",
                                  background="transparent" if transparent else "white")
                self.assert_rejected()

    def test_ink_touching_crop_boundary_produces_a_warning(self):
        Image.new("RGB", (20, 20), "black").save(self.root / "edge.png")
        self.block["donor"] = "edge.png"
        report = self.compose()
        self.assertTrue(report["ok"])
        self.assertTrue(report["pages"][0].get("warnings"))

    def test_unknown_keys_are_rejected_at_every_config_level(self):
        baseline = copy.deepcopy(self.job)
        for level in ("job", "page", "block"):
            with self.subTest(level=level):
                self.job = copy.deepcopy(baseline)
                target = self.job if level == "job" else self.page if level == "page" else self.block
                target["typographical_error"] = True
                self.assert_rejected()

    def test_invalid_normalized_rectangles_are_rejected(self):
        for rect in ([0, 0, 1.01, 1], [-0.1, 0, 1, 1], [0.5, 0, 0.5, 1],
                     [0, 0.8, 1, 0.2], [0, 0, 1], [False, 0, 1, 1],
                     [0, 0, float("nan"), 1], [0, 0, float("inf"), 1]):
            with self.subTest(rect=rect):
                self.block["target"] = rect
                self.assert_rejected()

    def test_numeric_and_boolean_fields_are_strictly_validated(self):
        baseline = copy.deepcopy(self.job)
        invalid = [("block", "scale", value) for value in (True, 0, -1, 1.1, "0.5")]
        invalid += [("page", "foreground_threshold", True),
                    ("page", "protection_padding", -1),
                    ("page", "protect_foreground", 1),
                    ("block", "trim", 1), ("block", "ink_color", [0, 256, 0]),
                    ("block", "ink_color", [False, 0, 0]),
                    ("block", "align", "diagonal"), ("block", "valign", "center")]
        for level, key, value in invalid:
            with self.subTest(level=level, key=key, value=value):
                self.job = copy.deepcopy(baseline)
                (self.page if level == "page" else self.block)[key] = value
                self.assert_rejected()

    def test_identifiers_are_safe_ascii_and_unique(self):
        for value in ("../page", "页一", "-page", "", "a" * 81):
            with self.subTest(id=value):
                self.page["id"] = value
                self.assert_rejected()
        self.page["id"] = "page-001"
        self.job["pages"].append(copy.deepcopy(self.page))
        self.job["pages"][1]["output"] = "out/p002.png"
        self.assert_rejected()

    def test_outputs_cannot_overwrite_any_input_or_configuration(self):
        baseline = copy.deepcopy(self.job)
        self.mask("mask.png")
        before = {name: (self.root / name).read_bytes()
                  for name in ("original.png", "ink.png", "mask.png")}
        for name in ("original.png", "ink.png", "mask.png", "job.json"):
            with self.subTest(output=name):
                self.job = copy.deepcopy(baseline)
                self.page.update(output=name, allowed_mask="mask.png")
                with self.assertRaises((ValueError, OSError)):
                    self.compose(overwrite=True)
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content)

    def test_page_outputs_cannot_collide_or_overwrite_another_pages_input(self):
        second = copy.deepcopy(self.page)
        second["id"] = "page-002"
        self.job["pages"].append(second)
        self.assert_rejected()
        second["output"] = "out/p002.png"
        second["original"] = self.page["output"]
        self.assert_rejected()

    def test_output_overwrite_requires_opt_in_and_leaves_inputs_intact(self):
        source_bytes = (self.root / "original.png").read_bytes()
        self.compose()
        first = self.output.read_bytes()
        self.assert_rejected()
        self.assertEqual(self.output.read_bytes(), first)
        self.assertTrue(self.compose(overwrite=True)["ok"])
        self.assertEqual((self.root / "original.png").read_bytes(), source_bytes)

    def test_audit_rejects_change_outside_target_even_with_full_allowed_mask(self):
        self.mask("all.png")
        self.page["allowed_mask"] = "all.png"
        self.compose()
        im = self.load(self.output)
        im.putpixel((190, 145), (0, 0, 0))
        im.save(self.output)
        report = self.audit()
        self.assertFalse(report["ok"])
        self.assertFalse(report["pages"][0]["ok"])
        self.assertTrue(report["pages"][0]["errors"])

    def test_audit_rejects_changes_to_protected_pixels_and_unchanged_page(self):
        # Keep a generous transparent gap: resampling can add faint alpha halos.
        sparse = Image.new("RGBA", (40, 40), (255, 255, 255, 0))
        ImageDraw.Draw(sparse).rectangle((5, 5, 10, 10), fill=(0, 0, 0, 255))
        sparse.save(self.root / "sparse.png")
        self.block.update(donor="sparse.png", background="transparent", trim=False)
        # This protected blank patch remains inside the allowed target.
        self.page["protect_boxes"] = [[0.87, 0.68, 0.89, 0.72]]
        self.compose()
        im = self.load(self.output)
        im.putpixel((175, 111), (0, 0, 0))
        im.save(self.output)
        report = self.audit()
        self.assertFalse(report["ok"])
        self.assertEqual(report["pages"][0]["changed_outside_allowed"], 0)
        self.assertEqual(report["pages"][0]["changed_protected"], 1)
        self.load(self.root / "original.png").save(self.output)
        self.assertFalse(self.audit()["ok"])

    def test_a_visible_block_cannot_hide_another_block_lost_during_downscaling(self):
        tiny = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
        tiny.putpixel((64, 64), (0, 0, 0, 255))
        tiny.save(self.root / "tiny.png")
        self.block["target"] = [0.1, 0.4, 0.5, 0.8]
        self.page["blocks"].append({
            "id": "tiny-detail", "donor": "tiny.png", "background": "transparent",
            "trim": False, "scale": 0.01, "target": [0.6, 0.4, 0.9, 0.8],
        })
        self.assert_rejected()
        self.assertFalse(self.output.exists())

    def test_audit_rejects_wrong_size_and_unreadable_output(self):
        self.compose()
        Image.new("RGB", (199, 160), "white").save(self.output)
        self.assertFalse(self.audit()["ok"])
        self.output.write_bytes(b"not an image")
        self.assertFalse(self.audit()["ok"])

    def test_audit_rechecks_allowed_mask_from_disk(self):
        self.mask("allowed.png")
        self.page["allowed_mask"] = "allowed.png"
        self.compose()
        self.mask("allowed.png", fill=0)
        self.assertFalse(self.audit()["ok"])

    def test_masks_must_match_size_and_contain_only_binary_values(self):
        for size, fill in (((199, 160), 255), ((200, 160), 127)):
            for key in ("allowed_mask", "protect_mask"):
                with self.subTest(size=size, fill=fill, key=key):
                    self.page.pop("allowed_mask", None)
                    self.page.pop("protect_mask", None)
                    self.mask("bad.png", size=size, fill=fill)
                    self.page[key] = "bad.png"
                    self.assert_rejected()

    def test_pack_contains_only_final_page_pngs_with_matching_hashes_and_crc(self):
        second = copy.deepcopy(self.page)
        second.update(id="page-002", output="out/p002.png")
        self.job["pages"].append(second)
        self.compose()
        archive = self.root / "submission.zip"
        report = pack_job(self.config, archive)
        self.assertTrue(report["ok"])
        with zipfile.ZipFile(archive) as packed:
            self.assertEqual(set(packed.namelist()), {"page-001.png", "page-002.png"})
            self.assertIsNone(packed.testzip())
            for page in self.job["pages"]:
                expected = hashlib.sha256((self.root / page["output"]).read_bytes()).digest()
                actual = hashlib.sha256(packed.read(page["id"] + ".png")).digest()
                self.assertEqual(actual, expected)

    def test_pack_refuses_stale_invalid_final_and_preserves_existing_archive(self):
        self.compose()
        archive = self.root / "submission.zip"
        pack_job(self.config, archive)
        previous = archive.read_bytes()
        self.load(self.root / "original.png").save(self.output)
        with self.assertRaises((ValueError, OSError)):
            pack_job(self.config, archive, overwrite=True)
        self.assertEqual(archive.read_bytes(), previous)
        fresh = self.root / "invalid.zip"
        with self.assertRaises((ValueError, OSError)):
            pack_job(self.config, fresh)
        self.assertFalse(fresh.exists())

    def test_pack_overwrite_requires_opt_in(self):
        self.compose()
        archive = self.root / "submission.zip"
        pack_job(self.config, archive)
        previous = archive.read_bytes()
        with self.assertRaises((ValueError, OSError)):
            pack_job(self.config, archive)
        self.assertEqual(archive.read_bytes(), previous)
        self.assertTrue(pack_job(self.config, archive, overwrite=True)["ok"])

    def test_audit_rejects_a_lossless_non_png_renamed_to_png(self):
        self.compose()
        self.load(self.output).save(self.output, format="BMP")
        report = self.audit()
        self.assertFalse(report["ok"])
        self.assertIn("actual lossless PNG", report["pages"][0]["errors"][0])

    def test_one_visible_block_cannot_hide_another_invisible_colored_block(self):
        self.block["target"] = [0.1, 0.4, 0.5, 0.8]
        self.page["blocks"].append({
            "id": "invisible", "donor": "ink.png",
            "target": [0.6, 0.4, 0.9, 0.8], "ink_color": [255, 255, 255],
        })
        self.assert_rejected()
        self.assertFalse(self.output.exists())

    def test_portable_ids_reject_device_names_and_case_only_duplicates(self):
        for reserved in ("NUL", "con", "COM1", "lpt9"):
            with self.subTest(reserved=reserved):
                self.page["id"] = reserved
                self.assert_rejected()
        self.page["id"] = "page-001"
        second = copy.deepcopy(self.page)
        second.update(id="PAGE-001", output="out/p002.png")
        self.job["pages"].append(second)
        self.assert_rejected()
        self.job["pages"].pop()
        duplicate = copy.deepcopy(self.block)
        duplicate["id"] = self.block["id"].upper()
        self.page["blocks"].append(duplicate)
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
