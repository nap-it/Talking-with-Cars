# Scoring procedures

All composites are recomputed from item responses. A missing item makes the corresponding composite missing; no imputation or prorating is applied. The supplied dataset has complete ATI, NASA-TLX, TiA, and administered SUS item sets.

## Affinity for Technology Interaction (ATI)

The nine agreement items use six levels: Completely Disagree = 1, Largely Disagree = 2, Slightly Disagree = 3, Slightly Agree = 4, Largely Agree = 5, Completely Agree = 6. Reverse items 3, 6, and 8 with `7 − response`. The score is the mean of all nine scored items, on a 1–6 scale. This is the scale encoded by the responses and cached participant scores.

## Raw NASA-TLX

For each of the six items, convert the exported slider position with `score = (position − 1) × 5`. Positions 1–21 therefore become 0–100. The raw workload composite is the unweighted mean of the six dimension scores.

The cached source composite uses `mean(position) × 5`, which adds 5 points to every score. It is retained for reconciliation but is not used for inference. Subtracting the uniform offset leaves paired differences unchanged.

The Performance item is scored in the same direction as the other items, treating low values as successful performance and high values as poor performance. Its original endpoint labels are not retained in the workbook, so this directional convention cannot be independently recovered from that file. All other workload dimensions increase with demand, effort, or frustration.

## System Usability Scale (SUS)

Responses are integers 1–5. For odd-numbered items, contribution = `response − 1`; for even-numbered items, contribution = `5 − response`. Multiply the sum of ten contributions by 2.5 to obtain the 0–100 SUS score. For reliability, even items are represented as `6 − response` on the 1–5 scale.

SUS was administered only in AR and Voice. No AR SUS values are absent by design.

## Trust in Automation (TiA)

Map the exported labels to 1–5: Strongly disagree, Rather disagree, Neither disagree nor agree, Rather agree, Strongly agree. “No response” is missing. Reverse items 5, 7, 10, 15, and 16 with `6 − response`.

The overall score is the mean of all 19 scored items. Both representations are supplied:

- Original scale: the 1–5 mean.
- Manuscript scale: `25 × (mean − 1)`, on 0–100.

Subscales use the mean of their own scored items; the same transformation gives their 0–100 representation.

| Subscale | Item numbers |
| --- | --- |
| Reliability/Competence | 1, 6, 10, 13, 15, 19 |
| Understanding/Predictability | 2, 7, 11, 16 |
| Familiarity | 3, 17 |
| Intention of Developers | 4, 8 |
| Propensity to Trust | 5, 12, 18 |
| Trust in Automation | 9, 14 |

The two-item Trust in Automation subscale is distinct from the overall 19-item aggregate. The overall score combines multiple dimensions; it is not a direct measure of behavioral reliance or objective safety. The Voice response for participant code Carrot, item 12, is the recorded neutral response in the supplied current workbook, not an imputed value.

## Single items

Perceived safety is the recorded 0–100 response, with higher values indicating greater perceived safety. Headset disturbance is the recorded 1–5 response, with higher values indicating greater agreement that the headset was disturbing. Neither item is rescaled or combined with another measure.

## Event intervals

For each event, the primary analysis reconstructs `relative_whole_seconds + fraction_field / 100`. This matches all 180 cached duration cells in the timing spreadsheet. The fields retain the original final component separately so another timebase can be examined without reconstructing time of day. A divisor of 100 reproduces the source spreadsheet convention; it is not evidence that the camera recorded at 100 frames per second.

- Looking interval = looking end − looking start.
- Standstill-to-crossing interval = first foot lift − vehicle standstill.
- Crossing duration = crossing end − crossing start.

Peas in AR has the source's zero-looking interval, with both source endpoints encoded as zero. The release stores a zero-interval flag and empty endpoint fields rather than inventing event times. Its looking duration is zero in the primary analysis. A sensitivity analysis treats it as missing.

Request-minus-braking distance is the Voice request distance minus Voice braking-onset distance, in metres. It establishes spatial ordering under an approaching-vehicle interpretation; it does not estimate speech-response latency.
