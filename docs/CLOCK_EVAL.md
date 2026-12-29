# Clock regression evaluation

Run from the repository root on Python 3.10 or newer with Europe/London time zone data. The command reads only checked-in fictional cases and the registered source map. It does not need a model, network access or local workspace.

```sh
python3 -m src.clock_eval
python3 -m unittest discover -s tests -p test_clock_eval.py -v
```

Exit 0 requires all checks to pass. Exit 1 indicates a failure, missing input or changed digest. Archive the JSON report with the commit SHA and Python version. The report always records legal_approval as false.

[The corpus](../evals/clocks/v1.json) uses literal expected dates and pinpoints recorded separately from the calculator. Each row identifies one fictional calculation, a targeted substitution in facts and the expected primary source ID. The runner builds the public envelope, calls the actual preview and checks the raw date, any separate office adjustment, rule, URL, source dependencies, request binding, trace anchors and review state. Its expectations are development hypotheses based on the [engine specification](DEADLINE_ENGINE.md). Independent practitioner review remains outstanding. A pass measures software consistency only.

| Check | Calls |
|---|---:|
| Supported arithmetic, always blocked from action | 77 |
| Targeted adverse fact | 77 |
| Synthetic change to the primary publication | 77 |
| Disputed orders, conflict, exception, missing reference, attempted certification or impossible date | 462 |
| Omit each required fact individually | 318 |
| Beyond calendar, month end and incomplete office opening evidence | 6 |
| Total | 1,017 |

The 77 supported examples exercise 64 distinct variants across C01–C16. Additional examples cover consecutive Christmas closures, Easter, year end, leap day, London daylight saving, thresholds one second before, at and after the cut-off, and a fixed order crossing midnight. The changed-source probe holds other fingerprints fixed. It requires the actual source ID to be flagged. All 940 negative probes must withhold both dates. Counts include related perturbations of the same input and are not independent legal scenarios. The companion tests deliberately alter outputs to ensure the scoring checks detect unsafe releases, invented citations, wrong dates and broken evidence links.

On failure locate the row ID and control in the report. Compare the original inputs with the generated request from src.clock_eval.controls. Check the applicable authority, calendar, trigger and earlier regression before editing any expectation. The runner pins canonical JSON digests for both the input corpus and source registry. For intentional revisions retain earlier regressions, document the justification, update the version and affected digest constants through review and rerun the full suite. Keep these public answers outside blinded evaluations and runtime packages.
