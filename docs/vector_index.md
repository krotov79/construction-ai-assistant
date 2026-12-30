# Project Aurora — local embeddings and FAISS index

## Design

The 65 chunks are converted into dense numerical vectors on the CPU. The
embedding model is BAAI/bge-small-en-v1.5 (384 dimensions, 512 tokens),
pinned to revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a. The model
is MIT-licensed, English-focused and small enough for CPU use. The initial
weights download comes from Hugging Face; document inference is local.
Model card: https://huggingface.co/BAAI/bge-small-en-v1.5

The full `embedding_text` (metadata prefix and source evidence) is tokenized
without truncation, including special tokens. If any input exceeds the
model's effective limit, the build fails before embedding. The original
`text` remains unchanged for citations. For queries, the model's recommended
retrieval instruction is prepended; it is not used for passages.

Normalized float32 vectors are added to FAISS IndexFlatIP. For normalized
vectors the inner product equals cosine similarity. Flat search is exact
and appropriate for this small corpus; no quantization or graph tuning is
required. Scores are similarities, not probabilities or confidence levels.
FAISS reference: https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances

## Run on the Windows laptop

Activate the project virtual environment. Install CPU PyTorch first, then
the remaining dependencies:

```powershell
python -m pip install "torch>=2.6,<3" --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-rag.txt
python -m pip check
python scripts/ingest_aurora.py
python scripts/chunk_aurora.py
python scripts/build_aurora_index.py
pytest -v
```

First model download requires internet connectivity and sufficient disk space.
Subsequent runs can use the exact pinned cached model without networking:

```powershell
python scripts/build_aurora_index.py --offline
```

## Local artifacts

`data/indexes/aurora/aurora.faiss` holds the vectors.
`data/indexes/aurora/index_manifest.json` holds ordered chunk IDs, model
identity/revision, tokenizer diagnostics, package versions and SHA-256 hashes
binding the index to its exact chunk file. Every vector row corresponds to the
chunk with the same position in the ordered list. The manifest is checked on
reload, along with dimensions, vector count and storage integrity.

Rebuild after changing chunk content/order, the model or chunking strategy.
Only read a locally generated, trusted FAISS index. The hashes detect
accidental modification and incomplete writes; they are not cryptographic
authentication against an attacker who can replace both files.

Both artifacts and the original generated chunks are ignored by Git.
No private EC Harris archive files are processed; the index is built only
from the public synthetic corpus. The index-builder reconstructs the expected
chunks from the extracted JSONL and approved metadata before encoding.

## Verified sample build

- 65 vectors with 384 dimensions (for the current 65 chunks).
- Zero oversized inputs.
- Maximum tokenizer length: 221/512 for the current sample.
- Serialized index: 99,885 bytes in the tested FAISS build.
- Unit-length vectors, exact self-similarity and verified save/reload.
- Query-encoding and index tests using synthetic test vectors; these do not
  score semantic retrieval quality.

The raw vector storage is approximately 97.5 KiB (65 x 384 x 4 bytes);
FAISS adds serialization overhead. The full CPU model download/build/reload
completed successfully in the test environment. Runtime and token counts on
other machines depend on dependencies, input data and cache state.

Next: run real engineering questions against the index, examine revision
filtering and evaluate citations. A successful index smoke test by itself
does not establish retrieval answer quality.
