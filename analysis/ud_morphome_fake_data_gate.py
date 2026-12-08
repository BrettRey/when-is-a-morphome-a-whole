#!/usr/bin/env python3
"""Fake-data gate for the UD morphome projectibility analysis.

This is a design check, not the final model. It asks whether a held-out
diagnostic-prediction comparison can distinguish a true latent bundle from
factored, treebank-artifact, and branch-artifact worlds when run on the observed
lemma/treebank skeleton.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import random
from collections import Counter, defaultdict
from pathlib import Path


DIAGNOSTICS = ["passive", "aux", "amod", "acl", "agreement"]
BASE_LOGIT = {
    "passive": -0.45,
    "aux": -0.35,
    "amod": -1.15,
    "acl": -0.85,
    "agreement": -0.15,
}
WORLDS = ["true_bundle", "factored", "annotation_artifact", "branch_artifact"]


def sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1 / (1 + z)
    z = math.exp(x)
    return z / (1 + z)


def clip_prob(p: float) -> float:
    return min(max(p, 1e-6), 1 - 1e-6)


def logloss(y: int, p: float) -> float:
    p = clip_prob(p)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def stable_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16)


def normal_effects(keys, diagnostics, rng: random.Random, sd: float):
    return {(key, diag): rng.gauss(0, sd) for key in keys for diag in diagnostics}


def load_template(lemma_path: Path, inventory_path: Path, min_part: int):
    usable = {}
    with inventory_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["usable_for_primary_model"] in {"primary", "secondary"}:
                usable[row["treebank_id"]] = row

    rows = []
    with lemma_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["treebank_id"] not in usable:
                continue
            if int(row["part_candidates"]) < min_part:
                continue
            rows.append(
                {
                    "row_id": f"{row['treebank_id']}::{row['lemma']}",
                    "treebank_id": row["treebank_id"],
                    "language": row["language"],
                    "branch": row["branch"],
                    "lemma": row["lemma"],
                    "part_candidates": int(row["part_candidates"]),
                }
            )
    return rows


def simulate_world(template, world: str, rng: random.Random):
    treebanks = sorted({row["treebank_id"] for row in template})
    branches = sorted({row["branch"] for row in template})
    tree_effect = normal_effects(treebanks, DIAGNOSTICS, rng, 0.65)
    branch_effect = normal_effects(branches, DIAGNOSTICS, rng, 0.35)
    artifact_tree = {treebank: rng.gauss(0, 1.0) for treebank in treebanks}
    artifact_branch = {branch: rng.gauss(0, 1.0) for branch in branches}

    simulated = []
    for row in template:
        latent = rng.gauss(0, 1.0)
        out = dict(row)
        for diag in DIAGNOSTICS:
            eta = BASE_LOGIT[diag]
            eta += tree_effect[(row["treebank_id"], diag)]
            eta += branch_effect[(row["branch"], diag)]
            if world == "true_bundle":
                eta += 1.05 * latent
            elif world == "annotation_artifact":
                eta += 1.15 * artifact_tree[row["treebank_id"]]
            elif world == "branch_artifact":
                eta += 1.15 * artifact_branch[row["branch"]]
            elif world == "factored":
                eta += rng.gauss(0, 0.25)
            else:
                raise ValueError(world)
            out[diag] = int(rng.random() < sigmoid(eta))
        simulated.append(out)
    return simulated


def fold_id(row, fold_type: str, k: int, heldout_branch: str | None = None):
    if fold_type == "row":
        return stable_int(row["row_id"]) % k
    if fold_type == "treebank":
        return stable_int(row["treebank_id"]) % k
    if fold_type == "branch":
        return 1 if row["branch"] == heldout_branch else 0
    raise ValueError(fold_type)


def smoothed(success: int, total: int, prior: float, alpha: float) -> float:
    if total <= 0:
        return clip_prob(prior)
    return clip_prob((success + alpha * prior) / (total + alpha))


def make_predictors(train, target: str):
    global_counts = Counter()
    branch_counts = defaultdict(Counter)
    tree_counts = defaultdict(Counter)
    global_by_other = defaultdict(Counter)
    branch_by_other = defaultdict(Counter)
    tree_by_other = defaultdict(Counter)

    for row in train:
        y = row[target]
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        global_counts["n"] += 1
        global_counts["y"] += y
        branch_counts[row["branch"]]["n"] += 1
        branch_counts[row["branch"]]["y"] += y
        tree_counts[row["treebank_id"]]["n"] += 1
        tree_counts[row["treebank_id"]]["y"] += y
        global_by_other[other]["n"] += 1
        global_by_other[other]["y"] += y
        branch_by_other[(row["branch"], other)]["n"] += 1
        branch_by_other[(row["branch"], other)]["y"] += y
        tree_by_other[(row["treebank_id"], other)]["n"] += 1
        tree_by_other[(row["treebank_id"], other)]["y"] += y

    global_p = smoothed(global_counts["y"], global_counts["n"], 0.5, 2)

    def branch_p(branch: str):
        c = branch_counts[branch]
        return smoothed(c["y"], c["n"], global_p, 25)

    def tree_p(treebank: str, branch: str):
        c = tree_counts[treebank]
        return smoothed(c["y"], c["n"], branch_p(branch), 20)

    def other_global_p(other: int):
        c = global_by_other[other]
        return smoothed(c["y"], c["n"], global_p, 10)

    def other_branch_p(branch: str, other: int):
        c = branch_by_other[(branch, other)]
        return smoothed(c["y"], c["n"], other_global_p(other), 20)

    def other_tree_p(treebank: str, branch: str, other: int):
        c = tree_by_other[(treebank, other)]
        return smoothed(c["y"], c["n"], other_branch_p(branch, other), 20)

    def baseline(row):
        return tree_p(row["treebank_id"], row["branch"])

    def controlled_bundle(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        return other_tree_p(row["treebank_id"], row["branch"], other)

    def naive_bundle(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        return other_global_p(other)

    return baseline, controlled_bundle, naive_bundle


def evaluate_split(rows, train_mask, fold_type: str, fold_name: str, world: str, sim: int):
    train = [row for row, keep in zip(rows, train_mask) if keep]
    test = [row for row, keep in zip(rows, train_mask) if not keep]
    if len(train) < 50 or len(test) < 20:
        return []
    out = []
    for target in DIAGNOSTICS:
        baseline, controlled, naive = make_predictors(train, target)
        base_loss = sum(logloss(row[target], baseline(row)) for row in test) / len(test)
        for model_name, predictor in (("controlled_bundle", controlled), ("naive_bundle", naive)):
            model_loss = sum(logloss(row[target], predictor(row)) for row in test) / len(test)
            out.append(
                {
                    "sim": sim,
                    "world": world,
                    "fold_type": fold_type,
                    "fold": fold_name,
                    "target": target,
                    "model": model_name,
                    "n_train": len(train),
                    "n_test": len(test),
                    "baseline_logloss": round(base_loss, 6),
                    "model_logloss": round(model_loss, 6),
                    "gain": round(base_loss - model_loss, 6),
                }
            )
    return out


def evaluate(rows, world: str, sim: int):
    out = []
    for fold_type in ("row", "treebank"):
        for fold in range(5):
            train_mask = [fold_id(row, fold_type, 5) != fold for row in rows]
            out.extend(evaluate_split(rows, train_mask, fold_type, str(fold), world, sim))
    branches = sorted({row["branch"] for row in rows})
    for branch in branches:
        train_mask = [row["branch"] != branch for row in rows]
        out.extend(evaluate_split(rows, train_mask, "branch", branch, world, sim))
    return out


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        key = (row["world"], row["fold_type"], row["model"])
        grouped[key].append(float(row["gain"]))
    summary = []
    for key, vals in sorted(grouped.items()):
        vals_sorted = sorted(vals)
        n = len(vals)
        summary.append(
            {
                "world": key[0],
                "fold_type": key[1],
                "model": key[2],
                "n": n,
                "mean_gain": sum(vals) / n if n else 0,
                "median_gain": vals_sorted[n // 2] if n else 0,
                "p10_gain": vals_sorted[int(0.10 * (n - 1))] if n else 0,
                "p90_gain": vals_sorted[int(0.90 * (n - 1))] if n else 0,
            }
        )
    return summary


def write_csv(path: Path, rows):
    fieldnames = []
    seen = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, summary_rows, nsim: int, template_n: int):
    lines = [
        "# UD Morphome Fake-Data Gate Summary",
        "",
        "Generated by `analysis/ud_morphome_fake_data_gate.py`.",
        "",
        f"- Simulations per world: {nsim}",
        f"- Template rows: {template_n}",
        "",
        "Positive gain means the bundle predictor improves held-out log loss over the factored baseline.",
        "",
        "| World | Fold | Model | Mean gain | Median gain | P10 | P90 |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        lines.append(
            f"| {row['world']} | {row['fold_type']} | {row['model']} | "
            f"{row['mean_gain']:.4f} | {row['median_gain']:.4f} | {row['p10_gain']:.4f} | {row['p90_gain']:.4f} |"
        )

    def lookup(world, fold, model):
        for row in summary_rows:
            if row["world"] == world and row["fold_type"] == fold and row["model"] == model:
                return row["mean_gain"]
        return 0

    true_ok = min(lookup("true_bundle", fold, "controlled_bundle") for fold in ("row", "treebank", "branch")) > 0.005
    factored_ok = max(abs(lookup("factored", fold, "controlled_bundle")) for fold in ("row", "treebank", "branch")) < 0.005
    annotation_ok = lookup("annotation_artifact", "treebank", "controlled_bundle") < 0.005
    branch_ok = lookup("branch_artifact", "branch", "controlled_bundle") < 0.005

    lines.extend(
        [
            "",
            "## Gate Read",
            "",
            f"- Recovers true-bundle signal under controlled folds: {'yes' if true_ok else 'no'}",
            f"- Does not invent bundle under factored world: {'yes' if factored_ok else 'no'}",
            f"- Treebank holdout resists annotation artifact: {'yes' if annotation_ok else 'no'}",
            f"- Branch holdout resists branch artifact: {'yes' if branch_ok else 'no'}",
            "",
            "The naive bundle column is expected to be more easily fooled by artifact worlds. If the controlled bundle also shows large gains in artifact worlds, the planned projectibility comparison is not safe enough for real data.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lemma-diagnostics", type=Path, default=Path("data/ud_morphome_lemma_diagnostics.csv"))
    parser.add_argument("--inventory", type=Path, default=Path("data/ud_morphome_treebank_inventory.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument("--nsim", type=int, default=25)
    parser.add_argument("--min-part", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20260702)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    template = load_template(args.lemma_diagnostics, args.inventory, args.min_part)
    all_rows = []
    for sim in range(args.nsim):
        for world in WORLDS:
            rng = random.Random(args.seed + sim * 1009 + stable_int(world) % 1000)
            simulated = simulate_world(template, world, rng)
            all_rows.extend(evaluate(simulated, world, sim))

    summary_rows = summarize(all_rows)
    write_csv(args.out_dir / "ud_morphome_fake_data_gate.csv", all_rows)
    write_summary(args.out_dir / "ud_morphome_fake_data_gate_summary.md", summary_rows, args.nsim, len(template))
    print(f"template_rows={len(template)}")
    print(f"result_rows={len(all_rows)}")
    print(f"out_dir={args.out_dir.resolve()}")


if __name__ == "__main__":
    main()
