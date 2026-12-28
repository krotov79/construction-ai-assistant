"""CLI for the public synthetic Aurora ingestion pipeline."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Support direct execution without installing the package in editable mode.
sys.path.insert(0, str(ROOT / "src"))

from construction_ai.ingestion.pipeline import ingest_aurora, summarize, write_jsonl


def main() -> None:
    dataset = ROOT / "data" / "sample" / "project_aurora"
    output = ROOT / "data" / "indexes" / "aurora" / "extracted_documents.jsonl"
    if dataset.resolve() != dataset or output.resolve() != output:
        raise ValueError("Dataset/output path must not be redirected")
    documents = ingest_aurora(dataset)
    write_jsonl(documents, output)
    print(json.dumps(summarize(documents), indent=2))
    print(f"Saved: {output.relative_to(ROOT)}")
    print("AURORA INGESTION: PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"AURORA INGESTION: FAIL - {exc}", file=sys.stderr)
        sys.exit(1)
