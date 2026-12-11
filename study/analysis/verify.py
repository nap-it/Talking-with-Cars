"""Verify source coverage, reconstructed scores, timing, and study results."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import generate_study_results as core

ROOT = Path(__file__).resolve().parents[1]


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    source = ROOT / "data/source"
    demo = pd.read_csv(source / "demographics.csv")
    ids = set(demo["Subject Nr"])
    codes = dict(zip(demo["Subject Nr"], demo.Code))
    check(len(ids) == 20 and len(set(codes.values())) == 20, "Participant keys")
    scored = pd.read_csv(ROOT / "generated/study_results/intermediate/study_long.csv")
    check(len(scored) == 60 and not scored.duplicated(["participant_id", "condition"]).any(), "Condition coverage")
    item_checks = 0
    for condition, filename in [("No AR", "no_ar.csv"), ("AR", "ar.csv"), ("Voice", "voice.csv")]:
        raw = pd.read_csv(source / filename).sort_values("Subject Nr")
        actual = scored.loc[scored.condition == condition].sort_values("participant_id")
        check(set(raw["Subject Nr"]) == ids, "Source participant coverage")
        check(all(codes[int(r["Subject Nr"])] == r["Code"] for _, r in raw.iterrows()), "Source code join")
        tlx = raw[list(core.TLX_ITEMS.values())].to_numpy(float)
        check(np.isfinite(tlx).all() and ((tlx >= 1) & (tlx <= 21)).all(), "TLX ranges")
        expected = (tlx.sum(axis=1) - 6) * (5 / 6)
        np.testing.assert_allclose(expected, actual.nasa_tlx, atol=1e-12)
        np.testing.assert_allclose(raw["Individual NASA-TLX Score (%)"] - expected, 5, atol=1e-12)
        trust = raw[core.TIA_ITEMS].apply(lambda s: s.map(core.TIA_RESPONSE_MAP)).to_numpy(float)
        check(np.isfinite(trust).all(), "Complete TiA responses")
        trust[:, np.array([5, 7, 10, 15, 16]) - 1] = 6 - trust[:, np.array([5, 7, 10, 15, 16]) - 1]
        np.testing.assert_allclose(trust.sum(axis=1) / 19, actual.tia, atol=1e-12)
        np.testing.assert_allclose(raw["How safe did you feel during this task?"], actual.perceived_safety)
        item_checks += tlx.size + trust.size
        if condition != "No AR":
            usability = raw[core.SUS_ITEMS].to_numpy(float)
            expected_sus = 2.5 * ((usability[:, ::2] - 1).sum(axis=1) + (5 - usability[:, 1::2]).sum(axis=1))
            np.testing.assert_allclose(expected_sus, actual.sus, atol=1e-12)
            item_checks += usability.size
        else:
            check(actual.sus.isna().all(), "No AR SUS missing by design")
    check(item_checks == 1900, "Item count")
    expected_counts = {"tlx_items_long.csv": 360, "sus_items_long.csv": 400, "tia_items_long.csv": 1140}
    for filename, n in expected_counts.items():
        check(len(pd.read_csv(ROOT / "generated/study_results/intermediate" / filename)) == n, filename)
    table = pd.read_csv(ROOT / "generated/manuscript_tables/primary_outcomes.csv")
    expected_means = {
        "Raw NASA-TLX": [17.4583333333333, 9.4583333333333, 12.8333333333333],
        "Perceived safety": [71.95, 80.95, 85.95],
        "Overall TiA": [62.6973684210526, 63.8157894736842, 68.1578947368421],
    }
    expected_p = {"Raw NASA-TLX": .000998665261448142, "Perceived safety": .023432690810167422, "Overall TiA": .013648609276341827}
    for outcome, values in expected_means.items():
        subset = table[table.outcome == outcome].set_index("condition").loc[core.CONDITIONS]
        np.testing.assert_allclose(subset["mean"], values, atol=1e-10)
        np.testing.assert_allclose(subset.p, expected_p[outcome], atol=1e-12)
    np.testing.assert_allclose(table.loc[table.outcome == "SUS", "mean"], [78.375, 77.0])
    np.testing.assert_allclose(table.loc[table.outcome == "SUS", "p"], .549106409722006)
    # Affine TiA scoring must not change any participant's condition ordering.
    manuscript = pd.read_csv(ROOT / "generated/manuscript_tables/study_scores.csv")
    np.testing.assert_allclose(manuscript.tia_0_to_100, 25 * (manuscript.tia_1_to_5 - 1))
    for frame in [scored, manuscript]:
        check(len(frame) == 60, "Score table coverage")
    events = pd.read_csv(source / "video_events.csv")
    behavioral = pd.read_csv(ROOT / "generated/behavioral_analysis/behavioral_long.csv")
    check(len(events) == len(behavioral) == 60, "Video coverage")
    joined = events.merge(behavioral, left_on=["participant_id", "condition"], right_on=["id", "condition"], validate="one_to_one")
    for metric, original in [("gaze", "source_looking_seconds"), ("initiation", "source_initiation_seconds"), ("crossing", "source_crossing_seconds")]:
        np.testing.assert_allclose(joined[metric], joined[original], atol=1e-6, rtol=0)
    np.testing.assert_array_equal(events.first_foot_lift_relative_whole_seconds, events.crossing_start_relative_whole_seconds)
    np.testing.assert_array_equal(events.first_foot_lift_fraction_field, events.crossing_start_fraction_field)
    check(events.zero_looking_interval.sum() == 1, "Zero-looking flag")
    zero = joined[joined.zero_looking_interval == 1].iloc[0]
    check(zero.participant_code == "Peas" and zero.condition == "AR" and zero.gaze == 0, "Zero-looking identity")
    check(pd.isna(zero.gaze_start) and pd.isna(zero.gaze_end), "No fabricated zero-looking event times")
    primary = pd.read_csv(ROOT / "generated/behavioral_analysis/primary_omnibus.csv")
    for metric in ["gaze", "initiation", "crossing"]:
        wide = behavioral.pivot(index="id", columns="condition", values=metric)[core.CONDITIONS]
        q, p = stats.friedmanchisquare(*wide.to_numpy().T)
        row = primary[primary.metric == metric].iloc[0]
        np.testing.assert_allclose([row.Q, row.p_asymptotic], [q, p], atol=1e-12)
    pairs = pd.read_csv(ROOT / "generated/behavioral_analysis/primary_paired_contrasts.csv")
    check(len(pairs) == 9, "Behavioral contrast family")
    np.testing.assert_allclose(pairs.p_holm_9, core.holm_adjust(pairs.p))
    significant = pairs[pairs.p_holm_9 < .05]
    check(len(significant) == 1 and significant.iloc[0].metric == "gaze" and significant.iloc[0].contrast == "Voice minus No AR", "Behavioral primary contrast")
    interview = pd.read_csv(source / "interview.csv")
    check(set(interview.participant_id) == ids and len(interview) == 20, "Interview coverage")
    check(interview[["control", "view_of_avs", "wake_words", "crossed_before_stop"]].notna().all().all(), "All open answers retained")
    np.testing.assert_allclose(interview.headset_disturbance.quantile([.25, .5, .75]), [1, 2, 3])
    demographics = json.loads((ROOT / "generated/demographics_interview/summary.json").read_text())
    np.testing.assert_allclose([demographics["age"]["mean"], demographics["ati"]["mean"], demographics["ati"]["alpha"]],
                               [24.1, 4.144444444444445, .6377800114876506])
    check(len(pd.read_csv(ROOT / "generated/demographics_interview/ati_items_long.csv")) == 180, "ATI items")
    evidence = pd.read_csv(ROOT / "data/annotations/interview_evidence.csv")
    for row in evidence.itertuples():
        check(interview.loc[interview.participant_code == row.participant_code, row.question].iloc[0] == row.evidence,
              "Interview evidence is an unchanged full source answer")
    result = {"participants": 20, "condition_records": 60, "scored_questionnaire_items_checked": 2080,
              "interview_records": 20, "video_trials": 60, "cached_timing_intervals_checked": 180,
              "item_scores_reconstructed": True, "primary_results_verified": True,
              "behavioral_holm_family_verified": True, "interview_evidence_matches_source": True}
    (ROOT / "generated/verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
