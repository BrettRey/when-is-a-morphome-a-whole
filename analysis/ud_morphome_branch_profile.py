#!/usr/bin/env python3
"""Branch and treebank profiles for the narrowed UD morphome diagnostics."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path


TARGETS = {
    "acl": "part_acl",
    "aux_nonpassive": "part_aux_nonpassive_child",
}

CLASS_SETS = [
    ("primary", {"primary"}),
    ("primary_secondary", {"primary", "secondary"}),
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


def rate(num: int, den: int) -> float:
    return num / den if den else 0.0


def fmt(value: float) -> str:
    return f"{value:.3f}"


def load_top_lemmas(top_path: Path):
    top = defaultdict(set)
    for row in read_csv(top_path):
        if int(row["rank"]) <= 5:
            top[row["treebank_id"]].add(row["lemma"])
    return top


def collect_profiles(lemma_rows, inventory_rows, top_lemmas, min_part: int):
    inventory = {row["treebank_id"]: row for row in inventory_rows}
    out_treebanks = []
    out_branches = []

    for class_label, classes in CLASS_SETS:
        included = {row["treebank_id"] for row in inventory_rows if row["usable_for_primary_model"] in classes}
        for exclude_top5 in (False, True):
            treebank_counts = defaultdict(lambda: defaultdict(int))
            for row in lemma_rows:
                treebank_id = row["treebank_id"]
                if treebank_id not in included:
                    continue
                if int(row["part_candidates"]) < min_part:
                    continue
                if exclude_top5 and row["lemma"] in top_lemmas[treebank_id]:
                    continue
                acl = int(int(row.get(TARGETS["acl"], 0)) > 0)
                aux = int(int(row.get(TARGETS["aux_nonpassive"], 0)) > 0)
                counts = treebank_counts[treebank_id]
                counts["lemma_rows"] += 1
                counts["acl_hits"] += acl
                counts["aux_nonpassive_hits"] += aux
                counts["both_hits"] += int(acl and aux)
                counts["acl_only_hits"] += int(acl and not aux)
                counts["aux_only_hits"] += int(aux and not acl)
                counts["neither_hits"] += int(not acl and not aux)

            branch_counts = defaultdict(lambda: defaultdict(int))
            branch_treebank_rates = defaultdict(lambda: defaultdict(list))
            for treebank_id, counts in sorted(treebank_counts.items()):
                inv = inventory[treebank_id]
                den = counts["lemma_rows"]
                acl_rate = rate(counts["acl_hits"], den)
                aux_rate = rate(counts["aux_nonpassive_hits"], den)
                both_rate = rate(counts["both_hits"], den)
                lift = both_rate - acl_rate * aux_rate
                out = {
                    "class_set": class_label,
                    "exclude_top5": int(exclude_top5),
                    "branch": inv["branch"],
                    "language": inv["language"],
                    "treebank": inv["treebank"],
                    "treebank_id": treebank_id,
                    "lemma_rows": den,
                    "acl_lemma_rate": acl_rate,
                    "aux_nonpassive_lemma_rate": aux_rate,
                    "both_lemma_rate": both_rate,
                    "cooccurrence_lift": lift,
                    "acl_only_rate": rate(counts["acl_only_hits"], den),
                    "aux_only_rate": rate(counts["aux_only_hits"], den),
                    "neither_rate": rate(counts["neither_hits"], den),
                    "part_candidates": int(inv["part_candidates"]),
                    "part_acl_token_rate": rate(int(inv["part_acl"]), int(inv["part_candidates"])),
                    "part_aux_nonpassive_token_rate": rate(
                        int(inv["part_aux_nonpassive_child"]), int(inv["part_candidates"])
                    ),
                    "top10_part_lemma_share": float(inv["top10_part_lemma_share"]),
                    "annotation_notes": inv["annotation_notes"],
                }
                out_treebanks.append(out)

                branch = inv["branch"]
                b = branch_counts[branch]
                b["treebanks"] += 1
                b["lemma_rows"] += den
                for key in ("acl_hits", "aux_nonpassive_hits", "both_hits", "acl_only_hits", "aux_only_hits", "neither_hits"):
                    b[key] += counts[key]
                b["part_candidates"] += int(inv["part_candidates"])
                b["part_acl"] += int(inv["part_acl"])
                b["part_aux_nonpassive_child"] += int(inv["part_aux_nonpassive_child"])
                b["top10_weighted_sum"] += float(inv["top10_part_lemma_share"]) * int(inv["part_candidates"])
                branch_treebank_rates[branch]["acl"].append(acl_rate)
                branch_treebank_rates[branch]["aux_nonpassive"].append(aux_rate)
                branch_treebank_rates[branch]["lift"].append(lift)

            for branch, counts in sorted(branch_counts.items()):
                den = counts["lemma_rows"]
                acl_rate = rate(counts["acl_hits"], den)
                aux_rate = rate(counts["aux_nonpassive_hits"], den)
                both_rate = rate(counts["both_hits"], den)
                lift = both_rate - acl_rate * aux_rate
                acl_tree = branch_treebank_rates[branch]["acl"]
                aux_tree = branch_treebank_rates[branch]["aux_nonpassive"]
                lift_tree = branch_treebank_rates[branch]["lift"]
                out_branches.append(
                    {
                        "class_set": class_label,
                        "exclude_top5": int(exclude_top5),
                        "branch": branch,
                        "treebanks": counts["treebanks"],
                        "lemma_rows": den,
                        "acl_lemma_rate": acl_rate,
                        "aux_nonpassive_lemma_rate": aux_rate,
                        "both_lemma_rate": both_rate,
                        "cooccurrence_lift": lift,
                        "acl_only_rate": rate(counts["acl_only_hits"], den),
                        "aux_only_rate": rate(counts["aux_only_hits"], den),
                        "neither_rate": rate(counts["neither_hits"], den),
                        "part_candidates": counts["part_candidates"],
                        "part_acl_token_rate": rate(counts["part_acl"], counts["part_candidates"]),
                        "part_aux_nonpassive_token_rate": rate(
                            counts["part_aux_nonpassive_child"], counts["part_candidates"]
                        ),
                        "top10_part_lemma_share_weighted": rate(counts["top10_weighted_sum"], counts["part_candidates"]),
                        "acl_treebank_rate_min": min(acl_tree) if acl_tree else 0.0,
                        "acl_treebank_rate_max": max(acl_tree) if acl_tree else 0.0,
                        "aux_treebank_rate_min": min(aux_tree) if aux_tree else 0.0,
                        "aux_treebank_rate_max": max(aux_tree) if aux_tree else 0.0,
                        "lift_treebank_min": min(lift_tree) if lift_tree else 0.0,
                        "lift_treebank_max": max(lift_tree) if lift_tree else 0.0,
                    }
                )

    return out_treebanks, out_branches


def selected_branch_rows(branch_rows, class_set: str, exclude_top5: bool):
    return [
        row
        for row in branch_rows
        if row["class_set"] == class_set and bool(row["exclude_top5"]) == exclude_top5
    ]


def write_markdown(path: Path, treebank_rows, branch_rows):
    primary = selected_branch_rows(branch_rows, "primary", False)
    primary_no_top5 = selected_branch_rows(branch_rows, "primary", True)
    primary_secondary = selected_branch_rows(branch_rows, "primary_secondary", False)
    lines = [
        "# UD Morphome Branch Profile",
        "",
        "Generated by `analysis/ud_morphome_branch_profile.py`.",
        "",
        "`cooccurrence_lift` is the observed lemma-row overlap of `acl` and non-passive `aux` minus the overlap expected from their branch marginal rates. It is descriptive, not a causal or projectibility estimate.",
        "",
        "## Primary Treebanks",
        "",
        "| Branch | Treebanks | Lemma rows | `acl` | non-passive `aux` | Both | Lift | Top10 share |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in primary:
        lines.append(
            f"| {row['branch']} | {row['treebanks']} | {row['lemma_rows']} | {fmt(row['acl_lemma_rate'])} | {fmt(row['aux_nonpassive_lemma_rate'])} | {fmt(row['both_lemma_rate'])} | {fmt(row['cooccurrence_lift'])} | {fmt(row['top10_part_lemma_share_weighted'])} |"
        )
    lines.extend(
        [
            "",
            "## Primary Treebanks, Top-5 Lemmas Removed",
            "",
            "| Branch | Treebanks | Lemma rows | `acl` | non-passive `aux` | Both | Lift | Top10 share |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in primary_no_top5:
        lines.append(
            f"| {row['branch']} | {row['treebanks']} | {row['lemma_rows']} | {fmt(row['acl_lemma_rate'])} | {fmt(row['aux_nonpassive_lemma_rate'])} | {fmt(row['both_lemma_rate'])} | {fmt(row['cooccurrence_lift'])} | {fmt(row['top10_part_lemma_share_weighted'])} |"
        )
    lines.extend(
        [
            "",
            "## Primary And Secondary Treebanks",
            "",
            "| Branch | Treebanks | Lemma rows | `acl` | non-passive `aux` | Both | Lift | Top10 share |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in primary_secondary:
        lines.append(
            f"| {row['branch']} | {row['treebanks']} | {row['lemma_rows']} | {fmt(row['acl_lemma_rate'])} | {fmt(row['aux_nonpassive_lemma_rate'])} | {fmt(row['both_lemma_rate'])} | {fmt(row['cooccurrence_lift'])} | {fmt(row['top10_part_lemma_share_weighted'])} |"
        )
    lines.extend(
        [
            "",
            "## Read",
            "",
            "- Germanic has enough data and positive raw `acl`/auxiliary overlap, so its negative branch-fold behavior is not a sparse-data artifact. The cross-diagnostic relation learned elsewhere does not transport into Germanic after climate controls.",
            "- Slavic has a large primary sample but is internally split: Czech has the auxiliary channel and Russian mostly lacks it. That makes Slavic useful as a built-in negative contrast for the `acl` claim.",
            "- Hellenic has a low primary non-passive auxiliary channel and uneven `acl` rates across the Ancient Greek treebanks. Its `acl` branch gain needs treebank-specific interpretation, and the auxiliary effect appears only after adding secondary Greek.",
            "- Indo-Aryan is positive for both narrow diagnostics, but the primary signal still rests on a small lemma-row set and very high top-lemma concentration across Hindi and Urdu. It remains a high-leverage branch until the non-Hindi/Urdu secondary sources are manually checked or a less concentrated source is added.",
            "- Latin and Romance separate: Romance supports the non-passive auxiliary result, while Latin is weak for auxiliary and top-lemma-sensitive for `acl`.",
            "",
            "Detailed treebank profiles are in `data/ud_morphome_branch_treebank_profile.csv`; branch aggregates are in `data/ud_morphome_branch_profile_summary.csv`.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lemma-diagnostics", type=Path, default=Path("data/ud_morphome_lemma_diagnostics.csv"))
    parser.add_argument("--inventory", type=Path, default=Path("data/ud_morphome_treebank_inventory.csv"))
    parser.add_argument("--top-lemmas", type=Path, default=Path("data/ud_morphome_top_lemmas.csv"))
    parser.add_argument("--min-part", type=int, default=3)
    parser.add_argument("--out-treebank", type=Path, default=Path("data/ud_morphome_branch_treebank_profile.csv"))
    parser.add_argument("--out-branch", type=Path, default=Path("data/ud_morphome_branch_profile_summary.csv"))
    parser.add_argument("--out-md", type=Path, default=Path("data/ud_morphome_branch_profile.md"))
    args = parser.parse_args()

    top_lemmas = load_top_lemmas(args.top_lemmas)
    treebank_rows, branch_rows = collect_profiles(
        read_csv(args.lemma_diagnostics),
        read_csv(args.inventory),
        top_lemmas,
        args.min_part,
    )
    write_csv(args.out_treebank, treebank_rows)
    write_csv(args.out_branch, branch_rows)
    write_markdown(args.out_md, treebank_rows, branch_rows)
    print(f"treebank_rows={len(treebank_rows)}")
    print(f"branch_rows={len(branch_rows)}")


if __name__ == "__main__":
    main()
