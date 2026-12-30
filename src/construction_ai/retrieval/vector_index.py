"""Exact FAISS cosine search and verified row-to-chunk mapping."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .embeddings import DIMENSION, MODEL_ID, MODEL_REVISION, QUERY_PREFIX


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_index(vectors: np.ndarray):
    import faiss

    if vectors.ndim != 2 or vectors.shape[0] == 0 or vectors.shape[1] != DIMENSION:
        raise ValueError("Invalid vector matrix shape")
    if vectors.dtype != np.float32 or not np.isfinite(vectors).all():
        raise ValueError("Expected finite float32 vectors")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5):
        raise ValueError("Expected unit-normalized vectors")
    index = faiss.IndexFlatIP(DIMENSION)
    index.add(np.ascontiguousarray(vectors))
    verify_index(index, vectors)
    return index


def verify_index(index, vectors: np.ndarray) -> None:
    """Check storage and exact self-similarity, not semantic answer quality."""
    if index.ntotal != len(vectors) or index.d != DIMENSION:
        raise ValueError("FAISS count or dimension mismatch")
    restored = index.reconstruct_n(0, index.ntotal)
    if not np.allclose(restored, vectors, atol=1e-6):
        raise ValueError("FAISS row ordering or stored vectors mismatch")
    scores, rows = index.search(vectors, 1)
    if np.any(rows < 0) or not np.allclose(scores[:, 0], 1.0, atol=1e-5):
        raise ValueError("FAISS self-similarity smoke test failed")


def save_index(index, chunks: list[dict], chunks_path: Path, index_path: Path,
               manifest_path: Path, lengths: list[int], token_limit: int,
               package_versions: dict[str, str], expected_chunks_sha256: str) -> dict:
    """Write index and sidecar. Hash bindings make partial updates detectable."""
    import faiss

    ids = [chunk["chunk_id"] for chunk in chunks]
    if (index.ntotal != len(ids) or len(set(ids)) != len(ids)
            or len(lengths) != len(ids) or not lengths):
        raise ValueError("Chunk/index/token count mismatch")
    if sha256_file(chunks_path) != expected_chunks_sha256:
        raise ValueError("Chunks changed during index build")
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_temp = meta_temp = None
    try:
        with NamedTemporaryFile(dir=index_path.parent, delete=False) as file:
            index_temp = Path(file.name)
        faiss.write_index(index, str(index_temp))
        manifest = {
            "schema_version": 1,
            "corpus_id": "project_aurora",
            "data_classification": "public_synthetic",
            "embedding_model": MODEL_ID,
            "model_revision": MODEL_REVISION,
            "query_prefix": QUERY_PREFIX,
            "dimension": DIMENSION,
            "index_type": "IndexFlatIP",
            "similarity": "cosine",
            "normalized": True,
            "vector_count": len(ids),
            "token_limit": token_limit,
            "min_tokens": min(lengths),
            "max_tokens": max(lengths),
            "oversized_chunks": 0,
            "chunks_sha256": expected_chunks_sha256,
            "index_sha256": sha256_file(index_temp),
            "chunk_ids": ids,
            "token_lengths": dict(zip(ids, lengths)),
            "package_versions": package_versions,
        }
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=manifest_path.parent, delete=False) as file:
            meta_temp = Path(file.name)
            json.dump(manifest, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(index_temp, index_path)
        os.replace(meta_temp, manifest_path)
        return manifest
    finally:
        for path in (index_temp, meta_temp):
            if path is not None:
                path.unlink(missing_ok=True)


def load_verified_index(index_path: Path, manifest_path: Path, chunks_path: Path,
                        chunks: list[dict]):
    """Load only the locally generated, trusted index after checking file bindings."""
    import faiss

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = {
        "schema_version": 1, "corpus_id": "project_aurora",
        "data_classification": "public_synthetic", "embedding_model": MODEL_ID,
        "model_revision": MODEL_REVISION, "dimension": DIMENSION,
        "index_type": "IndexFlatIP", "similarity": "cosine", "normalized": True,
        "query_prefix": QUERY_PREFIX, "vector_count": len(chunks),
        "chunks_sha256": sha256_file(chunks_path),
        "index_sha256": sha256_file(index_path),
        "chunk_ids": [chunk["chunk_id"] for chunk in chunks],
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError(f"Index manifest mismatch: {key}. Rebuild the index.")
    index = faiss.read_index(str(index_path))
    if (not isinstance(index, faiss.IndexFlatIP) or index.d != DIMENSION
            or index.ntotal != len(chunks)):
        raise ValueError("Unexpected loaded FAISS index")
    return index, manifest
