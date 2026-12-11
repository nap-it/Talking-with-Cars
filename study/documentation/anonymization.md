# Anonymization and provenance

Participant fruit and vegetable codes are the linkage identifiers. Numeric subject IDs from the study workbook are retained as analysis keys. No mapping to personal identities is included.

The release contains participant rows only. It removes spreadsheet export dates, document properties, unnamed cells, nonparticipant rows, aggregate workbook formulas, local filesystem paths, and author or institutional information. The manuscript, site photographs, identifiable video/audio, and unrelated working files are not included.

Questionnaire responses are not paraphrased. Interview spelling, punctuation, and language are retained. The spreadsheet escape `_x000D_` is decoded as a line break. Participant-code matching trims surrounding whitespace and ignores case. The timing spelling “Brocolli” is matched to “Brocoli”; released codes use the study workbook spelling.

Each participant's earliest nonzero whole-second video event is used as their relative zero. The same whole-second offset is subtracted from every event for that participant across conditions. Absolute origins are discarded. The final source timestamp field is preserved separately, and all within-participant event intervals are unchanged. Zero-coded looking endpoints become an explicit zero-interval flag with absent endpoint times.

`data/source/provenance.json` records SHA-256 hashes of the three original inputs under neutral source labels, extraction counts, and timing reconciliation. `column_provenance.json` maps the exported questionnaire fields to the original worksheet columns and participant-row ranges. `analysis/prepare_sources.py` documents and implements the transformations; it is optional because the extracted CSV inputs are included.

The free-text responses contain no personal names or contact details identified in the supplied records. Demographic values and pseudonymous response linkage are retained to reproduce the study summaries. The codes do not establish an individual's identity, and no attempt to identify participants is part of these materials.
