# Exploratory experiment disclosure supplement — 2026-12-03

Issue #251; parent draft PR #250, base 94de5d17d6f12691e2dcd43d6d5dd72e60ee75b3.
This is an additive manuscript review supplement, not a new experimental protocol,
new performance result, exhaustive provider ledger or invoice reconciliation.
The main evidence inventory remains 210 generations. The earlier named cohorts
below contain 91 additional documented generation attempts. The subtotal 301
is an accounting-only total across these enumerated reports, not 301 unique
tasks, successful responses, independent observations or an accuracy denominator.

## Earlier cohorts outside the main evidence

| Cohort | Generation attempts | Observed result and reason for separation |
|---|---:|---|
| P0 initial pair (Nov 12) | 2 | XML strict pass, Python strict fail. Wrong configured model (gpt-5.4-mini-2026-03-17); exploratory one-task pair. |
| P0 Luna replay (Nov 12) | 2 | Same source/task and frozen prompts; XML strict pass, Python strict fail; subsequent isolated Python native pass is diagnostic only. |
| BIBIMBAP original 45 edit tasks (Nov 12) | 36 | Single XML arm, nine unprojectable tasks counted as failures in the 45-task population; 15 author-repository scored rows, three full author scores. Independent strict success not verified; not official published scorer equivalence or matched D/I. |
| OWN wall-height smoke (Nov 30) | 3 | All three actual responses native pass; one task, unmatched host/worker runtime. |
| OWN CRUD smoke (Nov 30) | 9 | 7/9 strict passes; D_FULL 2/3, D_MANAGED 2/3, I_NATIVE 3/3. Three synthetic cases, unmatched runtime. |
| OWN creation guidance (Dec 1) | 36 | 20/36 strict passes; D_FULL 1/12, D_MANAGED 9/12, I_NATIVE 10/12; six repeated source/tasks, different guide content and length, 16 admission failures. |
| BIM-Edit external single-task smoke (Dec 1) | 3 | All strict fail; managed composite 0.386538, Python and full XML ITT zero after submission rejects. Separate task outside the 11-task V1/V2 cohort. |
| **Subtotal (named exploratory cohorts)** | **91** | Do not pool scores or costs across protocols. |

The main 210 attempts are the 144 internal reference/transport factorial
generations plus 33 external V1 and 33 external V2 generations. The nine
first-tranche V1 calls are already included in the 33, not an additional
nine. The initial BIBIMBAP test05 call is already included in the 36
(35 new plus one reused), not an additional call. Count endpoint requests,
mock HTTP rehearsals, developer D0/I0 controls, read-only replay, post-hoc
execution without inference, and the unlaunched 27 independent-source
candidate slots are excluded. An attempted generation need not return
usable output or a complete usage receipt.

The P0 configuration deviation is explicitly documented in
[the incident report](../P0_MODEL_SELECTION_DEVIATION_20261112.md).
The original P0 result is retained, not replaced by the diagnostic.
Selection of the subsequent main experiment cohorts and retest changes
occurred after exploratory engineering work; this is developmental evidence,
not blind confirmation. The earlier BIBIMBAP result is not a comparable
paired arm, and the original author-repository score is not independently
verified strict success. These adverse and limited results should be
disclosed alongside the manuscript's main results.

## Evidence pins and offline reproduction

Run the following from the repository root using the pinned environment.
It reads only committed aggregate reports, checks exact bytes and known
count fields, and adds no provider, Docker or evaluator executions.
The expected subtotal is 91 and the enumerated accounting-only total is 301.

```python
import hashlib
import json
from pathlib import Path

def read(name, sha):
    raw = (Path("reports") / (name + ".json")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"Evidence drift: {name}")
    return json.loads(raw)

specs = [
    ("p0_first_real_llm_pair_evidence_20261112",
     "647bd2c7b170e5ffe506d4d9df2cd3206c8ac390701cf3b4957e2b7f6bbb366b",
     "actual_provider_calls", 2),
    ("p0_gpt6_luna_real_pair_replay_20261112",
     "71cdab318c6031a1e1d660ba4bd679cbc478cb3d4820490ec2a6bb795e0b821e",
     "live_model_requests", 2),
    ("bibimbap_original45_luna_20261112",
     "719e3c2fbdbaee36e08249b7d671fe8b4a22a8f6e9d109101f87f2e0b34b86fb",
     "provider_attempts_including_prior_test05", 36),
    ("g3_own_pilot_luna_actual_evaluation_20261130",
     "fcdcff0abab69cb222819bd5d2005e8db31392b0fa3770c3c4827586714f6069",
     "real_generation_requests_prior", 3),
    ("g3_own_crud_luna_actual_evaluation_20261130",
     "b4cebac6a35613d5c6ab4e59e3904bfc6543588356f622b833dbb237fda8a6eb",
     "slots", 9),
    ("g3_creation_guidance_actual_evaluation_20261201",
     "8821570bb99a858e32d15bf3f0b60c7a2d6a724477fabfe2e6e017ab2c4e6db9",
     "slots", 36),
    ("external_bim_edit_smoke_actual_20261201",
     "bc260e70e9592b72dc2c5998e0234beea29af9c0768cbf423e38c670273bc6ac",
     "actual_generation_calls", 3),
]
counts = []
for name, sha, field, expected in specs:
    d = read(name, sha)
    assert d[field] == expected, name
    counts.append(d[field])

first = read("bibimbap_test05_luna_first_real_20261112",
             "e51e846473813b929a7514f02db6e1cea7131b77334a0eed8ae653eb4305d43d")
bib = read(*specs[2][:2])
assert bib["provider_attempts_new_in_this_cohort"] + first["actual_api_calls_attempted"] == counts[2]
v1 = read("external_bim_edit_11_task_actual_20261201",
          "e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9")
first3 = read("external_bim_edit_first3_collection_20261201",
              "00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f")
assert first3["actual_generation_calls"] == v1["reused_completed_slots"] == 9
assert v1["new_generation_calls"] + v1["reused_completed_slots"] == v1["actual_generation_calls"] == 33
main = read("g3_paper_evidence_synthesis_20261202",
            "e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275")
assert main["accounting_only_not_pooled_effect"]["attempts"] == 210
assert sum(counts) == 91
print("EXPLORATORY_SUBTOTAL", sum(counts))
print("ENUMERATED_TOTAL", sum(counts) + main["accounting_only_not_pooled_effect"]["attempts"])
```

## Limits and remaining review

This supplement reconciles named committed reports rather than the entire
private provider ledger or all historical branches. It does not prove
global response-ID uniqueness across legacy runs, legal permission for
redistribution, exact invoice totals, official scorer equivalence, or
absence of other exploratory calls. Before public release, a supervisor
should review the complete private receipt inventory and licensing, retain
the deviation disclosure and determine how much of this developmental
history belongs in the paper and supplementary materials. No new calls,
source access, rescoring, evaluator changes, or historical report edits
are needed for this review.
