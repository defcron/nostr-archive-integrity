"""Run restore rehearsals through the CLI with synthetic exports."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().with_name("archive-check.py")
FIRST = json.dumps({"id": "0" * 64}).encode() + b"\n"
SECOND = json.dumps({"id": "1" * 64}).encode() + b"\n"


class RestoreChecks(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.original = root / "original.ndjson"
        self.candidate = root / "restore.ndjson"
        self.receipt = root / "original.receipt.json"
        self.original.write_bytes(FIRST + SECOND)
        self.check("seal", self.original, 0)

    def check(self, action, archive, status):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), action, str(archive), str(self.receipt)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def test_copy_and_missing_event(self):
        self.candidate.write_bytes(FIRST + SECOND)
        self.check("verify", self.candidate, 0)
        self.candidate.write_bytes(FIRST)
        self.assertIn("MISMATCH", self.check("verify", self.candidate, 1).stderr)

    def test_reordered_events(self):
        self.candidate.write_bytes(SECOND + FIRST)
        self.check("verify", self.candidate, 1)

    def test_invalid_receipt_fields(self):
        original = json.loads(self.receipt.read_text())
        for field, value in (("version", True), ("sha256", "invalid"), ("events", -1)):
            with self.subTest(field=field):
                self.receipt.write_text(json.dumps({**original, field: value}))
                self.check("verify", self.original, 2)

    def test_existing_receipt_is_preserved(self):
        original = self.receipt.read_bytes()
        self.original.write_bytes(FIRST)
        self.check("seal", self.original, 2)
        self.assertEqual(self.receipt.read_bytes(), original)
