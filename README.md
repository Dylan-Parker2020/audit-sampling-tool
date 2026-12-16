# Audit Sampling & Exception Testing Tool

**Problem.** Controls testing in accounts payable usually means pulling a sample by hand, ticking each invoice against a checklist and typing up the exceptions. It takes most of a day, and a sample of 93 invoices can pass while real problems sit in the other 4,900.

**What I built.** A Python tool that sizes a statistically valid attribute sample, selects it reproducibly (seeded, so a reviewer can re-perform it), tests every invoice against 8 control rules, and writes the exceptions workpaper and an Excel support file. It also runs the same rules over 100% of the population. An optional `--ai` mode has Claude write the results narrative from the computed figures.

**Result.** On a 5,012-invoice test population ($12.3M) the full run takes **under 1 second** (manual sample testing: roughly a day, estimated below). It caught **all 65 planted exceptions with 2 false flags (97% precision)**. The 93-item sample concluded the control was *effective* (upper deviation limit 4.9994%, just inside the 5% tolerable rate), while **100% testing found 66 problem invoices worth $287K**, including $148K approved above authority limits and 8 duplicate payments ($28.9K). That gap is the argument for full-population analytics.

---

## Quick start

```bash
pip install -r requirements.txt
python generate_data.py          # optional: rebuild the synthetic data
python run_audit.py              # writes output/workpaper.md + output/audit_results.xlsx
python -m pytest -q              # 9 tests
```

Options: `--confidence 0.90 --tolerable 0.05 --expected 0.01 --key-threshold 25000 --seed 42`.
For `--ai`, sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`) and `pip install anthropic`.

## How it works

| Step | What happens |
|---|---|
| Sample size | Binomial attribute sampling with no lookup tables. Reproduces the AICPA table (95% confidence / 5% tolerable / 0% expected = 59; 1% expected = 93). Tested. |
| Selection | All key items (>= $25,000) plus a seeded simple random sample of the rest. |
| Testing | 8 rules: missing approval, approver over authority limit, self-approval, duplicate invoice, inactive/unknown vendor, weekend posting, split purchases just under an approval limit, invoice over PO by > 5%. |
| Evaluation | Sample deviation rate, one-sided upper deviation limit (Clopper-Pearson) vs. tolerable rate, conclusion. |
| Write-up | Markdown workpaper (objective, method, results, exceptions, rule definitions) and an Excel file with Summary, Sample, Sample exceptions and Full-population exceptions tabs. |

See [`output/workpaper.md`](output/workpaper.md) for a sample.

## Measured vs. estimated

- **Measured:** runtime, sample sizes, exceptions found, precision/recall against the planted answer key (`data/seeded_exceptions.csv`, checked by `tests/test_audit.py`).
- **Estimated:** the manual baseline, assuming about 4 minutes per sampled invoice (pull support, check approval, check vendor, document) for 116 items, or roughly 8 hours with the write-up.

## Layout

```
audit_sampler/   sampling.py (size, select, evaluate) · rules.py (8 control tests) · report.py · claude_client.py
generate_data.py synthetic AP population with seeded exceptions and an answer key
run_audit.py     command line entry point
tests/           unit and end-to-end tests
```

All data is synthetic. No real company or person is represented.
