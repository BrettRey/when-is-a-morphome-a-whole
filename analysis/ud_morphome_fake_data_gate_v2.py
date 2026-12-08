#!/usr/bin/env python3
"""Artifact-resistant fake-data gate for UD morphome projectibility.

Version 1 showed that row-level cross-diagnostic prediction can be fooled by a
treebank or branch annotation climate. Version 2 asks whether row-level
co-occurrence still helps after the model is given aggregate non-target
diagnostic climate for the relevant treebank.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from ud_morphome_fake_data_gate import (
    DIAGNOSTICS,
    WORLDS,
    load_template,
    logloss,
    simulate_world,
    stable_int,
)


def clip_prob(p: float) -> float:
    return min(max(p, 1e-6), 1 - 1e-6)


def smoothed(success: int, total: int, prior: float, alpha: float) -> float:
    if total <= 0:
        return clip_prob(prior)
    return clip_prob((success + alpha * prior) / (total + alpha))


def climate_values(rows, target: str):
    tree_totals = defaultdict(lambda: {"n": 0, "other": 0})
    branch_totals = defaultdict(lambda: {"n": 0, "other": 0})
    for row in rows:
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        tree_totals[row["treebank_id"]]["n"] += 1
        tree_totals[row["treebank_id"]]["other"] += other
        branch_totals[row["branch"]]["n"] += 1
        branch_totals[row["branch"]]["other"] += other

    tree_mean = {
        key: value["other"] / max(value["n"], 1)
        for key, value in tree_totals.items()
    }
    branch_mean = {
        key: value["other"] / max(value["n"], 1)
        for key, value in branch_totals.items()
    }
    return tree_mean, branch_mean


def agg_bin(value: float) -> int:
    return max(0, min(8, int(round(value * 2))))


def within_bin(value: float) -> int:
    return max(-4, min(4, int(round(value))))


def make_predictors(train, all_rows, target: str):
    tree_mean, branch_mean = climate_values(all_rows, target)
    global_counts = Counter()
    climate_counts = defaultdict(Counter)
    within_counts = defaultdict(Counter)
    naive_counts = defaultdict(Counter)

    for row in train:
        y = row[target]
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        within = within_bin(other - tree_mean[row["treebank_id"]])
        naive = other

        global_counts["n"] += 1
        global_counts["y"] += y
        climate_counts[(branch_climate, climate)]["n"] += 1
        climate_counts[(branch_climate, climate)]["y"] += y
        within_counts[(branch_climate, climate, within)]["n"] += 1
        within_counts[(branch_climate, climate, within)]["y"] += y
        naive_counts[naive]["n"] += 1
        naive_counts[naive]["y"] += y

    global_p = smoothed(global_counts["y"], global_counts["n"], 0.5, 2)

    def climate_prior(row):
        climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        c = climate_counts[(branch_climate, climate)]
        return smoothed(c["y"], c["n"], global_p, 25)

    def within_predictor(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        within = within_bin(other - tree_mean[row["treebank_id"]])
        c = within_counts[(branch_climate, climate, within)]
        return smoothed(c["y"], c["n"], climate_prior(row), 20)

    def naive_predictor(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        c = naive_counts[other]
        return smoothed(c["y"], c["n"], global_p, 10)

    return climate_prior, within_predictor, naive_predictor


def fold_id(row, fold_type: str, k: int, heldout_branch: str | None = None):
    if fold_type == "row":
        return stable_int(row["row_id"]) % k
    if fold_type == "treebank":
        return stable_int(row["treebank_id"]) % k
    if fold_type == "branch":
        return 1 if row["branch"] == heldout_branch else 0
    raise ValueError(fold_type)


def evaluate_split(rows, train_mask, fold_type: str, fold_name: str, world: str, sim: int):
    train = [row for row, keep in zip(rows, train_mask) if keep]
    test = [row for row, keep in zip(rows, train_mask) if not keep]
    if len(train) < 50 or len(test) < 20:
        return []
    out = []
    for target in DIAGNOSTICS:
        climate, within, naive = make_predictors(train, rows, target)
        climate_loss = sum(logloss(row[target], climate(row)) for row in test) / len(test)
        for model_name, predictor in (("within_bundle", within), ("naive_bundle", naive)):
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
                    "climate_logloss": round(climate_loss, 6),
                    "model_logloss": round(model_loss, 6),
                    "gain_over_climate": round(climate_loss - model_loss, 6),
                }
            )
    return out


def evaluate(rows, world: str, sim: int):
    out = []
    for fold_type in ("row", "treebank"):
        for fold in range(5):
            train_mask = [fold_id(row, fold_type, 5) != fold for row in rows]
            out.extend(evaluate_split(rows, train_mask, fold_type, str(fold), world, sim))
    for branch in sorted({row["branch"] for row in rows}):
        train_mask = [row["branch"] != branch for row in rows]
        out.extend(evaluate_split(rows, train_mask, "branch", branch, world, sim))
    return out


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        key = (row["world"], row["fold_type"], row["model"])
        grouped[key].append(float(row["gain_over_climate"]))
    out = []
    for key, vals in sorted(grouped.items()):
        vals_sorted = sorted(vals)
        n = len(vals)
        out.append(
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
    return out


def write_csv(path: Path, rows):
    fields = []
    seen = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, summary_rows, nsim: int, template_n: int):
    lines = [
        "# UD Morphome Fake-Data Gate V2 Summary",
        "",
        "Generated by `analysis/ud_morphome_fake_data_gate_v2.py`.",
        "",
        f"- Simulations per world: {nsim}",
        f"- Template rows: {template_n}",
        "",
        "Positive gain means row-level bundle information improves held-out log loss after aggregate treebank/branch diagnostic climate is already available.",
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

    true_ok = min(lookup("true_bundle", fold, "within_bundle") for fold in ("row", "treebank", "branch")) > 0.005
    factored_ok = max(abs(lookup("factored", fold, "within_bundle")) for fold in ("row", "treebank", "branch")) < 0.005
    annotation_ok = lookup("annotation_artifact", "treebank", "within_bundle") < 0.005
    branch_ok = lookup("branch_artifact", "branch", "within_bundle") < 0.005
    gate_ok = true_ok and factored_ok and annotation_ok and branch_ok

    lines.extend(
        [
            "",
            "## Gate Read",
            "",
            f"- Recovers true-bundle signal after climate controls: {'yes' if true_ok else 'no'}",
            f"- Does not invent bundle under factored world: {'yes' if factored_ok else 'no'}",
            f"- Treebank holdout resists annotation artifact: {'yes' if annotation_ok else 'no'}",
            f"- Branch holdout resists branch artifact: {'yes' if branch_ok else 'no'}",
            f"- Overall v2 gate: {'pass' if gate_ok else 'fail'}",
            "",
            "A pass here permits a real-data descriptive model with the same climate-control structure. It does not by itself license a stabilised-fusion claim; that still requires hand audit and mechanism interpretation.",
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
    write_csv(args.out_dir / "ud_morphome_fake_data_gate_v2.csv", all_rows)
    write_summary(args.out_dir / "ud_morphome_fake_data_gate_v2_summary.md", summary_rows, args.nsim, len(template))
    print(f"template_rows={len(template)}")
    print(f"result_rows={len(all_rows)}")
    print(f"out_dir={args.out_dir.resolve()}")


if __name__ == "__main__":
    main()
