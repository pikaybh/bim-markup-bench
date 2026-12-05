# Manuscript review ledger — v0.2 (2026-12-05)

Issue #255. Integrated English draft v0.2 with frozen v0.1 tables, four
result figures, expanded literature review, methods supplement, exploratory
trial disclosure and validity/follow-up supplement. This is a supervisor
review package, not journal submission-ready.

| Item | Evidence/status |
|---|---|
| Manuscript | bim_markup_bench_draft_v0_2.md; retains v0.1 as immutable predecessor |
| Main outcomes | 210 generations; reports/g3_paper_evidence_synthesis_20261202.json; unchanged |
| Earlier exploratory inventory | exploratory_experiment_disclosure_20261203.md; 91 named attempts, not exhaustive |
| Methods and evaluator | methods_reproducibility_supplement_v0_1.md; exact code definitions and pins |
| Related work | related_work_crosswalk_v0_1.md; 11 targeted entries; mixed evidence access levels |
| Result figures | figures/fig_strict_success.svg, fig_v2_composite.svg, fig_v2_pipeline.svg, fig_token_savings.svg |
| Claim and validity audit | validity_and_followup_v0_1.md; descriptive claim boundaries |
| Independent follow-up | same supplement; proposed and blocked, no new launch |

## Offline review

Run from repository root:

    python -m tools.synthesize_g3_paper_evidence --check
    python -m tools.render_g3_manuscript_tables --check
    python docs/manuscript/render_evidence_figures.py --check
    python -m unittest -q tests.test_g3_paper_evidence tests.test_reference_transport_actual_final tests.test_external_bim_edit_11_actual tests.test_external_bim_edit_v2_final

The original table-render tool targets v0.1; the v0.2 generated table block
must equal v0.1 byte-for-byte when read as UTF-8 text with normalized
newlines. The figure renderer validates the SHA-256 pin, stage/denominator
invariants, SVG XML parse, tampered-input rejection and byte identity of
regeneration. It reads only aggregate evidence, no raw IFC or receipts.

## Remaining review gates

- Retrieve inaccessible core primary full texts and direct-text-editing
  precedent, verify exact bibliographic revisions and complete citations;
  the current crosswalk is not a systematic or exhaustive review.
- Supervisor/owner: authorship, venue, contributions, disclosure of earlier
  exploratory runs, and rights/release policy.
- Historical host runtime and private provider receipt/invoice review;
  full public end-to-end reproducibility is not established.
- Visual editorial review and journal-specific figure/export formatting.
- Independent-source study requires source/task stewards, provenance,
  licenses, reference and scoring checks, prospective statistical plan and
  separate model/budget approval. Not launched; no generalization claim.

No original score, source, protocol, runtime, main branch, or production
BIXML/Xim edit. No new inference or candidate execution.
