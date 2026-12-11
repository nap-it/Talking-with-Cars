"""Recompute only TiA (0-100) and the requested three-condition distance contrast.

Run: python analysis/reanalyse.py
Reads the supplied CSV response snapshots; no source data are modified.
Only aggregate results and figures are exported; no participant records are saved.
"""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

CONDITIONS = ["No AR", "AR", "Voice"]
COLORS = ["#0072B2", "#009E73", "#E69F00"]
MARKERS = ["o", "s", "^"]
BLUE = "#0000FF"
ITEMS = [
    "The system is capable of interpreting situations correctly.",
    "The system state was always clear to me.", "I already know similar systems.",
    "The developers are trustworthy.", "One should be careful with unfamiliar automated systems.",
    "The system works reliably.", "The system reacts unpredictably.",
    "The developers take my well-being seriously.", "I trust the system.",
    "A system malfunction is likely.", "I was able to understand why things happened.",
    "I rather trust a system than mistrust it.",
    "The system is capable of taking over complicated tasks.", "I can rely on the system.",
    "The system might make sporadic errors.",
    "It is difficult to identify what the system will do next.",
    "I have already used similar systems.", "Automated systems generally work well.",
    "I am confident about the system's capabilities.",
]
RESPONSES = {"Strongly disagree": 1, "Rather disagree": 2,
             "Neither disagree nor agree": 3, "Rather agree": 4, "Strongly agree": 5}
REVERSE = [5, 7, 10, 15, 16]
SUBSCALES = {"Reliability/Competence": [1, 6, 10, 13, 15, 19],
             "Understanding/Predictability": [2, 7, 11, 16], "Familiarity": [3, 17],
             "Intention of Developers": [4, 8], "Propensity to Trust": [5, 12, 18],
             "Trust in Automation": [9, 14]}
BRAKE = "AV Distance to Pedestrian when started braking"
REQUEST = "AV Distance to Pedestrian when they command stop"


def adjust(p, method="holm"):
    p = np.asarray(p)
    order = np.argsort(p)
    ranked = p[order]
    if method == "holm":
        corrected = np.maximum.accumulate(ranked * np.arange(len(p), 0, -1))
    else:
        corrected = np.minimum.accumulate((ranked * len(p) / np.arange(1, len(p)+1))[::-1])[::-1]
    result = np.empty(len(p))
    result[order] = np.minimum(corrected, 1)
    return result


def signed_rank(d):
    d = np.round(d, 12)
    d = d[d != 0]
    ranks = stats.rankdata(abs(d))
    plus, minus = ranks[d > 0].sum(), ranks[d < 0].sum()
    scaled = np.rint(2*ranks).astype(int)
    distribution = np.array([1], dtype=np.int64)
    for rank in scaled:
        distribution = np.pad(distribution, (0, rank)) + np.pad(distribution, (rank, 0))
    support = np.arange(len(distribution))
    observed = min(plus, minus)
    p = distribution[np.minimum(support, scaled.sum()-support) <= 2*observed].sum()/2**len(d)
    return {"W": float(observed), "p": float(p), "rrb": float((plus-minus)/(plus+minus)), "nonzero_n": len(d)}


def bootstrap(d, label):
    seed = int.from_bytes(hashlib.sha256(f"2027:{label}".encode()).digest()[:8], "little")
    samples = np.round(d[np.random.default_rng(seed).integers(0, len(d), (10000, len(d)))], 12)
    ranks = stats.rankdata(abs(samples), axis=1)
    ranks -= (samples == 0).sum(axis=1)[:, None]
    ranks[samples == 0] = 0
    den = ranks.sum(axis=1)
    effects = np.divide((ranks*np.sign(samples)).sum(axis=1), den,
                        out=np.zeros(len(samples)), where=den != 0)
    return {"mean_ci": np.round(np.quantile(samples.mean(axis=1), [.025, .975]), 12).tolist(),
            "rrb_ci": np.quantile(effects, [.025, .975]).tolist()}


def descriptive(x):
    return {"n": len(x), "mean": float(np.mean(x)), "sd": float(np.std(x, ddof=1)),
            "median": float(np.median(x)), "iqr": float(np.diff(np.quantile(x, [.25, .75]))[0])}


def analyse(wide, label, pairs=True):
    q, p = stats.friedmanchisquare(*np.round(wide.T, 12))
    result = {"Q": float(q), "p": float(p), "kendall_W": float(q/(len(wide)*2)),
              "descriptives": {c: descriptive(wide[:, i]) for i, c in enumerate(CONDITIONS)}}
    if pairs:
        contrasts = []
        for a, b in [(1, 0), (2, 0), (2, 1)]:
            d = wide[:, a]-wide[:, b]
            name = f"{CONDITIONS[a]} minus {CONDITIONS[b]}"
            row = {"contrast": name, "mean_difference": float(d.mean()), **signed_rank(d),
                   **bootstrap(d, f"{label}:{name}")}
            # Independent exhaustive enumeration verifies the exact conditional p.
            nonzero = np.round(d, 12)
            nonzero = nonzero[nonzero != 0]
            ranks = stats.rankdata(abs(nonzero))
            sums = np.array([0.])
            for rank in ranks:
                sums = np.concatenate((sums, sums+rank))
            check = np.mean(np.minimum(sums, ranks.sum()-sums) <= row["W"]+1e-10)
            assert np.isclose(row["p"], check)
            contrasts.append(row)
        for row, corrected in zip(contrasts, adjust([r["p"] for r in contrasts])):
            row["holm_p"] = float(corrected)
        result["contrasts"] = contrasts
    return result


def alpha(items):
    return items.shape[1]/(items.shape[1]-1)*(1-items.var(axis=0, ddof=1).sum()/items.sum(axis=1).var(ddof=1))


def alpha_interval(items, condition):
    rng = np.random.default_rng(2027+CONDITIONS.index(condition))
    samples = items[rng.integers(0, len(items), (10000, len(items)))]
    values = items.shape[1]/(items.shape[1]-1)*(1-samples.var(axis=1, ddof=1).sum(axis=1)/samples.sum(axis=2).var(axis=1, ddof=1))
    return np.quantile(values[np.isfinite(values)], [.025, .975]).tolist()


def figures(tia, distance, results, output):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                         "pdf.fonttype": 42})
    for kind, wide in [("TiA", tia), ("Requested-Distance", distance)]:
        # Match the fixed canvases and margins of the supplied Figure 6 panels.
        fig, ax = plt.subplots(figsize=(2.31, 2.75))
        fig.subplots_adjust(left=.29, right=.97, bottom=.21, top=.86)
        if kind == "TiA":
            boxes = ax.boxplot(wide, positions=[1,2,3], widths=.52, patch_artist=True,
                               showfliers=False, medianprops={"color":"black","linewidth":1.25})
            for patch, color in zip(boxes["boxes"], COLORS):
                patch.set_facecolor(color)
                patch.set_alpha(.26)
            ax.set_ylim(30,100)
            ax.set_yticks(np.arange(30,101,10))
            ax.set_ylabel("Overall TiA score (0-100)", color="black")
            ax.tick_params(axis="y", colors="black")
            p = results["tia"]["contrasts"][1]["holm_p"]
            y, h = 101.8, 1.8
            ax.plot([1,1,3,3], [y,y+h,y+h,y], color="black", lw=.8, clip_on=False)
            ax.text(2,y+h,rf"Holm $p={p:.4f}$",ha="center",va="bottom",fontsize=7.2,color="black")
        else:
            boxes = ax.boxplot(wide, positions=[1,2,3], widths=.52, patch_artist=True,
                               showfliers=False, medianprops={"color":"black","linewidth":1.25})
            for patch, color in zip(boxes["boxes"], COLORS):
                patch.set_facecolor(color)
                patch.set_alpha(.26)
            ax.set_ylim(0,20)
            ax.set_yticks(np.arange(0,21,5))
            ax.set_ylabel("Distance to pedestrian (m)", color="black")
            ax.tick_params(axis="both", colors="black")
            q, p = results["distance"]["Q"], results["distance"]["p"]
            ax.text(.5,1.035,rf"Friedman $p={p:.3f}$",transform=ax.transAxes,
                    ha="center",fontsize=7.2,color="black")
        jitter = np.random.default_rng(2027).uniform(-.10,.10,len(wide))
        for i, (color, marker) in enumerate(zip(COLORS,MARKERS)):
            ax.scatter(i+1+jitter, wide[:,i], s=16, marker=marker, c=color,
                       edgecolor="black",linewidth=.3,alpha=.7,zorder=3)
        ax.set_xticks([1,2,3],CONDITIONS)
        ax.set_xlabel("Mode", color="black")
        ax.grid(axis="y",alpha=.22,linewidth=.5)
        ax.spines[["top","right"]].set_visible(False)
        fig.savefig(output/f"{kind}.pdf")
        fig.savefig(output/f"{kind}.png",dpi=220)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = root / "generated/scaled_tia_distance"
    output.mkdir(parents=True, exist_ok=True)
    (root / "generated/manuscript_figures").mkdir(parents=True, exist_ok=True)
    tia, distance, matrices = [], [], {}
    participant_ids = None
    for condition in CONDITIONS:
        frame = pd.read_csv(root / "data/source" / {"No AR":"no_ar.csv", "AR":"ar.csv", "Voice":"voice.csv"}[condition]).sort_values("Subject Nr")
        ids = frame["Subject Nr"].tolist()
        assert len(set(ids)) == 20
        if participant_ids is None:
            participant_ids = ids
        assert ids == participant_ids
        matrix = frame[ITEMS].apply(lambda col: col.map(RESPONSES)).to_numpy(float)
        assert np.isfinite(matrix).all(), "Missing TiA responses: do not impute."
        matrix[:,np.array(REVERSE)-1] = 6-matrix[:,np.array(REVERSE)-1]
        matrices[condition] = matrix
        tia.append(matrix.mean(axis=1))
        distance.append(pd.to_numeric(frame[REQUEST if condition=="Voice" else BRAKE]).to_numpy())
    raw = np.column_stack(tia)
    scaled = (raw-1)*25
    distance = np.column_stack(distance)
    assert np.isfinite(distance).all() and scaled.min() >= 0 and scaled.max() <= 100
    results = {"tia":analyse(scaled,"tia"), "distance":analyse(distance,"distance")}
    baseline = analyse(raw,"tia")
    assert np.isclose(results["tia"]["Q"],baseline["Q"])
    for before, after in zip(baseline["contrasts"],results["tia"]["contrasts"]):
        for key in ["p","holm_p","W","rrb"]:
            assert np.isclose(before[key],after[key]), key
        assert np.allclose(np.array(before["mean_ci"])*25,after["mean_ci"])
        assert np.allclose(before["rrb_ci"],after["rrb_ci"])
    subscales = {}
    for name, indices in SUBSCALES.items():
        subraw = np.column_stack([matrices[c][:,np.array(indices)-1].mean(axis=1) for c in CONDITIONS])
        subscales[name] = analyse((subraw-1)*25,"subscale",pairs=False)
        assert np.isclose(subscales[name]["Q"],analyse(subraw,"raw",pairs=False)["Q"])
    for row, q in zip(subscales.values(),adjust([r["p"] for r in subscales.values()],"bh")):
        row["bh_q"] = float(q)
    results["subscales"] = subscales
    results["reliability"] = {c:{"alpha":float(alpha(m)),"ci":alpha_interval(m,c)} for c,m in matrices.items()}
    for matrix in matrices.values():
        assert np.isclose(alpha(matrix),alpha((matrix-1)*25))
    results["provenance"] = {"source":"data/source/no_ar.csv, ar.csv, voice.csv",
                             "transform":"25 * (reverse-scored item mean - 1)","n_complete":20,
                             "distance_events":{"No AR":BRAKE,"AR":BRAKE,"Voice":REQUEST},
                             "bootstrap":"10000 participant resamples; seed 2027 keyed by analysis label",
                             "checks":"Scale-invariant tests and reliability; exact signed-rank probabilities independently enumerated"}
    (output/"results.json").write_text(json.dumps(results,indent=2))
    for name in ["tia","distance"]:
        pd.DataFrame(results[name]["contrasts"]).to_csv(output/f"{name}-contrasts.csv",index=False)
    figures(scaled,distance,results,root/"generated/manuscript_figures")
    print(json.dumps(results,indent=2))


if __name__ == "__main__":
    main()
