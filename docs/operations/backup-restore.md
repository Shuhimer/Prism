# Backup and isolated restore

English · [한국어](backup-restore.ko.md)

A consistent backup requires a quiesced PostgreSQL and S3 environment. Restore into empty isolated targets using credentials and signing or encryption keys recovered separately. [Operations guide](README.md)

## Manual backup and recovery

Block ingress writes and new uploads, finish or abort open uploads, drain or cancel queued or running jobs, then stop the API, scheduler, dispatcher, workers, garbage collection, and any external writers to the source bucket. Wait for active maintenance jobs to stop. The backup acquires PostgreSQL maintenance and metadata locks and rejects pending jobs or open direct upload sessions.

```bash
python tools/backup_restore.py backup /secure-backups/prism-20261102 --quiesced
python tools/backup_restore.py verify /secure-backups/prism-20261102
```

The backup contains a custom PostgreSQL dump, current `workspaces/` objects, SHA-256 hashes and sizes, source keys and versions, and a metadata inventory of table counts and hashes. Backup files and reports require protected encrypted storage. Keep the model signing and AI, connector, and SMTP encryption keys in separate escrow. The model signing key must match the original key and be at least 32 bytes. Model signatures also bind the workspace and model ID. PostgreSQL clients must support the server versions on both ends.

Set the recovery process's database and object-store configuration to empty, isolated targets. Check that any aliases refer to different physical storage from the source. Use only trusted archives.

```bash
python tools/backup_restore.py restore /secure-backups/prism-20261102 --confirm-empty-target
python tools/backup_restore.py rehearse /secure-backups/prism-20261102 \
  --confirm-empty-target --record-directory /secure-reports/prism-recovery
python tools/backup_restore.py validate /secure-backups/prism-20261102 \
  --record-directory /secure-reports/prism-recovery
```

Choose either `restore` or `rehearse` on fresh targets. Rehearsal restores and verifies in one invocation. Use `validate` for targets already restored. The restore verifies file hashes, copies objects, restores PostgreSQL, and reconciles descriptor ETags, versions, hashes and sizes. Rehearsal additionally verifies restored object bytes, metadata and grant fingerprints, reference integrity and migration readiness, model artifact signatures, and the ability to decrypt stored credentials. Take a representative application-level pass through model inference, board access as an authorized and unauthorized user, export and dataset reads before opening restored traffic. Older archives without a metadata inventory can be restored, but full metadata verification returns a blocked result.

Records contain start and finish timestamps, phase timings, sanitized counts and check outcomes, and a snapshot identifier. The default report directory is a sibling of the archive, `.prism-recovery-records`. The CLI retains each action's latest, last success and last failure reports separately from bounded history. Exit codes are 0 for pass, 1 for failure, 2 for blocked checks, and 130 for interruption. If restore or validation fails, keep the target offline and start again with a fresh database and bucket.

## Helm schedules

Build the dedicated image and use a pinned digest in `backup.image`. It includes PostgreSQL 17 clients. For newer source servers, update the client version and verify the image against both source and restore servers.

```bash
docker build -f deploy/backup/Dockerfile -t registry.example.com/prism-backup:release .
```

`backup.enabled` and `backup.rehearsal.enabled` control which CronJobs render. Both jobs render suspended by default and use the Kubernetes 1.27+ CronJob time zone field. Set `backup.existingEncryptedClaim` to a pre-provisioned, encrypted-at-rest PVC dedicated to this release and writable by UID 10001. Its filesystem must support shared advisory file locks and atomic renames. Protect volume snapshots and offsite copies with equivalent encryption and access controls. Track archive capacity and define retention separately.

Set `backup.sourceSecret` to the source database URL and dedicated source S3 credentials/configuration. The database role needs read access and the privilege to lock service tables in share row exclusive mode. The source S3 credential needs list and read permissions. For rehearsals, configure `backup.rehearsal.restoreSecret` with a separate URL, a different S3 bucket name and write credentials, and the recovered signing and encryption keys. Restrict those credentials and network access to the isolated target environment.

Each scheduled invocation requires a separate operator-managed authorization Secret. Limit write access to these Secrets to maintenance operators. After confirming all backup pauses and drains, create a `window.json` key in the Secret named by `backup.authorizationSecret`.

```json
{
  "id": "5d842c579fac48fdafca7658fa48a05f",
  "action": "backup",
  "starts_at": "2026-11-08T03:00:00Z",
  "expires_at": "2026-11-08T05:00:00Z",
  "writers_paused": true,
  "gc_paused": true,
  "uploads_paused": true,
  "jobs_drained": true
}
```

Generate a fresh 32-character lowercase hexadecimal ID for every window and use current timezone-aware timestamps up to 24 hours apart. Account for the job's `backup.activeDeadlineSeconds` when planning the window. Keep the pauses in effect until the job exits and the archive is verified. Set `backup.suspend=false` and select a UTC schedule that falls inside planned windows. Without a current unused authorization the job skips the run. Authorization is consumed once and the process is interrupted at expiry.

For periodic rehearsals, provision a fresh isolated database and bucket each time and verify their credentials cannot access production. In the separate Secret named by `backup.rehearsal.authorizationSecret`, use `action: "rehearse"` with `fresh_isolated_target: true` and `traffic_blocked: true` in place of the four backup attestations. Enable the monthly schedule with `backup.rehearsal.suspend=false`. The job chooses the last verified archive. Record its age at the recovery decision and the elapsed time to validated service. The report's `snapshot_age_seconds` and `elapsed_seconds` measure the rehearsal's snapshot age and tool runtime. Use incident or exercise timestamps to calculate operational recovery-point and recovery-time performance.

The jobs share a volume lock. Before any backup or restore starts the process persists a recovery interlock. A failed run preserves the last verified archive, leaves the interlock in place and patches both schedules to suspend them. If a node loss prevents the patch, the next invocation checks the persisted interlock before acting and retries suspension. Keep any partially restored target quarantined with traffic closed. Reconcile the suspended values in Helm or GitOps, inspect the protected reports and cluster events, and prepare a fresh target for a failed rehearsal. Remove `state/recovery-interlock` only after resolving the failure with both jobs stopped. Then issue a new window and resume the chosen schedule. Startup failures before the job opens the volume, such as an image pull or PVC mount failure, require checking Kubernetes Job events and suspending the schedule from the control plane.

## Integration verification

The local integration test uses disposable databases and buckets. It covers actual `pg_dump` and `pg_restore`, byte hashes and descriptor reconciliation, restored model signatures and credential checks, and rejection of source targets, nonempty targets and modified archives.

```bash
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 \
  .venv/bin/python -m pytest backend/tests/cluster/test_lifecycle.py backend/tests/cluster/test_backup_restore.py -v
```

The isolated rehearsal exercises quiesced backup and restore. Validate failover, provider retention, alert routing, and production recovery targets in the deployment acceptance environment. [Sample rehearsal evidence](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/recovery-rehearsal-20261106.md)
