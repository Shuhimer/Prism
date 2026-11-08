# C03 D05 cost-policy proposal — inference

Actual observed SciPy 1.18.1 results, not hypothetical:
- Coordinator: N=1000000 balanced table conditional OR=1 in .001208s, but its 95% exact CI exceeded a 25s subprocess timeout.
- Coordinator: N=10000 balanced/support-width5001 exact CI took 1.524737s.
- Compute: million-total Fisher p-only balanced/asymmetric/extreme probes took approximately .0005–.010s.
- Inference bounded CLI probe, confidence=.999, counts only:
  - [[2000,2000],[2000,2000]]: wall2.7575s, solver1.4817s, peak RSS91012KiB.
  - [[3200,800],[800,3200]]: wall4.2327s, solver2.4864s, peak RSS91548KiB; p floated to0.
  - [[999997,1],[1,1]]: wall1.3041s, solver.03584s, peak RSS90816KiB.
  - No raw observation frame was created. Each child had a 5s timeout. Probe script: /tmp/fisher_cost_probe.py.

## Canonical proposed policy requiring actual five-role addendum votes

1. Full auto/exact preserves full complete-pair counts and attempts the exact two-sided Fisher p-value. It never silently samples to obtain an interval. The conditional OR/CI component is attempted only when hypergeometric support width <=4001:
   L=max(0,column0_total-row1_total), U=min(row0_total,column0_total), width=U-L+1.
   Above the gate, OR and CI are explicitly unavailable_budget; no sample OR or other approximation replaces the conditional estimate.

2. All SciPy work executes in ONE constant-module subprocess with a 5s parent timeout covering startup and all solvers. Use sys.executable and the fixed app.features.analytics.fisher worker entrypoint, shell=False, constant backend cwd derived from __file__, and a tiny JSON input containing four counts plus confidence. The worker flushes one validated JSONL p/status message before attempting OR/CI. Parent communicate(timeout=5) kills/waits on timeout and validates already flushed messages, preserving an available p while marking unfinished effects unavailable_timeout. If p itself did not complete, retain observed counts and mark p unavailable_timeout. No thread timeout, source-dependent import path, or user code is used.

3. Finite nonempty tables have mathematically positive Fisher p. A floating result0 is returned as0 with p_status=underflow and explicit text; it is not described as an exact mathematical zero. OR=0 stays numeric0/statuszero; OR=inf and upper CI=inf use null plus infinite/unbounded status. Solver NaN/error is explicit unavailable_error, not a scientific undefined value.

4. Add EXPLICIT execution_mode=sample, maximum8000 complete pairs, uniformly selected without replacement, seed42. This bounds maximum support width to4001 while retaining the same 5s protection; it does not guarantee CI completion on every machine. Compute all sample p/OR/CI from that SAME selected cohort, never combine full p with sampled effects. auto/exact remains full. No stratification, retry, rare-state preservation, or hidden fallback.

5. Discover the full valid population's actual two levels per role first. A uniform sample can lose a rare level. Keep its honest observed counts (including zero rows/columns at known population levels), return p/effect status unavailable_selected_levels and an explanatory warning rather than invent counts or fail the entire counts result. Preflight sample validation can return a warning plus truthful selection receipt so the result remains reviewable.

6. Receipts distinguish source_rows, eligible complete pairs, selected/used pairs, excluded_invalid_rows, and unselected_eligible_rows; standard dropped_rows may include unselected rows, so these components must be explicit. The sample is reproducible within the same physical source, backend and seed; do not claim identical row selections across different dataframe/SQL sampling implementations.

7. Preflight performs counts/discovery/selection only, with no SciPy subprocess/solver. confidence_level remains default.95 finite[.5,.999]. p/OR are invariant across confidence choices; exact conditional CI nests. The probability-ordering p and equal-tailed CI are not asserted to invert at a common threshold.

This changes the earlier full-only D05 scope. No Fisher source implementation starts until the coordinator collects actual D05 cost-addendum votes from all five roles.
