#!/usr/bin/env python3
"""Branch-fold diagnostics for the narrowed UD morphome screen.

This script reads the per-fold outputs from `ud_morphome_narrow_model.py`.
It does not refit the model. Its job is to make visible which held-out
branches create the positive branch-holdout mean, and whether that signal
survives top-lemma exclusion.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path


THRESHOLD = 0.005

VARIANTS = [
    ("primary", "primary", "all lemmas", "ud_morphome_narrow_model_primary.csv"),
    ("primary_no_top5", "primary", "top-5 removed", "ud_morphome_narrow_model_primary_no_top5.csv"),
    ("primary_secondary", "primary+secondary", "all lemmas", "ud_morphome_narrow_model_primary_secondary.csv"),
    (
        "primary_secondary_no_top5",
        "primary+secondary",
        "top-5 removed",
        "ud_morphome_narrow_model_primary_secondary_no_top5.csv",
    ),
]


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def fmt(value: float) -> str:
    return f"{value:.4f}"


def load_branch_rows(data_dir: Path):
    rows = []
    for variant, class_set, top_lemma_setting, filename in VARIANTS:
        for row in read_csv(data_dir / filename):
            if row["fold_type"] != "branch":
                continue
            gain = float(row["gain_over_climate"])
            rows.append(
                {
                    "variant": variant,
                    "class_set": class_set,
                    "top_lemma_setting": top_lemma_setting,
                    "target": row["target"],
                    "branch": row["fold"],
                    "n_test": int(row["n_test"]),
                    "target_rate_test": float(row["target_rate_test"]),
                    "climate_logloss": float(row["climate_logloss"]),
                    "model_logloss": float(row["model_logloss"]),
                    "gain_over_climate": gain,
                    "positive": int(gain > 0),
                    "above_threshold": int(gain > THRESHOLD),
                    "negative": int(gain < 0),
                }
            )
    return rows


def add_rank_and_contribution(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["variant"], row["target"])].append(row)
    out = []
    for _, group in grouped.items():
        positive_gain = sum(max(row["gain_over_climate"], 0.0) for row in group)
        weighted_positive_gain = sum(max(row["gain_over_climate"], 0.0) * row["n_test"] for row in group)
        ranked = sorted(group, key=lambda item: item["gain_over_climate"], reverse=True)
        for rank, row in enumerate(ranked, start=1):
            new_row = dict(row)
            gain = new_row["gain_over_climate"]
            new_row["gain_rank_within_variant_target"] = rank
            new_row["positive_gain_share"] = (
                max(gain, 0.0) / positive_gain if positive_gain > 0 else 0.0
            )
            new_row["weighted_positive_gain_share"] = (
                max(gain, 0.0) * new_row["n_test"] / weighted_positive_gain
                if weighted_positive_gain > 0
                else 0.0
            )
            out.append(new_row)
    return sorted(out, key=lambda item: (item["variant"], item["target"], item["gain_rank_within_variant_target"]))


def variant_summary(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["variant"], row["class_set"], row["top_lemma_setting"], row["target"])].append(row)
    out = []
    for (variant, class_set, top_lemma_setting, target), group in sorted(grouped.items()):
        total_n = sum(row["n_test"] for row in group)
        mean_gain = sum(row["gain_over_climate"] for row in group) / len(group)
        weighted_gain = sum(row["gain_over_climate"] * row["n_test"] for row in group) / total_n
        top = max(group, key=lambda row: row["gain_over_climate"])
        bottom = min(group, key=lambda row: row["gain_over_climate"])
        out.append(
            {
                "variant": variant,
                "class_set": class_set,
                "top_lemma_setting": top_lemma_setting,
                "target": target,
                "branches": len(group),
                "total_test_rows": total_n,
                "unweighted_mean_gain": mean_gain,
                "weighted_mean_gain": weighted_gain,
                "branches_above_threshold": sum(row["gain_over_climate"] > THRESHOLD for row in group),
                "negative_branches": sum(row["gain_over_climate"] < 0 for row in group),
                "top_positive_branch": top["branch"],
                "top_positive_gain": top["gain_over_climate"],
                "lowest_branch": bottom["branch"],
                "lowest_gain": bottom["gain_over_climate"],
            }
        )
    return out


def branch_summary(rows):
    grouped = defaultdict(dict)
    for row in rows:
        grouped[(row["target"], row["branch"])][row["variant"]] = row
    out = []
    for (target, branch), variants in sorted(grouped.items()):
        gains = [row["gain_over_climate"] for row in variants.values()]
        primary = variants.get("primary", {}).get("gain_over_climate")
        primary_no_top5 = variants.get("primary_no_top5", {}).get("gain_over_climate")
        primary_secondary = variants.get("primary_secondary", {}).get("gain_over_climate")
        primary_secondary_no_top5 = variants.get("primary_secondary_no_top5", {}).get("gain_over_climate")
        primary_top5_drop = None
        primary_secondary_top5_drop = None
        if primary is not None and primary_no_top5 is not None:
            primary_top5_drop = primary - primary_no_top5
        if primary_secondary is not None and primary_secondary_no_top5 is not None:
            primary_secondary_top5_drop = primary_secondary - primary_secondary_no_top5
        above = sum(gain > THRESHOLD for gain in gains)
        negative = sum(gain < 0 for gain in gains)
        if above == len(gains):
            status = "robust_positive"
        elif above >= 2 and negative == 0:
            status = "limited_positive"
        elif max(gains) <= 0:
            status = "not_positive"
        elif negative:
            status = "mixed"
        else:
            status = "weak"
        out.append(
            {
                "target": target,
                "branch": branch,
                "variants_seen": len(gains),
                "mean_gain": sum(gains) / len(gains),
                "min_gain": min(gains),
                "max_gain": max(gains),
                "variants_above_threshold": above,
                "negative_variants": negative,
                "primary_gain": primary if primary is not None else "",
                "primary_no_top5_gain": primary_no_top5 if primary_no_top5 is not None else "",
                "primary_top5_drop": primary_top5_drop if primary_top5_drop is not None else "",
                "primary_secondary_gain": primary_secondary if primary_secondary is not None else "",
                "primary_secondary_no_top5_gain": (
                    primary_secondary_no_top5 if primary_secondary_no_top5 is not None else ""
                ),
                "primary_secondary_top5_drop": (
                    primary_secondary_top5_drop if primary_secondary_top5_drop is not None else ""
                ),
                "status": status,
            }
        )
    return out


def write_markdown(path: Path, details, variant_rows, branch_rows):
    lines = [
        "# UD Morphome Narrow Branch Diagnostics",
        "",
        "Generated by `analysis/ud_morphome_narrow_branch_diagnostics.py` from the per-fold narrow-model outputs.",
        "",
        "A positive gain means that, for a held-out branch, the other narrow diagnostic improves prediction over aggregate treebank/branch diagnostic climate. These are lemma/treebank-row results, not token-level rates.",
        "",
        "## Variant Summary",
        "",
        "| Variant | Target | Branches | Mean gain | Weighted gain | Above .005 | Negative | Top branch | Low branch |",
        "|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in variant_rows:
        lines.append(
            "| {variant} | `{target}` | {branches} | {mean} | {weighted} | {above} | {negative} | {top} ({top_gain}) | {low} ({low_gain}) |".format(
                variant=row["variant"],
                target=row["target"],
                branches=row["branches"],
                mean=fmt(row["unweighted_mean_gain"]),
                weighted=fmt(row["weighted_mean_gain"]),
                above=row["branches_above_threshold"],
                negative=row["negative_branches"],
                top=row["top_positive_branch"],
                top_gain=fmt(row["top_positive_gain"]),
                low=row["lowest_branch"],
                low_gain=fmt(row["lowest_gain"]),
            )
        )
    lines.extend(
        [
            "",
            "## Branch Summary",
            "",
            "| Target | Branch | Mean | Min | Max | Above .005 | Negative | Status |",
            "|---|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in branch_rows:
        lines.append(
            "| `{target}` | {branch} | {mean} | {min_gain} | {max_gain} | {above} | {negative} | {status} |".format(
                target=row["target"],
                branch=row["branch"],
                mean=fmt(row["mean_gain"]),
                min_gain=fmt(row["min_gain"]),
                max_gain=fmt(row["max_gain"]),
                above=row["variants_above_threshold"],
                negative=row["negative_variants"],
                status=row["status"],
            )
        )
    robust_acl = [row["branch"] for row in branch_rows if row["target"] == "acl" and row["status"] == "robust_positive"]
    limited_acl = [row["branch"] for row in branch_rows if row["target"] == "acl" and row["status"] == "limited_positive"]
    robust_aux = [
        row["branch"] for row in branch_rows if row["target"] == "aux_nonpassive" and row["status"] == "robust_positive"
    ]
    limited_aux = [
        row["branch"] for row in branch_rows if row["target"] == "aux_nonpassive" and row["status"] == "limited_positive"
    ]
    lines.extend(
        [
            "",
            "## Read",
            "",
            f"- `acl` is not a broad family-general signal. Threshold-robust folds are {', '.join(robust_acl) or 'none'}; weaker positive folds are {', '.join(limited_acl) or 'none'}. Germanic is negative, Slavic is flat, and Italic/Latin is top-lemma-sensitive.",
            f"- non-passive `aux` is broader but still not universal. Threshold-robust folds are {', '.join(robust_aux) or 'none'}; weaker or secondary-dependent folds are {', '.join(limited_aux) or 'none'}. Germanic is negative and Italic/Latin is negligible.",
            "- Top-lemma exclusion does not erase the primary-only branch mean, but it does erase the primary+secondary aggregate threshold result after the sparse added branches enter. Latin `acl` turns negative once top lemmas are removed, and Hellenic non-passive `aux` depends on adding secondary Greek.",
            "- The result should be written as branch-level descriptive compression. The weak treebank-holdout result still blocks a projectibility or stabilised-fusion claim.",
            "",
            "Detailed branch rows are in `data/ud_morphome_narrow_branch_diagnostics.csv`; cross-variant branch summaries are in `data/ud_morphome_narrow_branch_summary.csv`.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--out-detail", type=Path, default=Path("data/ud_morphome_narrow_branch_diagnostics.csv"))
    parser.add_argument("--out-summary", type=Path, default=Path("data/ud_morphome_narrow_branch_summary.csv"))
    parser.add_argument("--out-md", type=Path, default=Path("data/ud_morphome_narrow_branch_diagnostics.md"))
    args = parser.parse_args()

    details = add_rank_and_contribution(load_branch_rows(args.data_dir))
    variant_rows = variant_summary(details)
    branch_rows = branch_summary(details)

    write_csv(args.out_detail, details)
    write_csv(args.out_summary, branch_rows)
    write_markdown(args.out_md, details, variant_rows, branch_rows)
    print(f"detail_rows={len(details)}")
    print(f"summary_rows={len(branch_rows)}")


if __name__ == "__main__":
    main()
