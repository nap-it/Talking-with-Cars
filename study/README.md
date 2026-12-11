# Talking with Cars — Study materials

This folder contains the anonymized participant data, study questionnaires, scoring procedures, analysis code, and numerical results of the *Talking with Cars* user study. Plotting code is included; rendered figures and the browser interface are omitted. The Unity application used in the study is in [`../hololens-app/`](../hololens-app/README.md).

The study includes 20 participants in three within-participant conditions: No AR, AR, and Voice. There are 60 post-condition records, 20 pre-study records, 20 post-study questionnaires, and 60 sets of video-event annotations.

## Read the materials

- [Study protocol](materials/study-protocol.md): conditions, apparatus, procedure, and behavioral definitions.
- [Questionnaires](materials/questionnaires.md): question wording, response encodings, and administration sequence.
- [Scoring](documentation/scoring.md): ATI, NASA-TLX, SUS, TiA, perceived safety, and behavioral measures.
- [Data dictionary](documentation/data-dictionary.md): files, fields, missing values, and linkage keys.
- [Analysis methods](documentation/analysis-methods.md): statistical tests, adjustment families, and sensitivity analyses.
- [Interview evidence](documentation/interview-evidence.md): descriptive categories and response-level evidence.
- [Anonymization and provenance](documentation/anonymization.md): transformations applied to the source records.
- [Tables and figures](documentation/tables-and-figures.md): correspondence between outputs and the manuscript.
- [Unity application](../hololens-app/README.md): source project of the HoloLens 2 application used in the study.

Start with this README. The linked Markdown files contain the protocol, questionnaires, scoring rules, data dictionary, analysis methods, interview evidence, and anonymization notes.

## Reproduce the analyses

Python 3.9 to 3.12 is required; the pinned package versions have no wheels for Python 3.13 or later. From this directory:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python analysis/run_all.py
```

On Windows, use `.venv\Scripts\python` in place of `.venv/bin/python`.

The CSV inputs in `data/source/` are sufficient; the original spreadsheets, videos, and manuscript are not required. Outputs are written to `generated/`. Numerical result tables are included. The scripts generate figures locally rather than distributing PDF or PNG files, and recompute scores from individual responses rather than using cached workbook summary formulas.

Run `python analysis/verify.py` to check response coverage, score reconstruction, event durations, and expected numerical results.

## Package contents

| Directory | Contents |
| --- | --- |
| `materials/` | Protocol and questionnaires |
| `data/source/` | Anonymized response and relative event-time inputs |
| `data/annotations/` | Interview evidence index and category definitions |
| `analysis/` | Scoring, inference, plotting, and verification scripts |
| `generated/` | Numerical tables and verification results |
| `documentation/` | Scoring rules, data dictionary, methods, and output map |
