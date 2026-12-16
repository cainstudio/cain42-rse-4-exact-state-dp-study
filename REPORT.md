# RSE-4 Final Report — Exact State-Vector Program Synthesis

Status: `AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED · INDEPENDENT EXTERNAL REPLICATIONS: 0`

Workspace: `/root/cain-work/rse4-exact-state-dp-20261216`

## 1. Starting-state audit

- Prior RSE-3 evidence was left untouched; this cycle used a new isolated workspace.
- No git commit exists at the workspace root; exact identity is recorded by SHA-256 in `raw/rse4_environment.json` and `SHA256SUMS`.
- RSE-3 diagnosis was used as the starting point: hidden-correct candidates were absent in `430/440` LogicCirc tasks, and when present the first candidate was correct.
- Frozen sources copied into this workspace: `domains.py`, `rse3_engine.py`, `base_v13_engine.py`, `target_engine.py`.
- No publication, public repository edit, credential access, or external side effect occurred.

## 2. Exact bottleneck diagnosis

- RSE-3 showed the dominant LogicCirc failure was candidate generation, not ranking.
- RSE-4 tested whether exact state-vector dynamic programming could create candidates that bottom-up search missed.
- Result: exact DP did not solve the bottleneck under equal compute.
  - Hidden-correct candidate tasks: exact `80/440` vs baseline `76/440` (`+0.91pp`, `p=0.21875`).
  - Solve rate: exact `14.55%` vs baseline `16.59%` (`-2.05pp`, `p=0.1796875`).
  - Operations: exact `132,000,000` vs baseline `17,057,328` (`7.74x` more).
  - Solves per `100k` ops: exact `0.048` vs baseline `0.428` (`-0.404`, `p=0.001953125`).
- Exact DP reached target visible states more reliably but mostly produced train-consistent hidden-wrong expressions; wrong rate rose to `85.45%` vs `82.27%`.

## 3. Competing hypotheses and rationale

- Candidate-generation absence: supported by RSE-3 but not fixed by this exact DP representation at equal compute.
- Weak diversity/ranking: not dominant; exact pool and random selector were nearly identical, and hidden-correct candidates were usually first.
- Error source: overfitting train-consistent expressions. Exact DP produced many train-consistent candidates that failed hidden rows, so candidate existence was not sufficient.

## 4. Preregistered experiment plan

- `PREREGISTRATION.md` frozen seeds `161-170`, held-out family splits, arms, metrics, and thresholds.
- `PILOT_ADDENDUM.md` froze development-only tuning from seed `101` before any test seed was run:
  - LogicCirc budget `300000` ops/task, exact DP `max_cost=12`, `per_mask=6`, `pool_limit=8`.
  - StrEditDSL budget `30000` ops/task, exact DP `max_cost=4`, `per_state=3`, `pool_limit=8`.
- Hidden test rows were used only after candidates were selected.

## 5. Implemented changes

- `engine/exact_state_engine.py` implements:
  - Boolean exact state-vector DP over `256` bit-packed truth-vector states.
  - Generic tuple-state DP for independent deterministic domains.
  - Cost-indexed expression storage, duplicate/prune accounting, minimal-expression reconstruction, and candidate pools.
  - First, MDL, and random selector arms.
- `experiments/run_rse4.py` records per-task candidate counts, unique programs, hidden-correct candidate diagnostics, operations, CPU time, search depth, states, nodes, prunes, and status.
- `experiments/analyze_rse4.py` computes paired seed deltas and exact two-sided sign tests.
- `verifier/verify_rse4_offline.py` replay-evaluates every recorded program in both domains.
- Engineering-agent attribution: the exact DP engine was implemented by the external engineering agent; its failure is recorded as an internal negative result, not an autonomous CAIN discovery.

## 6. Full experiment results

### LogicCircDSL (`440` tasks per arm)

| Arm | Solve | Wrong | Hidden-correct tasks | Ops | CPU s | Mean depth |
|---|---:|---:|---:|---:|---:|---:|
| `LC_G0_BASE` | `0.1659` | `0.8227` | `76` | `17,057,328` | `108.401` | `21.775` |
| `LC_EXACT_MIN` | `0.1455` | `0.8545` | `64` | `132,000,000` | `16.670` | `1.934` |
| `LC_EXACT_POOL` | `0.1455` | `0.8545` | `80` | `132,000,000` | `16.670` | `1.934` |
| `LC_EXACT_MDL` | `0.1477` | `0.8523` | `80` | `132,000,000` | `16.670` | `1.934` |
| `LC_EXACT_RANDOM` | `0.1568` | `0.8432` | `80` | `132,000,000` | `16.670` | `1.934` |
| `LC_EXACT_NOBOOT` | `0.0000` | `0.0205` | `0` | `35,200` | `0.046` | `0.002` |

### StrEditDSL transfer (`538` tasks per arm)

| Arm | Solve | Wrong | Hidden-correct tasks | Ops | CPU s |
|---|---:|---:|---:|---:|---:|
| `SE_G0_BASE` | `0.8253` | `0.0297` | `444` | `4,211,199` | `16.309` |
| `SE_EXACT_POOL` | `0.6394` | `0.0130` | `345` | `16,140,000` | `40.494` |
| `SE_EXACT_RANDOM` | `0.6394` | `0.0130` | `345` | `16,140,000` | `40.494` |

## 7. Baseline and ablation comparisons

- `LC_EXACT_NOBOOT` confirms binary operators are necessary for LogicCirc candidate generation: without them, no hidden-correct candidate appears.
- MDL and random selectors are statistically indistinguishable from first-fit on exact pools; the random arm was slightly better on solve rate (`0.1568` vs `0.1455`) but still below baseline.
- Exact DP uses far fewer CPU seconds than the bottom-up baseline for LogicCirc (`16.67s` vs `108.40s`) but consumes `7.74x` more counted row-gate operations.
- StrEdit exact DP reduced wrong rate (`0.0297` to `0.0130`) but lost `18.58pp` solve rate and used `3.83x` more operations; transfer failed.

## 8. Statistical and computational analysis

- H1 candidate existence: NOT SUPPORTED (`+0.91pp`, `p=0.21875`, far below `50%` task coverage).
- H2 solve improvement: NOT SUPPORTED (`-2.05pp`, `p=0.1796875`).
- H3 wrong rate: NOT SUPPORTED (`+3.18pp`, above `+2pp` regression bound).
- H4 cost-adjusted efficiency: NOT SUPPORTED (`-0.404` solves per `100k` ops, `p=0.001953125` against exact DP).
- H5 transfer: NOT SUPPORTED (`-18.58pp` solve, `p=0.001953125`); random control identical to exact first-fit.
- All paired seed values are in `raw/rse4_analysis.json`.
- Raw counts: `4,254` per-task rows, `90` seed-arm summaries, `10` provenance records.
- Offline verifier: `18/18` checks passed.

## 9. New discoveries and retained primitives

- No validated problem-solving improvement is retained.
- Negative finding retained: exact DP over the current finite-state grammar does not overcome LogicCirc train-to-hidden generalization; it increases train-consistent hidden-wrong candidates.
- Negative finding retained: generic state-vector DP does not transfer beneficially to StrEditDSL under equal operation budgets.

## 10. Generational RSI findings

- G0: frozen RSE-3 bottom-up baseline.
- G1: exact Boolean state-vector DP.
- G2: exact pool/MDL/random selector ablations.
- G3: generic state-vector DP transfer to StrEditDSL.
- G4/G5: not promoted because H1-H5 failed.
- Verdict: `NO_INHERITANCE`; no evidence of compounding recursive improvement.

## 11. Cross-domain transfer findings

- The exact state-vector representation is generic enough to run on StrEditDSL, but it underperformed the frozen baseline by `18.58pp` solve rate.
- Wrong rate decreased, but by selecting fewer answers rather than finding more correct ones.
- No transferred discovery was validated.

## 12. Failures and unresolved limitations

- Exact DP still produced hidden-correct candidates in only `80/440` LogicCirc tasks.
- It spent `7.74x` more counted operations than baseline and solved fewer tasks.
- The grammar itself appears to admit many train-consistent hidden-wrong expressions; restricting by visible truth-vector equality is insufficient.
- StrEdit exact DP explored a large output-state space and was both slower and less accurate than V13 first-fit.
- No public evidence surface was updated because there was no validated breakthrough and no publication authorization.

## 13. Reproduction and verification instructions

```bash
cd /root/cain-work/rse4-exact-state-dp-20261216
python3 -m py_compile engine/*.py experiments/*.py verifier/*.py
python3 experiments/run_rse4.py
python3 experiments/analyze_rse4.py
python3 verifier/verify_rse4_offline.py
```

- The verifier recomputes program statuses for both domains, source hashes, counts, and analysis consistency.
- Tampering with a program, status, count, or source hash causes a failed check and non-zero exit.
- Independent external replication count remains `0`.

## 14. Next highest-value research cycle

- Stop expanding the same grammar by brute force. The bottleneck is now train-to-hidden generalization among train-consistent expressions.
- Next cycle should test structural simplicity priors and semantic invariants instead of exact reachability alone:
  - canonical algebraic normal form / ROBDD size as an MDL prior;
  - symmetry orbits under variable permutation;
  - held-out visible-row stability measures;
  - exact minimal-description-length comparisons against random and human-design priors.
- Preregister fresh seeds, candidate-existence and hidden-correct-first endpoints, cost-normalized comparisons, and an independent-domain stability transfer test.

## 15. Precise determination

- CAIN-42 can now demonstrably implement and falsify exact state-vector DP synthesis across two independent domains under equal budgets.
- CAIN-42 can now distinguish candidate reachability from generalization failure: exact DP reached target visible states but mostly chose hidden-wrong programs.
- CAIN-42 cannot yet demonstrably improve LogicCirc solve rate, reduce normalized cost, transfer a discovery, or show recursive improvement.

AGI: NOT ESTABLISHED.

RSI: EXPERIMENTAL.

LEVEL E: NOT ESTABLISHED.

INDEPENDENT EXTERNAL REPLICATIONS: 0.
