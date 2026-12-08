# UD Morphome Audit Codebook

Date: 2026-07-02

## Purpose

This audit checks whether UD diagnostic rows are usable evidence for participial projectibility, not whether the UD annotation is "right" in general.

## Audit Targets

Primary audit targets after the climate-controlled screen:

- `acl`: broad clausal-modifier diagnostic; best current candidate for non-circular syntactic projectibility.
- `aux`: auxiliary-linked participial candidate; branch-holdout signal appears only when secondary treebanks are included.
- `nsubjpass`: passive-subject channel; strongest primary-treebank branch-holdout signal.

Secondary audit targets:

- `auxpass`: treebank-holdout signal, but annotation-channel risk is high.
- `voice_pass`: feature channel, mostly annotation/morphology control.
- `amod` and `cop`: adjectival-seam diagnostics; audit within annotation regimes only.

## Fields

- `target_channel`: audit channel being checked.
- `audit_keep`: whether the row should count as usable evidence for that channel.
- `construction_read`: first-pass syntactic reading.
- `artifact_flags`: reasons the row may be annotation/corpus/lexeme driven.
- `audit_decision`: `keep`, `exclude`, or `review`.
- `audit_note`: short reason.

## First-Pass Coding Rules

### `acl`

Keep when the participial form is a genuine non-finite clausal modifier or reduced relative-like modifier.

Review when:

- the form is one of the treebank's top lemmas;
- the row is copular/predicative as well as `acl`;
- the local text makes the modified nominal unclear;
- the form is lexicalized or formulaic.

Exclude when the `acl` label is clearly standing in for an annotation artifact, a finite clause, or a non-participial item.

### `aux`

Keep only as an auxiliary-linked diagnostic, not as evidence for perfect/passive by itself.

Review when:

- the auxiliary child is language-local and not covered by the current lexicon;
- the row overlaps with passive components;
- the lemma is a top-lemma concentration item.

Exclude from projectibility claims when auxiliary linkage is just the passive channel in disguise.

### `nsubjpass`

Keep as a passive-subject-channel diagnostic only after confirming the participial head genuinely has a passive subject relation.

Review when:

- the passive subject is annotation-guideline-dependent;
- the row also has `Voice=Pass` or `aux:pass`, because the channels are not independent;
- the language/treebank uses passive dependencies for constructions that are not participial passives.

Exclude from broader participial-whole claims unless the split passive channels survive separate analysis.

## Status

The first-pass audit is triage. It can permit a narrower model, but it cannot substitute for specialist review of Greek, Latin, Hindi, and language-specific auxiliary systems.
