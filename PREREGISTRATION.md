# CAIN-42 RSE-4 Preregistration — Exact State-Vector Program Synthesis

Status: AGI: NOT ESTABLISHED. RSI: EXPERIMENTAL. LEVEL E: NOT ESTABLISHED. Independent external replications: 0.

Workspace: `/root/cain-work/rse4-exact-state-dp-20261216`. No prior artifact is modified. No public repository is touched.

## Starting bottleneck

RSE-3 verified that LogicCirc failure is candidate-generation absence: only `10/440` held-out tasks had any hidden-correct candidate in the search pool, and in all `10` cases the first candidate was already correct. Evaluator tuning therefore cannot be the next decisive experiment.

## Competing explanations

1. The bottom-up enumerator cannot reach correct grammar terms within its operation budget.
2. Correct terms are reachable but discarded by weak candidate-pool diversity limits.
3. Ranking loses correct candidates. RSE-3 already falsified this as the dominant cause.

## Selected intervention

Test explanation 1 with exact state-vector dynamic programming:

- Represent each program by its output vector on visible inputs.
- Precompute Boolean operator result tables once per domain.
- Use dynamic programming over exact expression cost to find minimal expressions whose visible state vector equals the task target.
- Keep a small diverse pool of distinct minimal and near-minimal expressions.
- Generalize the same state-vector representation to StrEditDSL as an independent transfer domain.

This is selected because it directly targets candidate existence and avoids evaluator calibration, which has failed in RSE-1 through RSE-3.

## Frozen design

- Fresh seeds: `161-170` (`10` seeds). No development on these seeds.
- LogicCircDSL: 44 held-out tasks per seed (20 procedural from unseen families + 24 hand-authored), 8 visible rows, 8 hidden rows.
- StrEditDSL: all procedural test tasks plus hand-authored tasks for each seed, unchanged generator.
- Primary operation budget: `3000` row-gate-equivalent operations per task for every LogicCirc arm.
- Secondary equal-cost analysis: solve rate per `100,000` operations and CPU-normalized comparisons.
- Candidate pool limit: `8`.
- Hidden rows are used only after candidate selection.

## LogicCirc arms

- `LC_G0_BASE`: frozen RSE-3 bit-packed bottom-up first-fit baseline.
- `LC_EXACT_MIN`: exact state-vector DP, minimal-cost expression, first candidate.
- `LC_EXACT_POOL`: exact state-vector DP, up to 8 minimal/near-minimal candidates, first candidate.
- `LC_EXACT_MDL`: same pool with frozen MDL selector by AST size/depth.
- `LC_EXACT_RANDOM`: same pool with seeded random selector placebo.
- `LC_EXACT_NOBOOT`: exact DP binary operators disabled; unary-only ablation.

## StrEditDSL transfer arms

- `SE_G0_BASE`: frozen V13-style first-fit baseline from `base_v13_engine.py`.
- `SE_EXACT_POOL`: generic state-vector DP with up to 8 candidates and first-fit selection.
- `SE_EXACT_RANDOM`: seeded random-placebo selector control.

## Instrumentation

For every task record: solve status, wrong status, candidate strings, candidate count, unique candidate count, candidate cost, search depth, operations, CPU seconds, duplicate/prune count, hidden-correct candidate count, and first-candidate hidden correctness. Hidden correctness is diagnostic only.

## Preregistered hypotheses and criteria

H1 (candidate existence): `LC_EXACT_POOL` has a hidden-correct candidate in at least `50%` of `440` LogicCirc tasks, versus `10/440` in RSE-3.

H2 (solve improvement): `LC_EXACT_POOL` solve rate exceeds `LC_G0_BASE` by at least `+10pp` with exact paired-seed sign test `p<0.05`.

H3 (no accuracy regression): `LC_EXACT_POOL` wrong rate is no more than `+2pp` versus `LC_G0_BASE`.

H4 (cost-adjusted efficiency): `LC_EXACT_POOL` solves at least `2x` more tasks per `100,000` operations than `LC_G0_BASE`.

H5 (independent-domain transfer): `SE_EXACT_POOL` improves solve rate by at least `+5pp` over `SE_G0_BASE` with paired-seed sign test `p<0.05`, and `SE_EXACT_RANDOM` does not match the gain.

H6 (inheritance): retain exact state-vector DP only if H1-H5 pass. Otherwise record `NO_INHERITANCE`.

## Failure handling

If exact DP exceeds budget or cannot reconstruct candidates under the frozen grammar, preserve the negative result, record absent-candidate rate, operations, and the next bottleneck. Do not switch to hidden-answer-guided repair.

## Verification

`verifier/verify_rse4_offline.py` must replay-evaluate recorded LogicCirc and StrEditDSL programs, verify source hashes, record counts, seed range, analysis consistency, candidate-probe consistency, and status labels.
