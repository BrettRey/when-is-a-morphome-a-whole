#!/usr/bin/env python3
"""Create and triage a focused audit packet from UD morphome outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from pathlib import Path


TARGETS = {
    "acl": ["acl"],
    "aux": ["aux_child", "have_aux_child"],
    "nsubjpass": ["passive_like"],
}


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def stable_score(row):
    key = "|".join([row.get("treebank_id", ""), row.get("diagnostic", ""), row.get("sent_id", ""), row.get("token_id", ""), row.get("form", "")])
    return hashlib.md5(key.encode("utf-8")).hexdigest()


def row_target(row):
    if row["diagnostic"] == "acl":
        return "acl"
    if row["diagnostic"] in {"aux_child", "have_aux_child"}:
        return "aux"
    if row["diagnostic"] == "passive_like" and "nsubj:pass" in row.get("passive_components", ""):
        return "nsubjpass"
    return ""


def select_packet(rows, per_language: int):
    buckets = defaultdict(list)
    for row in rows:
        target = row_target(row)
        if not target:
            continue
        buckets[(target, row["language"])].append(row)

    out = []
    for key in sorted(buckets):
        bucket = sorted(buckets[key], key=stable_score)
        top = [row for row in bucket if "top-lemma-check" in row.get("audit_priority", "")]
        ordinary = [row for row in bucket if "top-lemma-check" not in row.get("audit_priority", "")]
        chosen = []
        if top:
            chosen.extend(top[: max(1, per_language // 3)])
        chosen.extend(ordinary[: per_language - len(chosen)])
        if len(chosen) < per_language:
            chosen.extend(top[len(chosen) : per_language])
        for row in chosen[:per_language]:
            new = dict(row)
            new["target_channel"] = key[0]
            out.append(new)
    return sorted(out, key=lambda row: (row["target_channel"], row["language"], row["treebank"], row["sent_id"], int(row["token_id"])))


def first_pass_code(row):
    flags = []
    target = row["target_channel"]
    priority = row.get("audit_priority", "")
    passive = row.get("passive_components", "")
    modifier = row.get("modifier_components", "")
    deprel = row.get("deprel", "")
    child_deprels = row.get("child_deprels", "")
    child_lemmas = row.get("child_lemmas", "")
    lemma = row.get("lemma", "")

    if "top-lemma-check" in priority:
        flags.append("top-lemma")
    if "agreement-feature" in modifier:
        flags.append("agreement-channel")
    if "UPOS=ADJ" in modifier:
        flags.append("upos-adj-channel")
    if "cop-child" in modifier:
        flags.append("copular-overlap")
    if passive != "_":
        flags.append("passive-overlap")

    construction = "undetermined"
    decision = "review"
    note = ""

    if target == "acl":
        construction = "clausal-modifier"
        if deprel.startswith("acl") and "top-lemma" not in flags and "copular-overlap" not in flags:
            decision = "keep"
            note = "acl diagnostic is structurally present; still needs language-specific reading"
        else:
            decision = "review"
            note = "acl row overlaps with top-lemma or copular/adjectival channel"
    elif target == "aux":
        construction = "auxiliary-linked"
        if "aux:pass" in child_deprels or "passive-overlap" in flags:
            flags.append("aux-passive-overlap")
            decision = "review"
            note = "auxiliary linkage overlaps passive channel"
        elif child_lemmas == "_" or not child_lemmas:
            decision = "review"
            note = "auxiliary child lemma unavailable"
        elif "top-lemma" in flags:
            decision = "review"
            note = "auxiliary signal is top-lemma concentrated"
        else:
            decision = "keep"
            note = "auxiliary linkage present without obvious passive overlap"
    elif target == "nsubjpass":
        construction = "passive-subject-channel"
        if "nsubj:pass" in passive:
            if "Voice=Pass" in passive or "aux:pass-child" in passive:
                flags.append("passive-channel-circularity")
            decision = "review"
            note = "passive subject channel present; independence from other passive labels must be checked"
        else:
            decision = "exclude"
            note = "passive-like row lacks nsubj:pass component"

    if lemma in {"be", "do", "go", "have", "make", "use"}:
        flags.append("high-frequency-english-lemma")
        if decision == "keep":
            decision = "review"
            note = "high-frequency lemma requires review"

    return {
        "construction_read": construction,
        "artifact_flags": ";".join(sorted(set(flags))) or "_",
        "audit_decision": decision,
        "audit_note": note,
    }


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


def write_summary(path: Path, rows):
    by_target = Counter(row["target_channel"] for row in rows)
    by_decision = Counter(row["audit_decision"] for row in rows)
    target_decisions = defaultdict(Counter)
    flags = Counter()
    for row in rows:
        target_decisions[row["target_channel"]][row["audit_decision"]] += 1
        for flag in row["artifact_flags"].split(";"):
            if flag and flag != "_":
                flags[flag] += 1

    lines = [
        "# UD Morphome Focused Audit Summary",
        "",
        "Generated by `analysis/ud_morphome_make_audit_packet.py`.",
        "",
        f"- Rows: {len(rows)}",
        "",
        "## By Target",
        "",
        "| Target | Rows | Keep | Review | Exclude |",
        "|---|---:|---:|---:|---:|",
    ]
    for target in sorted(by_target):
        c = target_decisions[target]
        lines.append(f"| {target} | {by_target[target]} | {c['keep']} | {c['review']} | {c['exclude']} |")

    lines.extend(["", "## Artifact Flags", "", "| Flag | Rows |", "|---|---:|"])
    for flag, count in flags.most_common():
        lines.append(f"| {flag} | {count} |")

    lines.extend(
        [
            "",
            "## Read",
            "",
            "This is a first-pass triage, not final annotation. Rows marked `keep` are usable for designing the next narrow model; rows marked `review` need language-specific or construction-specific inspection before they support a claim.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--per-language", type=int, default=4)
    args = parser.parse_args()
    strict = read_csv(args.data_dir / "ud_morphome_strict_audit_pack.csv")
    packet = select_packet(strict, args.per_language)
    coded = []
    for row in packet:
        new = dict(row)
        new.update(first_pass_code(row))
        coded.append(new)
    write_csv(args.data_dir / "ud_morphome_focused_audit_packet.csv", packet)
    write_csv(args.data_dir / "ud_morphome_focused_audit_first_pass.csv", coded)
    write_summary(args.data_dir / "ud_morphome_focused_audit_summary.md", coded)
    print(f"packet_rows={len(packet)}")
    print(f"coded_rows={len(coded)}")


if __name__ == "__main__":
    main()
