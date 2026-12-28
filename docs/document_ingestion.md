# Project Aurora — document ingestion

## Purpose

The ingestion layer converts the 14 approved synthetic project documents into
source-aware, normalized text suitable for the next phase of RAG.

Run from the repository root with the existing virtual environment active:

```powershell
python -m pip install -r requirements-data.txt
python scripts/validate_aurora_dataset.py
python scripts/ingest_aurora.py
pytest -v
```

The validator is the dataset-specific quality gate. The ingestion script
subsequently reads the manifest, extracts all listed files, and writes:

`data/indexes/aurora/extracted_documents.jsonl`

The file contains one JSON record per document version, with original manifest
metadata, a version identifier, a synthetic corpus label and a list of source
units. Output is UTF-8, deterministic and replaced atomically on success.
It is a generated local artifact; `data/indexes/` is already Git-ignored.

## Evidence preservation

| Format | Evidence unit | Locator |
|---|---|---|
| PDF | Extractable page text | Page number |
| DOCX | Body paragraph or complete table | Paragraph/table sequence number |
| XLSX | Nonempty row in a visible worksheet | Sheet name, row number, cell addresses |

For example, the schedule total is preserved with the formula and its
previously saved cached value, not a new calculation. The RFI register retains
its original date and status cells. Both M-301 revisions are retained as
distinct versions; the metadata, not the extraction function, identifies
the superseded revision. Blank revision remains blank.

The 14 document versions yield 109 source units with the tested sample and
library versions (7 PDF pages, 63 Word paragraphs, 16 Word tables and 23 Excel
rows). Actual parsing counts can vary if the underlying sample changes.

## Privacy boundary

Only files in the public Aurora manifest are read by the CLI. No recursive
archive ingestion, private EC Harris source access, cloud model call or
Slack transmission is performed. Paths escaping the public dataset root
and duplicate versions or paths are rejected. The CSV manifest is metadata,
not a source of independent engineering evidence.

## Limitations and next steps

PDF extraction reads embedded text, not images or CAD geometry; no OCR.
Word extraction is limited to main-body paragraphs and tables (no pagination,
headers, footers or embedded objects). Workbook extraction uses visible
worksheets and does not recalculate formulas or interpret charts, hidden
data or advanced spreadsheet structures. Cached formula results may be stale or absent; they are labeled as cached
values (or unavailable), not fresh calculations. The earlier dataset validation checks the
approved sample total. Header rows and data rows are preserved separately
at extraction time; chunking must retain their associations.

The source units are NOT yet embedding chunks. Next: format-aware chunking,
relationship-aware metadata and quality tests; then local embeddings and FAISS.
