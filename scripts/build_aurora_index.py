"""Build a local, exact FAISS index from the verified public Aurora chunks."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from construction_ai.ingestion.chunking import build_chunks, read_jsonl
from construction_ai.retrieval.embeddings import MODEL_ID, encode_chunks, load_model
from construction_ai.retrieval.vector_index import (
    build_index, load_verified_index, save_index, sha256_file, verify_index,
)


def main(offline: bool = False) -> None:
    dataset = ROOT / "data/sample/project_aurora"
    generated = ROOT / "data/indexes/aurora"
    extracted = generated / "extracted_documents.jsonl"
    chunks_path = generated / "chunks.jsonl"
    index_path = generated / "aurora.faiss"
    manifest_path = generated / "index_manifest.json"

    paths = (dataset, generated, extracted, chunks_path, index_path, manifest_path)
    if any(path.resolve() != path for path in paths):
        raise ValueError("Dataset or generated artifact path must not be redirected")

    start = perf_counter()
    chunk_digest = sha256_file(chunks_path)
    chunks = read_jsonl(chunks_path)
    regenerated = build_chunks(read_jsonl(extracted), dataset)
    if chunks != regenerated or sha256_file(chunks_path) != chunk_digest:
        raise ValueError("Stale or altered chunks. Run ingestion and chunking again.")
    print(f"Validated {len(chunks)} public Aurora chunks.", flush=True)
    print(f"Loading {MODEL_ID} on CPU...", flush=True)

    model = load_model(offline=offline)
    vectors, lengths, limit = encode_chunks(model, chunks)
    print(f"Tokenizer check: {max(lengths)}/{limit} maximum tokens, no truncation.")
    index = build_index(vectors)
    packages = {name: version(name) for name in
                ("numpy", "torch", "sentence-transformers", "transformers", "faiss-cpu")}
    metadata = save_index(index, chunks, chunks_path, index_path, manifest_path,
                          lengths, limit, packages, chunk_digest)
    restored, _ = load_verified_index(index_path, manifest_path, chunks_path, chunks)
    verify_index(restored, vectors)
    print(json.dumps({
        "embedding_model": metadata["embedding_model"],
        "index_type": metadata["index_type"],
        "vectors": metadata["vector_count"],
        "dimension": metadata["dimension"],
        "max_tokens": metadata["max_tokens"],
        "token_limit": metadata["token_limit"],
        "oversized_chunks": 0,
        "index_size_bytes": index_path.stat().st_size,
        "elapsed_seconds": round(perf_counter() - start, 2),
    }, indent=2))
    print(f"Saved: {index_path.relative_to(ROOT)}")
    print(f"Saved: {manifest_path.relative_to(ROOT)}")
    print("AURORA FAISS INDEX: PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true",
                        help="Require the pinned model to already be cached")
    args = parser.parse_args()
    try:
        main(offline=args.offline)
    except Exception as exc:
        print(f"AURORA FAISS INDEX: FAIL - {exc}", file=sys.stderr)
        sys.exit(1)
