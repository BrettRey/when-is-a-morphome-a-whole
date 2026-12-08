# UD Morphome Narrow Model Readout

The narrow screen uses only `acl` and non-passive `aux`, following the first-pass audit.

## Branch Holdout

Both targets clear the 0.005 mean-gain threshold in the primary-treebank variants. The primary+secondary variants are weaker after the added sparse branches enter, and the no-top-5 primary+secondary variant no longer clears the threshold.

| Variant | `acl` | non-passive `aux` |
|---|---:|---:|
| primary | 0.0125 | 0.0159 |
| primary, no top-5 lemmas | 0.0081 | 0.0155 |
| primary+secondary | 0.0071 | 0.0076 |
| primary+secondary, no top-5 lemmas | 0.0028 | 0.0027 |

## Treebank Holdout

Treebank holdout is weak:

- `acl` is negative or near zero in all variants.
- non-passive `aux` is near zero in primary treebanks and weakly positive with secondary treebanks included.

## Read

This is a descriptive signal, not a stabilised-fusion result. The primary-only branch-holdout result survives top-lemma exclusion, but the broader primary+secondary result does not. The weak treebank-holdout result means the signal is not robust to new annotation/treebank regimes.

The targeted inspection is in `data/ud_morphome_audit_examples.md`. Its read is conservative: the Indo-Aryan signal is light-verb/top-lemma concentrated, Germanic is a transport failure rather than a missing-data case, Tamil is a secondary channel-mixing warning, Latin is top-lemma/passive-overlap sensitive, and Hellenic is treebank-split.
