#!/usr/bin/env python3
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"


def load_jsonl(name):
    return [json.loads(line) for line in (RAW / name).open() if line.strip()]


def sign_test(differences):
    positives = sum(1 for value in differences if value > 1e-12)
    negatives = sum(1 for value in differences if value < -1e-12)
    n = positives + negatives
    if n == 0:
        return {"positives": positives, "negatives": negatives, "n": n, "p_two_sided": 1.0}
    k = min(positives, negatives)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))
    return {"positives": positives, "negatives": negatives, "n": n, "p_two_sided": p}


def arm_stats(rows):
    by_arm = defaultdict(list)
    for row in rows:
        by_arm[row["arm"]].append(row)
    out = {}
    for arm, subset in by_arm.items():
        n = len(subset)
        solved = sum(row["status"] == 1 for row in subset)
        wrong = sum(row["status"] == -1 for row in subset)
        ops = sum(row["ops"] for row in subset)
        out[arm] = {
            "domain": subset[0]["domain"],
            "n": n,
            "solved": solved,
            "wrong": wrong,
            "solve_rate": solved / n,
            "wrong_rate": wrong / n,
            "candidate_tasks": sum(row["candidate_count"] > 0 for row in subset),
            "hidden_correct_tasks": sum(row["hidden_correct_candidates"] > 0 for row in subset),
            "mean_candidate_count": statistics.fmean(row["candidate_count"] for row in subset),
            "mean_unique_programs": statistics.fmean(row["unique_programs"] for row in subset),
            "ops": ops,
            "cpu_s": sum(row["cpu_s"] for row in subset),
            "mean_search_depth": statistics.fmean(row["search_depth"] for row in subset),
            "solves_per_100k_ops": solved / (ops / 100000) if ops else 0.0,
        }
    return out


def paired(rows, arm_a, arm_b, field):
    by_seed = defaultdict(list)
    for row in rows:
        if row["arm"] in (arm_a, arm_b):
            by_seed[(row["seed"], row["arm"])].append(row)
    seeds = sorted({seed for seed, _ in by_seed})
    values = {}
    for seed in seeds:
        for arm in (arm_a, arm_b):
            subset = by_seed[(seed, arm)]
            if field == "solve":
                values[(seed, arm)] = sum(row["status"] == 1 for row in subset) / len(subset)
            elif field == "wrong":
                values[(seed, arm)] = sum(row["status"] == -1 for row in subset) / len(subset)
            elif field == "hidden_correct":
                values[(seed, arm)] = sum(row["hidden_correct_candidates"] > 0 for row in subset) / len(subset)
            elif field == "cost_adjusted":
                solved = sum(row["status"] == 1 for row in subset)
                ops = sum(row["ops"] for row in subset)
                values[(seed, arm)] = solved / (ops / 100000) if ops else 0.0
            else:
                values[(seed, arm)] = statistics.fmean(row[field] for row in subset)
    differences = [values[(seed, arm_a)] - values[(seed, arm_b)] for seed in seeds]
    return {
        "arm_a": arm_a,
        "arm_b": arm_b,
        "field": field,
        "mean_delta": statistics.fmean(differences),
        "per_seed": {str(seed): values[(seed, arm_a)] - values[(seed, arm_b)] for seed in seeds},
        "sign_test": sign_test(differences),
    }


def main():
    rows = load_jsonl("rse4_rows.jsonl")
    summaries = load_jsonl("rse4_seed_summaries.jsonl")
    provenance = load_jsonl("rse4_provenance.jsonl")
    environment = json.loads((RAW / "rse4_environment.json").read_text())
    stats = arm_stats(rows)
    hypotheses = {
        "H1_candidate_existence": paired(rows, "LC_EXACT_POOL", "LC_G0_BASE", "hidden_correct"),
        "H2_solve_improvement": paired(rows, "LC_EXACT_POOL", "LC_G0_BASE", "solve"),
        "H3_wrong_rate": paired(rows, "LC_EXACT_POOL", "LC_G0_BASE", "wrong"),
        "H4_cost_adjusted": paired(rows, "LC_EXACT_POOL", "LC_G0_BASE", "cost_adjusted"),
        "H5_transfer_solve": paired(rows, "SE_EXACT_POOL", "SE_G0_BASE", "solve"),
        "H5_transfer_wrong": paired(rows, "SE_EXACT_POOL", "SE_G0_BASE", "wrong"),
        "H5_random_control": paired(rows, "SE_EXACT_RANDOM", "SE_EXACT_POOL", "solve"),
    }
    exact = stats["LC_EXACT_POOL"]
    base = stats["LC_G0_BASE"]
    se_exact = stats["SE_EXACT_POOL"]
    se_base = stats["SE_G0_BASE"]
    criteria = {
        "H1": exact["hidden_correct_tasks"] >= 0.50 * exact["n"],
        "H2": hypotheses["H2_solve_improvement"]["mean_delta"] >= 0.10
        and hypotheses["H2_solve_improvement"]["sign_test"]["p_two_sided"] < 0.05,
        "H3": hypotheses["H3_wrong_rate"]["mean_delta"] <= 0.02,
        "H4": exact["solves_per_100k_ops"] >= 2 * base["solves_per_100k_ops"],
        "H5": hypotheses["H5_transfer_solve"]["mean_delta"] >= 0.05
        and hypotheses["H5_transfer_solve"]["sign_test"]["p_two_sided"] < 0.05,
    }
    analysis = {
        "environment": environment,
        "counts": {
            "rows": len(rows),
            "summaries": len(summaries),
            "provenance": len(provenance),
        },
        "arms": stats,
        "hypotheses": hypotheses,
        "criteria": criteria,
        "inheritance": {
            "promote": all(criteria.values()),
            "verdict": "INHERIT" if all(criteria.values()) else "NO_INHERITANCE",
        },
    }
    (RAW / "rse4_analysis.json").write_text(json.dumps(analysis, indent=2, sort_keys=True))
    print(
        json.dumps(
            {
                "arms": {
                    name: {
                        "domain": value["domain"],
                        "solve": round(value["solve_rate"], 4),
                        "wrong": round(value["wrong_rate"], 4),
                        "hidden_tasks": value["hidden_correct_tasks"],
                        "n": value["n"],
                        "ops": value["ops"],
                    }
                    for name, value in stats.items()
                },
                "criteria": criteria,
                "verdict": analysis["inheritance"]["verdict"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
