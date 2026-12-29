# Project Aurora — format-aware chunking

The chunking layer turns extracted source units into retrieval-ready,
version-specific evidence chunks. It does not invoke an LLM or compute embeddings.

## Run

From the repository root with the virtual environment active:

```powershell
python scripts/ingest_aurora.py
python scripts/chunk_aurora.py
pytest -v
```

Input: `data/indexes/aurora/extracted_documents.jsonl`  
Output: `data/indexes/aurora/chunks.jsonl`

Both are generated local artifacts excluded from Git. The chunker checks the
public manifest and loads the version-specific relationship CSV. It does not
access the historical private reference corpus.

## Strategy

| Source | Rule |
|---|---|
| PDF | Preserve page citation; divide at top-level numbered headings, retaining subclauses and extracted table text together. |
| DOCX | Group contiguous paragraphs and complete tables in numbered sections; pack whole units against a soft word budget. |
| XLSX | Recognize the approved schedule and RFI register headers; repeat the header with its associated record row and cite both. Preserve notes separately. |

The 150-word target is a soft packing budget for evidence. Larger intact blocks
are flagged with `over_target` rather than sliced mid-table. It is not a token
limit. Before embedding, verify the selected model's tokenizer and maximum
sequence length using the complete embedding text to prevent silent truncation.

## Chunk schema

Each chunk has a deterministic `chunk_id` (document version plus chunk sequence),
corpus/classification, document `version_id`, `chunk_kind`, original manifest
`metadata`, and `source_refs` with the original unit IDs and locators.

- `text`: extracted evidence, with repeated spreadsheet header where appropriate.
- `embedding_text`: document ID/title/type, issue date and document currency
  metadata followed by evidence. Keep the prefix distinct from source text.
- `relationships`: incoming/outgoing approved version-specific graph edges,
  stored as metadata only; relationship descriptions are not embedded as
  independent engineering evidence.
- `word_count` and `over_target`: diagnostics.

Both drawing revisions remain separate. A current drawing does not itself
establish a resolved technical conflict. A formal RFI workflow status is
distinct from the date/status recorded at original issue.

## Verified sample result

| Metric | Value |
|---|---:|
| Document versions | 14 |
| Source units covered | 109 |
| PDF sections | 30 |
| Word sections | 24 |
| Excel records | 7 |
| Excel notes groups | 4 |
| Total chunks | 65 |
| Largest evidence chunk (whitespace words) | 137 |
| Largest embedding text (whitespace words) | 158 |

All source units are covered and tests confirm source text is retained.
The count is sample-specific, not a required count for future documents.

## Limitations

Heading and Excel header recognition follow the approved Aurora sample;
other formats/layouts need additional rules. Extracted PDF table text is
not reconstructed into structured cells. Whole source blocks may exceed the
soft budget; a large Word section can span chunks. Formula caches are preserved
but not recalculated. The loader/chunker does not verify real engineering
compliance. The private archive is not indexed.

Next: validate token lengths with a CPU-friendly local embedding model, build
the FAISS index and evaluate retrieval using the approved scenarios.
