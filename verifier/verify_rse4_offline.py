#!/usr/bin/env python3
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from domains import LOGIC_CIRC_DOMAIN, STR_EDIT_DOMAIN


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_jsonl(name):
    return [json.loads(line) for line in (ROOT / "raw" / name).open() if line.strip()]


def parse_program(text):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    position = 0

    def parse_expr():
        nonlocal position
        if position >= len(tokens):
            raise ValueError("unexpected end")
        if tokens[position] != "(":
            token = tokens[position]
            position += 1
            return token
        position += 1
        items = []
        while position < len(tokens) and tokens[position] != ")":
            items.append(parse_expr())
        if position >= len(tokens):
            raise ValueError("missing close paren")
        position += 1
        return tuple(items)

    result = parse_expr()
    if position != len(tokens):
        raise ValueError("trailing tokens")
    return result


def source_path(name):
    if name in ("PREREGISTRATION.md", "PILOT_ADDENDUM.md"):
        return ROOT / name
    if name == "run_rse4.py":
        return ROOT / "experiments" / name
    return ROOT / "engine" / name


def main():
    checks = []
    environment = json.loads((ROOT / "raw" / "rse4_environment.json").read_text())
    for name, digest in environment["sha256"].items():
        checks.append(("hash_" + name, sha256_file(source_path(name)) == digest))
    rows = load_jsonl("rse4_rows.jsonl")
    summaries = load_jsonl("rse4_seed_summaries.jsonl")
    provenance = load_jsonl("rse4_provenance.jsonl")
    analysis = json.loads((ROOT / "raw" / "rse4_analysis.json").read_text())
    checks.append(("rows_4254", len(rows) == 4254))
    checks.append(("summaries_90", len(summaries) == 90))
    checks.append(("provenance_10", len(provenance) == 10))
    checks.append(("seeds_161_170", sorted({row["seed"] for row in rows}) == list(range(161, 171))))
    checks.append(("logic_arms_6", len({row["arm"] for row in rows if row["domain"] == "LogicCircDSL"}) == 6))
    checks.append(("str_arms_3", len({row["arm"] for row in rows if row["domain"] == "StrEditDSL"}) == 3))

    domains = {"LogicCircDSL": LOGIC_CIRC_DOMAIN, "StrEditDSL": STR_EDIT_DOMAIN}
    tasks = {}
    for seed in range(161, 171):
        for name, domain in domains.items():
            _, procedural = domain.generate_procedural(seed=seed, n_per_fam=2)
            for task in procedural + domain.hand_authored_tasks():
                tasks[(name, seed, task.task_id)] = task

    mismatches = 0
    parse_failures = 0
    recomputed = 0
    for row in rows:
        domain = domains[row["domain"]]
        task = tasks.get((row["domain"], row["seed"], row["task_id"]))
        if task is None:
            mismatches += 1
            continue
        recomputed += 1
        if row["program"] is None:
            train_ok = False
            hidden_ok = False
        else:
            try:
                node = parse_program(row["program"])
                train_envs = [env for env, _ in task.train]
                train_labels = tuple(label for _, label in task.train)
                hidden_envs = [env for env, _ in task.hidden]
                hidden_labels = tuple(label for _, label in task.hidden)
                train_pred, _ = domain.eval_batch(node, train_envs, None)
                hidden_pred, _ = domain.eval_batch(node, hidden_envs, None)
                train_ok = tuple(train_pred) == train_labels
                hidden_ok = tuple(hidden_pred) == hidden_labels
            except Exception:
                parse_failures += 1
                continue
        status = 1 if train_ok and hidden_ok else (-1 if train_ok else 0)
        if not (row["train_ok"] == train_ok and row["hidden_ok"] == hidden_ok and row["status"] == status):
            mismatches += 1
    checks.append(("all_rows_recomputed", recomputed == len(rows)))
    checks.append(("program_status_match", mismatches == 0))
    checks.append(("program_parse_failures", parse_failures == 0))

    totals = defaultdict(lambda: defaultdict(int))
    for row in rows:
        totals[row["arm"]]["n"] += 1
        totals[row["arm"]]["solved"] += row["status"] == 1
        totals[row["arm"]]["wrong"] += row["status"] == -1
    stats_match = True
    for arm, values in totals.items():
        recorded = analysis["arms"][arm]
        if abs(recorded["solve_rate"] - values["solved"] / values["n"]) > 1e-9:
            stats_match = False
        if abs(recorded["wrong_rate"] - values["wrong"] / values["n"]) > 1e-9:
            stats_match = False
    checks.append(("analysis_arm_rates_match", stats_match))
    checks.append(("no_inheritance_verdict", analysis["inheritance"]["verdict"] == "NO_INHERITANCE"))

    for name, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    passed = sum(1 for _, value in checks if value)
    print(f"VERIFIER {passed}/{len(checks)}")
    if passed != len(checks):
        print("FAILURES", json.dumps([name for name, value in checks if not value]))
        sys.exit(1)


if __name__ == "__main__":
    main()
