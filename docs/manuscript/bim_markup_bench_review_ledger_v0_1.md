# Manuscript evidence and supervisor review ledger — v0.1

Scope: first English manuscript draft, no new experiments or changed scores. Title, venue, authorship and release policy require owner/supervisor decisions. Not submission-ready.

| Section | Primary evidence |
|---|---|
| Architecture | docs/ARCHITECTURE.md; AGENTS.md; docs/gates/G3_external_managed_state_v1_20261201.md |
| Internal factorial | docs/gates/G3_reference_transport_factorial_20261201.md; docs/gates/G3_reference_transport_isolated_controls_20261201.md; docs/gates/G3_reference_transport_actual_final_20261201.md |
| V1 | docs/gates/G3_external_bim_edit_11_actual_20261201.md |
| V2 | docs/gates/G3_external_bim_edit_development_v2_20261201.md; docs/gates/G3_external_bim_edit_v2_final_comparison.md |
| External scoring | src/evaluation/bim_edit_scorer.py; src/evaluation/geometry_metrics.py |
| Tables 1–3 | reports/g3_paper_evidence_synthesis_20261202.json |
| Independent-source gate | docs/gates/G3_external_unseen_source_gate_20261202.md |
| Related work | arXiv:2408.08054, 2606.20146, 2611.09933, 2611.22307, 2609.14578; metadata/abstract-level checks, not systematic full-text review |

## Remaining decisions

- Confirm developmental comparison framing, not normative BIXML or causal syntax superiority. Retain adverse external findings.
- Select venue, authors and contributions.
- Determine if descriptive evidence suffices for venue; independent sources and repeated sampling needed for confirmatory claims.
- Complete full-text related-work comparison, final bibliographic fields, publication-quality diagrams, and precise internal/external scorer and model environment supplement.
- Reconcile earlier exploratory inventory for disclosure; review per-asset rights and release policy. No new data transfer or paid experiment approved.
- Supervisor must verify surrounding narrative; generated tables are reproducible, not an independent review of the prose.

## Reproduction

python -m tools.synthesize_g3_paper_evidence --check
python -m tools.render_g3_manuscript_tables --check
python -m unittest -q tests.test_g3_paper_evidence tests.test_reference_transport_actual_final tests.test_external_bim_edit_11_actual tests.test_external_bim_edit_v2_final

Version-controlled Markdown, not Word/LaTeX or journal-template conversion. No engine, scorer, original result or product change.
