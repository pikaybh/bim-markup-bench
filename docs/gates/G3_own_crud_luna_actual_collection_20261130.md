# G3 — Actual nine-slot OWN CRUD Luna response collection (2026-11-30)

Issue #247 / Draft PR #250. The owner responded affirmatively to the immediately preceding request for approval of nine GPT-6 Luna OWN synthetic generations, external API data transfer, and a proposed USD 0.075 token budget. Recorded at 23:48 KST on 2026-11-30. Private approval SHA256 73afa327b591a26c8033a9a9e1ae8702b47c45a3d2db3ccaa9cd18bb0c4e8750, collection-only. No new API key, no original benchmark assets, no native candidate execution. The previous one-case approval remains separate and consumed.

## Actual collection

The exact predeclared nine-slot collection manifest SHA256 df6a01a1ec78eb2292e60f76cd6bb719315ed42b1534ddca10fcdcbd45990954 and OWN cohort v2 SHA256 22e77d8df7f9a83cbd2a9447fe04e0db1b664f28fcf207239b52a7625e5e1a7b remained unchanged. Existing ignored .env and configured gpt-6-luna model used. Nine actual input-count requests and nine actual generation requests, in the exact proposed order, no retries. All nine provider statuses completed; all returned generation input counts agree with the separate input-count receipts. Raw count/generation responses stored in the fixed private SQLite ledger. Final states: eight text-validated and one rejected with known usage accounted. No blocked or in-flight slots, zero remaining reserve.

| Task | Arm | Input tokens | Output tokens | Reasoning tokens | Envelope bytes | Text admission |
|---|---|---:|---:|---:|---:|---|
| Create | D_FULL | 6581 | 1363 | 629 | 1907 | REJECTED |
| Create | D_MANAGED | 6573 | 476 | 313 | 346 | PASS |
| Create | I_NATIVE | 6591 | 814 | 333 | 1549 | PASS |
| Update | D_MANAGED | 6545 | 264 | 99 | 347 | PASS |
| Update | I_NATIVE | 6562 | 587 | 250 | 1030 | PASS |
| Update | D_FULL | 6544 | 208 | 68 | 332 | PASS |
| Delete | I_NATIVE | 7558 | 571 | 323 | 812 | PASS |
| Delete | D_FULL | 7544 | 517 | 347 | 414 | PASS |
| Delete | D_MANAGED | 7544 | 204 | 131 | 148 | PASS |

Reasoning tokens are included in output totals. D_FULL Create reached literal envelope reconstruction but failed the existing declarative document validation with StandaloneGraphError: Duplicate native/lifted value. Read-only offline diagnostic reproduced this failure; no repair, retry, exclusion, validation relaxation, or further request. Text admission is not IFC correctness, and the rejected slot must remain in the intention-to-treat denominator. Future analysis should distinguish text admission, execution, independent grade and any environmental block.

| Arm | Text admission | Total input tokens | Total output tokens | Total input+output |
|---|---:|---:|---:|---:|
| D_FULL | 2/3 | 20669 | 2088 | 22757 |
| D_MANAGED | 3/3 | 20662 | 944 | 21606 |
| I_NATIVE | 3/3 | 20711 | 1972 | 22683 |

D_MANAGED used fewer output tokens than the other two in create/delete; D_FULL used fewest in update. This includes the rejected response, not an accuracy-conditioned or statistically general result. No native evaluation of the nine responses yet. The tasks are three developer-authored synthetic wall-only cases, not representative or certified held-out tasks; operation and order are confounded.

## Cost and custody

Nine-slot total input 62042, output 5004 (reasoning 2493), total 67046. Actual usage receipts priced with the already frozen 30-minute cache policy and standard model rates; all nine cached-read token counts zero. Estimated generation cost USD 0.010256575. Input-count request contingency USD 0.0062042 (not an observed charge). Combined estimate USD 0.016460775, rounded per-slot ledger accounting USD 0.016464, within USD 0.075 approved token budget. Initial reserve USD 0.0675, final reserve zero. Invoice not reconciled, actual provider charge unknown; no claim of an account-level hard billing cap.

Every count and response body reloaded from SQLite in a read-only connection and checked against stored digest, exact frozen request hashes, provider usage, replayed priced receipts, globally unique response ID hashes and recorded slot state/cost. Regenerated source hashes rechecked after receipt validation. Git-safe report reports/g3_own_crud_luna_actual_collection_20261130.json SHA256 7d449c6e80999d02fe60bbeab330a6eef7d2a003d3857664735f3ea3ea1879bc. Raw response bodies, approval and API key remain private and are not committed. The collection ledger has zero evaluation artifacts. No code changes or repeated mock experiments necessary for this collection step. No change to the historic original 36/108 plan or official scorer/rights status.

## Next

Evaluate the exact eight accepted responses against the independently pinned CRUD oracle, keeping the rejected D_FULL Create as a consumed failed submission. Actual model-generated Python requires a separate immutable-script review and isolated worker admission; the previous CRUD worker only admits fixed developer controls. Preserve all original responses and failures, with no repairs or additional inference under the consumed nine-call approval. Separate submission admission from local execution, task success and paired token-efficiency outcomes. No official tasks scored.
