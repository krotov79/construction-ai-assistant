"""CPU-only checks; no real model download is needed for the unit tests."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from construction_ai.retrieval.embeddings import (
    DIMENSION, QUERY_PREFIX, checked_token_lengths, encode_chunks, encode_query,
    normalize_vectors,
)
from construction_ai.retrieval.vector_index import (
    build_index, load_verified_index, save_index, sha256_file, verify_index,
)


class FakeModel:
    """Deterministic test double for the tokenizer/encoder interface only."""

    max_seq_length = 8

    def __init__(self):
        self.calls = []

    def tokenizer(self, texts, **kwargs):
        if kwargs["truncation"]:
            raise AssertionError("Token length check must not truncate")
        return {"input_ids": [list(range(len(text.split()) + 2)) for text in texts]}

    def encode(self, texts, **kwargs):
        self.calls.append(texts)
        result = np.zeros((len(texts), DIMENSION), dtype=np.float32)
        for i in range(len(texts)):
            result[i, i] = 2.0
        return result


class TestEmbeddings(unittest.TestCase):
    def test_token_check_counts_special_tokens(self):
        lengths, limit = checked_token_lengths(FakeModel(), ["one two"], ["c1"])
        self.assertEqual(lengths, [4])
        self.assertEqual(limit, 8)

    def test_oversized_input_rejected_before_encoding(self):
        model = FakeModel()
        with self.assertRaisesRegex(ValueError, "c1: 9"):
            encode_chunks(model, [{"chunk_id": "c1", "embedding_text": "a b c d e f g"}])
        self.assertEqual(model.calls, [])

    def test_encode_documents_without_query_prefix(self):
        model = FakeModel()
        chunks = [{"chunk_id": "c1", "embedding_text": "mechanical specification"},
                  {"chunk_id": "c2", "embedding_text": "RFI closed"}]
        vectors, lengths, limit = encode_chunks(model, chunks)
        self.assertEqual(vectors.shape, (2, DIMENSION))
        self.assertEqual(vectors.dtype, np.float32)
        self.assertEqual(model.calls[0], ["mechanical specification", "RFI closed"])
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), [1, 1])
        self.assertEqual(lengths, [4, 4])
        self.assertEqual(limit, 8)

    def test_query_uses_retrieval_prefix(self):
        model = FakeModel()
        model.max_seq_length = 512
        vector = encode_query(model, "What is the clearance?")
        self.assertEqual(vector.shape, (1, DIMENSION))
        self.assertEqual(model.calls[0][0], QUERY_PREFIX + "What is the clearance?")

    def test_empty_query_rejected(self):
        with self.assertRaisesRegex(ValueError, "Query must not be empty"):
            encode_query(FakeModel(), "  ")

    def test_invalid_vectors_rejected(self):
        for vector in (np.zeros((1, DIMENSION), dtype=np.float32),
                       np.full((1, DIMENSION), np.nan, dtype=np.float32),
                       np.ones((1, DIMENSION + 1), dtype=np.float32)):
            with self.subTest(shape=vector.shape):
                with self.assertRaises(ValueError):
                    normalize_vectors(vector, 1, DIMENSION)


@unittest.skipUnless(importlib.util.find_spec("faiss"), "FAISS is not installed")
class TestFaissIndex(unittest.TestCase):
    def setUp(self):
        self.vectors = np.zeros((3, DIMENSION), dtype=np.float32)
        self.vectors[0, 0] = 1
        self.vectors[1, 1] = 1
        self.vectors[2, :2] = [0.6, 0.8]

    def test_exact_cosine_order(self):
        index = build_index(self.vectors)
        scores, ids = index.search(self.vectors[:1], 3)
        np.testing.assert_array_equal(ids[0], [0, 2, 1])
        np.testing.assert_allclose(scores[0], [1, 0.6, 0], atol=1e-6)

    def test_unnormalized_vectors_rejected(self):
        with self.assertRaisesRegex(ValueError, "unit-normalized"):
            build_index(self.vectors * 2)

    def test_roundtrip_and_stale_index_rejection(self):
        chunks = [{"chunk_id": f"c{i}"} for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "chunks.jsonl"
            source.write_text("\n".join(json.dumps(c) for c in chunks) + "\n",
                              encoding="utf-8")
            path = folder / "aurora.faiss"
            manifest = folder / "index_manifest.json"
            index = build_index(self.vectors)
            save_index(index, chunks, source, path, manifest, [4, 5, 6], 512, {},
                       sha256_file(source))
            restored, meta = load_verified_index(path, manifest, source, chunks)
            verify_index(restored, self.vectors)
            self.assertEqual(meta["chunk_ids"], ["c0", "c1", "c2"])
            # Even identical count with different row order or content is stale.
            with self.assertRaisesRegex(ValueError, "chunk_ids"):
                load_verified_index(path, manifest, source, chunks[::-1])
            source.write_text("changed\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "chunks_sha256"):
                load_verified_index(path, manifest, source, chunks)


if __name__ == "__main__":
    unittest.main()
