# G3 — Actual OWN GPT-6 Luna response collection (2026-11-30)

Issue #247 / Draft PR #250. One fixed owned wall-height smoke test, three real one-shot generation responses, not yet native execution or official benchmark scoring. The owner explicitly approved the described gpt-6-luna three-arm OWN-only collection, including external source transfer and USD 0.02 standard token budget, in chat ("응, 해."). The approval file is private in the fixed Windows user LOCALAPPDATA run directory, hash 42565b000cd01a714313a60d0021192652d882000cd78b6080a48ac760b5e928. No API key or raw response committed. Candidate execution is not authorized by the collection-only approval.

## Frozen requests and actual provider receipts

The active proposed v2 manifest remains byte-identical SHA256 d920f8e7e82dcb18db2b2d17422ac316387aecf01555a4f23836ea391c8cd53b, source SHA256 10d57d3eeb6e50fb51493b03d7cb508d57eadeb76719afaeb71fa6658c3ecf58. Exact order D_MANAGED, I_NATIVE, D_FULL; existing ignored .env, configured and returned model gpt-6-luna, default tier, low reasoning, no tool calls or retry, max 20k input/6k output tokens, one text envelope per arm. Three actual count requests and three actual generation requests; no extra generation on recovery. Counts agree with generation input usage in all arms. All completed, all envelopes and XML/AST checks passed. Native outputs and official scores remain zero; no claim of successful BIM task completion or accuracy comparison.

| Arm | Input | Output | Reasoning (included in output) | Envelope bytes | 30m write tokens | Estimated generation USD |
|---|---:|---:|---:|---:|---:|---:|
| D_MANAGED | 11756 | 223 | 59 | 339 | 11753 | 0.001580925 |
| I_NATIVE | 11769 | 472 | 142 | 1026 | 11766 | 0.001707050 |
| D_FULL | 11750 | 201 | 64 | 329 | 11747 | 0.001569175 |

Totals: input 35275, output 896, reasoning 265. All three cached-read counts zero, uncached non-write input 3 tokens each. In this single task D_FULL and D_MANAGED use 57.4% and 52.8% fewer output tokens than I_NATIVE, respectively, not yet matched verified successful edits.

## Disclosed post-first-call accounting-only correction

The first actual response completed but the original controller rejected a positive cache-write count and retained its reserve as UNKNOWN_GENERATION. No retry, reset, or missing receipt inference. The raw first response was preserved. Reviewed official model/pricing and prompt-caching docs on 2026-11-30: default 30m cache writes are charged at 1.25x ordinary input (total rate, not additive), cached reads at 0.01/M, regular input 0.10/M, output 0.50/M, default 30m write 0.125/M. The existing implementation now supports one explicitly reviewed first received cache receipt reconciliation, preserving the old row and raw body hash in the same durable transaction. It strictly validates original receipt, count, model, tier, known cache breakdown and duplicate IDs, with no 12h write or unknown category allowed; cannot reconcile subsequent unknown states, missing receipts or transport failures. It reserves 7500 micro-USD for each remaining slot (20k default-cache input, 6k output and 20k ordinary-input-rate contingency for the count request). First response and count contingency rounded to 2757 micro-USD, total with two remaining reserves 17757 <=20000. The same request hashes, approved run, slots, order, inputs and model remain unchanged. The two remaining calls were then made once each; no outcome-dependent prompting. This accounting procedure is a disclosed deviation from the initial fail-closed collector, not a scientific protocol change or a general unlock of unknown receipts.

Actual token-based estimate of generation charges USD 0.004857150. Count-request contingency at ordinary input rate USD 0.0035275 (not an observed or confirmed charge); combined estimate USD 0.008384650, rounded per-slot accounting USD 0.008386, below approved USD 0.02. Provider invoice not reconciled; count endpoint actual billing, regional charges or other fees not verified. All three receipts independently reloaded from private SQLite and hash/replay checked, source hash unchanged. No outstanding local reserves. No fourth inference allowed in this run.

Git-safe report: reports/g3_own_pilot_luna_actual_collection_20261130.json, SHA256 f843ff5390c1f043b88c35c2d24a97decd8c943c3fb0bfc4c586cb3114f65279. Includes hashes, sanitized receipt metadata and reconciliation event only. Raw bodies and approval remain private. The original 36/108 candidate, prior manifests and historical reports are untouched.

## Verification and next

Ten focused live collector tests passed (7.453s), all test HTTP intercepted; new test exercises first raw positive cache-write rejection, exact hash-bound reconciliation, preserved rejection event, re-reservation, no second reconciliation, remaining two mock generations and persistence. Prior completed Docker developer-control evidence remains separate. Do not repeat actual generation. Next review actual immutable response artifacts and authorize separate native evaluation of the same three responses, with model-generated Python only in the pinned isolated worker after reviewed admission. No source/answer changes, no extra generation. Actual native evaluation is still pending, including both XML paths. Official original benchmark remains blocked by existing rights/scorer/source gates.

References:
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://developers.openai.com/api/docs/guides/prompt-caching
- https://developers.openai.com/api/docs/pricing
