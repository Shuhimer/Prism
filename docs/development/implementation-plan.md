# Prism implementation plan

English · [한국어](implementation-plan.ko.md) · [Roadmap](roadmap.md) · [Acceptance tests](acceptance-plan.md) · [Evidence](release-readiness.md)

The baseline is `7b3c2d7`. The [earlier plan](https://github.com/Shuhimer/Prism/blob/33f7a86/docs/development/implementation-plan.md) describes the original CI failure and prior deliveries.

## 0. Verify main stability

The manual Repository health workflow records job durations, failures and dependency PR status. With GitHub CLI authenticated, run `python tools/repository_health.py --repo Shuhimer/Prism --require-stable` from the repository root. Proceed after the push run and a later manual `Validate Prism` run pass on the same main commit. Start the manual run from `main` in GitHub Actions.

- The browser waits for mining and preparation settings and opens them as needed before measuring controls. For backend stalls, inspect the Actions summary and failure artifacts for the test, phase and stack.
- Dashboard render and workspace load checks take five samples on push and 30 on manual runs. Set the repository variable `PRISM_RENDER_P95_MS` to an approved limit to check PRs as well.
- Set `PRISM_LOAD_BASELINE_JSON` to an approved mixed-load.json from comparable hardware to enable comparisons. Defaults allow a 20% increase (`PRISM_LOAD_REGRESSION_PERCENT`) and a three-second per-operation p95 (`PRISM_LOAD_OPERATION_P95_SECONDS`).

The health report uses the GitHub REST API through an authenticated `gh`. Its display limit no longer truncates evidence for the current revision. Check `phase_zero_passed` and the run IDs. A successful report can still say `collecting`. The workflow fails with `failing` when the latest push or manual run on the current commit failed. A null `delete_on_merge` means that the token cannot see this setting. Verify it with administrator access.

CI warns about missing budgets in the summary and rejects malformed values. After approving both limits, set `PRISM_REQUIRE_PERFORMANCE_BUDGETS=true` to reject missing settings as well. Validate the environment locally with `python tools/performance_policy.py`. On a full PR, verify both the cluster comparison of 15 p95 values and the workspace render check actually passed. A configuration check on a documentation PR does not measure performance.

## 1. Repository controls

1. Check the `Validate Prism` summary on a documentation PR, a dependency PR and a deliberately failing test PR. Verify lightweight skips, successful Python and npm audits, and a failed `Prism merge gate` respectively. Close the negative test without merging. Confirm the gate comes from GitHub Actions. Run both audit workflows manually on the candidate before promoting the optional profile.
2. A repository administrator should export the current repository rulesets and classic branch protection. Resolve any overlap before importing [the main ruleset](https://github.com/Shuhimer/Prism/blob/main/.github/main-ruleset.json) through Settings → Rules → Rulesets. It requires an up-to-date PR, resolved conversations and the named check, and forbids force pushes, branch deletion and bypass. It allows a solo maintainer to merge their own PR. Set a positive approval count for independent review.
3. Enable automatic deletion of merged branches in repository settings. Verify the next normal PR deletes its source branch. Confirm that restoring the previous rules is possible before enabling protection. Avoid deleting open PR branches.
4. Rebase dependency PRs against the new checks. Stage Actions changes separately. Reconcile Python minimums with the actual runtime lock and run connector tests. Keep Python runtime and icon major changes separate pending compatibility and visual tests.

### Read-only checks for the administrator

Run the following commands individually at the indicated stages. Use three separate small PRs with at most 100 files each and record their Actions run IDs while unmerged on the same main revision. Inspect the PR diffs and the intentional failure manually. The tool verifies workflow outcomes and does not change repository settings. Store the private snapshot outside the checkout. Administration read access is required. A denied request stops the check.

```bash
python tools/main_controls.py --repo Shuhimer/Prism --verify-pr-runs "$DOCS_RUN" "$DEPENDENCY_RUN" "$NEGATIVE_RUN"
python tools/main_controls.py --repo Shuhimer/Prism --snapshot "$PRIVATE_DIR/before.json"
python tools/main_controls.py --repo Shuhimer/Prism --verify-active
python tools/main_controls.py --repo Shuhimer/Prism --verify-restored "$PRIVATE_DIR/before.json"
```

Before activation, export the original rules for reimport, capture the snapshot and rehearse restoration in an isolated repository with its own snapshot. The snapshot is comparison evidence only. After activation and automatic deletion, run `--verify-active` and confirm branch deletion on a normal PR. Use `--verify-restored` only after restoring settings on the repository that produced the snapshot.

## 2. Release candidate

The release owner pins a candidate by commit and registry digest. Apply migrations first. Run the [same image](../install/07-images.md) for the API, workers, dispatcher and maintenance. Keep the last known working digest. Check request tracing through retries and user isolation on both replicas. Test a rollback against the upgraded schema in isolation.

QA runs the [acceptance matrix](acceptance-plan.md) with a fresh evidence directory per candidate. Compare the same workload on dedicated hardware. Verify the optional provider with approved synthetic data. Operations records recovery limits before rehearsing a restore into an empty isolated target. Leave scheduled recovery suspended until verification succeeds. Hold release for missing required evidence or a threshold breach.

## 3. Independent maintenance

- Formatting and lint now include entire `backend/app/features/jobs`, `backend/app/bootstrap`, `frontend/src/lib` and `frontend/src/features/modeling` directories. Expand one directory at a time. Separate mechanical edits from runtime changes.
- The chat loop and execution budget live in `agent_support/run.py` and `run_budget.py`. Keep public imports and checkpoint behavior covered. Preserve time-based tests that intentionally measure elapsed time.
- Share source ancestry, Parquet boundaries and HTTPS targets. Keep engine-specific SQL, streaming, null handling and credentials behind their adapters. Test parity before extracting more code.
- All 20 exact groups in the [inventory](localization-inventory.md) were consolidated. Preserve field and tool IDs when reviewing new duplicates.
