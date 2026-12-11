"""Extract anonymized, value-only CSV inputs from the three original workbooks.

This optional preparation step requires openpyxl. The released CSV inputs are
already prepared; running the analyses does not require the original workbooks.
"""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

CONDITIONS = {"Baseline": "No AR", "No AR": "No AR", "AR": "AR", "Voice": "Voice"}
EVENTS = ["gaze_start", "gaze_end", "vehicle_standstill", "first_foot_lift", "crossing_start", "crossing_end"]
SHEET_FILES = {"Demographics": "demographics.csv", "No AR": "no_ar.csv", "AR": "ar.csv", "Voice": "voice.csv"}


def write_csv(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)


def normalized_code(value):
    code = str(value).strip().casefold()
    return {"brocolli": "brocoli"}.get(code, code)


def parse_time(value):
    """Read the source's HH:MM:SS:ff fields without assuming a video frame rate."""
    fields = [int(part) for part in re.split(r"[.:]+", str(value))]
    if len(fields) != 4 or not 0 <= fields[3] < 100:
        raise ValueError("Unexpected event-time format")
    h, m, s, fraction = fields
    if not (0 <= m < 60 and 0 <= s < 60):
        raise ValueError("Invalid minute/second field")
    return h * 3600 + m * 60 + s, fraction


def main():
    import openpyxl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, type=Path)
    parser.add_argument("--interview", required=True, type=Path)
    parser.add_argument("--timing", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data/source")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    workbook = openpyxl.load_workbook(args.study, data_only=True)
    codes = {normalized_code(workbook["Demographics"].cell(r, 3).value):
             (int(workbook["Demographics"].cell(r, 2).value), str(workbook["Demographics"].cell(r, 3).value).strip())
             for r in range(3, 23)}
    assert len(codes) == 20
    dictionary = []
    for sheet, filename in SHEET_FILES.items():
        ws = workbook[sheet]
        header_row = 2 if sheet == "Demographics" else 4
        # Individual cached scores are retained for reconciliation. Aggregate,
        # unlabeled, and out-of-range cells are not participant observations.
        selected = [(c, ws.cell(header_row, c).value) for c in range(1, ws.max_column + 1)
                    if ws.cell(header_row, c).value is not None
                    and not str(ws.cell(header_row, c).value).startswith(("Mean ", "Mode ", "Standard Deviation "))]
        headers = [str(header) for _, header in selected]
        assert len(headers) == len(set(headers))
        rows = []
        for r in range(header_row + 1, header_row + 21):
            row = [ws.cell(r, c).value for c, _ in selected]
            pid, code = codes[normalized_code(row[headers.index("Code")])]
            assert pid == int(row[headers.index("Subject Nr")])
            row[headers.index("Code")] = code
            rows.append(row)
        write_csv(args.output / filename, headers, rows)
        for c, header in selected:
            dictionary.append({"file": filename, "field": header, "source_sheet": sheet,
                               "source_column": openpyxl.utils.get_column_letter(c),
                               "source_header_row": header_row,
                               "source_participant_rows": f"{header_row + 1}:{header_row + 20}"})

    ws = openpyxl.load_workbook(args.interview, data_only=True)["Content"]
    questions = [ws.cell(4, c).value for c in range(1, 7)]
    interview = []
    for r in range(5, 25):
        pid, code = codes[normalized_code(ws.cell(r, 1).value)]
        # Decode only the spreadsheet export's escaped carriage return.
        values = [ws.cell(r, c).value for c in range(2, 7)]
        values = [v.replace("_x000D_\n", "\n").replace("_x000D_", "\n") if isinstance(v, str) else v for v in values]
        interview.append([pid, code, *values])
    interview.sort(key=lambda row: row[0])
    assert len({row[0] for row in interview}) == 20
    write_csv(args.output / "interview.csv", ["participant_id", "participant_code", "control", "view_of_avs", "wake_words", "crossed_before_stop", "headset_disturbance"], interview)
    (args.output / "interview_questions.json").write_text(json.dumps(dict(zip(
        ["participant_code", "control", "view_of_avs", "wake_words", "crossed_before_stop", "headset_disturbance"], questions)), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ws = openpyxl.load_workbook(args.timing, data_only=True).active
    records = []
    for r in range(4, 64):
        if ws.cell(r, 2).value:
            pid, code = codes[normalized_code(ws.cell(r, 2).value)]
        values = [ws.cell(r, c).value for c in range(4, 10)]
        no_gaze = values[0] == values[1] == 0
        times = [None if no_gaze and i < 2 else parse_time(value) for i, value in enumerate(values)]
        cached = [ws.cell(r, c).value.total_seconds() for c in range(10, 13)]
        record = {"participant_id": pid, "participant_code": code, "condition": CONDITIONS[ws.cell(r, 3).value],
                  "zero_looking_interval": int(no_gaze), "times": times, "cached": cached}
        records.append(record)
    origins = {pid: min(t[0] for row in records if row["participant_id"] == pid for t in row["times"] if t is not None)
               for pid, _ in codes.values()}
    headers = ["participant_id", "participant_code", "condition", "zero_looking_interval"]
    for event in EVENTS:
        headers += [event + "_relative_whole_seconds", event + "_fraction_field"]
    headers += ["source_looking_seconds", "source_initiation_seconds", "source_crossing_seconds"]
    output = []
    for row in records:
        values = [row[key] for key in headers[:4]]
        for time in row["times"]:
            values += [None, None] if time is None else [time[0] - origins[row["participant_id"]], time[1]]
        values += row["cached"]
        output.append(values)
        ticks = [None if t is None else 100 * t[0] + t[1] for t in row["times"]]
        derived = [0 if row["zero_looking_interval"] else (ticks[1] - ticks[0]) / 100,
                   (ticks[3] - ticks[2]) / 100, (ticks[5] - ticks[4]) / 100]
        assert all(abs(a - b) < 1e-6 for a, b in zip(derived, row["cached"]))
    output.sort(key=lambda row: (row[0], ["No AR", "AR", "Voice"].index(row[2])))
    assert len(output) == 60 and len({(r[0], r[2]) for r in output}) == 60
    write_csv(args.output / "video_events.csv", headers, output)
    (args.output / "column_provenance.json").write_text(json.dumps(dictionary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    provenance = {
        "source_sha256": {key: hashlib.sha256(path.read_bytes()).hexdigest()
                          for key, path in [("study_workbook", args.study), ("interview_workbook", args.interview), ("timing_workbook", args.timing)]},
        "records": {"demographics": 20, "condition_responses": 60, "interview": 20, "video_trials": 60},
        "event_time_origin": "Earliest nonzero whole-second event separately for each participant; absolute origins are not released.",
        "timing_checks": {"cached_duration_cells_compared": 180, "mismatches": 0, "source_fraction_divisor": 100},
        "code_normalization": "Trim whitespace; case-insensitive matching; Brocolli maps to Brocoli; use study workbook spelling.",
        "text_normalization": "Decode escaped carriage returns only; spelling and language preserved.",
    }
    (args.output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print("Prepared 20 demographics, 60 condition responses, 20 interviews, and 60 video trials; 180 timing cells reconciled.")


if __name__ == "__main__":
    main()
