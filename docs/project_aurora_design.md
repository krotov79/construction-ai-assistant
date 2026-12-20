

\# Project Aurora — Synthetic Dataset Design



Version: 1.0  

Date: December 20, 2026  

Status: Approved



\## 1. Purpose



Project Aurora is a fictional construction project designed

to support development, testing and demonstration of the

Construction AI Operations Assistant.



The dataset supports four MVP workflows:



\- Document Q\&A with source citations

\- RFI drafting

\- Project report summarization

\- Formal business letter and memo drafting



\## 2. Project Overview



\- Project code: AUR

\- Project name: Aurora Business Centre

\- Building type: Commercial office building

\- Gross floor area: 18,000 m²

\- Number of storeys: 8

\- Current construction phase: MEP installation

\- Dataset reporting date: June 12, 2026



\## 3. Stakeholders



| Organization | Role |

|---|---|

| Aurora Development Ltd. | Client |

| Northstar Project Consultants | Project management consultant |

| Atlas Construction Ltd. | General contractor |

| Meridian Engineering Consultants | Design consultant |

| Ventra Mechanical Systems | Mechanical subcontractor |



All organizations and project information are fictional.



\## 4. Engineering Scenarios



\### Scenario A — Resolved Design Discrepancy



\- Location: Level 03

\- Subject: AHU maintenance access

\- Required access: 600 mm

\- Drawing M-301 Rev.01: 450 mm

\- Contractor submits RFI-014.

\- Design consultant issues an RFI response.

\- Drawing M-301 Rev.02 resolves the discrepancy.

\- RFI-014 status: Closed

\- Rev.01 status: Superseded

\- Rev.02 status: Current



\### Scenario B — Unresolved Technical Conflict



\- Location: Level 04, grid C4

\- Subject: Ductwork crossing clearance

\- Required clearance: 250 mm

\- Drawing M-401 Rev.01: 150 mm

\- Discrepancy recorded in meeting minutes.

\- No formal RFI submitted.

\- No approved technical solution available.



The assistant must draft an RFI without inventing

missing information or an approved solution.



\### Scenario C — Construction Progress Delay



| Date | Planned sections | Installed sections |

|---|---:|---:|

| June 10, 2026 | 8 | 5 |

| June 11, 2026 | 6 | 6 |

| Total | 14 | 11 |



\- Outstanding quantity: 3 duct sections

\- Expected material delivery: June 15, 2026

\- Recovery programme requested by: June 15, 2026

\- Baseline installation milestone: June 19, 2026

\- Milestone achievement: At risk



\## 5. Synthetic Document Inventory



| Filename | Document type |

|---|---|

| AUR-BRF-001.pdf | Project brief |

| AUR-SCP-001.pdf | Scope and communication protocol |

| AUR-SPEC-M-001.pdf | Mechanical specification |

| AUR-M-301\_Rev01.pdf | Design extract |

| AUR-M-301\_Rev02.pdf | Revised design extract |

| AUR-M-401\_Rev01.pdf | Design extract |

| AUR-RFI-014.docx | RFI request |

| AUR-RFI-014-R.docx | RFI response |

| AUR-RFI-REG.xlsx | RFI register |

| AUR-MOM-012.docx | Meeting minutes |

| AUR-DR-021.docx | Daily report |

| AUR-DR-022.docx | Daily report |

| AUR-SCH-001.xlsx | Baseline installation schedule |

| AUR-LTR-006.docx | Contractor letter |



Total: 14 synthetic documents.



\## 6. Document Relationships



Scenario A:



Mechanical specification and M-301 Rev.01

\-> RFI-014

\-> RFI response

\-> M-301 Rev.02

\-> RFI register update



Scenario B:



Mechanical specification and M-401 Rev.01

\-> Meeting minutes

\-> AI-generated RFI draft



Scenario C:



Daily reports, baseline schedule and contractor letter

\-> Progress meeting minutes

\-> AI-generated progress summary

\-> AI-generated formal correspondence



\## 7. Metadata Schema



The synthetic document manifest will contain:



\- DocumentID

\- Title

\- DocumentType

\- RelativePath

\- Originator

\- IssueDate

\- Revision

\- DocumentStatus

\- WorkflowStatus

\- RelatedDocumentIDs



DocumentID identifies a logical document.

DocumentID and Revision together identify a document version.



Numeric revision identifiers use Rev.01, Rev.02, etc.

Dates use the ISO 8601 format: YYYY-MM-DD.



DocumentStatus represents document currency or issue status.

WorkflowStatus represents operational status, such as

Open or Closed for RFIs.



\## 8. Initial Evaluation Tasks



| Task | Expected result |

|---|---|

| Identify RFI-014 status | Closed |

| Compare M-301 revisions | Maintenance access increased from 450 to 600 mm |

| Draft Level 04 RFI | Evidence-grounded clarification request |

| Summarize daily reports | 11 of 14 sections installed |

| Identify progress shortfall | 3 sections |

| Draft contractor letter | Request recovery programme by June 15 |

| Identify Level 04 resolution | No approved resolution |

| Retrieve unavailable contract value | Insufficient evidence |



\## 9. Dataset Quality Requirements



\- Consistent document identifiers and revisions

\- Unique document-version identifiers

\- Valid cross-document references

\- Consistent dates, quantities and engineering facts

\- Traceable source citations

\- Explicit uncertainty when evidence is insufficient

\- No fabricated project facts in generated responses

\- Human review of formal correspondence and RFI drafts



\## 10. Privacy and Confidentiality



The historical reference corpus contains 97 curated

private reference documents.



Historical project files and their manifest remain

excluded from GitHub.



The public Project Aurora dataset contains only newly

created fictional project information.



Technical values are illustrative project-specific

requirements, not validated engineering standards.



\## 11. Future Extensions



\- DWG and CAD drawing ingestion

\- Multimodal drawing analysis

\- PowerPoint presentation analysis

\- Primavera P6 schedule ingestion

\- Cost and change management workflows

\- Project closeout assistance



These extensions are outside the initial MVP scope.



