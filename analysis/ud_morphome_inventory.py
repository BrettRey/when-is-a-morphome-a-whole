#!/usr/bin/env python3
"""Build a UD denominator inventory for the morphome project.

The script deliberately reports diagnostics rather than categories. Several UD
labels are useful measurement channels but circular if treated as independent
evidence in the same prediction task.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


DEFAULT_UD_MORPHOME = Path("/Users/brettreynolds/projects/LLM-CLI-projects/corpora/ud-morphome")
DEFAULT_UD_ENGLISH = Path("/Users/brettreynolds/projects/LLM-CLI-projects/corpora/ud-english")

HAVE_LIKE = {
    "have",
    "has",
    "had",
    "haber",
    "haver",
    "avoir",
    "avere",
    "ter",
    "tener",
    "haben",
    "ha",
    "har",
    "haben",
}

BE_LIKE = {
    "be",
    "am",
    "are",
    "is",
    "was",
    "were",
    "been",
    "being",
    "sein",
    "etre",
    "ser",
    "estar",
    "essere",
}

LANGUAGE_META = {
    "Ancient_Greek": ("grc", "Indo-European", "Hellenic"),
    "Arabic": ("ar", "Afro-Asiatic", "Semitic"),
    "Assamese": ("as", "Indo-European", "Indo-Aryan"),
    "Bengali": ("bn", "Indo-European", "Indo-Aryan"),
    "Bhojpuri": ("bho", "Indo-European", "Indo-Aryan"),
    "Czech": ("cs", "Indo-European", "Slavic"),
    "English": ("en", "Indo-European", "Germanic"),
    "French": ("fr", "Indo-European", "Romance"),
    "German": ("de", "Indo-European", "Germanic"),
    "Greek": ("el", "Indo-European", "Hellenic"),
    "Gujarati": ("gu", "Indo-European", "Indo-Aryan"),
    "Hindi": ("hi", "Indo-European", "Indo-Aryan"),
    "Italian": ("it", "Indo-European", "Romance"),
    "Latin": ("la", "Indo-European", "Italic/Latin"),
    "Magahi": ("mag", "Indo-European", "Indo-Aryan"),
    "Malayalam": ("ml", "Dravidian", "Dravidian"),
    "Marathi": ("mr", "Indo-European", "Indo-Aryan"),
    "Nepali": ("ne", "Indo-European", "Indo-Aryan"),
    "Odia": ("or", "Indo-European", "Indo-Aryan"),
    "Portuguese": ("pt", "Indo-European", "Romance"),
    "Punjabi": ("pa", "Indo-European", "Indo-Aryan"),
    "Russian": ("ru", "Indo-European", "Slavic"),
    "Sanskrit": ("sa", "Indo-European", "Indo-Aryan"),
    "Spanish": ("es", "Indo-European", "Romance"),
    "Swedish": ("sv", "Indo-European", "Germanic"),
    "Tamil": ("ta", "Dravidian", "Dravidian"),
    "Telugu": ("te", "Dravidian", "Dravidian"),
    "Urdu": ("ur", "Indo-European", "Indo-Aryan"),
}

CORE_TREEBANKS = {
    ("Ancient_Greek", "PROIEL"),
    ("Ancient_Greek", "Perseus"),
    ("Czech", "PDT"),
    ("English", "EWT"),
    ("English", "GUM"),
    ("English", "GUMReddit"),
    ("French", "GSD"),
    ("French", "Sequoia"),
    ("German", "GSD"),
    ("Greek", "GDT"),
    ("Assamese", "AiW"),
    ("Bengali", "BRU"),
    ("Bhojpuri", "BHTB"),
    ("Gujarati", "GujTB"),
    ("Hindi", "HDTB"),
    ("Magahi", "MGTB"),
    ("Marathi", "UFAL"),
    ("Nepali", "BK"),
    ("Odia", "ODTB"),
    ("Punjabi", "PunTB"),
    ("Punjabi", "Rang"),
    ("Sanskrit", "UFAL"),
    ("Urdu", "UDTB"),
    ("Italian", "ISDT"),
    ("Italian", "ParTUT"),
    ("Latin", "ITTB"),
    ("Latin", "LLCT"),
    ("Latin", "PROIEL"),
    ("Portuguese", "Bosque"),
    ("Portuguese", "GSD"),
    ("Russian", "SynTagRus"),
    ("Spanish", "AnCora"),
    ("Spanish", "GSD"),
    ("Swedish", "Talbanken"),
}


@dataclass
class Token:
    tid: int
    form: str
    lemma: str
    upos: str
    xpos: str
    feats: dict[str, str]
    head: int | None
    deprel: str


def parse_feats(raw: str) -> dict[str, str]:
    if raw == "_" or not raw:
        return {}
    out = {}
    for item in raw.split("|"):
        if "=" in item:
            key, value = item.split("=", 1)
            out[key] = value
    return out


def iter_conllu(path: Path):
    comments: list[str] = []
    rows: list[str] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line:
                if rows or comments:
                    yield comments, rows
                comments, rows = [], []
                continue
            if line.startswith("#"):
                comments.append(line)
            else:
                rows.append(line)
        if rows or comments:
            yield comments, rows


def parse_sentence(rows: list[str]) -> list[Token]:
    tokens: list[Token] = []
    for row in rows:
        parts = row.split("\t")
        if len(parts) != 10:
            continue
        raw_id = parts[0]
        if "-" in raw_id or "." in raw_id:
            continue
        try:
            tid = int(raw_id)
        except ValueError:
            continue
        try:
            head = int(parts[6]) if parts[6] != "_" else None
        except ValueError:
            head = None
        tokens.append(
            Token(
                tid=tid,
                form=parts[1],
                lemma=parts[2],
                upos=parts[3],
                xpos=parts[4],
                feats=parse_feats(parts[5]),
                head=head,
                deprel=parts[7],
            )
        )
    return tokens


def comment_value(comments: list[str], key: str) -> str:
    prefix = f"# {key} = "
    for comment in comments:
        if comment.startswith(prefix):
            return comment[len(prefix) :]
    return ""


def normalized_lemma(token: Token) -> str:
    lemma = token.lemma if token.lemma and token.lemma != "_" else token.form
    return lemma.lower()


def is_participle_candidate(token: Token, iso: str) -> bool:
    if token.feats.get("VerbForm") == "Part":
        return True
    return iso == "en" and token.xpos in {"VBN", "VBG"}


def has_agreement(token: Token) -> bool:
    return any(key in token.feats for key in ("Gender", "Number", "Case"))


def repo_meta(path: Path, source: str) -> dict[str, str]:
    if source == "english":
        language = "English"
        treebank = path.name
        display_treebank = {
            "ewt": "EWT",
            "gum": "GUM",
            "gumreddit": "GUMReddit",
            "partut": "ParTUT",
            "pud": "PUD",
            "atis": "ATIS",
            "childes": "CHILDES",
            "ctetex": "CTeTex",
            "esl": "ESL",
            "eslspok": "ESLSpok",
            "gentle": "GENTLE",
            "lines": "LinES",
            "littleprince": "LittlePrince",
            "pronouns": "Pronouns",
        }.get(treebank, treebank)
    else:
        name = path.name
        if not name.startswith("UD_") or "-" not in name:
            language, display_treebank = name, name
        else:
            language, display_treebank = name[3:].split("-", 1)
    iso, family, branch = LANGUAGE_META.get(language, ("", "", ""))
    return {
        "source": source,
        "repo": path.name,
        "language": language,
        "iso": iso,
        "family": family,
        "branch": branch,
        "treebank": display_treebank,
    }


def classify_treebank(row: dict[str, object]) -> str:
    part = int(row["part_candidates"])
    support = int(row["support_score"])
    passive = int(row["part_passive_like"])
    in_core = (row["language"], row["treebank"]) in CORE_TREEBANKS
    if part >= 500 and support >= 3 and in_core:
        return "primary"
    if part >= 500 and support >= 2:
        return "secondary"
    if part >= 100:
        return "secondary"
    if passive >= 100 or int(row["passive_deps"]) >= 100:
        return "control-only"
    return "not-usable"


def annotation_notes(row: dict[str, object]) -> str:
    part = max(int(row["part_candidates"]), 1)
    notes = []
    adj_rate = int(row["part_upos_adj"]) / part
    verb_rate = int(row["part_upos_verb"]) / part
    if int(row["part_candidates"]) == 0 and int(row["passive_deps"]) > 0:
        notes.append("passive-without-participle-feature")
    if adj_rate >= 0.15:
        notes.append("large-ADJ-participle-channel")
    if verb_rate >= 0.85:
        notes.append("mostly-VERB-participle-channel")
    if int(row["voice_pass"]) == 0 and int(row["auxpass_deps"]) > 0:
        notes.append("passive-via-dependencies-not-Voice")
    if int(row["voice_pass"]) > 0 and int(row["auxpass_deps"]) > 0:
        notes.append("passive-circularity-risk")
    if float(row["top10_part_lemma_share"]) >= 0.50:
        notes.append("top-lemma-concentrated")
    if int(row["part_candidates"]) < 100:
        notes.append("sparse-participle-channel")
    return ";".join(notes)


def row_id(meta: dict[str, str]) -> str:
    return f"{meta['language']}::{meta['treebank']}"


def add_example(examples: dict[tuple[str, str], list[dict[str, str]]], key, item, limit=8):
    bucket = examples[key]
    if len(bucket) < limit:
        bucket.append(item)
        return
    digest = int(hashlib.md5((item["treebank_id"] + item["sent_id"] + item["token_id"] + item["diagnostic"]).encode()).hexdigest(), 16)
    idx = digest % (len(bucket) + 1)
    if idx < limit:
        bucket[idx] = item


def scan_treebank(path: Path, source: str):
    meta = repo_meta(path, source)
    tid = row_id(meta)
    counts = Counter()
    lemma_counts: dict[str, Counter] = defaultdict(Counter)
    examples: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    conllu_files = sorted(path.glob("*.conllu"))
    counts["files"] = len(conllu_files)

    for conllu in conllu_files:
        split = "test"
        if "-ud-train" in conllu.name:
            split = "train"
        elif "-ud-dev" in conllu.name:
            split = "dev"
        for comments, rows in iter_conllu(conllu):
            counts["sentences"] += 1
            sent_id = comment_value(comments, "sent_id")
            text = comment_value(comments, "text")
            tokens = parse_sentence(rows)
            children: dict[int, list[Token]] = defaultdict(list)
            by_id = {token.tid: token for token in tokens}
            for token in tokens:
                counts["tokens"] += 1
                lemma = normalized_lemma(token)
                lemma_counts[lemma]["lemma_total_tokens"] += 1
                if token.feats.get("Voice") == "Pass":
                    counts["voice_pass"] += 1
                if token.deprel == "aux:pass":
                    counts["auxpass_deps"] += 1
                if token.deprel == "nsubj:pass":
                    counts["nsubjpass_deps"] += 1
                if token.head in by_id:
                    children[token.head].append(token)

            for token in tokens:
                lemma = normalized_lemma(token)
                if not is_participle_candidate(token, meta["iso"]):
                    continue
                counts["part_candidates"] += 1
                lemma_counts[lemma]["part_candidates"] += 1
                upos_key = f"part_upos_{token.upos.lower()}"
                counts[upos_key] += 1
                lemma_counts[lemma][upos_key] += 1
                if token.feats.get("Tense") == "Past" or token.xpos == "VBN":
                    counts["part_past_like"] += 1
                    lemma_counts[lemma]["part_past_like"] += 1
                if token.feats.get("Tense") == "Pres" or token.xpos == "VBG":
                    counts["part_present_like"] += 1
                    lemma_counts[lemma]["part_present_like"] += 1
                if has_agreement(token):
                    counts["part_agreement_marked"] += 1
                    lemma_counts[lemma]["part_agreement_marked"] += 1
                if token.feats.get("Voice") == "Pass":
                    counts["part_voice_pass"] += 1
                    lemma_counts[lemma]["part_voice_pass"] += 1

                rel = token.deprel
                rel_key = rel.replace(":", "_")
                counts[f"part_deprel_{rel_key}"] += 1
                lemma_counts[lemma][f"part_deprel_{rel_key}"] += 1
                if rel == "amod":
                    counts["part_amod"] += 1
                    lemma_counts[lemma]["part_amod"] += 1
                if rel.startswith("acl"):
                    counts["part_acl"] += 1
                    lemma_counts[lemma]["part_acl"] += 1
                if rel in {"advcl", "xcomp", "ccomp"}:
                    counts[f"part_{rel}"] += 1
                    lemma_counts[lemma][f"part_{rel}"] += 1

                child_deprels = {child.deprel for child in children.get(token.tid, [])}
                child_lemmas = {normalized_lemma(child) for child in children.get(token.tid, [])}
                has_aux = any(child.deprel.startswith("aux") for child in children.get(token.tid, []))
                has_auxpass = any(child.deprel == "aux:pass" for child in children.get(token.tid, []))
                has_nsubjpass = any(child.deprel == "nsubj:pass" for child in children.get(token.tid, []))
                has_cop = "cop" in child_deprels
                has_have = bool(child_lemmas & HAVE_LIKE)
                has_be = bool(child_lemmas & BE_LIKE)
                passive_like = token.feats.get("Voice") == "Pass" or has_auxpass or has_nsubjpass or rel == "nsubj:pass"
                child_rel_list = sorted(child.deprel for child in children.get(token.tid, []))
                child_lemma_list = sorted(child_lemmas)
                passive_components = []
                if token.feats.get("Voice") == "Pass":
                    passive_components.append("Voice=Pass")
                if has_auxpass:
                    passive_components.append("aux:pass-child")
                if has_nsubjpass:
                    passive_components.append("nsubj:pass-child")
                if rel == "nsubj:pass":
                    passive_components.append("nsubj:pass-token")
                modifier_components = []
                if token.upos == "ADJ":
                    modifier_components.append("UPOS=ADJ")
                if rel == "amod":
                    modifier_components.append("deprel=amod")
                if rel.startswith("acl"):
                    modifier_components.append("deprel=acl")
                if has_cop:
                    modifier_components.append("cop-child")
                if has_agreement(token):
                    modifier_components.append("agreement-feature")

                if has_aux:
                    counts["part_aux_child"] += 1
                    lemma_counts[lemma]["part_aux_child"] += 1
                    if not passive_like:
                        counts["part_aux_nonpassive_child"] += 1
                        lemma_counts[lemma]["part_aux_nonpassive_child"] += 1
                if has_auxpass:
                    counts["part_auxpass_child"] += 1
                    lemma_counts[lemma]["part_auxpass_child"] += 1
                if has_nsubjpass:
                    counts["part_nsubjpass_child"] += 1
                    lemma_counts[lemma]["part_nsubjpass_child"] += 1
                if has_have:
                    counts["part_have_aux_child"] += 1
                    lemma_counts[lemma]["part_have_aux_child"] += 1
                if has_be:
                    counts["part_be_aux_child"] += 1
                    lemma_counts[lemma]["part_be_aux_child"] += 1
                if has_cop:
                    counts["part_cop_child"] += 1
                    lemma_counts[lemma]["part_cop_child"] += 1
                if passive_like:
                    counts["part_passive_like"] += 1
                    lemma_counts[lemma]["part_passive_like"] += 1

                diagnostic_flags = {
                    "passive_like": passive_like,
                    "aux_child": has_aux,
                    "have_aux_child": has_have,
                    "amod": rel == "amod",
                    "acl": rel.startswith("acl"),
                    "cop_predicative": has_cop,
                    "agreement_marked": has_agreement(token),
                }
                for diagnostic, active in diagnostic_flags.items():
                    if not active:
                        continue
                    add_example(
                        examples,
                        (tid, diagnostic),
                        {
                            "treebank_id": tid,
                            "language": meta["language"],
                            "treebank": meta["treebank"],
                            "diagnostic": diagnostic,
                            "file": str(conllu),
                            "split": split,
                            "sent_id": sent_id,
                            "token_id": str(token.tid),
                            "form": token.form,
                            "lemma": lemma,
                            "upos": token.upos,
                            "xpos": token.xpos,
                            "feats": "|".join(f"{k}={v}" for k, v in sorted(token.feats.items())) or "_",
                            "deprel": token.deprel,
                            "child_deprels": "|".join(child_rel_list) or "_",
                            "child_lemmas": "|".join(child_lemma_list) or "_",
                            "passive_components": "+".join(passive_components) or "_",
                            "modifier_components": "+".join(modifier_components) or "_",
                            "candidate_channel": "VerbForm=Part" if token.feats.get("VerbForm") == "Part" else "English-XPOS",
                            "text": text,
                        },
                    )

    part_lemma_counter = Counter({lemma: vals["part_candidates"] for lemma, vals in lemma_counts.items() if vals["part_candidates"]})
    top10 = sum(count for _, count in part_lemma_counter.most_common(10))
    part_total = max(counts["part_candidates"], 1)
    support_score = sum(
        1
        for key in (
            "part_passive_like",
            "part_aux_child",
            "part_have_aux_child",
            "part_amod",
            "part_acl",
            "part_cop_child",
            "part_agreement_marked",
        )
        if counts[key] >= 10
    )

    row = {
        **meta,
        "treebank_id": tid,
        "files": counts["files"],
        "sentences": counts["sentences"],
        "tokens": counts["tokens"],
        "part_candidates": counts["part_candidates"],
        "part_past_like": counts["part_past_like"],
        "part_present_like": counts["part_present_like"],
        "part_upos_verb": counts["part_upos_verb"],
        "part_upos_adj": counts["part_upos_adj"],
        "part_upos_noun": counts["part_upos_noun"],
        "voice_pass": counts["voice_pass"],
        "auxpass_deps": counts["auxpass_deps"],
        "nsubjpass_deps": counts["nsubjpass_deps"],
        "passive_deps": counts["auxpass_deps"] + counts["nsubjpass_deps"],
        "part_passive_like": counts["part_passive_like"],
        "part_voice_pass": counts["part_voice_pass"],
        "part_aux_child": counts["part_aux_child"],
        "part_aux_nonpassive_child": counts["part_aux_nonpassive_child"],
        "part_auxpass_child": counts["part_auxpass_child"],
        "part_nsubjpass_child": counts["part_nsubjpass_child"],
        "part_have_aux_child": counts["part_have_aux_child"],
        "part_be_aux_child": counts["part_be_aux_child"],
        "part_amod": counts["part_amod"],
        "part_acl": counts["part_acl"],
        "part_advcl": counts["part_advcl"],
        "part_xcomp": counts["part_xcomp"],
        "part_ccomp": counts["part_ccomp"],
        "part_cop_child": counts["part_cop_child"],
        "part_agreement_marked": counts["part_agreement_marked"],
        "part_lemma_types": len(part_lemma_counter),
        "top10_part_lemma_share": round(top10 / part_total, 4),
        "support_score": support_score,
    }
    row["usable_for_primary_model"] = classify_treebank(row)
    row["annotation_notes"] = annotation_notes(row)

    lemma_rows = []
    for lemma, vals in sorted(lemma_counts.items()):
        if not vals["part_candidates"]:
            continue
        lemma_rows.append(
            {
                "treebank_id": tid,
                "language": meta["language"],
                "iso": meta["iso"],
                "family": meta["family"],
                "branch": meta["branch"],
                "treebank": meta["treebank"],
                "lemma": lemma,
                "lemma_total_tokens": vals["lemma_total_tokens"],
                "part_candidates": vals["part_candidates"],
                "part_passive_like": vals["part_passive_like"],
                "part_voice_pass": vals["part_voice_pass"],
                "part_auxpass_child": vals["part_auxpass_child"],
                "part_nsubjpass_child": vals["part_nsubjpass_child"],
                "part_aux_child": vals["part_aux_child"],
                "part_aux_nonpassive_child": vals["part_aux_nonpassive_child"],
                "part_have_aux_child": vals["part_have_aux_child"],
                "part_be_aux_child": vals["part_be_aux_child"],
                "part_amod": vals["part_amod"],
                "part_acl": vals["part_acl"],
                "part_cop_child": vals["part_cop_child"],
                "part_agreement_marked": vals["part_agreement_marked"],
                "part_upos_verb": vals["part_upos_verb"],
                "part_upos_adj": vals["part_upos_adj"],
            }
        )

    top_rows = []
    for rank, (lemma, count) in enumerate(part_lemma_counter.most_common(20), start=1):
        vals = lemma_counts[lemma]
        top_rows.append(
            {
                "treebank_id": tid,
                "language": meta["language"],
                "treebank": meta["treebank"],
                "rank": rank,
                "lemma": lemma,
                "part_candidates": count,
                "share_of_part_candidates": round(count / part_total, 4),
                "passive_like": vals["part_passive_like"],
                "aux_child": vals["part_aux_child"],
                "amod": vals["part_amod"],
                "acl": vals["part_acl"],
            }
        )

    audit_rows = []
    for (_treebank_id, diagnostic), bucket in sorted(examples.items()):
        audit_rows.extend(bucket)

    return row, lemma_rows, top_rows, audit_rows


def discover_treebanks(ud_morphome: Path, ud_english: Path):
    items = []
    if ud_morphome.exists():
        for path in sorted(ud_morphome.iterdir()):
            if path.is_dir() and path.name.startswith("UD_"):
                items.append((path, "ud-morphome"))
    if ud_english.exists():
        for path in sorted(ud_english.iterdir()):
            if path.is_dir() and list(path.glob("*.conllu")):
                items.append((path, "english"))
    return items


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str] | None = None):
    if not fieldnames:
        keys = []
        seen = set()
        for row in rows:
            for key in row:
                if key not in seen:
                    seen.add(key)
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, inventory_rows: list[dict[str, object]]):
    usable_counts = Counter(str(row["usable_for_primary_model"]) for row in inventory_rows)
    total_tokens = sum(int(row["tokens"]) for row in inventory_rows)
    total_part = sum(int(row["part_candidates"]) for row in inventory_rows)
    primary = [row for row in inventory_rows if row["usable_for_primary_model"] == "primary"]
    primary_sorted = sorted(primary, key=lambda row: int(row["part_candidates"]), reverse=True)
    sparse = [row for row in inventory_rows if row["usable_for_primary_model"] in {"control-only", "not-usable"}]
    sparse_sorted = sorted(sparse, key=lambda row: (str(row["language"]), str(row["treebank"])))

    lines = [
        "# UD Morphome Inventory Summary",
        "",
        "Generated by `analysis/ud_morphome_inventory.py`.",
        "",
        f"- Treebanks scanned: {len(inventory_rows)}",
        f"- Tokens scanned: {total_tokens:,}",
        f"- Participle candidates: {total_part:,}",
        f"- Primary treebanks: {usable_counts['primary']}",
        f"- Secondary treebanks: {usable_counts['secondary']}",
        f"- Control-only treebanks: {usable_counts['control-only']}",
        f"- Not usable treebanks: {usable_counts['not-usable']}",
        "",
        "## Primary Candidates",
        "",
        "| Language | Treebank | Branch | Part candidates | Support | Notes |",
        "|---|---|---|---:|---:|---|",
    ]
    for row in primary_sorted:
        lines.append(
            f"| {row['language']} | {row['treebank']} | {row['branch']} | "
            f"{int(row['part_candidates']):,} | {row['support_score']} | {row['annotation_notes']} |"
        )
    lines.extend(["", "## Control Or Not-Usable Treebanks", "", "| Language | Treebank | Class | Part candidates | Passive deps | Notes |", "|---|---|---|---:|---:|---|"])
    for row in sparse_sorted:
        lines.append(
            f"| {row['language']} | {row['treebank']} | {row['usable_for_primary_model']} | "
            f"{int(row['part_candidates']):,} | {int(row['passive_deps']):,} | {row['annotation_notes']} |"
        )
    lines.extend(
        [
            "",
            "## Design Warning",
            "",
            "These are operational diagnostic counts. They do not establish that the same grammatical category is annotated identically across treebanks. Use the audit sample and leave-treebank/language/family checks before drawing projectibility conclusions.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ud-morphome", type=Path, default=DEFAULT_UD_MORPHOME)
    parser.add_argument("--ud-english", type=Path, default=DEFAULT_UD_ENGLISH)
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument("--seed", type=int, default=20260702)
    args = parser.parse_args()
    random.seed(args.seed)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    inventory_rows = []
    lemma_rows = []
    top_rows = []
    audit_rows = []
    for path, source in discover_treebanks(args.ud_morphome, args.ud_english):
        row, lemmas, tops, audits = scan_treebank(path, source)
        inventory_rows.append(row)
        lemma_rows.extend(lemmas)
        top_rows.extend(tops)
        audit_rows.extend(audits)

    inventory_rows.sort(key=lambda row: (str(row["language"]), str(row["treebank"])))
    lemma_rows.sort(key=lambda row: (str(row["language"]), str(row["treebank"]), -int(row["part_candidates"]), str(row["lemma"])))
    top_rows.sort(key=lambda row: (str(row["language"]), str(row["treebank"]), int(row["rank"])))
    audit_rows.sort(key=lambda row: (str(row["language"]), str(row["treebank"]), str(row["diagnostic"]), str(row["sent_id"]), int(row["token_id"])))

    inventory_fields = [
        "source",
        "repo",
        "language",
        "iso",
        "family",
        "branch",
        "treebank",
        "treebank_id",
        "files",
        "sentences",
        "tokens",
        "part_candidates",
        "part_past_like",
        "part_present_like",
        "part_upos_verb",
        "part_upos_adj",
        "part_upos_noun",
        "voice_pass",
        "auxpass_deps",
        "nsubjpass_deps",
        "passive_deps",
        "part_passive_like",
        "part_voice_pass",
        "part_aux_child",
        "part_aux_nonpassive_child",
        "part_auxpass_child",
        "part_nsubjpass_child",
        "part_have_aux_child",
        "part_be_aux_child",
        "part_amod",
        "part_acl",
        "part_advcl",
        "part_xcomp",
        "part_ccomp",
        "part_cop_child",
        "part_agreement_marked",
        "part_lemma_types",
        "top10_part_lemma_share",
        "support_score",
        "usable_for_primary_model",
        "annotation_notes",
    ]
    write_csv(args.out_dir / "ud_morphome_treebank_inventory.csv", inventory_rows, inventory_fields)
    write_csv(args.out_dir / "ud_morphome_lemma_diagnostics.csv", lemma_rows)
    write_csv(args.out_dir / "ud_morphome_top_lemmas.csv", top_rows)
    write_csv(args.out_dir / "ud_morphome_audit_sample.csv", audit_rows)
    write_summary(args.out_dir / "ud_morphome_inventory_summary.md", inventory_rows)

    print(f"treebanks={len(inventory_rows)}")
    print(f"lemma_rows={len(lemma_rows)}")
    print(f"audit_rows={len(audit_rows)}")
    print(f"out_dir={args.out_dir.resolve()}")


if __name__ == "__main__":
    main()
