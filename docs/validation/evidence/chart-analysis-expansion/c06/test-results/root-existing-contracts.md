# Root independent existing analysis contract regression

Command (network-enabled local test sandbox):

```sh
.venv/bin/python -m pytest backend/tests/analytics/test_all_methods_contract.py backend/tests/analytics/test_extended_methods.py -q --tb=short
```

Actual result: **470 passed in 96.90s**, one installed Starlette/httpx deprecation warning. This invocation exercised the available method enum at collection while C06 backend integration was present; frontend and subsequent cycles were still in progress. It is not a replacement for the final all-module regression.

The shared method-specific fixture supplies valid categorical and numeric roles rather than skipping new methods or weakening save/job/dashboard assertions. Existing background jobs and stored results remain covered.
