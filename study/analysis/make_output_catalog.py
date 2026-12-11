"""Create manuscript-scale numeric tables and the study figure catalog."""
import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / "generated/manuscript_tables"
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "generated/study_results/results_manifest.json").read_text())
    scaled = json.loads((ROOT / "generated/scaled_tia_distance/results.json").read_text())
    rows = []
    for name, result in manifest["primary_outcomes"].items():
        for condition, desc in result["descriptives"].items():
            d = dict(desc)
            if name == "Trust in Automation":
                d = scaled["tia"]["descriptives"][condition]
            rows.append(dict(outcome="Overall TiA" if name == "Trust in Automation" else name,
                             condition=condition, scale="0–100", n=d["n"], mean=d["mean"], sd=d["sd"],
                             median=d["median"], iqr=d["iqr"], p=result["omnibus"]["p"],
                             test="Friedman", statistic=result["omnibus"]["chi_square"]))
    for condition, d in manifest["sus"]["descriptives"].items():
        rows.append(dict(outcome="SUS", condition=condition, scale="0–100", n=d["n"],
                         mean=d["mean"], sd=d["sd"], median=d["median"], iqr=d["iqr"],
                         p=manifest["sus"]["p"], test="Paired t", statistic=manifest["sus"]["statistic"]))
    pd.DataFrame(rows).to_csv(out / "primary_outcomes.csv", index=False)
    data = pd.read_csv(ROOT / "generated/study_results/intermediate/study_long.csv")
    data["tia_0_to_100"] = 25 * (data.tia - 1)
    data = data.rename(columns={"tia": "tia_1_to_5"})
    data.to_csv(out / "study_scores.csv", index=False)
    contrasts = []
    for name, result in manifest["primary_outcomes"].items():
        for i, pair in enumerate(result["pairwise"]):
            mean, ci, effect_ci = pair["mean_difference"], pair["bootstrap"]["mean_difference_ci"], pair["bootstrap"]["rank_biserial_ci"]
            if name == "Trust in Automation":
                current = scaled["tia"]["contrasts"][i]
                mean, ci, effect_ci = current["mean_difference"], current["mean_ci"], current["rrb_ci"]
            contrasts.append(dict(outcome="Overall TiA" if name == "Trust in Automation" else name,
                                  contrast=pair["a"] + " minus " + pair["b"], n=pair["n"],
                                  mean_difference=mean, ci_low=ci[0], ci_high=ci[1], test="Exact Wilcoxon",
                                  statistic=pair["statistic"], raw_p=pair["p"], holm_p=pair["holm_p"],
                                  effect_name="rank_biserial", effect=pair["rank_biserial"],
                                  effect_ci_low=effect_ci[0], effect_ci_high=effect_ci[1]))
    s = manifest["sus"]
    contrasts.append(dict(outcome="SUS", contrast="AR minus Voice", n=s["n"], mean_difference=s["mean_difference"],
                          ci_low=s["mean_difference_ci"][0], ci_high=s["mean_difference_ci"][1], test="Paired t",
                          statistic=s["statistic"], raw_p=s["p"], holm_p=None, effect_name="Cohen dz",
                          effect=s["effect_size"], effect_ci_low=s["effect_ci"][0], effect_ci_high=s["effect_ci"][1]))
    pd.DataFrame(contrasts).to_csv(out / "primary_contrasts.csv", index=False)
    subscales = []
    for name, result in scaled["subscales"].items():
        for condition, d in result["descriptives"].items():
            subscales.append(dict(subscale=name, condition=condition, **d, Q=result["Q"], p=result["p"],
                                  q_BH=result["bh_q"], kendall_W=result["kendall_W"], scale="0–100"))
    pd.DataFrame(subscales).to_csv(out / "tia_subscales.csv", index=False)
    reliability = []
    for row in manifest["scale_reliability"]["rows"]:
        ci = row["reliability_ci"]
        if row["measure"] == "Trust in Automation":
            ci = scaled["reliability"][row["condition"]]["ci"]
        reliability.append(dict(measure=row["measure"], condition=row["condition"], n=row["n_participants"],
                                items=row["number_of_items"], alpha=row["reliability"], ci_low=ci[0], ci_high=ci[1]))
    pd.DataFrame(reliability).to_csv(out / "reliability.csv", index=False)
    figs = ROOT / "generated/manuscript_figures"
    aliases = {"NASA-TLX": "figure5a-workload", "Perceived-Safety": "figure5b-perceived-safety",
               "SUS": "sus-usability-panel", "Request-Braking-Order": "figure7a-request-braking-order",
               "Request-Braking-Gap": "figure7b-request-braking-gap"}
    for dest, source in aliases.items():
        for extension in ["pdf", "png"]:
            shutil.copyfile(figs / f"{source}.{extension}", figs / f"{dest}.{extension}")
    captions = {
        "NASA-TLX": "Raw NASA-TLX workload scores for 20 participants per condition, on 0–100. Boxes show quartiles and medians; points show participants. AR versus No AR is the supported Holm-adjusted contrast.",
        "Perceived-Safety": "Perceived safety ratings for 20 participants per condition, on 0–100. Voice versus No AR is the supported Holm-adjusted contrast.",
        "TiA": "Overall reverse-scored 19-item TiA mean transformed to 0–100, with 20 participants per condition. Voice versus No AR is the supported Holm-adjusted contrast.",
        "SUS": "SUS usability scores in AR and Voice, with 20 paired participants. No AR was not administered. The paired t-test does not establish a difference.",
        "Requested-Distance": "Distances in metres. No AR and AR use the recorded braking-onset event; Voice uses the participant's request event. These are different event definitions. The Friedman test gives p approximately 0.069.",
        "Request-Braking-Order": "Paired Voice request and braking-onset distances. Each line joins two events from the same participant. All 20 request distances exceed braking-onset distances.",
        "Request-Braking-Gap": "Voice request-minus-braking distances in metres. This is a spatial difference, not a latency estimate.",
        "Behavioral-Gaze": "Head-orientation-based looking intervals in seconds. Peas in AR has an observed zero interval. The bracket uses Holm adjustment across all nine behavioral contrasts.",
        "Behavioral-Initiation": "First-foot-lift time minus vehicle-standstill time, in seconds. The dashed line is zero; negative values indicate crossing initiation before standstill.",
        "Behavioral-Crossing": "Crossing duration in seconds, from first foot lift to the last foot passing the opposite curb.",
    }
    pd.DataFrame([dict(output_stem=f"generated/manuscript_figures/{name}", description=caption) for name, caption in captions.items()]).to_csv(out / "figure_descriptions.csv", index=False)
    # Plain-text companion to the graphical results; usable by screen readers.
    lines = ["# Study figure descriptions", "", "The graph-generation scripts are supplied in analysis/. This release contains numerical tables and figure descriptions, without rendered PDF or PNG files. Run the scripts to generate the plots locally.", ""]
    for name, caption in captions.items():
        lines += ["## " + name, "", caption, ""]
    (ROOT / "generated/figures.md").write_text("\n".join(lines), encoding="utf-8")
    print("Created manuscript-scale numeric tables, figure aliases, and text descriptions.")


if __name__ == "__main__":
    main()
