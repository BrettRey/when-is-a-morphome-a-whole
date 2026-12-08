# UD Morphome Focused Audit Readout

Generated after the first-pass focused audit.

## Result

The focused packet has 131 rows:

- `acl`: 52 rows, 39 keep, 13 review.
- `aux`: 43 rows, 26 keep, 17 review.
- `nsubjpass`: 36 rows, 0 keep, 36 review.

## Interpretation

`acl` is the strongest next modeling target. Most sampled rows are structurally plausible clausal modifiers, though many carry agreement features and still require language-specific review.

`aux` is usable only after excluding passive-overlap and top-lemma-heavy cases. The expanded packet increases the review share, so it is a constructional linkage diagnostic, not a perfect/passive claim by itself.

`nsubjpass` should not be used as an independent target yet. Every sampled row needs review because the channel overlaps other passive labels, especially `Voice=Pass` and `aux:pass`.

## Next Modeling Rule

The next model should be restricted to:

- `acl`
- non-passive `aux`

It should exclude:

- rows with `passive_components` not equal to `_` for the `aux` target;
- rows marked `top-lemma-check` unless run as a separate robustness condition;
- `nsubjpass` as a target until passive-channel independence is manually established.
