from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from typing import Any


BOOL_UNARY = {"NOT": lambda a: 1 - a}
BOOL_BINARY = {
    "AND": lambda a, b: a & b,
    "OR": lambda a, b: a | b,
    "XOR": lambda a, b: a ^ b,
    "NAND": lambda a, b: 1 - (a & b),
    "NOR": lambda a, b: 1 - (a | b),
    "IMP": lambda a, b: (1 - a) | b,
}


@dataclass
class ExactResult:
    candidates: list
    ops: int
    cpu_s: float
    states: int
    nodes: int
    pruned: int
    max_cost: int
    depth: int


def pack_bool(values: list) -> int:
    out = 0
    for index, value in enumerate(values):
        out |= (1 if value else 0) << index
    return out


@lru_cache(maxsize=1)
def bool_tables():
    not_table = tuple(255 ^ value for value in range(256))
    binary_tables = {}
    for name, function in BOOL_BINARY.items():
        rows = []
        for x in range(256):
            row = []
            for y in range(256):
                value = 0
                for bit in range(8):
                    value |= function((x >> bit) & 1, (y >> bit) & 1) << bit
                row.append(value)
            rows.append(tuple(row))
        binary_tables[name] = tuple(rows)
    return not_table, binary_tables


@lru_cache(maxsize=None)
def program_string(node: Any) -> str:
    if isinstance(node, str):
        return node
    return "(" + " ".join(program_string(child) for child in node) + ")"


@lru_cache(maxsize=None)
def ast_size(node: Any) -> int:
    if isinstance(node, str):
        return 1
    return 1 + sum(ast_size(child) for child in node[1:])


@lru_cache(maxsize=None)
def ast_depth(node: Any) -> int:
    if isinstance(node, str):
        return 0
    return 1 + max((ast_depth(child) for child in node[1:]), default=0)


def eval_ok(dom: Any, program: Any, pairs: list) -> bool:
    envs = [env for env, _ in pairs]
    labels = tuple(label for _, label in pairs)
    predicted, _ = dom.eval_batch(program, envs, None)
    return tuple(predicted) == labels


def synthesize_bool_exact(
    dom: Any,
    pairs: list,
    op_budget: int,
    max_cost: int = 6,
    pool_limit: int = 8,
    per_mask: int = 4,
    use_binary: bool = True,
) -> ExactResult:
    t0 = time.process_time()
    envs = [env for env, _ in pairs]
    labels = tuple(label for _, label in pairs)
    n_rows = len(envs)
    nmask = (1 << n_rows) - 1
    target = pack_bool(list(labels))
    not_table, binary_tables = bool_tables()
    terminal_names = dom.terminals
    terminal_masks = {
        terminal: pack_bool([1 if env[terminal] else 0 for env in envs])
        for terminal in terminal_names
    }

    expr_op = []
    expr_left = []
    expr_right = []
    expr_mask = []
    expr_cost = []
    by_mask = defaultdict(list)
    by_cost = defaultdict(list)
    seen = set()
    best_cost = {}
    ops = 0
    pruned = 0

    def add(op: str, left: int | None, right: int | None, mask: int, cost: int) -> None:
        nonlocal pruned
        key = (cost, op, left, right)
        if key in seen:
            pruned += 1
            return
        seen.add(key)
        current_best = best_cost.get(mask)
        if current_best is not None and current_best < cost:
            pruned += 1
            return
        if len(by_mask[mask]) >= per_mask:
            pruned += 1
            return
        index = len(expr_op)
        expr_op.append(op)
        expr_left.append(left)
        expr_right.append(right)
        expr_mask.append(mask)
        expr_cost.append(cost)
        by_mask[mask].append(index)
        by_cost[cost].append(index)
        best_cost[mask] = cost if current_best is None else min(current_best, cost)

    for terminal in terminal_names:
        add(terminal, None, None, terminal_masks[terminal], 0)

    for cost in range(1, max_cost + 1):
        if ops >= op_budget:
            break
        for expression in list(by_cost.get(cost - 1, [])):
            if ops >= op_budget:
                break
            ops += n_rows
            mask = not_table[expr_mask[expression]] & nmask
            add("NOT", expression, None, mask, cost)
        if not use_binary:
            continue
        for left_cost in range(0, cost):
            right_cost = cost - 1 - left_cost
            left_expressions = list(by_cost.get(left_cost, []))
            right_expressions = list(by_cost.get(right_cost, []))
            for op_name, table in binary_tables.items():
                if ops >= op_budget:
                    break
                for left in left_expressions:
                    if ops >= op_budget:
                        break
                    left_mask = expr_mask[left]
                    row = table[left_mask]
                    for right in right_expressions:
                        if ops >= op_budget:
                            break
                        ops += n_rows
                        mask = row[expr_mask[right]] & nmask
                        add(op_name, left, right, mask, cost)

    expressions = sorted(by_mask.get(target, []), key=lambda index: (expr_cost[index], index))
    candidates = []
    candidate_keys = set()
    for expression in expressions:
        program = reconstruct(expr_op, expr_left, expr_right, expression)
        key = program_string(program)
        if key in candidate_keys:
            continue
        candidate_keys.add(key)
        candidates.append(program)
        if len(candidates) >= pool_limit:
            break

    depth = max((expr_cost[index] for index in expressions), default=0)
    return ExactResult(
        candidates=candidates,
        ops=ops,
        cpu_s=time.process_time() - t0,
        states=len(by_mask),
        nodes=len(expr_op),
        pruned=pruned,
        max_cost=max_cost,
        depth=depth,
    )


def reconstruct(expr_op, expr_left, expr_right, index):
    if expr_left[index] is None:
        return expr_op[index]
    if expr_right[index] is None:
        return (expr_op[index], reconstruct(expr_op, expr_left, expr_right, expr_left[index]))
    return (
        expr_op[index],
        reconstruct(expr_op, expr_left, expr_right, expr_left[index]),
        reconstruct(expr_op, expr_left, expr_right, expr_right[index]),
    )


def synthesize_state_exact(
    dom: Any,
    pairs: list,
    op_budget: int,
    max_cost: int = 4,
    pool_limit: int = 8,
    per_state: int = 3,
    max_states: int = 4096,
    use_binary: bool = True,
) -> ExactResult:
    t0 = time.process_time()
    envs = [env for env, _ in pairs]
    target = tuple(label for _, label in pairs)
    n_rows = len(envs)
    expr_op = []
    expr_left = []
    expr_right = []
    expr_state = []
    expr_cost = []
    by_state = defaultdict(list)
    by_cost = defaultdict(list)
    seen = set()
    best_cost = {}
    ops = 0
    pruned = 0

    def add(op: str, left: int | None, right: int | None, state: tuple, cost: int) -> None:
        nonlocal pruned
        key = (cost, op, left, right)
        if key in seen:
            pruned += 1
            return
        seen.add(key)
        current_best = best_cost.get(state)
        if current_best is not None and current_best < cost:
            pruned += 1
            return
        if len(by_state[state]) >= per_state:
            pruned += 1
            return
        if state not in by_state and len(by_state) >= max_states:
            pruned += 1
            return
        index = len(expr_op)
        expr_op.append(op)
        expr_left.append(left)
        expr_right.append(right)
        expr_state.append(state)
        expr_cost.append(cost)
        by_state[state].append(index)
        by_cost[cost].append(index)
        best_cost[state] = cost if current_best is None else min(current_best, cost)

    for terminal in dom.terminals:
        state = tuple(env[terminal] for env in envs)
        add(terminal, None, None, state, 0)

    for cost in range(1, max_cost + 1):
        if ops >= op_budget:
            break
        for expression in list(by_cost.get(cost - 1, [])):
            if ops >= op_budget:
                break
            state = expr_state[expression]
            for op_name, function in dom.unary_ops.items():
                if ops >= op_budget:
                    break
                ops += n_rows
                new_state = tuple(function(value) for value in state)
                add(op_name, expression, None, new_state, cost)
        if not use_binary:
            continue
        for left_cost in range(0, cost):
            right_cost = cost - 1 - left_cost
            left_expressions = list(by_cost.get(left_cost, []))
            right_expressions = list(by_cost.get(right_cost, []))
            for op_name, function in dom.binary_ops.items():
                if ops >= op_budget:
                    break
                for left in left_expressions:
                    if ops >= op_budget:
                        break
                    for right in right_expressions:
                        if ops >= op_budget:
                            break
                        ops += n_rows
                        new_state = tuple(function(a, b) for a, b in zip(expr_state[left], expr_state[right]))
                        add(op_name, left, right, new_state, cost)

    expressions = sorted(by_state.get(target, []), key=lambda index: (expr_cost[index], index))
    candidates = []
    candidate_keys = set()
    for expression in expressions:
        program = reconstruct(expr_op, expr_left, expr_right, expression)
        key = program_string(program)
        if key in candidate_keys:
            continue
        candidate_keys.add(key)
        candidates.append(program)
        if len(candidates) >= pool_limit:
            break

    depth = max((expr_cost[index] for index in expressions), default=0)
    return ExactResult(
        candidates=candidates,
        ops=ops,
        cpu_s=time.process_time() - t0,
        states=len(by_state),
        nodes=len(expr_op),
        pruned=pruned,
        max_cost=max_cost,
        depth=depth,
    )


def select_candidate(candidates: list, mode: str, seed: int = 0):
    if not candidates:
        return None
    if mode == "first":
        return candidates[0]
    if mode == "mdl":
        return min(candidates, key=lambda node: (ast_size(node), ast_depth(node), program_string(node)))
    if mode == "random":
        import random
        return random.Random(seed + 991).choice(candidates)
    return candidates[0]
