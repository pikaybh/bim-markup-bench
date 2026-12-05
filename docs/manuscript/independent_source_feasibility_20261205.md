# Independent-source feasibility and acquisition gate — 2026-12-05

Issue #257. Metadata only. No IFC binary, compressed corpus, ground
truth or answer downloaded. No candidate selected or certified.
Existing 27-slot unlaunched gate unchanged.

| Source | Public metadata / rights | Schema, lineage and decision |
|---|---|---|
| TUM GNI BIM Dataset v1.0.0, [Zenodo](https://doi.org/10.5281/zenodo.19722012), 24 Apr 2026 | 224 anonymized student models, CC BY 4.0 and author consent stated; 208 individual models, 16 team models from 9 teams, 7 paired architecture/structure; archives 503.3 and 221.1 MB | IFC2x3/IFC4, not IFC4X3. Best pool to investigate for separately versioned cross-schema study, not admitted to current protocol. Group by design/assignment/template, not file count. No mass download. |
| Klassiqua office archetypes v2.0, [Zenodo](https://doi.org/10.5281/zenodo.24497891), 25 Nov 2026 | CC BY 4.0 publisher listing; three IFCs ~1.4–1.5 MB each; IFC4x3 Bonsai models | All share architectural base: at most one family. Raw input size exceeds prior 256 KiB output cap (not proof of a given output size); request capacity unmeasured. Engineering feasibility only, pending exact header/rights/capacity. |
| buildingSMART [community samples](https://github.com/buildingsmart-community/Community-Sample-Test-Files), [certification](https://github.com/buildingSMART/Certification-datasets), [curated index](https://awesome-aeco.org/samples/) | Mixed asset-specific rights; secondary index reports some IFC4X3_ADD2 Simple-Scene files and CC BY 4.0; primary license verification pending | Discipline variants are not independent buildings. Common samples used in benchmarks. Engineering fixture candidates only. |
| buildingSMART [specification models](https://github.com/buildingSMART/IFC4.x-specification-models/blob/main/README.md) | Publisher README describes final IFC as CC BY-ND 4.0 | Exclude from edited derivative dissemination unless separately authorized. |
| Large-Scale IFC-Compliant Building Models / OpenIFC, [catalog](https://datasetcatalog.nlm.nih.gov/dataset?q=0003093854), [related catalog](https://datasetcatalog.nlm.nih.gov/dataset?q=0003374504) | Index describes 73,303 IFC4 residential models and CC BY 4.0; related floor-plan collections may overlap; primary terms not reviewed | Common generation lineage; IFC4. Lower priority; versioned schema support and generator/plan-family audit needed. No real-project independence claim. |

## Paths

The current native grader accepts IFC4X3, and internal oracle requires
IFC4X3_ADD2. Do not silently upgrade files, relabel schema headers, use
lossy conversion or relax the previous grader for favorable results.
Expanded schema support is a separately versioned study with task-neutral
controls frozen before holdout access. Existing 210 attempts unchanged.

A (preferred for current hypothesis, not yet feasible): obtain fresh,
independently authored IFC4X3_ADD2 architectural sources from different
design families with explicit rights. An independent steward can
commission small models on disjoint briefs or collect native commercial
exports. Synthetic authored tasks must be identified as such; they are
not original external benchmark replication or real-project generalization.
Audit provenance, exporter, schema, size, source fingerprint and GUIDs.

B (broader student/real-world sources): separately version IFC4 / IFC2x3
schema support, validate on disjoint engineering-only models, freeze
compiler and checker before holdout access. GNI has a promising pool
but shared briefs/templates can undermine project independence.
No archive download or source inspection now.

Source steward: version, asset license/attribution, privacy, transfer
and derivative/release rights, design family, schema, size/hash and
capacity screen. Task steward: freeze instructions, allowed changes,
checkers and private references; isolate engineering sources from holdout.

No candidate meets all current gates. 24 independently verified
IFC4X3_ADD2 sources have not been identified. Remaining decisions:
commission sources or version schema support, independent stewards,
storage/transfer/release clearance and explicit model budget approval.
CC license is not blanket transfer clearance. No source acquisition,
target exposure or run.
