#!/usr/bin/env python3
"""Descriptive real-data projectibility screen with annotation-climate controls."""

from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

from ud_morphome_fake_data_gate import logloss, stable_int


DIAGNOSTICS = {
    "voice_pass": "part_voice_pass",
    "auxpass": "part_auxpass_child",
    "nsubjpass": "part_nsubjpass_child",
    "aux": "part_aux_child",
    "have_aux": "part_have_aux_child",
    "amod": "part_amod",
    "acl": "part_acl",
    "cop": "part_cop_child",
}


def clip_prob(p: float) -> float:
    return min(max(p, 1e-6), 1 - 1e-6)


def smoothed(success: int, total: int, prior: float, alpha: float) -> float:
    if total <= 0:
        return clip_prob(prior)
    return clip_prob((success + alpha * prior) / (total + alpha))


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_rows(lemma_path: Path, inventory_path: Path, min_part: int, use_classes: set[str]):
    inventory = {
        row["treebank_id"]: row
        for row in read_csv(inventory_path)
        if row["usable_for_primary_model"] in use_classes
    }
    rows = []
    for row in read_csv(lemma_path):
        inv = inventory.get(row["treebank_id"])
        if not inv:
            continue
        if int(row["part_candidates"]) < min_part:
            continue
        item = {
            "row_id": f"{row['treebank_id']}::{row['lemma']}",
            "treebank_id": row["treebank_id"],
            "language": row["language"],
            "branch": row["branch"],
            "treebank": row["treebank"],
            "lemma": row["lemma"],
            "part_candidates": int(row["part_candidates"]),
        }
        for label, column in DIAGNOSTICS.items():
            item[label] = int(int(row.get(column, 0)) > 0)
        rows.append(item)
    return rows


def climate_values(rows, target: str):
    tree_totals = defaultdict(lambda: {"n": 0, "other": 0})
    branch_totals = defaultdict(lambda: {"n": 0, "other": 0})
    for row in rows:
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        tree_totals[row["treebank_id"]]["n"] += 1
        tree_totals[row["treebank_id"]]["other"] += other
        branch_totals[row["branch"]]["n"] += 1
        branch_totals[row["branch"]]["other"] += other
    tree_mean = {key: value["other"] / max(value["n"], 1) for key, value in tree_totals.items()}
    branch_mean = {key: value["other"] / max(value["n"], 1) for key, value in branch_totals.items()}
    return tree_mean, branch_mean


def agg_bin(value: float) -> int:
    return max(0, min(14, int(round(value * 2))))


def within_bin(value: float) -> int:
    return max(-7, min(7, int(round(value))))


def make_predictors(train, all_rows, target: str):
    tree_mean, branch_mean = climate_values(all_rows, target)
    global_counts = Counter()
    climate_counts = defaultdict(Counter)
    within_counts = defaultdict(Counter)
    naive_counts = defaultdict(Counter)

    for row in train:
        y = row[target]
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        tree_climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        within = within_bin(other - tree_mean[row["treebank_id"]])

        global_counts["n"] += 1
        global_counts["y"] += y
        climate_counts[(branch_climate, tree_climate)]["n"] += 1
        climate_counts[(branch_climate, tree_climate)]["y"] += y
        within_counts[(branch_climate, tree_climate, within)]["n"] += 1
        within_counts[(branch_climate, tree_climate, within)]["y"] += y
        naive_counts[other]["n"] += 1
        naive_counts[other]["y"] += y

    global_p = smoothed(global_counts["y"], global_counts["n"], 0.5, 2)

    def climate(row):
        tree_climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        c = climate_counts[(branch_climate, tree_climate)]
        return smoothed(c["y"], c["n"], global_p, 25)

    def within(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        tree_climate = agg_bin(tree_mean[row["treebank_id"]])
        branch_climate = agg_bin(branch_mean[row["branch"]])
        local_within = within_bin(other - tree_mean[row["treebank_id"]])
        c = within_counts[(branch_climate, tree_climate, local_within)]
        return smoothed(c["y"], c["n"], climate(row), 20)

    def naive(row):
        other = sum(row[diag] for diag in DIAGNOSTICS if diag != target)
        c = naive_counts[other]
        return smoothed(c["y"], c["n"], global_p, 10)

    return climate, within, naive


def fold_id(row, fold_type: str, k: int, heldout_branch: str | None = None):
    if fold_type == "row":
        return stable_int(row["row_id"]) % k
    if fold_type == "treebank":
        return stable_int(row["treebank_id"]) % k
    if fold_type == "branch":
        return 1 if row["branch"] == heldout_branch else 0
    raise ValueError(fold_type)


def evaluate_split(rows, train_mask, fold_type: str, fold_name: str):
    train = [row for row, keep in zip(rows, train_mask) if keep]
    test = [row for row, keep in zip(rows, train_mask) if not keep]
    if len(train) < 50 or len(test) < 20:
        return []
    out = []
    for target in DIAGNOSTICS:
        climate, within, naive = make_predictors(train, rows, target)
        climate_loss = sum(logloss(row[target], climate(row)) for row in test) / len(test)
        target_rate = sum(row[target] for row in test) / len(test)
        for model_name, predictor in (("within_bundle", within), ("naive_bundle", naive)):
            model_loss = sum(logloss(row[target], predictor(row)) for row in test) / len(test)
            out.append(
                {
                    "fold_type": fold_type,
                    "fold": fold_name,
                    "target": target,
                    "model": model_name,
                    "n_train": len(train),
                    "n_test": len(test),
                    "target_rate_test": round(target_rate, 6),
                    "climate_logloss": round(climate_loss, 6),
                    "model_logloss": round(model_loss, 6),
                    "gain_over_climate": round(climate_loss - model_loss, 6),
                }
            )
    return out


def evaluate(rows):
    out = []
    for fold_type in ("row", "treebank"):
        for fold in range(5):
            train_mask = [fold_id(row, fold_type, 5) != fold for row in rows]
            out.extend(evaluate_split(rows, train_mask, fold_type, str(fold)))
    for branch in sorted({row["branch"] for row in rows}):
        train_mask = [row["branch"] != branch for row in rows]
        out.extend(evaluate_split(rows, train_mask, "branch", branch))
    return out


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        key = (row["fold_type"], row["target"], row["model"])
        grouped[key].append(float(row["gain_over_climate"]))
    out = []
    for key, vals in sorted(grouped.items()):
        vals_sorted = sorted(vals)
        n = len(vals)
        out.append(
            {
                "fold_type": key[0],
                "target": key[1],
                "model": key[2],
                "n": n,
                "mean_gain": sum(vals) / n if n else 0,
                "median_gain": vals_sorted[n // 2] if n else 0,
                "min_gain": min(vals) if vals else 0,
                "max_gain": max(vals) if vals else 0,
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


def write_summary(path: Path, rows, summary_rows, n_rows: int, classes: str):
    lines = [
        "# UD Morphome Real Climate-Controlled Screen",
        "",
        "Generated by `analysis/ud_morphome_real_climate_model.py`.",
        "",
        f"- Lemma/treebank rows: {n_rows}",
        f"- Treebank classes included: {classes}",
        "",
        "Positive gain means row-level cross-diagnostic information improves held-out log loss after aggregate treebank/branch diagnostic climate is already available.",
        "",
        "This is descriptive. It is not a stabilised-fusion result without hand audit and mechanism interpretation.",
        "",
        "## Within-Bundle Gains",
        "",
        "| Fold | Target | Mean gain | Median gain | Min | Max |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        if row["model"] != "within_bundle":
            continue
        lines.append(
            f"| {row['fold_type']} | {row['target']} | {row['mean_gain']:.4f} | "
            f"{row['median_gain']:.4f} | {row['min_gain']:.4f} | {row['max_gain']:.4f} |"
        )

    branch_good = [
        row for row in summary_rows
        if row["model"] == "within_bundle" and row["fold_type"] == "branch" and row["mean_gain"] > 0.005
    ]
    tree_good = [
        row for row in summary_rows
        if row["model"] == "within_bundle" and row["fold_type"] == "treebank" and row["mean_gain"] > 0.005
    ]
    lines.extend(
        [
            "",
            "## Read",
            "",
            f"- Targets with mean treebank-holdout gain > 0.005: {', '.join(row['target'] for row in tree_good) or 'none'}",
            f"- Targets with mean branch-holdout gain > 0.005: {', '.join(row['target'] for row in branch_good) or 'none'}",
            "",
            "Branch-holdout gains are the only results in this screen that even begin to address cross-branch projectibility. Treebank-holdout gains are useful for annotation-regime checks. Row-holdout gains are mostly within-corpus compression.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lemma-diagnostics", type=Path, default=Path("data/ud_morphome_lemma_diagnostics.csv"))
    parser.add_argument("--inventory", type=Path, default=Path("data/ud_morphome_treebank_inventory.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument("--min-part", type=int, default=3)
    parser.add_argument("--classes", default="primary", help="comma-separated treebank classes")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    classes = {item.strip() for item in args.classes.split(",") if item.strip()}

    rows = load_rows(args.lemma_diagnostics, args.inventory, args.min_part, classes)
    results = evaluate(rows)
    summary_rows = summarize(results)
    suffix = args.classes.replace(",", "_")
    write_csv(args.out_dir / f"ud_morphome_real_climate_model_{suffix}.csv", results)
    write_csv(args.out_dir / f"ud_morphome_real_climate_model_{suffix}_summary.csv", summary_rows)
    write_summary(args.out_dir / f"ud_morphome_real_climate_model_{suffix}.md", results, summary_rows, len(rows), args.classes)
    print(f"rows={len(rows)}")
    print(f"result_rows={len(results)}")
    print(f"classes={args.classes}")


if __name__ == "__main__":
    main()
