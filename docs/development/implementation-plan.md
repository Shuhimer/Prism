# Prism implementation plan

English · [한국어](implementation-plan.ko.md) · [Roadmap](roadmap.md) · [Acceptance tests](acceptance-plan.md) · [Evidence](release-readiness.md)

The baseline is `33f7a86`. The [earlier plan](https://github.com/Shuhimer/Prism/blob/33f7a86/docs/development/implementation-plan.md) describes the original CI failure and prior deliveries.

## 1. Repository controls

1. Check the `Validate Prism` summary on a documentation PR, a dependency PR and a deliberately failing test PR. Verify lightweight skips, successful Python and npm audits, and a failed `Prism merge gate` respectively. Close the negative test without merging. Confirm the gate comes from GitHub Actions. Run both audit workflows manually on the candidate before promoting the optional profile.
2. A repository administrator should export the current repository rulesets and classic branch protection. Resolve any overlap before importing [the main ruleset](https://github.com/Shuhimer/Prism/blob/main/.github/main-ruleset.json) through Settings → Rules → Rulesets. It requires an up-to-date PR, resolved conversations and the named check, and forbids force pushes, branch deletion and bypass. It allows a solo maintainer to merge their own PR. Set a positive approval count for independent review.
3. Enable automatic deletion of merged branches in repository settings. Verify the next normal PR deletes its source branch. Confirm that restoring the previous rules is possible before enabling protection. Avoid deleting open PR branches.
4. Rebase dependency PRs against the new checks. Stage Actions changes separately. Reconcile Python minimums with the actual runtime lock and run connector tests. Keep Python runtime and icon major changes separate pending compatibility and visual tests.

## 2. Release candidate

The release owner pins a candidate by commit and registry digest. Apply migrations first. Run the [same image](../install/07-images.md) for the API, workers, dispatcher and maintenance. Keep the last known working digest. Check request tracing through retries and user isolation on both replicas. Test a rollback against the upgraded schema in isolation.

QA runs the [acceptance matrix](acceptance-plan.md) with a fresh evidence directory per candidate. Compare the same workload on dedicated hardware. Verify the optional provider with approved synthetic data. Operations records recovery limits before rehearsing a restore into an empty isolated target. Leave scheduled recovery suspended until verification succeeds. Hold release for missing required evidence or a threshold breach.

## 3. Independent maintenance

- Formatting and lint now include entire `backend/app/features/jobs` and `frontend/src/lib/async` directories. Expand one directory at a time. Separate mechanical edits from runtime changes.
- The chat loop and execution budget live in `agent_support/run.py` and `run_budget.py`. Keep public imports and checkpoint behavior covered. Preserve time-based tests that intentionally measure elapsed time.
- Share source ancestry, Parquet boundaries and HTTPS targets. Keep engine-specific SQL, streaming, null handling and credentials behind their adapters. Test parity before extracting more code.
- Migrate exact translation matches screen by screen using the [inventory](localization-inventory.md). Keep old aliases until all supported clients have moved.
