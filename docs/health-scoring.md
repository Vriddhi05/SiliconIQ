# Health scoring

Health scoring aggregates up to 24 recent samples across four dimensions:

| Contribution | Current heuristic |
| --- | --- |
| Thermal stability | `max(0, 100 - max(0, mean_temperature_c - 68) * 2.8)` |
| Memory integrity | `max(0, 100 - mean_uncorrectable_errors * 38)` |
| Compute performance | Mean performance index bounded to 0–100 |
| Power efficiency | Penalizes average draw above a provisional 72% of a generic 280 W reference |

The score is the arithmetic mean of available contribution scores. Missing fields are excluded from the mean and counted in evidence completeness. Confidence is high only when all four dimensions are available and at least 24 samples exist; partial evidence cannot receive high confidence. Letter bands are A ≥90, B ≥80, C ≥70, D ≥55, and F below 55. Under 50% completeness the condition is reported as insufficient evidence.

This first version's power normalization is a coarse shared reference, not model-calibrated TDP efficiency. Thresholds are explainable, configurable in code, and require calibration against validated fleet history before operational use. Thermal and ECC rules are screening indicators only.
