# Project Aurora — dataset release 1.0

The 14 synthetic documents represent the fictional Aurora Business Centre as of
2026-06-12. The design is defined in [project_aurora_design.md](project_aurora_design.md).
The sample corpus is intended for reproducible, public demonstrations and RAG
evaluation. Values are fictional and not validated engineering standards.

## Dataset layout and identifiers

`data/sample/project_aurora/dataset_manifest.csv` contains one row per file
(14 document versions, 13 logical document IDs). Paths are relative to
`data/sample/project_aurora/`, using forward slashes. The manifest retains the
approved ten-column schema. All issue dates use YYYY-MM-DD.

A document version key is `DocumentID@Revision`, for example
`AUR-M-301@Rev.02`. Use the bare DocumentID when the source document has
no explicit revision (the letter, register and baseline schedule).
Blank revision means not stated, not Rev.00 or Rev.01.
Both M-301 revisions intentionally share the same logical DocumentID.

`DocumentStatus` is document currency/issue status at the reporting cutoff.
`WorkflowStatus` is separate and applies here to the RFI request (Closed
as of the reporting cutoff, even though its original submission says Open).
The meeting minutes include multiple issues, so they do not have a single
workflow status. A current drawing is not necessarily technically resolved.

## Document relationships

`document_relationships.csv` contains directed, version-specific edges:
source -> relationship -> target. It identifies direct evidence links,
supersession, RFI responses and closure. `RelatedDocumentIDs` in the
manifest is a semicolon-delimited summary of outgoing relationships to
other logical documents; the edges file is the authoritative version-level
mapping, including the same-document supersession edge.

- Scenario A: M-301 Rev.01 and specification -> RFI-014 -> response ->
  M-301 Rev.02 -> closure recorded in the RFI register.
- Scenario B: M-401 Rev.01 and specification -> meeting minutes ->
  draft RFI (not yet issued and therefore not in the dataset).
- Scenario C: daily reports, baseline schedule and contractor notice ->
  meeting minutes -> progress summary and draft recovery-programme request.

Relationship direction describes evidence/dependency, not an event timeline.
The baseline schedule has retrospective cross-reference notes for the two
daily reports; these are dataset navigation annotations, not evidence that
those later reports existed on the baseline issue date.

Future retrieval must retain superseded versions for historical comparisons,
while favoring current revisions for present technical requirements.
Do not index these CSVs as independent engineering evidence: use them as
metadata and relationship tables.

## Validation

From the repository root:

```powershell
python -m pip install -r requirements-data.txt
python scripts/validate_aurora_dataset.py
```

The validator checks file inventory, metadata, version uniqueness, typed
relationships, file readability and selected scenario-specific facts.
It intentionally checks the approved 14-document release and will require
updates when the dataset expands. It is not a general engineering
compliance checker or an evaluation of LLM answer quality.

## Privacy boundary

The original historical archive and curated reference corpus are private
and excluded from GitHub. The MVP ingests only the listed Aurora documents.
Generic professional templates may be authored independently as a separate
knowledge source. Any future indexing of original historical documents
requires authorization and must be separated from public retrieval and
cloud/Slack transmission. Local extracted text, embeddings and indexes
derived from private records must also remain private. Neither private
files nor their manifest belongs in this release.

Use explicit staging paths and verify that `git ls-files -- data/private
data/indexes .env` is empty before publishing.
