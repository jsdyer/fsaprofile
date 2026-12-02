import copy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect
import evidence


class CRACollection(unittest.TestCase):
    def test_real_edition_units_suppression_rows_and_sources(self):
        items = {e["reference_tax_year"]: e for e in collect.load()["editions"]}
        later, earlier = items[2024], items[2023]
        find = lambda item, code: [r for r in item["rows"] if r[0] == code]
        # Verify this published revision's concrete figures; a revised CRA CSV gets a new hash.
        if later["csv_sha256"] == "af8c96484ee88873ea8e8d204fe8b2a01859f2329f590730e02c26bc7a4c7f21":
            self.assertEqual(find(later, "B2Y")[0][2:4], [1350, 10353])
            self.assertEqual(find(later, "V3A")[0][2:4], [5220, 37139])
            self.assertEqual(find(later, "B2E")[0][2:4], [None, None])
        if earlier["csv_sha256"] == "036ff28133c39d83f25aa19cf6b7933fcc0abe450a66ca6e1ccb8c94b2b9cf19":
            self.assertEqual(find(earlier, "B2Y")[0][2:4], [1290, 9648])
            self.assertEqual(find(earlier, "V3A")[0][2:4], [4960, 35085])
            self.assertEqual([r[1] for r in find(earlier, "R8A")], ["Manitoba", "Saskatchewan"])
        for item in items.values():
            self.assertEqual({r[1] for r in item["rows"]}, collect.PROVINCES)
            self.assertEqual(len({tuple(r[:2]) for r in item["rows"]}), len(item["rows"]))
            self.assertEqual(len(item["csv_sha256"]), 64)
            self.assertTrue(item["pdf"].endswith(".pdf"))

    def test_future_editions_discover_and_validate_years(self):
        url = "https://www.canada.ca/index.html"
        links = '<a href="./2025">2026-2027 (2025 tax year)</a><a href="./2022">ARCHIVED - 2023-2024 (2022 tax year)</a>'
        self.assertEqual(collect.editions(url, links, 2023)[2025]["benefit_year"], "2026–2027")
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            collect.editions(url, links.replace("2025 tax", "2024 tax"), 2023)
        with self.assertRaisesRegex(ValueError, "geography"):
            collect.parse_records(b"CMA/CA,FSA,Total\n")

    def test_official_note_must_confirm_zero_policy(self):
        with patch.object(collect.subprocess, "run") as run:
            run.return_value.stdout = b"Notes: Counts are rounded to the nearest ten. Amounts in thousands."
            with self.assertRaisesRegex(ValueError, "confidentiality"):
                collect.verify_notes(b"PDF")

    def test_failed_refresh_preserves_previous_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ["config", "snapshots"]:
                shutil.copytree(ROOT / name, root / name)
            original = (root / collect.SNAPSHOT).read_bytes()
            with patch.object(
                collect.portal, "catalogue", side_effect=OSError("mirror offline")
            ), patch.object(collect, "fetch", return_value=b'<a href="2024">2025-2026 (2024 tax year)</a>'):
                with self.assertRaisesRegex(ValueError, "one national"):
                    collect.collect(root)
            self.assertEqual((root / collect.SNAPSHOT).read_bytes(), original)

    def test_worked_example_and_small_status_come_from_same_snapshot(self):
        snapshot = collect.load()
        section = evidence.worked(snapshot)
        self.assertIn("2024–2025", section)
        adjusted = copy.deepcopy(snapshot)
        latest = next(e for e in adjusted["editions"] if e["reference_tax_year"] == 2024)
        next(r for r in latest["rows"] if r[0] == "B2Y")[3] = None
        self.assertIn("Zero or suppressed", evidence.worked(adjusted))
        self.assertNotIn("For B2Y in 2025–2026, the source gives", evidence.worked(adjusted))

    def test_mirror_requires_declared_total_and_uses_source_column_order(self):
        fields = [{"id": "_id"}, {"id": "FSA"}, {"id": "Number"}]
        row = {"_id": 1, "Number": 10, "FSA": "B2Y"}
        with patch.object(
            collect.portal, "response", side_effect=[{"fields": fields, "records": [row], "total": 1}]
        ):
            self.assertEqual(
                collect.portal.mirrored_csv(None, "id").decode().splitlines(), ["FSA,Number", "B2Y,10"]
            )
        with patch.object(
            collect.portal, "response", side_effect=[{"fields": fields, "records": [], "total": 1}]
        ):
            with self.assertRaisesRegex(ValueError, "declared row count"):
                collect.portal.mirrored_csv(None, "id")
