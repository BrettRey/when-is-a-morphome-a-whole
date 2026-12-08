#!/usr/bin/env python3
"""Report diagnostic artifact risks after the UD inventory pass."""

from __future__ import annotations

import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path


DIAGNOSTICS = {
    "part_passive_like": "passive-like",
    "part_voice_pass": "Voice=Pass-channel",
    "part_auxpass_child": "aux:pass-child-channel",
    "part_nsubjpass_child": "nsubj:pass-child-channel",
    "part_aux_child": "auxiliary-linked",
    "part_have_aux_child": "have-perfect-like",
    "part_be_aux_child": "be-auxiliary-like",
    "part_amod": "attributive-amod",
    "part_acl": "clausal-modifier-acl",
    "part_cop_child": "predicative-copular",
    "part_agreement_marked": "agreement-marked",
    "part_upos_adj": "UPOS-ADJ-channel",
}


DECISIONS = {
    "part_passive_like": ("split-only", "combined passive collapses Voice/dependency channels"),
    "part_voice_pass": ("audit-outcome", "feature channel varies sharply by language/treebank"),
    "part_auxpass_child": ("audit-outcome", "dependency channel is annotation-linked and overlaps passive auxiliary definitions"),
    "part_nsubjpass_child": ("audit-outcome", "dependency channel is annotation-linked and often follows passive-analysis guidelines"),
    "part_aux_child": ("secondary-outcome", "auxiliary linkage is useful but not independent of perfect/passive definitions"),
    "part_have_aux_child": ("language-local", "lexical auxiliary list is only reliable for selected languages"),
    "part_be_aux_child": ("control", "be-like auxiliary mostly tracks passive/resultative channel"),
    "part_amod": ("audit-outcome", "strongly tied to UPOS=ADJ and modifier annotation regimes"),
    "part_acl": ("primary-candidate", "least circular broad syntactic diagnostic, still needs lemma audit"),
    "part_cop_child": ("audit-outcome", "sparse and strongly coupled to adjectival channel"),
    "part_agreement_marked": ("covariate-control", "mostly language/treebank morphology, not a projectibility target"),
    "part_upos_adj": ("covariate-control", "annotation channel marker, not independent evidence"),
}


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def rate(row, key):
    denom = max(int(row["part_candidates"]), 1)
    return int(row[key]) / denom


def corr(xs, ys):
    if not xs or len(xs) != len(ys):
        return 0.0
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0 or vy == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(vx * vy)


def diagnostic_viability(inventory, lemma_rows):
    usable = [row for row in inventory if row["usable_for_primary_model"] in {"primary", "secondary"}]
    primary = [row for row in inventory if row["usable_for_primary_model"] == "primary"]
    top_by_diag = defaultdict(list)
    inv_by_id = {row["treebank_id"]: row for row in inventory}
    for row in lemma_rows:
        inv = inv_by_id.get(row["treebank_id"])
        if not inv or inv["usable_for_primary_model"] != "primary":
            continue
        for diag in DIAGNOSTICS:
            value = int(row.get(diag, 0))
            if value > 0:
                top_by_diag[diag].append((value, row["treebank_id"], row["lemma"]))

    out = []
    for diag, label in DIAGNOSTICS.items():
        rates = [rate(row, diag) for row in usable]
        primary_rates = [rate(row, diag) for row in primary]
        with_support = sum(1 for row in primary if int(row[diag]) >= 10)
        zero_primary = sum(1 for row in primary if int(row[diag]) == 0)
        top = sorted(top_by_diag[diag], reverse=True)[:5]
        top_label = "; ".join(f"{tb}:{lemma}:{value}" for value, tb, lemma in top)
        decision, reason = DECISIONS[diag]
        out.append(
            {
                "diagnostic": diag,
                "label": label,
                "recommended_use": decision,
                "reason": reason,
                "primary_treebanks_with_ge10": with_support,
                "primary_treebanks_zero": zero_primary,
                "usable_rate_min": round(min(rates), 4) if rates else 0,
                "usable_rate_max": round(max(rates), 4) if rates else 0,
                "primary_rate_mean": round(sum(primary_rates) / len(primary_rates), 4) if primary_rates else 0,
                "top_primary_lemmas": top_label,
            }
        )
    return out


def correlation_rows(inventory):
    usable = [row for row in inventory if row["usable_for_primary_model"] in {"primary", "secondary"}]
    out = []
    keys = list(DIAGNOSTICS)
    for i, left in enumerate(keys):
        for right in keys[i + 1 :]:
            xs = [rate(row, left) for row in usable]
            ys = [rate(row, right) for row in usable]
            value = corr(xs, ys)
            if abs(value) >= 0.30:
                out.append(
                    {
                        "left": left,
                        "right": right,
                        "treebank_rate_correlation": round(value, 4),
                    }
                )
    return sorted(out, key=lambda row: abs(float(row["treebank_rate_correlation"])), reverse=True)


def strict_audit_rows(audit_rows, inventory, top_rows):
    primary_ids = {row["treebank_id"] for row in inventory if row["usable_for_primary_model"] == "primary"}
    top_lemmas = defaultdict(set)
    for row in top_rows:
        if int(row["rank"]) <= 5:
            top_lemmas[row["treebank_id"]].add(row["lemma"])

    buckets = defaultdict(list)
    for row in audit_rows:
        if row["treebank_id"] not in primary_ids:
            continue
        priorities = []
        if row.get("diagnostic") == "passive_like":
            priorities.append("passive-channel-split")
        if row.get("diagnostic") in {"amod", "cop_predicative"} or "UPOS=ADJ" in row.get("modifier_components", ""):
            priorities.append("adjectival-channel-risk")
        if row.get("diagnostic") == "agreement_marked":
            priorities.append("agreement-as-covariate")
        if row.get("diagnostic") == "acl":
            priorities.append("acl-primary-candidate")
        if row.get("diagnostic") == "have_aux_child":
            priorities.append("have-aux-lexicon-check")
        if row.get("lemma") in top_lemmas[row["treebank_id"]]:
            priorities.append("top-lemma-check")
        if not priorities:
            continue
        priority = "+".join(sorted(set(priorities)))
        key = (row["treebank_id"], priority)
        if len(buckets[key]) < 4:
            new = dict(row)
            new["audit_priority"] = priority
            buckets[key].append(new)

    out = []
    for key in sorted(buckets):
        out.extend(buckets[key])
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
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def gate_lines(summary: Path):
    if not summary.exists():
        return []
    out = []
    for line in summary.read_text(encoding="utf-8").splitlines():
        if (
            line.startswith("- Recovers")
            or line.startswith("- Does not")
            or line.startswith("- Treebank")
            or line.startswith("- Branch")
            or line.startswith("- Overall")
        ):
            out.append(line)
    return out


def write_md(path: Path, viability, correlations, strict_rows, fake_summary: Path | None, fake_v2_summary: Path | None):
    lines = [
        "# UD Morphome Artifact Risk Report",
        "",
        "Generated by `analysis/ud_morphome_artifact_report.py`.",
        "",
        "## Diagnostic Decisions",
        "",
        "| Diagnostic | Recommended use | Primary support | Zero primary | Mean primary rate | Reason |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in viability:
        lines.append(
            f"| {row['label']} | {row['recommended_use']} | {row['primary_treebanks_with_ge10']} | "
            f"{row['primary_treebanks_zero']} | {row['primary_rate_mean']} | {row['reason']} |"
        )

    lines.extend(
        [
            "",
            "## Strong Treebank-Level Couplings",
            "",
            "These are correlations among treebank diagnostic rates, not token-level effects. Large values are artifact warnings because they can arise from annotation channels.",
            "",
            "| Left | Right | Correlation |",
            "|---|---|---:|",
        ]
    )
    for row in correlations[:20]:
        lines.append(f"| {row['left']} | {row['right']} | {row['treebank_rate_correlation']} |")

    lines.extend(
        [
            "",
            "## Consequence For Modeling",
            "",
            "The next model should not use the combined `part_passive_like` diagnostic as a single outcome or predictor. It must split `Voice=Pass`, `aux:pass`, and `nsubj:pass` channels.",
            "",
            "`part_agreement_marked` and `part_upos_adj` should enter as annotation/morphology controls, not as projectibility targets.",
            "",
            "`part_acl` is the best current primary candidate for a broad syntactic diagnostic, but it is lemma-concentrated in Latin/Czech/Hindi and needs hand audit.",
            "",
            "`part_amod` and `part_cop_child` are useful for the adjectival seam, but they should be analyzed within annotation regimes or with `UPOS=ADJ` held out as a channel marker.",
            "",
            f"Strict audit rows written: {len(strict_rows)}.",
        ]
    )
    if fake_summary and fake_summary.exists():
        lines.extend(["", "## Fake-Data Gate V1", ""])
        lines.extend(gate_lines(fake_summary))
    if fake_v2_summary and fake_v2_summary.exists():
        lines.extend(["", "## Fake-Data Gate V2", ""])
        lines.extend(gate_lines(fake_v2_summary))
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    inventory = read_csv(args.data_dir / "ud_morphome_treebank_inventory.csv")
    lemmas = read_csv(args.data_dir / "ud_morphome_lemma_diagnostics.csv")
    audit = read_csv(args.data_dir / "ud_morphome_audit_sample.csv")
    top = read_csv(args.data_dir / "ud_morphome_top_lemmas.csv")
    viability = diagnostic_viability(inventory, lemmas)
    correlations = correlation_rows(inventory)
    strict = strict_audit_rows(audit, inventory, top)

    write_csv(args.data_dir / "ud_morphome_diagnostic_viability.csv", viability)
    write_csv(args.data_dir / "ud_morphome_treebank_rate_correlations.csv", correlations)
    write_csv(args.data_dir / "ud_morphome_strict_audit_pack.csv", strict)
    write_md(
        args.data_dir / "ud_morphome_artifact_risk.md",
        viability,
        correlations,
        strict,
        args.data_dir / "ud_morphome_fake_data_gate_summary.md",
        args.data_dir / "ud_morphome_fake_data_gate_v2_summary.md",
    )
    print(f"diagnostics={len(viability)}")
    print(f"correlations={len(correlations)}")
    print(f"strict_audit_rows={len(strict)}")


if __name__ == "__main__":
    main()
