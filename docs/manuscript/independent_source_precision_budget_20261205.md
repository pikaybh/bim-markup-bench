# Prospective precision and budget scenarios — 2026-12-05

Issue #257. Assumption-based planning, not a power certification,
preregistration, provider quote or approval. Developmental accuracy gap
not used to choose target effect size.

Primary estimand: mean over independently sampled families of paired
strict success difference (managed minus Python), averaging fixed three
tasks per family. Balance create/update/delete and rotate direct/spatial/
topological instructions prospectively. Second generation per arm/task
estimates stochastic stability, not another independent building.
Retain failures and unknown bounds; no selective retry.

Binary paired difference D is -1,0,1 with discordance q and variance
q-E[D]^2 <= q. With m=3 equal tasks per family and assumed exchangeable
within-family correlation rho, approximate 95% halfwidth =
1.96*sqrt(q*(1+(m-1)*rho)/(F*m)), F = family count. Normal approximation
sensitivity, not eventual cluster-aware interval or proof of adequacy.
Small F, skew, heterogeneous projects, unresolved grades and correlated
families may weaken coverage. Repeats not counted toward precision.

Moderate scenario q=.4, rho=.2 is hypothetical, not estimated; worst
q=1, rho=1 treats each family as one fully dependent pair. Final design
needs independent pre-outcome assumptions and prospective cluster-aware
inference, justified effect/margin, alpha/power if testing superiority
or equivalence. No noninferiority claim.

Two arms, three tasks/family, two generations/arm/task: 12 slots/family.
Historical V2 33 slots accounted estimate USD 1.377 inclusive of count
contingency (not invoice); candidate reserve USD 0.0615/slot. Illustrative
cap = historical reserve times slots plus 25%. Reverify provider/model,
route, pricing, context, output caps, count policy and approvals before
dispatch. Data preparation, reviewers, compute/storage excluded.
No budget committed. A third D_FULL arm increases slots/cost by 50%;
decide before launch.

Run: python docs/manuscript/plan_independent_source_scenarios.py

Recommendation: 12 families for feasibility pilot; 24 for initial
independent descriptive study if actually available; 72 for approximate
10 percentage-point precision under moderate assumptions. Do not pool
a development pilot with later confirmatory families. Worst-case
10-point precision needs 385 families under normal approximation.
No roster, statistical power, or approval established. No acquisition,
provider request or candidate execution.
