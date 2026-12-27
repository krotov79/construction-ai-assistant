"""Validate the synthetic Aurora MVP dataset; never access the private corpus."""

import csv
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "sample" / "project_aurora"
CUTOFF = date(2026, 6, 12)
MANIFEST_FIELDS = (
    "DocumentID Title DocumentType RelativePath Originator IssueDate "
    "Revision DocumentStatus WorkflowStatus RelatedDocumentIDs"
).split()
EDGE_FIELDS = "SourceVersionID RelationshipType TargetVersionID Description".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames == fields, f"Unexpected columns: {path.name}")
        rows = list(reader)
        require(all(None not in row and None not in row.values() for row in rows),
                f"Malformed row: {path.name}")
        return rows


def version_id(row):
    revision = row["Revision"]
    return row["DocumentID"] + ("@" + revision if revision else "")


def normalized(text):
    return " ".join(text.split()).casefold()


def contains(text, *phrases):
    for phrase in phrases:
        require(normalized(phrase) in normalized(text), f"Missing evidence: {phrase}")


def iso(value):
    return value.date().isoformat() if isinstance(value, datetime) else str(value)


def validate(root=DATA):
    root = root.resolve()
    rows = read_csv(root / "dataset_manifest.csv", MANIFEST_FIELDS)
    require(len(rows) == 14, "Expected 14 manifest rows")
    by_version = {}
    by_id = defaultdict(list)
    paths = set()
    for row in rows:
        doc_id = row["DocumentID"]
        key = version_id(row)
        require(all(row[name] for name in MANIFEST_FIELDS[:6] + ["DocumentStatus"]),
                f"Missing required metadata: {key}")
        require(re.fullmatch(r"AUR-[A-Z0-9-]+", doc_id), f"Invalid ID: {doc_id}")
        require(not row["Revision"] or re.fullmatch(r"Rev\.\d{2}", row["Revision"]),
                f"Invalid revision: {key}")
        require(row["DocumentStatus"] in {"Current", "Superseded", "Issued"},
                f"Invalid document status: {key}")
        require(row["WorkflowStatus"] in {"", "Open", "Closed"}, f"Invalid workflow status: {key}")
        issued = date.fromisoformat(row["IssueDate"])
        require(issued.isoformat() == row["IssueDate"] and issued <= CUTOFF,
                f"Invalid issue date: {key}")
        rel = PurePosixPath(row["RelativePath"])
        require(not rel.is_absolute() and ".." not in rel.parts and "\\" not in str(rel),
                f"Unsafe relative path: {rel}")
        file = root / rel
        require(file.resolve().is_relative_to(root) and file.is_file(),
                f"Missing or outside dataset: {rel}")
        expected_stem = doc_id + ("_" + row["Revision"].replace(".", "")
                                   if row["DocumentType"] == "Design Extract" else "")
        require(file.stem == expected_stem, f"Filename/ID mismatch: {rel}")
        require(key not in by_version, f"Duplicate document version: {key}")
        require(rel.as_posix() not in paths, f"Duplicate file path: {rel}")
        paths.add(rel.as_posix())
        by_version[key] = row
        by_id[doc_id].append(row)

    expected = {p.relative_to(root).as_posix() for p in root.rglob("*")
                if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".xlsx"}}
    require(paths == expected, f"Manifest/file mismatch: {sorted(paths ^ expected)}")
    require(Counter(Path(p).suffix.lower() for p in paths)
            == {".pdf": 6, ".docx": 6, ".xlsx": 2}, "Wrong file format counts")
    require(len(by_id) == 13, "Expected 13 logical documents")
    for doc_id, versions in by_id.items():
        require(sum(r["DocumentStatus"] in {"Current", "Issued"} for r in versions) == 1,
                f"Expected one current or issued version for {doc_id}")
        if len(versions) > 1:
            newest = max(versions, key=lambda r: r["Revision"])
            require(newest["DocumentStatus"] == "Current", f"Newest revision not current: {doc_id}")
    require(by_version["AUR-M-301@Rev.01"]["DocumentStatus"] == "Superseded", "Rev.01 status")
    require(by_version["AUR-M-301@Rev.02"]["DocumentStatus"] == "Current", "Rev.02 status")
    for doc_id in ("AUR-LTR-006", "AUR-SCH-001", "AUR-RFI-REG"):
        require(by_version[doc_id]["Revision"] == "", f"Unexpected revision: {doc_id}")
    print("PASS: 14 document versions, 13 logical documents, paths, metadata and revision status")

    edges = read_csv(root / "document_relationships.csv", EDGE_FIELDS)
    seen = set()
    outgoing = defaultdict(set)
    allowed = {"references", "supersedes", "implements_response", "responds_to", "records_closure_of"}
    for edge in edges:
        source, kind, target, description = (edge[f] for f in EDGE_FIELDS)
        require(source in by_version and target in by_version, f"Dangling relationship: {source} -> {target}")
        require(source != target and kind in allowed and description,
                f"Invalid relationship: {source} -> {target}")
        triplet = (source, kind, target)
        require(triplet not in seen, f"Duplicate relationship: {triplet}")
        seen.add(triplet)
        a, b = by_version[source], by_version[target]
        if kind == "supersedes":
            require(a["DocumentID"] == b["DocumentID"] and a["Revision"] > b["Revision"]
                    and a["IssueDate"] > b["IssueDate"] and b["DocumentStatus"] == "Superseded",
                    f"Invalid supersession: {source} -> {target}")
        if a["DocumentID"] != b["DocumentID"]:
            outgoing[source].add(b["DocumentID"])

    for key, row in by_version.items():
        ids = [item for item in row["RelatedDocumentIDs"].split(";") if item]
        require(len(ids) == len(set(ids)) and set(ids) == outgoing[key],
                f"Manifest relationship mismatch: {key}")
    critical = {
        ("AUR-M-301@Rev.02", "supersedes", "AUR-M-301@Rev.01"),
        ("AUR-M-301@Rev.02", "implements_response", "AUR-RFI-014-R@Rev.01"),
        ("AUR-RFI-014-R@Rev.01", "responds_to", "AUR-RFI-014@Rev.01"),
        ("AUR-RFI-REG", "records_closure_of", "AUR-RFI-014@Rev.01"),
        ("AUR-MOM-012@Rev.01", "references", "AUR-M-401@Rev.01"),
        ("AUR-MOM-012@Rev.01", "references", "AUR-SCH-001"),
    }
    require(critical <= seen, f"Missing critical relationship: {critical - seen}")
    print(f"PASS: {len(edges)} typed version-specific relationships")

    # Extract content using the same libraries intended for the ingestion phase.
    docs = {}
    texts = {}
    sheets = {}
    for key, row in by_version.items():
        file = root / row["RelativePath"]
        if file.suffix == ".pdf":
            text = "\n".join(page.extract_text() or "" for page in PdfReader(file).pages)
            contains(text, row["DocumentID"], row["IssueDate"], row["Revision"],
                     row["Originator"], row["DocumentStatus"], "Not for construction")
        elif file.suffix == ".docx":
            doc = Document(file)
            docs[key] = doc
            text = "\n".join([p.text for p in doc.paragraphs] + [
                cell.text for table in doc.tables for table_row in table.rows for cell in table_row.cells
            ])
            contains(text, row["DocumentID"], row["IssueDate"], row["Originator"], row["DocumentStatus"])
            if row["Revision"]:
                contains(text, row["Revision"])
            else:
                require(not re.search(r"\bRev\.\d+", text), f"Unnumbered letter contains a revision: {key}")
            contains(doc.sections[0].footer.paragraphs[0].text, "Not for construction")
        else:
            book = load_workbook(file, data_only=True)
            try:
                sheet = book.active
                cells = {cell.coordinate: cell.value for line in sheet.iter_rows()
                         for cell in line if cell.value is not None}
            finally:
                book.close()
            sheets[key] = cells
            text = "\n".join(str(value) for value in cells.values())
            contains(text, row["DocumentID"], row["IssueDate"], row["Originator"], "Not for construction")
        require(bool(text.strip()), f"No text extracted: {key}")
        texts[key] = text
    print("PASS: all 14 documents readable; core metadata matches files")

    spec = texts["AUR-SPEC-M-001@Rev.01"]
    contains(spec, "4.2 Level 03 - AHU maintenance access 600 mm",
             "4.3 Level 04 - duct crossing, grid C4 250 mm")
    contains(texts["AUR-M-301@Rev.01"], "AHU maintenance access 450 mm 600 mm", "Superseded")
    contains(texts["AUR-M-301@Rev.02"], "AHU maintenance access 600 mm 600 mm", "Current")
    contains(texts["AUR-RFI-014@Rev.01"], "Submitted / open", "450 mm", "600 mm")
    contains(texts["AUR-RFI-014-R@Rev.01"], "600 mm", "M-301 Rev.02")
    rfi = sheets["AUR-RFI-REG"]
    require(rfi["B10"] == "AUR-RFI-014" and rfi["G10"] == "Closed", "RFI register status")
    require(by_version["AUR-RFI-014@Rev.01"]["WorkflowStatus"] == rfi["G10"], "RFI workflow status")
    require([iso(rfi[k]) for k in ("D10", "E10", "F10")] ==
            [by_version[k]["IssueDate"] for k in
             ("AUR-RFI-014@Rev.01", "AUR-RFI-014-R@Rev.01", "AUR-M-301@Rev.02")],
            "RFI issue/response/closure chronology")
    print("PASS: Scenario A - resolved RFI, 450 mm to 600 mm, correct closure dates")

    contains(texts["AUR-M-401@Rev.01"], "Ductwork crossing clearance 150 mm 250 mm",
             "No technical solution")
    minutes = texts["AUR-MOM-012@Rev.01"]
    contains(minutes, "No formal RFI submitted and no solution approved", "150 mm", "250 mm")
    formal_ids = [
        value for cell, value in rfi.items()
        if re.fullmatch(r"B[0-9]+", cell) and int(cell[1:]) >= 10
        and isinstance(value, str) and re.fullmatch(r"AUR-RFI-\d+", value)
    ]
    require(formal_ids == ["AUR-RFI-014"], "Unexpected formal RFI register contents")
    print("PASS: Scenario B - 150 mm vs 250 mm; no approved solution")

    qty = []
    for key in ("AUR-DR-021@Rev.01", "AUR-DR-022@Rev.01"):
        table = next(table for table in docs[key].tables
                     if [c.text for c in table.rows[0].cells][-3:] == ["Planned", "Installed", "Shortfall"])
        planned, installed, shortfall = map(int, [c.text for c in table.rows[1].cells][-3:])
        require(planned - installed == shortfall, f"Incorrect daily shortfall: {key}")
        qty.append((planned, installed, shortfall))
        contains(texts[key], "2026-06-15", "2026-06-19")
    require(qty == [(8, 5, 3), (6, 6, 0)], "Incorrect approved daily progress")
    require(tuple(map(sum, zip(*qty))) == (14, 11, 3), "Incorrect aggregate progress")
    schedule = sheets["AUR-SCH-001"]
    require((schedule["F11"], schedule["F12"], schedule["F16"]) == (8, 6, 14), "Schedule quantities")
    require(iso(schedule["E14"]) == "2026-06-19", "Incorrect baseline milestone")
    formula_book = load_workbook(root / by_version["AUR-SCH-001"]["RelativePath"], data_only=False)
    try:
        require(formula_book.active["F16"].value == "=SUM(F11:F12)", "Missing or altered schedule total formula")
    finally:
        formula_book.close()
    contains(minutes, "11 of 14", "three sections outstanding", "2026-06-15", "June 19", "at risk")
    actions = next(table for table in docs["AUR-MOM-012@Rev.01"].tables
                   if [c.text for c in table.rows[0].cells] == ["Action", "Owner", "Due date", "Status"])
    recovery = next([c.text for c in row.cells] for row in actions.rows
                    if row.cells[0].text.startswith("Provide recovery programme"))
    require(recovery[1:] == ["Atlas Construction Ltd.", "2026-06-15", "Open"],
            "Incorrect recovery programme action")
    contains(texts["AUR-LTR-006"], "15 June 2026", "19 June 2026", "at risk",
             "does not constitute an approved extension of time or variation")
    print("PASS: Scenario C - 14 planned, 11 installed, 3 outstanding; milestone at risk")
    print("AURORA DATASET VALIDATION: PASS")


if __name__ == "__main__":
    try:
        validate()
    except Exception as exc:
        print(f"AURORA DATASET VALIDATION: FAIL - {exc}", file=sys.stderr)
        sys.exit(1)
