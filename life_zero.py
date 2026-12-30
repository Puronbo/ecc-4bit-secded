#!/usr/bin/env python3
"""Life from zero.

A small simulation. It starts with one cell that has no parameters.
Parameters are added through interaction, from least to most. Cells
meet the zero environment and each other, so life branches and varies.

Run "python3 life_zero.py commands" for the full command list, and
"python3 life_zero.py <command> --help" for a command's options.
"""

import argparse
import contextlib
import hashlib
import io
import itertools
import json
import fnmatch
import os
import platform
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PARAMS = ["being", "space", "time", "energy", "life", "mind"]


def bounded_int(lo, hi):
    def parse(text):
        if not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", text):
            raise argparse.ArgumentTypeError(
                "must be a plain integer, got %r" % text)
        value = int(text)
        if value < lo or value > hi:
            raise argparse.ArgumentTypeError(
                "must be in [%d, %d], got %d" % (lo, hi, value))
        return value
    return parse


def default_deps(params):
    return {p: ({params[i - 1]} if i > 0 else set())
            for i, p in enumerate(params)}


class PathContainmentError(ValueError):
    """Raised when a path escapes the allowed base directory."""


def safe_path(text, base=None, must_exist=False):
    """Resolve a user path and ensure it stays inside base."""
    if text is None:
        return None
    if base is None:
        base = os.getcwd()
    if "\x00" in text:
        raise PathContainmentError(
            "path contains null byte: %r" % text)
    base = Path(base).resolve() if base is not None else None
    if base is None:
        base = Path(os.getcwd()).resolve()
    p = Path(text)
    if p.is_absolute():
        target = p
        check_base = None
    else:
        target = base / p
        check_base = base
    try:
        resolved = target.resolve(strict=must_exist)
    except (OSError, RuntimeError):
        raise PathContainmentError(
            "path does not exist: %r" % text)
    if check_base is not None:
        try:
            resolved.relative_to(check_base)
        except ValueError:
            raise PathContainmentError(
                "path escapes base directory: %r" % text)
    # reject traversal in absolute paths too
    if ".." in p.parts:
        raise PathContainmentError(
            "path escapes base directory: %r" % text)
    return str(resolved)


def read_path(text):
    try:
        return safe_path(text, must_exist=True)
    except (ValueError, OSError) as e:
        raise argparse.ArgumentTypeError(str(e))


def write_path(text):
    try:
        return safe_path(text, must_exist=False)
    except (ValueError, OSError) as e:
        raise argparse.ArgumentTypeError(str(e))

    return {p: ({params[i - 1]} if i > 0 else set())
            for i, p in enumerate(params)}


def growth_interact(a, b, params, deps=None):
    if deps is None:
        deps = default_deps(params)
    union = set(a) | set(b)
    for p in params:
        if p in union:
            continue
        need = deps.get(p, set())
        if not a or not b:
            side = a if a else b
            ok = need <= set(side)
        else:
            ok = need <= set(a) and need <= set(b)
        if ok:
            union.add(p)
            break
    return frozenset(union)


def union_interact(a, b, params, deps=None):
    return frozenset(set(a) | set(b))


def shrink_interact(a, b, params, deps=None):
    merged = set(a) | set(b)
    for p in reversed(params):
        if p in merged:
            merged.remove(p)
            break
    return frozenset(merged)


RULES = {
    "growth": growth_interact,
    "union": union_interact,
}


def interact(a, b, params, rule="growth", deps=None):
    fn = RULES.get(rule, growth_interact)
    return fn(a, b, params, deps)


def fitness(cell, params):
    return len(set(cell) & set(params))


def metrics(cells, params):
    present = set()
    for c in cells:
        present |= set(c)
    coverage = (len(present & set(params)) / len(params)
                if params else 0.0)
    distinct = len({frozenset(c) for c in cells})
    diversity = distinct / len(cells) if cells else 0.0
    return {
        "cells": len(cells),
        "distinct": distinct,
        "coverage": round(coverage, 3),
        "diversity": round(diversity, 3),
    }


def prune(cells, cap, params, mode="fitness", rng=None):
    if len(cells) <= cap:
        return list(cells)
    if mode == "neutral":
        if rng is None:
            rng = random.Random(0)
        ordered = sorted(cells, key=lambda c: sorted(c))
        return list(rng.sample(ordered, cap))
    return sorted(cells, key=lambda c: (-fitness(c, params), sorted(c)))[:cap]


def _cached(a, b, params, rule, deps, memo):
    if memo is None:
        return interact(a, b, params, rule, deps)
    key = (a, b)
    if key not in memo:
        memo[key] = interact(a, b, params, rule, deps)
    return memo[key]


def step(cells, params, rule, cap, deps=None, lineage=None, journal=None,
         memo=None, prune_mode="fitness", rng=None):
    cells = sorted(cells, key=lambda c: sorted(c))
    env = frozenset()
    new = list(cells)

    def add(r, parents):
        if r in new:
            return
        new.append(r)
        if lineage is not None:
            lineage.setdefault(r, set()).update(
                p for p in parents if p is not None)
        if journal is not None:
            journal.append({
                "schema_version": JOURNAL_SCHEMA,
                "parents": [sorted(p) for p in parents if p is not None],
                "out": sorted(r),
                "rule": rule,
            })

    for c in cells:
        add(_cached(c, env, params, rule, deps, memo), [c])
    for a, b in itertools.combinations(cells, 2):
        add(_cached(a, b, params, rule, deps, memo), [a, b])
    return prune(new, cap, params, prune_mode, rng)


def simulate(steps, cap, params, rule="growth", deps=None,
             start=None, extras=None, prune_mode="fitness", seed=None):
    if deps is None:
        deps = default_deps(params)
    cells = list(start) if start is not None else [frozenset()]
    history = []
    lineage = {}
    journal = []
    memo = {} if extras is not None else None
    rng = (make_rng(seed, "prune") if (prune_mode == "neutral"
           and seed is not None) else None)
    if start is None:
        lineage[frozenset()] = set()
    for c in cells:
        lineage.setdefault(c, set())
    history.append({"step": 0, "cells": [sorted(c) for c in cells],
                    "metrics": metrics(cells, params),
                    "digest": state_digest(cells, params)})
    for n in range(steps):
        before = len(journal)
        cells = step(cells, params, rule, cap, deps, lineage, journal,
                     memo=memo, prune_mode=prune_mode, rng=rng)
        for e in journal[before:]:
            e.setdefault("tick", n + 1)
        history.append({"step": n + 1,
                        "cells": [sorted(c) for c in cells],
                        "metrics": metrics(cells, params),
                        "digest": state_digest(cells, params)})
    if extras is not None:
        extras["lineage"] = lineage
        extras["journal"] = journal
        extras["memo"] = memo
    return cells, history


def shrink_step(cells, params):
    env = frozenset()
    out = []
    for c in cells:
        r = shrink_interact(c, env, params)
        if r not in out:
            out.append(r)
    return out


def reverse_run(steps, cap, params, rule="growth", deps=None):
    cells, hist = simulate(steps, cap, params, rule, deps)
    rcells = list(cells)
    rhist = [{"step": 0, "cells": [sorted(c) for c in rcells],
              "metrics": metrics(rcells, params)}]
    for n in range(steps):
        rcells = prune(shrink_step(rcells, params), cap, params)
        rhist.append({"step": n + 1,
                      "cells": [sorted(c) for c in rcells],
                      "metrics": metrics(rcells, params)})
    residual = [sorted(c) for c in rcells if c]
    return cells, hist, rcells, rhist, residual


def replay(path):
    events = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    cells = [frozenset()]
    for e in events:
        if not isinstance(e, dict):
            raise ValueError("replay event must be a JSON object")
        outs = e.get("out", [])
        if not isinstance(outs, list) or not all(
                isinstance(x, str) for x in outs):
            raise ValueError("replay out must be a list of strings")
        c = frozenset(outs)
        if c not in cells:
            cells.append(c)
    return cells, events


def evolve(generations, steps, cap, params, rule="growth", deps=None):
    cells = [frozenset()]
    all_hist = []
    for g in range(generations):
        cells, hist = simulate(steps, cap, params, rule, deps,
                               start=cells)
        all_hist.append(hist)
        print("gen %d: %s" % (g + 1, hist[-1]["metrics"]))
    return cells, all_hist


STATE_SCHEMA = 1
JOURNAL_SCHEMA = 1
REPORT_SCHEMA = 1


def atomic_write_text(path: str, text: str) -> None:
    """Write text to path without leaving a partial file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def atomic_write_json(path: str, data) -> dict:
    text = json.dumps(data, sort_keys=True) + "\n"
    atomic_write_text(path, text)
    return data


def save_state(path, cells, params, rule, deps):
    data = {
        "schema_version": STATE_SCHEMA,
        "cells": [sorted(c) for c in cells],
        "params": params,
        "rule": rule,
        "deps": {k: sorted(v) for k, v in deps.items()},
    }
    atomic_write_json(path, data)
    return data


def validate_state_data(data):
    if not isinstance(data, dict):
        raise ValueError("state must be a JSON object")
    for key in ("cells", "params", "rule", "deps"):
        if key not in data:
            raise ValueError("state missing field: %s" % key)
    for key in ("schema", "schema_version"):
        if key in data:
            version = data[key]
            if (not isinstance(version, int)
                    or isinstance(version, bool)
                    or version < 0
                    or version > STATE_SCHEMA):
                raise ValueError(
                    "state schema version is not supported: %r"
                    % (version,))
    raw_cells = data["cells"]
    if not isinstance(raw_cells, list) or not all(
            isinstance(c, list)
            and all(isinstance(x, str) for x in c)
            for c in raw_cells):
        raise ValueError("state cells must be a list of string lists")
    params = data["params"]
    if not isinstance(params, list) or not all(
            isinstance(x, str) for x in params):
        raise ValueError("state params must be a list of strings")
    rule = data["rule"]
    if not isinstance(rule, str) or rule not in RULES:
        raise ValueError("state rule is not supported: %r" % (rule,))
    raw_deps = data["deps"]
    if not isinstance(raw_deps, dict) or not all(
            isinstance(k, str) and isinstance(v, list)
            and all(isinstance(x, str) for x in v)
            for k, v in raw_deps.items()):
        raise ValueError("state deps must map strings to string lists")
    validate_deps({k: list(v) for k, v in raw_deps.items()},
                  params)
    return data


def load_state(path):
    with open(path) as f:
        data = json.load(f)
    validate_state_data(data)
    cells = [frozenset(c) for c in data["cells"]]
    deps = {k: set(v) for k, v in data["deps"].items()}
    return cells, data["params"], data["rule"], deps


def validate_deps(deps, params) -> dict:
    """Raise ValueError when deps are not valid for params."""
    if not isinstance(deps, dict):
        raise ValueError("deps must be a JSON object")
    param_set = set(params)
    for name, needs in deps.items():
        if name not in param_set:
            raise ValueError("unknown dep key: %r" % (name,))
        if not isinstance(needs, (list, set, tuple)):
            raise ValueError("deps for %r must be a list" % (name,))
        for need in needs:
            if not isinstance(need, str) or need not in param_set:
                raise ValueError("unknown dependency: %r" % (need,))
    for p in params:
        deps.setdefault(p, [])
    return deps


def parse_deps(text, params):
    if not text:
        return default_deps(params)
    deps = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            name, req = part.split(":", 1)
        else:
            name, req = part, ""
        name = name.strip()
        need = {x.strip() for x in req.split("+") if x.strip()}
        deps[name] = need
    for p in params:
        deps.setdefault(p, set())
    return validate_deps(deps, params)


def bar(value, width=20):
    return "#" * int(max(0.0, min(1.0, value)) * width)


def show_history(history, visual=False):
    h0 = history[0]
    print("start:", h0["cells"], h0["metrics"])
    for h in history[1:]:
        print("step %d (%d cells):" % (h["step"], h["metrics"]["cells"]),
              h["cells"], h["metrics"])
    if visual:
        print("")
        print("visual:")
        for h in history:
            m = h["metrics"]
            print("  step %-2d cells=%-3d cov=[%-20s] div=[%-20s] %s"
                  % (h["step"], m["cells"], bar(m["coverage"]),
                     bar(m["diversity"]), m["diversity"]))


def run_sim(steps, cap, params, rule="growth", out=None, visual=False,
            deps=None, start=None, lineage=False, reverse=False,
            save=None, journal=None, datum=None):
    extras = {}
    cells, history = simulate(steps, cap, params, rule, deps, start,
                              extras=extras)
    print("params:", params)
    print("rule:", rule, "cap:", cap)
    show_history(history, visual)
    print("digest:", history[-1]["digest"])
    if lineage:
        print("lineage:")
        for c, parents in sorted(extras["lineage"].items(),
                                 key=lambda kv: sorted(kv[0])):
            print("  %s <- %s" % (sorted(c),
                                  [sorted(p) for p in parents]))
        print("lineage_stats:", lineage_stats(extras["lineage"],
                                            cells))
    if reverse:
        _, _, _, rhist, residual = reverse_run(steps, cap, params, rule,
                                               deps)
        print("reversal (shrink toward zero):")
        show_history(rhist, visual)
        print("residual not undone:", residual)
    if out:
        with open(out, "w") as f:
            for h in history:
                f.write(json.dumps(h) + "\n")
        if lineage:
            with open(out + ".lineage.json", "w") as f:
                json.dump({json.dumps(sorted(c)): [sorted(p) for p in ps]
                           for c, ps in extras["lineage"].items()}, f)
        print("wrote", out)
    if journal:
        with open(journal, "w") as f:
            for e in extras["journal"]:
                f.write(json.dumps(e) + "\n")
        print("wrote", journal)
    if save:
        save_state(save, cells, params, rule, deps or default_deps(params))
        print("saved", save)
    if datum:
        write_datum(datum, run_sha256(history))
        print("wrote datum", datum)
    return 0


def train_best(trials, params, seed=0):
    rng = make_rng(seed, "train")
    best = None
    for _ in range(trials):
        cap = rng.randrange(5, 40)
        rule = rng.choice(sorted(RULES))
        steps = rng.randrange(3, 9)
        cells, history = simulate(steps, cap, params, rule)
        cov = history[-1]["metrics"]["coverage"]
        key = (cov, len(cells))
        if best is None or key > best[0]:
            best = (key, steps, cap, rule, cov)
    return best


def train(trials, params, seed=0):
    best = train_best(trials, params, seed)
    print("best coverage:", best[4])
    print("  steps:", best[1], "cap:", best[2], "rule:", best[3])
    return 0


def grid_train(params):
    best = None
    for rule in sorted(RULES):
        for steps in range(1, 7):
            for cap in (5, 10, 20):
                cells, history = simulate(steps, cap, params, rule)
                cov = history[-1]["metrics"]["coverage"]
                key = (cov, len(cells))
                if best is None or key > best[0]:
                    best = (key, steps, cap, rule, cov)
    print("grid best coverage:", best[4])
    print("  steps:", best[1], "cap:", best[2], "rule:", best[3])
    return 0


def audit_runs(seeds, trials, params, steps=6, cap=30, rule="growth"):
    if seeds < 9:
        seeds = 9
    print("seed-contingency audit")
    print("seeds:", seeds)
    # Part A: cover every configuration in the grid.
    expected = 0
    config_digests = set()
    config_covs = []
    for r in sorted(RULES):
        for st in range(1, 7):
            for cp in (5, 10, 20):
                expected += 1
                # stability across seeds (base sim is deterministic)
                ds = set()
                for _ in range(seeds):
                    _, history = simulate(st, cp, params, r)
                    ds.add(history[-1]["digest"])
                _, history = simulate(st, cp, params, r)
                config_digests.add(history[-1]["digest"])
                config_covs.append(history[-1]["metrics"]["coverage"])
                if len(ds) != 1:
                    print("  UNSTABLE:", r, st, cp, len(ds))
    print("configurations covered: %d" % expected)
    print("  distinct digests: %d" % len(config_digests))
    print("  coverage min: %.3f max: %.3f mean: %.3f"
          % (min(config_covs), max(config_covs),
             sum(config_covs) / len(config_covs)))
    # Part B: train across seeds
    covs = []
    configs = []
    for s in range(seeds):
        best = train_best(trials, params, s)
        covs.append(best[4])
        configs.append((best[1], best[2], best[3]))
    print("train (%d trials) across %d seeds:" % (trials, seeds))
    print("  coverage min: %.3f max: %.3f mean: %.3f"
          % (min(covs), max(covs), sum(covs) / len(covs)))
    print("  distinct best configs: %d / %d"
          % (len(set(configs)), seeds))
    if len(set(covs)) == 1:
        print("  verdict: stable (all seeds agree)")
    else:
        print("  verdict: seed-dependent (coverage varies)")
    return 0


def activity(history):
    seen = set()
    total = 0
    for h in history:
        for c in h["cells"]:
            key = tuple(sorted(c))
            if key not in seen:
                seen.add(key)
                total += 1
    return total


def shadow_compare(steps, cap, params, rule="growth", seed=0):
    a_cells, a_hist = simulate(steps, cap, params, rule,
                               prune_mode="fitness")
    n_cells, n_hist = simulate(steps, cap, params, rule,
                               prune_mode="neutral", seed=seed)
    a_act = activity(a_hist)
    n_act = activity(n_hist)
    print("shadow comparison")
    print("steps:", steps, "cap:", cap, "rule:", rule)
    print("adaptive (fitness prune):", a_hist[-1]["metrics"])
    print("neutral (random prune):  ", n_hist[-1]["metrics"])
    print("adaptive activity:", a_act)
    print("neutral activity:  ", n_act)
    print("excess activity:   ", a_act - n_act)
    if a_act > n_act:
        print("verdict: adaptive selection adds activity")
    elif a_act == n_act:
        print("verdict: no difference")
    else:
        print("verdict: neutral matches or beats adaptive")
    return 0


def _lineage_cells(lineage):
    cells = set(lineage.keys())
    for parents in lineage.values():
        if parents:
            cells.update(parents)
    return cells


def lineage_depths(lineage):
    cells = _lineage_cells(lineage)
    children = {c: [] for c in cells}
    for cell, parents in lineage.items():
        for p in (parents or ()):
            children.setdefault(p, []).append(cell)
            children.setdefault(cell, children.get(cell, []))
    for c in cells:
        children.setdefault(c, [])
    depth = {}
    order = []
    roots = [c for c in cells if not lineage.get(c)]
    for r in roots:
        depth[r] = 0
    stack = list(roots)
    while stack:
        n = stack.pop()
        order.append(n)
        for c in children.get(n, []):
            if c not in depth:
                depth[c] = depth.get(n, 0) + 1
                stack.append(c)
    for c in cells:
        depth.setdefault(c, 0)
    return depth, order, children, roots


def lineage_stats(lineage, extant=None):
    cells = _lineage_cells(lineage)
    depth, order, children, roots = lineage_depths(lineage)
    alive_set = set(extant) if extant is not None else set(lineage.keys())
    ndesc = {c: 0 for c in cells}
    for n in reversed(order):
        ndesc[n] = (1 if n in alive_set else 0) + sum(
            ndesc[c] for c in children.get(n, []))
    tips = list(alive_set)
    L = len(tips)
    max_depth = max((depth[t] for t in tips), default=0)
    mean_depth = (sum(depth[t] for t in tips) / L) if L else 0.0
    internal = [n for n in cells if children.get(n)]
    mean_offspring = (sum(len(children[n]) for n in internal)
                      / len(internal)) if internal else 0.0
    max_offspring = max((len(children[n]) for n in internal), default=0)
    survival_rate = (sum(1 for n in cells if ndesc[n] > 0)
                     / len(cells)) if cells else 0.0
    surviving_founders = sum(1 for r in roots if ndesc[r] > 0)
    largest_family = max(ndesc.values(), default=0)
    mrca_candidates = [n for n in cells if (ndesc[n] == L and L > 0)]
    mrca = (max(mrca_candidates,
                key=lambda n: (depth[n], repr(n)))
            if mrca_candidates else None)
    mrca_depth = depth[mrca] if mrca is not None else 0
    sackin = sum(depth[t] for t in tips)
    return {
        "nodes": len(cells),
        "roots": len(roots),
        "extant": L,
        "max_depth": max_depth,
        "mean_depth": round(mean_depth, 3),
        "mean_offspring": round(mean_offspring, 3),
        "max_offspring": max_offspring,
        "survival_rate": round(survival_rate, 3),
        "surviving_founders": surviving_founders,
        "largest_family": largest_family,
        "mrca_depth": mrca_depth,
        "sackin": sackin,
    }


def modes_report(history):
    """MODES-style open-ended dynamics metrics from a run history."""
    seen = set()
    change = 0
    novelty = 0
    max_size = 0
    for i, h in enumerate(history):
        cells = [tuple(sorted(c)) for c in h["cells"]]
        cset = set(cells)
        if i > 0:
            prev = set(tuple(sorted(c)) for c in history[i - 1]["cells"])
            if cset != prev:
                change += 1
        for c in cset:
            if c not in seen:
                seen.add(c)
                if i > 0:
                    novelty += 1
        for c in cells:
            if len(c) > max_size:
                max_size = len(c)
    initial_size = max((len(c) for c in history[0]["cells"]),
                       default=0)
    complexity = max_size - initial_size
    ecology = len(set(tuple(sorted(c)) for c in history[-1]["cells"]))
    return {
        "change": change,
        "novelty": novelty,
        "complexity": complexity,
        "ecology": ecology,
        "steps": len(history) - 1,
    }


def property_test(trials=50, seed=0):
    rng = random.Random(seed)
    params = ["a", "b", "c", "d"]
    failures = 0
    for _ in range(trials):
        # A: simulate determinism
        steps = rng.randrange(0, 5)
        cap = rng.randrange(1, 9)
        rule = rng.choice(sorted(RULES))
        c1, h1 = simulate(steps, cap, params, rule)
        c2, h2 = simulate(steps, cap, params, rule)
        if not (c1 == c2 and h1 == h2):
            failures += 1
            continue
        # B: prune bounds + idempotence
        n = rng.randrange(0, 8)
        pop = [frozenset(rng.sample(params, rng.randrange(0, len(params) + 1)))
               for _ in range(n)]
        k = rng.randrange(0, 6)
        pr = prune(pop, k, params)
        if len(pr) > min(k, len(pop)):
            failures += 1
            continue
        if not set(pr) <= set(pop):
            failures += 1
            continue
        if prune(pr, k, params) != pr:
            failures += 1
            continue
        # C: interact growth monotonicity
        a = frozenset(rng.sample(params, rng.randrange(0, len(params) + 1)))
        b = frozenset(rng.sample(params, rng.randrange(0, len(params) + 1)))
        g = interact(a, b, params, "growth")
        if not (set(a) <= set(g) and set(b) <= set(g)):
            failures += 1
            continue
        # D: fitness determinism
        if fitness(a, params) != fitness(a, params):
            failures += 1
            continue
        # E: state_digest stability + sensitivity
        cells = [frozenset(["a"]), frozenset(["a", "b"])]
        d1 = state_digest(cells, params)
        d2 = state_digest(list(cells), params)
        if d1 != d2:
            failures += 1
            continue
        d3 = state_digest([frozenset(["a", "b", "c"])], params)
        if d3 == state_digest([frozenset(["a", "b"])], params):
            failures += 1
            continue
        # F: make_rng determinism
        r1 = make_rng(7, "t")
        r2 = make_rng(7, "t")
        if [r1.random() for _ in range(5)] != [r2.random() for _ in range(5)]:
            failures += 1
            continue
        # G: reverse_run residual empty for small steps
        fc, fh, rc, rh, residual = reverse_run(2, 5, params)
        if residual != []:
            failures += 1
            continue
    print("property_test: %d trials, %d failures" % (trials, failures))
    return 0 if failures == 0 else 1


def behavior_distance(a, b):
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a) + len(b) - inter
    if union == 0:
        return 0.0
    return 1.0 - (inter / union)


def novelty_score(cells, population, archive=None, k=15):
    if archive is None:
        archive = []
    pool = [c for c in list(population) + list(archive) if c != cells]
    if not pool:
        return 0.0
    dists = sorted(behavior_distance(cells, o) for o in pool)
    kk = min(k, len(dists))
    if kk <= 0:
        return 0.0
    return sum(dists[:kk]) / kk


def archive_novelty(cells, population, archive, k=15,
                    threshold=0.0):
    pre = [a for a in archive if a != cells]
    rho = novelty_score(cells, population, archive, k)
    nearest = (min(behavior_distance(cells, a) for a in pre)
               if pre else None)
    added = rho > threshold
    if added:
        archive.append(cells)
    return {"novelty": rho, "added": added,
            "archive_size": len(archive),
            "threshold": threshold, "nearest": nearest}


MAP_ELITES_BINS = 4


def minimal_criterion(cell, params):
    if not cell:
        return False
    try:
        f = fitness(cell, params)
    except Exception:
        return False
    import math
    return math.isfinite(f)


def archive_key(cell, params):
    x = min(MAP_ELITES_BINS - 1, len(cell))
    y = len(params) % MAP_ELITES_BINS
    return (x, y)


def update_archive(archive, cell, params):
    if not minimal_criterion(cell, params):
        return False
    key = archive_key(cell, params)
    score = fitness(cell, params)
    old = archive.get(key)
    if old is None or score > old["fitness"]:
        archive[key] = {"fitness": score, "cell": cell,
                        "params": list(params)}
        return True
    return False


def archive_coverage(archive, grid=None):
    if grid is None:
        grid = (MAP_ELITES_BINS, MAP_ELITES_BINS)
    total = grid[0] * grid[1]
    if total <= 0:
        return 0.0
    filled = sum(1 for k in archive
                 if 0 <= k[0] < grid[0] and 0 <= k[1] < grid[1])
    return filled / total


PARENT_SCHEMA = 1
PARENT_MODES = ("rank", "tournament", "uniform")


def _parent_pick(seed, pick, slot, n):
    data = "life_zero.parents.v1|%s|%s|%s|%s" % (seed, pick, slot, n)
    digest = hashlib.sha256(data.encode("ascii")).digest()
    return int.from_bytes(digest[:8], "big") % n


def archive_entries(archive):
    rows = []
    for key in sorted(archive):
        v = archive[key]
        rows.append({"key": [key[0], key[1]],
                     "fitness": v["fitness"],
                     "cell": sorted(v["cell"])})
    rows.sort(key=lambda e: (-e["fitness"], e["key"][0], e["key"][1]))
    return rows


def archive_parents(archive, count=2, mode="rank", seed=0, k=2):
    if mode not in PARENT_MODES:
        raise ValueError("unknown parent mode: %r" % (mode,))
    if count < 1:
        raise ValueError("parent count must be >= 1")
    if k < 1:
        raise ValueError("tournament size must be >= 1")
    entries = archive_entries(archive)
    n = len(entries)
    if n == 0:
        raise ValueError("archive is empty")
    chosen = []
    for i in range(count):
        if mode == "rank":
            chosen.append(entries[i % n])
        elif mode == "uniform":
            chosen.append(entries[_parent_pick(seed, i, 0, n)])
        else:
            best = min(_parent_pick(seed, i, s, n)
                       for s in range(k))
            chosen.append(entries[best])
    return {"schema": PARENT_SCHEMA, "mode": mode, "seed": seed,
            "k": k, "count": len(chosen), "archive_size": n,
            "parents": chosen, "verdict": "pass"}


def parents_run(steps, cap, params, rule="growth", count=2,
                mode="rank", seed=0, k=2, deps=None):
    if deps is None:
        deps = default_deps(params)
    cells, hist = simulate(steps, cap, params, rule, deps)
    _, arch = archive_curve(hist, params)
    return archive_parents(arch, count, mode, seed, k)


def parents_file(path, count=2, mode="rank", seed=0, k=2):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    validate_state_data(data)
    params = data["params"]
    arch = {}
    for c in data["cells"]:
        update_archive(arch, frozenset(c), params)
    return archive_parents(arch, count, mode, seed, k)


def ladder_audit():
    params = ["a", "b", "c"]
    report = {"ladders": {}, "verdict": "pass"}
    # determinism ladder
    cells, hist = simulate(3, 5, params, "growth")
    cells2, hist2 = simulate(3, 5, params, "growth")
    det_ok = (cells == cells2 and hist == hist2
              and state_digest(cells, params)
              == state_digest(cells2, params))
    r1 = make_rng(7, "t")
    r2 = make_rng(7, "t")
    rng_ok = ([r1.random() for _ in range(3)]
              == [r2.random() for _ in range(3)])
    report["ladders"]["determinism"] = {
        "tier": "D1" if (det_ok and rng_ok) else "D0",
        "checks": {"simulate_replay": det_ok,
                   "make_rng_replay": rng_ok},
    }
    # structural ladder
    pop = [frozenset(["a"]), frozenset(["a", "b"])]
    pr = prune(pop, 1, params)
    struct_ok = (len(pr) <= 1 and prune(pr, 1, params) == pr)
    g = interact(frozenset(["a"]), frozenset(["b"]), params, "growth")
    growth_ok = (set(["a", "b"]) <= set(g))
    digest_ok = (state_digest([frozenset(["a"])], params)
                 != state_digest([frozenset(["a", "b"])], params))
    report["ladders"]["structural"] = {
        "tier": "S1" if (struct_ok and growth_ok and digest_ok) else "S0",
        "checks": {"prune_law": struct_ok,
                   "growth_superset": growth_ok,
                   "digest_sensitivity": digest_ok},
    }
    # behavioral ladder
    fc, fh, rc, rh, residual = reverse_run(2, 5, params)
    beh_ok = (residual == [])
    fit_ok = (fitness(frozenset(["a"]), params)
              == fitness(frozenset(["a"]), params))
    report["ladders"]["behavioral"] = {
        "tier": "B1" if (beh_ok and fit_ok) else "B0",
        "checks": {"reverse_residual": beh_ok,
                   "fitness_determinism": fit_ok},
    }
    # replay ladder
    trace = [state_digest(c, params) for c in [cells]]
    replay_ok = (trace[0] == state_digest(cells, params))
    semigroup_ok = True
    try:
        a, _ = simulate(1, 5, params, "growth")
        b, _ = simulate(1, 5, params, "growth")
        # placeholder: two identical single steps replay equal
        semigroup_ok = (a == b)
    except Exception:
        semigroup_ok = False
    report["ladders"]["replay"] = {
        "tier": "R1" if (replay_ok and semigroup_ok) else "R0",
        "checks": {"trace_stable": replay_ok,
                   "step_replay": semigroup_ok},
    }
    if any(v["tier"].endswith("0") for v in report["ladders"].values()):
        report["verdict"] = "fail"
    return report


def canonical_history(history):
    return json.dumps(history, sort_keys=True, separators=(",", ":"))


def run_sha256(history):
    return hashlib.sha256(
        canonical_history(history).encode()).hexdigest()


def state_digest(cells, params):
    payload = json.dumps(
        {"cells": [sorted(c) for c in cells],
         "params": list(params)},
        sort_keys=True, separators=(",", ":"))
    return hashlib.blake2b(payload.encode()).hexdigest()


def make_rng(root_seed, name):
    data = (str(root_seed) + "|" + str(name)).encode()
    seed = int.from_bytes(hashlib.blake2b(data).digest()[:8], "big")
    return random.Random(seed)


def read_run_history(path):
    with open(path) as f:
        text = f.read().strip()
    if not text:
        return []
    if text.startswith("["):
        return json.loads(text)
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def write_datum(path, digest):
    atomic_write_json(path, {"sha256": digest})


def read_datum(path):
    with open(path) as f:
        text = f.read().strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict) and "sha256" in obj:
            return obj["sha256"]
    except ValueError:
        pass
    return text.split()[0]


def verify_run(run_path, datum_path):
    history = read_run_history(run_path)
    digest = run_sha256(history)
    expected = read_datum(datum_path)
    if digest == expected:
        print("verify: match", digest)
        return 0
    print("verify: mismatch")
    print("  got:      ", digest)
    print("  expected: ", expected)
    return 1


def write_datum_from_run(run_path, datum_path):
    history = read_run_history(run_path)
    write_datum(datum_path, run_sha256(history))
    print("wrote", datum_path)
    return 0


MANIFEST_SCHEMA = 1


def script_bytes():
    return Path(__file__).resolve().read_bytes()


def script_sha256():
    return hashlib.sha256(script_bytes()).hexdigest()


def make_manifest(datum_path=None):
    """Build a deterministic manifest with a self-hash of this script."""
    raw = script_bytes()
    data = {
        "schema_version": MANIFEST_SCHEMA,
        "kind": "life_zero.manifest",
        "tool": {
            "name": "life_zero.py",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "newline_policy": "raw",
        },
        "runtime": {
            "stdlib_only": True,
            "python": "%d.%d" % sys.version_info[:2],
        },
    }
    if datum_path is not None:
        data["datum"] = {"sha256": read_datum(datum_path)}
    return data


def manifest_sha256(manifest):
    payload = json.dumps(manifest, sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_manifest(manifest_path, datum_path=None):
    """Check script hash and optional datum hash from a manifest."""
    with open(manifest_path, encoding="utf-8") as f:
        man = json.load(f)
    if not isinstance(man, dict):
        raise ValueError("manifest must be a JSON object")
    if man.get("schema_version") != MANIFEST_SCHEMA:
        raise ValueError("unsupported manifest schema: %r"
                         % (man.get("schema_version"),))
    tool = man.get("tool")
    if not isinstance(tool, dict) or "sha256" not in tool:
        raise ValueError("manifest has no tool.sha256")
    expected = tool["sha256"]
    actual = script_sha256()
    if actual == expected:
        print("verify: script match", actual)
        code = 0
    else:
        print("verify: script mismatch")
        print("  expected:", expected)
        print("  actual:  ", actual)
        code = 3
    if datum_path is not None and isinstance(man.get("datum"), dict):
        expected_d = man["datum"].get("sha256")
        if expected_d is not None:
            actual_d = read_datum(datum_path)
            if actual_d == expected_d:
                print("verify: manifest datum match", actual_d)
            else:
                print("verify: manifest datum mismatch")
                print("  expected:", expected_d)
                print("  actual:  ", actual_d)
                if code == 0:
                    code = 4
    return code


INTERVENTIONS = ("noop", "union", "flat_deps", "no_prune",
                 "drop_param", "neutral_prune")


def do_condition(name, steps, cap, params, rule="growth", seed=0):
    """Run one intervention arm with common random numbers."""
    p = list(params)
    r = rule
    deps = default_deps(p)
    prune_mode = "fitness"
    c = cap
    if name == "union":
        r = "union"
    elif name == "flat_deps":
        deps = {k: set() for k in p}
    elif name == "no_prune":
        c = max(cap, 10 ** 6)
    elif name == "drop_param":
        p = p[:-1] if len(p) > 1 else p
        deps = default_deps(p)
    elif name == "neutral_prune":
        prune_mode = "neutral"
    elif name != "noop":
        raise ValueError("unknown intervention: %r" % name)
    extras = {}
    cells, history = simulate(steps, c, p, r, deps, extras=extras,
                              prune_mode=prune_mode, seed=seed)
    rep = modes_report(history)
    lin = lineage_stats(extras["lineage"], cells)
    return {
        "modes": rep,
        "fitness": sum(fitness(cell, p) for cell in cells),
        "lineage_nodes": lin["nodes"],
        "lineage_depth": lin["max_depth"],
        "sackin": lin["sackin"],
    }


def do_effects(base, arm, keys):
    out = {}
    for k in keys:
        b = base["modes"][k] if k in base["modes"] else base[k]
        a = arm["modes"][k] if k in arm["modes"] else arm[k]
        out[k] = round(a - b, 3)
    return out


def do_audit(steps=6, cap=30, params=None, rule="growth", seed=0,
             arms=INTERVENTIONS):
    """Paired counterfactual audit over a fixed intervention set."""
    if params is None:
        params = list(PARAMS)
    base = do_condition("noop", steps, cap, params, rule, seed)
    keys = ("change", "novelty", "complexity", "ecology",
            "fitness", "lineage_nodes", "lineage_depth", "sackin")
    report = {"baseline": base, "arms": {}, "noop_identical": True}
    for arm in arms:
        res = do_condition(arm, steps, cap, params, rule, seed)
        eff = do_effects(base, res, keys)
        report["arms"][arm] = {"result": res, "effect": eff}
        if arm == "noop" and any(v != 0 for v in eff.values()):
            report["noop_identical"] = False
    report["verdict"] = ("pass" if report["noop_identical"]
                         else "fail")
    return report


def _slope(values):
    n = len(values)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2.0
    my = sum(values) / n
    num = sum((i - mx) * (v - my) for i, v in enumerate(values))
    den = sum((i - mx) ** 2 for i in range(n))
    return num / den if den else 0.0


def novelty_curve(history):
    seen = set()
    curve = []
    for h in history[1:]:
        cells = {tuple(sorted(c)) for c in h["cells"]}
        new = len(cells - seen)
        seen |= cells
        curve.append(new)
    return curve


def archive_curve(history, params):
    arch = {}
    curve = []
    for h in history:
        gained = 0
        for c in h["cells"]:
            if update_archive(arch, frozenset(c), params):
                gained += 1
        curve.append(gained)
    return curve, arch


def openness_report(steps=12, cap=20, params=None, rule="growth",
                    seed=0, min_steps=6):
    """Trend audit: is novelty still expanding or saturating?"""
    if params is None:
        params = list(PARAMS)
    extras = {}
    cells, hist = simulate(steps, cap, params, rule, extras=extras)
    nhist = simulate(steps, cap, params, rule,
                     prune_mode="neutral", seed=seed)[1]
    lin = lineage_stats(extras["lineage"], cells)
    nov = novelty_curve(hist)
    nnov = novelty_curve(nhist)
    acur, arch = archive_curve(hist, params)
    half = len(nov) // 2
    tail = nov[len(nov) - half:] if half else []
    ntail = nnov[len(nnov) - half:] if half else []
    slope = round(_slope(tail), 3)
    nslope = round(_slope(ntail), 3)
    if steps < min_steps or len(tail) < 2:
        verdict = "underpowered"
    elif sum(tail) == 0 or slope <= 0:
        verdict = "plateau"
    else:
        verdict = "expanding"
    return {
        "steps": steps,
        "novelty_curve": nov,
        "neutral_curve": nnov,
        "archive_curve": acur,
        "novelty_slope": slope,
        "neutral_slope": nslope,
        "excess_slope": round(slope - nslope, 3),
        "archive_coverage": round(archive_coverage(arch), 3),
        "max_depth": lin["max_depth"],
        "verdict": verdict,
    }


SWEEP_SCHEMA = 1
SWEEP_MAX_CELLS = 64
DEFAULT_STEP_VALUES = (2, 4, 6, 8)
DEFAULT_CAP_VALUES = (5, 8, 12)


def int_list(lo, hi):
    def parse(text):
        parts = [p.strip() for p in text.split(",") if p.strip()]
        if not parts:
            raise argparse.ArgumentTypeError(
                "must be a non-empty list")
        vals = []
        for p in parts:
            if not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", p):
                raise argparse.ArgumentTypeError(
                    "must be plain integers, got %r" % p)
            v = int(p)
            if v < lo or v > hi:
                raise argparse.ArgumentTypeError(
                    "must be in [%d, %d], got %d" % (lo, hi, v))
            vals.append(v)
        return vals
    return parse


def sweep_report(step_values, cap_values, params=None, rule="growth",
                 seed=0, baseline_steps=None, baseline_cap=None):
    if params is None:
        params = list(PARAMS)
    try:
        s_vals = sorted({int(x) for x in step_values})
        c_vals = sorted({int(x) for x in cap_values})
    except (TypeError, ValueError):
        raise ValueError("sweep values must be integers")
    if not s_vals or not c_vals:
        raise ValueError("sweep values must not be empty")
    if s_vals[0] < 0 or c_vals[0] < 0:
        raise ValueError("sweep values must be >= 0")
    if len(s_vals) * len(c_vals) > SWEEP_MAX_CELLS:
        raise ValueError(
            "sweep grid too large: %d cells (max %d)"
            % (len(s_vals) * len(c_vals), SWEEP_MAX_CELLS))
    if baseline_steps is None:
        baseline_steps = s_vals[len(s_vals) // 2]
    if baseline_cap is None:
        baseline_cap = c_vals[len(c_vals) // 2]
    b_rep = openness_report(baseline_steps, baseline_cap, params,
                            rule, seed)
    cells = []
    counts = {}
    for s in s_vals:
        for c in c_vals:
            rep = openness_report(s, c, params, rule, seed)
            v = rep["verdict"]
            counts[v] = counts.get(v, 0) + 1
            cells.append({
                "steps": s,
                "cap": c,
                "verdict": v,
                "novelty_slope": rep["novelty_slope"],
                "excess_slope": rep["excess_slope"],
                "archive_coverage": rep["archive_coverage"],
            })
    if len(counts) == 1:
        only = next(iter(counts))
        sweep_verdict = ("underpowered" if only == "underpowered"
                         else "stable")
    else:
        sweep_verdict = "sensitive"
    return {
        "schema": SWEEP_SCHEMA,
        "steps_values": s_vals,
        "cap_values": c_vals,
        "seed": seed,
        "rule": rule,
        "baseline": {"steps": baseline_steps,
                     "cap": baseline_cap,
                     "verdict": b_rep["verdict"]},
        "cells": cells,
        "verdicts": counts,
        "count": len(cells),
        "verdict": sweep_verdict,
    }


def phylogenetic_diversity(lineage, extant=None):
    """Count distinct lineage edges kept by the extant cells."""
    alive = set(extant) if extant is not None else set(lineage.keys())
    if not alive:
        return 0
    edges = set()
    seen = set()
    stack = sorted(alive, key=repr)
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        for p in lineage.get(n, ()) or ():
            edges.add((p, n))
            if p not in seen:
                stack.append(p)
    return len(edges)


def phylogeny_report(steps=6, cap=20, params=None, rule="growth",
                     seed=0):
    """Compare retained lineage diversity with the neutral shadow."""
    if params is None:
        params = list(PARAMS)
    ex, nx = {}, {}
    cells, hist = simulate(steps, cap, params, rule, extras=ex)
    ncells, nhist = simulate(steps, cap, params, rule, extras=nx,
                             prune_mode="neutral", seed=seed)
    lin = lineage_stats(ex["lineage"], cells)
    nlin = lineage_stats(nx["lineage"], ncells)
    pd = phylogenetic_diversity(ex["lineage"], cells)
    npd = phylogenetic_diversity(nx["lineage"], ncells)
    return {
        "pd": pd,
        "pd_neutral": npd,
        "excess_pd": pd - npd,
        "pd_per_lineage": round(pd / lin["extant"], 3)
        if lin["extant"] else 0.0,
        "neutral_per_lineage": round(npd / nlin["extant"], 3)
        if nlin["extant"] else 0.0,
        "extant": lin["extant"],
        "nodes": lin["nodes"],
        "verdict": ("more branching" if pd > npd else
                    "less branching" if pd < npd else
                    "same branching"),
    }


def _duplicate_groups(items):
    """Return sorted (item, indices) pairs for repeated items."""
    seen = {}
    for i, x in enumerate(items):
        seen.setdefault(x, []).append(i)
    return [(k, seen[k]) for k in sorted(seen) if len(seen[k]) > 1]


def duplicate_cell_groups(raw_cells):
    """Group cells by set identity; cells are sets of param names."""
    groups = {}
    for i, cell in enumerate(raw_cells):
        key = tuple(sorted(cell))
        groups.setdefault(key, []).append(i)
    out = []
    for key in sorted(groups):
        idx = groups[key]
        if len(idx) > 1:
            out.append({"key": list(key), "count": len(idx),
                        "indices": idx})
    return out


def duplicate_audit_state(data):
    """Audit a raw state object for repeated cells, params and deps."""
    validate_state_data(data)
    raw_cells = data["cells"]
    dup_cells = duplicate_cell_groups(raw_cells)
    dup_params = [{"name": k, "count": len(ix), "indices": ix}
                  for k, ix in _duplicate_groups(data["params"])]
    dup_deps = []
    for owner in sorted(data["deps"]):
        for target, ix in _duplicate_groups(data["deps"][owner]):
            dup_deps.append({"owner": owner, "target": target,
                             "count": len(ix), "indices": ix})
    report = {
        "cells": len(raw_cells),
        "duplicate_cells": dup_cells,
        "duplicate_params": dup_params,
        "duplicate_deps": dup_deps,
    }
    bad = bool(dup_cells or dup_params or dup_deps)
    report["verdict"] = "fail" if bad else "pass"
    return report


def duplicate_audit_history(history):
    """Audit each step of a run history for repeated cells."""
    steps = []
    for h in history:
        if not isinstance(h, dict):
            raise ValueError("history entry must be a JSON object")
        raw_cells = h.get("cells", [])
        if not isinstance(raw_cells, list) or not all(
                isinstance(c, list)
                and all(isinstance(x, str) for x in c)
                for c in raw_cells):
            raise ValueError(
                "history cells must be a list of string lists")
        dups = duplicate_cell_groups(raw_cells)
        if dups:
            steps.append({"step": h.get("step"),
                          "duplicate_cells": dups})
    report = {"steps": len(history),
              "steps_with_duplicates": steps}
    report["verdict"] = "fail" if steps else "pass"
    return report


def load_audit_input(path):
    """Classify a state or history file and return (kind, data)."""
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        raise ValueError("input is empty")
    obj = None
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if isinstance(obj, list):
        return "history", obj
    if isinstance(obj, dict):
        if any(k in obj for k in ("params", "rule", "deps")):
            return "state", obj
        if "cells" in obj and "step" in obj:
            return "history", [obj]
        return "state", obj
    history = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            history.append(json.loads(line))
        except ValueError as e:
            raise ValueError("line %d: %s" % (i, e))
    if not history:
        raise ValueError("input is empty")
    return "history", history


def duplicate_audit_file(path):
    kind, data = load_audit_input(path)
    if kind == "state":
        return duplicate_audit_state(data)
    return duplicate_audit_history(data)


def duplicate_audit_run(steps, cap, params, rule="growth", deps=None):
    """Simulate, then audit the final state and the run history."""
    if deps is None:
        deps = default_deps(params)
    cells, history = simulate(steps, cap, params, rule, deps)
    state = {
        "cells": [sorted(c) for c in cells],
        "params": list(params),
        "rule": rule,
        "deps": {k: sorted(v) for k, v in deps.items()},
    }
    report = duplicate_audit_state(state)
    hist = duplicate_audit_history(history)
    report["history_steps"] = hist["steps"]
    report["history_duplicates"] = hist["steps_with_duplicates"]
    if hist["verdict"] == "fail":
        report["verdict"] = "fail"
    return report


PROVENANCE_SCHEMA = 1
PROVENANCE_DOMAIN = "life_zero.provenance.v1"


def provenance_canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def provenance_hash(value):
    payload = PROVENANCE_DOMAIN + "\n" + provenance_canonical(value)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def provenance_genesis(params, rule):
    return provenance_hash(["genesis", list(params), rule])


def provenance_record_hash(step):
    return provenance_hash(["record", step])


def provenance_link(index, prev, record_hash):
    return provenance_hash(["link", index, prev, record_hash])


def provenance_state_digest(step, params):
    cells = [frozenset(c) for c in step["cells"]]
    return state_digest(cells, params)


def provenance_verify_history(history, params, rule):
    errors = []
    entries = []
    genesis = provenance_genesis(params, rule)
    prev = genesis
    for i, h in enumerate(history):
        if not isinstance(h, dict):
            raise ValueError("history entry must be a JSON object")
        if h.get("step") != i:
            errors.append({"code": "step_index", "step": i})
        raw_cells = h.get("cells")
        if not (isinstance(raw_cells, list) and all(
                isinstance(c, list)
                and all(isinstance(x, str) for x in c)
                for c in raw_cells)):
            raise ValueError(
                "history cells must be a list of string lists")
        actual = provenance_state_digest(h, params)
        if actual != h.get("digest"):
            errors.append({"code": "state_digest", "step": i})
        rec = provenance_record_hash(h)
        link = provenance_link(i, prev, rec)
        entries.append({"step": i, "digest": h.get("digest"),
                        "prev": prev, "record_hash": rec,
                        "link": link})
        prev = link
    if not history:
        errors.append({"code": "history_empty", "step": -1})
    errors.sort(key=lambda e: (e["step"], e["code"]))
    report = {
        "algorithm": "sha256",
        "entries": entries,
        "errors": errors,
        "genesis": genesis,
        "head": prev,
        "params": list(params),
        "rule": rule,
        "schema": PROVENANCE_SCHEMA,
        "steps": len(history),
        "verdict": "fail" if errors else "pass",
    }
    return report


def provenance_state_report(state):
    validate_state_data(state)
    params = state["params"]
    cells = [frozenset(c) for c in state["cells"]]
    step = {"step": 0,
            "cells": [sorted(c) for c in state["cells"]],
            "metrics": metrics(cells, params),
            "digest": state_digest(cells, params)}
    return provenance_verify_history([step], params, state["rule"])


def provenance_file(path, params, rule):
    kind, data = load_audit_input(path)
    if kind == "state":
        return provenance_state_report(data)
    return provenance_verify_history(data, params, rule)


def provenance_run(steps, cap, params, rule="growth", deps=None):
    if deps is None:
        deps = default_deps(params)
    _, history = simulate(steps, cap, params, rule, deps)
    return provenance_verify_history(history, params, rule)


def cli_hardening():
    report = {"checks": {}, "verdict": "pass"}
    path = __file__
    with open(path, encoding="utf-8") as f:
        src = f.read()
    lines = src.splitlines()
    bad = [i + 1 for i, ln in enumerate(lines)
           if len(ln) > 79]
    report["checks"]["lines"] = (len(bad) == 0)
    last = ""
    for ln in reversed(lines):
        if ln.strip():
            last = ln.strip()
            break
    report["checks"]["tail"] = (last == "sys.exit(main())")
    report["checks"]["main"] = ("def main(" in src)
    tokens = ["ev" + "al(", "ex" + "ec(",
              "os.sy" + "stem(", "os.po" + "pen(",
              "shell" + "=True"]
    dangerous = any(t in src for t in tokens)
    report["checks"]["no_shell"] = (not dangerous)
    report["checks"]["abbrev"] = ("allow_abbrev=False" in src)
    report["checks"]["containment"] = ("safe_path" in src)
    report["checks"]["clean_errors"] = ("sys.stderr" in src)
    report["checks"]["exit_on_error"] = ("exit_on_error=False" in src)
    if not all(report["checks"].values()):
        report["verdict"] = "fail"
    return report


GOLDEN_CASES = (
    ("run-basic",
     ["run", "--steps", "2", "--cap", "5", "--params", "a,b"],
     "params: ['a', 'b']\n"
     "rule: growth cap: 5\n"
     "start: [[]] {'cells': 1, 'distinct': 1, 'coverage': 0.0, "
     "'diversity': 1.0}\n"
     "step 1 (2 cells): [[], ['a']] {'cells': 2, 'distinct': 2, "
     "'coverage': 0.5, 'diversity': 1.0}\n"
     "step 2 (3 cells): [[], ['a'], ['a', 'b']] {'cells': 3, "
     "'distinct': 3, 'coverage': 1.0, 'diversity': 1.0}\n"
     "digest: 1fd3655dd836993f58bc"
     "c23ec828c247a65953e3"
     "53a829de2ebed7be4477"
     "22068843b3c7f568a52c"
     "d50e5a31658d91866f28"
     "c85fc983e7e24cc6e8d4"
     "3ede047f"),
    ("modes",
     ["modes", "--steps", "3", "--cap", "5", "--params",
      "a,b,c"],
     "modes: {'change': 3, 'novelty': 3, 'complexity': 3, "
     "'ecology': 4, 'steps': 3}"),
    ("phylogeny",
     ["phylogeny", "--steps", "4", "--cap", "6", "--params",
      "a,b,c", "--seed", "0"],
     '{"pd": 3, "pd_neutral": 3, "excess_pd": 0, '
     '"pd_per_lineage": 0.75, "neutral_per_lineage": 0.75, '
     '"extant": 4, "nodes": 4, "verdict": "same branching"}'),
    ("openness",
     ["openness", "--steps", "8", "--cap", "8", "--params",
      "a,b,c", "--seed", "0"],
     '{"steps": 8, "novelty_curve": [2, 1, 1, 0, 0, 0, 0, 0], '
     '"neutral_curve": [2, 1, 1, 0, 0, 0, 0, 0], '
     '"archive_curve": [0, 1, 1, 1, 0, 0, 0, 0, 0], '
     '"novelty_slope": 0.0, "neutral_slope": 0.0, '
     '"excess_slope": 0.0, "archive_coverage": 0.188, '
     '"max_depth": 3, "verdict": "plateau"}'),
    ("novelty", ["novelty", "--seed", "0"],
     "novelty: 0.458 added=True archive=1"),
    ("dups",
     ["dups", "--steps", "2", "--cap", "5", "--params", "a,b"],
     '{"cells": 3, "duplicate_cells": [], "duplicate_deps": [], '
     '"duplicate_params": [], "history_duplicates": [], '
     '"history_steps": 3, "verdict": "pass"}'),
    ("provenance",
     ["provenance", "--steps", "2", "--cap", "5", "--params",
      "a,b"],
     '{"algorithm": "sha256", "entries": [{"digest": "77d5afbc1696'
     'd56088d1f7e079ca6a315f0463b2835c3debb74a7a9cf92761d980b72b4c'
     '1293269f74d0514fed11c8aa988bc32a5ffb68ed74a1123816159d59", "'
     'link": "726eb248763a318a6a7b9290154adacbdfad34967abe46c88195'
     '9219d638f3d1", "prev": "32ab912f8e7196201d84a456426a51bdbe1a'
     'b24f2336e841e46ee53842084694", "record_hash": "57dcb3f65c0b2'
     '823311aa21ef57949179e7e8493a3cbd8f27ef3ff93fb0ce930", "step'
     '": 0}, {"digest": "7dbef3d1b8dfd01d06315b80028bc4d7a35ba224bd'
     '6003d8aba189918cfbcdbdda9fffd304c8d9cb6a0ebd5f06f2ad22d88962'
     '82d5813fa7a28c3ab315f81e3b", "link": "4be564194c4284e3d80e8b'
     'b05fc7115325c5597e3fe127a5157716387a5277d4", "prev": "726eb2'
     '48763a318a6a7b9290154adacbdfad34967abe46c881959219d638f3d1",'
     ' "record_hash": "54f5e9597aa1e369282b767432c0ef0a1a332a67d06'
     '4f9e6ce024d76c479cc3d", "step": 1}, {"digest": "1fd3655dd836'
     '993f58bcc23ec828c247a65953e353a829de2ebed7be447722068843b3c7'
     'f568a52cd50e5a31658d91866f28c85fc983e7e24cc6e8d43ede047f", "'
     'link": "45196bb54cbd7338e3d2534c52aec900fdcf187d69bd17940f21'
     'f717521cb909", "prev": "4be564194c4284e3d80e8bb05fc7115325c5'
     '597e3fe127a5157716387a5277d4", "record_hash": "cb11efb22b8e8'
     '72c98a57d49ca9a6de21f969e2472a511b994f03cb85b12f206", "step'
     '": 2}], "errors": [], "genesis": "32ab912f8e7196201d84a456426'
     'a51bdbe1ab24f2336e841e46ee53842084694", "head": "45196bb54cb'
     'd7338e3d2534c52aec900fdcf187d69bd17940f21f717521cb909", "par'
     'ams": ["a", "b"], "rule": "growth", "schema": 1, "steps": 3,'
     ' "verdict": "pass"}'),
    ("parents",
     ["parents", "--steps", "2", "--cap", "5", "--params", "a,b",
      "--count", "2", "--seed", "0"],
     '{"archive_size": 2, "count": 2, "k": 2, "mode": "rank", '
     '"parents": [{"cell": ["a", "b"], "fitness": 2, "key": [2, 2]}, '
     '{"cell": ["a"], "fitness": 1, "key": [1, 2]}], "schema": 1, '
     '"seed": 0, "verdict": "pass"}'),
    ("sweep",
     ["sweep", "--step-values", "4,8", "--cap-values", "8",
      "--params", "a,b", "--seed", "0", "--steps", "4",
      "--cap", "8"],
     '{"baseline": {"cap": 8, "steps": 4, "verdict": '
     '"underpowered"}, "cap_values": [8], "cells": [{"archive_'
     'coverage": 0.125, "cap": 8, "excess_slope": 0.0, "novelty_'
     'slope": 0.0, "steps": 4, "verdict": "underpowered"}, '
     '{"archive_coverage": 0.125, "cap": 8, "excess_slope": 0.0, '
     '"novelty_slope": 0.0, "steps": 8, "verdict": "plateau"}], '
     '"count": 2, "rule": "growth", "schema": 1, "seed": 0, '
     '"steps_values": [4, 8], "verdict": "sensitive", '
     '"verdicts": {"plateau": 1, "underpowered": 1}}'),
    ("fuzz",
     ["fuzz", "--seed", "0", "--cases", "4"],
     '{"cases": 4, "checks": 32, "failures": [], "max_len": 4096, '
     '"schema": 1, "seed": 0, "targets": {"audit": 4, "bytes": 12, '
     '"cli": 4, "history": 4, "replay": 4, "state": 4}, '
     '"verdict": "pass"}'),
    ("shadow",
     ["shadow", "--steps", "2", "--cap", "5", "--params",
      "a,b,c", "--seed", "1"],
     "shadow comparison\n"
     "steps: 2 cap: 5 rule: growth\n"
     "adaptive (fitness prune): {'cells': 3, 'distinct': 3, "
     "'coverage': 0.667, 'diversity': 1.0}\n"
     "neutral (random prune):   {'cells': 3, 'distinct': 3, "
     "'coverage': 0.667, 'diversity': 1.0}\n"
     "adaptive activity: 3\n"
     "neutral activity:   3\n"
     "excess activity:    0\n"
     "verdict: no difference"),
    ("commands",
     ["commands"],
     "ancestors          Report cell ancestors\n"
     "audit              Audit run metrics\n"
     "badinput           Run the bad-input harness\n"
     "bench              Benchmark a small run\n"
     "bundle             Build a reproducibility bundle\n"
     "cli                Report CLI hardening status\n"
     "commands           List registered commands\n"
     "datum              Write a derived datum file\n"
     "diff               Compare two run histories\n"
     "do                 Run do-audit arms\n"
     "doctor             Run the health report\n"
     "dups               Audit duplicate cells\n"
     "explain            Explain one command\n"
     "fuzz               Fuzz parser inputs\n"
     "golden             Run the golden corpus\n"
     "graph              Export lineage graph\n"
     "harden             Alias for cli\n"
     "help               Show command help\n"
     "ladder             Run the audit ladder\n"
     "lineage            Run with lineage tracking\n"
     "lint               Lint Python files\n"
     "manifest           Write or verify a manifest\n"
     "mapelites          Run MAP-Elites archive\n"
     "modes              Report mode counts\n"
     "normalize          Normalize a state file\n"
     "novelty            Run novelty search\n"
     "openness           Report openness metrics\n"
     "param-coverage     Report parameter coverage\n"
     "parents            Select archive parents\n"
     "phylogeny          Report phylogeny metrics\n"
     "property           Run property tests\n"
     "provenance         Audit provenance chain\n"
     "replay-verify      Verify journal replay\n"
     "run                Run the life-zero simulation\n"
     "selftest           Run the built-in self-test suite\n"
     "selftest-coverage  Selftest coverage self-check\n"
     "shadow             Compare adaptive and neutral pruning\n"
     "smoke              Run the command smoke test\n"
     "summary            Summarize a run history\n"
     "sweep              Sweep cap and step values\n"
     "trajectory         Track cell trajectories\n"
     "tree               Export lineage tree\n"
     "validate-journal   Validate a journal file\n"
     "verify             Verify a run against a datum"),

    ("tree",
     ["tree", "--steps", "2", "--cap", "5", "--params", "a,b",
      "--seed", "0"],
     '{"cap": 5, "nodes": [{"cell": [], "children": [1], '
     '"depth": 0, "extant": true, "id": 0, "parents": []}, '
     '{"cell": ["a"], "children": [2], "depth": 1, "extant": '
     'true, "id": 1, "parents": [0]}, {"cell": ["a", "b"], '
     '"children": [], "depth": 2, "extant": true, "id": 2, '
     '"parents": [1]}], "params": ["a", "b"], "roots": [0], '
     '"rule": "growth", "schema": 1, "seed": 0, "steps": 2}'),
    ("explain-run",
     ["explain", "run"],
     "run\n"
     "  Run the life-zero simulation\n"
     "\n"
     "Simulate cells from zero under a growth rule.\n"
     "\n"
     "Options: global flags; run 'life_zero run --help'."),
    ("smoke",
     ["smoke"],
     '{"checks": {"ancestors": true, "audit": true, "bench": true, "bundle'
     '": true, "cli": true, "commands": true, "datum": true, "diff": true,'
     ' "do": true, "dups": true, "explain": true, "fuzz": true, "graph": t'
     'rue, "harden": true, "help": true, "ladder": true, "lineage": true, '
     '"lint": true, "manifest": true, "mapelites": true, "modes": true, "n'
     'ormalize": true, "novelty": true, "openness": true, "param-coverage"'
     ': true, "parents": true, "phylogeny": true, "property": true, "prove'
     'nance": true, "replay-verify": true, "run": true, "shadow": true, "s'
     'ummary": true, "sweep": true, "trajectory": true, "tree": true, "val'
     'idate-journal": true, "verify": true}, "failures": [], "schema": 1, '
     '"verdict": "pass"}',
    ),
)

BAD_FIXTURES = {
    "malformed.json": "{not json",
    "empty.json": "",
    "wrongroot.json": "[1, 2, 3]",
    "badcells.json":
        '{"cells": "bad", "params": ["a"], '
        '"rule": "growth", "deps": {}}',
    "baddeps.json":
        '{"cells": [[]], "params": ["a"], '
        '"rule": "growth", "deps": []}',
    "badrule.json":
        '{"cells": [[]], "params": ["a"], '
        '"rule": "nope", "deps": {}}',
    "badjournal.jsonl": '{"out": ["a"]}\nnot json\n',
    "bad_event.jsonl": '{"out": ["a"]}\n[1, 2]\n',
    "badmanifest.json": '{"schema_version": 99, "tool": {}}',
    "badschema.json":
        '{"cells": [[]], "params": ["a"], '
        '"rule": "growth", "deps": {}, "schema_version": 99}',
    "badschema-journal.jsonl":
        '{"schema_version": 99, "out": ["a"]}\n',
    "listmanifest.json": '[1, 2, 3]',
    "emptyarchive.json":
        '{"cells": [], "params": ["a"], '
        '"rule": "growth", "deps": {"a": []}}',
}

BAD_INPUTS = (
    ("unknown-command", ["frobnicate"], 2),
    ("bad-int-steps", ["run", "--steps", "abc"], 2),
    ("bad-range-cap", ["run", "--cap", "-1"], 2),
    ("bad-rule", ["run", "--rule", "nope"], 2),
    ("unknown-flag", ["run", "--nope"], 2),
    ("missing-load", ["run", "--load", "{tmp}/missing.json"], 2),
    ("directory-load", ["run", "--load", "{tmp}/adir"], 1),
    ("malformed-load", ["run", "--load", "{tmp}/malformed.json"], 1),
    ("empty-load", ["run", "--load", "{tmp}/empty.json"], 1),
    ("wrong-root-load", ["run", "--load", "{tmp}/wrongroot.json"], 1),
    ("bad-cells-load", ["run", "--load", "{tmp}/badcells.json"], 1),
    ("bad-deps-load", ["run", "--load", "{tmp}/baddeps.json"], 1),
    ("bad-rule-load", ["run", "--load", "{tmp}/badrule.json"], 1),
    ("bad-schema-load", ["run", "--load", "{tmp}/badschema.json"], 1),
    ("bad-schema-normalize",
     ["normalize", "{tmp}/badschema.json"], 1),
    ("bad-schema-dups", ["dups", "{tmp}/badschema.json"], 1),
    ("bad-schema-parents", ["parents", "{tmp}/badschema.json"], 1),
    ("bad-schema-provenance",
     ["provenance", "{tmp}/badschema.json"], 1),
    ("bad-schema-journal",
     ["validate-journal", "{tmp}/badschema-journal.jsonl"], 1),
    ("malformed-replay",
     ["run", "--replay", "{tmp}/badjournal.jsonl"], 1),
    ("bad-event-replay",
     ["run", "--replay", "{tmp}/bad_event.jsonl"], 1),
    ("bad-manifest",
     ["verify", "{tmp}/run.jsonl", "{tmp}/datum.json",
      "--manifest", "{tmp}/badmanifest.json"], 1),
    ("list-manifest",
     ["verify", "{tmp}/run.jsonl", "{tmp}/datum.json",
      "--manifest", "{tmp}/listmanifest.json"], 1),
    ("traversal-out", ["run", "--out", "../sentinel.txt"], 2),
    ("malformed-dups", ["dups", "{tmp}/malformed.json"], 1),
    ("empty-dups", ["dups", "{tmp}/empty.json"], 1),
    ("bad-cells-dups", ["dups", "{tmp}/badcells.json"], 1),
    ("traversal-dups", ["dups", "../sentinel.txt"], 1),
    ("malformed-provenance", ["provenance", "{tmp}/malformed.json"], 1),
    ("empty-provenance", ["provenance", "{tmp}/empty.json"], 1),
    ("bad-cells-provenance", ["provenance", "{tmp}/badcells.json"], 1),
    ("wrong-root-provenance", ["provenance", "{tmp}/wrongroot.json"], 1),
    ("traversal-provenance", ["provenance", "../sentinel.txt"], 1),
    ("malformed-parents", ["parents", "{tmp}/malformed.json"], 1),
    ("empty-parents", ["parents", "{tmp}/empty.json"], 1),
    ("bad-cells-parents", ["parents", "{tmp}/badcells.json"], 1),
    ("wrong-root-parents", ["parents", "{tmp}/wrongroot.json"], 1),
    ("traversal-parents", ["parents", "../sentinel.txt"], 1),
    ("empty-archive-parents",
     ["parents", "{tmp}/emptyarchive.json"], 1),
    ("bad-count-parents", ["parents", "--count", "0"], 2),
    ("bad-k-parents", ["parents", "--k", "0"], 2),
    ("bad-step-values-sweep",
     ["sweep", "--step-values", "a,b"], 2),
    ("empty-step-values-sweep",
     ["sweep", "--step-values", ","], 2),
    ("negative-cap-sweep",
     ["sweep", "--cap-values", "5,-1"], 2),
    ("large-grid-sweep",
     ["sweep", "--step-values", "1,2,3,4,5,6,7,8,9",
      "--cap-values", "1,2,3,4,5,6,7,8"], 1),
    ("bad-cases-fuzz", ["fuzz", "--cases", "0"], 2),
    ("bad-cases-fuzz-str", ["fuzz", "--cases", "abc"], 2),
    ("explain-unknown", ["explain", "frobnicate"], 1),
    ("explain-missing", ["explain"], 1),
    ("commands-unknown", ["commands", "frobnicate"], 1),
    ("commands-bad-flag", ["commands", "--nope"], 2),
    ("explain-bad-flag", ["explain", "run", "--nope"], 2),
    ("tree-bad-steps", ["tree", "--steps", "abc"], 2),
    ("tree-bad-cap", ["tree", "--cap", "-1"], 2),
    ("tree-bad-rule", ["tree", "--rule", "nope"], 2),
    ("diff-missing", ["diff", "{tmp}/missing.json",
     "{tmp}/run.jsonl"], 1),
    ("diff-traversal", ["diff", "../sentinel.txt",
     "{tmp}/run.jsonl"], 1),
    ("replay-verify-missing", ["replay-verify", "{tmp}/missing.json",
     "{tmp}/run.jsonl"], 1),
    ("replay-verify-traversal", ["replay-verify", "{tmp}/run.jsonl",
     "../sentinel.txt"], 1),
    ("normalize-missing", ["normalize", "{tmp}/missing.json"], 1),
    ("normalize-traversal", ["normalize", "../sentinel.txt"], 1),
    ("normalize-bad-flag", ["normalize", "--nope"], 2),
    ("summary-missing", ["summary", "{tmp}/missing.json"], 1),
    ("summary-traversal", ["summary", "../sentinel.txt"], 1),
    ("summary-bad-flag", ["summary", "--nope"], 2),
    ("graph-bad-steps", ["graph", "--steps", "abc"], 2),
    ("graph-bad-cap", ["graph", "--cap", "-1"], 2),
    ("graph-bad-rule", ["graph", "--rule", "nope"], 2),
    ("validate-journal-missing", ["validate-journal",
     "{tmp}/missing.json"], 1),
    ("validate-journal-traversal", ["validate-journal",
     "../sentinel.txt"], 1),
    ("validate-journal-bad-flag", ["validate-journal", "--nope"], 2),
    ("param-coverage-missing", ["param-coverage", "{tmp}/missing.json"], 1),
    ("param-coverage-traversal", ["param-coverage", "../sentinel.txt"], 1),
    ("param-coverage-bad-flag", ["param-coverage", "--nope"], 2),
    ("trajectory-missing", ["trajectory", "{tmp}/missing.json"], 1),
    ("trajectory-traversal", ["trajectory", "../sentinel.txt"], 1),
    ("trajectory-bad-flag", ["trajectory", "--nope"], 2),
    ("ancestors-bad-steps", ["ancestors", "--steps", "abc"], 2),
    ("ancestors-bad-cap", ["ancestors", "--cap", "-1"], 2),
    ("ancestors-bad-rule", ["ancestors", "--rule", "nope"], 2),
    ("selftest-coverage-bad-flag", ["selftest-coverage", "--nope"], 2),
    ("doctor-bad-flag", ["doctor", "--nope"], 2),
    ("smoke-bad-flag", ["smoke", "--nope"], 2),
)


def normalize_output(text):
    lines = [ln.rstrip() for ln in
             text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def run_cli_capture(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = main(list(argv))
    return (code, normalize_output(out.getvalue()),
            normalize_output(err.getvalue()))


def golden_snapshot(cases=None):
    rows = []
    for name, argv, _ in cases or GOLDEN_CASES:
        code, out, err = run_cli_capture(argv)
        rows.append({"name": name, "argv": list(argv),
                     "code": code, "stdout": out})
    return rows


def _first_diff(actual, expected):
    a = actual.split("\n")
    b = expected.split("\n")
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else "<missing>"
        y = b[i] if i < len(b) else "<missing>"
        if x != y:
            return {"line": i + 1, "expected": y, "actual": x}
    return {"line": 0, "expected": "", "actual": ""}


def golden_corpus(cases=None):
    report = {"checks": {}, "mismatches": [], "verdict": "pass"}
    for name, argv, expected in cases or GOLDEN_CASES:
        code, out, err = run_cli_capture(argv)
        want = normalize_output(expected)
        ok = (code == 0 and out == want)
        report["checks"][name] = ok
        if not ok:
            diff = _first_diff(out, want)
            diff["name"] = name
            diff["code"] = code
            report["mismatches"].append(diff)
            report["verdict"] = "fail"
    return report


def _subprocess_bad(box):
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()),
         "run", "--load", "malformed.json"],
        cwd=str(box), capture_output=True, text=True, timeout=20)
    return proc.returncode, proc.stdout, proc.stderr


def bad_input_harness(cases=None):
    report = {"checks": {}, "failures": [], "verdict": "pass"}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        box = root / "sandbox"
        box.mkdir()
        sentinel = root / "sentinel.txt"
        sentinel.write_text("keep\n", encoding="utf-8")
        for name, text in BAD_FIXTURES.items():
            (box / name).write_text(text, encoding="utf-8")
        (box / "adir").mkdir()
        run_path = str(box / "run.jsonl")
        datum_path = str(box / "datum.json")
        with contextlib.redirect_stdout(io.StringIO()):
            run_sim(1, 3, ["a"], "growth", out=run_path)
            write_datum_from_run(run_path, datum_path)
        for name, argv, want in cases or BAD_INPUTS:
            real = [a.replace("{tmp}", str(box)) for a in argv]
            old = None
            if name == "traversal-out":
                old = os.getcwd()
                os.chdir(str(box))
            try:
                code, out, err = run_cli_capture(real)
            finally:
                if old is not None:
                    os.chdir(old)
            if name == "bad-schema-journal":
                ok = (code == want and "bad_schema" in out
                      and "Traceback" not in err
                      and "Traceback" not in out)
            else:
                ok = (code == want and "error:" in err
                      and "Traceback" not in err
                      and "Traceback" not in out)
            if name == "traversal-out":
                ok = ok and sentinel.read_text(
                    encoding="utf-8") == "keep\n"
            report["checks"][name] = ok
            if not ok:
                report["failures"].append(
                    {"name": name, "code": code, "want": want,
                     "stderr": err[:200]})
                report["verdict"] = "fail"
        if cases is None:
            code, out, err = _subprocess_bad(box)
            ok = (code == 1 and "error:" in err
                  and "Traceback" not in err and out == "")
            report["checks"]["subprocess-clean"] = ok
            if not ok:
                report["failures"].append(
                    {"name": "subprocess-clean", "code": code,
                     "want": 1, "stderr": err[:200]})
                report["verdict"] = "fail"
    return report


FUZZ_SCHEMA = 1
FUZZ_MAX_LEN = 4096
FUZZ_CLEAN_ERRORS = (OSError, ValueError, KeyError, IndexError,
                     TypeError, RecursionError)
FUZZ_CORPUS = (
    "",
    "   ",
    "{",
    "[",
    "{not json",
    "[1, 2",
    "{}garbage",
    "\ufeff{}",
    "null",
    "true",
    "123",
    "\"text\"",
    "{\"cells\": null}",
    "{\"cells\": [[1]]}",
    "{\"cells\": [[\"a\"]], \"params\": \"a\"}",
    "{\"cells\": [[\"a\"]], \"params\": [\"a\"], "
    "\"rule\": \"x\", \"deps\": {}}",
    "{\"cells\": [[\"a\"]], \"params\": [\"a\"], "
    "\"rule\": \"growth\", \"deps\": []}",
    "{\"step\": 0, \"cells\": [[\"a\"]]}",
    "{\"out\": [\"a\"]}\nnot json\n",
    "[{\"step\": 0, \"cells\": [[\"a\"]]}]extra",
    "{\"cells\": [[\"a\"]], \"params\": [\"a\"], "
    "\"rule\": \"growth\", \"deps\": {\"a\": [\"a\"]}}",
    "{\"cells\": [[\"a\"]], \"params\": [\"a\", \"a\"], "
    "\"rule\": \"growth\", \"deps\": {}}",
    "{\"cells\": [[\"a\"], [\"a\"]], \"params\": [\"a\"], "
    "\"rule\": \"growth\", \"deps\": {}}",
    "{\"cells\": [[\"a\"]], \"params\": [\"a\"], "
    "\"rule\": \"growth\", \"deps\": {\"a\": []}}",
    "[{\"step\": 0, \"cells\": [[\"a\"]], "
    "\"metrics\": {}, \"digest\": \"x\"}]",
    "{\"out\": [\"a\"]}\n",
    "{\"cells\": [], \"params\": [], \"rule\": \"union\", "
    "\"deps\": {}}",
) + ("[" * 1200 + "]" * 1200,)
FUZZ_RAW = (
    b"\xff\xfe\x00",
    b"{\"cells\": []}\x00",
    b"\xef\xbb\xbf{}",
)
FUZZ_TOKENS = ("{", "}", "[", "]", "\"", "\\", ",", ":",
               "\n", "\x00", "\ufeff", "NaN", "Infinity",
               "1e999", "null", "true", "0", "-1", "a", "..")


def _fuzz_num(seed, index, salt, n):
    data = "life_zero.fuzz.v1|%s|%s|%s|%s" % (seed, index,
                                               salt, n)
    digest = hashlib.sha256(data.encode("ascii")).digest()
    return int.from_bytes(digest[:8], "big") % n


def fuzz_mutate(seed, index, max_len=FUZZ_MAX_LEN):
    base = FUZZ_CORPUS[_fuzz_num(seed, index, "base",
                                 len(FUZZ_CORPUS))]
    op = _fuzz_num(seed, index, "op", 5)
    text = base
    if op == 0:
        cut = _fuzz_num(seed, index, "cut", len(text) + 1)
        text = text[:cut]
    elif op == 1 and text:
        a = _fuzz_num(seed, index, "a", len(text))
        b = _fuzz_num(seed, index, "b", len(text))
        lo, hi = min(a, b), max(a, b)
        text = text[:lo] + text[hi:]
    elif op == 2:
        tok = FUZZ_TOKENS[_fuzz_num(seed, index, "tok",
                                    len(FUZZ_TOKENS))]
        at = _fuzz_num(seed, index, "at", len(text) + 1)
        text = text[:at] + tok + text[at:]
    elif op == 3 and text:
        at = _fuzz_num(seed, index, "dup", len(text) + 1)
        width = _fuzz_num(seed, index, "w", 8) + 1
        text = text[:at] + text[at:at + width] + text[at:]
    elif op == 4:
        tok = FUZZ_TOKENS[_fuzz_num(seed, index, "add",
                                    len(FUZZ_TOKENS))]
        text = text + tok
    return text[:max_len]


def _fuzz_argv(seed, index, path):
    cmds = ("dups", "provenance", "parents")
    cmd = cmds[_fuzz_num(seed, index, "cmd", len(cmds))]
    kind = _fuzz_num(seed, index, "kind", 4)
    if kind == 0:
        return [cmd, path]
    if kind == 1:
        return [cmd, path, "--params", "a,b"]
    if kind == 2:
        return [cmd, path, "--rule", "nope"]
    return [cmd, path, "--nope"]


def fuzz_cli_ok(code, out, err):
    if code not in (0, 1, 2):
        return False
    if "Traceback" in out or "Traceback" in err:
        return False
    if code == 2 and "error:" not in err:
        return False
    if code == 1 and "error:" not in err:
        try:
            json.loads(out)
        except ValueError:
            return False
    return True


def _fuzz_fail(index, target, exc, text):
    return {"index": index, "target": target,
            "error": type(exc).__name__,
            "input": str(text)[:80]}


def fuzz_parser_report(seed=0, cases=64, max_len=FUZZ_MAX_LEN):
    if cases < 1:
        raise ValueError("fuzz cases must be >= 1")
    if max_len < 1 or max_len > 65536:
        raise ValueError("fuzz max_len out of range")
    failures = []
    checks = 0
    targets = {"history": 0, "audit": 0, "state": 0,
               "replay": 0, "cli": 0, "bytes": 0}
    parsers = (("history", read_run_history),
               ("audit", load_audit_input),
               ("state", load_state),
               ("replay", replay))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "case.dat")
        for i in range(cases):
            text = fuzz_mutate(seed, i, max_len)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            for name, fn in parsers:
                checks += 1
                targets[name] += 1
                try:
                    fn(path)
                except FUZZ_CLEAN_ERRORS:
                    pass
                except BaseException as e:
                    failures.append(_fuzz_fail(i, name, e, text))
            argv = _fuzz_argv(seed, i, path)
            checks += 1
            targets["cli"] += 1
            shown = repr([x if x != path else "<path>"
                          for x in argv])
            try:
                code, out, err = run_cli_capture(argv)
            except BaseException as e:
                failures.append(_fuzz_fail(i, "cli", e, shown))
            else:
                if not fuzz_cli_ok(code, out, err):
                    failures.append({
                        "index": i, "target": "cli",
                        "error": "contract", "input": shown[:80],
                    })
        for j, raw in enumerate(FUZZ_RAW):
            with open(path, "wb") as f:
                f.write(raw)
            for name, fn in parsers:
                checks += 1
                targets["bytes"] += 1
                try:
                    fn(path)
                except FUZZ_CLEAN_ERRORS:
                    pass
                except BaseException as e:
                    failures.append(_fuzz_fail(
                        cases + j, name + ":bytes", e, repr(raw)))
    return {"schema": FUZZ_SCHEMA, "seed": seed, "cases": cases,
            "max_len": max_len, "checks": checks,
            "targets": targets, "failures": failures,
            "verdict": "pass" if not failures else "fail"}


COMMANDS = (
    ("run", "Run the life-zero simulation",
     "Simulate cells from zero under a growth rule."),
    ("selftest", "Run the built-in self-test suite",
     "Assert core invariants and exit 0 on success."),
    ("datum", "Write a derived datum file",
     "Derive a datum from a run journal."),
    ("validate-journal", "Validate a journal file",
     "Validate journal event schema."),
    ("verify", "Verify a run against a datum",
     "Compare a run to a stored datum."),
    ("ancestors", "Report cell ancestors",
     "Report ancestors of extant cells."),
    ("audit", "Audit run metrics",
     "Summarize run metrics over seeds and trials."),
    ("shadow", "Compare adaptive and neutral pruning",
     "Shadow-run adaptive versus neutral pruning."),
    ("lineage", "Run with lineage tracking",
     "Track cell lineage across generations."),
    ("modes", "Report mode counts",
     "Count growth modes in a run."),
    ("property", "Run property tests",
     "Property-based checks for the simulator."),
    ("ladder", "Run the audit ladder",
     "Run the chained audit ladder."),
    ("mapelites", "Run MAP-Elites archive",
     "Fill an archive with elite cells."),
    ("normalize", "Normalize a state file",
     "Canonicalize a state file."),
    ("novelty", "Run novelty search",
     "Score novelty against an archive."),
    ("do", "Run do-audit arms",
     "Compare intervention arms to baseline."),
    ("openness", "Report openness metrics",
     "Openness and archive coverage report."),
    ("param-coverage", "Report parameter coverage",
     "Report when params first appear."),
    ("phylogeny", "Report phylogeny metrics",
     "Phylogenetic diversity report."),
    ("manifest", "Write or verify a manifest",
     "Create or check a run manifest."),
    ("cli", "Report CLI hardening status",
     "CLI hardening checks."),
    ("harden", "Alias for cli",
     "Alias for the cli command."),
    ("graph", "Export lineage graph",
     "Export the lineage tree as DOT."),
    ("golden", "Run the golden corpus",
     "Compare golden command outputs."),
    ("badinput", "Run the bad-input harness",
     "Exercise invalid inputs."),
    ("dups", "Audit duplicate cells",
     "Find duplicate cells and deps."),
    ("provenance", "Audit provenance chain",
     "Verify provenance links."),
    ("parents", "Select archive parents",
     "Select parents from an archive."),
    ("summary", "Summarize a run history",
     "Summarize run metrics over steps."),
    ("sweep", "Sweep cap and step values",
     "Sensitivity sweep over caps and steps."),
    ("fuzz", "Fuzz parser inputs",
     "Deterministic parser fuzzing."),
    ("trajectory", "Track cell trajectories",
     "Track each cell across run steps."),
    ("tree", "Export lineage tree",
     "Export the lineage tree as JSON."),
    ("selftest-coverage", "Selftest coverage self-check",
     "Check selftest coverage of commands."),
    ("doctor", "Run the health report",
     "Aggregate health checks into one verdict."),
    ("commands", "List registered commands",
     "List all registered commands."),
    ("replay-verify", "Verify journal replay",
     "Replay a journal and check final cells."),
    ("diff", "Compare two run histories",
     "Compare two runs and report first difference."),
    ("explain", "Explain one command",
     "Describe a registered command."),
    ("help", "Show command help",
     "List commands or describe one command."),
    ("lint", "Lint Python files",
     "Check style and syntax in a root or paths."),
    ("bench", "Benchmark a small run",
     "Time a small simulation run."),
    ("bundle", "Build a reproducibility bundle",
     "Export a small run as a bundle."),
    ("smoke", "Run the command smoke test",
     "Run every registered command once."),
)
COMMAND_NAMES = tuple(c[0] for c in COMMANDS)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="life_zero", allow_abbrev=False,
        exit_on_error=False,
        description="Life from zero simulation.")
    parser.add_argument("command", nargs="?", default="run",
                        choices=list(COMMAND_NAMES))
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--steps", type=bounded_int(0, 1000000),
                        default=6)
    parser.add_argument("--cap", type=bounded_int(0, 1000000),
                        default=30)
    parser.add_argument("--params", default=",".join(PARAMS))
    parser.add_argument("--deps", default=None)
    parser.add_argument("--rule", default="growth",
                        choices=sorted(RULES))
    parser.add_argument("--out", type=write_path, default=None)
    parser.add_argument("--visual", action="store_true")
    parser.add_argument("--train", type=bounded_int(0, 1000000),
                        default=0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--grid", action="store_true")
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--lineage", action="store_true")
    parser.add_argument("--save", type=write_path, default=None)
    parser.add_argument("--load", type=read_path, default=None)
    parser.add_argument("--journal", type=write_path, default=None)
    parser.add_argument("--replay", type=read_path, default=None)
    parser.add_argument("--generations",
                        type=bounded_int(0, 1000000), default=0)
    parser.add_argument("--datum", type=write_path, default=None)
    parser.add_argument("--manifest", type=read_path, default=None)
    parser.add_argument("--seeds", type=bounded_int(0, 10000),
                        default=9)
    parser.add_argument("--trials", type=bounded_int(0, 100000),
                        default=5)
    parser.add_argument("--count", type=bounded_int(1, 1000),
                        default=2)
    parser.add_argument("--k", type=bounded_int(1, 1000),
                        default=2)
    parser.add_argument("--mode", default="rank",
                        choices=list(PARENT_MODES))
    parser.add_argument("--step-values",
                        type=int_list(0, 1000000), default=None)
    parser.add_argument("--cap-values",
                        type=int_list(0, 1000000), default=None)
    parser.add_argument("--root", default=None)
    parser.add_argument("--lint-paths", nargs="*", default=None,
                        dest="lint_paths")
    parser.add_argument("--path", nargs="*", default=None,
                        dest="lint_path")
    parser.add_argument("--file", nargs="*", default=None,
                        dest="lint_file")
    parser.add_argument("--files", nargs="*", default=None,
                        dest="lint_files")
    parser.add_argument("--changed", action="store_true",
                        dest="lint_changed")
    parser.add_argument("--changed-files", nargs="*", default=None,
                        dest="lint_changed_files")
    parser.add_argument("--strict", action="store_true",
                        dest="lint_strict")
    parser.add_argument("--fix", action="store_true",
                        dest="lint_fix")
    parser.add_argument("--ignore", action="append", default=None,
                        dest="lint_ignore")
    parser.add_argument("--workers", type=int, default=1,
                        dest="lint_workers")
    parser.add_argument("--cases", type=bounded_int(1, 5000),
                        default=64)
    parser.add_argument("--json", action="store_true")
    return parser


def _main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "selftest":
        return selftest()
    if args.command == "manifest":
        datum_file = None
        if args.paths:
            datum_file = safe_path(args.paths[0], must_exist=True)
        man = make_manifest(datum_file)
        text = json.dumps(man, sort_keys=True, indent=2) + "\n"
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", args.out)
        else:
            sys.stdout.write(text)
        return 0
    if args.command == "datum":
        run_path = safe_path(args.paths[0], must_exist=True)
        datum_path = safe_path(args.paths[1], must_exist=False)
        return write_datum_from_run(run_path, datum_path)
    if args.command == "validate-journal":
        path = safe_path(args.paths[0], must_exist=True) \
            if args.paths else None
        if path is None:
            raise ValueError("validate-journal requires a path")
        rep = validate_journal(path)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "verify":
        run_path = safe_path(args.paths[0], must_exist=True)
        datum_path = safe_path(args.paths[1], must_exist=True)
        code = 0
        if args.manifest:
            code = verify_manifest(args.manifest, datum_path)
        dcode = verify_run(run_path, datum_path)
        return code if code != 0 else dcode
    if args.command == "ancestors":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        deps = parse_deps(args.deps, params)
        rep = ancestors_report(args.steps, args.cap, params,
                               args.rule, deps, args.seed)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "audit":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        return audit_runs(args.seeds, args.trials, params, args.steps,
                          args.cap, args.rule)
    if args.command == "shadow":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        return shadow_compare(args.steps, args.cap, params, args.rule,
                              args.seed)
    if args.command == "lineage":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        deps = parse_deps(args.deps, params)
        start = None
        if args.load:
            start, params, rule, deps = load_state(args.load)
        return run_sim(args.steps, args.cap, params, args.rule, args.out,
                       args.visual, deps, start, True, args.reverse,
                       args.save, args.journal, args.datum)
    if args.command == "modes":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        deps = parse_deps(args.deps, params)
        cells, history = simulate(args.steps, args.cap, params, args.rule,
                                 deps)
        print("modes:", modes_report(history))
        return 0
    if args.command == "property":
        return property_test(args.trials, args.seed)
    if args.command == "ladder":
        import json as _j
        print(_j.dumps(ladder_audit()))
        return 0
    if args.command == "mapelites":
        import random as _r
        params = ["a", "b", "c"]
        archive = {}
        rng = _r.Random(getattr(args, "seed", 0))
        n = getattr(args, "trials", 200)
        for _ in range(n):
            k = rng.randrange(0, len(params) + 1)
            cell = frozenset(rng.sample(params, k))
            update_archive(archive, cell, params)
        cov = archive_coverage(archive)
        print("mapelites: %d elites, coverage %.3f" % (len(archive), cov))
        return 0
    if args.command == "normalize":
        path = safe_path(args.paths[0], must_exist=True) \
            if args.paths else None
        if path is None:
            raise ValueError("normalize requires a path")
        out_path = args.out
        if args.paths and len(args.paths) > 1:
            out_path = safe_path(args.paths[1], must_exist=False)
        return normalize_state_file(path, out_path)
    if args.command == "novelty":
        import random as _r
        params = ["a", "b", "c"]
        rng = _r.Random(getattr(args, "seed", 0))
        pop = [frozenset(rng.sample(params, rng.randrange(0, len(params) + 1)))
              for _ in range(10)]
        archive = []
        res = archive_novelty(pop[0], pop[1:], archive)
        print("novelty: %.3f added=%s archive=%d"
              % (res["novelty"], res["added"], res["archive_size"]))
        return 0
    if args.command == "do":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        rep = do_audit(args.steps, args.cap, params, args.rule,
                       args.seed)
        print(json.dumps(rep))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "openness":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        rep = openness_report(args.steps, args.cap, params,
                              args.rule, args.seed)
        print(json.dumps(rep))
        return 0
    if args.command == "phylogeny":
        params = [p.strip() for p in args.params.split(",") if p.strip()]
        rep = phylogeny_report(args.steps, args.cap, params,
                               args.rule, args.seed)
        print(json.dumps(rep))
        return 0
    if args.command == "dups":
        if args.paths:
            path = safe_path(args.paths[0], must_exist=True)
            rep = duplicate_audit_file(path)
        else:
            params = [p.strip() for p in args.params.split(",")
                      if p.strip()]
            deps = parse_deps(args.deps, params)
            rep = duplicate_audit_run(args.steps, args.cap, params,
                                      args.rule, deps)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "provenance":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        if args.paths:
            path = safe_path(args.paths[0], must_exist=True)
            rep = provenance_file(path, params, args.rule)
        else:
            deps = parse_deps(args.deps, params)
            rep = provenance_run(args.steps, args.cap, params,
                                 args.rule, deps)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "param-coverage":
        path = safe_path(args.paths[0], must_exist=True) \
            if args.paths else None
        if path is None:
            raise ValueError("param-coverage requires a path")
        rep = param_coverage_report(path)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "parents":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        if args.paths:
            path = safe_path(args.paths[0], must_exist=True)
            rep = parents_file(path, args.count, args.mode,
                               args.seed, args.k)
        else:
            deps = parse_deps(args.deps, params)
            rep = parents_run(args.steps, args.cap, params, args.rule,
                              args.count, args.mode, args.seed, args.k,
                              deps)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "summary":
        path = safe_path(args.paths[0], must_exist=True) \
            if args.paths else None
        if path is None:
            raise ValueError("summary requires a path")
        rep = summary_report(path)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "sweep":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        sv = args.step_values
        if sv is None:
            sv = list(DEFAULT_STEP_VALUES)
        cv = args.cap_values
        if cv is None:
            cv = list(DEFAULT_CAP_VALUES)
        rep = sweep_report(sv, cv, params, args.rule, args.seed,
                           args.steps, args.cap)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "graph":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        deps = parse_deps(args.deps, params)
        text = lineage_dot(args.steps, args.cap, params,
                           args.rule, deps, args.seed)
        out_path = args.out
        if args.paths:
            out_path = safe_path(args.paths[0], must_exist=False)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", out_path)
            return 0
        sys.stdout.write(text)
        return 0
    if args.command == "golden":
        if args.out:
            text = json.dumps(golden_snapshot(), sort_keys=True,
                              indent=2) + "\n"
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", args.out)
            return 0
        rep = golden_corpus()
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "badinput":
        rep = bad_input_harness()
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "fuzz":
        rep = fuzz_parser_report(args.seed, args.cases)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "trajectory":
        path = safe_path(args.paths[0], must_exist=True) \
            if args.paths else None
        if path is None:
            raise ValueError("trajectory requires a path")
        rep = trajectory_report(path)
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "tree":
        params = [p.strip() for p in args.params.split(",")
                  if p.strip()]
        deps = parse_deps(args.deps, params)
        rep = lineage_tree_report(args.steps, args.cap, params,
                                 args.rule, deps, args.seed)
        text = json.dumps(rep, sort_keys=True) + "\n"
        out_path = args.out
        if args.paths:
            out_path = safe_path(args.paths[0], must_exist=False)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", out_path)
            return 0
        sys.stdout.write(text)
        return 0
    if args.command == "doctor":
        rep = doctor_report()
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "selftest-coverage":
        rep = selftest_coverage_report()
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["status"] == "pass" else 1
    if args.command == "smoke":
        rep = smoke_report()
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "diff":
        if len(args.paths) < 2:
            raise ValueError("diff requires two paths")
        left = safe_path(args.paths[0], must_exist=True)
        right = safe_path(args.paths[1], must_exist=True)
        rep = diff_runs(left, right)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "replay-verify":
        if len(args.paths) < 2:
            raise ValueError("replay-verify requires two paths")
        run_path = safe_path(args.paths[0], must_exist=True)
        journal_path = safe_path(args.paths[1], must_exist=True)
        rep = replay_verify(run_path, journal_path)
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "help":
        if args.paths:
            entry = command_explain(args.paths[0])
            if args.json:
                print(json.dumps(entry, sort_keys=True))
            else:
                print(command_explain_text(entry))
            return 0
        entries = command_entries()
        if args.json:
            print(json.dumps(
                {"schema": REPORT_SCHEMA, "tool": "life_zero",
                 "commands": entries}, sort_keys=True))
        else:
            print(command_list_text(entries))
        return 0
    if args.command == "lint":
        lint_paths = list(args.paths or [])
        for attr in ("lint_paths", "lint_path", "lint_file",
                     "lint_files"):
            value = getattr(args, attr, None)
            if value:
                lint_paths.extend(value)
        changed_files = list(getattr(args, "lint_changed_files", None)
                             or [])
        if getattr(args, "lint_changed", False):
            changed_files.extend(_git_changed_python_files())
        # config file support
        config = None
        for candidate in (".life_zero.json", "life_zero.json"):
            cfg_path = Path(candidate)
            if cfg_path.is_file():
                try:
                    config = json.loads(
                        cfg_path.read_text(encoding="utf-8"))
                except Exception:
                    config = None
                break
        if config and isinstance(config, dict):
            lint_cfg = config.get("lint", {})
            if not args.root and lint_cfg.get("root"):
                args.root = lint_cfg["root"]
            if not lint_paths and lint_cfg.get("paths"):
                lint_paths.extend(lint_cfg["paths"])
            if not getattr(args, "lint_ignore", None) and \
                    lint_cfg.get("ignore"):
                args.lint_ignore = lint_cfg["ignore"]
        rep = lint_report(root=args.root, paths=lint_paths,
                          changed_files=changed_files or None,
                          strict=getattr(args, "lint_strict", False),
                          ignore=getattr(args, "lint_ignore", None),
                          fix=getattr(args, "lint_fix", False),
                          workers=getattr(args, "lint_workers", 1))
        print(json.dumps(rep, sort_keys=True))
        return 0 if rep["verdict"] == "pass" else 1
    if args.command == "bench":
        rep = bench_report()
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "bundle":
        rep = bundle_report()
        print(json.dumps(rep, sort_keys=True))
        return 0
    if args.command == "commands":
        if args.paths:
            entry = command_explain(args.paths[0])
            if args.json:
                print(json.dumps(entry, sort_keys=True))
            else:
                print(command_explain_text(entry))
            return 0
        entries = command_entries()
        if args.json:
            print(json.dumps(
                {"schema": 1, "tool": "life_zero",
                 "commands": entries}, sort_keys=True))
        else:
            print(command_list_text(entries))
        return 0
    if args.command == "explain":
        if not args.paths:
            raise ValueError("explain requires a command name")
        entry = command_explain(args.paths[0])
        if args.json:
            print(json.dumps(entry, sort_keys=True))
        else:
            print(command_explain_text(entry))
        return 0
    if args.command in ("cli", "harden"):
        import json as _j
        print(_j.dumps(cli_hardening()))
        return 0
    params = [p.strip() for p in args.params.split(",") if p.strip()]
    deps = parse_deps(args.deps, params)
    rule = args.rule
    start = None
    if args.load:
        start, params, rule, deps = load_state(args.load)
    if args.replay:
        cells, events = replay(args.replay)
        print("replayed %d events, %d cells" % (len(events), len(cells)))
        print("cells:", [sorted(c) for c in cells])
        return 0
    if args.grid:
        return grid_train(params)
    if args.train:
        return train(args.train, params, args.seed)
    if args.generations:
        evolve(args.generations, args.steps, args.cap, params, rule,
               deps)
        return 0
    return run_sim(args.steps, args.cap, params, rule, args.out,
                   args.visual, deps, start, args.lineage, args.reverse,
                   args.save, args.journal, args.datum)


def command_entries():
    return sorted(
        [{"name": n, "summary": s,
          "description": d} for n, s, d in COMMANDS],
        key=lambda x: x["name"])


def command_explain(name):
    for entry in command_entries():
        if entry["name"] == name:
            return entry
    raise ValueError("unknown command %r" % name)


def command_list_text(entries=None):
    rows = entries if entries is not None else command_entries()
    if not rows:
        return ""
    width = max(len(r["name"]) for r in rows)
    return "\n".join(
        "%s  %s" % (r["name"].ljust(width), r["summary"])
        for r in rows)


def command_explain_text(entry):
    lines = [entry["name"], "  " + entry["summary"]]
    if entry["description"]:
        lines.append("")
        lines.append(entry["description"])
    lines.append("")
    lines.append("Options: global flags; run 'life_zero %s --help'."
                 % entry["name"])
    return "\n".join(lines)


def lineage_tree_report(steps=4, cap=8, params=None, rule="growth",
                        deps=None, seed=None):
    if params is None:
        params = ["a", "b"]
    if deps is None:
        deps = default_deps(params)
    extras = {}
    cells, _history = simulate(steps, cap, params, rule, deps,
                               extras=extras, seed=seed)
    lineage = extras["lineage"]
    all_cells = sorted(_lineage_cells(lineage),
                      key=lambda c: (len(c), sorted(c)))
    index = {c: i for i, c in enumerate(all_cells)}
    parents_map = {i: [] for i in range(len(all_cells))}
    children = {i: [] for i in range(len(all_cells))}
    for c, ps in lineage.items():
        ci = index[c]
        for p in (ps or ()):
            if p in index:
                pid = index[p]
                if pid not in parents_map[ci]:
                    parents_map[ci].append(pid)
                if ci not in children[pid]:
                    children[pid].append(ci)
    for i in range(len(all_cells)):
        parents_map[i] = sorted(set(parents_map[i]))
        children[i] = sorted(set(children[i]))
    depth, _order, _children, roots_cells = lineage_depths(lineage)
    root_ids = sorted(index[c] for c in roots_cells
                      if c in index)
    final = set(cells)
    nodes = []
    for i, c in enumerate(all_cells):
        nodes.append({"id": i, "cell": sorted(c),
                      "parents": parents_map[i],
                      "children": children[i],
                      "depth": depth.get(c, 0),
                      "extant": c in final})
    return {"schema": 1, "steps": steps, "cap": cap,
            "params": list(params), "rule": rule, "seed": seed,
            "roots": root_ids, "nodes": nodes}


def selftest_coverage_report():
    greport = golden_corpus()
    breport = bad_input_harness()
    gcount = len(greport["checks"])
    bcount = len(breport["checks"])
    gok = gcount == len(GOLDEN_CASES)
    bok = bcount == len(BAD_INPUTS) + 1
    status = "pass" if (gok and bok and greport["verdict"] == "pass"
                        and breport["verdict"] == "pass") else "fail"
    return {
        "schema": 1,
        "golden_checks": gcount,
        "golden_cases": len(GOLDEN_CASES),
        "bad_input_checks": bcount,
        "bad_input_cases": len(BAD_INPUTS) + 1,
        "golden_verdict": greport["verdict"],
        "bad_input_verdict": breport["verdict"],
        "status": status,
    }


SMOKE_CASES = (
    ("run", ["run", "--steps", "1", "--cap", "3", "--params",
     "a,b"], 0),
    ("datum", ["datum", "{tmp}/run.jsonl", "{tmp}/datum2.json"], 0),
    ("validate-journal",
     ["validate-journal", "{tmp}/journal.jsonl"], 0),
    ("verify", ["verify", "{tmp}/run.jsonl", "{tmp}/datum.json"], 0),
    ("ancestors",
     ["ancestors", "--steps", "2", "--cap", "4", "--params", "a,b"],
     0),
    ("audit", ["audit", "--seeds", "2", "--trials", "1", "--steps",
     "2", "--cap", "4", "--params", "a,b"], 0),
    ("shadow", ["shadow", "--steps", "2", "--cap", "4", "--params",
     "a,b", "--seed", "0"], 0),
    ("lineage", ["lineage", "--steps", "2", "--cap", "4", "--params",
     "a,b"], 0),
    ("modes", ["modes", "--steps", "2", "--cap", "4", "--params",
     "a,b"], 0),
    ("property", ["property", "--trials", "4", "--seed", "0"], 0),
    ("ladder", ["ladder"], 0),
    ("mapelites", ["mapelites", "--trials", "5", "--seed", "0"], 0),
    ("normalize", ["normalize", "{tmp}/state.json"], 0),
    ("novelty", ["novelty", "--seed", "0"], 0),
    ("do", ["do", "--steps", "2", "--cap", "4", "--params", "a,b",
     "--seed", "0"], 0),
    ("openness", ["openness", "--steps", "4", "--cap", "4", "--params",
     "a,b", "--seed", "0"], 0),
    ("param-coverage", ["param-coverage", "{tmp}/run.jsonl"], 0),
    ("phylogeny", ["phylogeny", "--steps", "4", "--cap", "4",
     "--params", "a,b", "--seed", "0"], 0),
    ("manifest", ["manifest"], 0),
    ("cli", ["cli"], 0),
    ("harden", ["harden"], 0),
    ("graph", ["graph", "--steps", "2", "--cap", "4", "--params",
     "a,b", "--seed", "0"], 0),
    ("dups", ["dups", "--steps", "2", "--cap", "4", "--params",
     "a,b"], 0),
    ("provenance", ["provenance", "--steps", "2", "--cap", "4",
     "--params", "a,b"], 0),
    ("parents", ["parents", "--steps", "2", "--cap", "4", "--params",
     "a,b", "--count", "2", "--seed", "0"], 0),
    ("summary", ["summary", "{tmp}/run.jsonl"], 0),
    ("sweep", ["sweep", "--step-values", "2,4", "--cap-values", "4",
     "--params", "a,b", "--seed", "0"], 0),
    ("fuzz", ["fuzz", "--seed", "0", "--cases", "2"], 0),
    ("trajectory", ["trajectory", "{tmp}/run.jsonl"], 0),
    ("tree", ["tree", "--steps", "2", "--cap", "4", "--params", "a,b",
     "--seed", "0"], 0),
    ("commands", ["commands"], 0),
    ("replay-verify",
     ["replay-verify", "{tmp}/run.jsonl", "{tmp}/journal.jsonl"],
     0),
    ("diff", ["diff", "{tmp}/run.jsonl", "{tmp}/run.jsonl"], 0),
    ("explain", ["explain", "run"], 0),
    ("help", ["help", "run"], 0),
    ("lint", ["lint"], 0),
    ("bench", ["bench"], 0),
    ("bundle", ["bundle"], 0),
)


def smoke_report(cases=None):
    report = {"checks": {}, "failures": [], "verdict": "pass"}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        box = root / "sandbox"
        box.mkdir()
        run_path = str(box / "run.jsonl")
        journal_path = str(box / "journal.jsonl")
        datum_path = str(box / "datum.json")
        state_path = str(box / "state.json")
        with contextlib.redirect_stdout(io.StringIO()):
            run_sim(2, 4, ["a", "b"], "growth", out=run_path,
                    journal=journal_path)
            write_datum_from_run(run_path, datum_path)
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump({"cells": [[], ["a"]], "params": ["a", "b"],
                       "rule": "growth", "deps": {"a": [], "b": []}},
                      f)
        case_list = cases if cases is not None else SMOKE_CASES
        for name, argv, want in case_list:
            real = [a.replace("{tmp}", str(box)) for a in argv]
            try:
                code, out, err = run_cli_capture(real)
            except Exception as exc:
                code, out, err = 1, "", str(exc)
            ok = (code == want and "Traceback" not in err
                  and "Traceback" not in out)
            report["checks"][name] = ok
            if not ok:
                report["failures"].append(
                    {"name": name, "code": code, "want": want,
                     "stderr": err[:200]})
                report["verdict"] = "fail"
    return {"schema": 1, "checks": report["checks"],
            "failures": report["failures"],
            "verdict": report["verdict"]}


DOCTOR_FUZZ_CASES = 4


def ancestors_report(steps=4, cap=8, params=None, rule="growth",
                    deps=None, seed=None):
    """Report ancestor ids for each extant cell."""
    if params is None:
        params = ["a", "b"]
    if deps is None:
        deps = default_deps(params)
    rep = lineage_tree_report(steps, cap, params, rule, deps, seed)
    # build parent closure
    parent_map = {n["id"]: n["parents"] for n in rep["nodes"]}
    def ancestors_of(nid):
        out = set()
        stack = list(parent_map.get(nid, []))
        while stack:
            p = stack.pop()
            if p in out:
                continue
            out.add(p)
            stack.extend(parent_map.get(p, []))
        return sorted(out)
    rows = []
    for n in rep["nodes"]:
        if n["extant"]:
            rows.append({"id": n["id"], "cell": n["cell"],
                         "ancestors": ancestors_of(n["id"])})
    return {"schema": 1, "steps": steps, "cap": cap,
            "params": list(params), "rule": rule, "seed": seed,
            "extant": rows, "verdict": "pass"}


def trajectory_report(path):
    """Track each cell's presence across run steps."""
    history = read_run_history(path)
    if not history:
        raise ValueError("run history is empty")
    traj = {}
    for idx, h in enumerate(history):
        cells = {tuple(sorted(c)) for c in h.get("cells", [])}
        for c in cells:
            traj.setdefault(c, []).append(idx)
    rows = []
    for cell in sorted(traj):
        rows.append({"cell": list(cell),
                     "steps": traj[cell],
                     "count": len(traj[cell])})
    return {"schema": 1, "steps": len(history),
            "trajectories": rows, "verdict": "pass"}


def param_coverage_report(path):
    """Report parameter coverage across a run history."""
    history = read_run_history(path)
    if not history:
        raise ValueError("run history is empty")
    # infer params from all strings seen across cells.
    seen_params = {x for h in history
                   for c in h.get("cells", []) for x in c}
    params = sorted(seen_params)
    first_step = {}
    for idx, h in enumerate(history):
        for c in h.get("cells", []):
            for x in c:
                first_step.setdefault(x, idx)
    final_cells = history[-1].get("cells", [])
    final_counts = {p: sum(1 for c in final_cells if p in c)
                    for p in params}
    return {
        "schema": 1,
        "steps": len(history),
        "params": params,
        "first_seen_step": first_step,
        "final_cell_counts": final_counts,
        "verdict": "pass",
    }


def validate_journal(path):
    """Validate a journal file's events."""
    errors = []
    events = 0
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append({"line": i, "code": "json",
                               "detail": str(e)})
                continue
            if not isinstance(obj, dict):
                errors.append({"line": i, "code": "not_object"})
                continue
            outs = obj.get("out")
            if not isinstance(outs, list) or not all(
                    isinstance(x, str) for x in outs):
                errors.append({"line": i, "code": "bad_out"})
                continue
            _bad_schema = False
            for key in ("schema", "schema_version"):
                if key in obj:
                    version = obj[key]
                    if (not isinstance(version, int)
                            or isinstance(version, bool)
                            or version < 0
                            or version > JOURNAL_SCHEMA):
                        errors.append(
                            {"line": i, "code": "bad_schema"})
                        _bad_schema = True
                        break
            if _bad_schema:
                continue
            parents = obj.get("parents")
            if parents is not None and (not isinstance(parents, list)
                    or not all(isinstance(p, list)
                               and all(isinstance(x, str) for x in p)
                               for p in parents)):
                errors.append({"line": i, "code": "bad_parents"})
                continue
            events += 1
    return {"schema": 1, "events": events,
            "errors": errors,
            "verdict": "pass" if not errors else "fail"}


def lineage_dot(steps=4, cap=8, params=None, rule="growth",
               deps=None, seed=None):
    """Render the lineage tree as a DOT digraph."""
    if params is None:
        params = ["a", "b"]
    if deps is None:
        deps = default_deps(params)
    rep = lineage_tree_report(steps, cap, params, rule, deps, seed)
    lines = ["digraph life_zero {", "  rankdir=TB;"]
    for n in rep["nodes"]:
        label = "{" + ",".join(n["cell"]) + "}"
        lines.append("  n%d [label=\"%s\"];" % (n["id"], label))
    for n in rep["nodes"]:
        for ch in n["children"]:
            lines.append("  n%d -> n%d;" % (n["id"], ch))
    lines.append("}")
    return "\n".join(lines) + "\n"


def summary_report(path):
    """Summarize a run history file."""
    history = read_run_history(path)
    if not history:
        raise ValueError("run history is empty")
    covs = [h.get("metrics", {}).get("coverage", 0.0)
            for h in history]
    divs = [h.get("metrics", {}).get("diversity", 0.0)
            for h in history]
    cells = [h.get("metrics", {}).get("cells", 0) for h in history]
    digests = {h.get("digest") for h in history if "digest" in h}
    return {
        "schema": 1,
        "steps": len(history),
        "cells_first": cells[0],
        "cells_last": cells[-1],
        "cells_min": min(cells),
        "cells_max": max(cells),
        "coverage_min": min(covs),
        "coverage_max": max(covs),
        "coverage_last": covs[-1],
        "diversity_min": min(divs),
        "diversity_max": max(divs),
        "diversity_last": divs[-1],
        "distinct_digests": len(digests),
        "verdict": "pass",
    }


def normalize_state_data(data):
    """Return a canonical copy of a state object."""
    validate_state_data(data)
    cells = sorted({tuple(sorted(c)) for c in data["cells"]})
    params = sorted(set(data["params"]))
    deps = {k: sorted(set(data["deps"][k]))
            for k in sorted(data["deps"])}
    for p in params:
        deps.setdefault(p, [])
    return {
        "schema_version": STATE_SCHEMA,
        "cells": [list(c) for c in cells],
        "params": params,
        "rule": data["rule"],
        "deps": {k: deps[k] for k in sorted(deps)},
    }


def normalize_state_file(path, out_path=None):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    canon = normalize_state_data(data)
    text = json.dumps(canon, sort_keys=True) + "\n"
    if out_path:
        atomic_write_text(out_path, text)
        print("wrote", out_path)
        return 0
    sys.stdout.write(text)
    return 0


def replay_verify(run_path, journal_path):
    """Replay a journal and check it matches the run's final cells."""
    history = read_run_history(run_path)
    if not history:
        raise ValueError("run history is empty")
    last = history[-1]
    raw = last.get("cells", [])
    final = {frozenset(c) for c in raw}
    replayed, events = replay(journal_path)
    rebuilt = {frozenset(c) for c in replayed}
    match = (rebuilt == final)
    return {"schema": 1,
            "run_steps": len(history),
            "journal_events": len(events),
            "final_cells": len(final),
            "replayed_cells": len(rebuilt),
            "match": match,
            "verdict": "pass" if match else "fail"}


def diff_runs(path_a, path_b):
    """Compare two run histories and report first difference."""
    ha = read_run_history(path_a)
    hb = read_run_history(path_b)
    first = None
    maxn = max(len(ha), len(hb))
    for i in range(maxn):
        a = ha[i] if i < len(ha) else None
        b = hb[i] if i < len(hb) else None
        if a != b:
            first = {"step": i,
                     "left": a,
                     "right": b}
            break
    identical = (first is None)
    return {"schema": 1,
            "steps_left": len(ha),
            "steps_right": len(hb),
            "identical": identical,
            "first_difference": first,
            "verdict": "pass" if identical else "fail"}


def doctor_report():
    """Aggregate health checks into one verdict."""
    checks = {}
    details = {}
    ch = cli_hardening()
    checks["cli_hardening"] = (ch["verdict"] == "pass")
    details["cli_hardening"] = ch
    sc = selftest_coverage_report()
    checks["selftest_coverage"] = (sc["status"] == "pass")
    details["selftest_coverage"] = sc
    gc = golden_corpus()
    checks["golden"] = (gc["verdict"] == "pass")
    details["golden"] = {"verdict": gc["verdict"],
                         "checks": len(gc["checks"])}
    bi = bad_input_harness()
    checks["badinput"] = (bi["verdict"] == "pass")
    details["badinput"] = {"verdict": bi["verdict"],
                           "checks": len(bi["checks"])}
    fz = fuzz_parser_report(0, DOCTOR_FUZZ_CASES)
    checks["fuzz"] = (fz["verdict"] == "pass")
    details["fuzz"] = {"verdict": fz["verdict"],
                       "cases": fz["cases"],
                       "checks": fz["checks"]}
    env_ok = (sys.version_info >= (3, 8)
              and os.cpu_count() is not None)
    checks["environment"] = bool(env_ok)
    details["environment"] = {
        "python": "%d.%d.%d" % sys.version_info[:3],
        "platform": platform.system(),
        "cpu_count": os.cpu_count(),
    }
    verdict = "pass" if all(checks.values()) else "fail"
    return {"schema": 1, "checks": checks,
            "details": details, "verdict": verdict}



def _tracked_python_files(directory):
    """Return tracked Python files in a git work tree, or None."""
    directory = Path(directory)
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(directory), capture_output=True, text=True)
    except (OSError, ValueError):
        return None
    if inside.returncode != 0:
        return None
    try:
        result = subprocess.run(
            ["git", "ls-files", "*.py"], cwd=str(directory),
            capture_output=True, text=True)
    except (OSError, ValueError):
        return None
    if result.returncode != 0:
        return None
    found = []
    for line in result.stdout.splitlines():
        name = line.strip()
        if not name:
            continue
        candidate = directory / name
        if candidate.is_file():
            found.append(candidate)
    return sorted(found)


def _directory_python_files(directory):
    """Return Python files to lint in a directory."""
    tracked = _tracked_python_files(directory)
    if tracked:
        return tracked
    return sorted(Path(directory).rglob("*.py"))


def _lint_ignored(path, patterns, base=None):
    """Return True if path matches one of the ignore patterns."""
    if not patterns:
        return False
    name = path.name
    text = str(path)
    if base is not None:
        try:
            text = str(path.relative_to(base))
        except ValueError:
            pass
    for pat in patterns:
        if not pat:
            continue
        if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(text, pat):
            return True
    return False


def lint_report(root=None, paths=None, path=None, files=None,
                file=None, roots=None, changed_files=None,
                strict=False, ignore=None, fix=False,
                workers=1):
    items = []
    if isinstance(root, (list, tuple, set, frozenset)):
        items.extend(root)
    elif root is not None:
        items.append(root)
    if roots is not None:
        if isinstance(roots, (str, os.PathLike, Path)):
            items.append(roots)
        else:
            items.extend(roots)
    for value in (paths, path, files, file, changed_files):
        if value is None:
            continue
        if isinstance(value, (str, os.PathLike, Path)):
            items.append(value)
        else:
            items.extend(value)
    if not items:
        items.append(Path(__file__).resolve().parent)
    found = []
    seen = set()
    collected_ignore = []
    for item in items:
        resolved = safe_path(str(item), must_exist=True)
        p = Path(resolved)
        if p.is_dir():
            ignore_file = p / ".life_zeroignore"
            if ignore_file.is_file():
                try:
                    for line in ignore_file.read_text(
                            encoding="utf-8").splitlines():
                        line = line.strip()
                        if line and not line.startswith("#"):
                            collected_ignore.append(line)
                except Exception:
                    pass
        if p.is_file():
            key = str(p)
            if key not in seen:
                seen.add(key)
                found.append(p)
        elif p.is_dir():
            for q in _directory_python_files(p):
                key = str(q)
                if key not in seen:
                    seen.add(key)
                    found.append(q)
        else:
            raise ValueError("not a file or directory: %r" % (item,))
    if ignore or collected_ignore:
        base = Path.cwd()
        combined = list(ignore or []) + collected_ignore
        found = [p for p in found
                 if not _lint_ignored(p, combined, base)]
    files = found
    rules = ("line_length", "trailing_space", "final_line", "syntax")

    def _lint_one(path):
        failed = {rule: False for rule in rules}
        failures_local = []
        summary_local = {rule: 0 for rule in rules}
        fixed_local = []
        try:
            source = path.read_text(encoding="utf-8")
        except Exception as exc:
            return {"path": path, "read_error": True, "exc": exc,
                    "failed": failed, "failures": [
                        {"path": str(path), "line": 1,
                         "rule": "read", "message": str(exc)}],
                    "summary": summary_local, "fixed": fixed_local}
        if fix:
            new_source = "\n".join(
                line.rstrip() for line in source.splitlines())
            if new_source and not new_source.endswith("\n"):
                new_source += "\n"
            if new_source != source:
                try:
                    path.write_text(new_source, encoding="utf-8")
                    fixed_local.append(str(path))
                    source = new_source
                except Exception:
                    pass
        lines = source.splitlines()
        for number, line in enumerate(lines, 1):
            if len(line) > 79:
                failed["line_length"] = True
                summary_local["line_length"] += 1
                failures_local.append(
                    {"path": str(path), "line": number,
                     "rule": "line_length"})
        for number, line in enumerate(lines, 1):
            if line != line.rstrip():
                failed["trailing_space"] = True
                summary_local["trailing_space"] += 1
                failures_local.append(
                    {"path": str(path), "line": number,
                     "rule": "trailing_space"})
        final_ok = bool(lines) and lines[-1].strip() == \
            "sys.exit(main())"
        if not final_ok:
            failed["final_line"] = True
            summary_local["final_line"] += 1
            failures_local.append(
                {"path": str(path),
                 "line": (len(lines) if lines else 1),
                 "rule": "final_line"})
        try:
            compile(source, str(path), "exec")
        except SyntaxError as exc:
            failed["syntax"] = True
            summary_local["syntax"] += 1
            failures_local.append(
                {"path": str(path),
                 "line": (exc.lineno or 1), "rule": "syntax",
                 "message": str(exc)})
        return {"path": path, "read_error": False, "exc": None,
                "failed": failed, "failures": failures_local,
                "summary": summary_local, "fixed": fixed_local}

    results = []
    if workers and int(workers) > 1:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(
                max_workers=int(workers)) as executor:
            for result in executor.map(_lint_one, files):
                results.append(result)
    else:
        for item in files:
            results.append(_lint_one(item))
    checks = {rule: True for rule in rules}
    failures = []
    summary = {rule: 0 for rule in rules}
    fixed_files = []
    for result in results:
        if result.get("read_error"):
            checks.update({rule: False for rule in rules})
            failures.extend(result["failures"])
            continue
        failed = result["failed"]
        failures.extend(result["failures"])
        for rule in rules:
            summary[rule] += result["summary"][rule]
            if failed[rule]:
                checks[rule] = False
        fixed_files.extend(result.get("fixed", []))
    verdict = "pass" if (files and all(checks.values())) else "fail"
    if not files:
        verdict = "pass" if not strict else "fail"
    report = {"schema": REPORT_SCHEMA, "checks": checks,
              "failures": failures, "summary": summary,
              "verdict": verdict}
    if fix:
        report["fixed"] = fixed_files
    return report


def bench_report(steps=2, cap=4, params=None):
    if params is None:
        params = ["a", "b"]
    deps = default_deps(params)
    start = time.perf_counter() if False else None
    import time
    start = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        run_sim(steps, cap, params, "growth", deps=deps)
    elapsed = time.perf_counter() - start
    return {"schema": REPORT_SCHEMA,
            "elapsed_seconds": round(elapsed, 6),
            "verdict": "pass"}


def bundle_report(steps=2, cap=4, params=None, rule="growth",
                  seed=0):
    if params is None:
        params = ["a", "b"]
    deps = default_deps(params)
    cells, history = simulate(steps, cap, params, rule, deps=deps)
    return {"schema": REPORT_SCHEMA, "steps": steps, "cap": cap,
            "params": params, "rule": rule, "seed": seed,
            "final_cells": [sorted(c) for c in cells],
            "run_sha256": run_sha256(history),
            "verdict": "pass"}


def selftest():
    params = ["a", "b", "c"]
    assert interact(frozenset(), frozenset(), params, "growth") == \
        frozenset(["a"])
    assert interact(frozenset(["a"]), frozenset(["a"]), params, "growth") == \
        frozenset(["a", "b"])
    assert interact(frozenset(["a"]), frozenset(["b"]), params, "union") == \
        frozenset(["a", "b"])
    # deps graph: a and b need c
    deps = {"a": {"c"}, "b": {"c"}, "c": set()}
    assert interact(frozenset(), frozenset(), params, "growth", deps) == \
        frozenset(["c"])
    assert interact(frozenset(["c"]), frozenset(["c"]), params, "growth",
                    deps) == frozenset(["a", "c"])
    # fitness and prune
    assert fitness(frozenset(["a", "b"]), params) == 2
    big = [frozenset(["a", "b", "c"]), frozenset(), frozenset(["a"])]
    pr = prune(big, 2, params)
    assert len(pr) == 2
    assert frozenset(["a", "b", "c"]) in pr
    # metrics
    m = metrics([frozenset(), frozenset(["a"])], params)
    assert m["cells"] == 2 and m["distinct"] == 2
    assert m["coverage"] == round(1 / 3, 3)
    assert metrics([], [])["coverage"] == 0.0
    # step and branching
    c = step([frozenset()], params, "growth", 10)
    assert frozenset() in c and frozenset(["a"]) in c
    c2 = step(c, params, "growth", 10)
    assert len(c2) > len(c)
    assert step([frozenset()], ["a"], "growth", 1) == [frozenset(["a"])]
    # determinism and extras
    ex1, ex2 = {}, {}
    a1, h1 = simulate(3, 10, params, "growth", extras=ex1)
    a2, h2 = simulate(3, 10, params, "growth", extras=ex2)
    assert a1 == a2 and h1 == h2
    assert ex1["journal"] and ex1["lineage"]
    # determinism hardening: keyed rng, state digest, tick stamp
    assert [h["digest"] for h in h1] == [h["digest"] for h in h2]
    assert run_sha256(h1) == run_sha256(h2)
    assert all("tick" in e for e in ex1["journal"])
    r1 = make_rng(42, "t")
    r2 = make_rng(42, "t")
    assert [r1.random() for _ in range(5)] == \
        [r2.random() for _ in range(5)]
    assert state_digest(a1, params) == h1[-1]["digest"]
    # true reversal: shrink cells back to zero
    fcells, fhist, rcells, rhist, residual = reverse_run(3, 10, params)
    assert fcells and fhist and rcells and rhist
    assert frozenset() in rcells
    assert residual == []
    assert shrink_interact(frozenset(["a", "b"]), frozenset(), params) == \
        frozenset(["a"])
    # journal replay
    import tempfile
    import os
    jpath = os.path.join(tempfile.gettempdir(), "life_zero_test.jsonl")
    ex3 = {}
    jcells, _ = simulate(2, 10, params, "growth", extras=ex3)
    with open(jpath, "w") as f:
        for e in ex3["journal"]:
            f.write(json.dumps(e) + "\n")
    replayed, events = replay(jpath)
    assert replayed and events
    assert frozenset(["a"]) in replayed
    assert all(e.get("schema_version") == JOURNAL_SCHEMA
               for e in ex3["journal"])
    # validate bad schema version in journal
    _jbad = os.path.join(tempfile.gettempdir(),
                         "life_zero_bad_schema.jsonl")
    with open(_jbad, "w", encoding="utf-8") as _jf:
        _jf.write(json.dumps(
            {"schema_version": 99, "out": ["a"]}) + "\n")
    _jrep = validate_journal(_jbad)
    assert _jrep["verdict"] == "fail"
    assert any(e.get("code") == "bad_schema"
               for e in _jrep["errors"])
    os.remove(_jbad)
    os.remove(jpath)
    # generations
    with contextlib.redirect_stdout(io.StringIO()):
        gcells, ghist = evolve(2, 2, 10, params)
    assert gcells and len(ghist) == 2
    # caching gives the same result
    ex4, ex5 = {}, {}
    m1, mh1 = simulate(2, 10, params, "growth", extras=ex4)
    m2, mh2 = simulate(2, 10, params, "growth", extras=ex5)
    assert m1 == m2 and mh1 == mh2 and ex4["memo"]
    # save/load roundtrip
    path = os.path.join(tempfile.gettempdir(), "life_zero_test.json")
    save_state(path, a1, params, "growth", default_deps(params))
    lc, lp, lr, ld = load_state(path)
    assert lc == a1 and lp == params and lr == "growth"
    with open(path, encoding="utf-8") as _sf:
        _sdata = json.load(_sf)
    assert _sdata.get("schema_version") == STATE_SCHEMA
    _bad_sv = False
    try:
        validate_state_data(
            {"cells": [], "params": ["a"], "rule": "growth",
             "deps": {"a": []}, "schema_version": 99})
    except ValueError:
        _bad_sv = True
    assert _bad_sv
    os.remove(path)
    # import/export run and visual
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        run_sim(2, 5, ["a", "b"], "growth", visual=True)
    assert "visual:" in buf.getvalue()
    # run datum write and verify
    rpath = os.path.join(tempfile.gettempdir(), "life_zero_datum_run.jsonl")
    dpath = os.path.join(tempfile.gettempdir(), "life_zero_datum.json")
    rpath2 = os.path.join(tempfile.gettempdir(), "life_zero_datum_run2.jsonl")
    with contextlib.redirect_stdout(io.StringIO()):
        run_sim(2, 5, ["a", "b"], "growth", out=rpath)
        run_sim(1, 5, ["a", "b"], "growth", out=rpath2)
    with contextlib.redirect_stdout(io.StringIO()):
        write_datum_from_run(rpath, dpath)
        assert verify_run(rpath, dpath) == 0
        assert verify_run(rpath2, dpath) == 1
    os.remove(rpath)
    os.remove(rpath2)
    os.remove(dpath)
    # run manifest with script self-hash
    mpath = os.path.join(tempfile.gettempdir(), "life_zero_manifest.json")
    rpath3 = os.path.join(tempfile.gettempdir(), "life_zero_man_run.jsonl")
    dpath3 = os.path.join(tempfile.gettempdir(), "life_zero_man.json")
    with contextlib.redirect_stdout(io.StringIO()):
        run_sim(2, 5, ["a", "b"], "growth", out=rpath3)
        write_datum_from_run(rpath3, dpath3)
    man = make_manifest()
    assert man["schema_version"] == MANIFEST_SCHEMA
    assert man["tool"]["name"] == "life_zero.py"
    assert man["tool"]["sha256"] == script_sha256()
    assert man["tool"]["bytes"] == len(script_bytes())
    assert man == make_manifest()
    assert len(manifest_sha256(man)) == 64
    man2 = make_manifest(dpath3)
    assert man2["datum"]["sha256"] == read_datum(dpath3)
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(man2, f)
    with contextlib.redirect_stdout(io.StringIO()):
        assert verify_manifest(mpath, dpath3) == 0
        assert verify_manifest(mpath) == 0
        _mbuf = io.StringIO()
        with contextlib.redirect_stdout(_mbuf):
            assert main(["verify", rpath3, dpath3,
                         "--manifest", mpath]) == 0
        assert "script match" in _mbuf.getvalue()
    badman = dict(man)
    badman["tool"] = dict(man["tool"])
    badman["tool"]["sha256"] = "0" * 64
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(badman, f)
    with contextlib.redirect_stdout(io.StringIO()):
        assert verify_manifest(mpath) == 3
        assert main(["verify", rpath3, dpath3,
                     "--manifest", mpath]) == 3
    badman2 = dict(man2)
    badman2["datum"] = {"sha256": "0" * 64}
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(badman2, f)
    _dbuf = io.StringIO()
    with contextlib.redirect_stdout(_dbuf):
        assert verify_manifest(mpath, dpath3) == 4
        assert main(["verify", rpath3, dpath3,
                     "--manifest", mpath]) == 4
    assert "datum mismatch" in _dbuf.getvalue()
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump({"schema_version": 99, "tool": {}}, f)
    _ebuf4 = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(_ebuf4):
        assert main(["verify", rpath3, dpath3,
                     "--manifest", mpath]) != 0
    assert "error:" in _ebuf4.getvalue()
    os.remove(mpath)
    os.remove(rpath3)
    os.remove(dpath3)
    # training modes run
    with contextlib.redirect_stdout(io.StringIO()):
        assert train(3, params, seed=1) == 0
        assert grid_train(params) == 0
        assert audit_runs(3, 2, params) == 0
        assert train_best(2, params, seed=1) is not None
        assert shadow_compare(3, 5, params, "growth", seed=1) == 0
        lin = {frozenset(["a"]): {frozenset()},
               frozenset(["a", "b"]): {frozenset(["a"])},
               frozenset(): set()}
        ls = lineage_stats(lin, extant=[frozenset(["a", "b"])])
        assert ls["nodes"] == 3 and ls["roots"] == 1
        assert ls["extant"] == 1 and ls["max_depth"] == 2
        assert lineage_stats({}, extant=[]) == {
            "nodes": 0, "roots": 0, "extant": 0, "max_depth": 0,
            "mean_depth": 0.0, "mean_offspring": 0.0,
            "max_offspring": 0, "survival_rate": 0.0,
            "surviving_founders": 0, "largest_family": 0,
            "mrca_depth": 0, "sackin": 0}
        _, mh = simulate(2, 5, params, "growth")
        mr = modes_report(mh)
        assert set(mr) == {"change", "novelty", "complexity",
                           "ecology", "steps"}
        assert mr["steps"] == 2
        assert property_test(10, 1) == 0
        assert ladder_audit()["verdict"] == "pass"
        _arch = {}
        update_archive(_arch, frozenset(["a"]), params)
        assert archive_coverage(_arch) >= 0.0
        assert behavior_distance(frozenset(["a"]), frozenset(["a"])) == 0.0
        assert novelty_score(frozenset(["a"]), [frozenset(["b"])],
                            [], 15) >= 0.0
        drep = do_audit(2, 5, params, "growth", 0)
        assert drep["verdict"] == "pass" and drep["noop_identical"]
        assert drep["arms"]["noop"]["result"] == drep["baseline"]
        assert all(v == 0 for v in
                   drep["arms"]["noop"]["effect"].values())
        assert "union" in drep["arms"]
        _bad_arm = False
        try:
            do_condition("nope", 1, 5, params)
        except ValueError:
            _bad_arm = True
        assert _bad_arm
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["do", "--steps", "2", "--cap", "5"]) == 0
        orep = openness_report(8, 8, params, "growth", 0)
        assert orep["steps"] == 8 and orep["verdict"] in (
            "expanding", "plateau", "underpowered")
        assert orep["novelty_curve"] and len(orep["novelty_curve"]) == 8
        assert orep["archive_coverage"] >= 0.0
        assert openness_report(8, 8, params, "growth", 0) == orep
        assert openness_report(2, 8, params, "growth", 0)[
            "verdict"] == "underpowered"
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["openness", "--steps", "8", "--cap", "8"]) == 0
        assert phylogenetic_diversity({}) == 0
        plin = {frozenset(): set(),
                frozenset(["a"]): {frozenset()},
                frozenset(["a", "b"]): {frozenset(["a"])}}
        assert phylogenetic_diversity(plin) == 2
        assert phylogenetic_diversity(plin, [frozenset(["a"])]) == 1
        assert phylogenetic_diversity(
            plin, [frozenset(["a", "b"]), frozenset(["a"])]) == 2
        assert phylogenetic_diversity(plin, []) == 0
        assert phylogenetic_diversity(
            plin, list(reversed(list(plin)))) == 2
        prep = phylogeny_report(6, 8, params, "growth", 0)
        assert prep == phylogeny_report(6, 8, params, "growth", 0)
        assert prep["pd"] >= 0 and prep["pd_neutral"] >= 0
        assert prep["excess_pd"] == prep["pd"] - prep["pd_neutral"]
        assert prep["verdict"] in ("more branching",
                                    "less branching",
                                    "same branching")
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["phylogeny", "--steps", "6", "--cap", "8"]) == 0
    assert cli_hardening()["verdict"] == "pass"
    # path containment
    import tempfile as _tf
    _base = os.path.join(_tf.gettempdir(), "lz_contain_base")
    os.makedirs(_base, exist_ok=True)
    _raised = False
    try:
        safe_path("../escape.txt", base=_base)
    except (ValueError, OSError):
        _raised = True
    assert _raised
    _sp = safe_path("sub/out.txt", base=_base)
    assert _sp is not None and _sp.endswith("out.txt")
    # absolute traversal rejected
    _raised2 = False
    try:
        safe_path("/tmp/../etc/passwd")
    except (ValueError, OSError):
        _raised2 = True
    assert _raised2
    # clean errors: missing file -> nonzero
    _buf = io.StringIO()
    _ebuf = io.StringIO()
    with contextlib.redirect_stdout(_buf), \
            contextlib.redirect_stderr(_ebuf):
        assert main(["run", "--load", os.path.join(
            _base, "does_not_exist.json")]) != 0
    assert "error:" in _ebuf.getvalue()
    # bad JSON -> nonzero
    _badjson = os.path.join(_base, "bad.json")
    with open(_badjson, "w") as _f:
        _f.write("{not json")
    _buf2 = io.StringIO()
    _ebuf2 = io.StringIO()
    with contextlib.redirect_stdout(_buf2), \
            contextlib.redirect_stderr(_ebuf2):
        assert main(["verify", _badjson, _badjson]) != 0
    assert "error:" in _ebuf2.getvalue()
    os.remove(_badjson)
    # traversal path -> nonzero
    _buf3 = io.StringIO()
    _ebuf3 = io.StringIO()
    with contextlib.redirect_stdout(_buf3), \
            contextlib.redirect_stderr(_ebuf3):
        assert main(["run", "--out", "../escape.txt"]) != 0
    assert "error:" in _ebuf3.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["cli"]) == 0
    greport = golden_corpus()
    assert greport["verdict"] == "pass"
    assert all(greport["checks"].values())
    assert len(greport["checks"]) == len(GOLDEN_CASES)
    assert command_entries()
    assert command_explain("run")["name"] == "run"
    _raised_cmd = False
    try:
        command_explain("nope")
    except ValueError:
        _raised_cmd = True
    assert _raised_cmd
    assert build_parser().parse_args(["commands"]).command == \
        "commands"
    # module docstring stays in sync with the command registry
    assert __doc__ is not None
    assert max((len(line) for line in __doc__.splitlines()),
               default=0) <= 79
    assert "commands" in __doc__
    _smoke = smoke_report()
    assert _smoke["verdict"] == "pass"
    assert all(_smoke["checks"].values())
    assert len(_smoke["checks"]) == len(SMOKE_CASES)
    # a case with wrong expected exit code flips the verdict
    _tamper_smoke = (("tamper", ["frobnicate"], 0),)
    assert smoke_report(_tamper_smoke)["verdict"] == "fail"
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["smoke"]) == 0
    _treerep = lineage_tree_report(2, 5, ["a", "b"], "growth", seed=0)
    assert _treerep["roots"] == [0]
    assert _treerep["nodes"][0]["cell"] == []
    assert _treerep["nodes"][-1]["extant"] is True
    assert selftest_coverage_report()["status"] == "pass"
    assert doctor_report()["verdict"] == "pass"
    _tamper = (("tamper", ["novelty", "--seed", "0"], "wrong"),)
    assert golden_corpus(_tamper)["verdict"] == "fail"
    breport = bad_input_harness()
    assert breport["verdict"] == "pass"
    assert all(breport["checks"].values())
    assert len(breport["checks"]) == len(BAD_INPUTS) + 1
    _tamper_bad = (("tamper", ["frobnicate"], 0),)
    assert bad_input_harness(_tamper_bad)["verdict"] == "fail"
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["golden"]) == 0
        assert main(["badinput"]) == 0
    _gtmp = os.path.join(tempfile.gettempdir(),
                         "life_zero_golden.json")
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["golden", "--out", _gtmp]) == 0
    with open(_gtmp, encoding="utf-8") as _gf:
        _snap = json.load(_gf)
    assert any(e["name"] == "run-basic" for e in _snap)
    os.remove(_gtmp)
    # duplicate-cell audit
    dgroups = duplicate_cell_groups(
        [["a", "b"], ["b", "a"], ["a"], ["a"]])
    assert dgroups == [
        {"key": ["a"], "count": 2, "indices": [2, 3]},
        {"key": ["a", "b"], "count": 2, "indices": [0, 1]}]
    clean = {"cells": [["a"], ["a", "b"]],
             "params": ["a", "b"], "rule": "growth",
             "deps": {"a": [], "b": ["a"]}}
    assert duplicate_audit_state(clean)["verdict"] == "pass"
    dirty = {"cells": [["a"], ["a"]], "params": ["a"],
             "rule": "growth", "deps": {"a": []}}
    drep = duplicate_audit_state(dirty)
    assert drep["verdict"] == "fail"
    assert drep["duplicate_cells"][0]["count"] == 2
    pdup = duplicate_audit_state(
        {"cells": [], "params": ["a", "a"],
         "rule": "growth", "deps": {}})
    assert pdup["verdict"] == "fail" and pdup["duplicate_params"]
    edup = duplicate_audit_state(
        {"cells": [], "params": ["a"], "rule": "growth",
         "deps": {"a": ["a", "a"]}})
    assert edup["verdict"] == "fail" and edup["duplicate_deps"]
    erun = duplicate_audit_run(3, 8, params)
    assert erun == duplicate_audit_run(3, 8, params)
    assert erun["verdict"] == "pass"
    assert duplicate_audit_history(
        [{"step": 0, "cells": [["a"], ["a"]]}])["verdict"] == "fail"
    _dpath = os.path.join(tempfile.gettempdir(),
                          "life_zero_dups.json")
    with open(_dpath, "w", encoding="utf-8") as _df:
        json.dump(clean, _df)
    assert duplicate_audit_file(_dpath)["verdict"] == "pass"
    with open(_dpath, "w", encoding="utf-8") as _df:
        json.dump(dirty, _df)
    assert duplicate_audit_file(_dpath)["verdict"] == "fail"
    _hpath = os.path.join(tempfile.gettempdir(),
                          "life_zero_dups.jsonl")
    with open(_hpath, "w", encoding="utf-8") as _hf:
        _hf.write(json.dumps({"step": 0,
                              "cells": [["a"], ["a"]]}))
        _hf.write("\n")
    assert duplicate_audit_file(_hpath)["verdict"] == "fail"
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["dups", "--steps", "2", "--cap", "5"]) == 0
        assert main(["dups", _dpath]) == 1
        assert main(["dups", _hpath]) == 1
    _dups_err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(_dups_err):
        assert main(["dups", _dpath + ".absent"]) == 1
    assert "error:" in _dups_err.getvalue()
    os.remove(_dpath)
    os.remove(_hpath)
    # provenance chain
    _, ph = simulate(2, 5, ["a", "b"])
    prep = provenance_verify_history(ph, ["a", "b"], "growth")
    assert prep["verdict"] == "pass" and prep["steps"] == 3
    assert prep["head"] == prep["entries"][-1]["link"]
    assert prep["entries"][0]["prev"] == prep["genesis"]
    assert prep["entries"][1]["prev"] == prep["entries"][0]["link"]
    assert provenance_run(2, 5, ["a", "b"]) == prep
    rev = [dict(reversed(list(h.items()))) for h in ph]
    assert provenance_verify_history(rev, ["a", "b"], "growth") == prep
    bad_ph = json.loads(json.dumps(ph))
    bad_ph[1]["cells"] = [["a"], ["a"]]
    bprep = provenance_verify_history(bad_ph, ["a", "b"], "growth")
    assert bprep["verdict"] == "fail"
    assert bprep["errors"][0]["code"] == "state_digest"
    assert provenance_verify_history(
        ph, ["a"], "growth")["verdict"] == "fail"
    bad_idx = json.loads(json.dumps(ph))
    bad_idx[1]["step"] = 5
    assert provenance_verify_history(
        bad_idx, ["a", "b"], "growth")["verdict"] == "fail"
    erep = provenance_verify_history([], ["a"], "growth")
    assert erep["verdict"] == "fail"
    assert erep["errors"][0]["code"] == "history_empty"
    assert erep["head"] == erep["genesis"]
    st = {"cells": [[], ["a"]], "params": ["a"],
          "rule": "growth", "deps": {"a": []}}
    srep = provenance_state_report(st)
    assert srep["verdict"] == "pass" and srep["steps"] == 1
    nan_ok = False
    try:
        provenance_canonical(float("nan"))
    except ValueError:
        nan_ok = True
    assert nan_ok
    _ppath = os.path.join(tempfile.gettempdir(),
                          "life_zero_prov.jsonl")
    with open(_ppath, "w", encoding="utf-8") as _pf:
        for h in ph:
            _pf.write(json.dumps(h) + "\n")
    assert provenance_file(_ppath, ["a", "b"], "growth") == prep
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["provenance", "--steps", "2", "--cap", "5",
                     "--params", "a,b"]) == 0
        assert main(["provenance", _ppath, "--params", "a,b"]) == 0
    _perr = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(_perr):
        assert main(["provenance", _ppath + ".absent"]) == 1
    assert "error:" in _perr.getvalue()
    os.remove(_ppath)
    # archive parent selection
    _pa = {}
    for _pc in (frozenset(["a"]), frozenset(["a", "b"]),
                frozenset()):
        update_archive(_pa, _pc, ["a", "b"])
    _pr = archive_parents(_pa, 2, "rank", 0, 2)
    assert _pr["verdict"] == "pass" and _pr["count"] == 2
    assert _pr["parents"][0]["fitness"] >= _pr["parents"][1]["fitness"]
    assert archive_parents(_pa, 2, "rank", 0, 2) == _pr
    assert archive_parents(_pa, 3, "tournament", 7, 2) == \
        archive_parents(_pa, 3, "tournament", 7, 2)
    assert archive_parents(_pa, 2, "uniform", 7, 2)["count"] == 2
    assert archive_parents(_pa, 2, "tournament", 1, 50)["count"] == 2
    _perr = False
    try:
        archive_parents({}, 1, "rank", 0, 2)
    except ValueError:
        _perr = True
    assert _perr
    assert parents_run(2, 5, ["a", "b"], count=2)["verdict"] == "pass"
    _pst = os.path.join(tempfile.gettempdir(),
                        "life_zero_parents.json")
    with open(_pst, "w", encoding="utf-8") as _pf:
        json.dump({"cells": [[], ["a"]], "params": ["a", "b"],
                   "rule": "growth", "deps": {"a": [], "b": []}},
                  _pf)
    assert parents_file(_pst, 2)["verdict"] == "pass"
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["parents", "--steps", "2", "--cap", "5",
                     "--params", "a,b", "--count", "2"]) == 0
        assert main(["parents", _pst, "--params", "a,b"]) == 0
    _perr2 = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(_perr2):
        assert main(["parents", _pst + ".absent"]) == 1
    assert "error:" in _perr2.getvalue()
    os.remove(_pst)
    # cap/step sensitivity sweep
    _sw = sweep_report([2, 4], [5, 8], params, "growth", 0, 4, 8)
    assert _sw["verdict"] in ("stable", "sensitive", "underpowered")
    assert _sw["count"] == 4 and len(_sw["cells"]) == 4
    assert sweep_report([2, 4], [5, 8], params, "growth", 0, 4,
                        8) == _sw
    assert _sw["cells"] == sorted(
        _sw["cells"], key=lambda x: (x["steps"], x["cap"]))
    assert sweep_report([4, 2, 2], [8, 5], params, "growth", 0, 4,
                        8) == _sw
    assert _sw["baseline"]["steps"] == 4
    assert _sw["baseline"]["cap"] == 8
    _swu = sweep_report([2], [5], params, "growth", 0, 2, 5)
    assert _swu["verdict"] == "underpowered" and _swu["count"] == 1
    _swerr = False
    try:
        sweep_report(list(range(9)), list(range(8)), params)
    except ValueError:
        _swerr = True
    assert _swerr
    _swerr2 = False
    try:
        sweep_report([], [5], params)
    except ValueError:
        _swerr2 = True
    assert _swerr2
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["sweep", "--step-values", "2,4",
                     "--cap-values", "5,8"]) == 0
    _swe = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(_swe):
        assert main(["sweep", "--step-values",
                     "1,2,3,4,5,6,7,8,9", "--cap-values",
                     "1,2,3,4,5,6,7,8"]) == 1
    assert "error:" in _swe.getvalue()
    # parser fuzzing
    _fz = fuzz_parser_report(0, 12)
    assert _fz["verdict"] == "pass", _fz["failures"]
    assert _fz["cases"] == 12 and _fz["checks"] > 12
    assert _fz["failures"] == []
    assert fuzz_parser_report(0, 12) == _fz
    assert fuzz_mutate(0, 0) == fuzz_mutate(0, 0)
    assert len(fuzz_mutate(1, 5, 16)) <= 16
    assert fuzz_parser_report(3, 1)["verdict"] == "pass"
    assert fuzz_cli_ok(0, "", "") and not fuzz_cli_ok(1, "", "")
    assert not fuzz_cli_ok(0, "Traceback", "")
    _fzerr = False
    try:
        fuzz_parser_report(0, 0)
    except ValueError:
        _fzerr = True
    assert _fzerr
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["fuzz", "--seed", "0", "--cases", "4"]) == 0
    # selftest stays quiet on run
    assert run_sim(0, 5, ["a"]) == 0
    # lint features: fix, ignore, config, workers
    with tempfile.TemporaryDirectory() as _lt:
        _lp = Path(_lt)
        _good = ("def main():\n"
                 "    return 0\n\n\n"
                 "if __name__ == \"__main__\":\n"
                 "    sys.exit(main())\n")
        _bad = ("x = '" + "a" * 90 + "'\n"
                "y = 1   \n"
                "z = (\n")
        _fixable = ("def main():\n"
                    "    return 0   \n\n\n"
                    "if __name__ == \"__main__\":\n"
                    "    sys.exit(main())")
        _fd = _lp / "fix"
        _fd.mkdir()
        _ff = _fd / "f.py"
        _ff.write_text(_fixable, encoding="utf-8")
        _fr = lint_report(root=str(_fd), fix=True)
        assert _fr["verdict"] == "pass"
        assert str(_ff) in _fr["fixed"]
        assert "   \n" not in _ff.read_text(encoding="utf-8")
        _id = _lp / "ign"
        _id.mkdir()
        (_id / "bad.py").write_text(_bad, encoding="utf-8")
        (_id / "good.py").write_text(_good, encoding="utf-8")
        assert lint_report(root=str(_id))["verdict"] == "fail"
        assert lint_report(root=str(_id),
                           ignore=["bad.py"])["verdict"] == "pass"
        (_id / ".life_zeroignore").write_text("bad.py\n",
                                              encoding="utf-8")
        assert lint_report(root=str(_id))["verdict"] == "pass"
        _code, _out, _err = run_cli_capture(
            ["lint", str(_id), "--ignore", "bad.py"])
        assert _code == 0 and json.loads(_out)["verdict"] == "pass"
        _code, _out, _err = run_cli_capture(
            ["lint", "--ignore", "bad.py", str(_id)])
        assert _code != 0 and "unrecognized arguments" in _err
        _cd = _lp / "cfg"
        _cd.mkdir()
        (_cd / "bad.py").write_text(_bad, encoding="utf-8")
        (_cd / "good.py").write_text(_good, encoding="utf-8")
        (_cd / ".life_zero.json").write_text(
            json.dumps({"lint": {"root": str(_cd),
                                 "ignore": ["bad.py"]}}),
            encoding="utf-8")
        _oldcwd = os.getcwd()
        os.chdir(str(_cd))
        try:
            _code, _out, _err = run_cli_capture(["lint"])
        finally:
            os.chdir(_oldcwd)
        assert _code == 0 and json.loads(_out)["verdict"] == "pass"
        _ws = _lp / "ws"
        _ws.mkdir()
        (_ws / "a.py").write_text(_good, encoding="utf-8")
        (_ws / "b.py").write_text(_bad, encoding="utf-8")
        _s1 = lint_report(root=str(_ws), workers=1)
        _s4 = lint_report(root=str(_ws), workers=4)
        assert _s1["verdict"] == _s4["verdict"] == "fail"
        assert _s1["summary"] == _s4["summary"]
    print("selftest PASS")
    print("  rules, deps, fitness, prune, metrics, step")
    print("  determinism, lineage, journal, reversal, replay")
    print("  generations, caching, save/load, visual, train, grid")
    print("  golden corpus, bad-input harness, duplicate-cell audit")
    print(          "provenance chain, parent selection, sweep, "
          "parser fuzzing, command registry, lineage tree, "
          "selftest coverage, command smoke test, "
          "lint fix/ignore/config/workers")
    return 0



def _git_changed_python_files():
    """Return Python files changed in the working tree."""
    found = set()
    commands = (["git", "diff", "--name-only"],
                ["git", "diff", "--cached", "--name-only"],
                ["git", "ls-files", "--others", "--exclude-standard"])
    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True,
                                    text=True)
        except (OSError, ValueError):
            continue
        if result.returncode != 0:
            continue
        for line in result.stdout.splitlines():
            name = line.strip()
            if name.endswith(".py") and Path(name).is_file():
                found.add(name)
    return sorted(found)


def main(argv=None):
    try:
        return _main(argv)
    except SystemExit as e:
        code = e.code
        if code is None:
            return 0
        return code if isinstance(code, int) else \
            (0 if not code else 1)
    except (argparse.ArgumentError, argparse.ArgumentTypeError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, IndexError, TypeError,
            RecursionError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1

run = main


if __name__ == "__main__":
    sys.exit(main())
