# C03 Fisher inference implementation verification

Implemented assigned files:
- backend/app/features/analytics/fisher.py
- backend/tests/analytics/test_expansion_fisher.py

The static worker is the same fixed module invoked as app.features.analytics.fisher --worker. Its early CLI branch exits before importing application engine/dataframe infrastructure. No user code/module path or shell command is accepted.

## Actual tests

TDD initial run failed at import because fisher.py did not exist. After implementation, the dedicated suite passed:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_fisher.py -q`

**18 passed in 26.68s.**

After adding the requested safe cohort counts to the inference receipt for parameter-free public plots, the dedicated suite passed again: **18 passed in 26.40s**. The rare-level sample test also checks selected/eligible/unselected counts in that receipt.

Root operational review added a Linux worker self-deadline: static SIGALRM/setitimer is armed for five seconds before importing SciPy. It bounds an orphan if cancellation terminates the parent; parent timeout/kill/wait remains mandatory. A real fixture child flushes p then terminates through SIGALRM; the parent retains p, marks unfinished effects unavailable_timeout and proves the child was reaped. The revised dedicated suite passed **19 tests in 30.07s**. Non-POSIX systems retain the parent deadline, and optional resource diagnostics do not prevent execution there; production Kubernetes is Linux.

Integration validation, with network permission for real API/TestClient execution:

`.venv/bin/python -m pytest backend/tests/analytics/test_expansion_c03_analysis_contract.py backend/tests/ai/test_expansion_fisher_tools.py backend/tests/dashboard/test_expansion_fisher_public.py -q`

**11 passed in 21.98s**, one existing Starlette/httpx deprecation warning.

Total reviewed checks: **29 passed**.

Coverage includes:
- [[6,2],[1,4]] exact two-sided p=.10256410256410256, conditional OR=9.469328919603823, matching exact95%CI=[.5364820878239613,686.4840313168094].
- Single-axis reversal reciprocates conditional OR/CI and preserves p; 90/95/99 intervals nest while p/OR remain invariant.
- Zero and infinite estimates and unbounded CI limits retain explicit states and JSON-safe values.
- Full million-row SQL count aggregation returns complete N and p while the effect component is unavailable_budget.
- Preflight performs only counts/selection/budget; a monkeypatched solver that raises is never called.
- Actual child process flushes p, then exceeds a test-only .2s budget: p survives, effects are unavailable_timeout, process is killed and reaped (os.kill/os.waitpid checks). The production command is not a testing backdoor; tests replace the private command factory.
- Malformed child output is rejected as unavailable_error rather than a statistical result.
- Actual floating p=0 is reported as underflow.
- Counts-only uniform sampling follows the exact multivariate-hypergeometric law by selecting uniform conceptual pair indices without replacement. All sampled p/effects use that same count table, SQL/frame agree, seed42 is reproducible.
- A sample losing rare levels retains honest observed counts and unavailable_selected_levels, with no stratification/retry/invented counts.
- Typed large Decimal categories preserve precision, blank states remain, null pairs are excluded, receipts distinguish source/eligible/selected/unselected/invalid counts.
- Explicit sample above8000, latest/model storage, and invalid full-table cardinality are rejected.
- Actual Agent submission, safe aggregate receipt, public result/snapshot statuses and central registry/API contracts pass.

## Actual production worker cost observations

Directly called the production _solve entrypoint at confidence=.999. It invokes the fixed module child and applies the total five-second timeout.

| Counts | Wall seconds | Solver seconds | Child-reported peak RSS KiB | Result |
|---|---:|---:|---:|---|
| [[2000,2000],[2000,2000]] | 2.6466 | 1.2091 | 205340 | p=1; exact conditional CI available |
| [[3200,800],[800,3200]] | 3.5136 | 2.0929 | 205340 | p underflow explicitly; conditional CI available |
| [[250000,250000],[250000,250000]] | 1.2837 | .000827 | 205340 | full p=1; effects unavailable_budget |
| [[999997,1],[1,1]] | 1.5301 | .04061 | 205340 | full p≈.000003999998; conditional CI available |

RSS is the resource.getrusage child high-water observation; it is not an isolated incremental memory measurement. The lightweight CLI probe recorded in cost-policy.md had lower reported RSS. These timings are machine-specific evidence, not a guarantee of interval completion under every workload.

The actual earlier coordinator CI timeout at million-balanced N justified the support-width4001 gate and five-second process boundary. No thread timeout or SQL-query timeout is misrepresented as solver cancellation. If the statistical child times out before p, counts remain available with unavailable_timeout. If it times out after flushing p, that p is retained and effects are explicitly unavailable.

No dependency, locale, commit or staging change. git diff --check passed for assigned source/test files.
