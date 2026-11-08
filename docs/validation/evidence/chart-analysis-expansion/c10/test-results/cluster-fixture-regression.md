# Existing real-cluster AI registry fixture — red/green follow-up

Root's final real-cluster run reported88passed/14skipped and one failure in `test_ai_registry_audit36.py::test_registry_personal_workspace_and_discovery_token_boundaries`: the disposable127.0.0.1 provider was correctly rejected by production private/reserved-network protection because the fixture had not configured its documented exact allowlist.

Only test subprocess setup changed in `backend/tests/cluster/conftest.py`:

- API1/API2 and disposable workers receive exact `PRISM_AI_ALLOWED_HOSTS=127.0.0.1` (no scheme, port, wildcard or broader private network).
- The same subprocesses share one newly generated per-cluster-session Fernet encryption key, required by the existing token-storage test. The key value is never recorded, printed or logged.
- Dispatcher/test-process policy and product AI/network security source/defaults remain unchanged.

Actual first targeted rerun after host configuration passed the network destination guard but failed503 on the second documented prerequisite, missing valid encryption key: **1failed in11.80s**. After the shared disposable test key was added, the **same complete registry/isolation/token-discovery test passed:1passed in11.71s** through two real JWT API pods and the local provider. All original assertions were retained, including personal/workspace visibility, cross-user access rejection, saved-token reuse and changed-origin token withholding.

Fixture teardown completed. `ss` reported no listeners on18080/18081; root was notified to rerun the full cluster suite. Python compile and git diff --check passed. No product security relaxation or secret values are included in this evidence.
