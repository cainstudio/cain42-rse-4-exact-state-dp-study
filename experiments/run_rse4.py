#!/usr/bin/env python3
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from base_v13_engine import MetaEvaluator, synthesize_task as synthesize_v13
from domains import LOGIC_CIRC_DOMAIN, STR_EDIT_DOMAIN
from exact_state_engine import (
    eval_ok,
    program_string,
    select_candidate,
    synthesize_bool_exact,
    synthesize_state_exact,
)
from rse3_engine import BoolTask, candidate_hidden_ok, synthesize_bool

SEEDS = list(range(161, 171))
LOGIC_BUDGET = 300000
STR_BUDGET = 30000
POOL_LIMIT = 8


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def status_from(train_ok, hidden_ok):
    return 1 if train_ok and hidden_ok else (-1 if train_ok else 0)


def logic_row(seed, arm, task, program, candidates, ops, cpu_s, depth, states, nodes, pruned):
    train_ok = eval_ok(LOGIC_CIRC_DOMAIN, program, task.train) if program is not None else False
    hidden_ok = False
    if program is not None:
        hidden_ok = eval_ok(LOGIC_CIRC_DOMAIN, program, task.hidden)
    hidden_correct = sum(1 for candidate in candidates if eval_ok(LOGIC_CIRC_DOMAIN, candidate, task.hidden))
    unique = len({program_string(item) for item in candidates})
    return {
        "seed": seed,
        "domain": "LogicCircDSL",
        "arm": arm,
        "task_id": task.task_id,
        "family": task.family,
        "source": task.source,
        "status": status_from(train_ok, hidden_ok),
        "train_ok": train_ok,
        "hidden_ok": hidden_ok,
        "program": program_string(program) if program is not None else None,
        "candidate_count": len(candidates),
        "unique_programs": unique,
        "hidden_correct_candidates": hidden_correct,
        "first_hidden_correct": bool(candidates and eval_ok(LOGIC_CIRC_DOMAIN, candidates[0], task.hidden)),
        "ops": ops,
        "cpu_s": cpu_s,
        "search_depth": depth,
        "states": states,
        "nodes": nodes,
        "pruned": pruned,
    }


def main():
    raw = ROOT / "raw"
    raw.mkdir(exist_ok=True)
    row_file = (raw / "rse4_rows.jsonl").open("w")
    summary_file = (raw / "rse4_seed_summaries.jsonl").open("w")
    provenance_file = (raw / "rse4_provenance.jsonl").open("w")
    wall_start = time.monotonic()

    for seed in SEEDS:
        seed_start = time.process_time()
        _, logic_proc = LOGIC_CIRC_DOMAIN.generate_procedural(seed=seed, n_per_fam=2)
        logic_tasks = logic_proc + LOGIC_CIRC_DOMAIN.hand_authored_tasks()
        seed_rows = []

        for task in logic_tasks:
            bool_task = BoolTask(task.task_id, task.family, task.train, task.hidden, task.source)
            baseline = synthesize_bool(
                LOGIC_CIRC_DOMAIN,
                bool_task,
                LOGIC_BUDGET,
                False,
                False,
                pool_limit=POOL_LIMIT,
                max_cost=12,
            )
            seed_rows.append(
                logic_row(
                    seed,
                    "LC_G0_BASE",
                    task,
                    baseline.pool[0] if baseline.pool else None,
                    baseline.pool,
                    baseline.ops,
                    baseline.cpu_s,
                    baseline.max_depth,
                    len({candidate for candidate in []}),
                    baseline.nodes,
                    0,
                )
            )

            exact = synthesize_bool_exact(
                LOGIC_CIRC_DOMAIN,
                task.train,
                LOGIC_BUDGET,
                max_cost=12,
                pool_limit=POOL_LIMIT,
                per_mask=6,
                use_binary=True,
            )
            selector_specs = [
                ("LC_EXACT_MIN", exact.candidates[:1], "first"),
                ("LC_EXACT_POOL", exact.candidates, "first"),
                ("LC_EXACT_MDL", exact.candidates, "mdl"),
                ("LC_EXACT_RANDOM", exact.candidates, "random"),
            ]
            for arm, candidates, mode in selector_specs:
                chosen = select_candidate(candidates, mode, seed)
                seed_rows.append(
                    logic_row(
                        seed,
                        arm,
                        task,
                        chosen,
                        candidates,
                        exact.ops,
                        exact.cpu_s,
                        exact.depth,
                        exact.states,
                        exact.nodes,
                        exact.pruned,
                    )
                )

            noboot = synthesize_bool_exact(
                LOGIC_CIRC_DOMAIN,
                task.train,
                LOGIC_BUDGET,
                max_cost=12,
                pool_limit=POOL_LIMIT,
                per_mask=6,
                use_binary=False,
            )
            seed_rows.append(
                logic_row(
                    seed,
                    "LC_EXACT_NOBOOT",
                    task,
                    noboot.candidates[0] if noboot.candidates else None,
                    noboot.candidates,
                    noboot.ops,
                    noboot.cpu_s,
                    noboot.depth,
                    noboot.states,
                    noboot.nodes,
                    noboot.pruned,
                )
            )

        for row in seed_rows:
            row_file.write(json.dumps(row, sort_keys=True) + "\n")
        for arm in sorted({row["arm"] for row in seed_rows}):
            subset = [row for row in seed_rows if row["arm"] == arm]
            summary_file.write(
                json.dumps(
                    {
                        "seed": seed,
                        "domain": "LogicCircDSL",
                        "arm": arm,
                        "n": len(subset),
                        "solved": sum(row["status"] == 1 for row in subset),
                        "wrong": sum(row["status"] == -1 for row in subset),
                        "solve_rate": sum(row["status"] == 1 for row in subset) / len(subset),
                        "wrong_rate": sum(row["status"] == -1 for row in subset) / len(subset),
                        "candidate_tasks": sum(row["candidate_count"] > 0 for row in subset),
                        "hidden_correct_tasks": sum(row["hidden_correct_candidates"] > 0 for row in subset),
                        "mean_unique_programs": sum(row["unique_programs"] for row in subset) / len(subset),
                        "ops": sum(row["ops"] for row in subset),
                        "cpu_s": sum(row["cpu_s"] for row in subset),
                        "mean_depth": sum(row["search_depth"] for row in subset) / len(subset),
                    },
                    sort_keys=True,
                )
                + "\n"
            )

        str_rows = []
        _, str_proc = STR_EDIT_DOMAIN.generate_procedural(seed=seed, n_per_fam=2)
        str_tasks = str_proc + STR_EDIT_DOMAIN.hand_authored_tasks()
        for task in str_tasks:
            baseline = synthesize_v13(
                STR_EDIT_DOMAIN,
                task,
                STR_BUDGET,
                None,
                None,
                MetaEvaluator(mode="first_fit", pool_limit=1),
                use_oe=True,
                use_inverses=True,
                max_cost=5,
            )
            str_rows.append(
                {
                    "seed": seed,
                    "domain": "StrEditDSL",
                    "arm": "SE_G0_BASE",
                    "task_id": task.task_id,
                    "family": task.family,
                    "source": task.source,
                    "status": baseline.status,
                    "train_ok": baseline.train_ok,
                    "hidden_ok": baseline.hidden_ok,
                    "program": baseline.expanded_ast_str,
                    "candidate_count": baseline.pool_size,
                    "unique_programs": baseline.pool_size,
                    "hidden_correct_candidates": 1 if baseline.hidden_ok else 0,
                    "first_hidden_correct": baseline.hidden_ok,
                    "ops": baseline.search_ops,
                    "cpu_s": baseline.search_cpu_s,
                    "search_depth": 0,
                    "states": 0,
                    "nodes": 0,
                    "pruned": 0,
                }
            )
            exact = synthesize_state_exact(
                STR_EDIT_DOMAIN,
                task.train,
                STR_BUDGET,
                max_cost=4,
                pool_limit=POOL_LIMIT,
                per_state=3,
                use_binary=True,
            )
            for arm, mode in [("SE_EXACT_POOL", "first"), ("SE_EXACT_RANDOM", "random")]:
                chosen = select_candidate(exact.candidates, mode, seed)
                train_ok = eval_ok(STR_EDIT_DOMAIN, chosen, task.train) if chosen is not None else False
                hidden_ok = eval_ok(STR_EDIT_DOMAIN, chosen, task.hidden) if chosen is not None else False
                str_rows.append(
                    {
                        "seed": seed,
                        "domain": "StrEditDSL",
                        "arm": arm,
                        "task_id": task.task_id,
                        "family": task.family,
                        "source": task.source,
                        "status": status_from(train_ok, hidden_ok),
                        "train_ok": train_ok,
                        "hidden_ok": hidden_ok,
                        "program": program_string(chosen) if chosen is not None else None,
                        "candidate_count": len(exact.candidates),
                        "unique_programs": len({program_string(item) for item in exact.candidates}),
                        "hidden_correct_candidates": sum(
                            1 for candidate in exact.candidates if eval_ok(STR_EDIT_DOMAIN, candidate, task.hidden)
                        ),
                        "first_hidden_correct": bool(
                            exact.candidates and eval_ok(STR_EDIT_DOMAIN, exact.candidates[0], task.hidden)
                        ),
                        "ops": exact.ops,
                        "cpu_s": exact.cpu_s,
                        "search_depth": exact.depth,
                        "states": exact.states,
                        "nodes": exact.nodes,
                        "pruned": exact.pruned,
                    }
                )

        for row in str_rows:
            row_file.write(json.dumps(row, sort_keys=True) + "\n")
        for arm in sorted({row["arm"] for row in str_rows}):
            subset = [row for row in str_rows if row["arm"] == arm]
            summary_file.write(
                json.dumps(
                    {
                        "seed": seed,
                        "domain": "StrEditDSL",
                        "arm": arm,
                        "n": len(subset),
                        "solved": sum(row["status"] == 1 for row in subset),
                        "wrong": sum(row["status"] == -1 for row in subset),
                        "solve_rate": sum(row["status"] == 1 for row in subset) / len(subset),
                        "wrong_rate": sum(row["status"] == -1 for row in subset) / len(subset),
                        "candidate_tasks": sum(row["candidate_count"] > 0 for row in subset),
                        "hidden_correct_tasks": sum(row["hidden_correct_candidates"] > 0 for row in subset),
                        "mean_unique_programs": sum(row["unique_programs"] for row in subset) / len(subset),
                        "ops": sum(row["ops"] for row in subset),
                        "cpu_s": sum(row["cpu_s"] for row in subset),
                        "mean_depth": sum(row["search_depth"] for row in subset) / len(subset),
                    },
                    sort_keys=True,
                )
                + "\n"
            )

        provenance_file.write(
            json.dumps(
                {
                    "seed": seed,
                    "logic_tasks": len(logic_tasks),
                    "str_tasks": len(str_tasks),
                    "logic_budget": LOGIC_BUDGET,
                    "str_budget": STR_BUDGET,
                    "cpu_s": time.process_time() - seed_start,
                },
                sort_keys=True,
            )
            + "\n"
        )
        print(
            f"seed {seed}: logic exact hidden {sum(row['hidden_correct_candidates'] > 0 for row in seed_rows if row['arm'] == 'LC_EXACT_POOL')}/{len(logic_tasks)} str exact {sum(row['status'] == 1 for row in str_rows if row['arm'] == 'SE_EXACT_POOL')}/{len(str_tasks)}",
            flush=True,
        )

    row_file.close()
    summary_file.close()
    provenance_file.close()
    source_paths = [
        ROOT / "PREREGISTRATION.md",
        ROOT / "PILOT_ADDENDUM.md",
        ROOT / "engine" / "domains.py",
        ROOT / "engine" / "rse3_engine.py",
        ROOT / "engine" / "base_v13_engine.py",
        ROOT / "engine" / "exact_state_engine.py",
        Path(__file__),
    ]
    environment = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": sys.version,
        "platform": platform.platform(),
        "seeds": SEEDS,
        "logic_budget": LOGIC_BUDGET,
        "str_budget": STR_BUDGET,
        "wall_s": time.monotonic() - wall_start,
        "sha256": {path.name: sha256_file(path) for path in source_paths},
    }
    (raw / "rse4_environment.json").write_text(json.dumps(environment, indent=2, sort_keys=True))
    print("DONE", json.dumps(environment["sha256"], sort_keys=True))


if __name__ == "__main__":
    main()
