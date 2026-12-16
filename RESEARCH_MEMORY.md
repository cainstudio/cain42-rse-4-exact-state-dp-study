# RSE-4 Research Memory

Status: internal research memory; no public release.

## Cycle identity

- Workspace: `/root/cain-work/rse4-exact-state-dp-20261216`
- Seeds: `161-170`
- Prior diagnosis used: RSE-3 found hidden-correct candidates absent in `430/440` LogicCirc tasks.
- Source-of-record: `PREREGISTRATION.md`, `PILOT_ADDENDUM.md`, `REPORT.md`, `raw/`, `verifier/`, `SHA256SUMS`.

## Hypotheses

| ID | Hypothesis | Result |
|---|---|---|
| H1 | Exact DP gives hidden-correct candidates in ≥50% LogicCirc tasks | Failed: `80/440` |
| H2 | Exact DP improves solve rate by ≥10pp | Failed: `-2.05pp` |
| H3 | Exact DP does not worsen wrong rate by >2pp | Failed: `+3.18pp` |
| H4 | Exact DP improves cost-adjusted solves ≥2x | Failed: `0.048` vs `0.428` per `100k` ops |
| H5 | Exact DP transfers to StrEditDSL with ≥5pp solve gain | Failed: `-18.58pp` |
| H6 | Inheritance if H1-H5 pass | `NO_INHERITANCE` |

## Implementations

- `engine/exact_state_engine.py`: Boolean bit-packed exact DP and generic tuple-state DP.
- `experiments/run_rse4.py`: preregistered experiment execution and raw telemetry.
- `experiments/analyze_rse4.py`: paired seed statistics and criteria.
- `verifier/verify_rse4_offline.py`: independent replay checks; `18/18`.

## Negative findings

1. Exact reachability over the current grammar is not the LogicCirc bottleneck.
2. Train-consistent expressions frequently fail hidden rows; wrong rate was `85.45%` for `LC_EXACT_POOL`.
3. Candidate ranking was not the dominant issue; random, first-fit, and MDL selectors were similar.
4. Binary grammar expansion is necessary but insufficient; unary-only search solved nothing.
5. Generic state-vector DP does not transfer beneficially to StrEditDSL at equal operation budgets.

## Retained knowledge

- Candidate existence and hidden correctness must be measured separately; neither implies the other.
- Cost-adjusted metrics can reverse apparent CPU-time advantages: exact DP used less CPU but more counted row-gate operations.
- Exact finite-state DP can be instantiated across domains, but generality of implementation is not evidence of performance transfer.

## Known limitations

- No human-designed external benchmark was added in this cycle.
- No formal SAT/SMT/BDD solver was integrated.
- No independent external replication was performed.
- All engineering code was supplied by the external coding agent; do not attribute it to autonomous CAIN discovery.

## Unresolved question

Can CAIN learn a structural simplicity or invariance prior that rejects train-consistent hidden-wrong expressions before hidden evaluation?

## Next priority

Run RSE-5 on canonical ANF/ROBD size, symmetry-orbit reduction, and visible-row stability priors, with fresh seeds, equal budgets, and explicit adversarial overfitting controls.
