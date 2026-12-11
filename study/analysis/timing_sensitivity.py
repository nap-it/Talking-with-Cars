"""Assess timebase and zero-looking sensitivity without choosing a camera FPS."""
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

from analyze_behavioral_metrics import OUT, ROOT, CONDS, METRICS, build, exact_signed


def main():
    rows, pairs = [], []
    events = pd.read_csv(ROOT / "data/source/video_events.csv")
    fractions = events[[name for name in events if name.endswith("_fraction_field")]].to_numpy().ravel()
    fractions = fractions[np.isfinite(fractions)]
    compatibility = [dict(candidate_divisor=divisor, nonmissing_fields=len(fractions),
                          fields_out_of_range=int((fractions >= divisor).sum()),
                          all_fields_in_range=bool((fractions < divisor).all()))
                     for divisor in [25, 30, 60, 100]]
    pd.DataFrame(compatibility).to_csv(OUT / "timebase_compatibility.csv", index=False)
    # Values reaching 94 rule out treating every field as a 25/30/60-fps index.
    # Do not coerce those entries or fabricate replacement frames.
    for label, divisor, zero_missing in [("source_divisor_100", 100, False),
                                         ("zero_looking_as_missing", 100, True)]:
        data = build(base=divisor, zero_missing=zero_missing)
        for metric in METRICS:
            wide = data.pivot(index="id", columns="condition", values=metric)[CONDS]
            complete = wide.dropna()
            q, p = stats.friedmanchisquare(*complete.to_numpy().T)
            rows.append(dict(sensitivity=label, metric=metric, n=len(complete), Q=float(q), p_chi_square=float(p)))
            for a, b in [("AR", "No AR"), ("Voice", "No AR"), ("Voice", "AR")]:
                matched = wide[[a, b]].dropna()
                d = (matched[a] - matched[b]).to_numpy()
                w, p, r = exact_signed(d)
                pairs.append(dict(sensitivity=label, metric=metric, contrast=a + " minus " + b,
                                  n=len(d), mean_difference=float(np.mean(d)), W=w, p=p, rank_biserial=r))
    pd.DataFrame(rows).to_csv(OUT / "timing_sensitivity_omnibus.csv", index=False)
    result = pd.DataFrame(pairs)
    result["p_holm_9"] = result.groupby("sensitivity").p.transform(lambda p: multipletests(p, method="holm")[1])
    result.to_csv(OUT / "timing_sensitivity_pairs.csv", index=False)
    print("Wrote timebase and zero-looking sensitivity tables.")


if __name__ == "__main__":
    main()
