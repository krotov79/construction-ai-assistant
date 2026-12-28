"""Integration and boundary tests using only synthetic project data."""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile

from construction_ai.ingestion.loaders import load_document, normalize_text
from construction_ai.ingestion.pipeline import (
    MANIFEST_FIELDS, ingest_aurora, summarize, write_jsonl,
)

DATASET = Path(__file__).resolve().parents[1] / "data/sample/project_aurora"


class TestAuroraIngestion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = ingest_aurora(DATASET)
        cls.by_version = {d["version_id"]: d for d in cls.documents}

    def test_manifest_inventory(self):
        result = summarize(self.documents)
        self.assertEqual(result["document_versions"], 14)
        self.assertEqual(result["logical_documents"], 13)
        self.assertEqual(result["formats"], {".docx": 6, ".pdf": 6, ".xlsx": 2})
        ids = [u["unit_id"] for d in self.documents for u in d["units"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(d["data_classification"] == "public_synthetic" for d in self.documents))

    def test_drawing_revisions_and_page_citations(self):
        old = self.by_version["AUR-M-301@Rev.01"]
        new = self.by_version["AUR-M-301@Rev.02"]
        self.assertEqual(old["metadata"]["DocumentStatus"], "Superseded")
        self.assertEqual(new["metadata"]["DocumentStatus"], "Current")
        old_text = " ".join(old["units"][0]["text"].split())
        new_text = " ".join(new["units"][0]["text"].split())
        self.assertIn("AHU maintenance access 450 mm 600 mm", old_text)
        self.assertIn("AHU maintenance access 600 mm 600 mm", new_text)
        self.assertEqual(new["units"][0]["locator"], "page 1")

    def test_word_table_quantities(self):
        for key, expected in [("AUR-DR-021@Rev.01", "8 | 5 | 3"),
                              ("AUR-DR-022@Rev.01", "6 | 6 | 0")]:
            tables = [u for u in self.by_version[key]["units"] if u["kind"] == "word_table"]
            self.assertTrue(any("Planned | Installed | Shortfall" in t["text"]
                                and expected in t["text"] for t in tables))
            self.assertTrue(all(u["locator"].startswith("table ") for u in tables))

    def test_excel_row_and_formula_provenance(self):
        schedule = self.by_version["AUR-SCH-001"]["units"]
        total = next(u for u in schedule if u["key"] == "sheet-1-row-16")
        self.assertIn("Baseline Schedule", total["locator"])
        self.assertIn("F16: formula =SUM(F11:F12) [cached value: 14]", total["text"])
        register = self.by_version["AUR-RFI-REG"]["units"]
        closure = next(u for u in register if u["key"] == "sheet-1-row-10")
        self.assertIn("F10: 2026-06-08", closure["text"])
        self.assertIn("G10: Closed", closure["text"])

    def test_jsonl_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "extracted.jsonl"
            write_jsonl(self.documents, output)
            with output.open(encoding="utf-8") as file:
                recovered = [json.loads(line) for line in file]
            self.assertEqual(recovered, self.documents)
            previous = output.read_bytes()
            write_jsonl(self.documents, output)
            self.assertEqual(output.read_bytes(), previous)

    def test_normalization_keeps_units_and_line_boundaries(self):
        self.assertEqual(normalize_text(" 600 mm  \r\n250 mm\r\n"), "600 mm\n250 mm")

    def test_unsupported_format(self):
        with self.assertRaisesRegex(ValueError, "Unsupported format"):
            load_document(Path("drawing.dwg"))

    def prepare_small_dataset(self, root):
        row = self.documents[0]["metadata"].copy()
        destination = root / row["RelativePath"]
        destination.parent.mkdir(parents=True)
        copyfile(DATASET / row["RelativePath"], destination)
        return row

    def write_manifest(self, root, rows):
        with (root / "dataset_manifest.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    def test_unlisted_files_are_not_ingested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = self.prepare_small_dataset(root)
            self.write_manifest(root, [row])
            (root / "unlisted.pdf").write_text("Not a real PDF", encoding="utf-8")
            self.assertEqual(len(ingest_aurora(root)), 1)

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = self.prepare_small_dataset(root)
            row["RelativePath"] = "../private/confidential.pdf"
            self.write_manifest(root, [row])
            with self.assertRaisesRegex(ValueError, "Unsafe relative path"):
                ingest_aurora(root)

    def test_duplicate_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = self.prepare_small_dataset(root)
            self.write_manifest(root, [row, row])
            with self.assertRaisesRegex(ValueError, "Duplicate document version"):
                ingest_aurora(root)


if __name__ == "__main__":
    unittest.main()
