#!/usr/bin/env python3
"""Reproduce manuscript checks from the source workbook without changing it.

Run after generate_study_results.py. Writes a separate statistical_review
directory, keeping the manuscript-comparable analysis and sensitivity checks apart.
"""

import hashlib
import itertools
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

import generate_study_results as core

OUT = core.REPOSITORY_ROOT / "generated" / "statistical_review"


def fmt(value, digits=2):
    # Stabilize binary roundoff at exact decimal half-points for display only.
    value = Decimal(str(round(float(value), 12)))
    return str(value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def exact_friedman(matrix):
    """Conditional permutation tail for k=3 via integer rank-sum convolution.

    All six condition-label permutations are equally weighted within each subject,
    including duplicate permutations from ties. Twice the midranks are integers.
    The third rank sum is determined by the first two; this permits an exact
    two-dimensional dynamic program with Python integer multiplicities.
    """
    matrix = np.asarray(matrix, dtype=float)
    assert matrix.shape[1] == 3 and np.isfinite(matrix).all()
    ranks2 = np.rint(2 * stats.rankdata(matrix, axis=1)).astype(int)
    n = len(matrix)
    observed_sums = ranks2.sum(axis=0)
    observed = int(np.square(observed_sums - 4 * n).sum())
    distribution = {(0, 0): 1}
    for row in ranks2:
        increments = Counter(itertools.permutations(row.tolist()))
        updated = Counter()
        for (a, b), weight in distribution.items():
            for (x, y, _), multiplicity in increments.items():
                updated[a + x, b + y] += weight * multiplicity
        distribution = updated
    total = 6 ** n
    assert sum(distribution.values()) == total
    extreme = sum(
        count for (a, b), count in distribution.items()
        if (a - 4*n)**2 + (b - 4*n)**2 + (12*n - a - b - 4*n)**2 >= observed
    )
    result = stats.friedmanchisquare(*matrix.T)
    return {
        "n": n, "Q": float(result.statistic),
        "p_chi_square": float(result.pvalue),
        "p_exact_permutation": extreme / total,
        "kendall_W": float(result.statistic / (2*n)),
        "permutation_count": str(total),
    }


def brute_signed_rank(differences):
    """Independent exhaustive enumeration, rather than core's count DP."""
    d = np.round(np.asarray(differences), 12)
    d = d[d != 0]
    if not len(d):
        return 1.0
    ranks = stats.rankdata(np.abs(d))
    positive = ranks[d > 0].sum()
    observed = abs(positive - ranks.sum()/2)
    sums = np.zeros(1)
    for rank in ranks:
        sums = np.concatenate([sums, sums + rank])
    return float(np.mean(np.abs(sums - ranks.sum()/2) >= observed - 1e-10))


def self_checks():
    # A tied, small case permits independent enumeration of every permutation.
    tiny = np.array([[1, 1, 3], [3, 1, 2], [1, 3, 2]], dtype=float)
    actual = stats.friedmanchisquare(*tiny.T).statistic
    rows = [list(itertools.permutations(row)) for row in tiny]
    statistics = [stats.friedmanchisquare(*np.array(sample).T).statistic
                  for sample in itertools.product(*rows)]
    brute = np.mean(np.asarray(statistics) >= actual - 1e-10)
    assert np.isclose(exact_friedman(tiny)["p_exact_permutation"], brute)
    for d in ([0, 1, -1, 2, 2, -3], [0, 0, 0], [1, 1, 1]):
        assert np.isclose(core.exact_signed_rank(d)["p"], brute_signed_rank(d))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    self_checks()
    _, data, tlx, sus, tia, _ = core.load_and_score_data()
    saved = pd.read_csv(core.INTERMEDIATE_DIR / "study_long.csv")
    for column in ["participant_id", "condition", "tia", "nasa_tlx", "perceived_safety", "sus"]:
        pd.testing.assert_series_equal(data[column], saved[column], check_dtype=False)
    assert len(data) == 60 and data.groupby("condition").tia.count().eq(20).all()
    manifest = json.loads((core.OUTPUT_ROOT / "results_manifest.json").read_text())

    omnibus_rows, pair_rows, diagnostic_rows, qq_series = [], [], [], []
    comparisons = [("AR", "No AR"), ("Voice", "No AR"), ("Voice", "AR")]
    for label, variable in core.PRIMARY_OUTCOMES.items():
        wide = data.pivot(index="participant_id", columns="condition", values=variable)[core.CONDITIONS]
        result = exact_friedman(wide.to_numpy())
        assert np.isclose(result["Q"], manifest["primary_outcomes"][label]["omnibus"]["chi_square"])
        omnibus_rows.append({"family": "Primary", "outcome": label, **result})
        signs = []
        for a, b in comparisons:
            diff = np.round((wide[a] - wide[b]).to_numpy(), 12)
            exact = core.exact_signed_rank(diff)
            assert np.isclose(exact["p"], brute_signed_rank(diff), atol=1e-14, rtol=0)
            sign_p = stats.binomtest(int((diff > 0).sum()), int((diff != 0).sum()), .5).pvalue
            signs.append(sign_p)
            pair_rows.append({"outcome": label, "contrast": f"{a} versus {b}",
                              **exact, "sign_test_p": sign_p,
                              "positive": int((diff > 0).sum()), "negative": int((diff < 0).sum())})
            shapiro = stats.shapiro(diff)
            diagnostic_rows.append({"outcome": label, "contrast": f"{a} minus {b}",
                                    "n": len(diff), "shapiro_W": shapiro.statistic,
                                    "shapiro_p": shapiro.pvalue, "skewness": stats.skew(diff, bias=False)})
            qq_series.append((f"{label}: {a} - {b}", diff))
        for row, adjusted in zip(pair_rows[-3:], core.holm_adjust(signs)):
            row["sign_test_holm_p"] = adjusted

    subscale_rows, subscale_long = [], []
    item_wide = tia.pivot(index=["participant_id", "condition"], columns="item_number", values="scored_item_1_to_5")
    for name, items in core.TIA_SUBSCALES.items():
        scored = item_wide[items].mean(axis=1, skipna=False).rename("score").reset_index()
        scored["subscale"] = name
        subscale_long.append(scored)
        wide = scored.pivot(index="participant_id", columns="condition", values="score")[core.CONDITIONS]
        result = exact_friedman(wide.to_numpy())
        omnibus_rows.append({"family": "TiA subscale", "outcome": name, **result})
        row = {"Subscale": name, **result}
        for condition in core.CONDITIONS:
            desc = core.descriptive(wide[condition])
            row[condition] = f"{fmt(desc['mean'])} ({fmt(desc['sd'])}); {fmt(desc['median'])} [{fmt(desc['iqr'])}]"
        subscale_rows.append(row)
    for row, q in zip(subscale_rows, core.benjamini_hochberg([r["p_chi_square"] for r in subscale_rows])):
        row["q_BH_chi_square"] = q
    for row, q in zip(subscale_rows, core.benjamini_hochberg([r["p_exact_permutation"] for r in subscale_rows])):
        row["q_BH_exact"] = q

    for dimension in core.TLX_ITEMS:
        wide = tlx[tlx.dimension.eq(dimension)].pivot(index="participant_id", columns="condition", values="score_0_to_100")[core.CONDITIONS]
        omnibus_rows.append({"family": "TLX dimension", "outcome": dimension, **exact_friedman(wide.to_numpy())})
    wide_brake = data.pivot(index="participant_id", columns="condition", values="brake_onset_distance")[core.CONDITIONS]
    omnibus_rows.append({"family": "Protocol", "outcome": "Vehicle braking onset", **exact_friedman(wide_brake.to_numpy())})
    omnibus = pd.DataFrame(omnibus_rows)
    for family in ["TiA subscale", "TLX dimension"]:
        ix = omnibus.family.eq(family)
        omnibus.loc[ix, "q_BH_chi_square"] = core.benjamini_hochberg(omnibus.loc[ix, "p_chi_square"])
        omnibus.loc[ix, "q_BH_exact"] = core.benjamini_hochberg(omnibus.loc[ix, "p_exact_permutation"])
    omnibus.to_csv(OUT / "omnibus_exact_sensitivity.csv", index=False)
    pd.DataFrame(pair_rows).to_csv(OUT / "pairwise_independent_verification.csv", index=False)
    pd.DataFrame(subscale_rows).to_csv(OUT / "table_tia_subscales.csv", index=False)
    pd.concat(subscale_long).to_csv(OUT / "tia_subscales_long.csv", index=False)

    # Follow-ups from the exact-permutation exploratory sensitivity family.
    exploratory_pairs = []
    all_subscales = pd.concat(subscale_long)
    for row in omnibus[omnibus.q_BH_exact.lt(.05)].to_dict("records"):
        if row["family"] == "TiA subscale":
            wide = all_subscales[all_subscales.subscale.eq(row["outcome"])].pivot(
                index="participant_id", columns="condition", values="score")
        else:
            wide = tlx[tlx.dimension.eq(row["outcome"])].pivot(
                index="participant_id", columns="condition", values="score_0_to_100")
        followups = []
        for a, b in comparisons:
            diff = np.round((wide[a] - wide[b]).to_numpy(), 12)
            result = core.exact_signed_rank(diff)
            assert np.isclose(result["p"], brute_signed_rank(diff), atol=1e-14, rtol=0)
            followups.append({"family": row["family"], "outcome": row["outcome"],
                              "contrast": f"{a} versus {b}", **result})
        for result, p in zip(followups, core.holm_adjust([r["p"] for r in followups])):
            result["holm_p"] = p
        exploratory_pairs.extend(followups)
    pd.DataFrame(exploratory_pairs).to_csv(OUT / "exploratory_exact_followups.csv", index=False)

    # Table fragment for replacing the manuscript's Table 4, same primary method.
    lines = [r"\begin{tabular}{lccc rrrr}", r"\toprule",
             r"Subscale & No AR & AR & Voice & $Q(2)$ & $p$ & BH $q$ & Kendall's $W$ \\",
             r"\midrule"]
    for row in subscale_rows:
        values = [row["Subscale"], *[row[c] for c in core.CONDITIONS], fmt(row["Q"], 3),
                  fmt(row["p_chi_square"], 4), fmt(row["q_BH_chi_square"], 4), fmt(row["kendall_W"], 3)]
        lines.append(" & ".join(values) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (OUT / "table_tia_subscales.tex").write_text("\n".join(lines) + "\n")

    sus_wide = data.pivot(index="participant_id", columns="condition", values="sus")
    diff = (sus_wide.AR - sus_wide.Voice).to_numpy()
    shapiro = stats.shapiro(diff)
    ttest = stats.ttest_rel(sus_wide.AR, sus_wide.Voice)
    assert np.isclose(ttest.pvalue, manifest["sus"]["p"])
    diagnostic_rows.append({"outcome": "SUS", "contrast": "AR minus Voice", "n": len(diff),
                            "shapiro_W": shapiro.statistic, "shapiro_p": shapiro.pvalue,
                            "skewness": stats.skew(diff, bias=False)})
    qq_series.append(("SUS: AR - Voice", diff))
    pd.DataFrame(diagnostic_rows).to_csv(OUT / "paired_difference_diagnostics.csv", index=False)
    fig, axes = plt.subplots(5, 2, figsize=(11, 17), constrained_layout=True)
    for ax, (title, values) in zip(axes.flat, qq_series):
        stats.probplot(values, dist="norm", plot=ax)
        ax.set_title(title, fontsize=10)
    fig.savefig(OUT / "paired_difference_qq.png", dpi=120)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4), constrained_layout=True)
    ax.hist(diff, bins=np.arange(-32.5, 37.6, 5), edgecolor="white")
    ax.set(xlabel="SUS difference: AR minus Voice", ylabel="Participants", title="Paired SUS differences (n=20)")
    fig.savefig(OUT / "sus_difference_histogram.png", dpi=140)
    plt.close(fig)

    print(omnibus.to_string(index=False))
    print(pd.DataFrame(subscale_rows).to_string(index=False))
    print(pd.DataFrame(diagnostic_rows).to_string(index=False))
    print("All deterministic verification checks passed.")


if __name__ == "__main__":
    main()
