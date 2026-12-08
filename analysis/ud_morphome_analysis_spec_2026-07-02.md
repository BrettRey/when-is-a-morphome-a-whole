# UD Morphome Analysis Spec

Date frozen: 2026-07-02

## Target

Primary target: analyst-level projectibility of participial diagnostics across a family-stratified sample of UD treebanks.

Primary estimand:

```text
Delta = held-out predictive gain of a bundled participial-unit model over a factored diagnostic model
```

The main target distribution is equal-language within branch/family strata. Token-weighted UD results are descriptive appendices only. English-only results are a measurement pilot, not the cross-linguistic claim.

## Observation Model

```text
observed UD diagnostic profile = latent diagnostic profile + corpus composition bias + annotation-regime bias
```

UD annotations are measurement channels, not direct observations of the grammatical object. Treebank, annotation regime, genre/register, and top-lemma concentration must be reported before any pooled result.

## Primary Unit

Primary modeling unit: `lemma x treebank x language` diagnostic profile.

Tokens estimate diagnostic rates within a unit. They are not independent cross-linguistic evidence for stabilisation.

## Primary Diagnostics

Operational diagnostics for the inventory pass:

- participle candidate: `VerbForm=Part`; for English, XPOS `VBN`/`VBG` also flags candidates when the feature is absent.
- passive-like: `Voice=Pass`, a dependent `aux:pass`, a dependent `nsubj:pass`, or a passive dependency on the candidate.
- auxiliary-linked: participial candidate with an `aux` dependent.
- have-perfect-like: participial candidate with a have-like auxiliary dependent.
- attributive/modifier-like: participial candidate with `amod`.
- clausal-modifier-like: participial candidate with `acl`.
- predicative-like: participial candidate with a `cop` dependent.
- agreement-marked: participial candidate with at least one of `Gender`, `Number`, or `Case`.

These are diagnostics, not identities. Any prediction task must forbid a label from predicting its own outcome. For example, `Voice=Pass`, `aux:pass`, and `nsubj:pass` must be split into alternative passive definitions before they are treated as independent predictors.

## Verdict Ladder

| Result pattern | Permitted conclusion |
|---|---|
| Bundle model beats factored model under lemma, treebank, language, and family holdout; survives annotation audit; mechanism is identified | Stabilised fusion, cautiously supported |
| Bundle model beats factored model only under token/lemma holdout | Descriptive compression inside corpora |
| Gain disappears after treebank/annotation controls or shuffled-label controls | Annotation or corpus artifact |
| Diagnostics lack common support across languages/treebanks | Not identified from UD; report descriptive inventory only |
| Prediction is driven by frequency/top lemmas | Lexical distribution effect, not a whole-making result |

## Required Gates Before Modeling

1. Build a denominator/inventory table for all local UD treebanks in scope.
2. Classify each treebank as primary, secondary, control-only, or not usable.
3. Inspect top lemmas and deterministic audit samples for every primary treebank.
4. Run fake-data simulations matching observed sparsity and treebank sizes:
   - true latent bundle;
   - factored grammar;
   - annotation artifact;
   - family inheritance/contact artifact.
5. Fit the real held-out prediction model only if the fake-data gate can recover the true-bundle world and reject the artifact worlds.

## Immediate Outputs

The inventory script writes:

- `data/ud_morphome_treebank_inventory.csv`
- `data/ud_morphome_lemma_diagnostics.csv`
- `data/ud_morphome_top_lemmas.csv`
- `data/ud_morphome_audit_sample.csv`
- `data/ud_morphome_inventory_summary.md`
- `data/ud_morphome_fake_data_gate.csv`
- `data/ud_morphome_fake_data_gate_summary.md`
- `data/ud_morphome_fake_data_gate_v2.csv`
- `data/ud_morphome_fake_data_gate_v2_summary.md`
- `data/ud_morphome_artifact_risk.md`
- `data/ud_morphome_diagnostic_viability.csv`
- `data/ud_morphome_treebank_rate_correlations.csv`
- `data/ud_morphome_strict_audit_pack.csv`
- `data/ud_morphome_focused_audit_packet.csv`
- `data/ud_morphome_focused_audit_first_pass.csv`
- `data/ud_morphome_focused_audit_summary.md`
- `data/ud_morphome_narrow_model_primary.csv`
- `data/ud_morphome_narrow_model_primary.md`
- `data/ud_morphome_narrow_model_primary_summary.csv`
- `data/ud_morphome_narrow_model_primary_no_top5.csv`
- `data/ud_morphome_narrow_model_primary_no_top5.md`
- `data/ud_morphome_narrow_model_primary_no_top5_summary.csv`
- `data/ud_morphome_narrow_model_primary_secondary.csv`
- `data/ud_morphome_narrow_model_primary_secondary.md`
- `data/ud_morphome_narrow_model_primary_secondary_summary.csv`
- `data/ud_morphome_narrow_model_primary_secondary_no_top5.csv`
- `data/ud_morphome_narrow_model_primary_secondary_no_top5.md`
- `data/ud_morphome_narrow_model_primary_secondary_no_top5_summary.csv`
- `data/ud_morphome_narrow_branch_diagnostics.csv`
- `data/ud_morphome_narrow_branch_diagnostics.md`
- `data/ud_morphome_narrow_branch_summary.csv`
- `data/ud_morphome_branch_treebank_profile.csv`
- `data/ud_morphome_branch_profile_summary.csv`
- `data/ud_morphome_branch_profile.md`
- `data/ud_morphome_real_climate_model_primary.csv`
- `data/ud_morphome_real_climate_model_primary.md`
- `data/ud_morphome_real_climate_model_primary_summary.csv`
- `data/ud_morphome_real_climate_model_primary_secondary.csv`
- `data/ud_morphome_real_climate_model_primary_secondary.md`
- `data/ud_morphome_real_climate_model_primary_secondary_summary.csv`

## Post-Gate Diagnostic Policy

The first fake-data gate failed the artifact checks: the controlled bundle comparison recovers a true latent bundle and does not invent a bundle under a factored null, but it is still fooled by annotation/treebank and branch-artifact worlds.

The second fake-data gate passes after adding aggregate treebank/branch diagnostic-climate controls and testing only row-level co-occurrence over that climate. This permits a real-data descriptive screen with the same climate-control structure. It does not license a stabilised-fusion claim.

Current diagnostic decisions:

- `part_acl` is the only broad primary-candidate diagnostic, pending hand audit for Latin/Czech/Hindi lemma concentration.
- `part_passive_like` is split-only. It must be decomposed into `Voice=Pass`, `aux:pass`, and `nsubj:pass` channels before use.
- `part_agreement_marked` and `part_upos_adj` are controls for morphology/annotation regime, not projectibility targets.
- `part_amod` and `part_cop_child` are adjectival-seam audit outcomes. They should be analyzed within annotation regimes or with `UPOS=ADJ` held out as a channel marker.
- `part_have_aux_child` is language-local until the auxiliary lexicon and per-language perfect construction diagnostics are specified.

## Real-Data Descriptive Screen

The real-data climate-controlled screen was run on primary treebanks and as a primary+secondary robustness check.

Primary treebanks:

- Row holdout shows broad within-corpus compression for all diagnostics.
- Treebank holdout remains positive for `acl`, `aux`, `auxpass`, and `nsubjpass`.
- Branch holdout is clearly positive only for `nsubjpass`; `acl` is just below the pre-set 0.005 mean-gain threshold.

Primary+secondary treebanks:

- Treebank holdout remains positive for `aux`, `auxpass`, `have_aux`, and `nsubjpass`.
- Branch holdout is positive for `aux` and `nsubjpass`.

Permitted conclusion: there is descriptive cross-diagnostic compression after climate controls, but the cross-branch signal is narrow and centered on passive-subject/auxiliary channels. The current result should be treated as an audit target, not as evidence that the participle is a stabilised whole.

## First-Pass Audit Readout

A balanced focused audit packet was generated for `acl`, `aux`, and `nsubjpass`.

First-pass triage:

- `acl`: 52 rows; 39 keep, 13 review. Usable for designing the next narrow model, pending language-specific review and top-lemma checks.
- `aux`: 43 rows; 26 keep, 17 review. Usable only after excluding passive-overlap and top-lemma-heavy cases.
- `nsubjpass`: 36 rows; 0 keep, 36 review. Not yet usable as an independent projectibility target because sampled rows systematically overlap other passive channels.

Revised next model should focus on `acl` and non-passive `aux` only. `nsubjpass` remains an audit target, not a model target, until passive-channel independence is manually established.

## Narrow Model Readout

The narrowed model uses only:

- `acl`
- non-passive `aux`

It was run on primary and primary+secondary treebanks, with and without excluding the top five participial lemmas per treebank.

Branch holdout:

- Primary: `acl` mean gain 0.0125; non-passive `aux` mean gain 0.0159.
- Primary without top-5 lemmas: `acl` 0.0081; non-passive `aux` 0.0155.
- Primary+secondary: `acl` 0.0071; non-passive `aux` 0.0076.
- Primary+secondary without top-5 lemmas: `acl` 0.0028; non-passive `aux` 0.0027.

Treebank holdout:

- `acl` is weak or negative in all variants.
- non-passive `aux` is weakly positive only when secondary treebanks are included.

Permitted conclusion: the narrowed result gives a primary-treebank branch-level descriptive signal for `acl` and non-passive `aux`, robust to top-lemma exclusion within that restricted primary set. The broader primary+secondary result weakens and falls below threshold once top lemmas are removed. It does not yet support a cross-treebank projectibility claim, because treebank holdout is weak.

## Narrow Branch Decomposition

Branch-fold diagnostics show that the aggregate branch signal is not uniform.

For `acl`:

- threshold-robust positive folds: Hellenic, Indo-Aryan, and Romance;
- negative or flat folds: Dravidian, Germanic, Italic/Latin, and Slavic.

For non-passive `aux`:

- threshold-robust positive folds: Indo-Aryan, Romance, and Slavic;
- weaker or secondary-dependent fold: Hellenic;
- negative or negligible folds: Germanic and Italic/Latin.

Top-lemma exclusion does not erase the primary-only branch means, but it does erase the broader primary+secondary threshold result after the sparse added branches enter. Latin `acl` turns negative after top-lemma exclusion, and Hellenic non-passive `aux` appears only when secondary Greek is included.

Revised permitted conclusion: write this as branch-level descriptive compression, not as family-general projectibility. The next empirical step is not a broader announcement; it is targeted interpretation of why Germanic and Dravidian go negative, why `acl` is concentrated in Hellenic/Indo-Aryan/Romance, and why non-passive `aux` is strong in Romance/Slavic/Indo-Aryan but weak in Latin.

## Branch Profile Interpretation

The denominator/profile check reports raw branch and treebank profiles for `acl`, non-passive `aux`, their overlap, and top-lemma concentration.

Primary branch profile:

- Germanic: 1,828 lemma rows; `acl` 0.623; non-passive `aux` 0.565; overlap lift 0.048.
- Hellenic: 1,522 lemma rows; `acl` 0.181; non-passive `aux` 0.014; overlap lift 0.001.
- Indo-Aryan: 304 lemma rows; `acl` 0.711; non-passive `aux` 0.789; overlap lift 0.054; top-10 lemma share 0.779.
- Italic/Latin: 1,256 lemma rows; `acl` 0.688; non-passive `aux` 0.129; overlap lift 0.022.
- Romance: 3,941 lemma rows; `acl` 0.707; non-passive `aux` 0.561; overlap lift 0.065.
- Slavic: 6,908 lemma rows; `acl` 0.633; non-passive `aux` 0.335; overlap lift 0.043.

Interpretive consequences:

- Germanic is not failing because it lacks data or raw overlap. It fails because the cross-diagnostic relation learned outside Germanic does not transport into Germanic after climate controls.
- Slavic is internally split: Czech has the auxiliary channel and Russian mostly lacks it. This makes Slavic a useful negative contrast for any `acl` projectibility claim.
- Hellenic `acl` needs treebank-specific interpretation because Ancient Greek PROIEL and Perseus differ sharply; the non-passive auxiliary channel is near absent in the primary Hellenic set.
- Indo-Aryan is high leverage because the primary signal is still small and highly top-lemma-concentrated despite adding Urdu as a second primary treebank.
- Romance and Latin should not be merged: Romance supports the non-passive auxiliary result, while Latin is weak for auxiliary and top-lemma-sensitive for `acl`.

## Targeted Audit Examples

The targeted audit examples are written to `data/ud_morphome_audit_examples.md` and `data/ud_morphome_audit_examples.csv`.

Audited cases:

- Indo-Aryan positive/concentrated: Hindi and Urdu rows show both `acl` and non-passive `aux` evidence, but through high-frequency light-verb lemmas.
- Germanic transport failure: German has both clean `acl` participial rows and `haben`-perfect rows; the negative fold is failure of transport, not absence of evidence.
- Dravidian secondary warning: Tamil `VerbForm=Part` spans `acl`, auxiliary-linked serial/compound-predicate rows, and `UPOS=ADJ`/`amod` rows.
- Latin top-lemma sensitivity: Latin has broad `acl` rows, but the sampled auxiliary-linked row is passive-overlap and top-lemma heavy.
- Hellenic treebank split: PROIEL and Perseus supply different-looking `acl` rows, so Hellenic should not be treated as homogeneous confirmation.

Permitted use in the paper: these rows explain the model diagnostics. They do not upgrade the UD pilot from descriptive compression to stabilised-fusion evidence.
