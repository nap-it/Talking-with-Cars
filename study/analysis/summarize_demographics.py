"""Recompute demographic, ATI, and headset-disturbance summaries."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from generate_study_results import cronbach_alpha

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / "generated/demographics_interview"
    out.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(ROOT / "data/source/demographics.csv")
    columns = list(data.columns)
    first = columns.index("I like to occupy myself in greater detail with technical systems.")
    items = columns[first:first + 9]
    levels = ["Completely Disagree", "Largely Disagree", "Slightly Disagree", "Slightly Agree", "Largely Agree", "Completely Agree"]
    mapping = {value.casefold(): i + 1 for i, value in enumerate(levels)}
    responses = data[items].apply(lambda column: column.str.strip().str.casefold().map(mapping))
    assert responses.notna().all().all()
    scored = responses.to_numpy(float)
    scored[:, [2, 5, 7]] = 7 - scored[:, [2, 5, 7]]
    scores = scored.mean(axis=1)
    assert np.allclose(scores, data["Individual ATI  Score"])
    rows = []
    for index, participant in data.iterrows():
        for i, item in enumerate(items):
            rows.append(dict(participant_id=int(participant["Subject Nr"]), participant_code=participant.Code,
                             item_number=i + 1, item=item, response=participant[item],
                             response_1_to_6=int(responses.iloc[index, i]), reverse_scored=i in [2, 5, 7],
                             scored_item_1_to_6=scored[index, i]))
    pd.DataFrame(rows).to_csv(out / "ati_items_long.csv", index=False)
    pd.DataFrame({"participant_id": data["Subject Nr"], "participant_code": data.Code,
                  "ati_1_to_6": scores}).to_csv(out / "ati_scores.csv", index=False)
    age = data["What is your age?"]
    familiarity = data["How would you rate your familiarity with Virtual Reality (VR) and Augmented Reality (AR) technology?"]
    result = dict(n=len(data), age=dict(mean=float(age.mean()), sd=float(age.std()), minimum=int(age.min()), maximum=int(age.max())),
                  ati=dict(range=[1, 6], mean=float(scores.mean()), sd=float(scores.std(ddof=1)), alpha=cronbach_alpha(scored)),
                  familiarity=dict(mean=float(familiarity.mean()), sd=float(familiarity.std())))
    for label, field in [("gender", "Which gender do you identify with?"), ("profession", "What is your profession?"),
                         ("prescription_glasses", "Do you wear prescription glasses?"),
                         ("previous_study", "Have you participated in our last user study?"),
                         ("vr_ar_frequency", "How often have you used Virtual Reality (VR) and Augmented Reality (AR) technologies?")]:
        result[label] = data[field].value_counts().to_dict()
    interview = pd.read_csv(ROOT / "data/source/interview.csv")
    disturbance = interview.headset_disturbance
    quantiles = disturbance.quantile([.25, .5, .75])
    result["headset_disturbance"] = dict(n=len(disturbance), q25=float(quantiles.iloc[0]), median=float(quantiles.iloc[1]),
                                         q75=float(quantiles.iloc[2]), counts={str(i): int((disturbance == i).sum()) for i in range(1, 6)})
    (out / "summary.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pd.DataFrame([dict(response=i, participants=int((disturbance == i).sum())) for i in range(1, 6)]).to_csv(out / "headset_disturbance.csv", index=False)
    evidence = pd.read_csv(ROOT / "data/annotations/interview_evidence.csv")
    assert not evidence.duplicated(["participant_code", "category"]).any()
    for row in evidence.itertuples():
        original = interview.loc[interview.participant_code == row.participant_code, row.question].iloc[0]
        assert row.evidence == original
    counts = evidence.groupby("category").participant_code.nunique().rename("participants").reset_index()
    counts.to_csv(out / "interview_category_counts.csv", index=False)
    print("Recomputed ATI, demographics, headset disturbance, and response-linked interview counts.")


if __name__ == "__main__":
    main()
