"""Local CPU embeddings with explicit token-length validation."""

import numpy as np

MODEL_ID = "BAAI/bge-small-en-v1.5"
MODEL_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
DIMENSION = 384
MODEL_TOKEN_LIMIT = 512
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def load_model(offline: bool = False):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        MODEL_ID, revision=MODEL_REVISION, device="cpu",
        trust_remote_code=False, local_files_only=offline,
        model_kwargs={"use_safetensors": True},
    )
    if model.get_sentence_embedding_dimension() != DIMENSION:
        raise ValueError("Unexpected embedding model dimension")
    return model


def token_lengths(model, texts: list[str]) -> list[int]:
    if not texts or any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Embedding input must contain nonempty text")
    encoded = model.tokenizer(
        texts, add_special_tokens=True, truncation=False,
        padding=False, return_attention_mask=False,
    )
    return [len(tokens) for tokens in encoded["input_ids"]]


def checked_token_lengths(model, texts: list[str], ids: list[str]) -> tuple[list[int], int]:
    if len(texts) != len(ids):
        raise ValueError("Embedding text/ID count mismatch")
    limit = min(int(model.max_seq_length), MODEL_TOKEN_LIMIT)
    if limit <= 0:
        raise ValueError("Invalid model token limit")
    lengths = token_lengths(model, texts)
    oversized = [(key, length) for key, length in zip(ids, lengths) if length > limit]
    if oversized:
        examples = ", ".join(f"{key}: {size}" for key, size in oversized[:5])
        raise ValueError(
            f"{len(oversized)} input(s) exceed {limit} tokens: {examples}. "
            "Rechunk before embedding; silent truncation is not allowed."
        )
    return lengths, limit


def normalize_vectors(vectors, count: int, dimension: int) -> np.ndarray:
    array = np.asarray(vectors, dtype=np.float32)
    if array.shape != (count, dimension) or not np.isfinite(array).all():
        raise ValueError("Unexpected vector shape or non-finite values")
    norms = np.linalg.norm(array, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or np.any(norms <= 0):
        raise ValueError("Zero or invalid embedding norm")
    return np.ascontiguousarray(array / norms, dtype=np.float32)


def encode_chunks(model, chunks: list[dict]) -> tuple[np.ndarray, list[int], int]:
    texts = [chunk["embedding_text"] for chunk in chunks]
    ids = [chunk["chunk_id"] for chunk in chunks]
    lengths, limit = checked_token_lengths(model, texts, ids)
    vectors = model.encode(
        texts, batch_size=16, normalize_embeddings=True,
        convert_to_numpy=True, show_progress_bar=True, prompt="",
    )
    return normalize_vectors(vectors, len(chunks), DIMENSION), lengths, limit


def encode_query(model, query: str) -> np.ndarray:
    """Use the model's retrieval instruction only for queries, never passages."""
    if not query.strip():
        raise ValueError("Query must not be empty")
    texts = [QUERY_PREFIX + query.strip()]
    checked_token_lengths(model, texts, ["query"])
    vectors = model.encode(
        texts, normalize_embeddings=True, convert_to_numpy=True,
        show_progress_bar=False, prompt="",
    )
    return normalize_vectors(vectors, 1, DIMENSION)
