# Backup, recovery and upgrades

English · [한국어](upgrade-recovery.ko.md)

[Installation guide](../README.md) · [Operational acceptance](../06-operations.md)

Before changing versions or secrets, capture metadata, objects, keys and Helm settings from the same recovery point.

## Backup and recovery

Back up **PostgreSQL, S3 objects, signing/encryption keys and connection, authentication and values configuration**. A DB-only restore can lose files or access to encrypted tokens. Source database/storage and IdP operators manage their own backups.

1. Stop new admissions and schedules. Finish or drain running jobs.
2. Suspend HPA/KEDA first, then stop every writer, including API, workers, dispatcher, maintenance and external direct uploads.
3. On an administrative host, provide sufficient disk and `pg_dump`/`pg_restore` matching the PostgreSQL server version.

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py backup \
  /secure/backups/prism-YYYYMMDD --quiesced
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py verify \
  /secure/backups/prism-YYYYMMDD
```

`--quiesced` acknowledges that the operator has already stopped writes. The tool copies the entire bucket. Estimate size, recovery time and egress cost. Afterwards restore replicas, autoscalers and schedules. Verify readiness and job admission.

For recovery, load environment variables targeting **a new empty database and empty bucket**:

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py restore \
  /secure/backups/prism-YYYYMMDD --confirm-empty-target
```

To time restoration and validation together, use `rehearse ... --confirm-empty-target` instead of `restore` against the empty target. Recheck with `validate ...`. Model signatures and stored credentials require the original keys. By default the CLI records stage durations and success/failure alongside the backup in `.prism-recovery-records`. Choose a protected location with `--record-directory` and adjust the default 100 retained records with `--record-limit`. Verify actual user permissions, inference and RPO/RTO separately. [Recovery rehearsal](../../operations/README.md). Keep writers stopped throughout this offline procedure.

Supply the matching signing and connector/AI/SMTP encryption keys. Test the restored app separately before returning it to service. Double-check target DB and bucket before running tools. Reinstalling the app or rolling back Helm is separate from restoring data.

## Retention and cleanup

In administration settings choose policies for job history, audit records, trash and recent revisions. See [Retention policies](../../operations/retention-reporting.md) for defaults and impact. Installer example values disable maintenance initially. After policy approval and backup, enable `maintenance.enabled: true`. Application retention scheduling and S3 object GC do separate work.

Monitor cleanup exceptions/backlogs and separately configure expiry for noncurrent S3 versions, DB WAL, collected logs and backups. Avoid unconditional TTLs for referenced current S3 objects. History permanently deleted by a shorter policy cannot be restored in the UI.

## Upgrade

Deploy API, workers, dispatcher and frontend from the same release. Saved models with coordinate preprocessing use JSON artifact v2. Existing v1 is readable. New scenarios also use a versioned kind envelope. Older consumers reject new states. Defer new model/analysis creation until rollout finishes. This artifact change needs no additional DB migration or infrastructure. Review [Numerical and persistence contracts](../../development/README.md) and release-specific acceptance results.

1. Review changes, migrations and driver updates. Test in staging with representative data.
2. Obtain a restorable backup and record current images, values and Secret versions.
3. Build and push a new commit-tagged image and run `helm template` and `helm lint`.
4. Update `image.tag` and upgrade with the existing release, namespace and values. Check migration hook success and all four Deployment rollouts. `--atomic` can restore Kubernetes release state, but cannot reverse applied DB migrations. [Helm commands](helm-manual.md#prepare-values-and-install)
5. Verify login, data access, dashboards, jobs and schedules.

Image rollback leaves applied migrations in place. Verify the previous image supports the current schema. If incompatible, restore the backup or apply a tested forward fix. Restart the app after Secret changes and re-encrypt or re-register stored credentials as needed. ConfigMap checksums trigger rollouts. Changing an existing Secret requires a separate restart.

```bash
helm history analytics -n prism
# Select only a revision verified to read the current schema.
helm rollback analytics APPROVED_REVISION -n prism --wait --timeout 10m
# After a Secret-only change, reload envFrom in all four Deployments.
kubectl -n prism rollout restart deployment -l app.kubernetes.io/instance=analytics
```

The chart has no `pre-rollback` or `post-rollback` migration hook. Rollback leaves database schema, objects and external Secret versions unchanged. Restore original signing/encryption keys to preserve model verification and credential decryption. Default worker grace is `runtime.taskTimeLimit + 60` seconds (3660 seconds by default). Plan job drain and Helm timeout accordingly.

## Deployment handover

Record deployed version, values, non-secret connection inventory, secret store/owner, DNS/TLS, sizing and alerts, backup/restore results and optional integration acceptance. Exclude passwords, tokens and personal data. During decommissioning, treat release removal and DB/PVC/S3 deletion as separate operations. Confirm the final backup and deletion scope.
