"""Load only documents explicitly listed in the public Aurora manifest."""

import csv
import json
import re
from collections import Counter
from dataclasses import asdict
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import NamedTemporaryFile

from .loaders import load_document

MANIFEST_FIELDS = (
    "DocumentID Title DocumentType RelativePath Originator IssueDate "
    "Revision DocumentStatus WorkflowStatus RelatedDocumentIDs"
).split()


def version_id(row: dict[str, str]) -> str:
    revision = row["Revision"]
    return row["DocumentID"] + ("@" + revision if revision else "")


def read_manifest(dataset_root: Path) -> list[dict[str, str]]:
    manifest = dataset_root / "dataset_manifest.csv"
    if manifest.resolve() != manifest.absolute():
        raise ValueError("Manifest must not be redirected outside its expected path")
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError("Unexpected dataset manifest columns")
        rows = list(reader)
    if not rows:
        raise ValueError("Manifest is empty")
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("Malformed manifest row")
    return rows


def resolve_document(dataset_root: Path, raw_path: str) -> Path:
    relative = PurePosixPath(raw_path)
    if (not raw_path or relative.is_absolute() or ".." in relative.parts
            or "\\" in raw_path or PureWindowsPath(raw_path).drive):
        raise ValueError(f"Unsafe relative path: {raw_path}")
    candidate = dataset_root.joinpath(*relative.parts)
    resolved = candidate.resolve()
    if resolved != candidate or not resolved.is_relative_to(dataset_root):
        raise ValueError(f"Redirected or outside dataset: {raw_path}")
    if not resolved.is_file():
        raise FileNotFoundError(raw_path)
    if resolved.suffix.lower() not in {".pdf", ".docx", ".xlsx"}:
        raise ValueError(f"Unsupported manifest format: {raw_path}")
    return resolved


def ingest_aurora(dataset_root: Path) -> list[dict]:
    """Create one document record per version, with source-aware evidence units."""
    dataset_root = dataset_root.resolve()
    rows = read_manifest(dataset_root)
    documents = []
    seen_versions = set()
    seen_paths = set()
    for row in rows:
        if not re.fullmatch(r"AUR-[A-Z0-9-]+", row["DocumentID"]):
            raise ValueError(f"Invalid Aurora document ID: {row['DocumentID']}")
        revision = row["Revision"]
        if revision and not re.fullmatch(r"Rev\.\d{2}", revision):
            raise ValueError(f"Invalid revision: {revision}")
        key = version_id(row)
        path = resolve_document(dataset_root, row["RelativePath"])
        if key in seen_versions or path in seen_paths:
            raise ValueError(f"Duplicate document version or path: {key}")
        seen_versions.add(key)
        seen_paths.add(path)

        try:
            source_units = load_document(path)
        except Exception as exc:
            raise ValueError(f"Extraction failed for {row['RelativePath']}: {exc}") from exc
        units = []
        for unit in source_units:
            record = asdict(unit)
            record["unit_id"] = f"{key}#{unit.key}"
            units.append(record)
        documents.append({
            "corpus_id": "project_aurora",
            "data_classification": "public_synthetic",
            "version_id": key,
            "metadata": row,
            "units": units,
        })
    return documents


def write_jsonl(documents: list[dict], output_path: Path) -> None:
    """Atomically replace the derived artifact only after successful extraction."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=output_path.parent, delete=False
        ) as file:
            temp_path = Path(file.name)
            for document in documents:
                file.write(json.dumps(document, ensure_ascii=False) + "\n")
        temp_path.replace(output_path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def summarize(documents: list[dict]) -> dict:
    formats = Counter(Path(d["metadata"]["RelativePath"]).suffix for d in documents)
    unit_kinds = Counter(unit["kind"] for d in documents for unit in d["units"])
    return {
        "document_versions": len(documents),
        "logical_documents": len({d["metadata"]["DocumentID"] for d in documents}),
        "formats": dict(sorted(formats.items())),
        "source_units": sum(unit_kinds.values()),
        "unit_kinds": dict(sorted(unit_kinds.items())),
    }
