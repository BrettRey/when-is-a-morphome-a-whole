# When Is a Morphome a Whole? Stabilized Fusion and the English Past Participle

Brett Reynolds (Humber Polytechnic & University of Toronto). Working draft.

The English past participle is Aronoff's original morphome case: perfect and passive functions share one morphological form without reducing to a single syntactic or semantic feature. The paper proposes *stabilized fusion* as the criterion for when such a bundle is a real unit. A bundle counts as a whole only when its joint category model supports held-out projection better than its components considered separately, and when that predictive advantage is tied to independently identified stabilizing mechanisms. A Universal Dependencies pilot shows why the caution matters.

## Layout

- `reynolds-when-is-a-morphome-a-whole.tex`: the manuscript.
- `analysis/`: scripts, specification, and codebook for the UD pilot.
- `data/`: pilot outputs, summary tables, and token-audit packs with treebank sentences (licenses in `data/TREEBANK-LICENSES.md`).
- `notes/source-hooks/`: notes on sources that bear on the draft.
- `STATUS.md`: current state and next actions.

## Building

`make` runs `latexmk -xelatex`. The manuscript loads a shared house-style preamble and bibliography from outside this repository (`../../../.house-style/`), so it builds only inside the author's working tree.

## License

The author's text, scripts, and derived statistics: CC BY 4.0 (see `LICENSE`). Files in `data/` quote 59 Universal Dependencies treebanks, including full sentence text in the audit files. That material remains under each treebank's own license (CC BY-SA, CC BY-NC-SA, CC BY, or LGPL-LR); see `data/TREEBANK-LICENSES.md`.
