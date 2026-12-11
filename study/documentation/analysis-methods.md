# Analysis methods

## Primary questionnaire outcomes

Raw NASA-TLX, perceived safety, and overall TiA are compared across the three conditions using tie-corrected Friedman tests. The primary omnibus probabilities use the chi-square reference distribution. There is no multiplicity correction across these three distinct constructs.

For each significant omnibus result, the three paired comparisons use two-sided exact Wilcoxon signed-rank tests. Zero differences are excluded; ties receive midranks. Exact probabilities are calculated from the conditional sign distribution of the observed nonzero ranks. Holm correction is applied separately within each outcome's three contrasts. Matched-pairs rank-biserial correlations describe paired effects, and Kendall's W describes omnibus effects.

The sole SUS comparison is a paired t-test of AR against Voice, with 20 pairs. A paired-t confidence interval describes its mean difference. Questionnaire bootstrap intervals use 10,000 participant resamples and deterministic seeds. Intervals are unadjusted. No equivalence margin is specified, and no equivalence conclusion is drawn.

The overall TiA analysis is available on both 1–5 and 0–100 scales. The affine transformation preserves rank tests, standardized effects, and reliability. It multiplies mean differences and their intervals by 25.

## Exploratory questionnaire analyses

The six NASA-TLX dimensions and six TiA subscales form separate six-test families, each adjusted with Benjamini–Hochberg. Cronbach's alpha is computed on consistently oriented items. Exact conditional Friedman probabilities and paired sign tests provide sensitivity checks. `audit_corrected_study.py` independently enumerates signed-rank distributions and checks its Friedman implementation against a small exhaustive example.

## Behavioral analyses

The three video-derived measures use within-participant Friedman tests. The output includes chi-square probabilities and 99,999 within-participant condition-label permutations. Holm correction is applied across the three behavioral omnibus permutation probabilities. Exact paired signed-rank tests use a single Holm family containing all nine behavioral contrasts. Within-measure Holm values are retained as supplemental columns and are not the nine-contrast primary correction.

The original behavioral bootstrap uses 20,000 participant resamples for mean-difference intervals. Its random generator starts at seed 20260909. Mixed models use participant random intercepts; additional models examine recorded braking distance and condition-order sensitivity. Distance associations are observational and do not establish causation.

The chronological rank inferred from relative video times is a conditional sensitivity variable. It assumes aligned time annotations within each participant and is not an independently recovered randomization record. No calendar dates or absolute clock origins are included.

Additional sensitivity outputs include participant-fixed-effect models, participant bootstrap and leave-one-out checks, tolerance bands around zero initiation time, and a zero-looking-as-missing analysis. Timebase compatibility checks identify final-field values outside candidate frame-index ranges. The maximum observed final field is 94; interpreting all entries as 25-, 30-, or 60-fps indices is therefore invalid. No alternative frame rate is imposed.

## Distance comparison

The manuscript's requested-distance panel compares the recorded No AR and AR braking-onset fields with the Voice participant request-distance field. These fields represent different events. The panel is retained with explicit field definitions, alongside a separate paired Voice request-versus-braking analysis. The cross-condition comparison must not be interpreted as a comparison of the same participant behavior in all three conditions.

## Post-study questionnaire

The five-point headset-disturbance item is summarized descriptively. Open-ended answers remain in their original English or Portuguese. An explicit evidence index links the narrative categories to full source responses; category counts are descriptive and do not constitute an inferential thematic analysis.

## Reproducibility

`requirements.txt` records the dependency versions used for the delivered numerical outputs. `analysis/run_all.py` runs the entire sequence locally. Inputs are read-only, and no network service is used by the analysis. Re-running a stage replaces its generated outputs. The numerical verification script checks source coverage, score formulas, all timing intervals, and the study's expected primary results.
