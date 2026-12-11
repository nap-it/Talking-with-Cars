# Data dictionary

## Conventions

All CSV files are UTF-8, comma-separated, with a header row and a decimal point. Quoted multiline cells are valid CSV, especially in the interview file. Empty values are missing or not administered, never implicit zeros. Preserve participant codes as strings.

`Subject Nr` in source questionnaire files and `participant_id` in analysis files are the same numeric subject key. `Code` and `participant_code` are the same pseudonymous fruit/vegetable key. The behavioral analysis retains the shorter names `id` and `code`. Each participant occurs exactly once per condition. Conditions are `No AR`, `AR`, and `Voice`; the timing source's `Baseline` label is normalized to `No AR`.

## Source questionnaire files

| File | Rows | Record |
| --- | --- | --- |
| `data/source/demographics.csv` | 20 | Pre-study participant |
| `data/source/no_ar.csv` | 20 | No AR post-condition response and observations |
| `data/source/ar.csv` | 20 | AR post-condition response and observations |
| `data/source/voice.csv` | 20 | Voice post-condition response and observations |

The question text is the column name. `variables.csv` provides a field-by-field index with units and roles; `data/source/column_provenance.json` supplies original worksheet columns and row ranges. Questionnaire wording and response options are given in `materials/questionnaires.md`.

| Field or group | Encoding and meaning |
| --- | --- |
| `Subject Nr`, `Code` | Participant keys |
| Age | Integer years |
| Gender, profession | Recorded text; original wording retained |
| Prescription glasses, previous study | Yes/No |
| Nine ATI statements | Six-level agreement text; reverse items 3, 6, 8 |
| VR/AR familiarity | Integer 1–5 |
| VR/AR use frequency | Recorded category text |
| `Sum ATI  Score`, `Individual ATI  Score` | Cached participant ATI sum and mean, retained for comparison |
| Six NASA-TLX questions | Integer response position 1–21 |
| `Individual NASA-TLX Score (%)` | Cached source composite with the documented +5 offset; not the analysis score |
| Perceived safety question | Numeric 0–100 |
| Ten SUS statements | Integer 1–5; AR/Voice only |
| `Individual SUS Score` | Cached 0–100 participant score |
| Nineteen TiA statements | Five-level agreement text, with “No response” available |
| Named TiA subscale means | Cached scored means on 1–5 |
| `Overall TiA (mean; use with caution)` | Cached 19-item mean on 1–5 |
| AV distance when started braking | Recorded braking-onset distance, metres |
| AV distance when commanded to stop | Participant request distance, metres; Voice only |
| Legacy crossing-before-stop field | Yes/No observer field in No AR/AR, retained separately from later video measures |
| Number of looks | Empty in all 60 condition records; not scored as zero |

## Post-study responses

`data/source/interview.csv` has 20 rows. `interview_questions.json` maps each response column to the exact exported prompt.

| Field | Meaning |
| --- | --- |
| `participant_id`, `participant_code` | Participant keys |
| `control` | Perceived control when using voice |
| `view_of_avs` | Influence of control on views of AVs |
| `wake_words` | Views and suggestions about activation words |
| `crossed_before_stop` | Retrospective answer about early crossing and reasons |
| `headset_disturbance` | Integer agreement rating 1–5 |

## Video-event inputs

`data/source/video_events.csv` has 60 rows, one per participant and condition. Six events are stored: `gaze_start`, `gaze_end`, `vehicle_standstill`, `first_foot_lift`, `crossing_start`, and `crossing_end`.

For each event, `_relative_whole_seconds` is its whole-second component after subtracting the earliest whole-second event for that participant. `_fraction_field` is the unchanged final timestamp component. The primary analysis uses `whole_seconds + fraction_field / 100`, reproducing the original spreadsheet arithmetic. Relative origins are participant-specific and cannot be compared across participants. These are not verified camera-frame indices. Original time-of-day values and dates are absent.

| Field | Meaning |
| --- | --- |
| `participant_id`, `participant_code`, `condition` | Trial keys |
| `zero_looking_interval` | 1 for the zero-looking Peas/AR record, otherwise 0 |
| Six pairs of event components | Relative event coordinates; blank gaze endpoints when the zero flag is 1 |
| `source_looking_seconds` | Cached original interval, seconds |
| `source_initiation_seconds` | Cached first-foot-lift minus standstill interval, seconds; can be negative |
| `source_crossing_seconds` | Cached crossing duration, seconds |

The three `source_` durations are retained only for independent reconciliation. Analysis intervals are recomputed from event components. Both stored crossing-start events are retained and their agreement is checked.

## Generated data

| File | Principal fields |
| --- | --- |
| `generated/study_results/intermediate/study_long.csv` | One row per participant/condition; `nasa_tlx` and `sus` are 0–100, `perceived_safety` is 0–100, `tia` is 1–5; source composite columns are explicitly distinguished |
| `generated/study_results/intermediate/tlx_items_long.csv` | 360 rows: raw slider positions and 0–100 dimension scores |
| `generated/study_results/intermediate/sus_items_long.csv` | 400 rows: responses, reverse flags, reliability items, and 0–4 contributions |
| `generated/study_results/intermediate/tia_items_long.csv` | 1,140 rows: labels, numeric responses, reverse flags, and scored 1–5 items |
| `generated/statistical_review/tia_subscales_long.csv` | 360 participant/condition/subscale rows; `score` uses 1–5 |
| `generated/manuscript_tables/study_scores.csv` | Same participant/condition outcomes with both `tia_1_to_5` and `tia_0_to_100` |
| `generated/demographics_interview/ati_items_long.csv` | 180 ATI item responses with reversals |
| `generated/demographics_interview/ati_scores.csv` | 20 ATI means on 1–6 |
| `generated/behavioral_analysis/behavioral_long.csv` | `gaze`, `initiation`, `crossing` in seconds; `distance`, `request`, `gap` in metres |

In `behavioral_long.csv`, event columns `gaze_start`, `gaze_end`, `stop`, `start`, `cross_start`, and `end` use relative integer ticks at the selected divisor (100 in the primary output). `inferred_position` is within-participant chronological rank, used only for conditional order sensitivity. `old_early` is the legacy observation field. `distance_within` is the distance minus that participant's mean distance; `distance_between` is the participant's mean distance.

Other behavioral fields are differences or overlaps in seconds: `stop_from_gaze`, `gaze_end_from_stop`, `gaze_end_from_start`, `post_start_gaze_overlap`, and `pre_start_gaze_overlap`. They are supplemental derived timing variables, not separately annotated outcomes.

## Statistical output conventions

`n` is the number of nonmissing participants or complete pairs for that row. SD uses the sample denominator (n−1). Quartiles use linear interpolation. Pairwise signs follow the explicitly named contrast. `p` is unadjusted unless a name specifies an adjustment; `p_holm_9` covers all nine behavioral contrasts. `p_asymptotic` / `p_chi_square` and `p_permutation` / `p_exact_permutation` refer to different reference distributions. Confidence intervals are unadjusted unless stated otherwise.

The study-level output retains missing questionnaire order/date fields as blank. Behavioral time-derived order is deliberately kept separate from those unavailable assignment fields.
