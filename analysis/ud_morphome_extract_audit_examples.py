#!/usr/bin/env python3
"""Extract targeted token examples for the UD morphome audit.

The rows are chosen to illustrate high-leverage positive and negative folds in
the narrow model. They are not a new sample and should not be read as evidence
independent of the model outputs.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


EXAMPLES = [
    {
        "case_id": "indo_aryan_positive_concentrated",
        "case_label": "Indo-Aryan positive, concentrated",
        "treebank_id": "Hindi::HDTB",
        "diagnostic": "acl",
        "sent_id": "train-s13240",
        "token_id": "43",
        "audit_read": "Top Hindi light-verb lemma appears in an acl row; this supports the branch signal but marks top-lemma leverage.",
    },
    {
        "case_id": "indo_aryan_positive_concentrated",
        "case_label": "Indo-Aryan positive, concentrated",
        "treebank_id": "Hindi::HDTB",
        "diagnostic": "aux_child",
        "sent_id": "train-s13289",
        "token_id": "31",
        "audit_read": "The same high-frequency light-verb channel also supplies non-passive auxiliary linkage.",
    },
    {
        "case_id": "indo_aryan_positive_concentrated",
        "case_label": "Indo-Aryan positive, concentrated",
        "treebank_id": "Urdu::UDTB",
        "diagnostic": "acl",
        "sent_id": "train-s3827",
        "token_id": "21",
        "audit_read": "Urdu shows the same kind of high-frequency light-verb acl evidence as Hindi.",
    },
    {
        "case_id": "indo_aryan_positive_concentrated",
        "case_label": "Indo-Aryan positive, concentrated",
        "treebank_id": "Urdu::UDTB",
        "diagnostic": "aux_child",
        "sent_id": "train-s4005",
        "token_id": "23",
        "audit_read": "Urdu non-passive auxiliary linkage is present, but again through a top lemma.",
    },
    {
        "case_id": "germanic_transport_failure",
        "case_label": "Germanic transport failure",
        "treebank_id": "German::GSD",
        "diagnostic": "acl",
        "sent_id": "train-s14001",
        "token_id": "11",
        "audit_read": "German has clean participial acl rows, so the negative fold is not missing-data noise.",
    },
    {
        "case_id": "germanic_transport_failure",
        "case_label": "Germanic transport failure",
        "treebank_id": "German::GSD",
        "diagnostic": "have_aux_child",
        "sent_id": "train-s13724",
        "token_id": "10",
        "audit_read": "German has have-perfect rows too; the model failure is transport of the relation, not absence of either diagnostic.",
    },
    {
        "case_id": "dravidian_secondary_warning",
        "case_label": "Dravidian secondary warning",
        "treebank_id": "Tamil::TTB",
        "diagnostic": "acl",
        "sent_id": "test-s101",
        "token_id": "3",
        "audit_read": "Tamil supplies acl participial rows under VerbForm=Part.",
    },
    {
        "case_id": "dravidian_secondary_warning",
        "case_label": "Dravidian secondary warning",
        "treebank_id": "Tamil::TTB",
        "diagnostic": "aux_child",
        "sent_id": "train-s328",
        "token_id": "14",
        "audit_read": "Tamil auxiliary-linked rows are serial/compound-predicate-like rather than a perfect/passive bundle.",
    },
    {
        "case_id": "dravidian_secondary_warning",
        "case_label": "Dravidian secondary warning",
        "treebank_id": "Tamil::TTB",
        "diagnostic": "amod",
        "sent_id": "train-s364",
        "token_id": "5",
        "audit_read": "Tamil also sends VerbForm=Part into UPOS=ADJ/amod, making it a channel-mixing warning.",
    },
    {
        "case_id": "latin_top_lemma_sensitivity",
        "case_label": "Latin top-lemma sensitivity",
        "treebank_id": "Latin::ITTB",
        "diagnostic": "acl",
        "sent_id": "train-s22479",
        "token_id": "7",
        "audit_read": "Latin has broad acl participial evidence beyond the top passive lemmas.",
    },
    {
        "case_id": "latin_top_lemma_sensitivity",
        "case_label": "Latin top-lemma sensitivity",
        "treebank_id": "Latin::ITTB",
        "diagnostic": "aux_child",
        "sent_id": "train-s22627",
        "token_id": "23",
        "audit_read": "The auxiliary-linked Latin example is top-lemma and passive-overlap heavy.",
    },
    {
        "case_id": "hellenic_treebank_split",
        "case_label": "Hellenic treebank split",
        "treebank_id": "Ancient_Greek::PROIEL",
        "diagnostic": "acl",
        "sent_id": "33263",
        "token_id": "14",
        "audit_read": "PROIEL supplies ordinary acl participial rows.",
    },
    {
        "case_id": "hellenic_treebank_split",
        "case_label": "Hellenic treebank split",
        "treebank_id": "Ancient_Greek::Perseus",
        "diagnostic": "acl",
        "sent_id": "tlg0007.tlg015.perseus-grc1.tb.xml@113",
        "token_id": "30",
        "audit_read": "A Perseus acl row carries copular/adjectival overlap, matching the treebank split warning.",
    },
]


CASE_SUMMARIES = {
    "indo_aryan_positive_concentrated": {
        "rows": "Hindi HDTB train-s13240:43, train-s13289:31; Urdu UDTB train-s3827:21, train-s4005:23",
        "tests": "Positive branch fold after adding Urdu.",
        "read": "The signal is genuine enough to inspect, but it is dominated by high-frequency light-verb lemmas in both primary treebanks.",
    },
    "germanic_transport_failure": {
        "rows": "German GSD train-s14001:11, train-s13724:10",
        "tests": "Negative Germanic branch fold despite raw diagnostic overlap.",
        "read": "Germanic has the diagnostics; the relation learned elsewhere does not transport after climate controls.",
    },
    "dravidian_secondary_warning": {
        "rows": "Tamil TTB test-s101:3, train-s328:14, train-s364:5",
        "tests": "Negative secondary Dravidian fold.",
        "read": "Tamil VerbForm=Part mixes acl, auxiliary-linked serial/compound patterns, and UPOS=ADJ/amod rows.",
    },
    "latin_top_lemma_sensitivity": {
        "rows": "Latin ITTB train-s22479:7, train-s22627:23",
        "tests": "Latin acl changes under top-lemma exclusion.",
        "read": "Latin acl is broad, but the auxiliary channel sampled here is passive/top-lemma heavy.",
    },
    "hellenic_treebank_split": {
        "rows": "Ancient Greek PROIEL 33263:14; Ancient Greek Perseus tlg0007...@113:30",
        "tests": "Hellenic positive acl fold with uneven treebanks.",
        "read": "PROIEL and Perseus contribute different-looking acl rows; Hellenic should not be treated as a homogeneous confirmation.",
    },
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    fields: list[str] = []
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


def short_text(text: str, max_chars: int = 180) -> str:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "..."


def markdown_escape(text: str) -> str:
    return text.replace("|", "\\|")


def key(row: dict[str, str]) -> tuple[str, str, str, str]:
    return (row["treebank_id"], row["diagnostic"], row["sent_id"], row["token_id"])


def top_lookup(rows: list[dict[str, str]]) -> dict[tuple[str, str], dict[str, str]]:
    return {(row["treebank_id"], row["lemma"]): row for row in rows}


def profile_lookup(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out = {}
    for row in rows:
        if row["class_set"] in {"primary,secondary", "primary_secondary"} and row["exclude_top5"] == "0":
            out.setdefault(row["treebank_id"], row)
        if row["class_set"] == "primary" and row["exclude_top5"] == "0":
            out[row["treebank_id"]] = row
    return out


def selected_rows(data_dir: Path) -> list[dict[str, str]]:
    audit_rows = {key(row): row for row in read_csv(data_dir / "ud_morphome_audit_sample.csv")}
    tops = top_lookup(read_csv(data_dir / "ud_morphome_top_lemmas.csv"))
    profiles = profile_lookup(read_csv(data_dir / "ud_morphome_branch_treebank_profile.csv"))

    out = []
    for spec in EXAMPLES:
        row = audit_rows.get((spec["treebank_id"], spec["diagnostic"], spec["sent_id"], spec["token_id"]))
        if row is None:
            raise SystemExit(f"missing audit row for {spec}")
        top = tops.get((row["treebank_id"], row["lemma"]), {})
        profile = profiles.get(row["treebank_id"], {})
        new = {
            "case_id": spec["case_id"],
            "case_label": spec["case_label"],
            "row_ref": f"{row['treebank_id']}::{row['sent_id']}:{row['token_id']}",
            "audit_read": spec["audit_read"],
        }
        new.update(row)
        new.update(
            {
                "top_lemma_rank": top.get("rank", ""),
                "top_lemma_share": top.get("share_of_part_candidates", ""),
                "treebank_acl_lemma_rate": profile.get("acl_lemma_rate", ""),
                "treebank_aux_nonpassive_lemma_rate": profile.get("aux_nonpassive_lemma_rate", ""),
                "treebank_lift": profile.get("cooccurrence_lift", ""),
                "treebank_top10_share": profile.get("top10_part_lemma_share", ""),
            }
        )
        out.append(new)
    return out


def write_md(path: Path, rows: list[dict[str, str]]) -> None:
    lines = [
        "# UD Morphome Targeted Audit Examples",
        "",
        "Generated by `analysis/ud_morphome_extract_audit_examples.py`.",
        "",
        "These rows illustrate the high-leverage folds in the narrow model. They are audit examples, not a new inferential sample.",
        "",
        "## Case Summary",
        "",
        "| Case | Rows | What it tests | Read |",
        "|---|---|---|---|",
    ]
    for case_id, summary in CASE_SUMMARIES.items():
        label = next(row["case_label"] for row in rows if row["case_id"] == case_id)
        lines.append(
            "| "
            + " | ".join(
                markdown_escape(value)
                for value in [label, summary["rows"], summary["tests"], summary["read"]]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Token Rows",
            "",
            "| Case | Row | Diagnostic | Form | Lemma | UD cues | Top lemma | Text excerpt | Audit read |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in rows:
        top = ""
        if row.get("top_lemma_rank"):
            top = f"rank {row['top_lemma_rank']}, share {row['top_lemma_share']}"
        cues = "; ".join(
            part
            for part in [
                f"upos={row['upos']}",
                f"deprel={row['deprel']}",
                f"children={row['child_deprels']}",
                f"passive={row['passive_components']}",
                f"modifier={row['modifier_components']}",
            ]
            if part
        )
        values = [
            row["case_label"],
            row["row_ref"],
            row["diagnostic"],
            row["form"],
            row["lemma"],
            cues,
            top or "_",
            short_text(row["text"]),
            row["audit_read"],
        ]
        lines.append("| " + " | ".join(markdown_escape(value) for value in values) + " |")

    lines.extend(
        [
            "",
            "## Treebank Profile Context",
            "",
            "| Treebank | `acl` lemma rate | non-passive `aux` lemma rate | Lift | Top-10 share |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    seen = set()
    for row in rows:
        if row["treebank_id"] in seen:
            continue
        seen.add(row["treebank_id"])
        lines.append(
            f"| {row['treebank_id']} | {row['treebank_acl_lemma_rate']} | "
            f"{row['treebank_aux_nonpassive_lemma_rate']} | {row['treebank_lift']} | "
            f"{row['treebank_top10_share']} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    rows = selected_rows(args.data_dir)
    write_csv(args.data_dir / "ud_morphome_audit_examples.csv", rows)
    write_md(args.data_dir / "ud_morphome_audit_examples.md", rows)
    print(f"example_rows={len(rows)}")


if __name__ == "__main__":
    main()
