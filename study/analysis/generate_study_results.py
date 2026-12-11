#!/usr/bin/env python3
"""Reproduce the Talking with Cars within-subject study analysis.

Run from the repository root with:

    python analysis/generate_study_results.py

Raw/source files are read only. All outputs are recreated under
``generated/study_results``.
"""

from __future__ import annotations

import ast
import hashlib
import itertools
import json
import math
import platform
import shutil
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import statsmodels
import statsmodels.formula.api as smf
from PIL import Image
from scipy import stats
from statsmodels.stats.multitest import multipletests


# =============================================================================
# Declared configuration and exact source-column mapping
# =============================================================================

SEED = 2027
BOOTSTRAP_RESAMPLES = 10_000
ALPHA = 0.05
TOST_SESOI = None  # TOST is disabled without a prespecified SESOI.
DETERMINISTIC_PDF_DATE = datetime(2027, 1, 1, tzinfo=timezone.utc)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DATA_DIR = REPOSITORY_ROOT / "data" / "source"
OUTPUT_ROOT = REPOSITORY_ROOT / "generated" / "study_results"
INTERMEDIATE_DIR = OUTPUT_ROOT / "intermediate"

CONDITIONS = ["No AR", "AR", "Voice"]
CONDITION_COLORS = {"No AR": "#0072B2", "AR": "#009E73", "Voice": "#E69F00"}
CONDITION_MARKERS = {"No AR": "o", "AR": "s", "Voice": "^"}

# Questionnaire sheets do not record condition order or event timestamps.
# Behavioral event offsets are analyzed separately; order derived from those
# offsets is used only as a conditional sensitivity analysis.
COLUMN_MAP: Dict[str, Any] = {
    "source_data": "data/source/*.csv",
    "demographics": {
        "sheet": "Demographics",
        "header_row_zero_based": 1,
        "participant_rows": "Excel rows 3:22",
        "participant_id": "Subject Nr",
        "participant_code": "Code",
        "age": "What is your age?",
        "gender": "Which gender do you identify with?",
        "profession": "What is your profession?",
        "glasses": "Do you wear prescription glasses?",
        "testing_date": None,
        "batch": None,
        "condition_sequence": None,
    },
    "condition": {
        "source": "worksheet name",
        "levels": CONDITIONS,
        "header_row_zero_based": 3,
        "participant_rows": "Excel rows 5:24",
        "participant_id": "Subject Nr",
        "participant_code": "Code",
        "trial_position": None,
        "condition_sequence": None,
        "testing_date": None,
        "batch": None,
        "timestamps": None,
    },
    "outcomes": {
        "nasa_tlx_source_composite": "Individual NASA-TLX Score (%)",
        "perceived_safety": "How safe did you feel during this task?",
        "sus_source_composite": "Individual SUS Score",
        "tia_source_composite": "Overall TiA (mean; use with caution)",
    },
    "behaviour": {
        "brake_onset_distance": "AV Distance to Pedestrian when started braking",
        "voice_command_distance": "AV Distance to Pedestrian when they command stop",
        "crossed_before_full_stop": "Did the participant cross before the car stopped?",
        "look_count": "Number of times the user looked before crossing",
        "command_time": None,
        "brake_onset_time": None,
        "distance_units": "metres (study protocol)",
    },
}

TLX_ITEMS: Dict[str, str] = {
    "Mental demand": "How mentally demanding was the task?",
    "Physical demand": "How physically demanding was the task?",
    "Temporal demand": "How hurried or rushed was the pace of the task?",
    "Performance": "How successful were you in accomplishing what you were asked to do?",
    "Effort": "How hard did you have to work to accomplish your level of performance?",
    "Frustration": "How insecure, discouraged, irritated, stressed, and annoyed were you?",
}

SUS_ITEMS: List[str] = [
    "I think that I would like to use this system frequently",
    "I found the system unnecessarily complex",
    "I thought the system was easy to use",
    "I think that I would need the support of a technical person to be able to use this system",
    "I found the various functions in this system were well integrated",
    "I thought there was too much inconsistency in this system",
    "I would imagine that most people would learn to use this system very quickly",
    "I found the system very cumbersome to use",
    "I felt very confident using the system",
    "I needed to learn a lot of things before I could get going with this system",
]

TIA_ITEMS: List[str] = [
    "The system is capable of interpreting situations correctly.",
    "The system state was always clear to me.",
    "I already know similar systems.",
    "The developers are trustworthy.",
    "One should be careful with unfamiliar automated systems.",
    "The system works reliably.",
    "The system reacts unpredictably.",
    "The developers take my well-being seriously.",
    "I trust the system.",
    "A system malfunction is likely.",
    "I was able to understand why things happened.",
    "I rather trust a system than mistrust it.",
    "The system is capable of taking over complicated tasks.",
    "I can rely on the system.",
    "The system might make sporadic errors.",
    "It is difficult to identify what the system will do next.",
    "I have already used similar systems.",
    "Automated systems generally work well.",
    "I am confident about the system's capabilities.",
]
TIA_REVERSE_ITEMS = {5, 7, 10, 15, 16}  # One-based positions, verified from workbook formulas.
TIA_RESPONSE_MAP = {
    "Strongly disagree": 1.0,
    "Rather disagree": 2.0,
    "Neither disagree nor agree": 3.0,
    "Rather agree": 4.0,
    "Strongly agree": 5.0,
    "No response": np.nan,
}
TIA_SUBSCALES = {
    "Reliability/Competence": [1, 6, 10, 13, 15, 19],
    "Understanding/Predictability": [2, 7, 11, 16],
    "Familiarity": [3, 17],
    "Intention of Developers": [4, 8],
    "Propensity to Trust": [5, 12, 18],
    "Trust in Automation": [9, 14],
}

SCORING_DECISIONS = {
    "nasa_tlx": {
        "source_encoding": "Six integer response positions coded 1 through 21",
        "transform": "(response_position - 1) * 5",
        "composite": "Arithmetic mean of six 0-100 dimensions; all six required",
        "performance_direction": (
            "Scored directly, treating low=Perfect and high=Failure (higher means greater workload), "
            "consistent with standard Raw TLX. The original Performance endpoint labels are not retained in the supplied workbook, so "
            "this direction cannot be independently verified from source files."
        ),
        "source_formula_issue": (
            "Workbook uses mean(response_position)*5, producing a uniform +5 offset and a nominal "
            "dimension maximum of 105. Corrected scores are used; paired contrasts are unchanged."
        ),
    },
    "sus": {
        "range": "0-100",
        "rule": "Odd items: response-1; even items: 5-response; sum multiplied by 2.5",
        "missing_policy": "All 10 items required; no imputation",
    },
    "tia": {
        "range": "1-5",
        "reverse_items": sorted(TIA_REVERSE_ITEMS),
        "rule": "Mean of all 19 scored items",
        "missing_policy": "All 19 items required; no prorating or imputation",
    },
    "safety": {"range": "0-100", "rule": "Single administered item"},
}


def keyed_rng(label: str) -> np.random.Generator:
    digest = hashlib.sha256(f"{SEED}:{label}".encode("utf-8")).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "little", signed=False))


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(json_safe(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def prepare_output_directory() -> None:
    if OUTPUT_ROOT.exists():
        shutil.rmtree(OUTPUT_ROOT)
    INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)




def require_columns(frame: pd.DataFrame, expected: Iterable[Optional[str]], context: str, log: List[Dict[str, Any]]) -> None:
    for column in expected:
        if column is None:
            continue
        if column not in frame.columns:
            raise KeyError(f"Required column not found in {context}: {column!r}")
        log.append({"context": context, "selected_column": column, "status": "exact match"})


def numeric_series(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame[column], errors="coerce")


def load_and_score_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, List[Dict[str, Any]]]:
    if not SOURCE_DATA_DIR.is_dir():
        raise FileNotFoundError("Missing data/source directory")

    mapping_log: List[Dict[str, Any]] = []
    demographics = pd.read_csv(SOURCE_DATA_DIR / "demographics.csv", dtype=object)
    require_columns(
        demographics,
        [COLUMN_MAP["demographics"][key] for key in ["participant_id", "participant_code", "age", "gender", "profession", "glasses"]],
        "Demographics",
        mapping_log,
    )
    demographics = demographics.rename(
        columns={
            "Subject Nr": "participant_id",
            "Code": "participant_code",
            "What is your age?": "age",
            "Which gender do you identify with?": "gender",
            "What is your profession?": "profession",
            "Do you wear prescription glasses?": "wears_glasses",
        }
    )[["participant_id", "participant_code", "age", "gender", "profession", "wears_glasses"]]
    demographics["participant_id"] = pd.to_numeric(demographics["participant_id"], errors="raise").astype(int)

    condition_rows: List[Dict[str, Any]] = []
    tlx_item_rows: List[Dict[str, Any]] = []
    sus_item_rows: List[Dict[str, Any]] = []
    tia_item_rows: List[Dict[str, Any]] = []

    common_required = [
        "Subject Nr",
        "Code",
        *TLX_ITEMS.values(),
        COLUMN_MAP["outcomes"]["nasa_tlx_source_composite"],
        COLUMN_MAP["outcomes"]["perceived_safety"],
        COLUMN_MAP["outcomes"]["tia_source_composite"],
        COLUMN_MAP["behaviour"]["brake_onset_distance"],
        COLUMN_MAP["behaviour"]["look_count"],
    ]

    for condition in CONDITIONS:
        frame = pd.read_csv(SOURCE_DATA_DIR / {"No AR": "no_ar.csv", "AR": "ar.csv", "Voice": "voice.csv"}[condition], dtype=object)
        required = list(common_required)
        if condition in {"AR", "Voice"}:
            required += SUS_ITEMS + [COLUMN_MAP["outcomes"]["sus_source_composite"]]
        if condition == "Voice":
            required += [COLUMN_MAP["behaviour"]["voice_command_distance"]]
        else:
            required += [COLUMN_MAP["behaviour"]["crossed_before_full_stop"]]
        required += TIA_ITEMS
        require_columns(frame, required, condition, mapping_log)

        frame = frame[frame["Subject Nr"].notna()].copy()
        if len(frame) != 20:
            raise ValueError(f"Expected 20 participant rows in {condition}; found {len(frame)}")

        for _, source_row in frame.iterrows():
            participant_id = int(pd.to_numeric(source_row["Subject Nr"], errors="raise"))
            participant_code = str(source_row["Code"])

            tlx_positions = []
            for dimension, column in TLX_ITEMS.items():
                position = float(pd.to_numeric(source_row[column], errors="coerce"))
                score = (position - 1.0) * 5.0 if np.isfinite(position) else np.nan
                tlx_positions.append(score)
                tlx_item_rows.append(
                    {
                        "participant_id": participant_id,
                        "participant_code": participant_code,
                        "condition": condition,
                        "dimension": dimension,
                        "source_column": column,
                        "response_position_1_to_21": position,
                        "score_0_to_100": score,
                        "higher_value_indicates": "greater workload" if dimension != "Performance" else "poorer performance / greater workload",
                    }
                )
            tlx_score = float(np.mean(tlx_positions)) if np.all(np.isfinite(tlx_positions)) else np.nan

            sus_score = np.nan
            if condition in {"AR", "Voice"}:
                sus_values = [float(pd.to_numeric(source_row[column], errors="coerce")) for column in SUS_ITEMS]
                sus_contributions = []
                for item_number, (column, value) in enumerate(zip(SUS_ITEMS, sus_values), start=1):
                    contribution = value - 1.0 if item_number % 2 == 1 else 5.0 - value
                    scored_item = value if item_number % 2 == 1 else 6.0 - value
                    sus_contributions.append(contribution)
                    sus_item_rows.append(
                        {
                            "participant_id": participant_id,
                            "participant_code": participant_code,
                            "condition": condition,
                            "item_number": item_number,
                            "item": column,
                            "response_1_to_5": value,
                            "reverse_scored": item_number % 2 == 0,
                            "reliability_item_1_to_5": scored_item,
                            "sus_contribution_0_to_4": contribution,
                        }
                    )
                sus_score = float(sum(sus_contributions) * 2.5) if np.all(np.isfinite(sus_values)) else np.nan

            tia_values = []
            for item_number, column in enumerate(TIA_ITEMS, start=1):
                response = source_row[column]
                if response not in TIA_RESPONSE_MAP:
                    raise ValueError(f"Unexpected TiA response in {condition}, participant {participant_id}, item {item_number}: {response!r}")
                numeric = TIA_RESPONSE_MAP[response]
                scored = 6.0 - numeric if item_number in TIA_REVERSE_ITEMS and np.isfinite(numeric) else numeric
                tia_values.append(scored)
                tia_item_rows.append(
                    {
                        "participant_id": participant_id,
                        "participant_code": participant_code,
                        "condition": condition,
                        "item_number": item_number,
                        "item": column,
                        "response": response,
                        "response_1_to_5": numeric,
                        "reverse_scored": item_number in TIA_REVERSE_ITEMS,
                        "scored_item_1_to_5": scored,
                    }
                )
            # Strict complete-item scoring: no prorating and no imputation.
            tia_score = float(np.mean(tia_values)) if np.all(np.isfinite(tia_values)) else np.nan

            row = {
                "participant_id": participant_id,
                "participant_code": participant_code,
                "condition": condition,
                "trial_position": np.nan,
                "condition_sequence": None,
                "testing_date": None,
                "batch": None,
                "nasa_tlx": tlx_score,
                "nasa_tlx_source_composite": pd.to_numeric(source_row[COLUMN_MAP["outcomes"]["nasa_tlx_source_composite"]], errors="coerce"),
                "perceived_safety": pd.to_numeric(source_row[COLUMN_MAP["outcomes"]["perceived_safety"]], errors="coerce"),
                "tia": tia_score,
                "tia_source_composite": pd.to_numeric(source_row[COLUMN_MAP["outcomes"]["tia_source_composite"]], errors="coerce"),
                "sus": sus_score,
                "sus_source_composite": (
                    pd.to_numeric(source_row[COLUMN_MAP["outcomes"]["sus_source_composite"]], errors="coerce")
                    if condition in {"AR", "Voice"}
                    else np.nan
                ),
                "brake_onset_distance": pd.to_numeric(source_row[COLUMN_MAP["behaviour"]["brake_onset_distance"]], errors="coerce"),
                "command_distance": (
                    pd.to_numeric(source_row[COLUMN_MAP["behaviour"]["voice_command_distance"]], errors="coerce")
                    if condition == "Voice"
                    else np.nan
                ),
                "command_time": np.nan,
                "brake_onset_time": np.nan,
                "look_count": pd.to_numeric(source_row[COLUMN_MAP["behaviour"]["look_count"]], errors="coerce"),
                "crossed_before_full_stop": (
                    source_row[COLUMN_MAP["behaviour"]["crossed_before_full_stop"]]
                    if condition != "Voice"
                    else None
                ),
            }
            condition_rows.append(row)

    long_data = pd.DataFrame(condition_rows).sort_values(["participant_id", "condition"]).reset_index(drop=True)
    long_data["command_minus_brake_distance"] = long_data["command_distance"] - long_data["brake_onset_distance"]
    long_data["brake_minus_command_time"] = long_data["brake_onset_time"] - long_data["command_time"]
    return (
        demographics.sort_values("participant_id").reset_index(drop=True),
        long_data,
        pd.DataFrame(tlx_item_rows),
        pd.DataFrame(sus_item_rows),
        pd.DataFrame(tia_item_rows),
        mapping_log,
    )


# =============================================================================
# Statistical helpers
# =============================================================================

def descriptive(values: Sequence[float]) -> Dict[str, float]:
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    return {
        "n": int(len(array)),
        "mean": float(np.mean(array)) if len(array) else np.nan,
        "sd": float(np.std(array, ddof=1)) if len(array) > 1 else np.nan,
        "median": float(np.median(array)) if len(array) else np.nan,
        "q1": float(np.quantile(array, 0.25)) if len(array) else np.nan,
        "q3": float(np.quantile(array, 0.75)) if len(array) else np.nan,
        "iqr": float(np.quantile(array, 0.75) - np.quantile(array, 0.25)) if len(array) else np.nan,
        "minimum": float(np.min(array)) if len(array) else np.nan,
        "maximum": float(np.max(array)) if len(array) else np.nan,
    }


def exact_signed_rank(differences: Sequence[float]) -> Dict[str, float]:
    d = np.round(np.asarray(differences, dtype=float), 12)
    d = d[np.isfinite(d)]
    n_pairs = len(d)
    nonzero = d[d != 0]
    if len(nonzero) == 0:
        return {"n": n_pairs, "n_nonzero": 0, "zero_differences": n_pairs, "w_plus": 0.0, "w_minus": 0.0, "statistic": 0.0, "p": 1.0, "rank_biserial": 0.0}
    ranks = stats.rankdata(np.abs(nonzero), method="average")
    w_plus = float(np.sum(ranks[nonzero > 0]))
    w_minus = float(np.sum(ranks[nonzero < 0]))
    observed = min(w_plus, w_minus)
    scaled_ranks = np.rint(ranks * 2).astype(int)
    total = int(np.sum(scaled_ranks))
    counts = np.zeros(total + 1, dtype=np.int64)
    counts[0] = 1
    current_total = 0
    for rank in scaled_ranks:
        counts[rank : current_total + rank + 1] += counts[: current_total + 1]
        current_total += rank
    possible = np.arange(total + 1)
    test_values = np.minimum(possible, total - possible) / 2.0
    p_value = float(np.sum(counts[test_values <= observed + 1e-12]) / (2 ** len(nonzero)))
    denominator = w_plus + w_minus
    rank_biserial = (w_plus - w_minus) / denominator if denominator else 0.0
    return {
        "n": n_pairs,
        "n_nonzero": int(len(nonzero)),
        "zero_differences": int(n_pairs - len(nonzero)),
        "w_plus": w_plus,
        "w_minus": w_minus,
        "statistic": observed,
        "p": min(p_value, 1.0),
        "rank_biserial": float(rank_biserial),
    }


def percentile_interval(values: Sequence[float]) -> Tuple[float, float, int]:
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if len(array) == 0:
        return np.nan, np.nan, 0
    low, high = np.quantile(array, [0.025, 0.975])
    return float(low), float(high), int(len(array))


def bootstrap_paired(differences: Sequence[float], label: str) -> Dict[str, Any]:
    d = np.asarray(differences, dtype=float)
    d = d[np.isfinite(d)]
    rng = keyed_rng(label)
    indices = rng.integers(0, len(d), size=(BOOTSTRAP_RESAMPLES, len(d)))
    samples = d[indices]
    mean_values = np.mean(samples, axis=1)
    median_values = np.median(samples, axis=1)
    rbc_values = np.empty(BOOTSTRAP_RESAMPLES, dtype=float)
    for index, sample in enumerate(samples):
        rbc_values[index] = exact_signed_rank(sample)["rank_biserial"]
    mean_low, mean_high, mean_valid = percentile_interval(mean_values)
    median_low, median_high, median_valid = percentile_interval(median_values)
    rbc_low, rbc_high, rbc_valid = percentile_interval(rbc_values)
    rbc_stable = rbc_valid >= int(0.90 * BOOTSTRAP_RESAMPLES)
    return {
        "resamples": BOOTSTRAP_RESAMPLES,
        "mean_difference_ci": [mean_low, mean_high],
        "median_difference_ci": [median_low, median_high],
        "rank_biserial_ci": [rbc_low, rbc_high] if rbc_stable else [np.nan, np.nan],
        "valid_mean_resamples": mean_valid,
        "valid_median_resamples": median_valid,
        "valid_rank_biserial_resamples": rbc_valid,
        "rank_biserial_ci_stable": rbc_stable,
    }


def paired_wilcoxon(a: Sequence[float], b: Sequence[float], label: str) -> Dict[str, Any]:
    a_array = np.asarray(a, dtype=float)
    b_array = np.asarray(b, dtype=float)
    keep = np.isfinite(a_array) & np.isfinite(b_array)
    difference = a_array[keep] - b_array[keep]
    result = exact_signed_rank(difference)
    result.update(
        {
            "mean_difference": float(np.mean(difference)),
            "median_difference": float(np.median(difference)),
            "difference_sd": float(np.std(difference, ddof=1)),
            "orientation": "A minus B",
            "bootstrap": bootstrap_paired(difference, f"wilcoxon:{label}"),
            "method": "Exact conditional sign-flip distribution of tied signed ranks; zeros excluded",
        }
    )
    return result


def holm_adjust(p_values: Sequence[float]) -> np.ndarray:
    return multipletests(np.asarray(p_values, dtype=float), alpha=ALPHA, method="holm")[1]


def benjamini_hochberg(p_values: Sequence[float]) -> np.ndarray:
    return multipletests(np.asarray(p_values, dtype=float), alpha=ALPHA, method="fdr_bh")[1]


def cronbach_alpha(items: np.ndarray) -> float:
    matrix = np.asarray(items, dtype=float)
    matrix = matrix[np.all(np.isfinite(matrix), axis=1)]
    if matrix.shape[0] < 2 or matrix.shape[1] < 2:
        return np.nan
    total_variance = np.var(np.sum(matrix, axis=1), ddof=1)
    if total_variance <= 0:
        return np.nan
    item_variances = np.var(matrix, axis=0, ddof=1)
    k = matrix.shape[1]
    return float(k / (k - 1) * (1 - np.sum(item_variances) / total_variance))


def bootstrap_alpha(items: np.ndarray, label: str) -> Dict[str, Any]:
    matrix = np.asarray(items, dtype=float)
    matrix = matrix[np.all(np.isfinite(matrix), axis=1)]
    rng = keyed_rng(f"alpha:{label}")
    values = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sample = matrix[rng.integers(0, len(matrix), size=len(matrix))]
        values.append(cronbach_alpha(sample))
    low, high, valid = percentile_interval(values)
    return {"ci": [low, high], "valid_resamples": valid, "resamples": BOOTSTRAP_RESAMPLES}


def bootstrap_statistic(values: np.ndarray, statistic: Callable[[np.ndarray], float], label: str) -> Dict[str, Any]:
    array = np.asarray(values, dtype=float)
    rng = keyed_rng(label)
    estimates = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sample = array[rng.integers(0, len(array), size=len(array))]
        estimates.append(statistic(sample))
    low, high, valid = percentile_interval(estimates)
    return {"ci": [low, high], "valid_resamples": valid, "resamples": BOOTSTRAP_RESAMPLES}


def spearman_with_bootstrap(x: Sequence[float], y: Sequence[float], label: str) -> Dict[str, Any]:
    x_array = np.asarray(x, dtype=float)
    y_array = np.asarray(y, dtype=float)
    keep = np.isfinite(x_array) & np.isfinite(y_array)
    x_array, y_array = x_array[keep], y_array[keep]
    rho, p_value = stats.spearmanr(x_array, y_array)
    rng = keyed_rng(f"spearman:{label}")
    bootstrap_values = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        indices = rng.integers(0, len(x_array), size=len(x_array))
        if np.unique(x_array[indices]).size < 2 or np.unique(y_array[indices]).size < 2:
            bootstrap_values.append(np.nan)
        else:
            bootstrap_values.append(stats.spearmanr(x_array[indices], y_array[indices]).statistic)
    low, high, valid = percentile_interval(bootstrap_values)
    return {"n": int(len(x_array)), "rho": float(rho), "p": float(p_value), "ci": [low, high], "valid_bootstrap_resamples": valid}


def repeated_measures_correlation(data: pd.DataFrame, x: str, y: str, label: str) -> Dict[str, Any]:
    subset = data[["participant_id", x, y]].dropna().copy()
    counts = subset.groupby("participant_id").size()
    subset = subset[subset["participant_id"].isin(counts[counts >= 2].index)]

    def calculate(frame: pd.DataFrame, group_column: str) -> float:
        x_centered = frame[x] - frame.groupby(group_column)[x].transform("mean")
        y_centered = frame[y] - frame.groupby(group_column)[y].transform("mean")
        denominator = math.sqrt(float(np.sum(x_centered ** 2) * np.sum(y_centered ** 2)))
        return float(np.sum(x_centered * y_centered) / denominator) if denominator else np.nan

    r_value = calculate(subset, "participant_id")
    n_subjects = int(subset["participant_id"].nunique())
    total_n = int(len(subset))
    degrees_freedom = total_n - n_subjects - 1
    if np.isfinite(r_value) and abs(r_value) < 1 and degrees_freedom > 0:
        t_value = r_value * math.sqrt(degrees_freedom / (1 - r_value ** 2))
        p_value = float(2 * stats.t.sf(abs(t_value), degrees_freedom))
    else:
        t_value, p_value = np.nan, np.nan

    participant_blocks = [group.copy() for _, group in subset.groupby("participant_id")]
    rng = keyed_rng(f"rmcorr:{label}")
    bootstrap_values = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        pieces = []
        for bootstrap_id, block_index in enumerate(rng.integers(0, len(participant_blocks), size=len(participant_blocks))):
            piece = participant_blocks[int(block_index)].copy()
            piece["bootstrap_id"] = bootstrap_id
            pieces.append(piece)
        bootstrap_values.append(calculate(pd.concat(pieces, ignore_index=True), "bootstrap_id"))
    low, high, valid = percentile_interval(bootstrap_values)
    return {
        "n_subjects": n_subjects,
        "N": total_n,
        "r": r_value,
        "df": degrees_freedom,
        "t": t_value,
        "p": p_value,
        "ci": [low, high],
        "valid_bootstrap_resamples": valid,
        "method": "Within-participant centered repeated-measures correlation; participant-cluster percentile bootstrap CI",
    }


# =============================================================================
# Analyses
# =============================================================================

PRIMARY_OUTCOMES = {
    "Raw NASA-TLX": "nasa_tlx",
    "Perceived safety": "perceived_safety",
    "Trust in Automation": "tia",
}


def condition_descriptives(long_data: pd.DataFrame, variable: str, conditions: Sequence[str]) -> Dict[str, Dict[str, float]]:
    return {
        condition: descriptive(long_data.loc[long_data["condition"].eq(condition), variable])
        for condition in conditions
    }


def primary_outcome_analysis(long_data: pd.DataFrame) -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    contrast_order = [("AR", "No AR"), ("Voice", "No AR"), ("Voice", "AR")]
    for outcome, variable in PRIMARY_OUTCOMES.items():
        wide = long_data.pivot(index="participant_id", columns="condition", values=variable)
        complete = wide[CONDITIONS].dropna()
        statistic, p_value = stats.friedmanchisquare(*[complete[condition] for condition in CONDITIONS])
        n_complete = len(complete)
        omnibus = {
            "test": "Friedman",
            "n_complete": n_complete,
            "k": len(CONDITIONS),
            "chi_square": float(statistic),
            "df": len(CONDITIONS) - 1,
            "p": float(p_value),
            "kendalls_w": float(statistic / (n_complete * (len(CONDITIONS) - 1))),
        }
        contrasts = []
        if p_value < ALPHA:
            for a, b in contrast_order:
                paired = wide[[a, b]].dropna()
                report = paired_wilcoxon(paired[a], paired[b], f"{outcome}:{a}-{b}")
                report.update({"a": a, "b": b, "contrast": f"{a} versus {b}"})
                contrasts.append(report)
            adjusted = holm_adjust([row["p"] for row in contrasts])
            for row, adjusted_p in zip(contrasts, adjusted):
                row["holm_p"] = float(adjusted_p)
                row["holm_significant"] = bool(adjusted_p < ALPHA)
        results[outcome] = {
            "variable": variable,
            "descriptives": condition_descriptives(long_data, variable, CONDITIONS),
            "omnibus": omnibus,
            "pairwise": contrasts,
        }
    return results


def sus_analysis(long_data: pd.DataFrame) -> Dict[str, Any]:
    wide = long_data.pivot(index="participant_id", columns="condition", values="sus")
    paired = wide[["AR", "Voice"]].dropna()
    differences = (paired["AR"] - paired["Voice"]).to_numpy(dtype=float)
    shapiro = stats.shapiro(differences)
    skewness = stats.skew(differences, bias=False)
    theoretical, ordered = stats.probplot(differences, dist="norm", fit=False)
    qq_correlation = float(np.corrcoef(theoretical, ordered)[0, 1])
    approximately_normal = bool(shapiro.pvalue >= ALPHA and abs(skewness) < 1.0 and qq_correlation >= 0.95)

    base = {
        "n": len(paired),
        "descriptives": condition_descriptives(long_data, "sus", ["AR", "Voice"]),
        "difference_orientation": "AR minus Voice",
        "mean_difference": float(np.mean(differences)),
        "median_difference": float(np.median(differences)),
        "difference_sd": float(np.std(differences, ddof=1)),
        "assumption_check": {
            "shapiro_w": float(shapiro.statistic),
            "shapiro_p": float(shapiro.pvalue),
            "skewness": float(skewness),
            "qq_correlation": qq_correlation,
            "criterion": "Shapiro p >= .05, absolute skewness < 1, and Q-Q correlation >= .95, plus visual Q-Q inspection",
            "approximately_normal_and_symmetric": approximately_normal,
        },
    }
    if approximately_normal:
        test = stats.ttest_rel(paired["AR"], paired["Voice"])
        confidence = test.confidence_interval(confidence_level=0.95)
        dz = float(test.statistic / math.sqrt(len(paired)))
        dz_bootstrap = bootstrap_statistic(
            differences,
            lambda sample: float(np.mean(sample) / np.std(sample, ddof=1)) if np.std(sample, ddof=1) > 0 else np.nan,
            "sus:cohens_dz",
        )
        base.update(
            {
                "selected_test": "paired t-test",
                "statistic": float(test.statistic),
                "df": int(test.df),
                "p": float(test.pvalue),
                "mean_difference_ci": [float(confidence.low), float(confidence.high)],
                "effect_name": "Cohen's dz",
                "effect_size": dz,
                "effect_ci": dz_bootstrap["ci"],
                "effect_bootstrap": dz_bootstrap,
            }
        )
    else:
        report = paired_wilcoxon(paired["AR"], paired["Voice"], "SUS:AR-Voice")
        base.update(
            {
                "selected_test": "paired Wilcoxon signed-rank",
                "statistic": report["statistic"],
                "df": None,
                "p": report["p"],
                "mean_difference_ci": report["bootstrap"]["mean_difference_ci"],
                "effect_name": "Matched-pairs rank-biserial correlation",
                "effect_size": report["rank_biserial"],
                "effect_ci": report["bootstrap"]["rank_biserial_ci"],
                "wilcoxon": report,
            }
        )
    return base


def tlx_dimension_analysis(tlx_items: pd.DataFrame) -> Dict[str, Any]:
    dimensions = list(TLX_ITEMS.keys())
    contrast_order = [("AR", "No AR"), ("Voice", "No AR"), ("Voice", "AR")]
    results: Dict[str, Any] = {}
    p_values = []
    for dimension in dimensions:
        subset = tlx_items[tlx_items["dimension"].eq(dimension)]
        wide = subset.pivot(index="participant_id", columns="condition", values="score_0_to_100")
        complete = wide[CONDITIONS].dropna()
        statistic, p_value = stats.friedmanchisquare(*[complete[condition] for condition in CONDITIONS])
        p_values.append(float(p_value))
        results[dimension] = {
            "descriptives": {
                condition: descriptive(subset.loc[subset["condition"].eq(condition), "score_0_to_100"])
                for condition in CONDITIONS
            },
            "omnibus": {
                "test": "Friedman",
                "n_complete": len(complete),
                "chi_square": float(statistic),
                "df": 2,
                "p": float(p_value),
            },
            "pairwise": [],
        }
    q_values = benjamini_hochberg(p_values)
    for dimension, q_value in zip(dimensions, q_values):
        result = results[dimension]
        result["omnibus"]["fdr_bh_q"] = float(q_value)
        result["omnibus"]["survives_fdr"] = bool(q_value < ALPHA)
        if q_value < ALPHA:
            subset = tlx_items[tlx_items["dimension"].eq(dimension)]
            wide = subset.pivot(index="participant_id", columns="condition", values="score_0_to_100")
            contrasts = []
            for a, b in contrast_order:
                paired = wide[[a, b]].dropna()
                report = paired_wilcoxon(paired[a], paired[b], f"TLX dimension:{dimension}:{a}-{b}")
                report.update({"a": a, "b": b, "contrast": f"{a} versus {b}"})
                contrasts.append(report)
            adjusted = holm_adjust([row["p"] for row in contrasts])
            for row, adjusted_p in zip(contrasts, adjusted):
                row["holm_p"] = float(adjusted_p)
                row["holm_significant"] = bool(adjusted_p < ALPHA)
            result["pairwise"] = contrasts
    return results


def reliability_analysis(sus_items: pd.DataFrame, tia_items: pd.DataFrame) -> Dict[str, Any]:
    results = []
    for condition in ["AR", "Voice"]:
        subset = sus_items[sus_items["condition"].eq(condition)]
        matrix = subset.pivot(index="participant_id", columns="item_number", values="reliability_item_1_to_5").to_numpy(dtype=float)
        complete = matrix[np.all(np.isfinite(matrix), axis=1)]
        alpha_value = cronbach_alpha(complete)
        bootstrap = bootstrap_alpha(complete, f"SUS:{condition}")
        results.append(
            {
                "measure": "SUS",
                "condition": condition,
                "n_participants": len(complete),
                "number_of_items": 10,
                "possible_range": "0-100",
                "higher_value_indicates": "greater perceived usability",
                "scoring_rule": SCORING_DECISIONS["sus"]["rule"],
                "reliability_name": "Cronbach's alpha",
                "reliability": alpha_value,
                "reliability_ci": bootstrap["ci"],
                "bootstrap": bootstrap,
            }
        )
    for condition in CONDITIONS:
        subset = tia_items[tia_items["condition"].eq(condition)]
        matrix = subset.pivot(index="participant_id", columns="item_number", values="scored_item_1_to_5").to_numpy(dtype=float)
        complete = matrix[np.all(np.isfinite(matrix), axis=1)]
        alpha_value = cronbach_alpha(complete)
        bootstrap = bootstrap_alpha(complete, f"TiA:{condition}")
        results.append(
            {
                "measure": "Trust in Automation",
                "condition": condition,
                "n_participants": len(complete),
                "number_of_items": 19,
                "possible_range": "1-5",
                "higher_value_indicates": "greater trust in automation",
                "scoring_rule": "Mean of 19 items after reversing items 5, 7, 10, 15, and 16; complete items required",
                "reliability_name": "Cronbach's alpha",
                "reliability": alpha_value,
                "reliability_ci": bootstrap["ci"],
                "bootstrap": bootstrap,
            }
        )
    return {"rows": results, "notes": ["Reliability is not computed for Raw NASA-TLX dimensions or the single-item safety outcome."]}


def behavioural_analysis(long_data: pd.DataFrame) -> Dict[str, Any]:
    wide_brake = long_data.pivot(index="participant_id", columns="condition", values="brake_onset_distance")
    manipulation_pairs = wide_brake[["No AR", "AR"]].dropna()
    manipulation = paired_wilcoxon(
        manipulation_pairs["AR"], manipulation_pairs["No AR"], "braking manipulation:AR-No AR"
    )
    manipulation.update(
        {
            "a": "AR braking-onset distance",
            "b": "No AR braking-onset distance",
            "descriptives": {
                "No AR": descriptive(manipulation_pairs["No AR"]),
                "AR": descriptive(manipulation_pairs["AR"]),
            },
            "interpretation": "Vehicle-controlled manipulation/protocol check, not participant behaviour",
        }
    )

    voice = long_data[long_data["condition"].eq("Voice")].copy()
    voice_pairs = voice[["participant_id", "command_distance", "brake_onset_distance"]].dropna()
    delta_distance = voice_pairs["command_distance"].to_numpy() - voice_pairs["brake_onset_distance"].to_numpy()
    voice_test = paired_wilcoxon(
        voice_pairs["command_distance"], voice_pairs["brake_onset_distance"], "Voice command-braking"
    )
    preceding_count = int(np.sum(delta_distance > 0))
    proportion_ci = stats.binomtest(preceding_count, len(delta_distance)).proportion_ci(
        confidence_level=0.95, method="exact"
    )
    voice_response = {
        "n": len(voice_pairs),
        "command_distance": descriptive(voice_pairs["command_distance"]),
        "brake_onset_distance": descriptive(voice_pairs["brake_onset_distance"]),
        "delta_distance": descriptive(delta_distance),
        "delta_distance_definition": "command distance minus braking-onset distance",
        "commands_preceding_braking_count": preceding_count,
        "commands_preceding_braking_proportion": float(preceding_count / len(delta_distance)),
        "commands_preceding_braking_ci": [float(proportion_ci.low), float(proportion_ci.high)],
        "precedence_caveat": "Inferred from larger approach distance under monotonic vehicle approach; no timestamps are recorded.",
        "paired_test": voice_test,
        "delta_time": None,
        "delta_time_reason": "Command and braking timestamps are absent from all repository files.",
    }

    same_definition_behaviour = {
        "available": False,
        "reason": (
            "The questionnaire workbook has no populated participant-driven behavioral field with the same definition in all three conditions. "
            "Look count is missing; the legacy crossing-before-stop field is absent for Voice; command distance exists only for Voice. "
            "The separate video-event analysis supplies looking, initiation, and crossing intervals in all conditions."
        ),
    }
    return {
        "braking_onset_manipulation_check": manipulation,
        "voice_command_to_braking": voice_response,
        "cross_condition_participant_behaviour": same_definition_behaviour,
    }


def correlation_analysis(long_data: pd.DataFrame) -> Dict[str, Any]:
    rows = []
    specifications = [
        ("No AR", "brake_onset_distance", "Vehicle braking-onset distance"),
        ("AR", "brake_onset_distance", "Vehicle braking-onset distance"),
        ("Voice", "command_distance", "Participant voice-command distance"),
        ("Voice", "brake_onset_distance", "Vehicle braking-onset distance"),
        ("Voice", "command_minus_brake_distance", "Command-minus-braking distance"),
    ]
    for condition, variable, label in specifications:
        subset = long_data[long_data["condition"].eq(condition)]
        report = spearman_with_bootstrap(
            subset[variable], subset["perceived_safety"], f"{condition}:{variable}:safety"
        )
        report.update(
            {
                "analysis": "Condition-specific Spearman",
                "condition": condition,
                "behavioural_variable": label,
                "outcome": "Perceived safety",
                "exploratory": True,
            }
        )
        rows.append(report)

    # Vehicle braking-onset distance is the same vehicle-controlled construct
    # in all three conditions. Participant command distance is never pooled.
    rmcorr_brake = repeated_measures_correlation(
        long_data, "brake_onset_distance", "perceived_safety", "brake onset versus safety"
    )
    rmcorr_brake.update(
        {
            "analysis": "Repeated-measures correlation",
            "condition": "All conditions",
            "behavioural_variable": "Vehicle braking-onset distance (protocol variable)",
            "outcome": "Perceived safety",
            "exploratory": True,
        }
    )
    return {
        "condition_specific": rows,
        "repeated_measures": [rmcorr_brake],
        "excluded": [
            "Legacy YieldInitDist correlation excluded because it combines vehicle braking distance in No AR/AR with participant command distance in Voice.",
            "Look-count correlations excluded because all 60 values are missing.",
            "Questionnaire sheets have no event times; timing associations are supplied by the separate video-event analysis.",
        ],
    }


def order_sensitivity_analysis(long_data: pd.DataFrame) -> Dict[str, Any]:
    sequences = ["No AR - AR - Voice", "No AR - Voice - AR", "AR - No AR - Voice", "AR - Voice - No AR", "Voice - No AR - AR", "Voice - AR - No AR"]
    sequence_rows = [
        {"condition_sequence": sequence, "n": None, "status": "Participant-level assignment not present in repository"}
        for sequence in sequences
    ]
    model_rows = []
    for outcome, variable in {**PRIMARY_OUTCOMES, "SUS": "sus"}.items():
        model_rows.append(
            {
                "outcome": outcome,
                "model": "outcome ~ condition + trial_position + (1 | participant)",
                "status": "Not estimable",
                "reason": "Trial position and participant condition sequence are absent from repository sources",
                "batch_model_status": "Not estimable",
                "batch_reason": "Testing day/batch is absent from repository sources",
            }
        )
    return {
        "sequence_counts": sequence_rows,
        "models": model_rows,
        "source_statement": "The study description states six orders were counterbalanced, but assignments cannot be reconstructed from available files.",
    }


def data_validation(
    demographics: pd.DataFrame,
    long_data: pd.DataFrame,
    tlx_items: pd.DataFrame,
    sus_items: pd.DataFrame,
    tia_items: pd.DataFrame,
) -> Dict[str, Any]:
    expected_ids = set(demographics["participant_id"].astype(int))
    condition_checks = {}
    for condition in CONDITIONS:
        subset = long_data[long_data["condition"].eq(condition)]
        ids = set(subset["participant_id"].astype(int))
        condition_checks[condition] = {
            "records": len(subset),
            "unique_participant_ids": subset["participant_id"].nunique(),
            "duplicate_ids": sorted(subset.loc[subset["participant_id"].duplicated(), "participant_id"].astype(int).tolist()),
            "missing_expected_ids": sorted(expected_ids - ids),
            "unexpected_ids": sorted(ids - expected_ids),
            "codes_match_demographics": bool(
                subset[["participant_id", "participant_code"]]
                .merge(demographics[["participant_id", "participant_code"]], on="participant_id", suffixes=("_condition", "_demographics"))
                .eval("participant_code_condition == participant_code_demographics")
                .all()
            ),
        }

    paired_n = {}
    for label, variable in {**PRIMARY_OUTCOMES, "Vehicle braking-onset distance": "brake_onset_distance"}.items():
        wide = long_data.pivot(index="participant_id", columns="condition", values=variable)
        paired_n[label] = int(len(wide[CONDITIONS].dropna()))
    sus_wide = long_data.pivot(index="participant_id", columns="condition", values="sus")
    paired_n["SUS (AR and Voice)"] = int(len(sus_wide[["AR", "Voice"]].dropna()))
    voice = long_data[long_data["condition"].eq("Voice")]
    paired_n["Voice command and braking-onset distance"] = int(len(voice[["command_distance", "brake_onset_distance"]].dropna()))
    brake_wide = long_data.pivot(index="participant_id", columns="condition", values="brake_onset_distance")
    paired_n["No AR and AR braking-onset distance"] = int(len(brake_wide[["No AR", "AR"]].dropna()))
    for dimension in TLX_ITEMS:
        dimension_wide = tlx_items[tlx_items["dimension"].eq(dimension)].pivot(index="participant_id", columns="condition", values="score_0_to_100")
        paired_n[f"NASA-TLX dimension: {dimension}"] = int(len(dimension_wide[CONDITIONS].dropna()))

    ranges = {
        "Raw NASA-TLX": {"expected": [0, 100], "observed": [float(long_data["nasa_tlx"].min()), float(long_data["nasa_tlx"].max())]},
        "Perceived safety": {"expected": [0, 100], "observed": [float(long_data["perceived_safety"].min()), float(long_data["perceived_safety"].max())]},
        "Trust in Automation": {"expected": [1, 5], "observed": [float(long_data["tia"].min()), float(long_data["tia"].max())]},
        "SUS": {"expected": [0, 100], "observed": [float(long_data["sus"].min()), float(long_data["sus"].max())]},
        "NASA-TLX item response positions": {"expected": [1, 21], "observed": [float(tlx_items["response_position_1_to_21"].min()), float(tlx_items["response_position_1_to_21"].max())]},
        "NASA-TLX dimension scores": {"expected": [0, 100], "observed": [float(tlx_items["score_0_to_100"].min()), float(tlx_items["score_0_to_100"].max())]},
        "SUS item responses": {"expected": [1, 5], "observed": [float(sus_items["response_1_to_5"].min()), float(sus_items["response_1_to_5"].max())]},
        "TiA scored items": {"expected": [1, 5], "observed": [float(tia_items["scored_item_1_to_5"].min()), float(tia_items["scored_item_1_to_5"].max())]},
    }
    for value in ranges.values():
        value["passes"] = bool(value["observed"][0] >= value["expected"][0] and value["observed"][1] <= value["expected"][1])

    nasa_comparison = long_data[["participant_id", "condition", "nasa_tlx", "nasa_tlx_source_composite"]].copy()
    nasa_comparison["source_minus_recomputed"] = nasa_comparison["nasa_tlx_source_composite"] - nasa_comparison["nasa_tlx"]
    sus_comparison = long_data[long_data["condition"].isin(["AR", "Voice"])][["participant_id", "condition", "sus", "sus_source_composite"]].copy()
    sus_comparison["absolute_difference"] = (sus_comparison["sus"] - sus_comparison["sus_source_composite"]).abs()
    tia_comparison = long_data[["participant_id", "condition", "tia", "tia_source_composite"]].copy()
    tia_comparison["absolute_difference"] = (tia_comparison["tia"] - tia_comparison["tia_source_composite"]).abs()
    missing_by_condition = (
        long_data.groupby("condition")[["nasa_tlx", "perceived_safety", "tia", "sus", "brake_onset_distance", "command_distance", "look_count"]]
        .agg(lambda series: int(series.isna().sum()))
        .reset_index()
        .to_dict("records")
    )
    missing_tia_items = tia_items[tia_items["scored_item_1_to_5"].isna()][
        ["participant_id", "condition", "item_number", "item", "response"]
    ].to_dict("records")
    return {
        "participant_count": int(demographics["participant_id"].nunique()),
        "participant_id_unique": bool(demographics["participant_id"].is_unique),
        "participant_code_unique": bool(demographics["participant_code"].is_unique),
        "condition_checks": condition_checks,
        "complete_paired_observations": paired_n,
        "missing_values_by_condition": missing_by_condition,
        "range_checks": ranges,
        "scoring_recomputation": {
            "nasa_tlx": {
                "all_source_minus_recomputed_equal_5": bool(np.allclose(nasa_comparison["source_minus_recomputed"], 5.0)),
                "unique_source_minus_recomputed": sorted(nasa_comparison["source_minus_recomputed"].dropna().unique().tolist()),
            },
            "sus": {
                "records_compared": len(sus_comparison),
                "maximum_absolute_difference": float(sus_comparison["absolute_difference"].max()),
                "all_match": bool((sus_comparison["absolute_difference"] < 1e-9).all()),
            },
            "tia": {
                "complete_records_compared": int(tia_comparison[["tia", "tia_source_composite"]].dropna().shape[0]),
                "maximum_absolute_difference_complete": float(tia_comparison["absolute_difference"].max()),
                "missing_item_records": missing_tia_items,
                "strict_complete_item_policy": True,
            },
        },
        "metadata_availability": {
            "condition": "Derived from worksheet name",
            "condition_sequence": "Absent",
            "trial_position": "Absent",
            "testing_date": "Absent",
            "batch": "Absent",
            "command_time": "Absent",
            "brake_onset_time": "Absent",
            "distance_units": "Absent from source headers",
        },
        "source_anomalies": [
            "Demographics column S contains Yes/No values but has no header; it is excluded.",
            "Voice D54:D64 contains unlabeled stray values outside participant rows; it is excluded.",
            "Workbook summary rows contain truncated/shifted formula ranges and are not used.",
            *[f"TiA missing item: participant {row['participant_id']}, {row['condition']}, item {row['item_number']}." for row in missing_tia_items],
            "The legacy YieldInitDist construct is excluded because it combines different events across conditions.",
        ],
        "no_imputation": True,
    }


# =============================================================================
# Formatting and tabular outputs
# =============================================================================

def format_number(value: Any, digits: int = 2) -> str:
    if value is None or not np.isfinite(float(value)):
        return "NA"
    return f"{float(value):.{digits}f}"


def format_p(value: Any) -> str:
    if value is None or not np.isfinite(float(value)):
        return "NA"
    value = float(value)
    return "< .001" if value < 0.001 else f"{value:.3f}".lstrip("0")


def format_p_or_blank(value: Any) -> str:
    return "" if value is None or not np.isfinite(float(value)) else format_p(value)


def format_p_math(value: Any) -> str:
    if value is None or not np.isfinite(float(value)):
        return r"\mathrm{NA}"
    return r"<.001" if float(value) < 0.001 else f"={float(value):.3f}".replace("0.", ".")


def format_p_phrase(value: Any, label: str = "p") -> str:
    formatted = format_p(value)
    return f"{label} < .001" if formatted == "< .001" else f"{label} = {formatted}"


def format_ci(interval: Sequence[float], digits: int = 2) -> str:
    if interval is None or len(interval) != 2 or not np.all(np.isfinite(interval)):
        return "NA"
    return f"[{float(interval[0]):.{digits}f}, {float(interval[1]):.{digits}f}]"


def latex_escape(value: Any) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "--"
    text = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "×": r"$\times$",
        "χ": r"$\chi$",
        "²": r"$^2$",
        "α": r"$\alpha$",
        "ρ": r"$\rho$",
    }
    return "".join(replacements.get(character, character) for character in text)


def write_latex_table(
    frame: pd.DataFrame,
    path: Path,
    caption: str,
    label: str,
    alignment: str,
    notes: Optional[List[str]] = None,
    table_star: bool = True,
) -> None:
    environment = "table*" if table_star else "table"
    lines = [
        rf"\begin{{{environment}}}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{{latex_escape(caption)}}}",
        rf"\label{{{label}}}",
        rf"\begin{{tabular}}{{{alignment}}}",
        r"\toprule",
        " & ".join(latex_escape(column) for column in frame.columns) + r" \\",
        r"\midrule",
    ]
    for _, row in frame.iterrows():
        lines.append(" & ".join(latex_escape(row[column]) for column in frame.columns) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    if notes:
        lines.append(r"\begin{minipage}{0.98\linewidth}\footnotesize")
        lines.append(" ".join(latex_escape(note) for note in notes))
        lines.append(r"\end{minipage}")
    lines.append(rf"\end{{{environment}}}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_main_outcomes_table(primary: Dict[str, Any], sus: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for outcome, result in primary.items():
        omnibus = result["omnibus"]
        for index, condition in enumerate(CONDITIONS):
            desc = result["descriptives"][condition]
            rows.append(
                {
                    "Outcome": outcome,
                    "Condition": condition,
                    "n": desc["n"],
                    "Mean (SD)": f"{desc['mean']:.2f} ({desc['sd']:.2f})",
                    "Median [IQR]": f"{desc['median']:.2f} [{desc['iqr']:.2f}]",
                    "Omnibus/statistical test": (
                        f"Friedman chi2({omnibus['df']})={omnibus['chi_square']:.3f}, n={omnibus['n_complete']}" if index == 0 else ""
                    ),
                    "p": omnibus["p"] if index == 0 else np.nan,
                    "Effect size": f"Kendall W={omnibus['kendalls_w']:.3f}" if index == 0 else "",
                }
            )
    for index, condition in enumerate(["AR", "Voice"]):
        desc = sus["descriptives"][condition]
        test_text = (
            f"Paired t({sus['df']})={sus['statistic']:.3f}, n={sus['n']}"
            if sus["selected_test"] == "paired t-test"
            else f"Paired Wilcoxon W={sus['statistic']:.3f}, n={sus['n']}"
        )
        rows.append(
            {
                "Outcome": "SUS",
                "Condition": condition,
                "n": desc["n"],
                "Mean (SD)": f"{desc['mean']:.2f} ({desc['sd']:.2f})",
                "Median [IQR]": f"{desc['median']:.2f} [{desc['iqr']:.2f}]",
                "Omnibus/statistical test": test_text if index == 0 else "",
                "p": sus["p"] if index == 0 else np.nan,
                "Effect size": f"Cohen dz={sus['effect_size']:.3f}" if index == 0 and sus["effect_name"] == "Cohen's dz" else (f"rank-biserial r={sus['effect_size']:.3f}" if index == 0 else ""),
            }
        )
    return pd.DataFrame(rows)


def build_pairwise_table(primary: Dict[str, Any], sus: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for outcome, result in primary.items():
        for contrast in result["pairwise"]:
            effect_ci = contrast["bootstrap"]["rank_biserial_ci"]
            mean_ci = contrast["bootstrap"]["mean_difference_ci"]
            rows.append(
                {
                    "Outcome": outcome,
                    "Contrast": contrast["contrast"],
                    "n": contrast["n"],
                    "Mean paired difference": contrast["mean_difference"],
                    "Median paired difference": contrast["median_difference"],
                    "Test statistic": contrast["statistic"],
                    "Raw p": contrast["p"],
                    "Holm p": contrast["holm_p"],
                    "Effect size": f"rank-biserial r={contrast['rank_biserial']:.3f}",
                    "95% CI": f"mean {format_ci(mean_ci)}; r {format_ci(effect_ci)}",
                }
            )
    if sus["selected_test"] == "paired t-test":
        test_statistic = sus["statistic"]
        effect = f"Cohen dz={sus['effect_size']:.3f}"
        ci_text = f"mean {format_ci(sus['mean_difference_ci'])}; dz {format_ci(sus['effect_ci'])}"
    else:
        test_statistic = sus["statistic"]
        effect = f"rank-biserial r={sus['effect_size']:.3f}"
        ci_text = f"mean {format_ci(sus['mean_difference_ci'])}; r {format_ci(sus['effect_ci'])}"
    rows.append(
        {
            "Outcome": "SUS",
            "Contrast": "AR versus Voice",
            "n": sus["n"],
            "Mean paired difference": sus["mean_difference"],
            "Median paired difference": sus["median_difference"],
            "Test statistic": test_statistic,
            "Raw p": sus["p"],
            "Holm p": sus["p"],
            "Effect size": effect,
            "95% CI": ci_text,
        }
    )
    return pd.DataFrame(rows)


def export_main_and_pairwise_tables(primary: Dict[str, Any], sus: Dict[str, Any]) -> Tuple[pd.DataFrame, pd.DataFrame]:
    main = build_main_outcomes_table(primary, sus)
    main.to_csv(OUTPUT_ROOT / "table_main_outcomes.csv", index=False, float_format="%.12g")
    main_latex = main.copy()
    main_latex["p"] = main_latex["p"].map(format_p_or_blank)
    write_latex_table(
        main_latex,
        OUTPUT_ROOT / "table_main_outcomes.tex",
        "Primary subjective outcomes. Omnibus results are printed once per outcome.",
        "tab:main-outcomes",
        r"p{2.1cm}p{1.1cm}rp{1.75cm}p{1.65cm}p{3.2cm}p{0.8cm}p{1.6cm}",
        notes=["SD = standard deviation; IQR = interquartile range. NASA-TLX uses the corrected 0-100 response-position transform. TiA uses strict complete-item scoring."],
    )

    pairwise = build_pairwise_table(primary, sus)
    pairwise.to_csv(OUTPUT_ROOT / "table_pairwise_contrasts.csv", index=False, float_format="%.12g")
    pairwise_latex = pairwise.copy()
    for column in ["Mean paired difference", "Median paired difference", "Test statistic"]:
        pairwise_latex[column] = pairwise_latex[column].map(lambda value: format_number(value, 2))
    pairwise_latex["Raw p"] = pairwise_latex["Raw p"].map(format_p)
    pairwise_latex["Holm p"] = pairwise_latex["Holm p"].map(format_p)
    write_latex_table(
        pairwise_latex,
        OUTPUT_ROOT / "table_pairwise_contrasts.tex",
        "Paired contrasts following significant omnibus tests, plus the AR-versus-Voice SUS comparison.",
        "tab:pairwise-contrasts",
        r"p{1.75cm}p{1.7cm}rrrrrrp{1.8cm}p{2.8cm}",
        notes=["Differences and effect signs are oriented as the first condition minus the second. CIs are participant-bootstrap percentile intervals with 10,000 resamples. The SUS mean-difference CI is a paired-t interval. SUS has one available contrast, so its Holm p equals its raw p."],
    )
    return main, pairwise


def export_tlx_dimension_table(results: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for dimension, result in results.items():
        pairwise_summary = "; ".join(
            f"{row['a']}-{row['b']}: {format_p_phrase(row['holm_p'], 'Holm p')}, r={row['rank_biserial']:.2f}"
            for row in result["pairwise"]
        )
        for index, condition in enumerate(CONDITIONS):
            desc = result["descriptives"][condition]
            rows.append(
                {
                    "Dimension": dimension,
                    "Condition": condition,
                    "n": desc["n"],
                    "Mean (SD)": f"{desc['mean']:.2f} ({desc['sd']:.2f})",
                    "Median [IQR]": f"{desc['median']:.2f} [{desc['iqr']:.2f}]",
                    "Friedman chi2": result["omnibus"]["chi_square"] if index == 0 else np.nan,
                    "Raw p": result["omnibus"]["p"] if index == 0 else np.nan,
                    "BH q": result["omnibus"]["fdr_bh_q"] if index == 0 else np.nan,
                    "Exploratory pairwise": pairwise_summary if index == 0 else "",
                }
            )
    frame = pd.DataFrame(rows)
    frame.to_csv(OUTPUT_ROOT / "table_tlx_dimensions.csv", index=False, float_format="%.12g")
    latex = frame.copy()
    latex["Friedman chi2"] = latex["Friedman chi2"].map(lambda value: format_number(value, 2))
    latex["Raw p"] = latex["Raw p"].map(format_p_or_blank)
    latex["BH q"] = latex["BH q"].map(format_p_or_blank)
    write_latex_table(
        latex,
        OUTPUT_ROOT / "table_tlx_dimensions.tex",
        "Exploratory Raw NASA-TLX dimension profiles and FDR-controlled omnibus tests.",
        "tab:tlx-dimensions",
        r"p{1.55cm}p{1.0cm}rp{1.65cm}p{1.55cm}rrrp{4.0cm}",
        notes=["Six dimension-level Friedman p-values were corrected using Benjamini-Hochberg FDR. Pairwise Wilcoxon-Holm tests were run only for dimensions surviving FDR."],
    )
    return frame


def export_reliability_table(reliability: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for row in reliability["rows"]:
        rows.append(
            {
                "Measure": row["measure"],
                "Condition": row["condition"],
                "Number of items": row["number_of_items"],
                "Possible range": row["possible_range"],
                "Higher value indicates": row["higher_value_indicates"],
                "Scoring rule": row["scoring_rule"],
                "Reliability": f"alpha={row['reliability']:.3f}",
                "95% CI": format_ci(row["reliability_ci"], 3),
            }
        )
    frame = pd.DataFrame(rows)
    frame.to_csv(OUTPUT_ROOT / "table_measure_scoring_reliability.csv", index=False)
    write_latex_table(
        frame,
        OUTPUT_ROOT / "table_measure_scoring_reliability.tex",
        "Scale scoring and internal-consistency reliability by condition.",
        "tab:scoring-reliability",
        r"p{1.6cm}p{0.9cm}rp{0.9cm}p{1.8cm}p{4.0cm}p{1.3cm}p{1.3cm}",
        notes=["Reliability is Cronbach's alpha with a 10,000-resample participant-bootstrap percentile CI. Alpha is not reported for NASA-TLX dimensions or the single-item safety outcome."],
    )
    return frame


def export_behaviour_tables(behaviour: Dict[str, Any]) -> None:
    manipulation = behaviour["braking_onset_manipulation_check"]
    manipulation_frame = pd.DataFrame(
        [
            {
                "Check": "No AR braking-onset distance",
                "n": manipulation["descriptives"]["No AR"]["n"],
                "Mean (SD)": f"{manipulation['descriptives']['No AR']['mean']:.2f} ({manipulation['descriptives']['No AR']['sd']:.2f})",
                "Median [IQR]": f"{manipulation['descriptives']['No AR']['median']:.2f} [{manipulation['descriptives']['No AR']['iqr']:.2f}]",
                "Paired difference (AR-No AR)": "",
                "95% CI": "",
                "Test": "",
                "Effect": "",
            },
            {
                "Check": "AR braking-onset distance",
                "n": manipulation["descriptives"]["AR"]["n"],
                "Mean (SD)": f"{manipulation['descriptives']['AR']['mean']:.2f} ({manipulation['descriptives']['AR']['sd']:.2f})",
                "Median [IQR]": f"{manipulation['descriptives']['AR']['median']:.2f} [{manipulation['descriptives']['AR']['iqr']:.2f}]",
                "Paired difference (AR-No AR)": f"mean {manipulation['mean_difference']:.2f}; median {manipulation['median_difference']:.2f}",
                "95% CI": format_ci(manipulation["bootstrap"]["mean_difference_ci"]),
                "Test": f"Exact paired Wilcoxon W={manipulation['statistic']:.2f}, {format_p_phrase(manipulation['p'])}",
                "Effect": f"rank-biserial r={manipulation['rank_biserial']:.3f}, CI {format_ci(manipulation['bootstrap']['rank_biserial_ci'], 3)}",
            },
        ]
    )
    write_latex_table(
        manipulation_frame,
        OUTPUT_ROOT / "table_braking_manipulation_check.tex",
        "Vehicle braking-onset manipulation/protocol check.",
        "tab:braking-check",
        r"p{2.8cm}rp{1.7cm}p{1.7cm}p{2.3cm}p{1.5cm}p{2.4cm}p{2.5cm}",
        notes=["Distances are in metres as specified in the study protocol. This is a vehicle-controlled protocol check, not a participant-behaviour outcome."],
    )

    voice = behaviour["voice_command_to_braking"]
    voice_frame = pd.DataFrame(
        [
            {"Quantity": "Command distance", "n": voice["n"], "Estimate": f"mean {voice['command_distance']['mean']:.2f}, SD {voice['command_distance']['sd']:.2f}; median {voice['command_distance']['median']:.2f}, IQR {voice['command_distance']['iqr']:.2f}", "95% CI / inference": ""},
            {"Quantity": "Braking-onset distance", "n": voice["n"], "Estimate": f"mean {voice['brake_onset_distance']['mean']:.2f}, SD {voice['brake_onset_distance']['sd']:.2f}; median {voice['brake_onset_distance']['median']:.2f}, IQR {voice['brake_onset_distance']['iqr']:.2f}", "95% CI / inference": ""},
            {"Quantity": "Command-minus-braking distance", "n": voice["n"], "Estimate": f"mean {voice['delta_distance']['mean']:.2f}, SD {voice['delta_distance']['sd']:.2f}; median {voice['delta_distance']['median']:.2f}, IQR {voice['delta_distance']['iqr']:.2f}", "95% CI / inference": f"mean CI {format_ci(voice['paired_test']['bootstrap']['mean_difference_ci'])}"},
            {"Quantity": "Commands preceding braking", "n": voice["n"], "Estimate": f"{voice['commands_preceding_braking_count']}/{voice['n']} ({voice['commands_preceding_braking_proportion']:.3f})", "95% CI / inference": f"Clopper-Pearson {format_ci(voice['commands_preceding_braking_ci'], 3)}"},
            {"Quantity": "Paired command-versus-braking test", "n": voice["n"], "Estimate": f"W={voice['paired_test']['statistic']:.2f}, {format_p_phrase(voice['paired_test']['p'])}", "95% CI / inference": f"rank-biserial r={voice['paired_test']['rank_biserial']:.3f}, CI {format_ci(voice['paired_test']['bootstrap']['rank_biserial_ci'], 3)}"},
            {"Quantity": "Brake-minus-command time", "n": "--", "Estimate": "Not estimable", "95% CI / inference": voice["delta_time_reason"]},
        ]
    )
    write_latex_table(
        voice_frame,
        OUTPUT_ROOT / "table_voice_command_braking.tex",
        "Voice-command to vehicle-braking response analysis.",
        "tab:voice-command-braking",
        r"p{3.2cm}rp{5.8cm}p{5.5cm}",
        notes=["Distances are in metres. Event ordering is inferred under monotonic approach; command and braking-onset times are not recorded."],
    )


def export_order_tables(order: Dict[str, Any]) -> Tuple[pd.DataFrame, pd.DataFrame]:
    sequences = pd.DataFrame(order["sequence_counts"])
    sequence_tex = sequences.rename(columns={"condition_sequence": "Condition sequence", "n": "n", "status": "Status"})
    write_latex_table(
        sequence_tex,
        OUTPUT_ROOT / "table_condition_sequences.tex",
        "Condition-sequence assignments stated in the design but not recoverable from repository data.",
        "tab:condition-sequences",
        r"p{3.0cm}rp{3.2cm}",
        notes=[order["source_statement"]],
        table_star=False,
    )
    sequences.to_csv(INTERMEDIATE_DIR / "condition_sequences.csv", index=False)

    models = pd.DataFrame(order["models"])
    models.to_csv(OUTPUT_ROOT / "table_order_sensitivity.csv", index=False)
    model_tex = models.rename(
        columns={
            "outcome": "Outcome",
            "model": "Requested model",
            "status": "Status",
            "reason": "Reason",
            "batch_model_status": "Batch model",
            "batch_reason": "Batch reason",
        }
    )
    write_latex_table(
        model_tex,
        OUTPUT_ROOT / "table_order_sensitivity.tex",
        "Exploratory order and batch sensitivity models.",
        "tab:order-sensitivity",
        r"p{1.6cm}p{3.4cm}p{1.3cm}p{3.0cm}p{1.4cm}p{3.0cm}",
        notes=["No model was fit because trial position, sequence assignment, testing date, and batch are absent. No substitute variable was inferred."],
    )
    return sequences, models


def export_correlation_table(correlations: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for result in correlations["condition_specific"]:
        rows.append(
            {
                "Analysis": "Spearman",
                "Condition": result["condition"],
                "Variable": result["behavioural_variable"],
                "n": result["n"],
                "Correlation": f"rho={result['rho']:.3f}",
                "95% CI": format_ci(result["ci"], 3),
                "p": format_p(result["p"]),
            }
        )
    for result in correlations["repeated_measures"]:
        rows.append(
            {
                "Analysis": "Repeated measures",
                "Condition": result["condition"],
                "Variable": result["behavioural_variable"],
                "n": f"{result['n_subjects']} participants / {result['N']} observations",
                "Correlation": f"r={result['r']:.3f}",
                "95% CI": format_ci(result["ci"], 3),
                "p": format_p(result["p"]),
            }
        )
    frame = pd.DataFrame(rows)
    frame.to_csv(INTERMEDIATE_DIR / "correlations.csv", index=False)
    write_latex_table(
        frame,
        OUTPUT_ROOT / "table_correlations.tex",
        "Exploratory correlations between distance measures and perceived safety.",
        "tab:correlations",
        r"p{1.8cm}p{1.5cm}p{4.2cm}rp{1.4cm}p{1.6cm}p{0.9cm}",
        notes=["CIs are 10,000-resample participant-bootstrap percentile intervals. The repeated-measures analysis uses the same vehicle braking-onset construct in all conditions; participant command distance is not pooled."],
    )
    return frame


# =============================================================================
# Figures
# =============================================================================

def configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.labelsize": 8,
            "axes.titlesize": 9,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "legend.fontsize": 7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.alpha": 0.22,
            "grid.linewidth": 0.5,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.dpi": 300,
        }
    )


def save_figure(fig: plt.Figure, stem: str) -> None:
    fig.savefig(
        OUTPUT_ROOT / f"{stem}.pdf",
        bbox_inches="tight",
        pad_inches=0.03,
        metadata={
            "Creator": "generate_study_results.py",
            "CreationDate": DETERMINISTIC_PDF_DATE,
            "ModDate": DETERMINISTIC_PDF_DATE,
        },
    )
    fig.savefig(
        OUTPUT_ROOT / f"{stem}.png",
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.03,
        metadata={"Software": "generate_study_results.py"},
    )
    plt.close(fig)


def add_exact_p_annotation(ax: plt.Axes, x1: float, x2: float, y: float, label: str, height: float) -> None:
    ax.plot([x1, x1, x2, x2], [y, y + height, y + height, y], color="black", linewidth=0.8, clip_on=False)
    ax.text((x1 + x2) / 2, y + height, label, ha="center", va="bottom", fontsize=7.2)


def paired_panel(
    ax: plt.Axes,
    data: pd.DataFrame,
    variable: str,
    conditions: Sequence[str],
    title: str,
    ylabel: str,
    y_limits: Tuple[float, float],
    annotation: Optional[Tuple[str, str, float, str]] = None,
) -> None:
    wide = data.pivot(index="participant_id", columns="condition", values=variable)
    positions = {condition: index for index, condition in enumerate(conditions)}
    rng = keyed_rng(f"figure-jitter:{variable}")
    participant_jitter = {
        participant_id: float(rng.uniform(-0.055, 0.055)) for participant_id in wide.index
    }
    for participant_id, row in wide.iterrows():
        x_values, y_values = [], []
        for condition in conditions:
            value = row.get(condition, np.nan)
            if np.isfinite(value):
                x_values.append(positions[condition] + participant_jitter[participant_id])
                y_values.append(value)
        if len(y_values) >= 2:
            ax.plot(x_values, y_values, color="#666666", linewidth=0.55, alpha=0.30, zorder=1)
    for condition in conditions:
        values = wide[condition].dropna().to_numpy(dtype=float)
        x_values = np.array([positions[condition] + participant_jitter[participant_id] for participant_id in wide.index[wide[condition].notna()]])
        ax.scatter(
            x_values,
            values,
            s=22,
            marker=CONDITION_MARKERS[condition],
            facecolor=CONDITION_COLORS[condition],
            edgecolor="black",
            linewidth=0.35,
            alpha=0.88,
            zorder=3,
            label=condition,
        )
        q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75])
        ax.plot([positions[condition], positions[condition]], [q1, q3], color="black", linewidth=3.0, zorder=4)
        ax.plot([positions[condition] - 0.11, positions[condition] + 0.11], [median, median], color="white", linewidth=1.5, zorder=5)
        ax.plot([positions[condition] - 0.11, positions[condition] + 0.11], [median, median], color="black", linewidth=0.55, zorder=6)
    ax.set_xticks(range(len(conditions)))
    ax.set_xticklabels(conditions)
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.set_ylim(*y_limits)
    ax.margins(x=0.13)
    if annotation is not None:
        condition_a, condition_b, p_value, adjustment_label = annotation
        x1, x2 = positions[condition_a], positions[condition_b]
        y_range = y_limits[1] - y_limits[0]
        add_exact_p_annotation(
            ax,
            x1,
            x2,
            y_limits[1] - 0.105 * y_range,
            f"{adjustment_label}={format_p(p_value)}",
            0.018 * y_range,
        )


def find_pairwise_p(result: Dict[str, Any], a: str, b: str) -> Optional[float]:
    for row in result["pairwise"]:
        if row["a"] == a and row["b"] == b:
            return float(row["holm_p"])
    return None


def figure_subjective_outcomes(long_data: pd.DataFrame, primary: Dict[str, Any], sus: Dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 5.35), constrained_layout=True)
    specifications = [
        (
            axes[0, 0],
            "nasa_tlx",
            CONDITIONS,
            "A. Raw NASA-TLX",
            "Score (0-100; higher = greater workload)",
            (0, 100),
            ("AR", "No AR", find_pairwise_p(primary["Raw NASA-TLX"], "AR", "No AR"), "Holm p"),
        ),
        (
            axes[0, 1],
            "perceived_safety",
            CONDITIONS,
            "B. Perceived safety",
            "Score (0-100; higher = safer)",
            (0, 115),
            ("Voice", "No AR", find_pairwise_p(primary["Perceived safety"], "Voice", "No AR"), "Holm p"),
        ),
        (
            axes[1, 0],
            "tia",
            CONDITIONS,
            "C. Trust in Automation",
            "Score (1-5; higher = greater trust)",
            (1, 5.55),
            ("Voice", "No AR", find_pairwise_p(primary["Trust in Automation"], "Voice", "No AR"), "Holm p"),
        ),
        (
            axes[1, 1],
            "sus",
            ["AR", "Voice"],
            "D. System Usability Scale",
            "Score (0-100; higher = greater usability)",
            (0, 112),
            ("AR", "Voice", float(sus["p"]), "p"),
        ),
    ]
    for ax, variable, conditions, title, ylabel, limits, annotation in specifications:
        valid_annotation = annotation if annotation[2] is not None and np.isfinite(annotation[2]) else None
        paired_panel(ax, long_data, variable, conditions, title, ylabel, limits, valid_annotation)
    handles = [
        plt.Line2D([0], [0], marker=CONDITION_MARKERS[condition], linestyle="none", markerfacecolor=CONDITION_COLORS[condition], markeredgecolor="black", markeredgewidth=0.35, markersize=5.5, label=condition)
        for condition in CONDITIONS
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False)
    save_figure(fig, "fig_subjective_outcomes")


def figure_sus_qq(long_data: pd.DataFrame, sus: Dict[str, Any]) -> None:
    wide = long_data.pivot(index="participant_id", columns="condition", values="sus")
    differences = (wide["AR"] - wide["Voice"]).dropna().to_numpy(dtype=float)
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.65), constrained_layout=True)
    axes[0].hist(differences, bins="auto", color="#7A9E9F", edgecolor="black", linewidth=0.5)
    axes[0].axvline(0, color="black", linestyle="--", linewidth=0.8)
    axes[0].set_title("A. Paired SUS differences")
    axes[0].set_xlabel("SUS AR - SUS Voice")
    axes[0].set_ylabel("Participants")
    stats.probplot(differences, dist="norm", plot=axes[1])
    axes[1].get_lines()[0].set_markerfacecolor(CONDITION_COLORS["AR"])
    axes[1].get_lines()[0].set_markeredgecolor("black")
    axes[1].get_lines()[0].set_markersize(4)
    axes[1].get_lines()[1].set_color("black")
    axes[1].set_title("B. Normal Q-Q plot")
    axes[1].text(
        0.02,
        0.98,
        f"Shapiro W={sus['assumption_check']['shapiro_w']:.3f}, p={format_p(sus['assumption_check']['shapiro_p'])}\nSkew={sus['assumption_check']['skewness']:.3f}",
        transform=axes[1].transAxes,
        ha="left",
        va="top",
        fontsize=7,
    )
    save_figure(fig, "fig_sus_difference_qq")


def figure_tlx_dimensions(tlx_items: pd.DataFrame) -> None:
    dimensions = list(TLX_ITEMS.keys())
    display_names = ["Performance\n(higher = worse)" if dimension == "Performance" else dimension for dimension in dimensions]
    fig, ax = plt.subplots(figsize=(7.0, 3.45), constrained_layout=True)
    offsets = {"No AR": -0.18, "AR": 0.0, "Voice": 0.18}
    y_positions = np.arange(len(dimensions))
    for condition in CONDITIONS:
        means, lows, highs = [], [], []
        for dimension in dimensions:
            values = tlx_items.loc[
                tlx_items["condition"].eq(condition) & tlx_items["dimension"].eq(dimension),
                "score_0_to_100",
            ].to_numpy(dtype=float)
            means.append(float(np.mean(values)))
            interval = bootstrap_statistic(values, lambda sample: float(np.mean(sample)), f"tlx-dimension-mean:{dimension}:{condition}")["ci"]
            lows.append(interval[0])
            highs.append(interval[1])
        y = y_positions + offsets[condition]
        ax.errorbar(
            means,
            y,
            xerr=[np.asarray(means) - np.asarray(lows), np.asarray(highs) - np.asarray(means)],
            fmt=CONDITION_MARKERS[condition],
            color=CONDITION_COLORS[condition],
            markeredgecolor="black",
            markeredgewidth=0.35,
            capsize=2,
            linewidth=1.0,
            markersize=5,
            label=condition,
        )
    ax.set_yticks(y_positions)
    ax.set_yticklabels(display_names)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Raw NASA-TLX dimension score (0-100; higher = greater workload)")
    ax.set_title("Exploratory NASA-TLX dimension profile", loc="left", fontweight="bold")
    ax.legend(frameon=False, ncol=3, loc="lower right")
    save_figure(fig, "fig_tlx_dimensions")


def figure_voice_command_braking(long_data: pd.DataFrame) -> None:
    voice = long_data[long_data["condition"].eq("Voice")][["participant_id", "command_distance", "brake_onset_distance"]].dropna()
    difference = voice["command_distance"] - voice["brake_onset_distance"]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.15), constrained_layout=True, gridspec_kw={"width_ratios": [1.25, 1]})
    rng = keyed_rng("voice-command-braking-figure")
    jitters = rng.uniform(-0.035, 0.035, size=len(voice))
    for (_, row), jitter in zip(voice.iterrows(), jitters):
        axes[0].plot([0 + jitter, 1 + jitter], [row["command_distance"], row["brake_onset_distance"]], color="#666666", linewidth=0.7, alpha=0.42)
    axes[0].scatter(jitters, voice["command_distance"], s=25, facecolor=CONDITION_COLORS["Voice"], edgecolor="black", linewidth=0.4, marker="o", zorder=3)
    axes[0].scatter(1 + jitters, voice["brake_onset_distance"], s=25, facecolor="#6A8CAF", edgecolor="black", linewidth=0.4, marker="s", zorder=3)
    axes[0].set_xticks([0, 1])
    axes[0].set_xticklabels(["Voice command", "Vehicle braking onset"])
    axes[0].set_ylabel("Distance (source unit; larger = earlier on approach)")
    axes[0].set_title("A. Paired event distances", loc="left", fontweight="bold")

    jitter_difference = rng.uniform(-0.05, 0.05, size=len(difference))
    axes[1].scatter(jitter_difference, difference, s=25, facecolor=CONDITION_COLORS["Voice"], edgecolor="black", linewidth=0.4, alpha=0.9)
    axes[1].axhline(0, color="black", linestyle="--", linewidth=0.8)
    q1, median, q3 = np.quantile(difference, [0.25, 0.5, 0.75])
    axes[1].plot([0, 0], [q1, q3], color="black", linewidth=4)
    axes[1].plot([-0.08, 0.08], [median, median], color="white", linewidth=1.6)
    axes[1].set_xlim(-0.35, 0.35)
    axes[1].set_xticks([0])
    axes[1].set_xticklabels(["Paired difference"])
    axes[1].set_ylabel("Command distance - braking-onset distance")
    axes[1].set_title("B. Difference distribution", loc="left", fontweight="bold")
    save_figure(fig, "fig_voice_command_braking")




# =============================================================================
# Reports, narrative, manifest, and orchestration
# =============================================================================











def save_intermediate_data(
    demographics: pd.DataFrame,
    long_data: pd.DataFrame,
    tlx_items: pd.DataFrame,
    sus_items: pd.DataFrame,
    tia_items: pd.DataFrame,
    mapping_log: List[Dict[str, Any]],
    inventory: List[Dict[str, Any]],
    primary: Dict[str, Any],
) -> None:
    demographics.to_csv(INTERMEDIATE_DIR / "participants.csv", index=False)
    long_data.to_csv(INTERMEDIATE_DIR / "study_long.csv", index=False)
    tlx_items.to_csv(INTERMEDIATE_DIR / "tlx_items_long.csv", index=False)
    sus_items.to_csv(INTERMEDIATE_DIR / "sus_items_long.csv", index=False)
    tia_items.to_csv(INTERMEDIATE_DIR / "tia_items_long.csv", index=False)
    voice = long_data[long_data["condition"].eq("Voice")][
        ["participant_id", "command_distance", "brake_onset_distance", "command_minus_brake_distance", "command_time", "brake_onset_time", "brake_minus_command_time"]
    ]
    voice.to_csv(INTERMEDIATE_DIR / "voice_command_braking.csv", index=False)
    descriptive_rows = []
    for outcome, result in primary.items():
        for condition, values in result["descriptives"].items():
            descriptive_rows.append({"outcome": outcome, "condition": condition, **values})
    pd.DataFrame(descriptive_rows).to_csv(INTERMEDIATE_DIR / "primary_descriptives.csv", index=False)
    write_json(INTERMEDIATE_DIR / "selected_column_mapping.json", {"column_map": COLUMN_MAP, "questionnaire_maps": {"tlx_items": TLX_ITEMS, "sus_items": SUS_ITEMS, "tia_items": TIA_ITEMS, "tia_reverse_items": sorted(TIA_REVERSE_ITEMS), "tia_subscales": TIA_SUBSCALES}, "mapping_log": mapping_log, "scoring_decisions": SCORING_DECISIONS})
    





def main():
    prepare_output_directory()
    configure_matplotlib()
    demographics, data, tlx, sus_items, tia, mapping = load_and_score_data()
    validation = data_validation(demographics, data, tlx, sus_items, tia)
    assert validation["participant_count"] == 20
    assert all(row["passes"] for row in validation["range_checks"].values())
    assert all(row["records"] == 20 and row["codes_match_demographics"] for row in validation["condition_checks"].values())
    primary = primary_outcome_analysis(data)
    sus = sus_analysis(data)
    dimensions = tlx_dimension_analysis(tlx)
    reliability = reliability_analysis(sus_items, tia)
    behaviour = behavioural_analysis(data)
    correlations = correlation_analysis(data)
    export_main_and_pairwise_tables(primary, sus)
    export_tlx_dimension_table(dimensions)
    export_reliability_table(reliability)
    export_behaviour_tables(behaviour)
    export_correlation_table(correlations)
    figure_subjective_outcomes(data, primary, sus)
    figure_sus_qq(data, sus)
    figure_tlx_dimensions(tlx)
    figure_voice_command_braking(data)
    save_intermediate_data(demographics, data, tlx, sus_items, tia, mapping, [], primary)
    write_json(OUTPUT_ROOT / "results_manifest.json", {
        "configuration": {"seed": SEED, "bootstrap_resamples": BOOTSTRAP_RESAMPLES},
        "primary_outcomes": primary, "sus": sus, "tlx_dimensions_exploratory": dimensions,
        "scale_reliability": reliability, "behaviour": behaviour,
        "correlations_exploratory": correlations, "validation": validation,
        "scoring_decisions": SCORING_DECISIONS})
    print("Questionnaire analysis: 20 participants; 60 condition records; item scoring and source comparisons complete.")


if __name__ == "__main__":
    main()
