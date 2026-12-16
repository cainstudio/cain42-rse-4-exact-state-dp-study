# RSE-4 Pilot Addendum — Frozen Configuration Update Before Test Seeds

Date: 2026-12-16. This addendum preserves the original preregistration and changes no prior result.

Pilot seeds were development-only seed `101`, never test seeds `161-170`.

Pilot findings:

- At `3000` operations, exact Boolean state-vector DP found candidates in `12/44` tasks and a hidden-correct candidate in `1/44`.
- At `30000` operations, exact DP found candidates in `34/44` and hidden-correct candidates in `5/44`.
- At `300000` operations, `max_cost=12`, `per_mask=6`, exact DP found candidates in `44/44` and hidden-correct candidates in `10/44`; frozen RSE-3 bottom-up search under the same `300000`-operation budget found candidates in `44/44` and hidden-correct candidates in `9/44` on the same development tasks.

Frozen operational configuration for test execution:

- LogicCirc primary equal-operation budget: `300000` row-gate-equivalent operations per task for every arm, including frozen baseline.
- LogicCirc exact DP: `max_cost=12`, `per_mask=6`, `pool_limit=8`.
- The original `3000`-operation historical comparison remains as a secondary reference only; it is not the primary RSE-4 decision criterion because it truncates exact DP before closure.
- All test seeds remain fresh and untouched by tuning.

The preregistered success criteria are unchanged, except that all equal-compute references now mean `300000` operations for LogicCirc test arms.

Frozen baseline configuration: `LC_G0_BASE` is the RSE-3 first-fit engine with cache disabled and inverse disabled, now allowed `max_cost=12` so the operation budget, not artificial depth truncation, is the limiting factor.

Transfer-domain pilot on development-only seed `101` used `StrEditDSL`, 54 held-out tasks. At `30000` operations, `max_cost=4`, `per_state=3`, generic state-vector DP produced candidates in `35/54` tasks with `35` first-candidate hidden-correct solves; the frozen V13 first-fit baseline solved `47/54`. Frozen StrEdit test configuration is therefore the same `30000`-operation budget for both arms, exact DP `max_cost=4`, `per_state=3`, `pool_limit=8`. The transfer hypothesis is retained despite the adverse pilot result so that test seeds remain untouched and the negative result is not softened.
