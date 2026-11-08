# Final full-suite architecture regression — helper ownership correction

Root's completed full-backend log reported2695passed/107skipped/two failures. The actual second failure was `tests/contracts/test_architecture.py::test_reusable_test_helpers_live_outside_executable_test_modules`, not the initially inferred CSV ordinal. The unrelated `test_text_only_csv` passed independently; no CSV/product behavior was changed.

Four new executable bootstrap/density AI/public tests imported the successful-job polling helper from executable `test_expansion_welch_tools.py`. The architecture guard correctly prohibits these test-module dependencies.

Correction, test-only:

- Move the existing complete(client,response) polling function into `tests/support/analysis_jobs.py`.
- Import it from the original Welch test and all four bootstrap/density AI/public consumers.
- Preserve the202 response assertion,30-second deadline,50ms polling cadence, succeeded result and failed/cancelled rejection. Only the generic timeout message changes from Welch to Analysis.
- Leave every feature, privacy, permission and numerical assertion intact. Do not loosen the architecture guard or modify product source.

Actual network-enabled targeted run of the three architecture checks and five complete consumer suites: **16passed in36.20s**. Compile and git diff --check passed. The other root full-suite Agent backward-compatibility failure remains independently owned; no overlapping product edit was made here.
