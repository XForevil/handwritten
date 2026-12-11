"""Exercise real CLI/report paths on disposable geometry fixtures."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image, ImageDraw


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "page_tools.py"


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.job_dir = self.root / "job"
        self.job_dir.mkdir()
        Image.new("RGB", (120, 160), "white").save(self.job_dir / "source.png")
        donor = Image.new("RGB", (50, 24), "white")
        ImageDraw.Draw(donor).line((8, 10, 42, 14), fill="black", width=3)
        donor.save(self.job_dir / "donor.png")
        self.config = self.job_dir / "placement.json"
        self.config.write_text(json.dumps({
            "schema_version": 1,
            "pages": [{
                "id": "page-001", "original": "source.png", "output": "output/final.png",
                "blocks": [{"id": "a1", "donor": "donor.png", "target": [.1, .3, .9, .6]}],
            }],
        }), encoding="utf-8")

    def invoke(self, command, *arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), command, str(self.config), *map(str, arguments)],
            cwd=self.root, capture_output=True, text=True, encoding="utf-8",
        )

    def assert_success(self, process):
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertTrue(json.loads(process.stdout)["ok"])

    def test_compose_audit_pack_and_reports_use_documented_path_bases(self):
        self.assert_success(self.invoke("compose", "--report", "qa/compose.json"))
        self.assert_success(self.invoke("audit", "--report", "qa/audit.json"))
        self.assert_success(self.invoke("pack", "completed.zip", "--report", "qa/pack.json"))
        self.assertTrue((self.job_dir / "output/final.png").is_file())
        self.assertFalse((self.root / "output/final.png").exists())
        for name in ("compose", "audit", "pack"):
            report = json.loads((self.root / f"qa/{name}.json").read_text(encoding="utf-8"))
            self.assertTrue(report["ok"])
        with zipfile.ZipFile(self.root / "completed.zip") as archive:
            self.assertEqual(archive.namelist(), ["page-001.png"])
            self.assertEqual(
                archive.read("page-001.png"), (self.job_dir / "output/final.png").read_bytes()
            )

    def test_audit_missing_final_exits_nonzero_with_structured_report(self):
        process = self.invoke("audit", "--report", "qa/missing.json")
        self.assertEqual(process.returncode, 2)
        report = json.loads(process.stdout)
        self.assertFalse(report["ok"])
        self.assertFalse(report["pages"][0]["ok"])
        self.assertFalse(json.loads((self.root / "qa/missing.json").read_text())["ok"])

    def test_report_cannot_overwrite_source_donor_config_or_final(self):
        for filename in ("source.png", "donor.png", "placement.json", "output/final.png"):
            with self.subTest(filename=filename):
                path = self.job_dir / filename
                before = path.read_bytes() if path.exists() else None
                process = self.invoke("compose", "--report", path, "--overwrite")
                self.assertEqual(process.returncode, 2)
                self.assertFalse(json.loads(process.stderr)["ok"])
                self.assertEqual(path.read_bytes() if path.exists() else None, before)
                self.assertFalse((self.job_dir / "output/final.png").exists())

    def test_overwrite_audit_report_requires_explicit_flag(self):
        self.assert_success(self.invoke("compose"))
        source = self.job_dir / "source.png"
        original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        self.assert_success(self.invoke("audit", "--report", "qa/audit.json"))
        process = self.invoke("audit", "--report", "qa/audit.json")
        self.assertEqual(process.returncode, 2)
        self.assert_success(self.invoke("audit", "--report", "qa/audit.json", "--overwrite"))
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), original_hash)

    def test_pack_report_must_be_distinct_from_archive(self):
        self.assert_success(self.invoke("compose"))
        process = self.invoke("pack", "completed.zip", "--report", "completed.zip")
        self.assertEqual(process.returncode, 2)
        self.assertFalse((self.root / "completed.zip").exists())


if __name__ == "__main__":
    unittest.main()
