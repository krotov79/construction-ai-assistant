"""Tests for traceable, version-aware chunks from the public Aurora documents."""

import copy
import tempfile
import unittest
from pathlib import Path

from construction_ai.ingestion.chunking import (
    build_chunks, chunk_document, read_relationships, summarize_chunks,
)
from construction_ai.ingestion.pipeline import ingest_aurora, write_jsonl

DATASET = Path(__file__).resolve().parents[1] / "data/sample/project_aurora"


class TestAuroraChunking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = ingest_aurora(DATASET)
        cls.chunks = build_chunks(cls.documents, DATASET)

    def for_version(self, key):
        return [c for c in self.chunks if c["version_id"] == key]

    def test_inventory_and_unique_ids(self):
        stats = summarize_chunks(self.chunks)
        self.assertEqual(stats["document_versions"], 14)
        self.assertEqual(stats["unique_source_units_covered"], 109)
        self.assertEqual(len({c["chunk_id"] for c in self.chunks}), len(self.chunks))
        self.assertEqual(stats["over_target_chunks"], 0)

    def test_all_evidence_text_retained(self):
        for document in self.documents:
            chunks = self.for_version(document["version_id"])
            for unit in document["units"]:
                matching = [c["text"] for c in chunks if any(
                    r["unit_id"] == unit["unit_id"] for r in c["source_refs"]
                )]
                self.assertTrue(matching, unit["unit_id"])
                if unit["kind"] == "pdf_page":
                    self.assertEqual(" ".join(" ".join(matching).split()),
                                     " ".join(unit["text"].split()))
                else:
                    self.assertTrue(any(unit["text"] in text for text in matching),
                                    unit["unit_id"])

    def test_pdf_requirement_and_citation(self):
        chunks = self.for_version("AUR-SPEC-M-001@Rev.01")
        requirement = next(c for c in chunks if "4. Project-specific" in c["text"])
        text = " ".join(requirement["text"].split())
        self.assertIn("600 mm", text)
        self.assertIn("250 mm", text)
        self.assertEqual(requirement["source_refs"][0]["locator"], "page 1")

    def test_document_revisions_never_mix(self):
        old = self.for_version("AUR-M-301@Rev.01")
        new = self.for_version("AUR-M-301@Rev.02")
        self.assertTrue(all(c["metadata"]["DocumentStatus"] == "Superseded" for c in old))
        self.assertTrue(all(c["metadata"]["DocumentStatus"] == "Current" for c in new))
        self.assertTrue(any("450 mm\n600 mm" in c["text"] for c in old))
        self.assertTrue(any("600 mm\n600 mm" in c["text"] for c in new))
        self.assertTrue(any(
            e["RelationshipType"] == "supersedes"
            and e["TargetVersionID"] == "AUR-M-301@Rev.01"
            and e["direction"] == "outgoing"
            for e in new[0]["relationships"]
        ))
        self.assertTrue(any(e["RelationshipType"] == "supersedes"
                            and e["direction"] == "incoming"
                            for e in old[0]["relationships"]))

    def test_word_table_keeps_header_and_quantities(self):
        table = next(c for c in self.for_version("AUR-DR-021@Rev.01")
                     if "Planned | Installed | Shortfall" in c["text"])
        self.assertIn("Ductwork sections | sections | 8 | 5 | 3", table["text"])
        self.assertIn("2. Installation progress", table["text"])
        self.assertIn("table 3", [r["locator"] for r in table["source_refs"]])

    def test_excel_row_repeats_header(self):
        chunk = next(c for c in self.for_version("AUR-RFI-REG") if "G10: Closed" in c["text"])
        self.assertIn("G9: Status", chunk["text"])
        self.assertIn("F10: 2026-06-08", chunk["text"])
        refs = {r["locator"] for r in chunk["source_refs"]}
        self.assertEqual(refs, {"sheet 'RFI Register', row 9", "sheet 'RFI Register', row 10"})

    def test_excel_formula_preserved(self):
        chunk = next(c for c in self.for_version("AUR-SCH-001") if "F16: formula" in c["text"])
        self.assertIn("F9: Planned quantity", chunk["text"])
        self.assertIn("=SUM(F11:F12) [cached value: 14]", chunk["text"])

    def test_deterministic_output(self):
        repeat = build_chunks(self.documents, DATASET)
        self.assertEqual(self.chunks, repeat)
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a.jsonl", Path(tmp) / "b.jsonl"
            write_jsonl(self.chunks, first)
            write_jsonl(repeat, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_private_classification_rejected(self):
        altered = copy.deepcopy(self.documents)
        altered[0]["data_classification"] = "private"
        with self.assertRaisesRegex(ValueError, "Invalid or stale"):
            build_chunks(altered, DATASET)

    def test_stale_manifest_metadata_rejected(self):
        altered = copy.deepcopy(self.documents)
        altered[0]["metadata"]["DocumentStatus"] = "Superseded"
        with self.assertRaisesRegex(ValueError, "Invalid or stale"):
            build_chunks(altered, DATASET)

    def test_unknown_relationship_endpoint_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "relationships.csv"
            path.write_text(
                "SourceVersionID,RelationshipType,TargetVersionID,Description\n"
                "AUR-ONE,references,AUR-NOT-FOUND,Missing target\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Unknown relationship endpoint"):
                read_relationships(path, {"AUR-ONE"})

    def test_oversize_table_kept_whole(self):
        doc = next(d for d in self.documents if d["version_id"] == "AUR-DR-021@Rev.01")
        chunks = list(chunk_document(doc, [], target_words=10))
        table = next(c for c in chunks if "Ductwork sections | sections | 8 | 5 | 3" in c["text"])
        self.assertTrue(table["over_target"])
        self.assertIn("Planned | Installed | Shortfall", table["text"])


if __name__ == "__main__":
    unittest.main()
