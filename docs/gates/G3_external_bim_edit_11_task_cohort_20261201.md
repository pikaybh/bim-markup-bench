# External BIM-Edit 11-task extension — 2026-12-01

Issue #247 / draft PR #250. Existing 36-row candidate unchanged. No new provider calls. The prior exploratory actual smoke task WAL-CRE-SPA-A-003 is excluded from dispatch. No new OWN experiment.

## Prospective capacity screen, before model responses

Screen every original roster row. Require local original and reference file presence (no reference content read), original source size within the existing 2 MB observation limit, shared exact common observations and metadata masking, and both local reference tokenizers within 260000 input tokens. The latter is a prospective increase over the one-task 160000 cap, below the documented 272000-token long-context price boundary. Same 6000 output limit, Luna low reasoning, current references, exact literal replacements, no repair, tools, feedback, retry or truncation. The excluded rows remain listed, not dropped or assigned artificial observed scores. This is a capacity-defined exploratory subset, not a statistically representative or certified fresh blind sample.

- 36 total: 1 already scored, 11 eligible, 6 missing original/reference, 12 over source byte limit, 6 over reference token limit.
- Create 4: WIN-CRE-DIR-A-001, SLB-CRE-SPA-A-001, DOR-CRE-TOP-A-002, ROM-CRE-TOP-A-002.
- Delete 3: DOR-DEL-DIR-A-001, ROM-DEL-DIR-A-001, COL-DEL-SPA-A-001.
- Update 4: WIN-UPD-DIR-A-002, ROM-UPD-DIR-A-001, ROM-UPD-SPA-A-001, ROM-UPD-TOP-A-003.
- 9 exact source hashes, not 11 independently certified building lineages. Per-file publisher byte matches 9/9 from the pinned public release; publisher README CC BY 4.0. Attribution: BIM-Edit benchmark authors, https://huggingface.co/datasets/BIM-Edit/BIM-Edit/tree/0ae510bd21865def4e2c6145c1244f01a1e3bcb9 ; terms https://creativecommons.org/licenses/by/4.0/. No individual embedded third-party rights attestation or certified anonymization. Only the common masked observations may be transferred after explicit authorization.

Screen report `reports/external_bim_edit_36_source_screen_20261201.json`, SHA256 `25b082663a227ecb8db683065ddb989e9766a2407643bf0e5e4222b0386f8bfc`. Publisher file-identity report `reports/external_bim_edit_eligible_publisher_identity_20261201.json`, SHA256 `f3b019611d5d83145dea98b5b31f2f1a6f3a8690b3b5b7886feff0e5b4b8bd12`. Existing original roster SHA256 `75b4847814dbefad95340556c0b62f9cda72cac319cd82ecb23ea4933c9ab694`.

## Collection-only budget proposal

33 actual generations and 33 count requests. Model GPT-6 Luna; exact request/count/base hashes in source screen. Local counts 5,986,004 o200k_base / 6,002,543 cl100k_base for all attempts (not provider counts). Standard pricing verified December 1: https://developers.openai.com/api/docs/models/gpt-6-luna . USD per million input .10, 30m write .125, cached read .01, output .50. Count contingency .10/M is a conservative accounting assumption, not verified actual count endpoint price. At cl100k local count, all 30m cache writes, max output, and count contingency, estimated USD 1.449572175. At hard 260000 input cap and 6000 output cap, reserve USD 0.0615/slot = 2.0295 for all 33. Proposed approved estimate ceiling USD 2.30. Not an invoice cap or actual charges guarantee. Previous one-task $0.15 authorization cannot be reused.

The new `tools/external_bim_edit_cohort_live.py` uses the existing one-task receipt/ledger/guarded SDK code with narrowly parameterized input cap, reserve and source pin. No old request hashes, original approval or results changed. Rotation of the three arm orders, single fixed private directory, exclusive claim, no repeat on restart, full reserve held on ambiguous usage, no candidate execution. The default CLI verifies all 33 exact request identities and does not call provider. Requires new explicit authorization binding both evidence SHA values, model, scope, cost, public-license/masking limitations, approved provider route, expiration, and no execution authority.

## Verification

Local preflight reconstructs 33 slots and succeeds. Nine regression tests pass (two new cohort tests, six old smoke transport tests, one frozen actual report test), 64.203 s. The new tests exercise 4 mock SDK generation/count pairs crossing the source boundary, reopen, rejection and accepted Python text (not executed), fifth count above cap stopping before generation, no replay and missing/wrong authorization. The entire 33-slot wire sequence has not been rehearsed. No provider call or fee in this checkpoint. No real result from the 11 additional tasks. Independent IFC scoring, not official BIM-Edit equivalence; subsequent candidate execution requires exact review. Preserve all scheduled failures in the denominator. No main merge, new branch or worktree.
