"""Build deterministic, source-aware chunks for the synthetic Aurora corpus."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from construction_ai.ingestion.chunking import build_chunks, read_jsonl, summarize_chunks
from construction_ai.ingestion.pipeline import write_jsonl


def main() -> None:
    dataset = ROOT / "data/sample/project_aurora"
    generated = ROOT / "data/indexes/aurora"
    extracted = generated / "extracted_documents.jsonl"
    output = generated / "chunks.jsonl"
    if any(path.resolve() != path for path in (dataset, extracted, output)):
        raise ValueError("Dataset or generated artifact path must not be redirected")
    documents = read_jsonl(extracted)
    chunks = build_chunks(documents, dataset)
    write_jsonl(chunks, output)
    print(json.dumps(summarize_chunks(chunks), indent=2))
    print(f"Saved: {output.relative_to(ROOT)}")
    print("AURORA CHUNKING: PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"AURORA CHUNKING: FAIL - {exc}", file=sys.stderr)
        sys.exit(1)
