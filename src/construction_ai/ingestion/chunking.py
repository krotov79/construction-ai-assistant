"""Format-aware evidence chunking for the public Project Aurora sample."""

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .pipeline import read_manifest, version_id

# A soft word budget, not a tokenizer limit. Never cut a table or technical block.
TARGET_WORDS = 150
HEADING = re.compile(r"^\d+\.\s+\S")
ROW_KEY = re.compile(r"sheet-(\d+)-row-(\d+)$")
CELL_PREFIX = re.compile(r"(?:^| \| )[A-Z]+\d+: ")
EDGE_FIELDS = ["SourceVersionID", "RelationshipType", "TargetVersionID", "Description"]


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def read_relationships(path: Path, versions: set[str]) -> dict[str, list[dict]]:
    """Keep graph edges separate from extracted evidence text."""
    by_version = defaultdict(list)
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != EDGE_FIELDS:
            raise ValueError("Unexpected relationship columns")
        for edge in reader:
            if None in edge or None in edge.values():
                raise ValueError("Malformed relationship row")
            source = edge["SourceVersionID"]
            target = edge["TargetVersionID"]
            identity = (source, edge["RelationshipType"], target)
            if source not in versions or target not in versions:
                raise ValueError(f"Unknown relationship endpoint: {identity}")
            if source == target or identity in seen or not edge["RelationshipType"]:
                raise ValueError(f"Invalid or duplicate relationship: {identity}")
            seen.add(identity)
            by_version[source].append(dict(edge, direction="outgoing"))
            by_version[target].append(dict(edge, direction="incoming"))
    return dict(by_version)


def validate_documents(documents: list[dict], dataset_root: Path) -> None:
    """Reject stale metadata, unexpected corpora and duplicate source identities."""
    rows = read_manifest(dataset_root)
    manifest = {version_id(row): row for row in rows}
    if len(manifest) != len(rows):
        raise ValueError("Duplicate version in public manifest")
    if len(documents) != len(manifest):
        raise ValueError("Extracted document count does not match the public manifest")
    seen = set()
    unit_ids = set()
    for document in documents:
        key = document["version_id"]
        if (document["corpus_id"] != "project_aurora"
                or document["data_classification"] != "public_synthetic"
                or key not in manifest or document["metadata"] != manifest[key]
                or key in seen):
            raise ValueError(f"Invalid or stale extracted document: {key}")
        seen.add(key)
        if not document["units"]:
            raise ValueError(f"No source units: {key}")
        for unit in document["units"]:
            if (unit["unit_id"] != f"{key}#{unit['key']}"
                    or unit["unit_id"] in unit_ids or not unit["text"].strip()
                    or not unit["locator"].strip()):
                raise ValueError(f"Invalid or duplicate source unit: {unit['unit_id']}")
            unit_ids.add(unit["unit_id"])


def source_ref(unit: dict) -> dict:
    return {"unit_id": unit["unit_id"], "locator": unit["locator"]}


def word_count(text: str) -> int:
    return len(text.split())


def join_units(units: list[dict]) -> str:
    return "\n\n".join(unit["text"] for unit in units)


def pack_units(units: list[dict], target_words: int) -> list[list[dict]]:
    """Pack adjacent units but do not split an individual paragraph/table/row."""
    groups = []
    current = []
    words = 0
    for unit in units:
        size = word_count(unit["text"])
        if current and words + size > target_words:
            groups.append(current)
            current, words = [], 0
        current.append(unit)
        words += size
    if current:
        groups.append(current)
    return groups


def pdf_sections(unit: dict, target_words: int):
    """Use numbered top-level sections, keeping subclauses and table lines intact."""
    blocks = []
    current = []
    for line in unit["text"].splitlines():
        if HEADING.match(line.strip()) and current:
            blocks.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    # The introductory metadata belongs with the first technical section when it fits.
    if (len(blocks) > 1 and not HEADING.match(blocks[0])
            and word_count(blocks[0]) + word_count(blocks[1]) <= target_words):
        blocks[:2] = ["\n\n".join(blocks[:2])]
    # Each block is kept whole; large sections are flagged rather than cut mid-table.
    for block in blocks:
        if block:
            yield "pdf_section", block, [unit]


def word_sections(units: list[dict], target_words: int):
    sections = []
    current = []
    for unit in units:
        is_heading = (unit["kind"] == "word_paragraph"
                      and HEADING.match(unit["text"].strip()))
        if is_heading and current:
            sections.append(current)
            current = []
        current.append(unit)
    if current:
        sections.append(current)

    if (len(sections) > 1 and not HEADING.match(sections[0][0]["text"])
            and word_count(join_units(sections[0] + sections[1])) <= target_words):
        sections[:2] = [sections[0] + sections[1]]

    for section in sections:
        for group in pack_units(section, target_words):
            yield "word_section", join_units(group), group


def excel_sections(units: list[dict], target_words: int):
    """Repeat a detected Aurora register/schedule header with its data rows."""
    sheet_groups = {}
    for unit in units:
        match = ROW_KEY.fullmatch(unit["key"])
        if not match:
            raise ValueError(f"Invalid Excel unit key: {unit['key']}")
        sheet_groups.setdefault(match.group(1), []).append(unit)

    for sheet_units in sheet_groups.values():
        pending = []
        header = None
        header_used = False

        def flush():
            for group in pack_units(pending, target_words):
                yield "excel_notes", join_units(group), group
            pending.clear()

        for unit in sheet_units:
            text = unit["text"]
            # Explicitly recognize the table headers in the two approved workbooks.
            is_header = bool(re.match(r"^B\d+: (RFI ID|Activity ID) \| C\d+: ", text))
            if is_header:
                yield from flush()
                if header is not None and not header_used:
                    yield "excel_header", header["text"], [header]
                header = unit
                header_used = False
            elif header is not None and len(CELL_PREFIX.findall(text)) >= 2:
                yield from flush()
                yield "excel_record", f"{header['text']}\n{unit['text']}", [header, unit]
                header_used = True
            else:
                pending.append(unit)
        if header is not None and not header_used:
            yield "excel_header", header["text"], [header]
        yield from flush()


def chunk_document(document: dict, relationships: list[dict], target_words: int):
    key = document["version_id"]
    metadata = document["metadata"]
    kinds = {unit["kind"] for unit in document["units"]}
    if kinds == {"pdf_page"}:
        parts = (part for unit in document["units"] for part in pdf_sections(unit, target_words))
    elif kinds <= {"word_paragraph", "word_table"}:
        parts = word_sections(document["units"], target_words)
    elif kinds == {"excel_row"}:
        parts = excel_sections(document["units"], target_words)
    else:
        raise ValueError(f"Unexpected source unit kinds for {key}: {kinds}")

    # Prefix for future embeddings, not a substitute for original evidence.
    context = (
        f"Document: {key} | {metadata['Title']} | {metadata['DocumentType']}\n"
        f"Issue date: {metadata['IssueDate']} | Manifest status: {metadata['DocumentStatus']}"
    )
    for number, (kind, text, units) in enumerate(parts, 1):
        words = word_count(text)
        yield {
            "chunk_id": f"{key}#chunk-{number:03d}",
            "corpus_id": document["corpus_id"],
            "data_classification": document["data_classification"],
            "version_id": key,
            "chunk_kind": kind,
            "metadata": metadata,
            "source_refs": [source_ref(unit) for unit in units],
            "relationships": relationships,
            "text": text,
            "embedding_text": f"{context}\n\n{text}",
            "word_count": words,
            "over_target": words > target_words,
        }


def build_chunks(documents: list[dict], dataset_root: Path,
                 target_words: int = TARGET_WORDS) -> list[dict]:
    if target_words <= 0:
        raise ValueError("Target word count must be positive")
    validate_documents(documents, dataset_root)
    versions = {d["version_id"] for d in documents}
    relationship_path = dataset_root / "document_relationships.csv"
    if relationship_path.resolve() != relationship_path.absolute():
        raise ValueError("Relationship file must not be redirected")
    relationships = read_relationships(relationship_path, versions)
    chunks = []
    for document in documents:
        chunks.extend(chunk_document(
            document, relationships.get(document["version_id"], []), target_words
        ))
    source_ids = {u["unit_id"] for d in documents for u in d["units"]}
    covered_ids = {r["unit_id"] for c in chunks for r in c["source_refs"]}
    if source_ids != covered_ids:
        raise ValueError("Chunk source coverage mismatch")
    if len({c["chunk_id"] for c in chunks}) != len(chunks):
        raise ValueError("Duplicate chunk IDs")
    return chunks


def summarize_chunks(chunks: list[dict]) -> dict:
    kinds = Counter(chunk["chunk_kind"] for chunk in chunks)
    return {
        "document_versions": len({c["version_id"] for c in chunks}),
        "chunks": len(chunks),
        "chunk_kinds": dict(sorted(kinds.items())),
        "unique_source_units_covered": len({r["unit_id"] for c in chunks for r in c["source_refs"]}),
        "max_evidence_words": max(c["word_count"] for c in chunks),
        "max_embedding_words": max(word_count(c["embedding_text"]) for c in chunks),
        "over_target_chunks": sum(c["over_target"] for c in chunks),
    }
